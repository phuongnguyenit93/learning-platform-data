# Testing a New Change Request to Evaluate the Post-Refactor Design

A team refactored their subscription-pricing flow because previously the same VAT formula had been copied across quoting, checkout, renewal, and invoice issuance. After the refactor, new flows all call one tax policy. Unit tests are all green. The team concludes they eliminated **Shotgun Surgery**.

A week later, the product owner brings a new requirement: **"From the approved effective date, digital-service subscriptions use a new VAT rate; already-issued invoices must preserve their original amounts and applied policy."** If the new design truly placed responsibilities in the right spots, the team can trace this requirement and identify **where code must change, where only tests are needed, and where recalculation is strictly forbidden**. If they still have to edit a string of formulas, presenters, controllers, and jobs in the same way, the prior refactor may only have shuffled code around without fixing the root cause.

This is how to use **a new change request as a design test**: predict the path of change before writing code, compare that prediction against what actually had to be edited, and evaluate whether post-refactor boundaries protect responsibilities and contracts.

This lesson belongs to the **Shotgun Surgery** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, uncover risks around responsibility and maintainability, verify with context, tests, and metrics, and select suitable refactorings instead of making mechanical edits. This lesson focuses on **how to verify a new change request to evaluate post-edit design**, rather than merely looking at diffs or reduced file counts.

## Learning objectives

After this lesson, you will be able to:

1. Explain why a new requirement serves as a **practical reality check** on a prior refactoring.
2. Distinguish **Shotgun Surgery** from a legitimate change that must cross multiple boundaries or consumers.
3. Build a **change-impact prediction** before coding: rule owner, data, callers, API, persistence, and tests.
4. Trace a requirement from specification to policy, application service, adapters, snapshots, and consumers.
5. Evaluate a post-edit design by **number of change sites, reasons to change, co-change, rule concentration, and preserved contracts**.
6. Spot fake refactors: a formula moved into a helper while callers still edit in many places, or a new service turning into a Large Class.
7. Use tests, reviews, and a **trial change** to verify the design lowers maintenance risk while preserving correct behavior.

## 1. Shotgun Surgery and the question "where does a new change go?"

**Shotgun Surgery** is the code smell where a single change forces developers to edit **many scattered places**, usually because one rule or decision is dispersed across multiple classes/modules. Each edit may be tiny, yet the developer must know many places and can easily miss one.

For example, changing VAT from 10% to 8% requiring edits in:

- `QuoteService` to update quotes.
- `CheckoutService` to update payable totals.
- `RenewalJob` to update renewal cycles.
- `InvoiceService` to update invoices.
- `InvoicePresenter` to fix a secondary formula computing VAT locally.
- `ReportService` to fix tax totals in reports.

Six modified files are not automatically Shotgun Surgery. A legitimate requirement may need to edit **one policy, API schemas, migrations, tests, and operational docs** because each holds a distinct responsibility. Distinguish:

| Type of change | Example | Assessment |
| --- | --- | --- |
| **A duplicated rule** | Six places contain `subtotal * 10%` | Strong signal of Shotgun Surgery and Duplicate Code |
| **One rule, one owner, many consumers** | Multiple flows call the same `TaxPolicy` | Potentially sound design; consumers still need tests |
| **Cross-boundary contract change** | Adding a field to API request and storage schema | May legitimately edit multiple files |
| **Workflow with multiple side effects** | Updating order status and creating an outbox event in a transaction | Multiple components coordinating intentionally |
| **Change exposing a missing model** | Adding tax exemption forces every caller to add `if (exempt)` | Sign that post-refactor design is still inadequate |

What needs evaluating is **whether each edit site has its own reason and belongs to the right owner**, not merely counting files.

### 1.1. A refactor is not proven solely by existing tests staying green

Existing unit tests may confirm that:

- Current VAT is calculated accurately.
- Quote and checkout return the same total.
- Invoices display saved amounts.

Yet they do not prove that **a new change request will flow through the right boundaries**. If all three flows still construct the same formula themselves, current tests can stay green while the very next change still forces editing three places.

A useful test must introduce **a change scenario not previously used to design or guide the prior refactor**, then observe how the architecture reacts.

## 2. Start with a clearly scoped new requirement

We use the following hypothetical scenario:

> **Change Request CR-27 — VAT adjustment for digital-service subscriptions**
>
> Starting `2027-01-01`, subscriptions in the digital-service category in Vietnam apply an **8%** VAT rate instead of the current **10%**. Other service categories continue using their currently approved rates. Already-issued invoices must retain the amounts, tax rates, and policy versions recorded at issuance time.
>
> *This is hypothetical business data for lesson purposes, not tax advice or a statement of current legal regulations. In real projects, tax rates, service scope, and tax-point dates must be confirmed by business/legal owners.*

The requirement has four key conditions:

1. A **service classification**: `DIGITAL` vs. another category such as `CONSULTING`.
2. An **effective date** to select the right rule.
3. A **single policy source** determining rate and version.
4. Already-issued invoices are **historical snapshots**, never recalculated against active tables.

If the requirement only says "change 10% to 8%," we lack enough information to evaluate the design. We would not know scope, effective timing, transaction types, quoting rules, or historical handling. **Vague specifications make change-impact predictions unreliable.**

### 2.1. Clarify questions before opening the editor

| Question | Example assumption | Why confirm in a real project? |
| --- | --- | --- |
| Which services use the new rate? | `DIGITAL` in `VN` | Avoid altering other branches unintentionally |
| Which date selects the rate? | Business-defined `taxPointDate` | Order date, service-period start, and invoice-issue date can differ |
| Are existing quotes affected? | New quotes use the defined tax-point date | Locked quotes may carry validity windows or price guarantees |
| Which date does checkout use? | Transaction's `taxPointDate` | Never read arbitrary UI clocks |
| Are old invoices recalculated? | No | History must preserve amounts and policy versions |
| How is rounding done? | Half-up to whole VND | Must match real currency contracts |
| What is the rule source? | Versioned policy catalogue | May be config, DB, or a controlled service |

If these questions remain unanswered, record them as **assumptions/blockers**. Never pick a tax-point date or rounding mode yourself just to finish a refactor.

## 3. Old model: the same decision lives in many places

Suppose before refactoring, the system had these flows:

~~~mermaid
flowchart TD
  Q["QuoteService"] --> QVAT["Computes 10% VAT itself"]
  C["CheckoutService"] --> CVAT["Computes 10% VAT itself"]
  R["RenewalJob"] --> RVAT["Computes 10% VAT itself"]
  I["InvoiceService"] --> IVAT["Computes 10% VAT itself"]
  P["InvoicePresenter"] --> PVAT["Computes VAT itself to display"]
  QVAT --> OUT["Amounts seen by customers"]
  CVAT --> OUT
  RVAT --> OUT
  IVAT --> OUT
  PVAT --> OUT
~~~

Each flow may have its own green unit tests. Yet when CR-27 arrives, the implementer must know **every place deciding VAT**, edit the formula, and verify nothing was missed.

### 3.1. Old code example: copied formula

~~~typescript
type SubscriptionLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

function subtotalVnd(lines: readonly SubscriptionLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

class QuoteService {
  quote(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return { subtotalVnd: subtotal, vatVnd: vat,
      totalVnd: subtotal + vat };
  }
}

class CheckoutService {
  total(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return subtotal + vat;
  }
}

class RenewalJob {
  amountForNextPeriod(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return subtotal + vat;
  }
}

class InvoiceService {
  issue(lines: readonly SubscriptionLine[]) {
    const subtotal = subtotalVnd(lines);
    const vat = Math.round(subtotal * 0.10);
    return { subtotalVnd: subtotal, vatVnd: vat,
      totalVnd: subtotal + vat };
  }
}
~~~

These classes are **simplified examples**. They assume the same VAT rate, rounding, and subtotal math. Production code may differ on discounts, credits, tax points, transactions, idempotency, or snapshots; verify those dimensions before consolidating logic.

### 3.2. How would the new requirement ripple?

| Location | Change likely required | Risk |
| --- | --- | --- |
| Quote | Pick 8% for DIGITAL after effective date | Quote differs from checkout |
| Checkout | Add category/date conditions | Wrong charge if a branch is missed |
| Renewal | Add conditions for next cycle | Wrong date or active policy used |
| Invoice | Pick new rate | May alter historical invoices |
| Presenter | Fix display formula | Screen differs from backend amounts |
| Report | Fix tax-total formula | Report mismatches finalized records |

The highest danger is **multiple decision sources for the same rule**. One place may use invoice-issue date, another payment date, another job-run date. Even if all six files are edited, the system can still disagree.

## 4. Refactoring the real cause: one policy owner, clear contracts for consumers

A post-fix design may have these components:

- **TaxPolicy**: selects tax rate by category, jurisdiction, and tax-point date; returns rate and policy version.
- **PricingCalculator**: computes subtotal, invokes `TaxPolicy`, and builds a consistent pricing result.
- **QuoteService / CheckoutService / RenewalJob**: orchestrate use cases and share the calculator when creating new prices.
- **PriceSnapshot / IssuedInvoice**: persist finalized outcomes, including tax, total, and policy version.
- **InvoicePresenter / ReportReader**: render or aggregate snapshots; never apply active rates to historical data.

~~~mermaid
flowchart TD
  RULES["Tax policy catalogue + version"] --> POLICY["TaxPolicy"]
  POLICY --> CALC["PricingCalculator"]
  Q["QuoteService"] --> CALC
  C["CheckoutService"] --> CALC
  R["RenewalJob"] --> CALC
  CALC --> SNAP["PriceSnapshot"]
  SNAP --> STORE["Persist quote / issued invoice"]
  STORE --> P["InvoicePresenter"]
  STORE --> REP["ReportReader"]
~~~

The diagram depicts **one tax-decision source for new prices**. It does not mean invoice presenter or report should call `TaxPolicy`. Issued invoices read **historical snapshots**. This is a vital boundary preventing "synchronization" by recalculating history under new policies.

### 4.1. One rule owner does not mean everything lives in one class

`TaxPolicy` must not become a `BillingManager` containing SQL, transactions, HTTP parsing, HTML/PDF rendering, emails, payment retries, and user sessions. The policy is responsible for **deciding tax from meaningful inputs**. Application services orchestrate; adapters handle I/O; snapshots hold finalized outcomes. If one change touches multiple files because each file owns a real responsibility, that is not necessarily Shotgun Surgery.

## 5. Predict change impact before writing code

This is the core step of the test. Before editing code, write a **prediction table**:

| Area | Needs change? | Reason |
| --- | --- | --- |
| Tax rule catalogue | Yes | Add 8% version for DIGITAL/VN from effective date |
| TaxPolicy | Possibly no | If rule engine already supports category and effective date |
| PricingCalculator | No if contract already supplies inputs | Already receives `TaxContext` and builds snapshot |
| QuoteService | No if purely orchestrating | Calls calculator with existing context |
| CheckoutService | No if sharing pricing contract | No separate VAT formula |
| RenewalJob | No if using explicit tax-point date | Computes new prices via calculator |
| Issued invoice storage | No schema change if snapshot/version already stored | Historical invoices keep old values |
| InvoicePresenter | No | Strictly renders snapshot |
| ReportReader | No formula change if aggregating snapshots | Never calculates current VAT |
| TaxPolicy tests | Yes | Test effective-date and category boundaries |
| Pricing/consumer contract tests | Re-run or extend | Prove all flows share the contract |
| API/DB migration | Depends | Only needed if category, tax point, or policy version is missing |

**A prediction is not a promise that only one file will change.** If inspection reveals `TaxContext` lacks `serviceCategory`, adding that field to API/DB is a legitimate change. The goal is explaining **why each site must change**, avoiding editing multiple sites merely because they duplicate one formula.

### 5.1. Separate three groups of touchpoints

1. **Rule owner**: where business decisions happen. Usually changes when policy changes.
2. **Consumers/boundaries**: where inputs pass, results persist, or outputs render. May change if a new contract requires previously missing data.
3. **Regression evidence**: tests, fixtures, metrics, and ops docs. They must be updated/verified even when runtime code stays untouched.

Never equate **testing a module** with **modifying that module's logic**. A consumer may need zero runtime code edits yet still need tests confirming it keeps using the right policy.

## 6. Walking CR-27 through the post-refactor design

To verify, trace CR-27 from inputs to finalized data.

### 6.1. Inputs with clear semantics

~~~typescript
type ServiceCategory = "DIGITAL" | "CONSULTING";
type Jurisdiction = "VN";

type TaxContext = Readonly<{
  category: ServiceCategory;
  jurisdiction: Jurisdiction;
  // Tax-point date per business-approved specification.
  taxPointDate: string; // YYYY-MM-DD
}>;

type TaxRule = Readonly<{
  category: ServiceCategory;
  jurisdiction: Jurisdiction;
  validFrom: string; // YYYY-MM-DD
  rateBps: number; // 1000 = 10%, 800 = 8%
  version: string;
}>;

type TaxDecision = Readonly<{
  rateBps: number;
  taxVnd: number;
  policyVersion: string;
}>;
~~~

Here `taxPointDate` is a date decided by **business rules**. Never call `new Date()` arbitrarily inside presenters or browsers. If the tax-point date depends on service delivery, payment, or invoice issuance, the owner must clarify those semantics before implementation.

### 6.2. Selecting rules by version and effective date

~~~typescript
const TAX_RULES: readonly TaxRule[] = [
  {
    category: "DIGITAL",
    jurisdiction: "VN",
    validFrom: "2026-01-01",
    rateBps: 1000,
    version: "digital-vat-10"
  },
  {
    category: "DIGITAL",
    jurisdiction: "VN",
    validFrom: "2027-01-01",
    rateBps: 800,
    version: "digital-vat-8"
  },
  {
    category: "CONSULTING",
    jurisdiction: "VN",
    validFrom: "2026-01-01",
    rateBps: 1000,
    version: "consulting-vat-10"
  }
];

function isIsoDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value + "T00:00:00.000Z");
  return (
    !Number.isNaN(date.getTime()) &&
    date.toISOString().slice(0, 10) === value
  );
}

function resolveTaxRuleFrom(
  rules: readonly TaxRule[],
  context: TaxContext
): TaxRule {
  if (!isIsoDate(context.taxPointDate)) {
    throw new Error("Invalid tax point date");
  }
  const rule = rules
    .filter(item =>
      item.category === context.category &&
      item.jurisdiction === context.jurisdiction &&
      item.validFrom <= context.taxPointDate
    )
    .sort((a, b) => b.validFrom.localeCompare(a.validFrom))[0];
  if (rule === undefined) throw new Error("No tax policy for context");
  return rule;
}
~~~

ISO dates `YYYY-MM-DD` are validated and then compared lexicographically in the same format. In systems with multiple jurisdictions, timezones, or `validTo` ranges, richer modeling is needed with contract-defined **effective dates/times**. The constant table in this example is an immutable lesson catalogue; production may load from a versioned, permission-controlled, audited DB/config service.

### 6.3. One single tax calculation

~~~typescript
function calculateTaxVnd(
  subtotalVnd: number,
  rateBps: number
): number {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("Invalid subtotal");
  }
  if (
    !Number.isSafeInteger(rateBps) ||
    rateBps < 0 ||
    rateBps > 10_000
  ) {
    throw new Error("Invalid tax rate");
  }

  // Round half-up to whole VND, for non-negative values.
  const numerator = BigInt(subtotalVnd) * BigInt(rateBps);
  const rounded = (numerator + 5_000n) / 10_000n;
  if (rounded > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(rounded);
}

class TaxPolicy {
  constructor(private readonly rules: readonly TaxRule[]) {}

  decide(
    subtotalVnd: number,
    context: TaxContext
  ): TaxDecision {
    const rule = resolveTaxRuleFrom(this.rules, context);
    return {
      rateBps: rule.rateBps,
      taxVnd: calculateTaxVnd(subtotalVnd, rule.rateBps),
      policyVersion: rule.version
    };
  }
}
~~~

`TaxPolicy` receives **an injected rule source**, reading no global state and making no HTTP/DB calls itself. The example uses `BigInt` to avoid overflow during intermediate multiplication; if the target runtime lacks `BigInt` or uses a decimal library, pick the right implementation while keeping the same rounding contract. **Never change rounding merely because code moved into a policy.**

### 6.4. Price snapshot persists the decision at finalization time

~~~typescript
type PriceSnapshot = Readonly<{
  currency: "VND";
  subtotalVnd: number;
  taxRateBps: number;
  taxVnd: number;
  totalVnd: number;
  taxPolicyVersion: string;
  taxPointDate: string;
}>;

function createPriceSnapshot(
  subtotal: number,
  context: TaxContext,
  policy: TaxPolicy
): PriceSnapshot {
  const decision = policy.decide(subtotal, context);
  const total = subtotal + decision.taxVnd;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Total exceeds safe integer range");
  }
  return {
    currency: "VND",
    subtotalVnd: subtotal,
    taxRateBps: decision.rateBps,
    taxVnd: decision.taxVnd,
    totalVnd: total,
    taxPolicyVersion: decision.policyVersion,
    taxPointDate: context.taxPointDate
  };
}
~~~

The snapshot contains **the decided outcome**, not just a plan ID. An issued invoice reads the stored `PriceSnapshot`; it never runs `TaxPolicy` again. If an invoice needs adjustment later, that is a **new business workflow** (such as a credit note or audited adjustment), not silently overwriting historical amounts.

### 6.5. Flows share the calculator instead of recalculating

~~~typescript
interface SubscriptionPricing {
  price(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot;
}

class DefaultSubscriptionPricing implements SubscriptionPricing {
  constructor(private readonly taxPolicy: TaxPolicy) {}

  price(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    const subtotal = subtotalVnd(lines);
    return createPriceSnapshot(subtotal, context, this.taxPolicy);
  }
}

class QuoteService {
  constructor(private readonly pricing: SubscriptionPricing) {}

  createQuote(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    return this.pricing.price(lines, context);
  }
}

class CheckoutService {
  constructor(private readonly pricing: SubscriptionPricing) {}

  calculateNewCharge(
    lines: readonly SubscriptionLine[],
    context: TaxContext
  ): PriceSnapshot {
    return this.pricing.price(lines, context);
  }
}
~~~

`QuoteService` and `CheckoutService` can share `SubscriptionPricing`, while still owning **separate workflows**. If checkout confirms a locked quote, it should use the **validated snapshot/quote ID** rather than recalculating unconditionally. If a quote expired or prices are not guaranteed, the use case can produce a fresh snapshot per contract.

## 7. Running CR-27 through the new design

Assume the catalogue already holds category, jurisdiction, and tax-point date. To apply the request:

1. Add rule `DIGITAL/VN` with `validFrom = 2027-01-01`, `rateBps = 800`, `version = digital-vat-8`.
2. Retain the older 10% `DIGITAL/VN` rule from the earlier date so transactions prior to the effective date still calculate accurately.
3. Leave `CONSULTING/VN` unchanged.
4. Add tests before, on, and after the effective date.
5. Verify old invoice snapshots preserve their stored rate, tax, and policy version.
6. Verify quote, checkout, and renewal all supply **the same meaningful TaxContext**, rather than picking different dates locally.

### 7.1. Expected behavior table

Assume subtotal is **1,000,000 VND**:

| Category | Tax point date | Rate | Tax | Total |
| --- | --- | ---: | ---: | ---: |
| DIGITAL | 2026-12-31 | 10% | 100,000 | 1,100,000 |
| DIGITAL | 2027-01-01 | 8% | 80,000 | 1,080,000 |
| DIGITAL | 2027-01-02 | 8% | 80,000 | 1,080,000 |
| CONSULTING | 2027-01-01 | 10% | 100,000 | 1,100,000 |

These figures derive from **this lesson's hypothetical spec**, not a confirmation of real VAT rates. They illustrate that the policy must distinguish **category and effective date**, not just swap one constant.

### 7.2. Places whose logic needs no editing

When the contract already suffices:

- `QuoteService` needs no `if (DIGITAL)`.
- `CheckoutService` needs no second VAT formula.
- `RenewalJob` needs no rate-lookup logic.
- `InvoicePresenter` needs no rate selection by current date.
- `ReportReader` needs no recalculation of invoice tax.

They still need **proper tests**. "No code changes required" does not mean "no verification needed."

### 7.3. Places that may legitimately need edits

If the current catalogue **did not yet distinguish DIGITAL/CONSULTING**, the change might require:

- Adding `ServiceCategory` to the domain contract.
- Mapping category from API/DB/customer subscription.
- Validating category at runtime boundaries.
- Migrating legacy records to establish reliable categories.
- Adding permissions/auditing for policy approvers.

These touchpoints have **independent reasons**: the system previously did not know service categories. Never call them Shotgun Surgery just because multiple files changed.

## 8. Using a new requirement as a repeatable test

The practical process can run in four cycles:

### Cycle A — Predict

Before coding, write down:

- Where does the business change live?
- Who owns the rule?
- Which consumers use the rule?
- Do input/output contracts already carry sufficient data?
- How are history and finalized data protected?
- Which files/modules are expected to change and **why**?

### Cycle B — Implement

Execute within the predicted scope, logging every file actually modified and the reason for each. If you discover a missing field, missing owner, or consumer with different semantics, **update the hypothesis** rather than forcing the change into the old architecture.

### Cycle C — Compare

Compare prediction vs. reality:

| Prediction | Reality | Question |
| --- | --- | --- |
| Edit only catalogue and tests | True | Did the rule already have sufficient inputs and versions? |
| Must add category to API/DB | True | Was this a missing capability or scattered mapping? |
| Presenter had to edit formula | Surprise | Was the presenter recalculating the rule? |
| Every job had to add `if` by date | Surprise | Was effective date decided in many places? |
| Old invoices required migration | Surprise | Did the system persist adequate snapshots? |

### Cycle D — Evaluate

Conclude based on evidence:

- **Pass**: change flows through the right owner; consumers receive stable contracts; history stays intact; zero rule copies.
- **Conditional pass**: some boundaries needed updates due to previously missing data/contracts; causes identified and tested.
- **Fail**: the same rule still had to be updated in multiple places, callers select policies themselves, or presenters/jobs recalculate.
- **Insufficient evidence**: external consumers, historical data, or effective-date semantics remain unverified.

Do not use "fewer files" as the sole criterion. A change may touch more modules while **dispersing decisions less**.

## 9. Testing the new requirement: policy, consumers, and snapshots

A new requirement needs tests from **rule down to observable behavior**. Tests below are Vitest examples assuming types/functions from earlier sections live in appropriate modules and are imported properly.

### 9.1. Effective-date boundary tests

~~~typescript
import { describe, expect, it } from "vitest";

describe("TaxPolicy CR-27", () => {
  const policy = new TaxPolicy(TAX_RULES);

  it("DIGITAL uses 10% before effective date", () => {
    const result = policy.decide(1_000_000, {
      category: "DIGITAL",
      jurisdiction: "VN",
      taxPointDate: "2026-12-31"
    });
    expect(result).toEqual({
      rateBps: 1000,
      taxVnd: 100_000,
      policyVersion: "digital-vat-10"
    });
  });

  it("DIGITAL uses 8% on exact effective date", () => {
    const result = policy.decide(1_000_000, {
      category: "DIGITAL",
      jurisdiction: "VN",
      taxPointDate: "2027-01-01"
    });
    expect(result).toEqual({
      rateBps: 800,
      taxVnd: 80_000,
      policyVersion: "digital-vat-8"
    });
  });

  it("leaves CONSULTING unchanged", () => {
    const result = policy.decide(1_000_000, {
      category: "CONSULTING",
      jurisdiction: "VN",
      taxPointDate: "2027-01-01"
    });
    expect(result.rateBps).toBe(1000);
    expect(result.taxVnd).toBe(100_000);
    expect(result.policyVersion).toBe("consulting-vat-10");
  });
});
~~~

Testing the exact effective date is vital. Testing only mid-month dates misses `<` vs. `<=` bugs or timezone shifts.

### 9.2. Historical snapshot immutability test

~~~typescript
it("old invoice snapshot does not recalculate under new policy", () => {
  const issuedInvoice: PriceSnapshot = {
    currency: "VND",
    subtotalVnd: 1_000_000,
    taxRateBps: 1000,
    taxVnd: 100_000,
    totalVnd: 1_100_000,
    taxPolicyVersion: "digital-vat-10",
    taxPointDate: "2026-12-31"
  };

  // Presenter strictly reads the issued snapshot.
  const rendered = {
    subtotalVnd: issuedInvoice.subtotalVnd,
    taxVnd: issuedInvoice.taxVnd,
    totalVnd: issuedInvoice.totalVnd,
    policyVersion: issuedInvoice.taxPolicyVersion
  };

  expect(rendered).toEqual({
    subtotalVnd: 1_000_000,
    taxVnd: 100_000,
    totalVnd: 1_100_000,
    policyVersion: "digital-vat-10"
  });
});
~~~

This is a unit-level snapshot test. In production, test **reading persisted invoices through the persistence adapter** after the policy catalogue updates, proving presenters/reports never query active tables to recompute history.

### 9.3. Rounding and boundary-input tests

~~~typescript
describe("calculateTaxVnd", () => {
  it("preserves committed half-up rounding", () => {
    expect(calculateTaxVnd(1_000_000, 800)).toBe(80_000);
    expect(calculateTaxVnd(1_000_000, 1000)).toBe(100_000);
    expect(calculateTaxVnd(1, 5000)).toBe(1);
  });

  it("rejects invalid subtotal or rate", () => {
    expect(() => calculateTaxVnd(-1, 800)).toThrow();
    expect(() => calculateTaxVnd(100, -1)).toThrow();
    expect(() => calculateTaxVnd(100, 10_001)).toThrow();
    expect(() => calculateTaxVnd(1.5, 800)).toThrow();
  });
});
~~~

Rounding `1 × 50%` to 1 VND reflects **half-up**. If the real system uses half-even, line-level vs. total-level rounding, tests must follow actual specifications. Refactoring must **preserve legacy rounding** unless the new requirement explicitly changes it.

### 9.4. Contract tests for consumers

Beyond policy unit tests, verify:

| Consumer | Expectation | Suitable test |
| --- | --- | --- |
| Quote | New price by category/tax point | Application/service contract |
| Checkout | Uses validated snapshot or recalculates per quote contract | Integration/contract test |
| Renewal | Computes new cycle using new cycle's tax point | Job/use case test |
| Invoice | Reads issued amounts | Persistence + rendering test |
| Report | Aggregates tax snapshots without applying active rates | Query/report integration test |
| API | Returns rate/version if required by contract | API schema/consumer test |

Tests need not assert `TaxPolicy` implementation details. Consumer tests should assert **caller-observable behavior**, avoiding locking internal method call counts unless part of the contract.

## 10. Inspecting the change surface: are fewer edited places always better?

A new requirement can produce a multi-file diff for good reasons. Distinguish three metrics:

1. **Changed files**: count of modified files.
2. **Decision points**: count of places making the same business decision themselves.
3. **Ownership boundaries**: count of owners/contracts genuinely affected.

For example:

| Design | Changed files | VAT decision points | Assessment |
| --- | ---: | ---: | --- |
| Formula copied across 5 services | 5 | 5 | High risk |
| One TaxPolicy, added rule and 5 consumer tests | 6 | 1 | Potentially sound design |
| One giant TaxPolicy holding HTTP, SQL, PDF, email | 1–2 | Many responsibilities in one class | Poor despite fewer files |
| Well-owned TaxPolicy yet API lacks category | 4 | 1 | Multiple valid touchpoints; migration needed |

**File count is raw data, not a design verdict.** A new test file is not a duplicate rule. A migration adding a field is not a second tax decision. Conversely, a single huge file with consumer-specific `if` branches can still hold multiple hard-to-maintain decision sources.

### 10.1. Change surface by owner

| Owner | What authority do they hold? | Potential CR-27 impact |
| --- | --- | --- |
| Product/tax policy owner | Scope, rates, effective dates | Approves new rule |
| Pricing domain | Policy application and rounding | Often unchanged if contract suffices |
| API boundary | Parsing category/date | Changes if inputs were missing |
| Persistence | Saving snapshots/versions | Migration if columns were missing |
| Invoice/report | Retaining and reading history | Tests; code edits if currently recalculating |
| Operations | Loading policies, rollback, audit | Runbook/config process if applicable |

A good design lets **each owner change what they own**. It does not force a requirement to touch only one owner; a new policy still requires approval, storage, and proper communication.

## 11. Signs the prior refactor did not solve the root cause

### 11.1. The formula still appears in multiple consumers

If the new code has:

~~~typescript
// Inside QuoteService
const tax = Math.round(subtotal * 0.10);

// Inside RenewalJob
const tax = Math.round(subtotal * 0.10);

// Inside InvoicePresenter
const tax = Math.round(subtotal * 0.10);
~~~

the rule still lacks a single owner. Changing `10%` to `8%` in config while each place still multiplies and rounds locally may **deduplicate the rate without deduplicating the algorithm**.

### 11.2. Callers select the policy themselves

`if (category === "DIGITAL" && date >= ...)` appearing in Quote, Checkout, and Renewal signals **dispersed effective-date rules**. Callers should supply an explicit context while the policy selects the rule.

### 11.3. Presenters recalculate instead of presenting snapshots

If `InvoicePresenter` reads the current policy to compute VAT, old invoices shift whenever the catalogue updates. This is a **historical-data boundary bug**, not just duplication.

### 11.4. TaxPolicy became a God Object

If `TaxPolicy` loads customers, queries DBs, calls billing gateways, writes invoices, and renders PDFs, it has absorbed too many responsibilities. A policy can have collaborators, yet **business decisions and I/O** must stay separated.

### 11.5. Each consumer maintains its own adapter for the same data

If each service maps `DIGITAL`, jurisdiction, and tax date from different DTOs independently, mapping drift remains risky. A shared boundary mapping or explicit schema/contract may help, yet avoid overly generic adapters if APIs carry different semantics.

### 11.6. Nobody knows who handles missing policies

If missing a rule causes the system to default to 0%, default to 10%, or skip tax, missing policies are masked by fallbacks. Have **explicit errors, metrics, and handling workflows** instead of fabricating plausible-looking totals.

## 12. When one change still touches many places: is it Shotgun Surgery?

### Scenario A — Adding DIGITAL category to a legacy system

Previously there was no `category` field. To apply the policy accurately, we must add `category` to model/DB, migrate legacy rows, parse `category` from APIs/commands, pass it to `TaxPolicy`, validate at runtime, and test uncategorized records.

This can be a **valid data-model change**. Many files change, yet each plays a distinct role; there is insufficient evidence for Shotgun Surgery.

### Scenario B — Adding a new rate requires editing every formula

`TaxPolicy` exists, yet Quote/Checkout/Invoice/Report each keep their own formulas and rate selection. This means **multiple decision sources** and very likely Shotgun Surgery.

### Scenario C — Issuing invoices requires historical data migration

Legacy schemas did not store `taxPolicyVersion`; new audit rules require provenance. Controlled migrations, backfills, and workflows for missing metadata may be needed. Touching multiple storage/read layers **can be legitimate**, because the historical contract is being upgraded.

**Conclusion:** judge by **reasons to change and ownership**, not a fixed file count.

## 13. Measuring design quality with a new requirement

| Metric | How to collect | How to interpret |
| --- | --- | --- |
| Places containing VAT formulas | Search source and review logic | Aim for a single decision source |
| Branches selecting rates by date | Search related `if/switch` | Aim to centralize in policy |
| Consumers requiring logic edits | Cross-check diffs and ownership | Reduce repeated logic edits, not necessarily all file edits |
| Contract tests needing updates | Test reports | Legitimately rises when contracts expand |
| Quote/checkout/invoice discrepancy bugs | Defect/incident history | Assess actual consistency |
| Releases missing one consumer | Reviews/incidents | Signal of change propagation |
| Reverse dependencies into adapters | Dependency analysis | Check if domain knows vendors/APIs |
| Sites selecting policy versions | Code search/review | Aim for one clear rule owner |
| Time to locate edit sites | Reviews/maintenance exercises | Measures cognitive overhead |

There is no universal threshold like "must touch exactly one file" or "all consumer tests must pass unmodified." Measure **decision sites** and **places changing semantically identical logic**, comparing across multiple changes.

### 13.1. Try a second change to avoid overfitting

One refactor might coincidentally fit CR-27 without handling other change axes. Next, test an independent requirement such as adding currency, adding service tiers, changing rounding, adding verified tax-exempt statuses, or changing API response formatting without changing tax policy.

You do not need to implement all of them. A **specification-based walkthrough** checks whether the design placed owners and boundaries accurately. If every case forces adding an `if` across all consumers, the abstraction may still fall short.

### 13.2. Avoid over-engineering just to pass the test

Do not build a `UniversalPolicyEngine`, plugin registry, rule DSL, or multi-layer framework just so CR-27 touches one line. A balanced design has `TaxPolicy`, explicit inputs, versions/effective dates, historical snapshots, and consumer tests. Expand into a complex engine only when real rules, owners, and operations demand it; otherwise you invite **Speculative Generality** and new Middle Men.

## 14. Related refactoring techniques

| Technique | When to use | Role in this lesson |
| --- | --- | --- |
| **Extract Function** | A pure calculation repeats | Centralize rounding/tax formula |
| **Move Method** | Decision sits on the wrong owner | Move rate selection into `TaxPolicy` |
| **Extract Class** | A group of data and behavior holds a distinct responsibility | Create `TaxPolicy`/`PricingCalculator` |
| **Replace Conditional with Polymorphism** | Multiple genuinely distinct strategies exist | Use only when policies share an honest common contract |
| **Introduce Parameter Object** | Related parameters consistently travel together meaningfully | Create `TaxContext` |
| **Encapsulate Record** | Callers read/mutate raw fields directly | Protect `PriceSnapshot` or policy definitions |
| **Replace Magic Number with Symbolic Constant/Policy Data** | Rates are hardcoded | Move rates into owned policy versions |
| **Separate Query from Modifier** | Reading snapshots mixes with mutating state | Separate invoice read models from commands |
| **Introduce Gateway/Adapter** | External APIs speak different dialects | Isolate config/policy storage or payment providers |
| **Replace Data Value with Object** | Rates, money, or dates risk unit confusion | Guard semantics and validation |

Never apply a technique merely because its name appears on a list. Every technique needs **a symptom, a target, and protective tests**.

## 15. Pitfalls when using change requests to evaluate design

### Pitfall A — Picking a change that is too trivial

If the request only edits one UI label, it will not exercise pricing, persistence, or policy boundaries. Choose a change representative of **the axis of responsibility being refactored**.

### Pitfall B — Picking the exact requirement used to design the refactor

If you just refactored to centralize 10% VAT and then test by changing 10% to 8%, results look helpful yet easily **overfit**. Add a new dimension such as category or effective date to verify whether the contract generalizes cleanly across business needs.

### Pitfall C — Counting files and jumping to conclusions

Adding migrations, tests, and API fields is legitimate. A single `BillingManager` file with 40 consumer-specific branches can still be a bad design.

### Pitfall D — Leaving tax-point date ambiguous

If Quote uses creation date, Checkout uses payment date, and Invoice uses issue date without an explicit spec, dispersed edits may reflect **business ambiguity** rather than pure architectural error. Clarify the tax point before coding.

### Pitfall E — Recalculating historical invoices

Presenters or reports calling the current policy mutate old invoices. Preserve **snapshots, policy versions, and provenance** per contract.

### Pitfall F — Testing only the happy path

Testing one day after the effective date misses boundary bugs. Test before, on, and after the date, other categories, missing rates, and invalid inputs.

### Pitfall G — Dumping everything into one TaxService

Centralizing formulas while pulling persistence, HTTP, rendering, and emails into one class creates a new Large Class. Keep application/domain/infrastructure boundaries intact.

### Pitfall H — Using mutable unversioned config

One request could calculate subtotal under an old policy and downstream values under a new policy if config changes mid-flow. Use **a consistent policy snapshot/version** per pricing evaluation.

### Pitfall I — Ignoring already-issued quotes

A quote may lock prices for a validity window. Do not apply a new rate automatically at checkout if a quote contract has not expired. Distinguish **indicative quotes, binding quotes, and issued invoices**.

### Pitfall J — Sharing a policy while each consumer builds TaxContext differently

One caller passes `DIGITAL`, another `CONSULTING`; one takes the date from the service period, another from a local clock. A single owner cannot help if **input contexts are untrustworthy or inconsistent**.

### Pitfall K — Ignoring external consumers

SDKs, report exports, scheduled jobs, or plugins may rely on legacy interfaces. Refactoring must verify compatibility, not merely search internal call sites.

### Pitfall L — Changing business rules inside the refactoring PR

Changing rates, rounding, and subtotals simultaneously obscures whether regressions came from code moves or business changes. Preserve old behavior during refactoring, then apply CR-27 with independent tests.

### Pitfall M — Over-tight internal tests

Tests asserting `QuoteService` must call a specific helper in a specific order—when not part of the contract—make refactoring brittle. Test **caller-observable outputs, errors, side effects, and snapshots**.

### Pitfall N — Assuming every change must be merged

If tax policies vary sharply by country and some services mean different things, a policy object may need to delegate to specialized policies. Keep independently owned boundaries; avoid artificial uniformity.

## 16. Connection to other code smells in the module

| Code smell | Symptom when verifying a new request | Diagnostic question |
| --- | --- | --- |
| **Duplicate Code** | VAT formula still appears across multiple consumers | Do they share algorithm and policy version? |
| **Feature Envy** | Presenter or job reads many `TaxContext` fields to calculate itself | Does the decision belong in `TaxPolicy`? |
| **Long Method** | One function handles effective dates, categories, rounding, persistence, and rendering | Are multiple responsibilities mixed? |
| **Large Class** | `TaxService` holds rules, DB, API, email, and reports | Are multiple owners/reasons to change present? |
| **Shotgun Surgery** | Adding a new rule requires editing multiple decision sources | Which edit sites duplicate logic vs. legitimate boundaries? |
| **Middle Man** | Wrappers merely forward to `TaxPolicy` | Do they protect real contracts or boundaries? |
| **Inconsistent Interfaces** | Consumers receive price results with mismatched semantics | Are drafts, pending states, quotes, and invoices conflated? |
| **Parallel Inheritance Hierarchies** | Each tax category spawns matching calculator/presenter/validator classes | Are those axes truly independent? |
| **Global Data** | Singleton holds mutable current tax rate or tenant | Can policy snapshots leak across requests? |
| **Speculative Generality** | Building a rule engine for one simple change | Is there genuine operational demand and rule volume? |

A new requirement can expose **multiple smells simultaneously**. Never assume every multi-file diff is Shotgun Surgery; diagnose each issue and choose the minimal-impact fix.

## 17. Exercises: using change requests to test a design

For each scenario, create a **predicted change table**, classify legitimate touchpoints vs. dispersed-decision risks, and propose tests.

### Scenario A — Changing VAT for DIGITAL from an effective date

`TaxPolicy` already accepts category, jurisdiction, and tax-point date and returns policy version. Invoices persist snapshots.

**Hint:** add the rule and boundary tests. Quote/checkout/renewal keep using the same contract; old invoices read snapshots. If presenters need formula edits, investigate misplaced tax logic.

### Scenario B — Adding a new category when API lacks the field

Requirement adds `EDUCATION` service; current data supports only `DIGITAL/CONSULTING`.

**Hint:** API/schema/parser/migration may need updates because the system lacked the category concept. These are legitimate touchpoints. Afterward, the policy decides rates in one place rather than adding rate branches per consumer.

### Scenario C — Old invoices shift when policy updates

`InvoicePresenter` computes `tax = subtotal × currentRate` from the active catalogue.

**Hint:** presenters must never recalculate history. Save snapshot/rate/version at issuance and read them back; test after active policy updates.

### Scenario D — Quotes held valid for 7 days

A quote is created before the effective date, and the customer checks out after the effective date. Product Owner has not clarified whether quotes lock rates.

**Hint:** this is a semantic blocker; do not guess. Clarify quote binding/expiry/tax-point rules, then test both within-validity and expired cases.

### Scenario E — Adding certificate-based tax exemption

Verified organizations qualify for tax exemption after document approval.

**Hint:** requires a new capability and certificate data, not sprinkling `if (isExempt)` across consumers. Identify verification, validity, revocation, auditing owners, and how the policy decides; test expired, unverified, and revoked certificates.

### Scenario F — Reports need revenue breakdown by rate

Finance wants total tax grouped by policy version.

**Hint:** reports may need to read `taxRateBps` and `taxPolicyVersion` from snapshots. Indexes/queries/schemas may be needed if missing; never call active `TaxPolicy` to reconstruct history.

### Scenario G — Switching rounding from half-up to half-even

The team wants to update rounding rules for all new transactions.

**Hint:** this is an algorithmic semantic change, not just a rate change. Centralize rounding policy and versioning, test exact half-unit values, and protect old invoices.

### Scenario H — A country with a completely different tax policy

A new jurisdiction computes multi-component taxes and requires exchange rates.

**Hint:** do not cram booleans into the existing `TaxPolicy`. Evaluate jurisdiction-specific policies/capabilities, exchange-rate dependencies, and timing; use Strategy only when genuinely distinct algorithms fit a shared contract.

### Scenario I — TaxPolicy called directly from every controller

Each controller builds `TaxContext` itself and calls the policy.

**Hint:** the decision may be centralized while orchestration/context construction is duplicated. Check whether an application pricing use case should own input construction and snapshots, keeping controllers free of domain-policy details.

### Scenario J — Adding a rule forces updating all consumer tests

No consumer runtime code changed, yet all contract tests re-ran and several expected outputs updated.

**Hint:** that alone is not Shotgun Surgery. Tests provide regression evidence; distinguish updating expected behavior per requirement from editing duplicated implementations.

## 18. Verification record template

~~~text
Change request:
- CR-27: DIGITAL/VN 8% VAT from effective date
- Already-issued invoices retain snapshots

Confirmed specification:
- Tax point date:
- Category/jurisdiction:
- Effective date:
- Rounding:
- Quote validity:
- Historical invoice behavior:

Post-refactor design:
- Rule owner:
- Pricing contract:
- Snapshot fields:
- Consumers:

Pre-coding prediction:
- Files/modules to edit:
- Reason per site:
- Tests to add/run:
- Boundaries that must not recalculate:

Actual implementation:
- Files/modules modified:
- Unexpected edit sites:
- Reasons and owners:
- Duplicated logic or caller-side decisions found:

Outcome:
- PASS / CONDITIONAL / FAIL / INSUFFICIENT EVIDENCE
- Evidence:
- Remaining risks:
- Next refactoring step:
~~~

This template aids code review because teammates can inspect **reasoning and evidence**, rather than trusting a bare claim that "refactoring is done."

## 19. Workflow for real projects

1. **Pick a representative change** along the recently refactored responsibility axis; prefer a requirement not used as the original design example.
2. **Clarify the specification**: scope, effective date, owner, data, postconditions, errors, and history.
3. **Predict the change surface** before editing: logic owner, boundaries, persistence, APIs, consumers, and tests.
4. **Trace dependencies** from inputs to decisions, outcomes, snapshots, and consumers.
5. **Make small edits** by owner; avoid fixing formulas inside callers.
6. **Log every unexpected edit site** and its reason; revise hypotheses when missing boundaries surface.
7. **Run appropriate tests**: policy unit tests, consumer contracts, integration, persistence, concurrency, and API compatibility where affected.
8. **Compare prediction vs. reality**: which edits were duplicated logic, and which were legitimate contract changes?
9. **Verify snapshots and versions**: is historical data untouched, and do new requests use the right policy?
10. **Record a confidence-qualified verdict**: pass, conditional pass, fail, or insufficient evidence.
11. **Pick the next refactoring step** based on root causes; stop splitting classes once current boundaries hold.

Never invent fake requirements just to "prove" an architecture. Use **a real confirmed business requirement**, or a walkthrough reviewed by the business owner if none sits in the backlog. Never deploy hypothetical tax changes on production data just to measure architecture.

## 20. Final checklist

- [ ] Does the new requirement have **clear scope, owner, effective timing, and postconditions**?
- [ ] Did I predict edit points **before modifying code**?
- [ ] Do modified files each have their own reason, or are they implementing the same business decision?
- [ ] Is there one clear **rule source** with consumers using contracts?
- [ ] Are APIs, controllers, jobs, and presenters avoiding choosing policies or recalculating formulas locally?
- [ ] Does the tax/pricing context carry needed category, jurisdiction, date, and version?
- [ ] Is the tax-point date determined per spec rather than reading arbitrary clocks everywhere?
- [ ] Do issued invoices hold snapshots sufficient to stay invariant under active policy changes?
- [ ] Are quote binding/expiry and checkout behaviors explicitly defined?
- [ ] Do tests cover before, on, and after effective date as well as unchanged categories?
- [ ] Do tests verify rounding, invalid inputs, missing policies, and versions?
- [ ] Do consumer tests guard quote, checkout, renewal, invoice, and report contracts?
- [ ] Do touchpoints like migrations/API fields have valid reasons and clear owners?
- [ ] Is there metric/incident/review evidence on rule-site counts or missed-update bugs?
- [ ] Did the refactor avoid turning duplication into a **God Object**, giant switch, or global mutable state?
- [ ] Do new edit sites preserve public APIs, historical data, transactions, and concurrency?
- [ ] Is the verdict based on **real change requests, predictions, and comparisons**, not merely file/LOC counts?

**Key takeaway:** To verify whether a refactor truly reduced **Shotgun Surgery**, test the design with a new change request. **Predict where edits should land before coding**, identify owners and contracts, then compare against diffs, tests, and historical data. A sound design does not force every requirement into a single file; it ensures **every touchpoint has its own distinct reason**, while a single business rule is never re-decided in multiple places. If a new change still forces editing the same formula across consumers, the refactor has not addressed the root cause. If adding API fields, migrations, or tests is needed because contracts genuinely expanded, that can be the right change. Judge by **responsibilities, behavior, and evidence**, not by chasing smaller file counts.

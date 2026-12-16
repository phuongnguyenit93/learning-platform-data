# Identifying Shared Invariants and Shared Lifecycle of a Data Group

**Data Clumps** are a signal that multiple values frequently appear together in function parameters, class properties, return structures, or data-passing flows. Simply seeing three parameters of the same type appear multiple times is not enough to conclude there is a *code smell*. The more important question is: **do these values together form one concept, need shared invariants protected, and get created, modified, and used within a single lifecycle?**

In the **Data Clumps** chapter of the Code Smell module, you learn how to answer that question from code, tests, and business context. When a clump is truly meaningful, grouping it at the right boundary can reduce duplication, prevent inconsistent data, and lower the risk of *Shotgun Surgery*. When values only sit next to each other by coincidence, forcing them into a class can introduce new coupling. Like Long Method, Large Class, Duplicate Code, or Feature Envy, Data Clumps are a **signal to investigate**, not an automatic refactoring command.

This lesson focuses on three capabilities: identifying **group invariants**, distinguishing a **value's lifecycle** from the **owning entity's lifecycle**, and selecting a refactoring with evidence of preserved behavior.

## 1. What Do Shared Invariants and Shared Lifecycle Mean?

Suppose promotional campaign code continuously passes three values:

```ts
minAmountMinor: number
maxAmountMinor: number
currency: string
```

The three fields describe the **eligible order value range for a campaign**, expressed in minor currency units. Questions that cannot be answered by inspecting a single field in isolation:

- Can `minAmountMinor` exceed `maxAmountMinor`?
- If `currency` is USD, should both numbers be interpreted in cents or dollars?
- If a requirement changes the range from 100–200 to 300–500, can each bound be updated at two separate times?
- Once a campaign is published, who has permission to change the eligibility range?

A **shared invariant** is a condition that must hold for the *combination* of components—such as `0 <= minAmountMinor <= maxAmountMinor`, both numbers being safe integers, and both sharing the **same currency**. Checking each `number` individually is not enough, because min and max can each be valid on their own while their ordering is nonsensical.

A **shared lifecycle** needs to be examined at least at two levels:

1. **Lifecycle of the grouped value:** a range is created once min, max, and currency are all present; a valid range change produces **a new range**; there is never a half-old, half-new state.
2. **Lifecycle of the owning subject:** a campaign starts in `draft`, can have its range changed while in draft, then transitions to `published` and forbids further range edits. The range exists **inside** the campaign; it does not decide on its own whether the campaign is published.

Do not confuse the two levels: `min`, `max`, and `currency` share a lifecycle as **a value**; `campaign.status` has its own lifecycle as **an entity's state**. Stuffing `status` into `AmountRange` merely because the fields sit in the same table splits responsibilities incorrectly.

| Observation | Shared Invariant? | Shared Lifecycle? | Initial Assessment |
| --- | --- | --- | --- |
| Minimum, maximum, and currency of a price range | Yes: bound order, unit, value domain | Yes: replace entire range together | Good value object candidate |
| Customer name and `lastLoginAt` in a report | No clear combined rule | Name and last login change independently | Insufficient evidence to form a domain object |
| Latitude and longitude of a location | May need domain and coordinate-pair validation | Usually created/updated together as a position | Can be `GeoPoint` if used widely |
| `customerId` and `orderId` in logs | Not necessarily a pair invariant | IDs exist independently | Co-occurrence does not automatically create a business clump |

## 2. Establishing the Business Contract Before Restructuring

The running example uses TypeScript. To focus on identifying and extracting Data Clumps, the campaign has an intentionally simple contract:

1. Supports only two currency codes: `VND` and `USD`. Amounts are **non-negative integers in minor currency units** (VND in dong, USD in cents), within JavaScript's safe integer range.
2. The range is **inclusive at both ends**: `minAmountMinor <= orderValueMinor <= maxAmountMinor`; min equal to max is allowed.
3. An order with a valid currency that **differs from the range's currency** returns `false` when checking eligibility, without automatic currency conversion.
4. A campaign starts in `draft`. The range can be changed only in `draft`; calling `publish()` moves it to `published`. Re-publishing or editing after publish is disallowed.
5. Creating/updating a range with invalid data must throw before writing state; a failed change leaves the old range intact.

These are **assumptions for the example**, not rules for every campaign. Real systems may allow edits after publishing, store versions, allow unbounded upper limits, or enforce country-dependent money limits. Those choices must be confirmed against business requirements and tests.

Types and validation helpers used for the before/after illustration:

```ts
type Currency = "VND" | "USD";
type CampaignStatus = "draft" | "published";

type RangeSnapshot = Readonly<{
  minAmountMinor: number;
  maxAmountMinor: number;
  currency: Currency;
}>;

function parseCurrency(raw: string): Currency {
  if (raw !== "VND" && raw !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }
  return raw;
}

function requireMinorUnits(value: number): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_AMOUNT");
  }
}

function validateRange(
  minAmountMinor: number,
  maxAmountMinor: number,
  rawCurrency: string
): Currency {
  const currency = parseCurrency(rawCurrency);
  requireMinorUnits(minAmountMinor);
  requireMinorUnits(maxAmountMinor);
  if (minAmountMinor > maxAmountMinor) {
    throw new Error("MIN_EXCEEDS_MAX");
  }
  return currency;
}
```

The `validateRange` helper supports introducing the technique across both versions. In real running code, **before refactoring this helper may not exist yet**: checks are often copied across multiple places. In that case, centralizing checks must be accompanied by tests to avoid altering error ordering or missing valid business variants.

## 3. Before Refactoring: Three Fields Traveling Together Across APIs

```ts
class CampaignBefore {
  private status: CampaignStatus = "draft";
  private minAmountMinor: number;
  private maxAmountMinor: number;
  private currency: Currency;

  constructor(
    readonly id: string,
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ) {
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    this.minAmountMinor = minAmountMinor;
    this.maxAmountMinor = maxAmountMinor;
    this.currency = currency;
  }

  configureRange(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): void {
    this.requireDraft();
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    this.minAmountMinor = minAmountMinor;
    this.maxAmountMinor = maxAmountMinor;
    this.currency = currency;
  }

  matchesOrderValue(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    const currency = parseCurrency(rawCurrency);
    requireMinorUnits(orderValueMinor);
    return (
      currency === this.currency &&
      orderValueMinor >= this.minAmountMinor &&
      orderValueMinor <= this.maxAmountMinor
    );
  }

  getRangeSnapshot(): RangeSnapshot {
    return {
      minAmountMinor: this.minAmountMinor,
      maxAmountMinor: this.maxAmountMinor,
      currency: this.currency,
    };
  }

  getStatus(): CampaignStatus {
    return this.status;
  }

  publish(): void {
    this.requireDraft();
    this.status = "published";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("CAMPAIGN_NOT_DRAFT");
    }
  }
}

function formatRangeLabelBefore(
  minAmountMinor: number,
  maxAmountMinor: number,
  currency: string
): string {
  validateRange(minAmountMinor, maxAmountMinor, currency);
  return `${minAmountMinor}–${maxAmountMinor} ${currency}`;
}
```

Even when the old class validates thoroughly, the three fields and their rules still appear in the constructor, `configureRange`, `getRangeSnapshot`, and the formatting function. If a new use case "order amount falls within range" is added, callers might pass three separate arguments, forget the currency, or swap the two bounds (both are `number`). This is an **API and knowledge-leakage risk**, not necessarily an existing bug.

Distinguish observable issues from speculative consequences:

| Signal | Evidence in the Example | Risk to Verify in Real Projects |
| --- | --- | --- |
| Values always travel as a set | Three parameters repeat in constructor, setter, and formatter | Does any call site omit a value or swap parameters? |
| Rules apply to the whole group | `validateRange` needs min and max together | Does any code edit fields one by one, creating nonsensical intermediate ranges? |
| Data is treated as one idea | `getRangeSnapshot` returns all three fields | Are consumers duplicating validation logic? |
| Mutation boundary depends on state | `requireDraft()` lives in `CampaignBefore` | Who should decide when the range can change? |

The `RangeSnapshot` object currently is only a **data shape at the return boundary**; it has no constructor protecting invariants, so a caller can still construct an invalid snapshot. Having an object literal does not mean rules are encapsulated.

## 4. After Refactoring: One Value Owning the Clump's Invariants

An appropriate direction is **Introduce Parameter Object** combined with **Replace Primitive with Object**: create `AmountRange` holding min, max, currency, and the protective rules. We use an *immutable value object*: once validly constructed, min, max, or currency on that instance cannot be altered individually.

```ts
class AmountRange {
  private constructor(
    readonly minAmountMinor: number,
    readonly maxAmountMinor: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static create(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): AmountRange {
    const currency = validateRange(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    return new AmountRange(
      minAmountMinor, maxAmountMinor, currency
    );
  }

  includes(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    const currency = parseCurrency(rawCurrency);
    requireMinorUnits(orderValueMinor);

    return (
      currency === this.currency &&
      orderValueMinor >= this.minAmountMinor &&
      orderValueMinor <= this.maxAmountMinor
    );
  }

  snapshot(): RangeSnapshot {
    return {
      minAmountMinor: this.minAmountMinor,
      maxAmountMinor: this.maxAmountMinor,
      currency: this.currency,
    };
  }
}
```

`AmountRange.create` prevents creating a range where min exceeds max or with an unsupported currency. `includes` immediately knows the range's currency unit and rejects invalid amounts. Users no longer carry individual fields through many functions and remember shared checks themselves.

`Object.freeze(this)` blocks reassignment of the three primitive fields in JavaScript at runtime under normal conditions; `readonly` lets TypeScript catch writes at compile time. If the object later holds arrays, nested objects, or mutable dates, copying/deep immutability must be revisited; `Object.freeze` only freezes the object directly.

### The Old Class Still Retains Lifecycle Policy

```ts
class CampaignAfter {
  private status: CampaignStatus = "draft";
  private range: AmountRange;

  constructor(
    readonly id: string,
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ) {
    this.range = AmountRange.create(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
  }

  configureRange(
    minAmountMinor: number,
    maxAmountMinor: number,
    rawCurrency: string
  ): void {
    this.requireDraft();
    const replacement = AmountRange.create(
      minAmountMinor, maxAmountMinor, rawCurrency
    );
    // Replace the whole group only after the new object is created successfully.
    this.range = replacement;
  }

  matchesOrderValue(
    orderValueMinor: number,
    rawCurrency: string
  ): boolean {
    return this.range.includes(orderValueMinor, rawCurrency);
  }

  getRangeSnapshot(): RangeSnapshot {
    return this.range.snapshot();
  }

  getStatus(): CampaignStatus {
    return this.status;
  }

  publish(): void {
    this.requireDraft();
    this.status = "published";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("CAMPAIGN_NOT_DRAFT");
    }
  }
}

function formatRangeLabelAfter(range: AmountRange): string {
  return `${range.minAmountMinor}–${range.maxAmountMinor} ${range.currency}`;
}
```

In `CampaignAfter`, **the existing public API still accepts primitive parameters**, so callers do not have to change all at once. Internally, however, the three fields are replaced by a single `AmountRange` reference. When migrating other callers in a controlled manner, APIs can be designed to accept `AmountRange` directly if it adds real value and contracts allow.

For the formatter, compare:

```ts
const labelBefore = formatRangeLabelBefore(100_000, 500_000, "VND");

const allowedRange = AmountRange.create(100_000, 500_000, "VND");
const labelAfter = formatRangeLabelAfter(allowedRange);

console.log(labelBefore); // "100000–500000 VND"
console.log(labelAfter);  // "100000–500000 VND"
```

This is where collaboration becomes clear: `CampaignAfter` owns and replaces the **entire** `AmountRange`; `AmountRange` owns intrinsic validation; the formatter merely reads a validated value. There is no back-reference from `AmountRange` to the campaign.

### Dependency Structure After Change

```mermaid
classDiagram
    class CampaignAfter {
      -status: CampaignStatus
      -range: AmountRange
      +configureRange(min,max,currency)
      +matchesOrderValue(value,currency)
      +publish()
      +getRangeSnapshot()
    }
    class AmountRange {
      +minAmountMinor: number
      +maxAmountMinor: number
      +currency: Currency
      +create(min,max,currency)
      +includes(value,currency)
      +snapshot()
    }
    CampaignAfter "1" *-- "1" AmountRange : owns current value
```

Composition in the diagram represents **ownership of the current value** at the model level. An immutable `AmountRange` can also be safely shared as a value in other contexts; the diagram does not require each value to have an ID, database table, or independent lifecycle.

## 5. Reading "Shared Lifecycle" Through States and Mutation Timing

Drawing a state transition table avoids wrongly inferring that any data group created together needs an independent entity:

| Event | `Campaign` | `AmountRange` | What Must Be Protected |
| --- | --- | --- | --- |
| Create campaign | `draft` | Creates a valid range | Never allow min greater than max |
| Change policy while draft | Stays `draft` | Creates new range and swaps reference | Never expose an intermediate state between edits |
| Enter invalid range | Stays `draft` | Keeps old range | Never update halfway |
| Publish | Transitions to `published` | Keeps range value | Never lose published configuration |
| Request edit after publish | Stays `published` | Unchanged | Error `CAMPAIGN_NOT_DRAFT` |
| Delete/archive campaign in real system | Per product policy | Value follows owner or historical record | Do not assume all audit data should be deleted |

An example event sequence:

```text
Campaign draft
  └─ AmountRange(100000, 500000, VND)
            │
      configureRange(200000, 600000, VND)
            ▼
Campaign draft
  └─ AmountRange(200000, 600000, VND)
            │
          publish()
            ▼
Campaign published
  └─ AmountRange(200000, 600000, VND) (unchanged)
```

Ask further questions about **when data is used**, not just when it is created: when `currency` changes, do the two bounds retain the same meaning? If campaigns are versioned, does an old version's range need to be preserved for orders that already applied that policy? If a range is shared across campaigns, can editing one campaign mutate the shared object? Those answers determine whether the value object should be immutable, whether historical snapshots are needed, or whether an independent entity with an ID is actually required.

### Group Invariants Differ from Owning Entity Rules

**Invariant of `AmountRange`:** min and max are valid, same currency, min does not exceed max. This holds everywhere an `AmountRange` is created.

**Rule of `Campaign`:** change range only while `draft`. This rule needs to know the campaign's `status`, so it lives in `Campaign`. Giving `AmountRange` knowledge of campaign status makes the value object depend back on its owner; responsibility scope gets stretched unnecessarily.

If there is a constraint such as "campaign maximum must not exceed organization-wide budget limit", determine who owns the budget, when validation runs, and whether the check requires a transaction. Do not push cross-entity rules into `AmountRange` merely because it reads `maxAmountMinor`.

## 6. Characterization Tests: Protecting Outputs and Lifecycle

For legacy code lacking tests, *characterization tests* record existing behavior. We run **the exact same suite** against `CampaignBefore` and `CampaignAfter`, with expected outcomes defined by the example's rules. The TypeScript test snippets below use Vitest; they can sit alongside the earlier declarations or import from the appropriate module.

```ts
import { describe, expect, it } from "vitest";

for (const Campaign of [CampaignBefore, CampaignAfter]) {
  describe(Campaign.name, () => {
    it("accepts exact bounds and rejects outside range", () => {
      const campaign = new Campaign(
        "campaign-1", 100, 500, "VND"
      );

      expect(campaign.matchesOrderValue(100, "VND")).toBe(true);
      expect(campaign.matchesOrderValue(500, "VND")).toBe(true);
      expect(campaign.matchesOrderValue(99, "VND")).toBe(false);
      expect(campaign.matchesOrderValue(501, "VND")).toBe(false);
      expect(campaign.matchesOrderValue(250, "USD")).toBe(false);
    });

    it("allows a single-point range and zero amount", () => {
      const campaign = new Campaign(
        "campaign-2", 0, 0, "USD"
      );
      expect(campaign.matchesOrderValue(0, "USD")).toBe(true);
      expect(campaign.matchesOrderValue(1, "USD")).toBe(false);
    });

    it("rejects invalid range on creation", () => {
      expect(() => new Campaign("x", 501, 500, "VND"))
        .toThrow("MIN_EXCEEDS_MAX");
      expect(() => new Campaign("x", -1, 500, "VND"))
        .toThrow("INVALID_AMOUNT");
      expect(() => new Campaign("x", 0, 500, "EUR"))
        .toThrow("UNSUPPORTED_CURRENCY");
    });

    it("failed update does not change current range", () => {
      const campaign = new Campaign(
        "campaign-3", 100, 500, "VND"
      );
      const initial = campaign.getRangeSnapshot();

      expect(() => campaign.configureRange(600, 500, "VND"))
        .toThrow("MIN_EXCEEDS_MAX");
      expect(campaign.getRangeSnapshot()).toEqual(initial);

      campaign.configureRange(200, 600, "USD");
      expect(campaign.getRangeSnapshot()).toEqual({
        minAmountMinor: 200,
        maxAmountMinor: 600,
        currency: "USD",
      });
      expect(campaign.matchesOrderValue(400, "USD")).toBe(true);
      expect(campaign.matchesOrderValue(400, "VND")).toBe(false);
    });

    it("locks range changes after publishing", () => {
      const campaign = new Campaign(
        "campaign-4", 100, 500, "VND"
      );
      campaign.publish();
      const snapshot = campaign.getRangeSnapshot();

      expect(campaign.getStatus()).toBe("published");
      expect(() => campaign.configureRange(0, 999, "VND"))
        .toThrow("CAMPAIGN_NOT_DRAFT");
      expect(() => campaign.publish())
        .toThrow("CAMPAIGN_NOT_DRAFT");
      expect(campaign.getRangeSnapshot()).toEqual(snapshot);
    });

    it("rejects orders with invalid amount or currency", () => {
      const campaign = new Campaign(
        "campaign-5", 100, 500, "VND"
      );
      expect(() => campaign.matchesOrderValue(-1, "VND"))
        .toThrow("INVALID_AMOUNT");
      expect(() => campaign.matchesOrderValue(300, "EUR"))
        .toThrow("UNSUPPORTED_CURRENCY");
    });
  });
}

describe("AmountRange as a standalone value", () => {
  it("cannot mutate half a range via snapshot", () => {
    const range = AmountRange.create(100, 500, "VND");
    const snapshot = range.snapshot();
    (snapshot as { minAmountMinor: number }).minAmountMinor = 900;

    expect(range.minAmountMinor).toBe(100);
    expect(range.maxAmountMinor).toBe(500);
    expect(Object.isFrozen(range)).toBe(true);
  });

  it("formatter keeps identical label output", () => {
    expect(formatRangeLabelBefore(100, 500, "USD"))
      .toBe("100–500 USD");
    expect(
      formatRangeLabelAfter(AmountRange.create(100, 500, "USD"))
    ).toBe("100–500 USD");
  });
});
```

The test "failed update does not change current range" is especially important: the failure involves both min and max, so editing one field at a time before checking can create an invalid intermediate state. Both before and after versions here validate before writing; the after version **expresses that policy directly via an atomically replaced value**.

These test cases do not prove the two designs are equivalent under all JavaScript payloads, concurrent operations, or database integrations. In a real system, also test historical data, public APIs, serialization, error paths, and update concurrency. Do not alter numeric handling, boundary conditions, or public errors just because one design version looks cleaner.

## 7. Evaluating Whether a Group Truly Shares a Lifecycle

Not every set of co-occurring fields shares a lifecycle. Look at these indicators:

| Question | If "Yes" | If "No" |
| --- | --- | --- |
| Do fields form an accurately nameable concept? | Consider `AmountRange`, `DateInterval`, `GeoPoint` | May just be a parameter set serving a single report |
| Does one field's validity depend on another? | Put pair/group invariant in one place | Can use separate value types |
| Must multiple fields change as **one operation**? | Prefer factory and atomic replacement | Avoid forcing independent parts to update together |
| Does the same group appear across APIs for the same idea? | Parameter object can reduce repetition and swapped arguments | Do not merge just because fields sit next to each other |
| Do fields share an owner and rules on when they can change? | Owner coordinates lifecycle; child object holds internal invariants | Consider different subject boundaries |
| Does the group have an ID, access control, repository, and independent lifecycle? | May be a separate entity/aggregate | Value object or DTO usually suffices |

Example **not to bundle hastily**: an API returns `customerName`, `lastLoginAt`, and `loyaltyPoints`. They travel together in the response, yet may be created, updated, and owned by different use cases. If the group only serves presentation, a `CustomerSummaryDto` can fit, though that does not prove the three fields need a shared domain object with invariants.

Example **worth considering bundling**: a system passes `startEpochMs`, `endEpochMs`, and `timezone` through several scheduling APIs. If rules require ordered bounds, a valid timezone, and operations always updating **the same schedule**, it is a candidate for a `ScheduleWindow`. Still, clarify whether timestamps are UTC or local wall-clock time, how DST is handled, and whether timezone actually affects calculations. Otherwise, the value object may embed wrong rules.

A group can have **shared invariants without a shared owner**. For instance, `Money` used in orders, refunds, and invoices: instances follow the same currency and unit rules, yet each business flow owns its own lifecycle. We reuse the *value definition*, without tying every `Money` to one shared entity.

### How Do Data Clumps Differ from Primitive Obsession?

The two smells can co-occur:

- **Primitive Obsession:** a single value carrying rich semantics (such as an amount with currency, units, and rounding rules) is represented only as a primitive.
- **Data Clumps:** a **group of values** tends to travel together and may have combined rules/lifecycle (such as min–max–currency).

Creating `AmountRange` addresses bundling the three fields; keeping primitive integers inside is reasonable while the current contract is simple. If multiple currencies, arithmetic, exchange rates, and rounding rules enter the picture, a separate `Money` value object may become necessary. Do not build both classes by default before the need exists.

## 8. Ways "Grouping" Makes Design Worse

**Bundling by count:** Creating `CampaignEverything` containing min/max/currency, status, approver, author email, and view counter merely because all columns reside in one table. The new object lacks cohesion, and different teams end up editing the same class.

**Wrapping with unrestricted getters/setters:** An `AmountRange` class allowing independent `setMin` and `setMax` while checking only non-negativity can still exist with `min > max`. Having a new class does not mean invariants are protected.

**Pushing invariants onto every caller:** If formatter, controller, and repository must all manually call `validateRange`, one forgotten path lets bad data into the system. There should be a trusted value-creation boundary.

**Two sources of truth:** `Campaign` retains the three old fields while adding the new `AmountRange`. An update touching only one side causes `getRangeSnapshot` and `matchesOrderValue` to disagree.

**Mixing lifecycles:** Letting `AmountRange` know whether a campaign is `published`, then reusing that object in another campaign pulls per-entity state into a shared value concept.

**Skipping validation during rehydration:** When reading from the database, casting straight to `AmountRange` or constructing an object bypassing its factory can let invalid data in. A validated parse/rehydrate boundary is needed, including for historical data.

**Choosing an immutable object while updating multiple objects separately:** If real policy requires changing range and budget atomically, replacing `AmountRange` before updating budget can still leave inconsistency **at the campaign level**. Atomic replacement of one value object does not automatically solve multi-object transactions.

## 9. Verifiable Refactoring Workflow

A pragmatic workflow when encountering Data Clumps in a codebase:

1. **Find occurrences and usage of the group.** Read callers, constructors, setters, DTOs, and tests. Determine whether they share one business idea or are merely adjacent columns.
2. **Document the group's invariants.** Specify cross-field conditions, types/units, empty cases, error ordering, and boundary values. Separate per-value rules from single-use-case rules.
3. **Trace lifecycle by events.** When is the group created, who edits it, must it be replaced atomically, are historical versions kept, is it shared across owners?
4. **Choose ownership boundaries.** Value objects hold internal invariants; entities or application services decide who has permission and when edits happen. If the group has an ID and independent lifecycle, consider a standalone entity.
5. **Protect old behavior with tests.** Test valid creation, min equals max, inclusive bounds, differing currencies, failed updates, snapshot exports, and state transitions. Record legacy data behavior if undocumented.
6. **Introduce the validated group.** Add a factory/constructor enforcing invariants; try a few internal call sites with a parameter object or value object. Do not change public APIs wholesale if unnecessary.
7. **Move logic and remove replaced paths.** Move shared checks and behavior into the object; keep a single source of truth. Do not maintain three raw fields alongside the new object.
8. **Check integration boundaries.** For JSON, SQL, and SDKs, normalize/validate on ingress; convert to external representation on egress. Protect data rehydration and caller compatibility.
9. **Evaluate actual cost.** Did the new group reduce easily swapped parameters, duplicated checks, and change blast radius? Did it add confusing conversions, duplicate caches, or circular dependencies?

### A Note on Stored Data and Concurrent Updates

Suppose the database still has three columns: `min_amount_minor`, `max_amount_minor`, and `currency`. Extracting a Value Object **does not force a schema change**; the repository can read three columns, call `AmountRange.create`, and write three columns back from the snapshot. However, if legacy data contains rows with `min > max`, the factory will reject them. Confirm the remediation policy, error reporting, or data migration, and write corresponding tests; do not silently delete or alter historical figures.

At the same time, two tasks may both read a `draft` campaign and update its range concurrently. Each individual `AmountRange` remains valid, yet the second write can overwrite the first. If the consequence matters, use version checks, transactions, or appropriate concurrency control. **In-memory invariants** and **multi-request consistency** are two different layers of protection.

## 10. Self-Assessment Exercises

**Scenario A — values that always travel together.** A project has `latitude` and `longitude` in 12 function signatures. Some functions use degrees, others use radians. What should you do before creating `GeoPoint`?

Hint: standardize semantics/units, validate latitude/longitude ranges and conversion boundaries. Write tests with concrete coordinates; if the group is truly passed and replaced as a single position, a value object explicitly named or unit-typed helps. Merging two numbers without resolving units preserves the bug.

**Scenario B — no cross-field invariants.** `firstName`, `lastName`, and `lastLoginAt` continuously appear together in user search results. Do we need a `PersonLifecycle` containing all three?

Hint: insufficient evidence. A presentation DTO can be used for the API, yet login timestamps have a lifecycle independent of names. Name the group after the use case and do not mistake a response shape for a domain value object.

**Scenario C — half-finished update.** A system has `setMinimum(300)` and `setMaximum(500)`. The old range was 100–200. The system rejects `setMinimum(300)` because the temporary range is 300–200. How do you let users change it to 300–500?

Hint: provide a `replaceRange(300, 500, currency)` operation that validates the entire combination and commits at once. If users edit draft fields one by one in the UI, treat incomplete fields as temporary input data rather than issuing an invalid domain object.

**Scenario D — same value, two lifecycles.** Two campaigns use the same 100–500 VND range template. One campaign changes its range to 200–600, while the other stays unchanged. Should `AmountRange` have a shared ID so updating it updates both?

Hint: if it is just a value, each campaign can hold an immutable instance or safely share one and **swap its own reference** on edit. If the business intentionally wants multiple campaigns referencing one policy with an ID for bulk updates, that is a separate entity/policy requiring clear permissions and lifecycle.

**Scenario E — historical data.** When deploying the new version, many records have `maxAmountMinor = null` because the old system interpreted it as unlimited. The factory in this lesson requires max to be an integer. How do you handle this?

Hint: first confirm the meaning of `null`. You can model an optional `upperBound` in a new type or perform a tested migration. Do not replace `null` with `0` or `Number.MAX_SAFE_INTEGER` without proving equivalence in all business cases.

**Scenario F — non-negative value, different currency.** A 300-cent USD order is checked against a 100–500 VND range. Should it qualify because 300 lies between the two bounds?

Hint: no. Units are part of the group invariant and comparison. The example policy returns `false` when currencies differ; if conversion is desired, exchange rate, timestamp, and rounding must be specified as a separate feature, not hidden inside a getter.

## 11. Checklist for Identifying Shared Invariants and Shared Lifecycle

- Does the group have a **clear business name** and appear as a unified idea in multiple places?
- Are there **cross-field invariants** to protect, such as bound ordering, shared units, or coupled status?
- If one element is dropped, does the group retain its meaning? If split apart, which values risk inconsistency?
- Are all fields **created/changed/removed together**, or do some parts have independent lifecycles?
- Which subject **owns the data**, and which subject decides **when or who can change it**?
- Must the whole group be replaced atomically, snapshotted, or versioned to protect historical data?
- Have error results and boundary values been tested before/after?
- Does a value object, parameter object, DTO, or separate entity meet the need at the lowest cost?
- Did callers, duplicate checks, missing-field bugs, and modules affected per edit decrease according to real evidence?

**Key point to remember:** When identifying Data Clumps, look beyond "fields often sit next to each other". Ask **how they must remain valid together** and **within which lifecycle they are created, changed, and used**. Put shared invariants inside a clearly named boundary, keep lifecycle rules on the proper owning subject, and verify both success and failure behaviors. That is how you choose refactorings by responsibility and maintainability instead of mechanically bundling data.

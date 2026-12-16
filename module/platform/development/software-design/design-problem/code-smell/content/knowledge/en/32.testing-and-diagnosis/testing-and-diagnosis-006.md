# Writing Characterization Tests to Capture Current Behavior of Legacy Code

A **characterization test** is a test written to **capture the behavior a system actually exhibits today** before changing its structure or replacing part of legacy code. It helps the person refactoring understand inputs, outputs, errors, side effects, and edge cases that documentation may not describe completely.

With legacy code—especially when test coverage is sparse or documentation is outdated—we often do not know every exact behavior upfront. Characterization tests establish a **repeatable baseline**: given the same inputs and controlled conditions, the system must produce the same observed results. During refactoring, we re-run the suite to catch unintended changes.

Crucially, **capturing behavior is not the same as approving it**. A test may record buggy, inconvenient, or obsolete behavior. We must classify which results must be kept because they are active contracts, which are bugs that need intentional fixing, and which are merely internal details that should not be locked down. Turning every existing behavior into a permanent specification would block even valid improvements.

In the **Testing and Diagnosis** chapter of the Code Smell module, this lesson focuses on using tests to understand and verify refactoring. It connects to Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery: before moving methods, splitting classes, or consolidating logic, you must know **which external behaviors consumers rely upon**.

After this lesson, you will be able to:

- Distinguish characterization tests from specification tests and regression tests.
- Identify observable boundaries: return values, errors, side effects, call ordering, and persisted data.
- Build tests from realistic examples, boundary cases, and observed outputs of legacy code.
- Control clocks, randomness, locales, data ordering, and external dependencies to reduce flaky tests.
- Apply fakes, spies, golden masters, and differential testing within proper scope.
- Migrate tests alongside responsibilities after refactoring without accidentally locking implementation details.
- Document explicitly which behaviors to preserve, which are known defects, and which require separate decisions.

## 1. Why Capture Behavior Before Refactoring?

A legacy class may span hundreds of lines with many branches and little documentation. A maintainer wants to apply Extract Method, extract a policy, or replace a repository. Simply reading code and rewriting what looks right risks unintentionally altering:

- Calculation rules and rounding modes.
- Validation ordering and returned error types.
- Default values when data is missing.
- Call ordering to external services.
- Counts of database writes, emails sent, or events emitted.
- Sorting rules, encoding, timezones, or formatting.
- Handling of legacy records, `null`, empty strings, and rare states.

These behaviors may not show up on the happy path. A change that looks like "just extracting a method" can still change what consumers observe.

### A Brief Example

Suppose an old function accepts a coupon code. Documentation says invalid codes are rejected, yet the actual implementation only adds a warning and continues computing the undiscounted price. If refactoring changes it to throw an exception, behavior changes.

First answer three questions:

1. **What was observed?** On an unknown code, the function returns an undiscounted quote with a warning.
2. **Who depends on that behavior?** Perhaps the frontend displays the warning; perhaps a batch importer still expects orders to process.
3. **Should it be kept?** That is a separate product/API decision. The first test captures the current state; a later test can describe the approved change.

Characterization tests make changes visible. They do not replace the business owner in deciding whether a change is good or bad.

## 2. Distinguishing Three Commonly Confused Test Types

| Test type | Primary question | Where expectations come from? | Typical timing |
| --- | --- | --- | --- |
| **Characterization test** | What does legacy code currently do with this input? | Observed results from current implementation | Before and during refactoring |
| **Specification/acceptance test** | What should the system do per requirements? | Specs, business rules, approved decisions | When defining or changing behavior |
| **Regression test** | Has a fixed bug come back? | Bug report and correct post-fix outcome | After discovering/fixing a bug |

All three can share the same framework and assertion syntax. The difference lies in the **source of expectations**.

For example, legacy code rounds tax down:

- Characterization test: records the current output as 100.
- Specification test: new specification requires half-up rounding, expecting 101.
- Regression test: after fixing, confirms the previously failing case stays fixed.

Do not change a characterization test to a new expected value without recording why. If you both refactor and change policy, separate the two goals—or at least separate commits/test cases—so it is clear which change altered the output.

## 3. Start from Observable Behavior, Not Private Structure

Before writing tests, identify **boundaries observable by consumers**:

- Public functions/methods or API endpoints.
- Returned data or persisted state.
- Error types/codes/messages callers actually inspect.
- Commands sent to email, queues, payment providers, or repositories.
- Emitted events and their payloads.
- Side-effect ordering when order matters.

Do not lock down arbitrary details:

- What a private method is named.
- Whether a loop uses `for` or `map`.
- How many helpers a class has.
- Call ordering between two pure functions if no difference is observable and no ordering contract exists.
- What a local variable is named.

If tests inspect `private calculateTax()` directly, they can block Move Method or Extract Class even when public behavior does not change. Usually test via the module's public API or a stable boundary. An exception is when a complex algorithm is published as its own API, at which point it is no longer a private detail.

### Observation Matrix

| Surface | What to capture | Example |
| --- | --- | --- |
| Return value | Values, shape, nullability, order | Quote contains subtotal, tax, total |
| Error | Type, code, throw condition | `INVALID_QUANTITY` |
| State | Data before/after | Reservation released when order creation fails |
| Interaction | Call counts and arguments | Email sent to exact recipient |
| Ordering | Meaningful sequence | Reserve before create order |
| Serialization | Format, encoding, timezone | CSV uses LF vs CRLF |
| Timing | Deadlines or defined timestamps | Expires at exact boundary or strictly after |

Only assert what consumers need or behavior with real impact. The deeper assertions reach into implementation, the higher the cost of refactoring tests.

## 4. End-to-End Example: Capturing Behavior of a Legacy Quote Calculator

We use an order quote calculator to illustrate. The legacy code includes discount, shipping, and tax policies. These are **illustrative conventions for this lesson**, not actual accounting or tax guidance.

### 4.1. Observed Contract

Inputs:

- One or more line items; each line has an SKU, quantity, and integer unit price.
- Optional coupon code.

Observed current rules:

1. Each line requires a non-empty SKU, positive integer quantity, and non-negative integer unit price.
2. Item subtotal is the sum of `quantity * unitPriceMinor`.
3. Code `SAVE10` applies when subtotal is at least 2,000 minor units; 10% off, rounded down, capped at 500.
4. Codes other than `SAVE10` or `null` give no discount; unknown codes append warning `UNKNOWN_COUPON` instead of throwing.
5. Shipping fee is 0 if post-discount subtotal is at least 5,000; otherwise 300.
6. Tax of 8% applies to post-discount subtotal plus shipping; rounded half-up to an integer unit.
7. Total payable equals taxable amount plus tax.
8. Amounts use **minor units** to avoid floating-point arithmetic; the example is not tied to a specific currency.

### 4.2. Data Types

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type QuoteInput = Readonly<{
  lines: ReadonlyArray<CartLine>;
  couponCode: string | null;
}>;

type LegacyQuote = Readonly<{
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
  taxableMinor: number;
  taxMinor: number;
  totalMinor: number;
  warnings: ReadonlyArray<string>;
}>;
```

### 4.3. Legacy Implementation to Characterize

```ts
function legacyQuote(input: QuoteInput): LegacyQuote {
  if (input.lines.length === 0) {
    throw new Error("EMPTY_CART");
  }

  let subtotalMinor = 0;
  for (const line of input.lines) {
    if (!line.sku.trim()) throw new Error("EMPTY_SKU");
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }
    if (
      !Number.isSafeInteger(line.unitPriceMinor) ||
      line.unitPriceMinor < 0
    ) {
      throw new Error("INVALID_UNIT_PRICE");
    }
    const lineTotal = line.quantity * line.unitPriceMinor;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("LINE_TOTAL_OVERFLOW");
    }
    subtotalMinor += lineTotal;
    if (!Number.isSafeInteger(subtotalMinor)) {
      throw new Error("SUBTOTAL_OVERFLOW");
    }
  }

  const normalizedCoupon = input.couponCode?.trim().toUpperCase() ?? null;
  const warnings: string[] = [];
  let discountMinor = 0;

  if (normalizedCoupon === "SAVE10" && subtotalMinor >= 2_000) {
    discountMinor = Math.min(
      Math.floor(subtotalMinor * 10 / 100),
      500
    );
  } else if (normalizedCoupon !== null && normalizedCoupon !== "SAVE10") {
    warnings.push("UNKNOWN_COUPON");
  }

  const afterDiscount = subtotalMinor - discountMinor;
  const shippingMinor = afterDiscount >= 5_000 ? 0 : 300;
  const taxableMinor = afterDiscount + shippingMinor;
  const taxProduct = taxableMinor * 8;
  if (!Number.isSafeInteger(taxProduct + 50)) {
    throw new Error("TAX_OVERFLOW");
  }
  const taxMinor = Math.floor((taxProduct + 50) / 100);
  const totalMinor = taxableMinor + taxMinor;

  if (!Number.isSafeInteger(totalMinor)) {
    throw new Error("TOTAL_OVERFLOW");
  }

  return {
    subtotalMinor,
    discountMinor,
    shippingMinor,
    taxableMinor,
    taxMinor,
    totalMinor,
    warnings,
  };
}
```

The goal of initial tests is to **record exactly what this function currently returns**, not to assert that every rule above is the best policy. If rounding bugs or confusing warnings are spotted, note them and request a separate decision to change them.

## 5. Writing Characterization Tests from Realistic Examples

Start with a simple observed case, then expand to boundary cases. Expected values must be computed independently from the confirmed observation; never call the implementation itself to generate expected values, because that would repeat the legacy code's bugs.

### 5.1. A Representative Case Covering All Components

```ts
import { describe, expect, it } from "vitest";

describe("legacyQuote characterization", () => {
  it("captures quote with coupon, shipping, and tax", () => {
    const actual = legacyQuote({
      lines: [
        { sku: "A-1", quantity: 1, unitPriceMinor: 3_000 },
        { sku: "B-2", quantity: 1, unitPriceMinor: 3_000 },
      ],
      couponCode: "SAVE10",
    });

    expect(actual).toEqual({
      subtotalMinor: 6_000,
      discountMinor: 500,
      shippingMinor: 0,
      taxableMinor: 5_500,
      taxMinor: 440,
      totalMinor: 5_940,
      warnings: [],
    });
  });
});
```

This case confirms the 500 discount cap, 5,500 after discount giving free shipping, 8% tax of 440, and total of 5,940. A lone `totalMinor === 5940` assertion is less helpful when diagnosing which component shifted; an object assertion pinpoints discrepancies faster.

### 5.2. Capturing Unknown Code Without Throwing

```ts
it("unknown code produces a warning and still returns quote", () => {
  const actual = legacyQuote({
    lines: [{ sku: "A-1", quantity: 1, unitPriceMinor: 1_000 }],
    couponCode: "SPRING",
  });

  expect(actual).toEqual({
    subtotalMinor: 1_000,
    discountMinor: 0,
    shippingMinor: 300,
    taxableMinor: 1_300,
    taxMinor: 104,
    totalMinor: 1_404,
    warnings: ["UNKNOWN_COUPON"],
  });
});
```

If product documentation says unknown codes must be rejected, this test shows the implementation differs from the spec. Do not silently alter the expectation to an exception and still call it characterization; create a specification test for the new behavior after the decision is approved.

### 5.3. Boundary Cases Around the Discount Threshold

```ts
describe("legacyQuote: coupon threshold", () => {
  it("does not discount just below 2,000", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 1_999 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 1_999,
      discountMinor: 0,
      shippingMinor: 300,
      taxableMinor: 2_299,
      taxMinor: 184,
      totalMinor: 2_483,
    });
  });

  it("discounts at exact threshold 2,000", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 2_000 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 2_000,
      discountMinor: 200,
      shippingMinor: 300,
      taxableMinor: 2_100,
      taxMinor: 168,
      totalMinor: 2_268,
    });
  });

  it("normalizes whitespace and uppercase for coupon", () => {
    const result = legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 2_000 }],
      couponCode: " save10 ",
    });
    expect(result.discountMinor).toBe(200);
    expect(result.warnings).toEqual([]);
  });
});
```

### 5.4. Boundary Cases Around the Free Shipping Threshold

```ts
describe("legacyQuote: shipping threshold", () => {
  it("charges shipping when post-discount subtotal is just under 5,000", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 4_999 }],
      couponCode: null,
    })).toMatchObject({
      subtotalMinor: 4_999,
      shippingMinor: 300,
      taxableMinor: 5_299,
      taxMinor: 424,
      totalMinor: 5_723,
    });
  });

  it("grants free shipping at exact 5,000", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 5_000 }],
      couponCode: null,
    })).toMatchObject({
      subtotalMinor: 5_000,
      shippingMinor: 0,
      taxableMinor: 5_000,
      taxMinor: 400,
      totalMinor: 5_400,
    });
  });

  it("evaluates shipping threshold after discount", () => {
    expect(legacyQuote({
      lines: [{ sku: "A", quantity: 1, unitPriceMinor: 5_000 }],
      couponCode: "SAVE10",
    })).toMatchObject({
      subtotalMinor: 5_000,
      discountMinor: 500,
      shippingMinor: 300,
      taxableMinor: 4_800,
      taxMinor: 384,
      totalMinor: 5_184,
    });
  });
});
```

The last case is especially valuable: if a refactor accidentally evaluates free shipping **before** subtracting the discount, the output changes. The test captures the current calculation order, even if product later decides to change that order.

### 5.5. Validation and Error Precedence

```ts
describe("legacyQuote: validation behavior", () => {
  it("rejects empty cart", () => {
    expect(() => legacyQuote({
      lines: [],
      couponCode: null,
    })).toThrow("EMPTY_CART");
  });

  it("rejects empty SKU", () => {
    expect(() => legacyQuote({
      lines: [{ sku: " ", quantity: 1, unitPriceMinor: 100 }],
      couponCode: null,
    })).toThrow("EMPTY_SKU");
  });

  it.each([0, -1, 1.5, NaN, Infinity])(
    "rejects invalid quantity: %s",
    (quantity) => {
      expect(() => legacyQuote({
        lines: [{ sku: "A", quantity, unitPriceMinor: 100 }],
        couponCode: null,
      })).toThrow("INVALID_QUANTITY");
    }
  );

  it.each([-1, 1.5, NaN, Infinity])(
    "rejects invalid unit price: %s",
    (unitPriceMinor) => {
      expect(() => legacyQuote({
        lines: [{ sku: "A", quantity: 1, unitPriceMinor }],
        couponCode: null,
      })).toThrow("INVALID_UNIT_PRICE");
    }
  );

  it("checks SKU before quantity within the same line", () => {
    expect(() => legacyQuote({
      lines: [{ sku: " ", quantity: 0, unitPriceMinor: 100 }],
      couponCode: null,
    })).toThrow("EMPTY_SKU");
  });
});
```

The last test locks **validation precedence** because callers may rely on the first error code for display. Keep ordering only when it is observable and meaningful; if the API does not guarantee error precedence, verify each error independently rather than locking ordering details.

### 5.6. Multiple Lines and Accumulation

```ts
it("sums all lines before evaluating coupon", () => {
  const result = legacyQuote({
    lines: [
      { sku: "A", quantity: 1, unitPriceMinor: 1_000 },
      { sku: "B", quantity: 1, unitPriceMinor: 1_000 },
    ],
    couponCode: "SAVE10",
  });

  expect(result.subtotalMinor).toBe(2_000);
  expect(result.discountMinor).toBe(200);
});
```

If each line were evaluated for the coupon individually, the result could differ. This test confirms the current policy applies the threshold to the **entire cart subtotal**.

## 6. Gathering Behavior When Documentation Is Incomplete

Expected values are not always known beforehand. You may need to run legacy code with representative inputs to **observe real output**, then turn those findings into intentional tests.

### 6.1. Observation Workflow

1. Select a boundary that can be invoked reliably, such as a public method, CLI command, or API in a test environment.
2. Construct small, explainable inputs; start with a happy path and vary one factor at a time.
3. Run the legacy implementation with controlled dependencies.
4. Record observed outputs, errors, state, and side effects.
5. Cross-check with documentation, issues, and domain owners.
6. Classify outcomes: **contract to preserve**, **known bug**, **unclear behavior needing inquiry**, or **internal detail not to lock**.
7. Write tests with concrete expected values, explaining why the behavior is kept and citing the evidence source.

### 6.2. Do Not Generate Expected Values Using the Implementation Itself

The following is not a valuable characterization assertion:

```ts
const expected = legacyQuote(input);
expect(legacyQuote(input)).toEqual(expected);
```

Both sides call the same code, so any bug appears on both sides. Record expected values after observing and verifying them, for example:

```ts
expect(legacyQuote(input)).toMatchObject({
  discountMinor: 500,
  shippingMinor: 0,
  totalMinor: 5_940,
});
```

For complex outputs, save reviewed fixtures/golden files. Do not automatically capture snapshots and treat everything inside them as a contract.

### 6.3. Using Real Data Safely

Production data can uncover rare cases, yet raw customer data should never be copied into test repositories. Always:

- Anonymize or synthesize data per data-protection policies.
- Preserve attributes that affect outcomes such as numeric boundaries, states, and nullability.
- Strip tokens, emails, addresses, card numbers, and unnecessary identifying fields.
- Record the fixture's source and creation date if data semantics evolve over time.
- Never let a single real record represent all behavior.

## 7. Capturing Side Effects with Fakes and Spies

For code with I/O, return values are not enough. A function might return the right value yet send two emails, persist data before validation, or fail to release a reservation on error.

### 7.1. Distinguishing Fake, Stub, and Spy

| Test double | Role | Example |
| --- | --- | --- |
| **Stub** | Returns predefined results | Repository always returns Order with ID `order-1` |
| **Fake** | Simple runnable implementation for tests | In-memory repository |
| **Spy** | Records calls and arguments | Counts how many emails were sent |
| **Mock** | Sets expectations on interactions | Requires `release()` to be called when creation fails |

Terminology differs across frameworks. What matters is that the test double helps **observe the contract** without pulling real dependencies into the test.

### 7.2. Capturing Interaction Order

Suppose a legacy use case reserves stock, creates an order, and sends an email only after creation succeeds:

```ts
type LegacyCollaborators = Readonly<{
  reserve(sku: string, quantity: number): Promise<string>;
  createOrder(reservationId: string): Promise<string>;
  release(reservationId: string): Promise<void>;
  sendConfirmation(orderId: string): Promise<void>;
}>;

async function legacyPlaceOrder(
  sku: string,
  quantity: number,
  collaborators: LegacyCollaborators
): Promise<string> {
  const reservationId = await collaborators.reserve(sku, quantity);
  let orderId: string;
  try {
    orderId = await collaborators.createOrder(reservationId);
  } catch (error) {
    await collaborators.release(reservationId);
    throw error;
  }
  await collaborators.sendConfirmation(orderId);
  return orderId;
}
```

A characterization test can record the call sequence:

```ts
it("captures reserve, create, and notify order", async () => {
  const calls: string[] = [];
  const collaborators: LegacyCollaborators = {
    async reserve(sku, quantity) {
      calls.push("reserve:" + sku + ":" + quantity);
      return "reservation-1";
    },
    async createOrder(reservationId) {
      calls.push("create:" + reservationId);
      return "order-1";
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation(orderId) {
      calls.push("notify:" + orderId);
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 2, collaborators))
    .resolves.toBe("order-1");
  expect(calls).toEqual([
    "reserve:SKU-1:2",
    "create:reservation-1",
    "notify:order-1",
  ]);
});
```

And capture error paths:

```ts
it("releases reservation if order creation fails", async () => {
  const calls: string[] = [];
  const failure = new Error("ORDER_CREATE_FAILED");
  const collaborators: LegacyCollaborators = {
    async reserve() {
      calls.push("reserve");
      return "reservation-1";
    },
    async createOrder() {
      calls.push("create");
      throw failure;
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation() {
      calls.push("notify");
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 1, collaborators))
    .rejects.toBe(failure);
  expect(calls).toEqual([
    "reserve",
    "create",
    "release:reservation-1",
  ]);
});
```

```ts
it("does not release reservation if only sending email fails after order creation", async () => {
  const calls: string[] = [];
  const failure = new Error("EMAIL_UNAVAILABLE");
  const collaborators: LegacyCollaborators = {
    async reserve() {
      calls.push("reserve");
      return "reservation-1";
    },
    async createOrder() {
      calls.push("create");
      return "order-1";
    },
    async release(id) {
      calls.push("release:" + id);
    },
    async sendConfirmation() {
      calls.push("notify");
      throw failure;
    },
  };

  await expect(legacyPlaceOrder("SKU-1", 1, collaborators))
    .rejects.toBe(failure);
  expect(calls).toEqual(["reserve", "create", "notify"]);
});
```

These tests lock **meaningful interactions**. There is no need to assert every private helper call; if a refactor changes internal organization while preserving external side-effect ordering, tests should remain green.

The example deliberately separates order creation failure from email failure: once the order is created, a notification failure does not mean the reservation should be released. In a real system, email failures are typically retried via a queue/outbox or surfaced via notification status; the contract must be confirmed separately. The example does not yet specify retries or what happens when releasing the reservation itself fails.

## 8. Controlling Clock, Randomness, Locale, and Data Ordering

A test can fail without code changes if outcomes depend on the environment. Characterization tests must separate **system behavior** from **runner environment noise**.

### 8.1. Clock and Timezones

If legacy code calls `Date.now()` to compute deadlines or invoice dates, tests should not depend on real wall-clock time:

```ts
import { afterEach, vi } from "vitest";

function legacyExpiryDate(durationMs: number): Date {
  return new Date(Date.now() + durationMs);
}

afterEach(() => {
  vi.useRealTimers();
});

it("captures processing deadline at a fixed timestamp", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-01-15T10:00:00.000Z"));

  const result = legacyExpiryDate(60 * 60_000);

  expect(result.toISOString()).toBe("2026-01-15T11:00:00.000Z");
});
```

For code using local timezones, specify timezone, locale, and DST boundaries explicitly. Never compare timezone-less date strings as if they always mean UTC.

### 8.2. Randomness and IDs

If legacy code generates random codes, inject a generator if an appropriate seam exists, or seed randomness in the test harness. Never assert a fixed random UUID if the implementation does not let you control it.

```ts
type IdGenerator = { next(): string };

const fixedIds: IdGenerator = {
  next: () => "order-test-001",
};
```

When injection is not yet possible, normalize only the genuinely unstable portion of the output while still asserting format, uniqueness, and relationships between IDs. Do not strip an entire field from snapshots if consumers rely on it.

### 8.3. Locale, Timezone, and Formatting

Functions like `toLocaleString`, collation-based sorting, or date formatting can vary across OS/runtime. Ways to control them:

- Specify an explicit locale instead of relying on machine defaults.
- Specify an explicit timezone if the contract demands one.
- Use fixtures with dates near day/month/year boundaries and DST if applicable.
- Do not lock OS-dependent formatting if it is not a public contract.
- If formatting is a file export contract, verify encoding, delimiters, line endings, and column order.

### 8.4. Collection Ordering

A query without `ORDER BY` can return rows in unstable order. If ordering matters to consumers, the code must define the order and test it. If not, tests can compare as sets after normalization; avoid turning accidental database ordering into an implicit contract.

**Do not over-normalize:** if invoice line order or processing priority is meaningful behavior, sorting output in tests will mask regressions.

## 9. Golden Master and Snapshot Tests

For long outputs such as CSV, JSON, HTML, or text reports, writing field-by-field assertions can be tedious. A **Golden master** is a reviewed fixture used as a baseline for comparing legacy system output.

### 9.1. When Golden Masters Help

- Output has a long structure or format.
- Writing a concise expected object is difficult, yet output must be preserved.
- Refactoring changes how output is constructed while the serialization contract must remain intact.
- Representative fixtures cover key cases, stored and reviewed in version control.

Example:

```ts
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

it("preserves approved CSV export", () => {
  const input = loadRepresentativeExportFixture();
  const actual = legacyCsvExport(input);
  const expected = readFileSync(
    resolve("test/golden/orders-basic.csv"),
    "utf8"
  );

  expect(actual).toBe(expected);
});
```

This snippet illustrates comparison structure; `loadRepresentativeExportFixture` must produce safe, deterministic test data. Golden files should be treated as **reviewed contracts**, not files automatically overwritten whenever tests fail.

### 9.2. Risks of Overly Large Snapshots

- A tiny change produces a thousand-line snapshot that is hard to review.
- Snapshots contain timestamps, random IDs, or sensitive data.
- Developers accept snapshot updates without understanding the cause.
- Snapshots hide changes to critical fields because reviewers skim diffs.
- A single golden file fails to cover boundary cases.

Split fixtures by scenario, keep outputs small enough to review, and add semantic assertions for critical fields. Snapshots fit **serialization contracts**; they do not replace unit tests for logic.

### 9.3. Normalize Only Fields Confirmed Unstable

If an export includes `generatedAt`, freeze the clock instead of stripping the timestamp. If it includes random IDs, inject an ID generator. Only when the source cannot be controlled should you normalize that specific field. Document why the field is outside the contract; never use broad regexes that erase anything resembling a date or ID.

## 10. Comparing Old and New Implementations

Once a characterization suite exists, you can refactor incrementally and run identical inputs through both implementations.

### 10.1. Differential Testing for Pure Functions

```ts
type QuoteCalculator = (input: QuoteInput) => LegacyQuote;

function compareQuoteImplementations(
  inputs: ReadonlyArray<QuoteInput>,
  legacy: QuoteCalculator,
  refactored: QuoteCalculator
): void {
  for (const input of inputs) {
    expect(refactored(input)).toEqual(legacy(input));
  }
}
```

The idea is running a chosen set of fixtures through both versions to detect discrepancies. However, **never use the old result as the sole oracle**: if both implementations share the same bug, differential tests stay green. Keep independently verified expected values for critical behaviors.

### 10.2. Using Property-Based Tests to Expand the Input Domain

For pure functions, property-based testing generates many valid/invalid inputs. For example, for every valid quote:

- All monetary components are non-negative integers.
- `totalMinor === taxableMinor + taxMinor`.
- `taxableMinor === subtotalMinor + shippingMinor - discountMinor`.
- `discountMinor <= subtotalMinor`.

These are **contract invariants**. Use only properties matching the semantics; never assume totals always increase monotonically with quantity if caps, thresholds, or promotions exist.

```ts
import fc from "fast-check";

it("quote components are always consistent", () => {
  fc.assert(
    fc.property(
      fc.integer({ min: 1, max: 20 }),
      fc.integer({ min: 0, max: 10_000 }),
      (quantity, unitPriceMinor) => {
        const quote = legacyQuote({
          lines: [{
            sku: "SKU",
            quantity,
            unitPriceMinor,
          }],
          couponCode: null,
        });

        expect(quote.totalMinor).toBe(
          quote.taxableMinor + quote.taxMinor
        );
        expect(quote.taxableMinor).toBe(
          quote.subtotalMinor -
          quote.discountMinor +
          quote.shippingMinor
        );
      }
    )
  );
});
```

Property tests broaden input coverage; they do not replace human-selected characterization fixtures capturing specific key cases. When a counterexample is found, save it as a concrete test so the bug reproduces easily.

### 10.3. When Two Versions Cannot Run in the Same Process

For legacy executables, old databases, or external services, you can run the same fixture set across two isolated environments and compare normalized outputs. You must:

- Pin versions/configs of both.
- Use safe fixture data without sending real writes to production.
- Isolate side effects or execute in a sandbox.
- Compare semantic fields, not just byte-for-byte if approved serialization differences exist.
- Store mismatches for owners to decide whether they are bugs, intended changes, or noise.

Do not replay shadow requests into production if the endpoint can create orders, unless safe, idempotent mechanisms are explicitly approved.

## 11. When Legacy Code Is Hard to Test: Create Small, Safe Seams

Legacy code often calls `Date.now()`, reads globals, opens database connections, or makes HTTP calls inside the same method. Calling such functions in tests can cause real side effects or fail to reproduce conditions.

A **test seam** is a point where tests can substitute or control a dependency. Seams can be introduced gradually without rewriting the entire system before tests exist.

### 11.1. Wrapping Environment Dependencies with Thin Adapters

If code calls the system clock directly, extract a small function:

```ts
function systemNowMs(): number {
  return Date.now();
}

function expiryAt(nowMs: number, durationMs: number): number {
  return nowMs + durationMs;
}
```

Tests can invoke `expiryAt` with a fixed timestamp, while integration tests confirm the `systemNowMs` adapter uses the real system clock. There is no need to mock all of `Date` when only one timestamp is a dependency.

### 11.2. Wrap Method Before Extracting Logic

If an old method both reads global config and computes a result, preserve its public signature while forwarding the dependency into a parameterized internal function:

```ts
// Before: method tightly coupled to global configuration.
function legacyShippingCost(subtotalMinor: number): number {
  return subtotalMinor >= globalConfig.freeShippingThreshold
    ? 0
    : globalConfig.defaultShippingMinor;
}

// Stepping stone: keep wrapper, add controllable seam.
function shippingCostWithConfig(
  subtotalMinor: number,
  config: Readonly<{
    freeShippingThreshold: number;
    defaultShippingMinor: number;
  }>
): number {
  return subtotalMinor >= config.freeShippingThreshold
    ? 0
    : config.defaultShippingMinor;
}

function legacyShippingCostAfterSeam(
  subtotalMinor: number
): number {
  return shippingCostWithConfig(subtotalMinor, globalConfig);
}
```

You can characterization-test the wrapper against current config, then test the pure function with config fixtures. Once callers migrate, global config can be replaced with dependency injection along a planned path.

### 11.3. Do Not Mock Too Deeply

If a test has to mock private helpers, repository internals, clocks, loggers, mappers, and every method on a class just to run, the test boundary may be wrong or the class carries too many responsibilities. Try:

- Testing through a public entrypoint with one fake collaborator at the boundary.
- Separating pure computations from I/O.
- Using in-memory fakes for simple persistence.
- Using real sandboxes/containers for contracts needing database or broker verification.

Do not replace every real dependency with mocks; over-mocking only confirms that **mocks were called as staged by the test**, without proving real integration.

### 11.4. Minimal Change to Create a Seam

In high-risk systems, the first steps should only:

1. Wrap one hard-to-control dependency.
2. Run characterization tests at the existing boundary.
3. Verify the wrapper preserves behavior.
4. Expand tests to critical cases.
5. Only then apply Move Method/Extract Class.

If a seam requires changing dozens of callers, treat that as a separate planned refactoring. Do not combine it with capturing all behaviors in one big step.

## 12. Deciding to Keep, Fix, or Remove Discovered Behavior

Characterization suites often uncover undocumented behavior. A classification scheme prevents turning every observation into a permanent requirement.

| Classification | Meaning | How to handle tests |
| --- | --- | --- |
| **Contract to keep** | Existing consumers rely on it or API commits to it | Keep characterization tests through refactoring |
| **Known bug** | Current behavior violates approved requirements | Document separately; after fix, add regression/spec tests |
| **Unclear behavior** | Unsure whether intentional or accidental | Write capturing test, mark for decision; do not change silently |
| **Internal detail** | Unobservable or lacks a contract | Do not lock via tests solely to protect implementation |
| **Unsafe behavior** | Risks data loss, data leaks, or dangerous side effects | Never reproduce in production; verify in sandbox and handle per authorized decision |

### 12.1. Example with Unknown Coupon Code

Tests show `SPRING` produces warning `UNKNOWN_COUPON` and still returns a quote. Three possibilities exist:

- Compatibility behavior relied on by a batch client: keep the test during refactoring.
- A bug against product requirements: file an issue, write a specification test for the new behavior, then fix separately.
- Nobody knows yet: ask the owner and check consumers before choosing.

Never alter expectations merely because throwing an exception makes the new implementation cleaner.

### 12.2. Bugs Can Be Documented Without Locking Them In

If tests uncover a dangerous bug, you do not have to keep a permanent characterization test forcing future versions to preserve the bug. You can:

- Record current output in a temporary test or diagnostic fixture.
- Write specification tests for the right behavior per approved decision.
- Fix the bug and retain a regression test for the right outcome.
- Explicitly note that the old test was replaced because it described unwanted behavior.

The goal is **knowing what changed and why**, not preserving bugs forever.

### 12.3. Do Not Guess from a Single Run

An output might reflect specific data, caches, clocks, feature flags, or environments. Before treating it as system behavior:

- Re-run with the same inputs under controlled conditions.
- Vary one input at a time to understand boundaries.
- Check for leftover state or cache from prior runs.
- Compare across supported versions/configs.
- Ask business owners when semantics are unclear.

## 13. Workflow for Using Characterization Tests During Refactoring

A practical cycle:

1. **Choose the boundary:** identify the public API or use case containing the smell to fix.
2. **Survey callers:** find who invokes it and which return values, errors, or side effects they use.
3. **List behaviors:** happy path, boundaries, validation, dependency failures, state transitions, and output formats.
4. **Run legacy code:** observe unclear cases with controlled fixtures and dependencies.
5. **Classify behaviors:** keep, known bug, unclear, or internal detail.
6. **Write tests:** independent expectations, clear names, minimal implementation coupling.
7. **Run baseline:** confirm tests pass on legacy code and record relevant environment/config.
8. **Refactor in small steps:** Extract Function/Class, Move Method, or swap dependencies without unintended behavior shifts.
9. **Re-run tests:** on failure, classify as regression, intentional change, or over-tight test locking implementation.
10. **Add new spec tests if needed:** approved business changes require their own new expectations.
11. **Verify integration:** confirm DB, queues, providers, transactions, and runtime wiring behave properly.
12. **Clean up tests:** remove duplicate assertions, temporary tests, and unused fixtures; keep valuable contract tests.

### Rhythm: Test → Small Change → Test

```mermaid
flowchart TD
  A["Select public boundary"] --> B["Observe current behavior"]
  B --> C["Write characterization tests"]
  C --> D{"Baseline passes?"}
  D -- "No" --> E["Check fixtures, environment, and expectations"]
  E --> C
  D -- "Yes" --> F["Make one small refactor step"]
  F --> G["Re-run test suite"]
  G --> H{"Any discrepancy?"}
  H -- "No" --> F
  H -- "Yes" --> I["Classify regression / bug / intentional change"]
  I --> J["Fix code or update approved spec"]
  J --> G
```

The diagram illustrates the loop; once refactoring completes, run appropriate integration/contract tests and review the diff. Never bulk-update snapshots to turn the loop "green" without understanding what changed.

## 14. Common Pitfalls

### 14.1. Treating Every Captured Test as a Correct Specification

Characterization tests state what the implementation currently does. They do not prove the implementation is right for the business. Always classify bugs and unclear behaviors.

### 14.2. Asserting Whole Objects Unnecessarily

If consumers only read `totalMinor`, asserting internal cache keys or debug metadata makes refactoring harder. Assert full objects when the entire shape is a public contract; otherwise focus on meaningful fields.

### 14.3. Testing Only the Happy Path

Coupon thresholds, free shipping thresholds, rounding, nulls, invalid inputs, and provider errors are where surprises hide. Add boundary cases grounded in code and requirements.

### 14.4. Using Legacy Code to Generate Expected Values

Comparing a function to itself protects nothing. Expected values must be independent or reviewed from observed outputs.

### 14.5. Locking Private Methods and Helper Call Counts

Testing implementation details makes Extract Method/Move Method fail even when behavior is right. Only assert interactions when they are meaningful side effects/contracts.

### 14.6. Mocking Everything

A test with dozens of mocks may only verify a script the test itself fabricated. Use in-memory fakes where appropriate and integration tests for critical adapters.

### 14.7. Leaving Nondeterminism Uncontrolled

Clocks, randomness, locales, timezones, database order, and networks cause flaky tests. Fix or control their sources instead of deleting meaningful assertions.

### 14.8. Accepting Snapshots Without Review

Large snapshot diffs can hide regressions. Review outputs, split into small fixtures, and require clear reasons for updates.

### 14.9. Using Un-anonymized Production Data

Fixtures may carry PII, credentials, or sensitive data. Synthesize or sanitize data before committing to repositories.

### 14.10. Running Characterization Tests with Real Side Effects

Tests that send real emails, create real orders, or hit real payment providers cause real damage. Use sandboxes, fakes, or controlled test accounts; never replay writes into production.

### 14.11. Mixing Refactoring and Behavior Changes

When expectations change at the same time as structure, you cannot tell whether failures come from regressions or new requirements. Separate steps—or separate test groups/commits—and state reasons clearly.

### 14.12. Keeping Legacy Code Solely Because Characterization Tests Pass

Tests protect needed behavior; they are not a ban on change. When business owners approve new behavior, update specification/regression tests and intentionally retire old expectations.

## 15. Practice Scenarios: Deciding What to Characterize

### Scenario A — Documentation and Code Disagree

Docs say unknown coupons must be rejected. Legacy code returns an undiscounted quote with warning `UNKNOWN_COUPON`. A batch importer continues importing orders successfully.

**Question:** What should the first characterization test expect?

**Hint:** Record the observed output: undiscounted quote and warning. Note the discrepancy against docs, check with the owner and consumers to decide whether to keep or fix. Do not immediately change the test to expect an exception just because the docs say so.

### Scenario B — Changing Rounding During Refactoring

Legacy code rounds tax down; a newly approved requirement specifies half-up. The team is simultaneously extracting `TaxPolicy` from `OrderService`.

**Question:** How do you distinguish refactoring regressions from business changes?

**Hint:** Characterization tests record the old result; specification tests record the new result. Separate structural changes from policy changes into distinct commits/test groups if possible. Regression tests protect rounding edge cases afterward.

### Scenario C — Snapshot Contains Timestamp

CSV export includes `generatedAt` and the snapshot fails on every run.

**Question:** Should the timestamp field be stripped from the snapshot?

**Hint:** First determine whether the timestamp is part of the contract. If required, freeze the clock and assert a deterministic value. Normalize the field only after confirming it is outside the contract; never strip all time information blindly.

### Scenario D — Output Has Unstable Ordering

A test compares an order list from the database. It passes and fails intermittently because row order varies; the query lacks `ORDER BY`.

**Question:** Should tests sort the result or should the query be fixed?

**Hint:** If ordering is a contract, define sorting in the query/code and test order. If consumers do not rely on order, normalize and compare as a set. Never let tests invent ordering semantics the product lacks.

### Scenario E — A Private Function Has 40 Branches

The team wants to test `private calculateTax()` directly because the public API is hard to call.

**Question:** Which approach should be tried first?

**Hint:** Identify the public boundary and callers, using fixtures or fakes to call through the public API. If the algorithm has standalone value and warrants its own contract, apply Extract Function/Policy and test the new API; avoid locking the private method name beforehand.

### Scenario F — Email Sent Twice After Refactoring

The use case return value stays identical, yet the email provider receives two calls instead of one.

**Question:** Which test catches this?

**Hint:** A spy/fake recording call counts and payloads. Side effects are observable behavior if consumers or recipients are impacted; asserting only the return value is insufficient.

### Scenario G — Email Failure After Order Commit

Legacy code creates an order successfully, then the email provider fails. The old test checked only that an exception was thrown, without verifying order state.

**Question:** What else should be recorded?

**Hint:** Check whether the order persists, whether reservation was wrongly released, whether email retries, and how errors are reported to callers. Do not assume rollback occurred merely because the method threw.

### Scenario H — Test Uses Real Customer Data

A CSV fixture copied directly from production contains emails, addresses, and access tokens. It reproduces a rare bug.

**Question:** How do you preserve reproducibility without storing sensitive data?

**Hint:** Synthesize or sanitize the data; preserve structural properties triggering the bug such as length, Unicode characters, nulls, numeric boundaries, and states. Strip tokens/PII and record the fixture's origin.

### Scenario I — Differential Test Passes Yet Results Are Wrong

Both new and old implementations return the wrong tax total because both call the same buggy helper.

**Question:** Why did differential testing miss it?

**Hint:** The two implementations are not independent in that logic; both share the bug. Use expected values from independent specifications/calculations and test boundaries. Differential testing finds differences, not absolute truth.

### Scenario J — Refactoring Eliminates Private Helper

A test fails because `calculateDiscountInternal` is no longer called, even though the public quote and side effects are unchanged.

**Question:** Is the test locking an implementation detail?

**Hint:** Likely yes. Check whether the assertion is needed by consumers or contracts. If it only checks a private call, migrate to the public boundary or a meaningful new policy contract.

### Scenario K — Legacy Code Has a Dangerous Bug

Legacy code allows negative quantities and produces negative totals. The team decided this is a bug and requires rejecting the input.

**Question:** Should a characterization test expecting negative totals be kept?

**Hint:** Document the finding in an issue or diagnostic fixture if needed, while long-term tests should describe approved behavior: reject input with no side effects. Add a regression test for the bug; do not turn the defect into a contract.

### Scenario L — Test Must Boot the Entire Application

To test a discount calculation, the team has to start an HTTP server, database, queue, and email client.

**Question:** What does this say about boundaries?

**Hint:** Either the calculation is coupled too tightly to orchestration or the test chose the wrong boundary. Find a way to call via a public API with boundary fakes, then extract pure calculations where sensible. Keep whole-app integration tests for flows, just not for every small formula.

## 16. Review Checklist: Is the Characterization Suite Reliable?

### A. Behavioral Scope

- Did we choose the right public boundary/use case and survey callers?
- Do expectations come from observed outputs, confirmed contracts, or new specs?
- Are happy paths, boundary cases, invalid inputs, dependency errors, and legacy data covered?
- Are return values, errors, state, side effects, and meaningful ordering recorded?
- Did we avoid directly testing private methods or local implementation details?

### B. Quality of Expected Values

- Are expectations computed/checked independently rather than calling the implementation itself?
- Are existing behaviors classified as keep, bug, unclear, or internal detail?
- Are buggy behaviors marked so they are not accidentally turned into permanent contracts?
- Do boundary values like thresholds, rounding, nulls, empties, and overflow have explicit tests?
- Are golden files/snapshots small, reviewable, and free of sensitive data?

### C. Stability and Side Effects

- Are clocks, randomness, locales, timezones, database order, and feature flags controlled?
- Do tests use fakes/stubs/spies appropriately without over-mocking?
- Do email/payment/queue/database calls run in sandboxes or fakes instead of production?
- Are call counts, payloads, and side-effect ordering asserted when they are contracts?
- Are compensation/retry errors captured with accurate semantics?

### D. Usage During Refactoring

- Did baseline tests pass on legacy code with environment/config recorded?
- Is refactoring done in small steps with tests re-run after each step?
- When tests fail, does the team distinguish regressions, known bugs, intended changes, and overly tight tests?
- Are differential tests backed by independent expected values?
- Are new specification/regression tests added when behavior changes are approved?
- Are tests moved alongside new responsibilities rather than deleted just because an old class disappeared?

**Key point to remember:** Characterization tests capture **currently observable behavior** so maintainers can restructure code with lower risk. They do not prove legacy code is right and do not force every bug to live forever. Choose meaningful boundaries, record independent expectations, control environments and side effects, and classify every discrepancy before deciding to fix it. A good suite builds refactoring confidence because it protects the **contracts that must hold**, without freezing every implementation detail.

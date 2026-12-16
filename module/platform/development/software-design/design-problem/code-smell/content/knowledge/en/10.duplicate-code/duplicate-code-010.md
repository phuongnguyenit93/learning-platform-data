# Testing Variants Before and After Consolidating Code

Seeing two nearly identical code snippets, developers often reach for **Extract Function**, creating a shared helper or moving them into a utility class. That can be a sound refactoring, yet it can also accidentally tie **two distinct business rules** to the same formula. When one rule changes, bugs spill over into the other flow even though both previously operated independently.

The core challenge of **Duplicate Code** is not merely the count of matching lines. You must identify **which knowledge is genuinely shared**, **which variations are intentional differences**, and **how to consolidate without losing each variant's exact behavior**. Testing before and after consolidation provides evidence to answer those questions rather than guessing from code appearance.

Within the **Duplicate Code** chapter of the Code Smell module, this lesson focuses on testing variants: mapping behaviors, crafting distinguishing test cases, capturing legacy behavior, verifying post-refactor outputs, confirming preserved variant differences, and handling side effects or integration contracts. The desired outcome is lower maintenance cost **without erasing real responsibility boundaries**.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **syntactically similar code** from **rules that genuinely share an owner**.
2. Build a test matrix protecting **shared core logic**, **variant-specific branches**, **boundary cases**, and **error precedence** for each variant.
3. Combine **characterization tests**, independent spec-based tests, and before–after **differential tests** to catch regressions.
4. Design consolidations that preserve meaningful differences without turning a shared function into a flag-laden tangle.
5. Verify return values, exceptions, side-effect ordering, API compatibility, and arithmetic risks before deleting old code.

## 1. Before consolidating, know what is actually duplicated

Two snippets with matching statements do not prove they belong in one implementation. At least three situations must be separated.

| Observed form | Example | Diagnostic direction |
| --- | --- | --- |
| **Shared calculation mechanism** | Both WEB and PARTNER split distance into tiers and add weight surcharges identically. | Can extract the **shared mechanism**, keeping remaining policies separate. |
| **One single business rule** | Three flows each enforce a refund cap confirmed to be one shared rule. | Identify **the rule owner** to avoid three copies drifting apart. |
| **Coincidental similarity** | A loyalty program and a promo campaign both use a 14-day window, governed by two independent teams. | Not necessarily mergeable; check reasons to change. |

Suppose two functions both contain **if (days <= 14)**. If one enforces a return deadline and the other a trial period, extracting a shared **isWithinFourteenDays** saves a few lines today yet forces two policies to change together later. *Syntactic* duplication does not mean *knowledge* duplication.

Conversely, if two flows separately implement the exact same agreed shipping-fee formula, keeping two copies increases the risk that updating the rule misses one place. Testing helps verify the extraction boundary.

### 1.1. Questions to answer during review

- What **shared specification** do the two variants follow, and who owns it?
- Which conditions and outputs **must stay identical**?
- Which conditions **are allowed to differ** by channel, contract, or version?
- Have historical changes forced synchronized updates in both places?
- If only one variant changes, should the other change along with it?
- After extracting the shared part, can tests prove both **what matches** and **what differs**?

Asking these first prevents "refactoring done, tests green" when tests only check happy paths and overlook policy exceptions.

## 2. Practice case: two shipping-quote variants

Suppose an e-commerce platform has two delivery-quote channels: **WEB** and **PARTNER**. Both share distance and weight tier rules, yet differ on express surcharges and GOLD customer discounts.

All figures below are **assumptions chosen to illustrate testing techniques**, not real-world carrier tariffs.

### 2.1. Contract of the shared part

Both channels accept a request:

- **distanceKm**: finite number from 0 to 1,000 km.
- **weightKg**: finite number greater than 0 and up to 100 kg.
- **express**: whether express delivery is selected.
- **tier**: STANDARD or GOLD.

Base delivery fee (in **whole VND**) is defined as:

\[
B(d,w) = 18\,500
+ 3\,300 \cdot \max(0,\lceil d \rceil-3)
+ 2\,751 \cdot \max(0,\lceil w \rceil-1)
\]

where **d** is kilometers and **w** is kilograms. The 2,751 VND per weight tier is chosen deliberately so tests expose **1-VND rounding differences**. Boundary values matter: exactly 3 km incurs no extra distance tier, whereas 3.01 km does.

### 2.2. Differences that must be preserved

| Policy | WEB channel | PARTNER channel |
| --- | --- | --- |
| Distance & weight base fee | Same formula **B(d,w)** | Same formula **B(d,w)** |
| Express surcharge | **11,250 VND** | **15,000 VND** |
| STANDARD customer | No discount | No discount |
| GOLD customer | **90%** of post-surcharge fee, rounded **down** (VND) | **95%** of post-surcharge fee, rounded **nearest** (VND) |
| Invalid input | Throws **RangeError** with message **INVALID_QUOTE_INPUT** | Same input contract |

**Consolidation goal:** centralize **only the base-fee formula**. Do not accidentally merge express surcharges, discount rates, or rounding modes, as those are **intentional channel-specific policies**.

### 2.3. Input definition and validation

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";

type QuoteInput = Readonly<{
  distanceKm: number;
  weightKg: number;
  express: boolean;
  tier: CustomerTier;
}>;

function assertValidQuoteInput(input: QuoteInput): void {
  if (
    !Number.isFinite(input.distanceKm) ||
    input.distanceKm < 0 ||
    input.distanceKm > 1_000 ||
    !Number.isFinite(input.weightKg) ||
    input.weightKg <= 0 ||
    input.weightKg > 100 ||
    typeof input.express !== "boolean" ||
    (input.tier !== "STANDARD" && input.tier !== "GOLD")
  ) {
    throw new RangeError("INVALID_QUOTE_INPUT");
  }
}
~~~

Quote functions in this example return a **number representing whole VND**. Input bounds keep multiplications well within safe integer limits. Real monetary systems should use proper money types and rounding policies per product spec; this example multiplies integers before dividing to make rounding explicit.

Validation is assumed to be an **existing shared component** prior to refactoring the base fee. If channels actually differ in input validation rules, diagnose and test them separately rather than forcing unification just because two checks look similar.

## 3. Before refactoring: two similar but non-identical functions

Legacy WEB version:

~~~typescript
function quoteWebBefore(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  const base = 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;

  const withExpress = base + (input.express ? 11_250 : 0);

  if (input.tier === "GOLD") {
    return Math.floor(withExpress * 90 / 100);
  }

  return withExpress;
}
~~~

Legacy PARTNER version:

~~~typescript
function quotePartnerBefore(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  const base = 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;

  const withExpress = base + (input.express ? 15_000 : 0);

  if (input.tier === "GOLD") {
    return Math.round(withExpress * 95 / 100);
  }

  return withExpress;
}
~~~

**Duplicated part:** km/kg tier slicing, tier rates, and base summation. **Intentionally different part:** express surcharge, discount percentage, and rounding mode. The two functions may match on a few inputs, yet that is no reason to force the remaining logic into one shared branch.

If a developer sees over ten identical lines and hastily creates **quoteShipping(input, isPartner)** full of conditionals, line counts drop while coupling both channels' policies together. What matters more is **extracting the exact shared unit of knowledge**.

## 4. Building a variant matrix before editing code

The matrix should span two dimensions:

1. **Business variants:** WEB, PARTNER.
2. **Input/behavioral regions:** below threshold, at threshold, just above threshold, express, GOLD, invalid inputs, rounding cases.

You do not need to test every real number in the domain; select inputs that **distinguish key branches** and permissible differences.

### 4.1. Sample cases with independent expected outputs

| ID | Distance | Kg | Express | Tier | Expected WEB | Expected PARTNER | Purpose |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- |
| A | 3 | 1 | No | STANDARD | 18,500 | 18,500 | Base fee at threshold; both channels equal. |
| B | 3.01 | 1 | No | STANDARD | 21,800 | 21,800 | Just over distance threshold. |
| C | 3 | 1.01 | No | STANDARD | 21,251 | 21,251 | Just over weight threshold. |
| D | 3.01 | 1.01 | Yes | STANDARD | 35,801 | 39,551 | Guards differing express surcharges. |
| E | 3.01 | 1.01 | Yes | GOLD | 32,220 | 37,573 | Guards discount rates and rounding rules. |

Calculation for case D:

\[
B(3.01, 1.01) = 18\,500 + 3\,300 + 2\,751 = 24\,551
\]

For WEB: **24,551 + 11,250 = 35,801 VND**. For PARTNER: **24,551 + 15,000 = 39,551 VND**.

Case E: WEB computes **floor(35,801 × 90 / 100) = 32,220**, while PARTNER computes **round(39,551 × 95 / 100) = 37,573**. If consolidation accidentally applies one rate or one rounding mode to both channels, this case catches it.

**Expected** outputs must be derived from a **confirmed specification** or an oracle independent of the code under edit. Never call the new function to generate expected values—if the new function is wrong, the expectation becomes wrong too.

### 4.2. Invalid-input dataset

Beyond valid inputs, test at least:

| Case | Example | Contract to preserve |
| --- | --- | --- |
| Negative distance | **-0.1 km** | Throws RangeError. |
| Non-finite distance | **NaN**, **Infinity** | Throws RangeError. |
| Over-limit distance | **1,001 km** | Throws RangeError. |
| Zero / negative weight | **0 kg**, **-1 kg** | Throws RangeError. |
| Over-limit weight | **100.1 kg** | Throws RangeError. |
| Wrong flag type at runtime | **express = "true"** | Rejected at validation boundary. |
| Unknown tier at runtime | **"VIP"** | Rejected at validation boundary. |

In type-checked TypeScript code, invalid string literals are caught by the compiler. Yet JSON payloads or cast values can arrive at runtime; adapter tests must verify them. Never use **as QuoteInput** as a substitute for validating untrusted external data.

## 5. Three complementary test layers—none replaces the others

### 5.1. Independent specification tests

For each variant, write expected results from requirements verified by QA or the business owner. These answer: **"Does each channel do what it is supposed to do?"**

This is your strongest defense against **preserving a legacy bug** during consolidation. If old code miscalculated the 3 km boundary, comparing new code only against old code preserves the bug.

### 5.2. Characterization tests for legacy code

When old systems lack documentation, these tests record **current behavior** on representative inputs. They catch accidental behavior changes during refactoring, including quirky behaviors not yet explained.

Still, label them clearly: **"current behavior" does not mean "correct business behavior."** If a characterization test records returning 0 for an invalid method code, do not silently enshrine that as a permanent requirement. Verify and handle it as a separate bug fix if truly wrong.

### 5.3. Before–after differential tests

Run the same inputs through both the **old version** and **new version**, comparing outputs for **the same variant**:

~~~text
WEB before     ──┐
                 ├── same input ──> compare outputs, errors, side effects
WEB after      ──┘

PARTNER before ─┐
                ├── same input ──> compare outputs, errors, side effects
PARTNER after  ─┘
~~~

Never compare **WEB after** against **PARTNER after** expecting equality—confirmed surcharge and discount differences must stay intact. Differential tests catch regressions effectively, yet **prove equivalence with legacy code only on tested inputs**, not correctness across all inputs.

| Test layer | What does it guard? | Risk if used alone |
| --- | --- | --- |
| **Independent spec** | Correctness against confirmed requirements. | May miss legacy edge behaviors or rare quirks. |
| **Characterization** | Existing behavior, including surprising quirks. | Can cement legacy bugs as specs. |
| **Differential** | Before–after equivalence on tested inputs. | Both versions may share the same bug or miss a branch. |

A solid suite blends **all three perspectives**, weighted by feature risk.

## 6. Refactoring: extract shared mechanism, keep policies separate

Once variants are mapped and guarded by tests, extract only the **base fee**:

~~~typescript
function deliveryBaseFeeVnd(input: QuoteInput): number {
  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  return 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;
}

function quoteWebAfter(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const withExpress = deliveryBaseFeeVnd(input) +
    (input.express ? 11_250 : 0);

  if (input.tier === "GOLD") {
    return Math.floor(withExpress * 90 / 100);
  }

  return withExpress;
}

function quotePartnerAfter(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const withExpress = deliveryBaseFeeVnd(input) +
    (input.express ? 15_000 : 0);

  if (input.tier === "GOLD") {
    return Math.round(withExpress * 95 / 100);
  }

  return withExpress;
}
~~~

**Why not put both policies in one function?** Because the spec confirmed only **the base-fee formula** must change together. Surcharges and discounts have separate owners or change cycles. The two `after` functions still share a few similar lines, and that **can be right by design**.

**Why keep calling `assertValidQuoteInput` in each channel?** Because each is a direct public entry point enforcing the same input contract. The extracted **deliveryBaseFeeVnd** assumes validated input. If multiple callers invoke the shared helper directly, make preconditions explicit or provide a safe API rather than relying on implicit promises.

### 6.1. Shared vs. separate boundaries after consolidation

~~~mermaid
flowchart TD
  W["quoteWebAfter"] --> V["assertValidQuoteInput"]
  P["quotePartnerAfter"] --> V
  W --> B["deliveryBaseFeeVnd: shared mechanism"]
  P --> B
  W --> WC["WEB: express 11,250; GOLD 90%, floor"]
  P --> PC["PARTNER: express 15,000; GOLD 95%, round"]
~~~

This diagram underscores **sharing what shares a reason to change**, without forcing differing parts into obscure flags. If product later confirms another genuinely shared policy, extract it with matching tests.

### 6.2. Behavior-preserving refactoring does not eliminate every similar line

A measurable goal here is moving from two base-fee formulas that could drift to **one commonly owned formula**, while both channels keep their contractually separate discount formulas.

If a reviewer sees the remaining similarity and demands merging further, ask whether the remaining parts **still share a reason to change**. Never turn independent promotion rules into shared dependencies merely to cut line count.

## 7. Reusable tests across all variants

Instead of writing the entire suite for WEB and copy-pasting another for PARTNER, share the **test harness structure** while keeping **per-channel expectations**.

### 7.1. Clearly labeled fixture table

~~~typescript
type Channel = "WEB" | "PARTNER";

type QuoteFixture = {
  name: string;
  input: QuoteInput;
  expected: Record<Channel, number>;
};

const quoteFixtures: QuoteFixture[] = [
  {
    name: "at the base thresholds",
    input: {
      distanceKm: 3,
      weightKg: 1,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 18_500, PARTNER: 18_500 }
  },
  {
    name: "just above the distance threshold",
    input: {
      distanceKm: 3.01,
      weightKg: 1,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 21_800, PARTNER: 21_800 }
  },
  {
    name: "just above the weight threshold",
    input: {
      distanceKm: 3,
      weightKg: 1.01,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 21_251, PARTNER: 21_251 }
  },
  {
    name: "express, standard customer",
    input: {
      distanceKm: 3.01,
      weightKg: 1.01,
      express: true,
      tier: "STANDARD"
    },
    expected: { WEB: 35_801, PARTNER: 39_551 }
  },
  {
    name: "express, gold customer",
    input: {
      distanceKm: 3.01,
      weightKg: 1.01,
      express: true,
      tier: "GOLD"
    },
    expected: { WEB: 32_220, PARTNER: 37_573 }
  }
];
~~~

Test fixtures must be audited against the spec. Expected numbers are hardcoded independently; never call **deliveryBaseFeeVnd** inside expected fields, or the same bug leaks into tests.

### 7.2. Running the same fixtures for before and after

~~~typescript
type QuoteFunction = (input: QuoteInput) => number;

type Implementation = {
  channel: Channel;
  before: QuoteFunction;
  after: QuoteFunction;
};

const implementations: Implementation[] = [
  {
    channel: "WEB",
    before: quoteWebBefore,
    after: quoteWebAfter
  },
  {
    channel: "PARTNER",
    before: quotePartnerBefore,
    after: quotePartnerAfter
  }
];

for (const impl of implementations) {
  describe(impl.channel + " delivery quote", () => {
    for (const fixture of quoteFixtures) {
      it(fixture.name, () => {
        const expected = fixture.expected[impl.channel];
        const oldValue = impl.before(fixture.input);
        const newValue = impl.after(fixture.input);

        // Both versions must match the specification.
        expect(oldValue).toBe(expected);
        expect(newValue).toBe(expected);

        // Also, refactoring did not alter this variant's output.
        expect(newValue).toBe(oldValue);
      });
    }
  });
}
~~~

This uses illustrative Jest/Vitest syntax, assuming the functions above are in scope or properly imported.

There are **three distinct checks**: before–expected spots legacy bugs; after–expected guards business rules; after–before catches refactoring regressions. In legacy systems, if `before` diverges from spec, **address and document the discrepancy** before requiring old–new parity.

### 7.3. Dedicated tests for what MUST differ

Tests verifying each channel against its own expectations can be enough. Yet when a key requirement is "preserve variant differences," a test highlighting **the meaningful delta** helps reviewers spot accidental policy merges:

~~~typescript
it("keeps channel-specific express and GOLD policies", () => {
  const input: QuoteInput = {
    distanceKm: 3.01,
    weightKg: 1.01,
    express: true,
    tier: "GOLD"
  };

  expect(quoteWebAfter(input)).toBe(32_220);
  expect(quotePartnerAfter(input)).toBe(37_573);
  expect(quoteWebAfter(input))
    .not.toBe(quotePartnerAfter(input));
});
~~~

Never assert **expect(web).not.toBe(partner)** for **every input**: in case A, both channels intentionally return 18,500 VND. Divergence is required only in scenarios confirmed to follow differing policies.

## 8. Testing invalid inputs and error types

Both old and new code invoke **assertValidQuoteInput**. Even when validation itself was not extracted in this edit, protect it to catch accidental omissions or ordering changes.

~~~typescript
const validInput: QuoteInput = {
  distanceKm: 3,
  weightKg: 1,
  express: false,
  tier: "STANDARD"
};

const invalidInputs: QuoteInput[] = [
  { ...validInput, distanceKm: -0.1 },
  { ...validInput, distanceKm: Number.NaN },
  { ...validInput, distanceKm: Number.POSITIVE_INFINITY },
  { ...validInput, distanceKm: 1_001 },
  { ...validInput, weightKg: 0 },
  { ...validInput, weightKg: -1 },
  { ...validInput, weightKg: 100.1 }
];

for (const impl of implementations) {
  for (const input of invalidInputs) {
    it(impl.channel + " rejects invalid input", () => {
      expect(() => impl.before(input)).toThrow(RangeError);
      expect(() => impl.after(input)).toThrow(RangeError);
    });
  }
}
~~~

If the **INVALID_QUOTE_INPUT** message or error code is part of the caller contract, assert that too. Never check merely "throws something," since a **TypeError** from null dereferencing differs from an intentional validation **RangeError**. For untrusted payloads, HTTP/JSON parsers must also test missing fields, wrong types, and non-object inputs.

Also watch **error precedence** when multiple conditions fail at once: know which error callers expect first—or whether all errors must be collected—before restructuring logic. Changing a function from returning an error object to throwing an exception is a contract change, not mere reorganization.

## 9. Checking additional boundary values and invariant relations

A five-row fixture table is a good start, yet insufficient to guard the full domain. Supplement it with **equivalence partitioning**, **boundary values**, and **invariant properties**.

### 9.1. Tier-based equivalence partitions

With **ceil**, values within the same tier yield identical outputs when other inputs stay fixed. For example:

- Distances **3.01 km** and **3.99 km** both fall in the first extra distance tier.
- Weights **1.01 kg** and **1.99 kg** both fall in the first extra weight tier.
- Exactly **3 km** differs from **3.01 km**.
- Exactly **1 kg** differs from **1.01 kg**.

These relational tests catch **floor instead of ceil**, **> instead of >=**, or off-by-one tier errors in shared code.

### 9.2. Properties that hold within the same policy

For valid inputs with fixed **tier** and **express**:

- Channel quotes **never decrease** as distance or weight rises (under the assumed formula).
- A GOLD quote is **never higher** than a STANDARD quote for the same channel and remaining inputs.
- Enabling express **never lowers** the fee.
- Results are always **non-negative integer VND** within valid bounds.
- For identical inputs, before and after versions of **the same channel** must return equal results.

These properties follow the example spec; in real products with free tiers, price caps, or complex promos, some relations may not hold. Never treat property-based tests as independent proof unless the properties themselves are confirmed.

### 9.3. Example same-tier relational tests

~~~typescript
it("uses the same distance band for 3.01 and 3.99 km", () => {
  const base: QuoteInput = {
    distanceKm: 3.01,
    weightKg: 1,
    express: false,
    tier: "STANDARD"
  };

  expect(quoteWebAfter(base)).toBe(
    quoteWebAfter({ ...base, distanceKm: 3.99 })
  );
});

it("increases the base fee just above 3 km", () => {
  const base: QuoteInput = {
    distanceKm: 3,
    weightKg: 1,
    express: false,
    tier: "STANDARD"
  };

  expect(quoteWebAfter({ ...base, distanceKm: 3.01 }))
    .toBe(quoteWebAfter(base) + 3_300);
});
~~~

To broaden coverage, generate reproducible valid inputs with a fixed seed and run differential tests. On failure, log **the seed and minimal failing input**. Still, a thousand random cases never replace targeted tests right on the 3 km and 1 kg boundaries or rounding edges.

## 10. Why "before = after" testing can mislead you

### 10.1. Both old and new code share the same bug

Suppose legacy code calculated distance tiers with **Math.floor(distanceKm)** instead of **Math.ceil(distanceKm)**, and new code extracted that formula verbatim. Differential tests stay green because both return the same wrong answer at **3.01 km**. That is why **independent spec-based expectations** are mandatory.

### 10.2. Tests only pick inputs where variants coincide

If tests cover only STANDARD, non-express, at base thresholds, both channels return 18,500 VND. A refactor accidentally wiping out PARTNER's policy goes undetected.

Select **distinguishing inputs**: express for surcharges, GOLD for discounts, and amounts producing fractional percentages for rounding. Here, case **E** guards those exact differences.

### 10.3. Tests compute expected values using the same formula

~~~typescript
// Avoid computing expected values with the implementation under test.
const expected = deliveryBaseFeeVnd(input) +
  (input.express ? 11_250 : 0);
~~~

If `deliveryBaseFeeVnd` is buggy, `expected` inherits the bug. Use hand-calculated business tables or a verified independent oracle instead. You may reuse **test runner scaffolding**, yet keep **expected-value derivation** strictly independent.

### 10.4. Comparing return values while ignoring side effects

Two methods can return the same amount yet differ in the order of **audit logging**, **state transitions**, **event emission**, or **payment gateway calls**. When consolidating code with I/O, comparing a returned number is insufficient.

### 10.5. Overly broad snapshots without understanding the contract

Golden masters or snapshots help capture large outputs, yet snapshots can include dynamic fields, arbitrary ordering, random IDs, or sensitive data. Pin or normalize non-contract fields, and review snapshot diffs carefully—never mass-update snapshots blindly just to make builds pass.

## 11. Variants with side effects must test execution order too

Suppose an order-confirmation flow differs between WEB and PARTNER in event-emission timing, retries, or notifications. Extracting shared logic that accidentally moves an operation can alter event counts, transactions, and execution order.

Map out **observable execution traces**:

| Scenario | What to observe | Testing approach |
| --- | --- | --- |
| Success | Order of reads, writes, and events per contract. | Spy/mock recording meaningful call sequences. |
| Invalid input | Zero payment writes or fulfillment actions. | Assert gateway is never invoked. |
| External failure | Error is mapped and compensated appropriately. | Integration test with simulated failure. |
| Retried identical request | No duplicate charges or orders if idempotency is required. | Repeat request test with same idempotency key. |
| Concurrent requests | Inventory or payment invariants remain unbroken. | Integration/transaction tests at data-owning layer. |

Tests can assert **the order of significant side effects**, yet should not lock down non-contract internal helper calls. If Extract Function changes internal call wiring while observable results and side effects stay valid, tests should continue passing.

### 11.1. Example recording side-effect ordering

~~~typescript
type EventSink = {
  record: (event: string) => void;
};

function processAcceptedOrder(
  sink: EventSink,
  orderId: string
): void {
  sink.record("validated:" + orderId);
  sink.record("reserved:" + orderId);
  sink.record("confirmed:" + orderId);
}

it("preserves the required event order", () => {
  const events: string[] = [];
  processAcceptedOrder(
    { record: event => events.push(event) },
    "order-1"
  );

  expect(events).toEqual([
    "validated:order-1",
    "reserved:order-1",
    "confirmed:order-1"
  ]);
});
~~~

This illustrates testing an observable event sequence, not a real transactional order workflow. In production, do not infer from an in-memory event array that network calls were durably committed; test persistence and failure-recovery at integration layers.

## 12. Preserving API and data contracts during consolidation

When duplicated code spans layers, refactoring can affect public surfaces even if you only meant to "extract a helper." Verify:

- **Return types and shapes:** whole VND integers, error objects, null vs. undefined.
- **Units:** cents, VND, milliseconds, seconds, calendar days.
- **Exceptions and error codes:** error classes, stable messages, precedence when multiple checks fail.
- **Processing order:** round before or after discount; tax before or after discount; log before or after validation.
- **Serialization:** DTO/JSON field names, types, defaults, and ordering if required by contract.
- **Compatibility:** external callers may still rely on legacy APIs, especially in versioned libraries or services.

Place the shared part in a **sensible owning location**. If a domain policy must import an HTTP client or UI formatter just to reuse a calculation, dependency boundaries are skewed. A **pure function** or clearly named policy module is easier to test and carries fewer dependencies than an ownerless grab-bag utility.

### 12.1. Currency rounding: same math, different contract

With money, changing when rounding happens can shift results by single units:

~~~typescript
const subtotalVnd = 35_801;

const discountAfterWholeSubtotal =
  Math.floor(subtotalVnd * 90 / 100);

// This is not necessarily equal to rounding each line item and summing.
~~~

If legacy code rounded on the **total** while new code splits into helpers rounding each **component**, outputs may diverge. Tests on fractional-producing values are essential. For real financial data, pick money representations with explicit rounding semantics rather than casual floating-point accumulation.

## 13. Do not collapse two variants into one flag-ridden function

A common anti-pattern merges every difference into a single function:

~~~typescript
function quoteDeliveryWithFlags(
  input: QuoteInput,
  isPartner: boolean,
  usePartnerDiscount: boolean,
  usePartnerRounding: boolean
): number {
  // Each flag opens another branch;
  // combinations matching no real policy become representable.
  throw new Error("Not implemented: example of a risky interface");
}
~~~

Three booleans technically permit **eight combinations**, whereas the business domain has only two meaningful configurations. That creates invalid states, complicating testing and contract clarity.

If a unified dispatch point is needed at orchestration level, accept a named channel type and delegate to the proper policy rather than exposing every flag combination publicly:

~~~typescript
function quoteByChannel(
  channel: Channel,
  input: QuoteInput
): number {
  switch (channel) {
    case "WEB":
      return quoteWebAfter(input);
    case "PARTNER":
      return quotePartnerAfter(input);
  }
}
~~~

Here, the dispatcher does not **redefine** discount policies. The shared core has one owner, while each channel retains a clear function. As variants and complexity grow, channel strategies may make sense; for two small variants, two explicit functions may be the simplest choice.

## 14. Testing against future policy drift

Consolidating code is a design bet about **future changes**, not just today's build. Thus tests must guard two classes of statements:

1. **Shared mechanism:** when distance tiers change, both WEB and PARTNER receive the change under the same rule.
2. **Channel-specific policy:** when PARTNER incentives change, WEB must not change along with it.

Express this clearly via config tests or contract tests specifying each channel's surcharges and rates. You need not freeze every constant across dozens of tests, yet at least include business tests sufficient to catch accidentally swapping one channel's policy values with the other's.

### 14.1. When a variant truly splits off its rule

Suppose PARTNER later adopts different weight tiers from WEB. Then **deliveryBaseFeeVnd** is no longer fully shared knowledge. Resist stuffing conditionals into the helper to pretend both flows still match.

Instead:

- Confirm with owners that the rules have genuinely split.
- Update the variant matrix and tests so certain inputs are now **expected to differ**.
- Identify what remains shared: perhaps only tier counting, while unit rates belong to channel policies.
- Choose a clean structure, such as two independent policies sharing a **tier-counting** helper, or stopping sharing altogether if mechanics diverge too.

A sound abstraction allows **sharing what must match** and **varying what may differ**. If editing one channel forces adding flags to a shared helper, re-evaluate the boundary.

## 15. From unit tests to integration tests

For pure code like the base-fee example, unit tests suffice to check formulas and branches. Yet in real systems, a quote travels through multiple layers:

~~~mermaid
flowchart LR
  INPUT["WEB/PARTNER request"] --> ADAPTER["Parse & validate"]
  ADAPTER --> QUOTE["Quote policy"]
  QUOTE --> RESPONSE["DTO/response"]
  RESPONSE --> UI["Display interface"]
~~~

Consider tests at each boundary:

| Layer | Test question | Why needed? |
| --- | --- | --- |
| **Unit** | Are formulas and branches right? | Catches calculation and variant bugs. |
| **Application** | Was the right channel selected with mapped data? | Catches callers invoking the wrong implementation or mis-mapping. |
| **API contract** | Do payloads use expected field names, units, error codes? | Protects clients and external systems. |
| **Integration** | Are results persisted/emitted per obligation? | Protects side effects and observable records. |
| **Critical business flow** | Do users of each channel see right fees and notices? | Catches cross-layer drift missed by isolated unit tests. |

You do not need E2E tests for every input combination. Distribute tests by risk: formulas and boundaries in unit tests; contracts and cross-layer behavior in targeted integration/E2E tests.

## 16. End-to-end safe code-consolidation workflow

### Step 1 — Scope the duplication and identify variants

Mark structurally similar blocks, list callers, and note current differences. Read PR/bug history to confirm whether similarity reflects a shared requirement or copy-pasting. If policy ownership is unclear, do not merge yet.

### Step 2 — Build a shared/separate table

Create a table like Section 2: shared base fee, channel-specific surcharges and discounts. For each difference, record business rationale and owner. This table anchors the Extract Function scope.

### Step 3 — Confirm contracts and build an independent oracle

Pick exact boundary cases, branch-triggering cases, and cases where variants must yield different results. Compute expectations from the spec, never from the newly extracted helper. If legacy code violates specs, log the bug separately.

### Step 4 — Capture current behavior, including side effects

Run characterization/differential tests across meaningful paths, recording errors, execution order, and edge cases. Control time, randomness, and external inputs so tests stay deterministic.

### Step 5 — Extract the smallest shared core

First apply Extract Function strictly to the shared mechanism; keep policy-specific branches separate. Avoid renaming public APIs, changing error types, or shifting rounding order simultaneously unless required. Run before–after tests for every variant at each step.

### Step 6 — Migrate callers and remove copies

Verify callers invoke the right variant and no duplicated branches of the shared rule remain. If compatibility wrappers remain, document when they can be retired. For public APIs, never drop signatures in active consumer use without a migration plan.

### Step 7 — Evaluate maintainability outcomes

Does changing the **shared mechanism** still require editing multiple copies? Does editing **PARTNER** policy alter WEB? Do tests catch critical regressions? Did line count drop while flag count spiked?

**Completion criteria** are not merely green tests or shorter code, but **clearer responsibilities and changeability**, with each channel's behavior protected.

## 17. Which metrics support decisions and verification?

| Metric / signal | How to use it | Limitations |
| --- | --- | --- |
| **Number of similar snippets** | Prioritizes candidate areas to read. | Syntactic duplication does not equal shared policy. |
| **Edit sites per shared-rule change** | Measures update cost and omission risk. | Valid cross-layer edits can still span multiple files. |
| **Variant branch count** | Spots when a shared helper is filling up with flags. | Many variants can still be valid if contracts are clear. |
| **Distinguishing test case count** | Ensures tests exercise intentional differences. | Case count never substitutes for expectation quality. |
| **Branch/mutation coverage** | Finds untested branches or math bugs missed by assertions. | High coverage does not prove the spec is right. |
| **Regression bug history** | Shows whether duplication caused drift or missed updates. | Zero recorded bugs does not mean zero risk. |
| **Cohesion of shared part** | Checks whether the helper has one responsibility and minimal dependencies. | Cannot be judged solely by class names or line counts. |

A strong post-refactor signal: updating **base-fee tier rates** happens in one place with tests covering both channels, while changing channel-specific incentives leaves the other channel's code untouched.

## 18. Counterexamples: when NOT to consolidate

### 18.1. Two policies with independent lifecycles

A free trial and a return policy both currently specify 14 days. A shared **isWithin14Days** function can entangle two business groups, especially without a shared owner. Time-comparison math can share a **pure date utility**, while **day counts and deadline rules** deserve independent owners.

### 18.2. Similar-looking functions with different side-effect order

One channel must authenticate a partner before logging a request; another must audit rejections before returning errors. Consolidate only when tests prove these behavioral differences remain intact, or when requirements confirm they can unify.

### 18.3. Building a giant utility dumping ground

Putting fee math, money formatting, HTTP validation, and email sending into **CommonUtils** solely to remove local clones creates a **Large Class** and cross-layer coupling. Any shared location needs a **specific responsibility and reason to change**.

### 18.4. Misreading "Don't Repeat Yourself" as "zero matching lines"

A CSV adapter and a JSON adapter may both assign **customerId**, **orderId**, and **amount**. Keeping two mappers separate reflects two integration contracts despite similar lines. Merge only where semantics and real maintenance costs align, rather than chasing zero syntactic repetition.

### 18.5. Tests over-coupled to implementation details

If tests assert every internal helper is called exactly N times, Extract Function can fail tests even while external outputs and behavior stay identical. Lock down call order/counts only when they are a **meaningful contract**; otherwise test business outcomes and essential side effects.

## 19. Self-assessment exercises

### Exercise A — Ready to consolidate yet?

Return processing and contract cancellation both check **daysSincePurchase <= 14**. They are managed by two business teams with no recorded change history yet.

**Analysis hint:** Insufficient evidence. Confirm whether both limits share the same spec, effective date, owner, and reason to change. You can share pure duration math if helpful, without blindly sharing the 14-day policy.

### Exercise B — Which test catches a mistaken discount merge?

After refactoring, a developer applies **GOLD 90%, Math.floor** to both WEB and PARTNER. Existing tests only check **STANDARD, non-express**.

**Analysis hint:** Current tests never hit the differing branch. Add **3.01 km, 1.01 kg, express, GOLD** expecting WEB **32,220** and PARTNER **37,573**. Per-channel spec tests and before–after differential tests will catch the mistake.

### Exercise C — A boundary bug in the shared part

A developer replaces **Math.ceil(distanceKm)** with **Math.floor(distanceKm)**. Tests only use integer distances like 3 and 4 km.

**Analysis hint:** Integer distances fail to distinguish the two rounding functions. Add **3.01 km** or **3.99 km** to verify stepping up right past 3 km, alongside testing exactly 3 km.

### Exercise D — Differential tests pass yet business logic is wrong

Both old and new functions compute weight surcharge at **2,751 VND**, even though product docs changed it to **3,000 VND**. All before–after tests are green.

**Analysis hint:** Before–after parity does not prove spec compliance. Add independent tests from the new policy; ship the price update as a targeted bug fix/policy change rather than mixing it into structural refactoring.

### Exercise E — Side effects shifted

Duplicated code both logged audit trails and processed refunds. After extracting a helper, rejected requests return before **audit.recordAttempt**, violating the requirement to log all attempts.

**Analysis hint:** That is a behavioral regression. Tests must verify audit events fire on both allowed and rejected paths, respecting security and ordering contracts. Refactoring must preserve that obligation or separate an approved change.

### Exercise F — Should every channel-specific branch be deleted?

WEB and PARTNER share the base-fee formula, while surcharges and GOLD rates differ. A reviewer demands removing both functions in favor of one **calculateFee(input, channel, usePartnerRounding)**.

**Analysis hint:** Evaluate boundaries and invalid combinations. Keeping two clearly named policies calling a shared base-fee function is cleaner. One function taking multiple independent flags obscures responsibility and expands the test matrix without removing meaningful duplication.

## 20. Checklist before opening a consolidation pull request

- **Evidence:** do similar snippets genuinely represent shared knowledge/mechanisms, or coincidental overlap?
- **Ownership:** which components own the shared core and the separate policies?
- **Variants:** is there a complete table of permitted differences and the inputs triggering them?
- **Oracle:** are expected test values derived from an independent spec rather than computed by the new code?
- **Regressions:** were before–after comparisons run for **each variant**, covering boundaries, invalid inputs, and error precedence?
- **Side effects:** are observable actions, ordering, exceptions, and audit obligations preserved?
- **Compatibility:** are API contracts, units, rounding, stored data, and external callers intact?
- **Separation of concerns:** was the shared part extracted without stuffing independent policies behind flags?
- **Test scope:** are unit, contract, and integration tests balanced by risk?
- **Done criteria:** do shared-rule changes touch fewer places while separate variants remain independently changeable?

A clear pull request description might read:

> **Problem:** WEB and PARTNER duplicate the distance/weight tier formula, risking missed updates when rates change.  
> **Shared scope:** extracted `deliveryBaseFeeVnd`, keeping the exact formula.  
> **Separate scope:** WEB express 11,250 VND, GOLD 90% floor; PARTNER express 15,000 VND, GOLD 95% round.  
> **Verification:** independent fixture table covering 3 km and 1 kg boundaries, express, GOLD, and invalid inputs; differential tests across both channels.  
> **Unchanged:** API signatures, error contracts, and per-channel outputs.

This gives reviewers a **verifiable behavioral commitment** rather than a vague "reduced duplicate code."

## Conclusion

Safely consolidating Duplicate Code starts with **seeing the variants clearly**, not hitting Extract Function first. Confirm what knowledge is truly shared, document intentional differences, establish independent expected results, test before and after for every variant, and check boundaries, errors, rounding, side effects, and integration contracts. Differential tests guard equivalence; spec-based tests guard correctness; characterization tests anchor poorly documented legacy behavior. When these test layers reinforce one another, you can **share what must change together and keep separate what has independent reasons to change**, cutting maintenance risk without losing business meaning.

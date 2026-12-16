# Distinguishing Essential Input Data from Derivable State

A function taking many parameters often forces callers to remember the order, meaning, and relationships among values. That is a signal of **Long Parameter List**. Yet the solution is not always wrapping all parameters in one object: sometimes a function accepts both **source data** and **values computable from that data**, forcing callers to maintain multiple versions of the same truth.

This lesson belongs to the **Long Parameter List** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module's goal is identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, using context, tests, and metrics to locate responsibility and maintainability risks, and choosing appropriate refactorings. For long parameter lists specifically, the most important question in this lesson is:

> **Which values must the caller actually provide because they are independent and carry domain meaning, and which can the function reliably derive from information it already has?**

Answering that requires identifying the source of truth, when rules apply, responsibility boundaries, and computation cost. A value that *looks* derivable sometimes still must be passed explicitly because it represents a decision finalized in the past.

## 1. What Does a Long Parameter List Signal?

Consider this call:

~~~ts
createQuote(
  "q-24",
  items,
  "vip",
  true,
  10_000,
  1_000,
  1_299,
  10_299
);
~~~

Readers cannot tell what `1_000` and `1_299` represent, or why the call passes the subtotal before discount, the discount, and the final payable amount together. A caller could accidentally swap two `number` arguments and TypeScript would still compile.

A long parameter list can lead to:

- **Poor readability at the call site:** having to open the function definition to interpret each argument.
- **Hard-to-guarantee consistency:** multiple parameters describing the same entity can contradict one another.
- **Poor extensibility:** adding one parameter can force updates across many callers and tests.
- **Blurred responsibilities:** callers must know too many internal calculation steps of the callee.
- **Weak typing:** multiple adjacent `string`, `number`, or `boolean` parameters without semantic distinction.

Still, **parameter count is not an absolute criterion**. A mathematical function taking six independent quantities with clear names and a clear contract can be completely appropriate. Conversely, a function taking only two parameters typed `any` and `options: Record<string, unknown>` can be much harder to understand.

| Observed signal | Hypothesis to test | Possible appropriate direction |
| --- | --- | --- |
| Multiple values describing the same order | Function passes both source data and results derived from it | Compute derived values at the rule owner, after verifying semantics |
| Multiple parameters pulled from the same object | Caller is unpacking a natural structure | **Preserve Whole Object** when dependency boundaries fit |
| A parameter group always travels together with shared meaning | Missing explicit domain concept | **Introduce Parameter Object** with clear naming and invariants |
| Many boolean flags and mode codes | Function holds multiple behaviors or an ambiguous contract | Clarify intent with types, split use cases, or isolate strategies when truly needed |
| Function queries multiple services just to shrink parameter count | Hidden dependencies | Keep dependencies explicit via injection or snapshot data |

## 2. Three Data Categories to Distinguish

### 2.1. Independent, essential input data

These are values that **cannot be uniquely determined from the remaining inputs** under the current contract. The caller or a designated boundary must supply them.

Examples when generating a current price quote:

- Cart line items with unit prices and quantities.
- The customer's confirmed membership tier for this quote.
- Whether the customer chose expedited delivery.
- A system-assigned quote identifier.
- Currency or policy region if the app supports multiple and cannot infer them from cart data.

These values can be **grouped into a meaningful object**, yet they remain genuine inputs. Putting `tier` inside `QuoteRequest` does not turn `tier` into a computable value.

### 2.2. Derived state or computed values

This is data determinable via a known rule from available information:

- `itemCount = sum(quantity)` across line items;
- `subtotalCents = sum(unitPriceCents * quantity)`;
- `discountCents` from subtotal and the specified discount policy;
- `expeditedFeeCents` from the expedited choice **if the fee is fixed and depends on no other facts**;
- `payableCents = subtotalCents - discountCents + expeditedFeeCents`.

If a function already receives the source data and **rightfully owns the rule**, also passing all these computed values creates **multiple sources of truth**: a caller could pass `subtotalCents = 10_000` alongside `payableCents = 8_000` even though the policy only grants a 10% discount.

Derived values are not always cheap to compute. They may be **cached**, stored in a snapshot object, or computed in another layer for performance. In that case, the contract must specify which value is authoritative and how stale state is avoided.

### 2.3. Point-in-time and context-bound finalized values

A discount on an **issued invoice** differs from a discount in a **current quote**. An invoice must reflect the policy applied at the time of the transaction, even if today's policy has changed.

Examples:

- An amount already paid must not be recalculated using today's discount policy.
- An exchange rate locked at checkout may need to be stored even though today's rate can be queried.
- Tax rates or promotional codes bound to a policy version may need storage for auditability.
- A confirmed shipping address on an order must not automatically change when the customer updates their profile address.

These values **may once have been computed**, yet under a historical contract they become **independent facts of a finalized record**. Never strip them from an API merely because a similar formula could be re-run.

| Value kind | Example | Should it be passed? | What to verify |
| --- | --- | --- | --- |
| Source data | Cart lines, expedited selection | Usually needed at the quote boundary | Is it genuinely the user's choice for the current point in time? |
| Pure, cheap derived value | Total item count from lines | Usually computed at the rule owner | Do all callers define "quantity" the same way? |
| Derived from policy rules | VIP discount amount | Can be computed if the **exact policy version** is known | Where is the policy loaded from and is it stable within one calculation? |
| Derived from external service | Shipping fee from a carrier quote API | May need to pass a pre-fetched **shipping quote** | What are the validity window, carrier, currency, and conditions? |
| Historical snapshot | Issued invoice charged amount | Usually must be stored/passed to preserve history | Are immutability guarantees, audit needs, and refund rules respected? |
| Computed cache | Stored cart total for optimization | Depends on consistency and performance contract | Who updates the cache, when is it invalidated, is freshness checked? |

## 3. Source of Truth: Criteria for Removing Redundant Parameters

Suppose `total` and `lines` are passed together. Identify the **source of truth**:

1. If `lines` is the input data and the total must always equal the sum of lines, `total` is derived.
2. If `total` is the final settled amount from a payment gateway while `lines` is kept for display, `total` may be the authoritative transaction fact.
3. If `total` is an expensive cached result, recomputing it could incur heavy cost; cache invalidation rules must be defined.
4. If `total` originates from an external system, you may need to trust the validated figure rather than applying a different local rule.

**A value being mathematically derivable does not automatically make it contractually derivable.** Before removing a parameter, prove all four conditions:

- The remaining inputs provide **complete information**;
- The calculation rule is **identified with the right version and point in time**;
- The receiving component is the **right owner for the calculation**;
- Recomputing **does not change observable behavior** or impose excessive cost.

If any condition is unclear, do not rush to delete the parameter.

## 4. Running Example: Quote Function Taking Too Many Values

Assume an application uses a single currency, stores money in its smallest unit (cents), and applies current quote rules:

- `vip` customers get 10% off the subtotal; `standard` customers get no discount.
- Expedited shipping adds 1,299 cents.
- Discounts are rounded to the nearest cent using `Math.round`.
- Line items are already validated, unit prices and quantities are non-negative integers, and arithmetic stays within JavaScript's safe integer range.

This example is deliberately simplified to illustrate parameter classification, **not a complete specification of a real payment system**.

### 4.1. Before: source data and derived data mixed together

~~~ts
type Tier = "standard" | "vip";
type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type Quote = {
  quoteId: string;
  tier: Tier;
  expedited: boolean;
  itemCount: number;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

function assembleQuote(
  quoteId: string,
  lines: readonly QuoteLine[],
  tier: Tier,
  expedited: boolean,
  subtotalCents: number,
  discountCents: number,
  expeditedFeeCents: number,
  payableCents: number
): Quote {
  return {
    quoteId,
    tier,
    expedited,
    itemCount: lines.reduce(
      (count, line) => count + line.quantity, 0
    ),
    subtotalCents,
    discountCents,
    expeditedFeeCents,
    payableCents,
  };
}
~~~

The function accepts **eight parameters**, several of which can be computed from the others. The signature fails to state which values belong to the caller and which must stay consistent with one another. A caller could accidentally pass a `payableCents` that disagrees with `subtotalCents - discountCents + expeditedFeeCents`, and the function accepts it.

Classifying the parameters in the **current-quote context**:

| Parameter | Classification | Why |
| --- | --- | --- |
| `quoteId` | Independent input | Quote identifier assigned outside the calculation |
| `lines` | Independent input | Selected item prices and quantities |
| `tier` | Independent input in this example | Confirmed membership tier; not inferable from the cart |
| `expedited` | Independent input | Delivery speed choice |
| `subtotalCents` | Derived | Sum of line totals |
| `discountCents` | Derived if policy is known | Calculated from subtotal and membership tier |
| `expeditedFeeCents` | Derived in this fixed-fee example | Determined by the `expedited` choice |
| `payableCents` | Derived | Subtotal minus discount plus expedited fee |

In a production product, `tier` might depend on the account at confirmation time, and shipping fees might come from a third-party carrier quote. **Do not replace `tier` or `expeditedFeeCents` with a different derivation until the contract is verified.**

### 4.2. First refactoring step: group parameters without changing semantics

To reduce positional-swap risk during migration, first apply **Introduce Parameter Object**:

~~~ts
type QuoteAssemblyInput = {
  quoteId: string;
  lines: readonly QuoteLine[];
  tier: Tier;
  expedited: boolean;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

function assembleQuote(input: QuoteAssemblyInput): Quote {
  return {
    quoteId: input.quoteId,
    tier: input.tier,
    expedited: input.expedited,
    itemCount: input.lines.reduce(
      (count, line) => count + line.quantity, 0
    ),
    subtotalCents: input.subtotalCents,
    discountCents: input.discountCents,
    expeditedFeeCents: input.expeditedFeeCents,
    payableCents: input.payableCents,
  };
}
~~~

At this step, **outputs still come from the exact same parameters as before**. Call order is less error-prone and field names are clearer, yet **multiple sources of truth remain**: `input.payableCents` can still contradict the other fields.

Thus, **turning eight parameters into one object does not automatically eliminate Long Parameter List at the design level**. We have only improved API representation. This is a good intermediate step for migrating callers gradually or preserving the legacy contract while pricing rules are still being verified.

### 4.3. Second step: remove genuinely derivable parameters

Once **business confirmation** establishes that all four monetary amounts are computed from `lines`, `tier`, and `expedited` under the current policy, move calculation responsibility into the quote creator.

~~~ts
export type Tier = "standard" | "vip";

export type QuoteLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type QuoteRequest = Readonly<{
  quoteId: string;
  lines: readonly QuoteLine[];
  tier: Tier;
  expedited: boolean;
}>;

export type Quote = {
  quoteId: string;
  tier: Tier;
  expedited: boolean;
  itemCount: number;
  subtotalCents: number;
  discountCents: number;
  expeditedFeeCents: number;
  payableCents: number;
};

const VIP_DISCOUNT_BPS = 1_000;
const EXPEDITED_FEE_CENTS = 1_299;
const BASIS_POINTS_PER_WHOLE = 10_000;

export function createCurrentQuote(input: QuoteRequest): Quote {
  let itemCount = 0;
  let subtotalCents = 0;

  for (const line of input.lines) {
    itemCount += line.quantity;
    subtotalCents += line.unitPriceCents * line.quantity;
  }

  const discountBps = input.tier === "vip"
    ? VIP_DISCOUNT_BPS
    : 0;
  const discountCents = Math.round(
    subtotalCents * discountBps / BASIS_POINTS_PER_WHOLE
  );
  const expeditedFeeCents = input.expedited
    ? EXPEDITED_FEE_CENTS
    : 0;
  const payableCents =
    subtotalCents - discountCents + expeditedFeeCents;

  return {
    quoteId: input.quoteId,
    tier: input.tier,
    expedited: input.expedited,
    itemCount,
    subtotalCents,
    discountCents,
    expeditedFeeCents,
    payableCents,
  };
}
~~~

Call after the change:

~~~ts
const quote = createCurrentQuote({
  quoteId: "q-24",
  lines: [{ unitPriceCents: 5_000, quantity: 2 }],
  tier: "vip",
  expedited: true,
});
// subtotalCents = 10_000
// discountCents = 1_000
// expeditedFeeCents = 1_299
// payableCents = 10_299
~~~

**Treat step two as a contract change requiring thorough verification**, since callers could previously supply custom-computed amounts or finalized values. If any caller passed outputs from a different rule, the new function could change behavior. Conclude this is behavior-preserving only after verifying that valid callers always used the same policy and rounding rule. If exceptions exist, keep or split a separate contract for them.

### 4.4. Real benefits of step two

- Callers no longer need to know VIP percentages or fee formulas just to create a quote.
- Contradictory monetary figures across arguments are prevented.
- Pricing policy has one clear owner where changes live.
- Calculation tests focus on domain inputs instead of inconsistent derived combinations.
- When the VIP rate changes, callers do not need to update local formulas.

The benefit is not simply "now the function has one parameter." Inside `QuoteRequest` there are still **four essential inputs**, and all four are required in this context. Good design means **having exactly the required inputs**.

## 5. Verification Through Tests and Invariants

Good tests distinguish:

1. **Pre-refactoring behavior:** what inputs the old function accepted, what it returned, and whether it tolerated inconsistencies.
2. **Confirmed contract:** which rule computes current quotes, how rounding works, and whether timing matters.
3. **Post-change behavior:** whether derived values are consistent and cover edge cases.

For `createCurrentQuote` in `quote.ts`, a Vitest example:

~~~ts
import { describe, expect, it } from "vitest";
import { createCurrentQuote } from "./quote";

describe("current quote calculation", () => {
  it("computes VIP discount and expedited fee from input data", () => {
    const quote = createCurrentQuote({
      quoteId: "q-24",
      lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      tier: "vip",
      expedited: true,
    });
    expect(quote).toEqual({
      quoteId: "q-24",
      tier: "vip",
      expedited: true,
      itemCount: 2,
      subtotalCents: 10_000,
      discountCents: 1_000,
      expeditedFeeCents: 1_299,
      payableCents: 10_299,
    });
  });

  it("applies no discount for standard customers", () => {
    const quote = createCurrentQuote({
      quoteId: "q-25",
      lines: [{ unitPriceCents: 2_500, quantity: 2 }],
      tier: "standard",
      expedited: false,
    });
    expect(quote.subtotalCents).toBe(5_000);
    expect(quote.discountCents).toBe(0);
    expect(quote.expeditedFeeCents).toBe(0);
    expect(quote.payableCents).toBe(5_000);
  });

  it("rounds discount to the nearest cent", () => {
    const quote = createCurrentQuote({
      quoteId: "q-26",
      lines: [{ unitPriceCents: 105, quantity: 1 }],
      tier: "vip",
      expedited: false,
    });
    expect(quote.discountCents).toBe(11);
    expect(quote.payableCents).toBe(94);
  });

  it("produces zero totals for an empty cart", () => {
    const quote = createCurrentQuote({
      quoteId: "q-27",
      lines: [],
      tier: "standard",
      expedited: false,
    });
    expect(quote.itemCount).toBe(0);
    expect(quote.subtotalCents).toBe(0);
    expect(quote.payableCents).toBe(0);
  });
});
~~~

In a real system, add boundary validation for invalid inputs, currency precision, large quantities, multiple currencies, stacked promotions, refunds, and integration with persistence/payment systems. The tests above cover only the stated *illustrative* contract.

### 5.1. Invariants to maintain

Under the defined quote policy:

~~~text
itemCount = sum of quantity across all lines
subtotalCents = sum of (unitPriceCents × quantity)
discountCents = round(subtotalCents × discountBps / 10_000)
expeditedFeeCents = expedited ? 1_299 : 0
payableCents = subtotalCents - discountCents + expeditedFeeCents
~~~

These invariants highlight the difference between **passing source facts** and **passing multiple copies of a single calculation**. If a real design rounds per line item instead of on the subtotal, keep that exact rule; changing where rounding happens changes semantics even when formulas look equivalent.

### 5.2. Testing relationships, not just concrete examples

Alongside expected-value assertions, you can check relational properties:

~~~ts
const request = {
  quoteId: "q-property",
  lines: [
    { unitPriceCents: 125, quantity: 2 },
    { unitPriceCents: 340, quantity: 1 },
  ],
  tier: "vip",
  expedited: false,
} as const;

const result = createCurrentQuote(request);
const recomputed =
  result.subtotalCents -
  result.discountCents +
  result.expeditedFeeCents;
expect(result.payableCents).toBe(recomputed);
~~~

This check proves internal consistency across result fields, yet **does not prove** the discount formula matches business rules: if `discountCents` and `payableCents` were both wrong under the same buggy formula, the property would still pass. Therefore, combine property checks with independent expected-value tests, boundary cases, and policy reviews.

## 6. Situations Where You Must Not Re-Derive State

### 6.1. Historical invoices must preserve snapshots

Never replace an invoice-reading API with a call to `createCurrentQuote` over old line items:

~~~ts
type IssuedInvoice = Readonly<{
  invoiceId: string;
  issuedAt: string;
  currency: string;
  chargedCents: number;
  appliedDiscountCents: number;
  pricingPolicyVersion: string;
}>;

function showIssuedAmount(invoice: IssuedInvoice): string {
  return invoice.currency + " " + invoice.chargedCents;
}
~~~

`chargedCents` and `appliedDiscountCents` here are values **finalized at issuance time**. They are stored for display, reconciliation, or auditing. Having `pricingPolicyVersion` does not mean you can replay **every** historical result: original inputs, external fees, rounding rules, and overrides also matter. `showIssuedAmount` only illustrates reading a snapshot, without locale-aware currency formatting.

### 6.2. Computing from global state creates hidden dependencies

A suspect example:

~~~ts
function calculatePrice(lines: readonly QuoteLine[]): number {
  const tier = CurrentSession.user.tier;
  const rate = GlobalSettings.discountRate;
  // ... compute price from tier and rate
  return 0; // illustrative placeholder, not an implementation
}
~~~

The function appears to take one parameter yet depends on **current session state** and **global configuration**. Tests must set up global state, results can vary over time, and callers cannot see which inputs actually determine the price.

A better design passes the **needed context** or injects a policy provider with an explicit contract:

~~~ts
type PricePolicy = Readonly<{
  version: string;
  discountBps: number;
}>;

type PriceRequest = Readonly<{
  lines: readonly QuoteLine[];
  policy: PricePolicy;
}>;

function calculateDiscountCents(input: PriceRequest): number {
  const subtotal = input.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return Math.round(
    subtotal * input.policy.discountBps / 10_000
  );
}
~~~

Here, making `policy` an explicit input is **clearer**. Avoid removing a parameter by replacing it with global state access. If a policy lives in a config store or service, fetch a **validated snapshot at the use-case boundary** and pass it into pure calculation code.

### 6.3. Derived values can be expensive or need transactional consistency

A list of thousands of items might have a cached sum; a shipping fee might come from an external API call; a risk score might require an expensive algorithm. Recomputing inside every helper just to trim parameters can slow down the system or produce inconsistent numbers within the same transaction.

Sensible options include:

- Passing a meaningful **value object/snapshot** with clear validity semantics.
- Computing once in the owning layer and passing the result to downstream steps.
- Caching with explicit invalidation and consistency rules.
- Measuring latency/CPU/memory before recomputing on a hot path.

Passing a precomputed value is **not automatically a smell**; what matters is whether it is clearly defined as an independent input, a valid snapshot, or an error-prone duplicate copy.

## 7. Choosing Refactoring Techniques by Root Cause

| Technique | When appropriate | Risks to check |
| --- | --- | --- |
| **Introduce Parameter Object** | A parameter group expresses one concept such as `PricePolicy`, `DateRange`, or `QuoteRequest` | Merely hiding a long list inside an object, risking a "god object" |
| **Preserve Whole Object** | Caller unpacks multiple properties of an existing object to pass down | Coupling callee to a large model or unneeded infrastructure layer |
| **Replace Parameter with Query** | Callee can fetch the value from state it already owns, and lookup is cheap, stable, and introduces no hidden dependencies | Query has side effects, changes over time, or causes N+1 queries |
| **Extract Function / Move Method** | Many parameters appear because logic lives in the wrong responsibility | Moving methods can alter access boundaries, I/O ordering, or create cyclic dependencies |
| **Separate Query from Modifier** | Function both computes and mutates state, forcing extra flags and parameters | Must preserve side-effect contracts and timing |
| **Replace booleans with clear intent/types** | Multiple flags toggle independent modes; callers struggle with `true, false` | Avoid elaborate enums/strategies when only one real variant exists |
| **Keep snapshot data in the contract** | Finalized outputs, external results, or caches with validity policies | Do not re-derive using current policy or ignore the source of truth |

In many cases, passing an object with a few explicit fields is enough. Seeing a Long Parameter List does not require creating builders, factories, interfaces, or inheritance hierarchies.

### 7.1. Choosing between Preserve Whole Object and a dedicated input object

Suppose we need a delivery address:

~~~ts
type CustomerProfile = {
  id: string;
  fullName: string;
  email: string;
  defaultAddress: {
    city: string;
    postalCode: string;
  };
  loyaltyTier: "standard" | "vip";
};

function calculateDeliveryZone(
  city: string,
  postalCode: string
): string {
  return city + ":" + postalCode;
}
~~~

One option is taking the entire `CustomerProfile`, yet that couples delivery-zone calculation to profile structure when it only needs an address. Across a stable boundary, accepting a small, meaningful `DeliveryAddress` is usually better:

~~~ts
type DeliveryAddress = Readonly<{
  city: string;
  postalCode: string;
}>;

function calculateDeliveryZone(
  address: DeliveryAddress
): string {
  return address.city + ":" + address.postalCode;
}
~~~

`Preserve Whole Object` makes sense when **the whole object itself is the right concept** for the responsibility, not merely to reduce parameter count on a signature. Avoid coupling the domain layer to `HttpRequest`, `ORMEntity`, or `UserSession` just to read two fields.

### 7.2. Turning multiple booleans into clear intent

A call like `sendNotice(user, true, false, true)` is hard to read because the flags obscure purpose. Consider a type like:

~~~ts
type NoticeRequest = Readonly<{
  recipientId: string;
  channel: "email" | "sms";
  urgency: "normal" | "urgent";
  includeAttachment: boolean;
}>;

function sendNotice(input: NoticeRequest): Promise<void> {
  // Actual sending logic belongs to the corresponding implementation.
  return Promise.resolve();
}
~~~

This only models the input; it **does not prove** all three choices belong to one responsibility. If flags produce fundamentally different business workflows, splitting use cases can be better than one shared function with many branches.

## 8. Decision Workflow: Which Values Should Be Passed?

```mermaid
flowchart TD
    A["Long parameter list"] --> B["Name and classify each value"]
    B --> C{"Uniquely determinable from existing data?"}
    C -- "No" --> D["Keep as independent input or group by domain concept"]
    C -- "Appears so" --> E["Check source of truth and policy version"]
    E --> F{"Historical snapshot or finalized external result?"}
    F -- "Yes" --> G["Keep snapshot with explicit validity contract"]
    F -- "No" --> H{"Does callee own the rule and compute safely and cheaply?"}
    H -- "No" --> I["Place calculation in right layer or pass clear value object"]
    H -- "Yes" --> J["Add tests, consolidate onto single source of truth"]
    D --> K["Evaluate API, coupling, and usage cost"]
    G --> K
    I --> K
    J --> K
    K --> L["Verify callers, behavior, and performance after refactoring"]
```

A six-step practical workflow:

**Step 1 — Map data provenance.** For each parameter, note where it originates: user input, database, policy, another calculation, cache, or external service. Clarify **who owns and validates it**.

**Step 2 — Classify by contract.** Label each as "independent," "derived," "finalized snapshot," "policy context," or "cache." Record effective timestamps and currency/units where relevant.

**Step 3 — Inspect callers and inconsistencies.** Do callers compute `total` using multiple formulas? Do any callers send unusual values that the system intentionally accepts? Must legacy records remain untouched?

**Step 4 — Add tests and specify invariants.** Test outputs, rounding, errors, historical records, and side effects. For public APIs, plan compatibility tests and migration steps.

**Step 5 — Make small responsibility-aligned edits.** Convert positional lists to objects first if helpful; then move truly shared calculations to their owner and drop redundant derived values. Do not mix in policy changes.

**Step 6 — Evaluate from the caller's perspective.** Are calls clearer, less prone to contradictory data, easier to test, and less likely to require cascading edits? Did hidden queries, stale caches, or costly recomputations appear?

## 9. How Long Parameter List Relates to Other Code Smells

| Accompanying signal | Design connection | Diagnostic question |
| --- | --- | --- |
| **Long Method** | Function accepts intermediate state for multiple steps mixed in one flow | Can the workflow be split into purposeful calculations? |
| **Large Class** | A class passes many fields across methods because it handles multiple roles | Which fields actually share invariants and responsibilities? |
| **Duplicate Code** | Multiple callers recompute `total` or `discount` before calling | Is the rule semantically identical and deserving one source of truth? |
| **Feature Envy** | Caller reads 10 attributes from an object and forwards them to another function | Should behavior live with the data it uses, or is a value object enough? |
| **Shotgun Surgery** | Adding one API field forces edits across dozens of callers | Is the API exposing internals or missing a proper boundary? |

Never treat "reducing parameter count" as an isolated goal. Stuffing every parameter into a shared `context` object across features can turn a responsibility issue into a **Large Class / God Object**. Letting a function pull fields directly from another layer's objects can increase **Feature Envy**. Changing signatures without migration can trigger **Shotgun Surgery** across consumers.

## 10. Evaluating with Context, Tests, and Metrics

Tools may warn when parameter count crosses a threshold, yet thresholds are heuristics. Combine:

| Evidence | Helps assess | Limitation |
| --- | --- | --- |
| **Parameter count, types, and order** | Are calls hard to read, easy to swap, or hard to extend? | Does not separate valid independent inputs from redundant parameters |
| **Caller count and blast radius** | How many edits and compatibility risks does adding a field create? | Many callers do not imply bad design if the contract is stable |
| **Data provenance and relationships** | Are some fields always computed from the same source? | Requires understanding policies, historical snapshots, and timing |
| **Bug/PR history** | Have callers swapped order, sent mismatched totals, or miscalculated? | Some bugs stem from changing requirements rather than the signature |
| **Characterization/contract tests** | Do signature and calculation-owner changes preserve promised behavior? | Old tests might encode buggy behavior; confirm with business specs |
| **Profiler, benchmark, telemetry** | Does removing caching or recomputing slow down a hot path? | Single measurements mislead; use representative load and environments |

A change is valuable when **callers need to know fewer details**, data contradictions drop, and calculation ownership becomes clearer. A nice object name or lower parameter count alone proves nothing.

## 11. Practice Scenarios

### Scenario A — Image encoding with six independent parameters

`encodeImage(pixels, width, height, colorSpace, quality, outputFormat)` has six parameters. `width` and `height` could be derived if `pixels` were a full image object, yet if `pixels` is just a raw byte buffer, dimensions cannot be reliably determined.

**Analysis guide:** clarify whether `pixels` is raw bytes or a metadata-bearing object; `quality` and `outputFormat` are independent choices. You might introduce `ImageFrame` or `EncodingOptions` to express the contract clearly, but do not drop `width`/`height` without sufficient information.

### Scenario B — Email function taking both `userId` and `email`

A function takes `sendReminder(userId, email, locale, message)`. Someone suggests removing `email` and querying the current email from `userId` inside the function.

**Analysis guide:** determine whether the recipient should be the **current** profile email or the address finalized at signup/order time. If it is a transaction snapshot, querying the profile could email the wrong address; if it is the current address, the application may prefer fetching it once at the boundary and passing it to the sender. Hidden queries also add I/O coupling and risk N+1 calls.

### Scenario C — Fee calculation taking `price`, `taxRate`, `taxAmount`, and `total`

A reader notices `taxAmount = price * taxRate` and wants to drop the last two arguments. However, `taxRate` varies by region and time, and `total` on old invoices was finalized years ago.

**Analysis guide:** separate the **current-quote calculation API** from the **historical invoice display API**. For quotes, you can compute `taxAmount` and `total` from the confirmed policy and rounding rules. For historical invoices, rely on the stored snapshot or matching policy version. Never force both cases through one signature simply because the formula looks similar.

### Scenario D — Eight booleans in an account-update function

`updateAccount(id, true, false, true, false, false, true, false, true)` uses flags to toggle notifications, session locking, permission changes, and data deletion.

**Analysis guide:** a named-field object improves initial readability, yet these behaviors may be **distinct use cases** with separate permissions and invariants. Clarify responsibilities before lumping them into a generic `AccountOptions`.

### Scenario E — Precomputed results optimizing heavy load

A data processor takes `records` and `precomputedIndex`. `precomputedIndex` is derivable from `records`, yet rebuilding it takes several seconds and the index is reused repeatedly within the same job.

**Analysis guide:** preserving an `IndexedRecords` or snapshot ensuring consistency between data and index may beat recomputing every time. Check index invalidation when `records` changes, measure latency, and guard against stale data.

## 12. Checklist When Reviewing a Long Parameter List

- [ ] Identified the function's **single purpose** and rule ownership.
- [ ] Classified every parameter: independent input, derived, snapshot, policy, or cache.
- [ ] Identified the **source of truth** and effective point in time for monetary, tax, rate, or state values.
- [ ] Checked whether any parameter is uniquely determinable from data already present.
- [ ] Verified whether recomputation is cheap, deterministic, and free of hidden dependencies.
- [ ] Inspected callers for contradictory values or mismatched policy versions.
- [ ] Weighed a small parameter object, Preserve Whole Object, querying at the owner, and splitting use cases.
- [ ] Protected the contract with behavioral, boundary, contract, and (when relevant) benchmark tests.
- [ ] Avoided turning a long list into a giant `context` or hiding data in global variables.
- [ ] Verified that refactoring made callers clearer and lowered real change cost.

### Key Takeaway

**Essential inputs are facts or decisions the function cannot reliably determine from its contract; derived state is a result consistently computable at the rule owner.** When facing a Long Parameter List, establish the source of truth and invariants before grouping or deleting parameters. Distinguish current quotes from historical snapshots, source data from caches, and explicit inputs from hidden dependencies. Refactor only with evidence from context, tests, and maintainability impact.

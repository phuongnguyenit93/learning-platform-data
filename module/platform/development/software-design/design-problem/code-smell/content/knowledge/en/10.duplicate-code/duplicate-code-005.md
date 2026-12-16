# Extracting a Shared Function or Component When Responsibilities Truly Align

Two similar code snippets do not automatically belong in one shared function. An application might compute **member discounts** and **refund handling fees** with the same 5% formula today, yet the two rules have different owners, reasons to change, and applicability conditions. Merging them into a single business function can cause edits to one policy to accidentally affect the other. Conversely, if web and mobile both implement **the exact same checkout pricing policy**, copying the formula to two places makes rules prone to drift on every update.

In the **Duplicate Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we learn how to decide **when to extract a shared function or component** based on *unified responsibility*, not merely matching line counts. This approach belongs to the mindset of identifying code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*: spot the signal, inspect context and tests, and refactor with verification rather than applying rules mechanically.

**Objective:** after this lesson, learners can distinguish syntactic duplication from business-knowledge duplication, gather evidence that two snippets must change together, select an appropriate shared boundary, protect before/after contracts with tests, and recognize when to intentionally keep two implementations separate.

## 1. Do not confuse "similar code" with "shared responsibility"

**Duplicate Code** is a sign when the same logic or knowledge is expressed multiple times, creating the risk of unsynchronized edits. Yet **the most harmful duplication is typically repeating a rule that must stay synchronized**, not necessarily snippets with identical characters.

We can distinguish three levels:

| Level of duplication | Example | Should you merge immediately? |
| --- | --- | --- |
| **Syntactic** | Two functions both write `Math.floor(amountVnd * 0.05)` | **Insufficient basis**: they may belong to two independent policies. |
| **Algorithmic** | Two places repeat summing, discounting, and rounding steps | **Needs investigation**: do they share conditions, ordering, edge cases, and contract? |
| **Business knowledge** | Web and mobile checkout both execute **the same store pricing policy** | **Strong candidate** for a single calculation source, after confirmation and testing. |

**Extract Function** moves a meaningful block of code into its own function. **Extract Class/Component** can introduce a component owning a group of rules, data, or shared dependencies. Both add value only when **the new boundary has a clear responsibility**; moving matching lines into a `utils` file does not automatically make a system more maintainable.

### The "same reason to change" test

When two code blocks look duplicated, ask:

1. **If one rule changes, must both blocks change at the same time?** If yes because they implement the same policy, there is a basis to share.
2. **If only one block changes, is that a bug or a valid requirement?** If it is a valid requirement, the two responsibilities may need separation.
3. **Who owns and approves the rule?** One business group, or two groups with independent lifecycles?
4. **Do they share the same edge-case contract?** Empty orders, negative amounts, rounding, errors, side effects, transactions, effective timing.
5. **Can they share one name without needing flags like `isWeb`, `isRefund`, `specialCase`?** If not, the shared boundary may be wrong.

These are **diagnostic questions**, not absolute rules. Sometimes a shared algorithm can serve two independent business flows without tying their policies together, provided the **stable mechanism** is cleanly separated from **policies that may change independently**.

## 2. Diagnosing Duplicate Code with context

A tool flagging similar blocks only tells you **where to read**. Before editing, build a comparison table:

| Aspect to compare | What to confirm | Appropriate evidence |
| --- | --- | --- |
| **Intent** | Do both snippets share the same desired business outcome? | Use-case names, rule descriptions, policy owner. |
| **Inputs and outputs** | Are data, units, missing values, and result shapes equivalent? | Signatures, callers, contract tests. |
| **Algorithm** | Do calculation order, rounding, and boundary conditions match? | Code inspection and case-table tests. |
| **Side effects** | Any DB writes, event emissions, stock holds, object mutations, or logging? | Call graph, integration tests, traces. |
| **Error handling** | Same exception types, retries, rollbacks, or defaults? | Error tests, transaction rules. |
| **Change lifecycle** | Must both places evolve at the same cadence? | Bug history, pull requests, business decisions. |
| **Dependencies** | Same owner, runtime, deployment limits, and versions? | Architecture, callers, release schedule. |

For instance, two functions both sum amounts, yet one uses whole **VND** and the other uses **USD cents**: addition looks identical, yet they cannot share an ambiguous contract over units. Or two places both round down, yet one computes a discount and the other computes tax; merging rounding into a single shared policy could cause unintended changes when tax law changes.

### Spot "duplicated knowledge" even when code looks different

One rule can be written in multiple ways:

```ts
const freeForWeb = amountAfterDiscountVnd >= 500_000;

const mobileShippingFeeVnd =
  amountAfterDiscountVnd < 500_000 ? 30_000 : 0;
```

The two expressions differ in text yet both express the **500,000 VND free-shipping threshold**. If both channels obey the same policy, this may be more significant knowledge duplication than many identically formatted lines. When hunting for smells, examine **rules and callers**, not just blocks highlighted by clone detectors.

## 3. Running example: web and mobile sharing one checkout pricing policy

Suppose a store's backend serves checkout quotes for both **web** and **mobile** interfaces. The product owner confirms that **both channels must apply the exact same pricing policy**, differing only in how results are formatted.

Current rules in the example:

1. Item subtotal equals the sum of `unitPriceVnd × quantity`, in **Vietnamese dong**.
2. `gold` members get a 5% discount on item subtotal, rounded down to whole VND.
3. A coupon deducts `couponPercent` percent from the amount **after member discount**, again rounded down.
4. If the post-discount amount is **500,000 VND or more**, shipping fee is 0 VND; otherwise **30,000 VND**.
5. Valid inputs are already validated at the boundary: money and quantities are non-negative safe integers; `couponPercent` is from 0 to 100.

Look at **two separate implementations that match because they share a responsibility**, not because they coincidentally both use 5%.

### 3.1. Before refactoring: two places holding copies of the rule

```ts
type CustomerTier = "regular" | "gold";

type CartItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly CartItem[];
  tier: CustomerTier;
  couponPercent: number;
}>;

type WebQuote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

type MobileQuote = Readonly<{
  totalVnd: number;
  displayText: string;
}>;

function quoteWeb(cart: Cart): WebQuote {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    discountVnd: tierDiscountVnd + couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}

function quoteMobile(cart: Cart): MobileQuote {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    totalVnd,
    displayText: String(totalVnd) + " VND",
  };
}
```

Both functions run the same pipeline `subtotal → tierDiscount → couponDiscount → shippingFee → total`. The **intentional difference** lies in output presentation: web returns a UI breakdown, while mobile returns the total and a display label.

If the store changes its free-shipping threshold from 500,000 VND, developers must remember to edit both places. Missing one channel produces different checkout totals for the exact same cart—a **Shotgun Surgery** risk caused by duplicating the same policy.

**Key diagnostic point:** before consolidating, we confirmed both channels **share the exact same pricing policy**. If mobile were actually a separate marketplace with its own discounts or taxes, two identical-looking copies might **not** belong to one responsibility.

### 3.2. Choose the shared boundary: pricing calculation, not the entire presentation

A sensible boundary is a **`calculateCheckoutPricing`** function taking `Cart` and returning the pricing breakdown:

```ts
type CheckoutPricing = Readonly<{
  subtotalVnd: number;
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

function calculateCheckoutPricing(cart: Cart): CheckoutPricing {
  const subtotalVnd = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity, 0
  );
  const tierDiscountVnd =
    cart.tier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * cart.couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd: afterDiscountVnd + shippingFeeVnd,
  };
}

function quoteWeb(cart: Cart): WebQuote {
  const pricing = calculateCheckoutPricing(cart);
  return {
    subtotalVnd: pricing.subtotalVnd,
    discountVnd:
      pricing.tierDiscountVnd + pricing.couponDiscountVnd,
    shippingFeeVnd: pricing.shippingFeeVnd,
    totalVnd: pricing.totalVnd,
  };
}

function quoteMobile(cart: Cart): MobileQuote {
  const pricing = calculateCheckoutPricing(cart);
  return {
    totalVnd: pricing.totalVnd,
    displayText: String(pricing.totalVnd) + " VND",
  };
}
```

In this after snippet, `CustomerTier`, `CartItem`, `Cart`, `WebQuote`, and `MobileQuote` **retain their earlier definitions**; only `CheckoutPricing` and the new function are added, replacing the duplicated calculation.

Extracting at this boundary brings three explainable benefits:

- **One place implementing the pricing policy.** When rules change, edit the pricing owner and test both channels.
- **Clear separation of responsibilities.** `calculateCheckoutPricing` computes numbers; `quoteWeb` and `quoteMobile` only shape outputs needed by their callers.
- **Preserves legitimate differences.** We neither force both interfaces into one output type nor pull display formatting into pricing logic.

The name `calculateCheckoutPricing` describes a real shared capability. Avoid names like `calculateCommonValues`, `sharedUtility`, or `helper1`: they obscure intent and make maintenance ownership unclear.

### 3.3. Verify before/after calculations with boundary data

Consider a cart with two line items totaling **600,000 VND**, a `gold` member, and a **10%** coupon:

- Member discount: `600,000 × 5% = 30,000 VND`.
- After member discount: `570,000 VND`.
- Coupon discount: `570,000 × 10% = 57,000 VND`.
- After discounts: `513,000 VND`.
- Shipping fee: `0 VND` because it reaches the threshold.
- **Payable total: 513,000 VND**.

TypeScript tests with Vitest (assuming `quoteWeb` and `quoteMobile` are exported from the `checkout` module):

```ts
import { expect, it } from "vitest";
import { quoteWeb, quoteMobile } from "./checkout";

const cart: Cart = {
  items: [
    { unitPriceVnd: 200_000, quantity: 2 },
    { unitPriceVnd: 100_000, quantity: 2 },
  ],
  tier: "gold",
  couponPercent: 10,
};

it("web keeps the breakdown of the shared pricing policy", () => {
  expect(quoteWeb(cart)).toEqual({
    subtotalVnd: 600_000,
    discountVnd: 87_000,
    shippingFeeVnd: 0,
    totalVnd: 513_000,
  });
});

it("mobile keeps the same result and display label", () => {
  expect(quoteMobile(cart)).toEqual({
    totalVnd: 513_000,
    displayText: "513000 VND",
  });
});

it("both channels enforce the condition on both sides of the threshold", () => {
  for (const [subtotalVnd, totalVnd] of [
    [499_999, 529_999],
    [500_000, 500_000],
  ]) {
    const input: Cart = {
      items: [{ unitPriceVnd: subtotalVnd, quantity: 1 }],
      tier: "regular",
      couponPercent: 0,
    };
    expect(quoteWeb(input).totalVnd).toBe(totalVnd);
    expect(quoteMobile(input).totalVnd).toBe(totalVnd);
  }
});
```

These tests simultaneously protect **each channel's returned shape** and **business consistency**. Beyond these, add tests for empty carts, 0/100 coupon percentages, small amounts needing rounding, boundary-validated data, error cases, and integration tests if side effects exist.

**Do not change policy while extracting.** For example, an empty cart currently still gets charged 30,000 VND shipping under the old functions. If the business says it should be 0 VND, that is a *bug fix* or *requirement change* needing its own spec and tests—do not quietly alter it inside an Extract Function PR.

### 3.4. A small, easy-to-review refactoring sequence

1. **Confirm the shared policy.** State in one sentence: "Web and mobile must return the same amount for the same cart."
2. **Write/supplement tests for both callers.** Guard distinct outputs, boundary cases, discount order, and rounding.
3. **Extract the exact calculation in one place.** Name it after its responsibility without altering thresholds or conditions at the same time.
4. **Point the second caller to the shared function.** Keep output-shaping transformations inside each caller.
5. **Run tests and inspect the diff.** Compare before/after values and verify no I/O or execution-order changes crept in.
6. **Evaluate the boundary and stop.** Once duplicated policy logic is gone, do not keep merging formatters or handlers just because they also live in checkout.

In a real codebase, these steps may sit inside one PR if the change is small and easily verified; what matters is **keeping the purpose and evidence of each step distinct**.

## 4. When to extract a function vs. a shared component?

Sharing a **pure function** fits best when logic has clear inputs/outputs and needs no lifecycle or complex dependencies. A **component** (module, class, or service) makes more sense when a group of rules is tied to its own data, contract, and dependencies.

| Observed situation | Refactoring direction to try | Verification criteria |
| --- | --- | --- |
| Two snippets share a calculation, semantics, and no side effects | **Extract Function** | Same results, errors, and edge cases. |
| Multiple functions belong to one pricing policy with several stable rules | **Extract Class/Module**, e.g., `CheckoutPricing` | Clear owner, cohesive functions; avoid building a god service. |
| Two places validate the same invariant of a value object | Place validation/behavior on the **value object** or factory | One shared rule, without bypassing runtime validation. |
| Two flows share a skeleton with intentionally different steps | **Composition/Strategy** if variation is confirmed | Clear variations without ambiguous flags. |
| Same business policy, different web/mobile protocols | Share **domain logic**, keep **adapters** separate | Each channel's contract and external compatibility stay intact. |
| Identical syntax, different policy owners | **Keep separate**; optionally share stable algorithmic primitives if truly needed | Policies remain independently changeable. |

A good shared component has a **responsibility-based name**, small API, independent tests, and clear ownership rules. If two places merely compute `a + b`, writing `SharedMathHelpers.add` creates pointless indirection. Conversely, when many places repeat a tax rule with dozens of edge cases, a `TaxPolicy` component can be a worthwhile investment.

### Signs a shared component has the wrong boundary

- Overly generic names: `CommonService`, `GenericProcessor`, `GlobalUtil`.
- Every change adds flags like `isWeb`, `isRefund`, `skipValidation`, `specialMode`.
- The component takes a massive `context` object just to handle one small step.
- Callers reach into internal state or constantly cast types to reuse it.
- Two teams cannot adjust their own policies without worrying about breaking each other.
- Tests for one use case frequently break unrelated use cases.

These signs suggest an **abstraction split along the wrong axis of variation**, not merely a missing parameter.

## 5. When to keep two implementations: matching formula, different policies

Suppose the company calculates **member loyalty bonuses** and **refund handling fees**, and both happen to be 5% today:

```ts
function loyaltyBonusVnd(purchaseVnd: number): number {
  // Rule from the loyalty program.
  return Math.floor(purchaseVnd * 0.05);
}

function refundHandlingFeeVnd(refundVnd: number): number {
  // Rule from the refund policy.
  return Math.floor(refundVnd * 0.05);
}
```

Both calculations look syntactically identical, yet they can **change for entirely different reasons**:

- Marketing adjusts loyalty bonuses from 5% to 3% during a promo period.
- Refunds keeps its 5% fee, or switches to a flat fee.
- Rounding rules, caps, and waivers may differ per policy.

Extracting:

```ts
function sharedFivePercent(amountVnd: number): number {
  return Math.floor(amountVnd * 0.05);
}
```

and forcing both policies to depend on `sharedFivePercent` makes changing one policy risk affecting the other. The generic name also hides **who owns the 5% rate** and why it applies.

**Keeping two similar lines here can be the right call.** If future evidence shows both must always obey a single unified policy, you can revisit it. You could also use a **math helper** like `percentageOf(amount, rate)` where each policy supplies its own rate, though consider carefully: a simple multiplication rarely justifies an abstraction, and having a helper does not merge two policies into one.

### "Changes together" is not the sole criterion

Git history may show two files modified in the same commit due to a technical upgrade or rename—that **does not mean they share one policy**. Conversely, a shared policy may simply never have changed yet, leaving no co-change data. Combine **business intent, ownership, inputs/outputs, boundary behavior, tests, and change history**, avoiding decisions from any single metric.

## 6. Handling legitimate variations when logic is nearly identical

Sometimes two flows share most of a workflow, while certain differences are **real requirements**, for example:

- Both validate addresses, yet each market has its own postal code rule.
- Both generate invoices, yet sales invoices and credit memos require different fields.
- Both calculate totals, yet two merchants have different free-shipping threshold sets.

Do not duplicate the entire workflow when the **stable mechanism is genuinely shared**; equally, do not merge them via sprawling `if (type === ...)` chains inside a helper.

### Separate the stable mechanism from policies

For example, if percentage-discount arithmetic is actively used by multiple policies under **the same rounding convention**, the mechanism can be expressed as:

```ts
function calculatePercentDiscountVnd(
  amountVnd: number,
  ratePercent: number
): number {
  return Math.floor(amountVnd * ratePercent / 100);
}

function loyaltyDiscountVnd(purchaseVnd: number): number {
  const loyaltyRatePercent = 5; // Owned by the loyalty policy.
  return calculatePercentDiscountVnd(
    purchaseVnd, loyaltyRatePercent
  );
}

function refundFeeVnd(refundVnd: number): number {
  const refundFeeRatePercent = 5; // Owned by the refund policy.
  return calculatePercentDiscountVnd(
    refundVnd, refundFeeRatePercent
  );
}
```

Here, **each rate** retains its own owner; only the arithmetic operation is shared. This makes sense only if both places genuinely agree on **the exact same formula, rounding mode, and input domain**. If one side rounds to nearest or applies a fee cap, sharing this function may no longer hold.

When variations span multiple steps or behavior varies by product type, a `PricingPolicy` or strategy with a clear contract may fit better. **Do not architect an entire strategy framework just to remove two multiplications**; base it on observed variant count, stability, and cost of change.

### Do not let boolean flags ruin a shared API

A suspicious example:

```ts
function calculateSharedTotal(
  cart: Cart,
  isMobile: boolean,
  isRefund: boolean,
  skipShipping: boolean,
  useNewRule: boolean
): number {
  // Business branches mixed into a "shared function".
  return 0;
}
```

This illustrates a **harmful API**, not a recommended implementation. Four flags produce confusing and invalid combinations. A better approach is usually **keeping channel adapters**, placing each policy with its owner, and sharing only what truly shares a contract.

## 7. Risks when extracting code with side effects

Extract Function looks safe when it only moves pure statements. When duplicated snippets have **side effects**, merging them can change execution count, ordering, or timing of effects.

Suppose two flows both run:

```ts
await inventory.reserve(cartId, items);
await orders.save(order);
await events.publish("order.created", order.id);
```

You cannot automatically merge them into `createOrderEverywhere`. Verify:

1. **Same transaction boundary?** Does one flow run inside a database transaction while the other does not?
2. **Same retry and idempotency policy?** Can re-running create duplicate orders, reservations, or events?
3. **Same event emission order and timing?** If `publish` runs only after commit in one flow, a bad merge may publish events for unsaved orders.
4. **Same partial-failure handling?** If saving fails after reserving inventory, is there compensation or rollback?
5. **Same permissions and ownership?** Does extracting a "shared helper" cross security, tenant, or deployment boundaries?

When side effects differ, a better path is **extracting pure calculations/checks first**, keeping orchestration and transactions in their respective contexts. Only consider a single application service owning the flow when the use case and transaction boundary truly match.

**Watch read timing:** replacing a pre-read variable `now = clock.now()` with multiple `clock.now()` calls inside a shared helper can yield different timestamps. Similarly, re-reading the database inside a shared helper can alter observed state. Remove duplication **without inadvertently changing the observable contract**.

## 8. Choosing the sharing boundary: module, service, or library?

"Sharing" does not automatically mean **a company-wide library**. The wider the scope, the higher the compatibility and coordination costs.

| Sharing scope | When appropriate | Costs / risks to consider |
| --- | --- | --- |
| **Private function in one file/class** | Two branches within closely related responsibilities. | Usually easy to refactor and test; avoid tiny one-line helpers everywhere. |
| **Domain module in the same app** | Multiple callers obeying one business policy. | Needs clear owner, tests, API, and dependency direction. |
| **Shared package across apps** | Stable contract, real consumers, and versioning plan. | Version bumps, backward compatibility, release coordination. |
| **Central service** | Rules that must be centrally governed/deployed for system requirements. | Network latency, availability, distributed transactions, runtime coupling. |

If web and mobile are both clients calling a checkout backend, the simplest solution may be **computing pricing on the backend** and returning results to both clients, rather than shipping pricing rules to two frontend libraries. That decision depends on architecture, offline needs, latency, API contracts, and version synchronization; it is an **architectural decision** distinct from extracting a pure function in our example.

**Pragmatic principle:** place shared logic at the **smallest boundary that owns the right responsibility and serves existing callers**. Do not widen sharing scope solely for hypothetical future consumers.

## 9. Measuring benefits and costs of removing duplication

Metrics help raise questions rather than making decisions for humans:

| Signal | Helpful use | Limitations |
| --- | --- | --- |
| **Copy count** | Identify a rule's spread and places to inspect. | Many copies may be independent policies. |
| **Files edited per policy change** | Spot *Shotgun Surgery* and change cost. | One commit may touch many files for other reasons. |
| **Co-change frequency** | Spot code continually evolving together. | Does not prove shared ownership or meaning. |
| **Bugs from diverging copies** | Strong evidence a shared rule is enforced inconsistently. | Must check whether differences were intentional. |
| **Branch/flag count in new helper** | Spot when a shared abstraction is forced to absorb too many cases. | No automatic branch threshold fits every problem. |
| **Independence of tests and callers** | Judge whether the new boundary helps maintainability or just adds dependencies. | Easier tests do not reduce business bugs if the boundary is wrong. |

A successful change **reduces edit points when the policy changes** while preserving legitimate extension points. If "removing duplication" forces two teams to coordinate every independent edit, the new coupling cost may **exceed** the savings.

## 10. Diagnostic and refactoring workflow

```mermaid
flowchart TD
    A["Spot two seemingly duplicated snippets"] --> B["Compare intent, owner, and contract"]
    B --> C{"Same reason to change?"}
    C -- "No" --> D["Keep separate; clarify differences"]
    C -- "Unclear" --> E["Inspect callers, tests, bug history"]
    E --> B
    C -- "Yes" --> F["Write tests guarding each caller"]
    F --> G["Pick the smallest shared boundary"]
    G --> H["Extract Function or Component"]
    H --> I["Run tests, inspect diff and side effects"]
    I --> J{"Contract preserved?"}
    J -- "No" --> K["Fix within step scope or revert"]
    K --> F
    J -- "Yes" --> L["Assess coupling, stop when sufficient"]
```

Step-by-step application:

1. **Pick a candidate pair and state a hypothesis.** E.g., "Both channels must apply the same pricing policy; copies risk threshold drift."
2. **Compare behavior, not just syntax.** Check inputs/outputs, boundary conditions, rounding, errors, side effects, and ownership.
3. **Gather evidence.** Inspect callers, tests, and bug history; confirm who has authority to change the rule.
4. **Write tests for each existing contract.** If legacy code has a bug relative to the spec, separate characterization tests from bug-fix acceptance tests.
5. **Choose the minimal sharing level.** A pure function for pure calculations; a module/component when a group of rules has an owner and lifecycle.
6. **Extract in a reviewable step.** Keep formula, ordering, side effects, and error reporting intact; update identified callers.
7. **Run tests, inspect diffs, and check external boundaries.** For public APIs, verify client compatibility; for side effects, verify transactions and retries.
8. **Assess whether responsibilities are clearer.** If the new helper grows too many variants or couples consumers unnecessarily, adjust the boundary instead of merging further.
9. **Stop when the goal is met.** No need to eliminate every similar line in one sweep, especially across independent policies.

## 11. Common mistakes

**Merging because copy/paste looks identical.** Two identical formulas serving refunds and loyalty do not default to one rule. Ask about reason to change.

**Creating `CommonUtils` for everything.** A component without a clear responsibility becomes a dumping ground, coupling unrelated callers.

**Encoding valid variations as boolean flags.** If a helper takes `isMobile`, `isSpecialCase`, `skipTax`, and `useOldRule`, you may be forcing unrelated responsibilities together.

**Merging presentation and business logic.** Web, mobile, and invoicing may use the same numbers while needing different formats, localization, units, and output shapes.

**Changing values while moving code.** Changing `>=` to `>`, `Math.floor` to `Math.round`, or applying coupons to subtotal instead of post-member amount is a **behavior change**, not pure Extract Function.

**Skipping error and side-effect checks.** Two snippets returning identical values yet differing in rollback, event ordering, or retries may not be able to share orchestration.

**Over-generalizing helpers for hypothetical consumers.** Adding extra parameters/config "just in case" can make an API harder to understand than two clear small copies.

**Ignoring shared-library versioning.** Moving logic into a cross-app package does not automatically upgrade consumers; policies can still drift without an update mechanism.

**Assuming all duplication is maintenance debt.** A small amount of duplication between independent bounded contexts can reduce coupling and let each context evolve properly.

## 12. Practice exercise: shipping policy across two flows

A system has two snippets:

```ts
function shippingForCheckout(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}

function shippingForSubscription(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

**Scenario A:** The product owner confirms one-time checkout and subscriptions must always follow **the exact same shipping fee policy**. When the threshold changes, both must apply it immediately.

**Scenario B:** The subscription team has its own policy and plans free shipping on all renewal orders starting next month. Both formulas match today only because differences have not started yet.

Answer the following:

1. In each scenario, is this syntactic duplication, algorithmic duplication, or business-knowledge duplication needing a single source?
2. What is the smallest refactoring? Should you use one shared function, a versioned `ShippingPolicy`, or keep two separate functions?
3. If one side evaluates the threshold **before discounts** and the other **after discounts**, can both immediately call a shared function taking `amountVnd` without further checks?
4. Which values and cases should be tested to detect threshold, comparison-operator, or fee changes?
5. If the shipping fee is written to the database while creating a shipment, should **fee calculation** and **data persistence** be merged into one function just because both flows perform similar steps?

### Reference solution guide

**Scenario A:** Confirmed single rule, making a shared fee function a strong candidate:

```ts
function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}

function shippingForCheckout(amountAfterDiscountVnd: number): number {
  return shippingFeeVnd(amountAfterDiscountVnd);
}

function shippingForSubscription(amountAfterDiscountVnd: number): number {
  return shippingFeeVnd(amountAfterDiscountVnd);
}
```

If both wrappers add no separate meaning and are purely internal, callers can gradually migrate directly to the shared function. If wrappers are public APIs, keeping them as adapters preserves compatibility. A class is unnecessary for a single threshold check.

**Scenario B:** Keep two functions belonging to two independent policies. If both later genuinely need a shared calculation **mechanism** accepting an explicit policy input, evaluate sharing the mechanism without forcing the same threshold. Do not merge solely because `500_000` and `30_000` match right now.

**Question 3:** Two `amountVnd` inputs cannot be treated as equivalent if one is **pre-discount subtotal** and the other is **afterDiscount**. Clarify input semantics in names, types, or contracts; if policies truly differ, do not treat them as one unified responsibility.

**Question 4:** Under the current example contract, test at least **0**, **499,999**, **500,000**, **500,001**, and orders with discounts crossing the threshold in both directions. Expected outputs for the last three amounts are **30,000 VND**, **0 VND**, and **0 VND**, respectively. If changing the threshold for a new requirement, acceptance tests must reflect the active decision; if purely refactoring, keep existing expectations intact.

**Question 5:** You can share the **pure fee calculation function** since it writes no state. Persisting the shipment requires checking ownership, transactions, event ordering, and idempotency separately. Merge full orchestration only if **both flows' contracts truly align**, not merely because of similar database calls.

## 13. Review checklist before extracting shared code

1. **Do both snippets truly perform the same responsibility?** Or merely share a formula or statement names?
2. **Do they share the same reason to change and business owner?** If one changes independently, what coupling will sharing create?
3. **Do inputs/outputs share units, rounding, and boundaries?** Are missing values, errors, and exceptions equivalent?
4. **Are there side effects or shared state?** Must I/O order, transactions, retries, and idempotency be preserved?
5. **Are tests in place before extraction?** Do tests cover each caller and valid differences?
6. **Does the shared function/component name describe a single responsibility?** Or merely `common`, `shared`, `utils`?
7. **Are differing parts kept in the right place?** Should adapters, formatting, policies, and integration steps stay separate?
8. **Is the new API simpler than the prior total cost?** Did it spawn extra flags, giant parameter objects, or circular dependencies?
9. **Is the sharing scope sensible?** Does a private helper, domain module, package, or service match the real owner and consumers?
10. **Were before/after diffs and contracts verified?** If a bug or new requirement was uncovered, were its goal and tests separated from refactoring?
11. **Do you know when to stop?** Do not force-remove similar lines when they represent intentional independent decisions.

**Key takeaway:** Similar code is a **signal to investigate**, not a command to "put it in a shared function." Share only when there is **one responsibility and one source of truth that must stay synchronized**. Extracting along the right boundary reduces copy divergence; extracting along the wrong boundary couples business rules that ought to evolve independently. Good decisions are backed by **context, contracts, tests, and evidence of change cost**, not by lines deleted.

# Verifying Cohesion and Avoiding Over-Fragmentation of Responsibilities

A team discovers `CommerceService` has too many responsibilities and decides to extract every method into its own class: `GoldTierChecker`, `DiscountAmountCalculator`, `DiscountCapApplier`, `ShippingZoneResolver`, `ShippingThresholdChecker`, `ShippingFeeCalculator`, and `TaxRounder`. After refactoring, a simple price calculation traverses multiple objects, constructors, and interfaces. To update discount policy, readers must trace a longer dependency chain than before; tests need more mocks; and the new classes still change together.

This is **over-fragmentation**: breaking code down by individual operations or lines without identifying **cohesive responsibilities and shared reasons to change**. At the other extreme, keeping every rule inside `CommerceService` creates *Large Class* and *Divergent Change*. The goal is not finding an ideal class count, but finding **meaningful boundaries** where related data, decisions, and changes stay together.

The lesson **"Verifying Cohesion and Avoiding Over-Fragmentation of Responsibilities"** belongs to the **Multiple Reasons to Change** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to uncover risks around responsibilities and maintainability, verifying with context, tests, and metrics before selecting an appropriate refactoring.

**After this lesson**, learners can evaluate cohesion through reasons to change, shared data/invariants, use-case flows, and commit history; distinguish cohesive modules from classes merely bundling convenient methods; apply LCOM, coupling, and co-change within their limits; and choose a balanced granularity between a **God Service** and **one class per method**.

## 1. What Is Cohesion and Why Verify It?

**Cohesion** describes how closely the elements inside a module, class, or component work together to serve **one meaningful purpose**. A cohesive module can usually be described by one clear responsibility; its data, invariants, and operations relate to one another; when a rule changes, the pieces needing edits live close together.

For example, a `DiscountPolicy` module can co-locate promotion eligibility, tier-based rates, maximum caps, discount calculation, and ineligibility reasons. Together they answer **one decision: what is the order's discount and why?** Splitting each comparison or multiplication into its own class rarely makes ownership clearer.

Conversely, a class holding discounts, shipping fees, taxes, inventory connections, and email sending likely has low cohesion because each piece serves a different decision or workflow.

### Cohesion Is Not Size

- A 40-line class can contain multiple unrelated reasons to change.
- A 400-line module can be highly cohesive if it represents one pricing rulebook under a single contract.
- A single method can be a sound abstraction if it represents a complete policy.
- A class with many methods is not necessarily a God Class if those methods collaborate to protect shared invariants.

**Cohesion cannot be judged solely by line count, method count, or file count.** Inspect contents, consumers, owners, data, and change history.

## 2. Two Extremes to Avoid: God Service and Class-Per-Method

| Design | Signs | Potential Costs |
| --- | --- | --- |
| **God Service** | One class contains many rules, many use cases, and many dependencies. | Divergent Change, coupling, heavy tests, edit conflicts. |
| **Class-per-method** | Every calculation/helper gets its own class, interface, and dependencies without an independent boundary. | Excessive indirection, wiring, mocks, files, and lockstep edits. |
| **Policy/use-case modules** | Groups operations sharing meaning, data, and reason to change. | Requires identifying owners properly; evolves as domain understanding deepens. |

View this as a spectrum rather than a binary choice. A policy can be **pure functions in a module**, a stateful class with invariants, or a service with dependencies. Choose the form based on actual needs.

### Guiding Questions

1. If this rule changes, **who has the authority to request the change**?
2. Which methods use the same data to protect **one invariant**?
3. Are the methods used together in a meaningful use case?
4. Does any consumer need one part independently of the rest?
5. Does splitting actually reduce coupling, or merely add forwarding layers?

## 3. Cohesion, Single Responsibility, and Reasons to Change

The Single Responsibility Principle is commonly stated as: a module should have **one reason to change**. "One reason" does not mean one method, one stakeholder, or one statement. It refers to **a group of responsibilities sharing an owner and decision type**.

For example: Discount policy changes when marketing campaigns/customer tiers change; Shipping policy changes when delivery tariffs and conditions change; Tax policy changes when tax regulations change; Application workflow changes when confirmation, reservation, or charging order changes; Notification adapter changes when email providers or protocols change.

These responsibilities may collaborate in one use case, yet **collaborating together does not mean sharing one owner**.

### One Way to Phrase "Reason to Change"

Complete the sentence: "This module needs to change when ______ changes."

- "`DiscountPolicy` changes when discount campaign conditions or rates change."
- "`ShippingPolicy` changes when free-shipping thresholds or zone tariffs change."
- "`CommerceService` changes when marketing, logistics, finance, inventory, email, or reporting changes." — this description is suspect because it spans multiple independent owners.

If a module requires listing multiple independent business owners, explore splitting responsibilities. If a single-purpose module is split into eight helper classes with no independent consumers, it has likely been over-fragmented.

## 4. Running Scenario: Order Pricing

We use a checkout example with hypothetical rules:

1. **Gold** customers receive **5%** off; **standard** customers receive **0%**.
2. Discounts are capped at **50,000 VND** and apply only when subtotal is at least **100,000 VND**.
3. Post-discount orders of **600,000 VND** or more get free shipping.
4. Below the threshold, **city** zone costs **25,000 VND**, and **remote** zone costs **45,000 VND**.
5. Illustrative tax is **8%** on post-discount subtotal plus shipping fee, rounded down to integer VND.
6. Amounts are non-negative integer VND already validated at the boundary. This lesson does not implement full production tax, addressing, or payment rules.

The goal is finding how to group **related rules and calculations**, not asserting every e-commerce system must have exactly three classes: Discount, Shipping, and Tax.

### Shared Data Types

~~~ts
export type CustomerTier = "standard" | "gold";
export type DeliveryZone = "city" | "remote";

export type OrderPricingInput = Readonly<{
  customerTier: CustomerTier;
  deliveryZone: DeliveryZone;
  subtotalVnd: number;
}>;

export type PriceBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;
~~~

## 5. Before Refactoring: One Class Bundling Multiple Reasons to Change

~~~ts
class CommerceService {
  calculateDiscountVnd(order: OrderPricingInput): number {
    if (order.subtotalVnd < 100_000) return 0;
    const rate = order.customerTier === "gold" ? 0.05 : 0;
    return Math.min(
      Math.floor(order.subtotalVnd * rate),
      50_000
    );
  }

  calculateShippingFeeVnd(
    order: OrderPricingInput,
    discountVnd: number
  ): number {
    if (order.subtotalVnd - discountVnd >= 600_000) return 0;
    return order.deliveryZone === "city" ? 25_000 : 45_000;
  }

  calculateTaxVnd(
    order: OrderPricingInput,
    discountVnd: number,
    shippingFeeVnd: number
  ): number {
    return Math.floor(
      (order.subtotalVnd - discountVnd + shippingFeeVnd) * 0.08
    );
  }

  calculateTotalVnd(breakdown: Omit<PriceBreakdown, "totalVnd">): number {
    return breakdown.subtotalVnd - breakdown.discountVnd
      + breakdown.shippingFeeVnd + breakdown.taxVnd;
  }

  async reserveStock(orderId: string): Promise<void> {
    // Call inventory adapter.
  }

  async chargePayment(orderId: string, amountVnd: number): Promise<void> {
    // Call payment adapter.
  }

  async sendReceipt(orderId: string): Promise<void> {
    // Call notification adapter.
  }
}
~~~

This class may have started small, yet it now combines:

- Discount decisions.
- Shipping decisions.
- Tax decisions.
- Breakdown aggregation.
- Inventory/payment/notification I/O coordination.

If policies are managed by different teams/stakeholders, the class carries multiple reasons to change. Just testing discounts may require constructing `CommerceService` alongside other dependencies as they accumulate. That signals **weak cohesion** and *Divergent Change* risk.

## 6. Over-Reaction: Extracting Every Operation Into Its Own Class

A refactoring can go too far:

~~~ts
class GoldTierRateLookup {
  getRate(tier: CustomerTier): number {
    return tier === "gold" ? 0.05 : 0;
  }
}

class MinimumSubtotalChecker {
  isEligible(subtotalVnd: number): boolean {
    return subtotalVnd >= 100_000;
  }
}

class DiscountAmountCalculator {
  calculate(subtotalVnd: number, rate: number): number {
    return Math.floor(subtotalVnd * rate);
  }
}

class DiscountCapApplier {
  apply(amountVnd: number): number {
    return Math.min(amountVnd, 50_000);
  }
}

class ShippingThresholdChecker {
  isFree(amountAfterDiscountVnd: number): boolean {
    return amountAfterDiscountVnd >= 600_000;
  }
}

class ShippingZoneFeeLookup {
  feeFor(zone: DeliveryZone): number {
    return zone === "city" ? 25_000 : 45_000;
  }
}
~~~

These classes are not syntactically wrong or inherently invalid. They become suspect when:

- No independent consumer needs to swap or reuse them individually.
- They merely wrap one expression lacking its own invariants or lifecycle.
- Every discount update forces opening multiple classes and updating constructors/wiring.
- Reading the pricing flow forces maintainers to hop across many objects just to understand one policy.
- Tests mock pure helpers instead of checking policy outputs.

**Extracting a method from a large class does not automatically require creating a new class.** Private functions or module functions can be used; a policy module can keep related helpers together.

### Measuring the Cost of Over-Fragmentation

| Cost | Verification Question |
| --- | --- |
| Indirection | How many files must you open to understand one decision? |
| Wiring | How many constructors/interfaces exist solely to connect helpers? |
| Test setup | Do policy tests have to mock pure helpers? |
| Co-change | Do the new classes always change in the same commits? |
| Ownership | Does anyone actually own a standalone helper class? |
| Reuse | Is there a second consumer with identical semantics, or just speculation? |

## 7. Balanced Design: Cohesive Policy Modules

A balanced approach groups related rules by **business theme**, keeps internal helpers in the same module, and lets a pricing composition function invoke the policies.

### 7.1. Discount Policy Owns One Complete Decision

~~~ts
export type DiscountPolicyConfig = Readonly<{
  version: string;
  minimumSubtotalVnd: number;
  goldRate: number;
  standardRate: number;
  maximumDiscountVnd: number;
}>;

export type DiscountQuote = Readonly<{
  amountVnd: number;
  eligible: boolean;
  reason: "below_minimum" | "no_discount" | "discount_applied";
}>;

export const DEFAULT_DISCOUNT_POLICY: DiscountPolicyConfig = {
  version: "discount-v1",
  minimumSubtotalVnd: 100_000,
  goldRate: 0.05,
  standardRate: 0,
  maximumDiscountVnd: 50_000,
};

export function quoteDiscount(
  input: Pick<OrderPricingInput, "customerTier" | "subtotalVnd">,
  policy: DiscountPolicyConfig
): DiscountQuote {
  if (input.subtotalVnd < policy.minimumSubtotalVnd) {
    return {
      amountVnd: 0,
      eligible: false,
      reason: "below_minimum",
    };
  }

  const rate = input.customerTier === "gold"
    ? policy.goldRate
    : policy.standardRate;

  const uncappedVnd = Math.floor(input.subtotalVnd * rate);
  const amountVnd = Math.min(
    uncappedVnd,
    policy.maximumDiscountVnd
  );

  return {
    amountVnd,
    eligible: amountVnd > 0,
    reason: amountVnd > 0 ? "discount_applied" : "no_discount",
  };
}
~~~

A discount module can hold internal functions for eligibility, caps, and reason explanations since they all belong to **the discount decision**. There is no need to turn `GoldTierRateLookup`, `MinimumSubtotalChecker`, `DiscountAmountCalculator`, and `DiscountCapApplier` into four classes.

### 7.2. Shipping Policy Owns Thresholds and Zone Tariffs

~~~ts
export type ShippingPolicyConfig = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const DEFAULT_SHIPPING_POLICY: ShippingPolicyConfig = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function quoteShippingFee(
  amountAfterDiscountVnd: number,
  zone: DeliveryZone,
  policy: ShippingPolicyConfig
): number {
  if (amountAfterDiscountVnd >= policy.freeThresholdVnd) return 0;
  return zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
}
~~~

The free-shipping threshold and zone rates together answer **one question: what is the shipping fee for this order?** When logistics updates thresholds or tariffs, they are typically reviewed together. That is a cohesive group in this hypothetical case.

### 7.3. Tax Policy Owns Base, Rate, and Rounding

~~~ts
export type TaxPolicyConfig = Readonly<{
  version: string;
  rate: number;
}>;

export const DEFAULT_TAX_POLICY: TaxPolicyConfig = {
  version: "tax-v1",
  rate: 0.08,
};

export function quoteTaxVnd(
  taxableAmountVnd: number,
  policy: TaxPolicyConfig
): number {
  return Math.floor(taxableAmountVnd * policy.rate);
}
~~~

In a real system, taxable bases, multiple rates, exempt statuses, jurisdictions, and rounding may need richer modeling. Here they belong to **one simple tax contract**, so they stay inside the tax module instead of scattering formulas across callers.

### 7.4. One Pricing Composition Function Without Re-Embedding Formulas

~~~ts
export function priceOrder(
  input: OrderPricingInput,
  discountPolicy: DiscountPolicyConfig,
  shippingPolicy: ShippingPolicyConfig,
  taxPolicy: TaxPolicyConfig
): PriceBreakdown {
  const discount = quoteDiscount(input, discountPolicy);
  const amountAfterDiscountVnd = input.subtotalVnd - discount.amountVnd;
  const shippingFeeVnd = quoteShippingFee(
    amountAfterDiscountVnd,
    input.deliveryZone,
    shippingPolicy
  );
  const taxableAmountVnd = amountAfterDiscountVnd + shippingFeeVnd;
  const taxVnd = quoteTaxVnd(taxableAmountVnd, taxPolicy);
  const totalVnd = taxableAmountVnd + taxVnd;

  return {
    subtotalVnd: input.subtotalVnd,
    discountVnd: discount.amountVnd,
    shippingFeeVnd,
    taxVnd,
    totalVnd,
  };
}
~~~

`priceOrder` has one purpose: **composing policies to produce a price breakdown**. It does not directly know each policy's calculation rules, call payment/inventory, or render emails. If a use case only needs a breakdown, one orchestrating function like this suffices; there is no need yet for `PricingCoordinatorFactory` or interfaces per calculation.

## 8. Good Cohesion Does Not Mean Everything Must Sit in One Class

In the example above, three policies have distinct reasons to change yet coordinate to produce one breakdown. They can live inside a `pricing` package as three submodules, or in separate packages depending on organizational scale and ownership.

What matters is distinguishing:

- **Package/module cohesion:** components grouped around a shared concept or responsibility.
- **Class cohesion:** methods/fields in a class collaborating around shared state or invariants.
- **Use-case cohesion:** steps forming a workflow with a clear goal.
- **Team/domain ownership:** who has authority to change a policy and accountability for results.

A package with multiple files does not automatically lack cohesion. A class with few methods is not automatically cohesive. **Boundaries are judged at the appropriate abstraction level**, not at the class level alone.

### Example of Sensible Grouping

| Group | Can Contain | Should Not Automatically Pull In |
| --- | --- | --- |
| discount | Eligibility, tier rate, cap, reason/result | Calling payment gateway, sending email |
| shipping | Zone fee, free threshold, tariff version | Calculating tax, checking inventory |
| tax | Taxable base, rate, contract rounding | Picking notification providers |
| pricing | Combining discount/shipping/tax into breakdown | Orchestrating reserve/charge |
| confirm-order | Reserve, charge, save, notify in sequence | Re-implementing domain formulas |

If discounts and shipping are governed by the same commercial policy and change together, they can stay in one pricing module. If they have independent owners and lifecycles, split them. This table is a **hypothesis to investigate**, not a mandatory architecture.

## 9. Verifying Cohesion with Four Types of Evidence

### 9.1. Reason-to-Change

Review recent PRs and ask why each method/field changed. If a class frequently changes for unrelated requirements, Divergent Change is indicated.

### 9.2. Shared Data and Invariants

Do methods read/write the same group of fields or protect the same invariant? If method A uses only inventory, method B uses only tax config, and method C uses only a notification provider, they may not belong in the same class merely because they serve checkout.

Conversely, Discount's eligibility, cap, and calculation methods share one policy config and produce one unified outcome; that is evidence of cohesion.

### 9.3. Use-Case Flow and Callers

Check whether callers use a group of methods together. If a consumer only needs the discount policy, it should not pull in payment and notification dependencies. If an application service coordinates those steps for **one order-confirmation use case**, calling multiple collaborators is normal.

### 9.4. Co-Change History

Use Git to see which methods/files frequently change together. Co-change can suggest things to group together; still, read commit contents because two files might change together due to a public contract, migration, or feature release.

The illustrative commands below help investigate a real repository; paths are placeholders, not results run on this module:

~~~bash
# View file groups that frequently change together in history.
git log --oneline --stat -- path/to/pricing

# Find commits changing the occurrence count of a threshold.
git log -S600_000 -p -- path/to/pricing

# Find patches changing lines related to policies.
git log -G'freeThreshold|shippingFee|discountPercent' -p -- path/to/pricing

# View files affected by a specific commit.
git show --name-only --format=fuller <commit-id>
~~~

`-S` searches for changes in string occurrence counts; `-G` matches changed diff lines against a regex. Static searches can miss rules loaded from config, renamed symbols, or rewritten expressions. **Not finding a match via grep does not prove no duplicate rule exists**; inspect callers and commit rationale.

**These four forms of evidence complement each other.** No single metric defines the right boundary.

## 10. Cohesion and Coupling Metrics: Interpreting Within Limits

| Metric/Concept | What It Can Indicate | Limitations |
| --- | --- | --- |
| **LCOM (Lack of Cohesion in Methods)** | Some variants check whether methods share fields; low sharing can suggest multiple responsibility groups. | Multiple definitions/variants exist; scores depend on formula, getters/setters, and coding style. |
| **LCOM4** | Typically counts connected components in a method-field graph; multiple disconnected groups merit inspection. | Pure functions without shared state may score poorly despite strong conceptual domain cohesion. |
| **TCC (Tight Class Cohesion)** | Measures direct connections between method pairs via shared fields in some definitions. | Does not fully capture reasons to change or business relationships; thresholds depend on codebase. |
| **CBO (Coupling Between Objects)** | Number of other types/classes a class depends on. | High dependencies can be valid for application orchestrators; inspect direction and dependency type. |
| **Fan-in / Fan-out** | Number of callers coming in and dependencies going out. | High fan-in can reflect a stable policy; high fan-out can reflect a valid workflow. |
| **RFC (Response For a Class)** | Estimates methods potentially invoked when a class receives a message. | Does not directly measure cohesion; dynamic dispatch and frameworks complicate interpretation. |
| **Change coupling / co-change** | Files/modules frequently edited together. | Co-change does not prove shared ownership; could stem from migrations or cross-layer contracts. |
| **Test setup size** | Number of fixtures/mocks needed to test one responsibility. | Tests can be heavy due to infrastructure; mock count is not an absolute verdict. |

### Notes on Using LCOM

LCOM is not a single standard with one uniform formula across all tools. Several variants rely on **fields accessed by methods**, therefore:

- Stateful domain classes with invariants can be assessed usefully.
- Functional-style pure-function modules may lack shared instance fields while still having strong conceptual cohesion.
- Sharing mutable fields does not guarantee good cohesion; methods can touch the same field while serving completely different reasons to change.
- Getters/setters and technical boilerplate can skew scores without reflecting domain semantics.

**Never refactor merely to raise or lower LCOM.** Use metrics as pointers for where to read closely, then verify via ownership, use cases, data flow, and tests.

## 11. Cohesion Matrix by Reason to Change

A practical technique is building a matrix of **components** against **change request types**. A checkmark ✓ marks primary responsibility, not every place technically affected.

| Component | Marketing edits tier/cap | Logistics edits tariff | Finance edits tax | Workflow reorders reserve/charge | Email updates template |
| --- | --- | --- | --- | --- | --- |
| Discount policy | ✓ |  |  |  |  |
| Shipping policy |  | ✓ |  |  |  |
| Tax policy |  |  | ✓ |  |  |
| Pricing composition | May change if breakdown contract changes | May change if output changes | May change if output changes |  |  |
| Confirm-order use case |  |  |  | ✓ | May change if notify workflow changes |
| Notification adapter/renderer |  |  |  |  | ✓ |

If one class has ✓ across nearly every column, ask whether it is **orchestrating** or **owning every decision**. If every row holds a single method and all rows always change in the same PR under the same owner, modules may be over-fragmented.

## 12. When Should Operations Stay Together?

A group of operations belongs in the same module/class when multiple signals align:

- They serve **one domain concept or policy**.
- They share data/invariants and produce one unified outcome.
- The same stakeholder or group is accountable for changes.
- Consumers frequently need them together, or one operation is an internal step of another.
- Splitting them would create forwarding layers, interfaces, or dependencies solely to wire them back together.
- Module-level tests can verify a complete contract without booting external systems.

For instance, the discount policy can keep internal helpers together:

~~~ts
function rateForTier(
  tier: CustomerTier,
  policy: DiscountPolicyConfig
): number {
  return tier === "gold" ? policy.goldRate : policy.standardRate;
}

function isAboveMinimum(
  subtotalVnd: number,
  policy: DiscountPolicyConfig
): boolean {
  return subtotalVnd >= policy.minimumSubtotalVnd;
}

function applyDiscountCap(
  amountVnd: number,
  policy: DiscountPolicyConfig
): number {
  return Math.min(amountVnd, policy.maximumDiscountVnd);
}
~~~

These can be private helpers in the `discount-policy` module. They do not need separate classes if they lack independent lifecycles, dependencies, or consumers.

### Caution with Stateful Classes

If a class holds mutable state, methods touching the same fields do not prove cohesion. For example, a `CheckoutSession` class might hold the cart, payment status, notification retries, and report exports; many methods touch `sessionId` yet serve different reasons to change. **Data cohesion must be combined with responsibility cohesion.**

## 13. When Should Components Be Split?

Split when a group has an **independent reason to change**, distinct data/invariants, or a different lifecycle. For example:

- Discounts vary by campaign while taxes vary by jurisdiction.
- Notification adapters swap providers while pricing policies stay unchanged.
- Payment workflows need idempotency and retries that do not belong in pure calculations.
- Historical reports only read snapshots and should not own live price-estimation logic.
- A group of methods has independent consumers and a clear contract without pulling in the rest of the module.

### Do Not Split Merely Because

- A method is longer than a few lines.
- A calculation has one `if` statement.
- You can invent a class name for a helper.
- You want to improve a tool's LCOM score without checking semantics.
- You guess another implementation might exist someday.
- A method is called in one place yet remains a legitimate internal part of the policy.

**Split for responsibility boundaries, not syntactic shape.**

## 14. Tests to Confirm Cohesion and Detect Over-Fragmentation

Tests do not measure cohesion directly, yet they reveal whether modules have clean contracts and whether callers avoid knowing excessive details.

### 14.1. Independent Policy Tests

~~~ts
import { expect, it } from "vitest";

it("discount policy applies minimum, tier, and cap in one decision", () => {
  const belowMinimum = quoteDiscount(
    { customerTier: "gold", subtotalVnd: 99_999 },
    DEFAULT_DISCOUNT_POLICY
  );
  expect(belowMinimum).toEqual({
    amountVnd: 0,
    eligible: false,
    reason: "below_minimum",
  });

  const capped = quoteDiscount(
    { customerTier: "gold", subtotalVnd: 2_000_000 },
    DEFAULT_DISCOUNT_POLICY
  );
  expect(capped).toEqual({
    amountVnd: 50_000,
    eligible: true,
    reason: "discount_applied",
  });
});
~~~

The test verifies **one complete discount contract**, not three helper classes mocking one another. If a cap change updates this test and related policy tests together, that is meaningful co-change inside the module.

### 14.2. Pricing-Level Composition Tests

~~~ts
it("priceOrder coordinates policies without redefining formulas", () => {
  const result = priceOrder(
    {
      customerTier: "gold",
      deliveryZone: "remote",
      subtotalVnd: 700_000,
    },
    DEFAULT_DISCOUNT_POLICY,
    DEFAULT_SHIPPING_POLICY,
    DEFAULT_TAX_POLICY
  );

  expect(result).toEqual({
    subtotalVnd: 700_000,
    discountVnd: 35_000,
    shippingFeeVnd: 0,
    taxVnd: 53_200,
    totalVnd: 718_200,
  });
});
~~~

This test checks coordination and application order: discount first, shipping on post-discount subtotal, tax on base including shipping. If business changes that order, the test updates per approved acceptance criteria.

### 14.3. Do Not Mock Every Private Helper

If testing `quoteDiscount` requires mocking `rateForTier`, `isAboveMinimum`, and `applyDiscountCap` even though they are pure functions in the same module, tests are likely coupled to internal structure. Normally test **the module's public policy contract**; test a helper separately only if it holds a sufficiently important independent algorithm.

### 14.4. Tests Are No Reason to Bundle Everything Together

Do not build a `MegaPricingFixture` booting inventory, payment, email, and database just to test discounts. Conversely, do not mock all three policies when testing `priceOrder` if you want to verify real composition behavior. Scope tests to **the responsibility being verified**.

## 15. Cohesion Verification Workflow Before Refactoring

~~~mermaid
flowchart TD
    A["Spot oversized class or too many helper classes"] --> B["Write down responsibilities and change reasons"]
    B --> C["Map methods, data, invariants, and callers"]
    C --> D{"Do parts serve one decision?"}
    D -- "Yes" --> E["Keep/group into cohesive policy module"]
    D -- "No" --> F{"Are there independent owners and consumers?"}
    F -- "Yes" --> G["Split by policy/use case/lifecycle"]
    F -- "No" --> H["Keep internal helpers; avoid premature abstraction"]
    E --> I["Write module contract tests"]
    G --> I
    H --> I
    I --> J["Inspect change history and dependency graph"]
    J --> K{"Cohesion improved without unjustified coupling?"}
    K -- "Not yet" --> L["Adjust boundaries or revert"]
    L --> B
    K -- "Yes" --> M["Review diff and stop"]
~~~

### Practical Steps

1. **State the current responsibility in one sentence.** If the sentence has many "and"s spanning different domains, investigate further.
2. **List methods and fields.** Note which methods use which data, which perform I/O, and which guard invariants.
3. **Group by reason to change.** Note stakeholders, policies, contracts, and lifecycles.
4. **Trace use cases/callers.** Who needs each method? Which groups do they call together?
5. **Read co-change history.** Which parts tend to change together, and why?
6. **Use metrics as signals.** LCOM, CBO, fan-out, and test setup size do not decide refactoring on their own.
7. **Try the smallest meaningful boundary.** Modules/pure functions first; classes/interfaces when real state, dependencies, or consumers exist.
8. **Write before/after tests.** Guard outputs, errors, rounding, side effects, and versions.
9. **Compare total costs.** Callers knowing internals, abstractions, wiring, test setup, and change blast radius.
10. **Stop once ownership is clear.** Do not keep splitting merely because another class could be carved out.

## 16. Exercise: Dividing a NotificationService

An application has this service:

~~~ts
type NotificationInput = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

class NotificationService {
  formatSubject(subject: string): string {
    return subject.trim();
  }

  formatBody(body: string): string {
    return body.trim();
  }

  async sendEmail(input: NotificationInput): Promise<void> {
    // Look up address and call email provider.
  }

  async storeInInbox(input: NotificationInput): Promise<void> {
    // Write to inbox database.
  }

  async retryFailedNotifications(): Promise<void> {
    // Find failed jobs and retry.
  }

  async exportDeliveryReport(): Promise<string> {
    // Query delivery data and generate report.
    return "report";
  }
}
~~~

Assumptions: formatting subject/body follows a shared normalization rule for both email and inbox; the two transports have separate providers and lifecycles; retries belong to a worker; exporting reports belongs to a reporting use case.

### Questions

1. Which methods can belong to **one presentation/content responsibility**?
2. Why might `sendEmail` and `storeInInbox` be two separate adapters/capabilities despite both taking `NotificationInput`?
3. Should `retryFailedNotifications` live in the same service? Which lifecycle does it belong to?
4. Does `exportDeliveryReport` share a reason to change with sending notifications?
5. If `formatSubject` and `formatBody` are split into two separate classes, are there independent consumers or just added indirection?
6. Propose a balanced design with a formatter module, sender adapters, retry worker, and report query.
7. Write a test proving the formatter does not invoke transport and each sender performs only its own side effect.

### Suggested Solution

One approach could be:

~~~ts
export type NotificationInput = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export type NormalizedNotification = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export function normalizeNotification(
  input: NotificationInput
): NormalizedNotification {
  return {
    recipientId: input.recipientId,
    subject: input.subject.trim(),
    body: input.body.trim(),
  };
}

export interface NotificationSender {
  send(input: NormalizedNotification): Promise<void>;
}

export async function sendNotification(
  input: NotificationInput,
  sender: NotificationSender
): Promise<void> {
  const normalized = normalizeNotification(input);
  await sender.send(normalized);
}
~~~

Here **normalizeNotification** is a cohesive pure function/module: it normalizes the entire content of a notification. `SubjectFormatterClass` and `BodyFormatterClass` are unnecessary without independent policies. `NotificationSender` represents the shared sending capability; Email/In-app adapters implement it. The retry worker owns failed-job handling and retry policies; the report query owns report data. If retries need resending, the worker can depend on the sender port and job repository.

### Illustrative Test

~~~ts
import { expect, it, vi } from "vitest";

it("normalizes content before calling sender exactly once", async () => {
  const send = vi.fn(async () => {});
  const sender: NotificationSender = { send };

  await sendNotification({
    recipientId: "U-01",
    subject: "  Welcome  ",
    body: "  Your account is ready  ",
  }, sender);

  expect(send).toHaveBeenCalledOnce();
  expect(send).toHaveBeenCalledWith({
    recipientId: "U-01",
    subject: "Welcome",
    body: "Your account is ready",
  });
});
~~~

The test verifies the normalization contract and single send invocation. Separate integration tests must check that the Email adapter calls the provider with the right address, the In-app adapter writes to the right recipient, the retry worker updates state properly, and the report query only reads data. **Do not mock individual pure helpers inside the formatter.**

## 17. Pitfalls When Applying Metrics and Dependency Diagrams

### Low LCOM Does Not Guarantee a Good Module

A class where every method touches a `config` field may show high method cohesion while still changing independently for tax, shipping, and email. A shared field is only **structural linkage**, not proof of a shared reason to change.

### High LCOM Does Not Always Demand Splitting

A pure-function module grouping domain-related functions may have no shared instance fields. Metrics built for stateful classes can misjudge functional styles.

### High CBO Can Be Normal for Orchestrators

An order-confirmation use case has to call inventory, payment, repository, and notification. That can be valid when it coordinates **one workflow**. Check whether policy logic was pulled into the use case and whether dependencies point cleanly toward clear ports.

### High Fan-In Can Signal a Good Policy

Many callers invoking `quoteDiscount` can be desirable: the policy has a clear contract and consumers do not compute it themselves. Monitor module stability, versioning, and responsibility rather than reducing fan-in by duplicating the policy.

### Package Diagrams Do Not Replace Domain Understanding

An acyclic diagram can still have low cohesion; a module with a few backward-looking edges may reflect an intentional plugin boundary or contract. Examine **dependency direction, ownership, and change flow**.

## 18. Checklist: Cohesive Enough or Over-Fragmented?

1. **Can the responsibility be stated in one clear sentence?** Are you listing multiple unrelated stakeholders and reasons to change?
2. **Which data/invariants do methods share?** Are shared fields domain-meaningful or just convenient config?
3. **Do parts change together for the same reason?** Did you read real commits and change requests?
4. **Which method groups do consumers need?** Are objects created just to forward one method?
5. **Does splitting introduce an independent lifecycle/dependency?** Or only extra interfaces, constructors, and mocks?
6. **Does the module have a clear owner and contract?** Who approves rules and owns outcomes?
7. **Are application orchestration and domain policy confused?** A multi-dependency workflow is not automatically a God Service.
8. **Is similar code confused with identical reasons to change?** Check semantics, timing, and versions.
9. **Which metrics are used?** Are LCOM, CBO, TCC, and fan-in/out interpreted within their limits?
10. **Do tests verify contracts at appropriate scopes?** Are policy unit tests, composition tests, and integration tests clearly separated?
11. **Does test setup reflect real coupling?** Are pure helpers mocked due to over-splitting?
12. **Is a central class holding multiple reasons to change?** Can policies be split by ownership?
13. **Are there too many single-method classes?** Do they have distinct consumers/lifecycles/capabilities?
14. **Is there a broad abstraction or meaningless shared utility?** Avoid replacing a God Service with `CommonUtils`.
15. **Where will the next change land?** Does one owner own the decision, do consumers rely on contracts, and do presentation/persistence stay in their roles?
16. **Is the stopping point clear?** When cohesion is sufficient and dependencies are clear, stop splitting solely to shrink line counts.

**Conclusion:** Cohesion is neither making classes as small as possible nor cramming everything into one service. Verify **reasons to change, shared data/invariants, consumers, use cases, and co-change history** to find genuinely cohesive responsibility groups. A policy can hold multiple internal operations; a pure-function module can outperform many helper classes; an application service can call multiple collaborators when coordinating a clear workflow. Use LCOM, coupling, and test setups as **investigative signals**, not rigid rules. Good refactoring gives **every change group an obvious owner**, avoiding both God Services and an over-fragmented web of abstractions.

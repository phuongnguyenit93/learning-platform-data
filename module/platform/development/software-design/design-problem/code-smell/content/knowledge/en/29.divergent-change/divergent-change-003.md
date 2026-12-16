# Distinguishing Divergent Change from Shotgun Surgery

A retail system has a `CheckoutCalculator` class that calculates discounts, taxes, and shipping fees. Whenever marketing updates a campaign, this class must be edited; when tax rules change, this same class is edited; when a carrier updates its rate table, this exact class is edited again. One class is carrying multiple independent reasons to change — this is a sign of Divergent Change.

In another part of the system, a remote-area surcharge formula is copied across `CheckoutController`, `InvoiceBuilder`, `OrderSummaryService`, and `ExportJob`. When the remote-area policy changes, developers have to locate and edit all four places. One business change spreads across many classes — this is a sign of Shotgun Surgery.

These two code smells are easily confused because both make modifications costly. The distinction lies in the direction of change propagation:

- Divergent Change: one module/class is edited for multiple independent reasons.
- Shotgun Surgery: one reason to change forces edits across many modules/classes in multiple places.

These are two risk patterns regarding responsibility and maintainability in the `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery using context, tests, and metrics, and then select suitable refactoring techniques instead of making mechanical edits. This lesson focuses on distinguishing them via change history and verifiable examples, followed by practicing separating responsibilities and consolidating a rule under its proper owner.

## 1. Learning Objectives

After this lesson, you can:

1. Explain Divergent Change and Shotgun Surgery by the direction of change propagation.
2. Recognize a class with multiple independent reasons to change, even when the class is neither long nor full of fields.
3. Recognize a scattered rule that causes a single business requirement to require edits across many modules.
4. Distinguish both smells from Long Method, Large Class, Duplicate Code, Feature Envy, and valid multi-file changes.
5. Use commit/PR history, change maps, callers, and tests to verify rather than concluding from a single code read.
6. Refactor Divergent Change via Extract Class, Move Method, separating policies by responsibility, and keeping the application service in an orchestration role.
7. Refactor Shotgun Surgery via Extract Function, Move Method, and Replace Duplicated Logic with a Shared Policy/Module when the rules are genuinely identical.
8. Evaluate effectiveness through clarity of responsibility, dependencies, change scope, and maintenance cost after refactoring.

## 2. Definitions and Direction of Change

### 2.1. Divergent Change: One Place, Many Reasons to Edit

A class can contain technically related methods that nonetheless change along different business axes. For instance, a `CheckoutCalculator` class has:

- Discount rules owned by marketing.
- Tax calculation rules owned by finance/legal policy.
- Shipping fee rules owned by logistics operations.

When each group changes its own policy, the same class must be modified for multiple independent reasons. The class may be carrying too many responsibilities, even if its name sounds reasonably broad.

Core sign: ask "Which different requirements force me to edit this class?" If the answer is multiple rule groups without a shared reason to change, investigate Divergent Change.

### 2.2. Shotgun Surgery: One Reason, Many Places to Edit

A single rule may be duplicated or scattered. For example, a remote-area fee policy appears in the controller, invoice builder, reports, and batch exports. When the surcharge amount or zone definition changes, all those places must be updated so the system does not produce conflicting numbers.

Core sign: ask "When this one rule changes, how many places do I have to hunt down and edit?" If one change forces edits across many classes that have no need to know each other's details, investigate Shotgun Surgery.

### 2.3. Diagram of Change Direction

~~~mermaid
flowchart TD
    subgraph DC["Divergent Change"]
      M1["Discount policy change"]
      M2["Tax rule change"]
      M3["Shipping tariff change"]
      C["CheckoutCalculator"]
      M1 --> C
      M2 --> C
      M3 --> C
    end
    subgraph SS["Shotgun Surgery"]
      R["One change: remote-area surcharge"]
      A["CheckoutController"]
      B["InvoiceBuilder"]
      D["OrderSummaryService"]
      E["ExportJob"]
      R --> A
      R --> B
      R --> D
      R --> E
    end
~~~

This summary table serves as a quick reference:

| Criterion | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Starting point | One class/module | One requirement/rule |
| Propagation direction | Many reasons → one place | One reason → many places |
| Core problem | Responsibilities bundled too broadly | Responsibility/knowledge scattered |
| Key question | Why does this class keep changing for different reasons? | Why does changing one rule require editing many classes? |
| Common refactoring direction | Split responsibilities by reason to change | Centralize shared rule in its rightful owner |

## 3. Do Not Conclude from Line Count or File Count Alone

A 30-line class can suffer from Divergent Change if it holds three independent policies. A 600-line class does not necessarily have Divergent Change if it implements one cohesive algorithm, though it may exhibit other smells.

Similarly, a PR touching 12 files is not automatically Shotgun Surgery. Updating a public API can legitimately require updating callers, contract tests, schemas, documentation, and configuration. What you are looking for is a rule unnecessarily duplicated or scattered, forcing each policy tweak to edit multiple places that can easily drift out of sync.

### 3.1. Diagnostic Questions

| Question | If the Answer Is "Yes" |
| --- | --- |
| Is one class edited by multiple teams for unrelated policies? | Suspect Divergent Change |
| Is one business rule implemented across multiple classes? | Suspect Shotgun Surgery |
| Do methods in the class change together for a single reason? | Class may be cohesive; insufficient evidence for Divergent Change |
| Do multiple files change because a public interface changed its signature? | May be normal contract maintenance |
| Do several places compute the same formula under different policies? | Do not merge prematurely; verify semantics first |
| Is a class long, yet owned by a single business group? | Possibly Long Method/Large Class, not automatically Divergent Change |

## 4. Divergent Change Example: CheckoutCalculator Has Multiple Reasons to Change

Suppose a sales system computes a quote consisting of:

- Subtotal: total merchandise value before promotions.
- Discount: reduction from a campaign code.
- Tax: tax applied to the post-discount taxable base.
- Shipping: shipping fee based on delivery zone and free-shipping threshold.
- Total: final amount.

These are illustrative policies using integer cents. The example does not represent tax laws or carrier tariffs of any real business.

### 4.1. Before Version: One Class Owns Three Policies

~~~ts
type QuoteInput = Readonly<{
  subtotalCents: number;
  discountCode: string | null;
  taxRateBasisPoints: number;
  destinationZone: "local" | "remote";
  shippingThresholdCents: number;
}>;

type QuoteResult = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

class CheckoutCalculator {
  calculate(input: QuoteInput): QuoteResult {
    let discountCents = 0;
    if (input.discountCode === "WELCOME10") {
      discountCents = Math.floor(input.subtotalCents * 10 / 100);
    }

    const taxableCents = input.subtotalCents - discountCents;
    const taxCents = Math.floor(
      taxableCents * input.taxRateBasisPoints / 10_000
    );

    let shippingCents = 0;
    if (input.subtotalCents < input.shippingThresholdCents) {
      shippingCents = input.destinationZone === "remote"
        ? 4_000
        : 2_000;
    }

    return {
      subtotalCents: input.subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents:
        taxableCents + taxCents + shippingCents
    };
  }
}
~~~

This class computes the result, yet it embeds three rule groups:

1. Marketing: discount codes and discount percentage.
2. Tax: taxable base and rounding mode.
3. Logistics: delivery zones, free-shipping threshold, and remote-area fees.

If each group changes independently, `CheckoutCalculator` has to be edited repeatedly for different reasons. That is a sign of Divergent Change—you do not have to wait for a class to grow to hundreds of lines before investigating.

### 4.2. Illustrative Change History

| Time | Request | File Modified |
| --- | --- | --- |
| Month 1 | Marketing changed discount code from 10% to 12% | CheckoutCalculator |
| Month 2 | Tax changed rounding rule | CheckoutCalculator |
| Month 3 | Remote fee increased and free-shipping threshold changed | CheckoutCalculator |
| Month 4 | Marketing added new-customer eligibility condition | CheckoutCalculator |

Four changes had different owners and reasons, yet all hit the same class. This is stronger evidence than merely spotting three methods in one file.

## 5. Refactoring Divergent Change: Splitting Policies by Reason to Change

Do not turn every line into its own class. Group rules that share an owner, a reason to change, and a business concept.

### 5.1. Extracting DiscountPolicy, TaxPolicy, and ShippingPolicy

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  discountCode: string | null;
}>;

interface DiscountPolicy {
  discountCents(input: DiscountInput): number;
}

class CampaignDiscountPolicy implements DiscountPolicy {
  discountCents(input: DiscountInput): number {
    if (input.discountCode !== "WELCOME10") return 0;
    return Math.floor(input.subtotalCents * 10 / 100);
  }
}

interface TaxPolicy {
  taxCents(taxableCents: number, rateBasisPoints: number): number;
}

class PercentageTaxPolicy implements TaxPolicy {
  taxCents(taxableCents: number, rateBasisPoints: number): number {
    return Math.floor(taxableCents * rateBasisPoints / 10_000);
  }
}

interface ShippingPolicy {
  shippingCents(
    subtotalCents: number,
    zone: "local" | "remote",
    thresholdCents: number
  ): number;
}

class ZoneShippingPolicy implements ShippingPolicy {
  shippingCents(
    subtotalCents: number,
    zone: "local" | "remote",
    thresholdCents: number
  ): number {
    if (subtotalCents >= thresholdCents) return 0;
    return zone === "remote" ? 4_000 : 2_000;
  }
}
~~~

The three policies have separate contracts, each focused on one group of rules. They do not need to know about each other or about databases/HTTP.

### 5.2. CheckoutQuoteService Only Orchestrates Policies

~~~ts
class CheckoutQuoteService {
  constructor(
    private readonly discounts: DiscountPolicy,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy
  ) {}

  calculate(input: QuoteInput): QuoteResult {
    const discountCents = this.discounts.discountCents({
      subtotalCents: input.subtotalCents,
      discountCode: input.discountCode
    });
    const taxableCents = input.subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(
      taxableCents,
      input.taxRateBasisPoints
    );
    const shippingCents = this.shipping.shippingCents(
      input.subtotalCents,
      input.destinationZone,
      input.shippingThresholdCents
    );

    return {
      subtotalCents: input.subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents: taxableCents + taxCents + shippingCents
    };
  }
}
~~~

The orchestrator class can still change when the quote calculation order or process structure changes. That is normal: it owns orchestration. The goal is for marketing, tax, and logistics policies to evolve independently without forcing edits to the same class body.

### 5.3. Do Not Create a Class for Every Expression

There is no need to create `SubtractDiscountFromSubtotal`, `AddTaxToTotal`, or `ShippingFeeNumberProvider` just to wrap simple arithmetic. A separate policy is warranted when it owns a named rule, can change independently, has a contract/tests, or has multiple reasonable implementations.

### 5.4. Validating Data and Units

The examples above use `number` for cents and basis points. In a real product, validate:

- Subtotal is a non-negative safe integer.
- Discount is non-negative and does not exceed subtotal.
- Tax rate falls within policy-allowed bounds.
- Shipping threshold and fees are safe integers.
- Final total does not overflow representation limits.
- Currency matches across all monetary values.

If handling large amounts or multiple currencies, use an appropriate `Money` value object or decimal strategy. Refactoring responsibilities does not by itself fix arithmetic errors or change rounding rules.

## 6. Testing Divergent Change After Splitting

### 6.1. Unit Testing Each Policy

~~~ts
import assert from "node:assert/strict";

const discount = new CampaignDiscountPolicy();
assert.equal(
  discount.discountCents({
    subtotalCents: 10_000,
    discountCode: "WELCOME10"
  }),
  1_000
);
assert.equal(
  discount.discountCents({
    subtotalCents: 10_000,
    discountCode: null
  }),
  0
);

const tax = new PercentageTaxPolicy();
assert.equal(tax.taxCents(9_000, 1_000), 900);

const shipping = new ZoneShippingPolicy();
assert.equal(shipping.shippingCents(20_000, "remote", 15_000), 0);
assert.equal(shipping.shippingCents(10_000, "remote", 15_000), 4_000);
assert.equal(shipping.shippingCents(10_000, "local", 15_000), 2_000);
~~~

These tests show each policy can be verified in isolation. In production, add edge cases and invalid-input cases—especially rounding, exact threshold boundaries, and expired discount codes.

### 6.2. Testing Integrated Output

~~~ts
const quoteService = new CheckoutQuoteService(
  new CampaignDiscountPolicy(),
  new PercentageTaxPolicy(),
  new ZoneShippingPolicy()
);

assert.deepEqual(
  quoteService.calculate({
    subtotalCents: 10_000,
    discountCode: "WELCOME10",
    taxRateBasisPoints: 1_000,
    destinationZone: "remote",
    shippingThresholdCents: 15_000
  }),
  {
    subtotalCents: 10_000,
    discountCents: 1_000,
    taxCents: 900,
    shippingCents: 4_000,
    totalCents: 13_900
  }
);
~~~

This test confirms orchestration combines the policies properly. It does not replace individual policy unit tests, nor does it prove policies align with organizational owners; that requires checking how teams actually modify policies.

### 6.3. Verifying One Independent Change Does Not Impact Other Policies

When marketing changes the discount from 10% to 12%, `CampaignDiscountPolicy` tests update to match the new policy. Tax and shipping tests remain unchanged if their inputs and rules did not change. If editing a marketing campaign forces changes to `PercentageTaxPolicy`, coupling or over-bundled test fixtures may still remain.

## 7. Shotgun Surgery Example: A Duplicated Shipping Rule

Suppose the same fee policy applies:

- Orders with subtotal of 500,000 cents or more get free shipping.
- Below threshold, local fee is 20,000 cents.
- Below threshold, remote fee is 40,000 cents.

This is an illustrative rule. In production, thresholds may vary by effective date, customer tier, carrier contract, or specific region.

### 7.1. Before: The Same Formula Lives in Multiple Modules

~~~ts
type DeliveryZone = "local" | "remote";

function checkoutShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}

function invoiceShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}

function summaryShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}
~~~

If the free-shipping threshold rises to 600,000 cents, all three functions need edits. If one place is forgotten, checkout, invoices, and summary pages display inconsistent amounts. This is Shotgun Surgery: one policy change → many edit locations.

### 7.2. Change History Reveals the Same Root Cause

| Request | Location Edited |
| --- | --- |
| Raise free-shipping threshold | checkoutShippingCents |
| Update so invoices match checkout | invoiceShippingCents |
| Fix summary page showing stale fee | summaryShippingCents |

Having to edit all three does not represent three independent requirements. It is one policy change implemented in three places.

## 8. Refactoring Shotgun Surgery: Centralizing a Truly Shared Rule

### 8.1. Creating One Module Owning the Policy

~~~ts
type DeliveryZone = "local" | "remote";

type ShippingFeeInput = Readonly<{
  subtotalCents: number;
  zone: DeliveryZone;
}>;

const FREE_SHIPPING_THRESHOLD_CENTS = 500_000;
const LOCAL_SHIPPING_CENTS = 20_000;
const REMOTE_SHIPPING_CENTS = 40_000;

function calculateShippingCents(
  input: ShippingFeeInput
): number {
  if (
    !Number.isSafeInteger(input.subtotalCents) ||
    input.subtotalCents < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.subtotalCents >= FREE_SHIPPING_THRESHOLD_CENTS) {
    return 0;
  }

  switch (input.zone) {
    case "local":
      return LOCAL_SHIPPING_CENTS;
    case "remote":
      return REMOTE_SHIPPING_CENTS;
    default:
      return assertNeverZone(input.zone);
  }
}

function assertNeverZone(value: never): never {
  throw new Error("UNSUPPORTED_DELIVERY_ZONE");
}
~~~

A policy-named function `calculateShippingCents` becomes the place consumers call. Constants are not scattered, and inputs are explicitly typed. If the policy becomes versioned by region/tenant or requires external data, it can evolve into a `ShippingPolicy` with appropriate dependencies—but do not add a class merely to wrap three constants.

### 8.2. Consumers Only Supply Required Data

~~~ts
function checkoutShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}

function invoiceShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}

function summaryShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}
~~~

The wrappers in this example only forward calls, so unless there is a public contract or distinct logic, you can inline them and call `calculateShippingCents` directly. They are kept here to illustrate that a policy change now has a single owning source. Do not turn such wrappers into a permanent new layer if they add no value.

### 8.3. Do Not Merge Syntactically Similar Formulas That Follow Different Policies

If checkout applies promotional shipping, invoices must display the finalized fee captured at purchase time, and the summary page estimates using current tariffs, those three calculations may intentionally differ. Do not force them onto one function merely because their formulas happen to coincide today.

Before merging, verify:

- Same policy owner?
- Same effective time and version?
- Same inputs, units, and rounding mode?
- Same rules for free thresholds, refunds, and zones?
- Same meaning to users and persistence systems?

If not, give the distinct policies separate names and share only what is genuinely common.

## 9. Testing Shotgun Surgery After Consolidating the Rule

~~~ts
assert.equal(
  calculateShippingCents({
    subtotalCents: 500_000,
    zone: "remote"
  }),
  0
);
assert.equal(
  calculateShippingCents({
    subtotalCents: 499_999,
    zone: "remote"
  }),
  40_000
);
assert.equal(
  calculateShippingCents({
    subtotalCents: 499_999,
    zone: "local"
  }),
  20_000
);
assert.throws(
  () => calculateShippingCents({
    subtotalCents: -1,
    zone: "local"
  }),
  /INVALID_SUBTOTAL/
);
~~~

Once callers are migrated, the same contract test suite confirms checkout, invoice, and summary receive results consistent with the shared policy. If an invoice needs a historical finalized fee, it should not recalculate under the current policy; instead, read the fee snapshot captured at invoice creation. This is a business distinction that must remain clear.

### 9.1. Policy Changes After Refactoring

If the free-shipping threshold increases from 500,000 to 600,000 cents, only the central constant/policy and boundary tests change. Consumers do not duplicate the formula. If a change forces edits to multiple consumers because the input signature changed, distinguish intentional contract updates from editing duplicated logic.

## 10. Comparing Both Smells in the Same System

One system can exhibit both smells:

- `CheckoutCalculator` contains discounts, taxes, and shipping, so it gets edited for multiple policies — Divergent Change.
- The remote-area fee is copied across `CheckoutCalculator`, `InvoiceBuilder`, and `OrderSummaryService` — Shotgun Surgery.

That can seem paradoxical: the same rule lives inside an overly broad class while also appearing in multiple classes. In practice, the large class may hold its own copy of fee logic while other modules duplicate another version. We must separate independent responsibilities and consolidate duplicated knowledge in two verifiable steps.

### 10.1. Two-Dimensional Change Map

| Module | Discount | Tax | Shipping Fee |
| --- | --- | --- | --- |
| CheckoutCalculator | Yes | Yes | Yes |
| InvoiceBuilder | No | May read snapshot | Yes, recalculating |
| OrderSummaryService | No | No | Yes, recalculating |
| ExportJob | No | No | Yes, recalculating |

A "Yes" cell is not automatically a smell: an invoice may legitimately store a tax snapshot. What requires investigation is where decisions are made, where snapshots are merely read, and where formulas are duplicated.

### 10.2. Suggested Refactoring Order

1. Identify which policies in `CheckoutCalculator` have distinct reasons to change.
2. Extract `DiscountPolicy`, `TaxPolicy`, and `ShippingPolicy` where separate owners exist.
3. Determine whether current shipping fees represent one shared policy across consumers.
4. Consolidate the shipping fee formula into a module/policy with a clear contract.
5. For invoices, store the finalized snapshot if history must be preserved; do not recalculate at the wrong point in time.
6. Migrate callers one by one and add comparison tests.
7. Remove duplicate copies and redundant wrappers after checking all callers.

Do not bundle both efforts into one giant PR if the system lacks tests. Splitting by policy makes locating regressions and reviewing easier.

## 11. Distinguishing from Long Method and Large Class

| Smell | Focus | Example |
| --- | --- | --- |
| Long Method | A long method with many steps/branches obscuring flow | `calculate()` parses, validates, prices, and logs |
| Large Class | A class holding excessive data/behavior and many reasons to change | `CheckoutManager` manages cart, payment, shipping, and email |
| Divergent Change | A class edited for multiple independent reasons | One class computes discounts, tax, and shipping |
| Shotgun Surgery | One reason to change forces edits across many classes | Remote surcharge formula duplicated across modules |

Long Method / Large Class can co-occur with Divergent Change, yet they are not synonymous. A class can be small and still have multiple reasons to change. A method can be long and still implement one unified algorithm.

## 12. Distinguishing from Duplicate Code and Feature Envy

### 12.1. Duplicate Code Can Lead to Shotgun Surgery

If the same formula is copied across many places, Duplicate Code can be the mechanism creating Shotgun Surgery. Yet syntactically identical code does not guarantee identical policy. For example, a 20,000-cent fee in two contexts may carry different meanings and effective times.

### 12.2. Feature Envy Can Be a Symptom of Misplaced Responsibility

An external helper reading many fields of `Cart` to compute a subtotal may exhibit Feature Envy. If several helpers do that, changing a `Cart` invariant can trigger Shotgun Surgery. Verify whether subtotal belongs to `Cart` or another policy before applying Move Method.

### 12.3. Shotgun Surgery Does Not Mean Many Callers Are Bad

A public function called by many modules can be the proper owner of a shared rule. When its contract changes, callers updating accordingly is normal. The smell lies in one rule-content change forcing edits across multiple logic copies—not in the number of callers using a stable API.

## 13. Change History as a Primary Diagnostic Tool

Reading code at a single point in time only reveals current structure. Divergent Change and Shotgun Surgery concern how the system changes over time, so PR/commit and ticket history often provide stronger evidence.

### 13.1. How to Record Changes

For each change within a suitable timeframe, note:

- Requirement/policy: marketing, tax, shipping, data, or UI.
- Module/class edited: exclude test-only files, generated code, or renames.
- Reason for editing: touched because of its own responsibility, or to update a duplicate copy?
- Consumers/callers: did they change because of a new contract?
- Affected tests: which business tests changed, and which just stayed as guards?
- Regressions: were places forgotten, causing inconsistent outputs?

### 13.2. Change Matrix

Illustrative example:

| Change | CheckoutCalculator | InvoiceBuilder | SummaryService | ExportJob |
| --- | --- | --- | --- | --- |
| Marketing changed discount code | Edited | — | — | — |
| Tax changed rounding | Edited | Updated snapshot | — | — |
| Remote surcharge changed | Edited | Edited | Edited | Edited |
| Quote UI changed | — | — | Edited | — |

The marketing and tax rows show `CheckoutCalculator` serving multiple independent reasons — suspect Divergent Change. The remote-surcharge row shows one rule spanning multiple locations — suspect Shotgun Surgery. The invoice snapshot update may be a necessary data contract, not automatically a smell.

### 13.3. Choosing an Appropriate History Window

A large PR refactoring an entire module can touch many files mechanically. An emergency bugfix might temporarily patch multiple spots before cleanup. Observe similar changes over time, filter renames/generated/test-only diffs, and ask business owners for rationale. Do not rely on a single Git statistic to draw automatic conclusions.

## 14. Controlled Refactoring of Divergent Change

### 14.1. Start from Responsibilities and Owners

For each group of logic, answer:

1. Who decides the policy?
2. Which requirements cause the policy to change?
3. Which data does it need to apply?
4. Does the rule need its own state or dependencies?
5. Can it be tested independently?

If `DiscountPolicy` and `TaxPolicy` change under different owners, have distinct contracts, and have separate tests, separating them is justified. If two methods always change together under the same regulation, splitting them may only add layers.

### 14.2. Extract Class Does Not Mean One Class Per Method

Extract Class fits when a group of data and behavior forms a clear responsibility. Do not split classes just to meet a low max-methods rule. Policies can be pure functions if they need no state/dependencies; classes/interfaces add value when swapping implementations, injecting dependencies, or managing lifecycles.

### 14.3. Keep the Application Service in Its Proper Role

`CheckoutQuoteService` still has to coordinate discount, tax, and shipping to build the final result. If it only coordinates sequence and holds no detailed policy rules, calling three policies does not make it Divergent Change. If changing a policy still forces orchestration edits due to interdependent steps, that may genuinely be process orchestration responsibility.

### 14.4. Do Not Split Prematurely Along the Org Chart

Marketing and Finance may be two teams, yet that alone is insufficient to create two modules if the rules tightly share one concept. Reasons to change and invariants matter more than department names. Avoid creating services mirroring the org chart when no technical boundary exists.

## 15. Controlled Refactoring of Shotgun Surgery

### 15.1. Establish a Single Source of Truth for One Rule

Before consolidating logic, list existing versions, inputs, units, rounding, timing, and owners. If they genuinely share a policy, choose one module/domain policy as the authoritative source. If they differ, name them separately instead of merging.

### 15.2. Move Method or Extract Function to the Owner

A pure shipping fee calculation can become `calculateShippingCents()` in the logistics module. If the policy needs zone config and versioning, a `ShippingPolicy` with a clear contract may fit better. Do not let a controller decide shipping fees just because it already has the subtotal.

### 15.3. Avoid Creating a God Policy

An `AllBusinessRules` class holding every rule for discounts, tax, shipping, inventory, and permissions may eliminate duplication yet create a new Large Class. Keep each policy aligned to its reason to change, and let the application service coordinate them.

### 15.4. Use Snapshots When History Must Be Preserved

An invoice issued today must reflect the policy and prices finalized at issuance. Do not recalculate fees using the current `ShippingPolicy` each time an old invoice is read after policies change. Persist `shippingFeeCents`, `policyVersion`, or an appropriate snapshot at invoice creation.

### 15.5. Use Contract Tests to Keep Consumers Consistent

Once consumers share a policy, contract tests confirm identical inputs/versions yield matching outputs. Integration tests confirm checkout, invoice, and summary invoke the policy at the right point in time. Tests must distinguish estimated prices from finalized prices, rather than forcing all consumers to return identical numbers when their contracts differ.

## 16. Pitfalls When Refactoring

### 16.1. Merging Different Logic Merely Because Code Looks Similar

Two formulas may share an addition yet differ in thresholds, versions, fee bearers, or refund rules. Merging them into an over-parameterized helper can hurt readability. Syntactic similarity does not equal shared knowledge.

### 16.2. Extracting a Class While Letting Callers Control Details

If you create `ShippingPolicy` yet the controller still computes the fee itself and only queries the policy for a constant, the responsibility has not moved. Verify the new API actually owns the decision and callers have removed duplicated code.

### 16.3. Replacing One Large Class with Many Middle Men

Splitting `CheckoutCalculator` into `DiscountFacade → DiscountService → DiscountPolicy → DiscountRuleProvider` when each layer merely forwards calls lengthens the call graph. Keep abstractions that own distinct reasons to change, contracts, or dependencies; inline layers adding no value.

### 16.4. Splitting Mechanically by Team

Team ownership helps clarify reasons to change, yet architecture should not rigidly mirror an org chart. One policy may involve multiple teams while still having one decision source. One team may also own multiple independent policies.

### 16.5. Refactoring and Changing Policy in the Same Step

If you simultaneously extract `TaxPolicy` and change tax rounding, failing tests leave you guessing whether structure or requirements broke. Whenever possible, lock down existing behavior with tests first, separate responsibilities second, and change policy in a separate change.

## 17. Testing Strategy Before and After

### 17.1. Characterization Tests

Record the outputs the system currently produces for representative inputs. These tests catch unintended behavioral shifts during refactoring. If legacy code contains a bug, explicitly mark it as erroneous behavior to fix rather than enshrining it as a business standard.

### 17.2. Tests by Responsibility

- `DiscountPolicy`: valid codes, missing codes, discount caps, expiration dates.
- `TaxPolicy`: rates, taxable base, rounding, and numeric limits.
- `ShippingPolicy`: zones, thresholds, exact-threshold cases, and snapshots.
- `CheckoutQuoteService`: policy application order and final totals.

### 17.3. Cross-Consumer Consistency Tests

If checkout and summary both display estimated fees, the same policy/version must produce matching results. If invoices preserve finalized fees, tests must verify historical reads are not recalculated under newer policies.

### 17.4. Testing One Reason Changing Independently

Try changing the discount rate in a test fixture. Tax and shipping tests should not need edits if their policies did not change. Try changing the remote surcharge; all consumers genuinely sharing that policy should reflect the change without editing separate formulas.

### 17.5. Tests Should Not Merely Assert File Structure

Do not write tests forcing a policy to live in a fixed class name when location is not part of the contract. Verify outputs, errors, side effects, versions, and consistency. Architecture tests can enforce dependency direction or forbid controllers from importing database adapters when that is an agreed architectural rule.

## 18. Measurement and Evidence

| Evidence | Useful For | How to Interpret |
| --- | --- | --- |
| One class appears in PRs with diverse requirement labels | Divergent Change | Do multiple independent reasons edit one place? |
| One ticket pulls in many files with similar logic | Shotgun Surgery | Are there duplicated rules or scattered decision points? |
| Ratio of logic files edited per policy change | Shotgun Surgery | Did edit scope shrink after consolidating the policy? |
| Number of owners/business teams editing one class | Divergent Change | Are responsibilities overlapping too broadly? |
| Fan-in/fan-out and dependency graph | Both | Does the class have too many callers or too many reasons to depend on others? |
| Number of formula copies | Shotgun Surgery / Duplicate Code | Do those copies share the exact same semantics? |
| Number of tests needing updates | Both | Do tests verify contracts or lock onto implementation? |
| Time spent reviewing and locating edit spots | Both | Can maintainers locate the right owner faster? |
| Inconsistent-output bugs across consumers | Shotgun Surgery | Was a copy forgotten or running a different policy version? |
| Modules importing infrastructure | Post-refactor | Was coupling accidentally pulled into another layer? |

There are no universal thresholds like "a class edited five times is Divergent Change" or "a PR touching seven files is Shotgun Surgery." Combine history, edit reasons, semantics, and tests.

## 19. Distinguishing Valid Multi-File Changes from Shotgun Surgery

An `OrderSummary` API change adding a `currency` field may require editing:

- DTO and mapper.
- API schema.
- Consumer types.
- Contract tests.
- Integration documentation.

That is a cross-boundary contract change, not automatically Shotgun Surgery. Each place owns its respective schema/consumer responsibility. Conversely, if a remote-area fee policy is copied across four modules and every location must update the same business condition, that is a strong sign.

### 19.1. Inspect by Same Reason Rather Than Same PR

A PR can bundle multiple edits for a new feature belonging to several legitimate owners. A ticket may span multiple PRs yet still represent one rule edited across duplicate copies. The unit of analysis is the reason to change, not PR count or file count.

### 19.2. Inspect by Same Class Rather Than Same Module

Divergent Change is usually observed in a class/module carrying multiple responsibilities. Yet not every large module edited by multiple teams is a smell; a module may simply be a package organizing independent components. Narrow down the specific unit owning logic and inspect its reasons to change.

## 20. Case Exercises and Suggested Solutions

### Exercise 1. One Class, Three Independent Requests

`InvoiceCalculator` holds VAT calculation, loyalty discounts, and payment processing fees. Three business groups change independently, and each edits the same class.

**Hint:** Suspect Divergent Change. Identify each policy's owner and invariants; consider extracting `TaxPolicy`, `LoyaltyDiscountPolicy`, and `PaymentFeePolicy`, leaving the invoice calculator to coordinate. Do not split if the rules genuinely change together with no distinct boundary.

### Exercise 2. One Rule in Many Places

Return fees are calculated in `ReturnController`, `RefundService`, `CustomerPortal`, and `BatchRefundJob`. Each uses a similar fee rate that has drifted slightly over several edits.

**Hint:** Suspect Shotgun Surgery combined with Duplicate Code. Before merging, verify whether they share the same policy and effective timing. Create a `ReturnFeePolicy` with a clear contract/version, migrate each caller, and test historical cases.

### Exercise 3. One PR Editing Ten Files

The team adds a `currency` field to a public API and updates schema, SDK, client, docs, and contract tests.

**Hint:** Insufficient to call Shotgun Surgery. This can be an intentional contract update. Contrast it with duplicating a pricing formula that forces edits across many classes.

### Exercise 4. A 20-Line Class with Multiple Reasons

`NotificationSelector` has three small methods: selecting a marketing channel, a security alert channel, and an invoice channel. Each policy has a different owner and changes independently.

**Hint:** Could still be Divergent Change despite being short. Split along meaningful policies/owners; do not use line count as the sole criterion.

### Exercise 5. Two Identical Formulas with Different Versions

Checkout computes current shipping fees; Invoice displays the fee finalized at purchase time. Both formulas match today, yet invoices must preserve history.

**Hint:** Do not blindly merge into one live recalculation call. Checkout can use the active `ShippingPolicy`; Invoice reads the finalized snapshot and `policyVersion`. The two places have different temporal semantics.

### Exercise 6. One Class Edited by Multiple Teams

`OrderApplicationService` is edited by the API team, database team, and operations team, yet every change strictly concerns orchestrating the same delivery workflow.

**Hint:** Insufficient evidence for Divergent Change. Verify whether the reasons are genuinely independent; an orchestrator class may legitimately change when the workflow changes. Split responsibilities only if it also contains tax rules, permissions, and DB mapping.

### Exercise 7. One Shared Policy Behind Multiple Wrappers

`CheckoutFee`, `InvoiceFee`, and `SummaryFee` all call the same `ShippingPolicy`, yet each keeps a wrapper class that only forwards calls.

**Hint:** The rule is centralized, yet the wrappers may be Middle Men. Check public contracts/DI/interceptors; if they add no value, inline the wrappers and call the policy directly.

### Exercise 8. Large Class and Multiple Copies Simultaneously

`CheckoutManager` holds tax, discount, and shipping; meanwhile, invoice and summary duplicate part of the shipping logic.

**Hint:** Divergent Change and Shotgun Surgery may coexist. Separate policies by reason to change, then unify the genuinely shared shipping logic. Keep invoice snapshots and avoid creating a `GodPolicy`.

## 21. Review Checklist

Before refactoring, answer:

1. Which change is being analyzed? Is it a policy requirement or a contract change?
2. How many independent reasons force one class to be edited? Is there evidence from PRs/commits and owners?
3. Does one reason force edits across many places? Are those places duplicating the same knowledge or holding distinct responsibilities?
4. Do the formulas genuinely share semantics? Are units, versions, rounding, timing, and exceptions identical?
5. Who owns the policy? Should we extract a policy, entity method, or domain service?
6. Are there historical snapshots to preserve? Do not recalculate finalized data using current rules.
7. Which tests describe legacy and desired behavior? Are there boundary, error, and cross-consumer consistency tests?
8. Does the refactoring create Middle Men, a Large Class, or speculative abstractions?
9. Is the post-refactor edit scope healthier? Can one policy change without touching unrelated places?
10. What is the post-refactor evidence? Duplicate count, review time, consistency bugs, dependencies, and tests.

## 22. Summary

Divergent Change and Shotgun Surgery represent opposite directions of change propagation. Divergent Change occurs when one class/module must change for multiple independent reasons; Shotgun Surgery occurs when one reason to change forces edits across many classes/modules. A system can suffer from both—for example, a quote class bundling multiple policies while a fee rule is copied across consumers.

Verify using change history, owners, policy semantics, call graphs, and tests rather than line counts or file counts alone. For Divergent Change, separate responsibilities by reason to change via Extract Class, Move Method, or policies with clear contracts. For Shotgun Surgery, centralize a genuinely shared rule via Extract Function / Move Method / policy module while preserving snapshots and intentional business differences.

Good refactoring makes each reason to change primarily affect its rightful owner, allowing independent responsibilities to evolve separately without creating a web of duplicates. The goal is reducing modification cost and inconsistency bugs—not minimizing class or file counts.

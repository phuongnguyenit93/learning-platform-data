# Distinguishing a Duplicated Rule from Two Coincidentally Similar Rules

Two functions both contain the statement `return amountVnd >= 500_000`. One checks the store's **free shipping** eligibility, while the other checks the procurement department's **approval threshold**. They are syntactically identical and both use the number `500_000`, yet they should not necessarily share one function. Conversely, two places calculating delivery fees using different loops and conditionals may still be maintaining **the exact same shipping policy**. When that policy changes, updating only one place creates behavioral divergence.

This is the core issue when diagnosing **Duplicate Code**: distinguishing **structural code duplication** from **business knowledge duplication**. This lesson belongs to the **Duplicate Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module builds the ability to recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them using **context, tests, and metrics**, and choose the right refactoring. The focus of this lesson is knowing **when to consolidate logic into a single source of truth**, and **when to keep two rules independent** even if they currently share the same formula.

After this lesson, you will be able to:

1. State the difference between *copy-pasted logic*, *two similar calculations*, and *one business rule implemented in multiple places*.
2. Use **rule ownership, reason to change, scope of application, effective timing, and exceptions** to evaluate two code snippets.
3. Analyze examples where consolidating code is right and examples where consolidating code creates wrong coupling.
4. Write **contract tests** that protect rule semantics, not just tests checking that two functions return the same output today.
5. Choose Extract Function, Move Method, or policy encapsulation when backed by evidence, while controlling behavior and system boundaries.

## 1. Three distinct things often lumped together as "duplicate code"

| Phenomenon | Observation | Should it be consolidated? |
| --- | --- | --- |
| **Textual or structural duplication** | Two snippets share lines, operators, loops, or near-identical ASTs | Insufficient evidence; must check semantics and ownership |
| **Technical algorithm duplication** | Two places sort, traverse arrays, format strings, or sum values | Can leverage a shared library/function if the contract is truly shared, though not always needed |
| **Business knowledge duplication** | The same rule for pricing, limits, taxes, or authorization is re-implemented in multiple places | Strong candidate to place under a single owner, after verifying scope and version |

**Duplicate Code** is a code smell when repetition makes understanding, changing, or preserving consistent behavior costly and error-prone. A smell indicates a **maintainability risk**; it does not by itself prove there is a current bug.

Example:

~~~typescript
const subtotalVnd = lines.reduce(
  (sum, line) => sum + line.unitPriceVnd * line.quantity,
  0
);
~~~

Seeing this expression appear in multiple places does not prove those places must share the **same final pricing policy**. One place may calculate a preliminary quote, while another calculates a post-tax price or uses a snapshot captured at order placement. To diagnose it, ask whether the summation represents **the same knowledge and the same contract** or merely uses a similar computation technique.

### 1.1. One rule can be written with different syntax

~~~typescript
// Flow A: conditional expression.
function rateA(isGold: boolean, subtotalVnd: number): number {
  return isGold ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
}

// Flow B: if-branch, but the same current formula.
function rateB(isGold: boolean, subtotalVnd: number): number {
  let result = subtotalVnd;
  if (isGold) {
    result = Math.round(subtotalVnd - subtotalVnd * 0.1);
  }
  return result;
}
~~~

The two functions look different and can round differently in some floating-point cases due to operation order. **You cannot claim equivalence simply because both mention "10%".** If both are defined as implementing *one GOLD policy*, verify the canonical formula and edge cases, then pick one unified implementation. If they belong to **two policies managed by different owners**, preserve that boundary even if values currently match.

## 2. The core question: who owns the rule and why does it change?

To tell the two cases apart, try answering:

> **If a rule changes tomorrow, does the business owner expect all code snippets under review to change at the same time, according to the same specification?**

This is a test of **reason to change**, not an order to modify every file whenever one number shifts. It helps locate a **single source of truth** when multiple places implement the same knowledge.

| Question | Signals "one duplicated rule" | Signals "two coincidentally similar rules" |
| --- | --- | --- |
| **Specification source** | Same clause or business decision | Two separately approved documents/policies |
| **Owner** | Same product owner/team managing the policy | Different owners or bounded contexts |
| **Application conditions** | Same inputs, scope, timing, and exceptions | Different implicit conditions, versions, or exceptions |
| **Reason to change** | Changing rule X must update all flows | Rule A can change while B stays unchanged |
| **Contract tests** | Same expected behavior for the same data snapshot | Independent test suites with separate goals and examples |
| **Change history** | Multiple PRs updated both places for one requirement; a missed update caused a bug | Independent changes or only touched together during code cleanups |
| **Naming semantics** | Both are `shippingFeePolicy` of the same service | One is a shipping promotion, the other is spending approval |

No single row in this table is absolute proof. A team might not have split a policy into separate documents yet; two modules may share an owner yet still require different versions. Combine **specifications, conversations with domain experts, tests, history, and architectural boundaries**.

## 3. Example A — One duplicated rule

Suppose an e-commerce platform has **one delivery fee policy** for both instant quotes and checkout within the **same effective period**:

- Zone `LOCAL`: delivery fee **0 VND**.
- Zone `REMOTE`: delivery fee **50,000 VND**.
- Both `preview` and `checkout` flows must apply that same rule when processing the same price version.

### 3.1. Current state: two implementations of the same policy

~~~typescript
type DeliveryZone = "LOCAL" | "REMOTE";

function previewDeliveryFeeVnd(zone: DeliveryZone): number {
  if (zone === "REMOTE") {
    return 50_000;
  }
  return 0;
}

function checkoutDeliveryFeeVnd(zone: DeliveryZone): number {
  const feeVnd = zone === "REMOTE" ? 50_000 : 0;
  return feeVnd;
}
~~~

The syntax differs slightly, yet both encode **one fee table**. If tomorrow the `REMOTE` fee increases to **65,000 VND**, the team must remember to update both places. Suppose only `preview` is updated: the buyer sees a 65,000 VND fee before ordering, while checkout charges 50,000 VND.

The core issue is not that both functions are three lines long. The issue is that **one business decision is stored in two independent locations**, allowing them to **diverge**.

### 3.2. Is there enough evidence to consolidate the logic?

Conclude only after confirming:

1. Both flows use **the same fee type**, not an "estimated" preview and a "finalized" checkout with different rules.
2. The `LOCAL/REMOTE` policy and effective timing are managed by **the same owner**.
3. Both process **the same fee-schedule snapshot/version** in situations requiring equivalent results.
4. No flow-specific promotions, price locks, or exceptions apply.

When these conditions hold, extracting a shared function is justified.

### 3.3. After refactoring: placing the policy in one clearly named location

~~~typescript
function calculateDeliveryFeeVnd(zone: DeliveryZone): number {
  return zone === "REMOTE" ? 50_000 : 0;
}

function previewDeliveryFeeVnd(zone: DeliveryZone): number {
  return calculateDeliveryFeeVnd(zone);
}

function checkoutDeliveryFeeVnd(zone: DeliveryZone): number {
  return calculateDeliveryFeeVnd(zone);
}
~~~

The two wrapper functions are kept if existing callers rely on the old names; if they are internal-only and add no contract, callers can invoke `calculateDeliveryFeeVnd` directly. Do not keep wrappers just to preserve an extra call layer.

The key change is that **only one location implements the fee table**. The name `calculateDeliveryFeeVnd` conveys the **meaning**, far better than `commonUtil()` or `getFee2()`.

### 3.4. Watch price versioning and order-lock timing

Even for the same policy, `preview` on Monday and `checkout` on Tuesday **do not necessarily yield the same amount** if prices change in between. Distinguish:

- **Same rule, same version**: should produce the same result for the same input.
- **Same rule, different effective version**: may legitimately produce different results.
- **Two independent rules**: may coincidentally match at one point in time but have no obligation to stay synchronized.

If the product **promises to honor quoted prices**, checkout must use an identified, validity-verified quote/snapshot; you cannot simply re-run the helper against the latest prices and expect the commitment to hold. Versions can be modeled in a policy object:

~~~typescript
type DeliveryFeePolicy = Readonly<{
  version: string;
  remoteFeeVnd: number;
}>;

function deliveryFeeAt(
  zone: DeliveryZone,
  policy: DeliveryFeePolicy
): number {
  return zone === "REMOTE" ? policy.remoteFeeVnd : 0;
}

const policy2026: DeliveryFeePolicy = {
  version: "shipping-2026-12",
  remoteFeeVnd: 50_000
};

const quotedFeeVnd = deliveryFeeAt("REMOTE", policy2026);
// 50_000
~~~

This illustrates rule organization, **not a quote-signing or verification mechanism**. In production, `version` must be governed by an authoritative source and tied to the quote contract. Parameterizing a policy only pays off if the system actually needs distinct versions; there is no requirement to wrap a static, stable fee in an object.

## 4. Example B — Two rules coincidentally sharing a formula

A system has two independent departments:

- **Promotions:** customers with **cart subtotal of at least 500,000 VND** get free delivery.
- **Internal procurement:** a supply purchase request with a **total value of at least 500,000 VND** requires manager approval.

At the moment, both check `>= 500_000`.

~~~typescript
function qualifiesForFreeShipping(
  cartSubtotalVnd: number
): boolean {
  return cartSubtotalVnd >= 500_000;
}

function requiresPurchaseApproval(
  purchaseAmountVnd: number
): boolean {
  return purchaseAmountVnd >= 500_000;
}
~~~

The two functions are similar enough that a clone detector might flag them. Yet **free shipping** and **purchase approval** have different owners, goals, subjects, and change schedules.

### 4.1. Hasty refactoring can introduce wrong coupling

~~~typescript
// Generic name obscures two independent policies.
function meetsImportantAmount(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}

function qualifiesForFreeShippingBad(amountVnd: number): boolean {
  return meetsImportantAmount(amountVnd);
}

function requiresPurchaseApprovalBad(amountVnd: number): boolean {
  return meetsImportantAmount(amountVnd);
}
~~~

Suppose marketing raises the free-shipping threshold to **600,000 VND**, while procurement still requires approval from **500,000 VND**. If a developer changes `500_000` in `meetsImportantAmount` to `600_000`, they accidentally **break the approval workflow**.

Consolidating a constant or function can force two policies to **share an improper change lifecycle**. That is a wrong abstraction, even though it reduces duplicated code snippets.

### 4.2. Preserving ownership of the two policies

~~~typescript
const FREE_SHIPPING_SUBTOTAL_THRESHOLD_VND = 600_000;
const PURCHASE_APPROVAL_THRESHOLD_VND = 500_000;

function qualifiesForFreeShipping(
  cartSubtotalVnd: number
): boolean {
  return cartSubtotalVnd >=
    FREE_SHIPPING_SUBTOTAL_THRESHOLD_VND;
}

function requiresPurchaseApproval(
  purchaseAmountVnd: number
): boolean {
  return purchaseAmountVnd >=
    PURCHASE_APPROVAL_THRESHOLD_VND;
}
~~~

Both `>=` expressions remain similar, yet each function expresses **its own policy**. In a large system, each policy may live in its own module and test suite. Keeping a few lines of similar code is a justified choice when it protects **independent changeability**.

### 4.3. The "what if one side changes tomorrow?" test

| Hypothetical event | Free shipping | Purchase approval | Should they change together automatically? |
| --- | --- | --- | --- |
| Marketing raises threshold to 600,000 VND | Changes | Stays 500,000 VND | **No** |
| Procurement raises threshold to 800,000 VND | Stays 600,000 VND | Changes | **No** |
| Internal money representation changes from number to `MoneyVnd` | May need type update | May need type update | Shared **infrastructure** change, not shared business policy |

The last row is crucial: two snippets edited in the same PR for a **money type**, formatter, or API **do not prove** they belong to the same business rule. Distinguish *shared technical changes* from *shared business decisions*.

## 5. "Same rule" means same contract, not just same formula

In practice, two snippets may use the same word "discount" yet differ along:

| Comparison dimension | Possible differences | Why it affects the merge decision |
| --- | --- | --- |
| **Calculation base** | Item subtotal, post-tax total, total including shipping | Multiplying by 0.9 gives the wrong number when applied to a different quantity |
| **Timing** | Quote, order placement, invoicing, refund | Policy may shift between lifecycle moments |
| **Version** | Current price table, committed snapshot | Must preserve history and reproducibility |
| **Units** | Whole VND, USD minor units, percentages | Plain `number` hides currency and rounding differences |
| **Audience** | GOLD members, new customers, internal staff | Same threshold today, different eligibility criteria |
| **Exceptions** | Coupons, restricted delivery zones, special campaigns | An overly generic helper can swallow exceptions |
| **Policy owner** | Marketing, finance, legal, operations | Each owner has different authority and change cadence |

A good Duplicate Code finding should state **what knowledge is being repeated**, not merely "there are 12 similar lines."

### 5.1. An example with identical structure but different concepts

~~~typescript
function trialExpiresSoon(daysUntilEnd: number): boolean {
  return daysUntilEnd <= 7;
}

function paymentIsOverdueByAtMostAWeek(
  overdueDays: number
): boolean {
  return overdueDays <= 7;
}
~~~

Both functions use `<= 7`, yet one refers to **days remaining before trial expiration** and the other to **days past payment due date**. If `overdueDays` can be negative, the second function might also need `>= 0` to reflect its intent. Clarify the data definitions and requirements of each flow instead of immediately extracting `isWithinSevenDays`.

This example also shows that **having a formula-like function name** does not guarantee a correct contract. Spottting a wrong condition is a **functional bug**, distinct from a structural smell.

### 5.2. Same rule implemented with different code

~~~typescript
type BasketLine = { unitPriceVnd: number; quantity: number };

function previewSubtotalVnd(lines: BasketLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function checkoutSubtotalVnd(lines: BasketLine[]): number {
  let sumVnd = 0;
  for (const line of lines) {
    sumVnd += line.quantity * line.unitPriceVnd;
  }
  return sumVnd;
}
~~~

If the spec confirms both flows compute **the subtotal of a basket using the same unit-price snapshot**, this is a knowledge duplication candidate despite differing loop styles. If preview uses estimated prices while checkout must fetch contract-locked unit prices, sharing a function taking `BasketLine[]` may still be valid **for summing**, while **choosing the price data source** must stay behind separate boundaries.

A shared function should typically capture **the genuinely shared rule**, rather than stuffing divergent pre- and post-steps into a tangled chain of `if (isCheckout)` branches.

## 6. How to verify instead of relying solely on clone detector output

Tools can measure textual, token, or AST similarity. They are useful for **surfacing candidates for review**; 80–100% similarity between two blocks does not by itself prove they share one policy. Nor does every copy of knowledge share identical tokens.

### 6.1. Analysis workflow for a pair of code snippets

1. **Describe each snippet's behavior independently.** Note inputs, outputs, side effects, boundary conditions, data read, and units.
2. **Trace the specification source.** Find the user story, business rule, API contract, or policy owner; avoid inferring from function names.
3. **Compare semantics.** Do they share purpose, target audience, version, exceptions, and rounding?
4. **Test a hypothetical change request.** If one side changes, must the other change under the same spec?
5. **Inspect change history selectively.** Read PRs/commits for a few changes of **the same business type**; note synchronized edits or missed updates.
6. **Cross-check tests.** Do both snippets share the same contract examples, or only overlap on a few "happy" inputs?
7. **Conclude with a confidence level.** Same rule, different rules, or insufficient evidence; choose the matching refactoring scope.

### 6.2. Short evidence note template

~~~text
Location A: quote/previewDeliveryFeeVnd
Location B: order/checkoutDeliveryFeeVnd

Observations:
- Both: LOCAL = 0; REMOTE = 50,000 VND
- Different syntax, yet express the same current fee table

Hypothesis:
- Same delivery fee policy for the current effective period

Needs verification:
- Same rule owner and scope of application?
- Does quote lock the price or can checkout recalculate?
- Any channel-, region-, or time-specific exceptions?

Decision after verification:
- If same policy and snapshot: share policy/helper
- If independent contracts: keep separate and clarify naming
~~~

This template helps reviewers or issue assignees understand **why** two locations can be merged, rather than just receiving a demand to "DRY these two functions."

## 7. Using change history and metrics purposefully

In a large codebase, nobody can read every pair of snippets. Metrics can help prioritize investigation:

| Source | Helps reveal | Limitations |
| --- | --- | --- |
| **Clone detector** | Regions with textual, token, AST, or structural similarity | False positives; misses knowledge duplicated with different syntax |
| **Duplication ratio** | Modules with unusually high copy volume | High ratio does not equal high risk; generated code can dominate percentages |
| **Co-change in commits/PRs** | Two areas frequently edited for the same type of change | Commits may mix formatting, refactors, or unrelated API updates |
| **Bugs from missing a copy** | Strong evidence of maintenance cost for a shared rule | Absence of recorded bugs does not mean zero risk |
| **Policy change frequency** | Whether centralization pays off | Rarely changed rules still matter if errors carry severe impact |
| **Call site / fan-in count** | Blast radius of changing a shared helper | Wrong centralization couples many flows to one change |
| **Tests and contract fixtures** | Protects required similarities and differences | Green tests do not prove two rules share the same intent |

For example, two functions modified across three PRs for delivery-fee updates **may** support the same-policy conclusion. But if those three PRs were TypeScript upgrades, formatter runs, and variable renames, the co-change signal **lacks semantic value**.

When reporting, state: "Confirmed both flows use the same fee schedule and found one past bug from a missed update" rather than "87% duplication requires mandatory refactoring."

## 8. When consolidating logic: choose the right level of abstraction

There are several ways to reduce duplicate maintenance of a rule:

| Situation | Approach to consider | What to avoid |
| --- | --- | --- |
| Same pure calculation, same contract | **Extract Function** named after the rule | `commonCalculation()` that hides intent |
| Same multi-parameter policy, versioned or configurable | **Extract Class/Policy** or configuration value object | One `Options` bag holding fields from multiple domains |
| Logic lives on the wrong object | **Move Method** after confirming behavior ownership | Moving logic merely to where the most fields are read |
| Multiple places share one config value with its own lifecycle | Clearly governed policy config source with proper distribution/caching | Arbitrary global mutable state or mid-transaction version shifts |
| Same technical protocol, different policies | Share **technical** library at a truly stable layer; keep policies separate | Building a `BusinessRulesUtil` governing multiple bounded contexts |

**DRY (Don't Repeat Yourself)** is more deeply understood as *avoid maintaining the same knowledge across multiple unsynchronized sources*. **Merely merging similar-looking lines** can create an abstraction cluttered with conditional branches like `if (useCase === "purchaseApproval")`, increasing **coupling** and making changes harder.

### 8.1. Do not turn business differences into boolean flags inside a shared helper

~~~typescript
// A questionable "unified" abstraction:
function meetsThreshold(
  amountVnd: number,
  isMarketingRule: boolean
): boolean {
  const threshold = isMarketingRule ? 600_000 : 500_000;
  return amountVnd >= threshold;
}
~~~

This function knows about **two independent policies** and hides them behind an opaque boolean. Once each policy gains its own exceptions, the helper accumulates branches and becomes an unnecessary shared point of change.

Conversely, a plain comparison `amount >= threshold` is not inherently bad; it is simply too trivial to warrant its own abstraction. You can keep `qualifiesForFreeShipping` and `requiresPurchaseApproval` expressing their own conditions, or move each policy to its owning module.

### 8.2. Share the "mechanism" while keeping "policies" separate

For instance, two teams both need to read `MoneyVnd` from JSON. Sharing a parser that **validates safe integer VND** may make sense, while marketing and procurement business thresholds remain separate. Distinguish:

- **Technical mechanism:** parsing money, handling database connections, normalizing formats to a protocol.
- **Domain rule:** discount eligibility, approval limits, loyalty points, surcharge amounts.

A mechanism can be shared across domains when the technical contract matches. That **does not turn two business decisions** into one policy.

## 9. Writing tests to protect both similarity and independence

### 9.1. Tests for a centralized policy

The example below uses Vitest and `calculateDeliveryFeeVnd` from Section 3. Both flows call that helper under the same policy version.

~~~typescript
import { describe, expect, it } from "vitest";

describe("shipping fee policy", () => {
  it("LOCAL has zero fee", () => {
    expect(calculateDeliveryFeeVnd("LOCAL")).toBe(0);
  });

  it("REMOTE has a 50,000 VND fee", () => {
    expect(calculateDeliveryFeeVnd("REMOTE")).toBe(50_000);
  });

  it("preview and checkout use the same fee for the same version", () => {
    expect(previewDeliveryFeeVnd("REMOTE")).toBe(50_000);
    expect(checkoutDeliveryFeeVnd("REMOTE")).toBe(50_000);
  });
});
~~~

Crucial point: the expected value `50_000` is a **contract fact**, not a value computed by calling the very helper under test. If you only write:

~~~typescript
expect(previewDeliveryFeeVnd("REMOTE"))
  .toBe(checkoutDeliveryFeeVnd("REMOTE"));
~~~

the test still passes when **both are identically wrong**, such as both returning 65,000 VND when the current contract specifies 50,000 VND. Verify **rule correctness** first, then verify **consistency across flows**.

When fees come from a versioned policy, tests should pin a **version/snapshot** or config fixture; avoid relying on a "current" fee that shifts silently outside the test.

### 9.2. Tests asserting two independent policies

For the two functions in Section 4 after marketing updated its threshold:

~~~typescript
import { expect, it } from "vitest";

it("free shipping starts at 600,000 VND", () => {
  expect(qualifiesForFreeShipping(599_999)).toBe(false);
  expect(qualifiesForFreeShipping(600_000)).toBe(true);
});

it("procurement still requires approval from 500,000 VND", () => {
  expect(requiresPurchaseApproval(499_999)).toBe(false);
  expect(requiresPurchaseApproval(500_000)).toBe(true);
});

it("at 550,000 VND, the two policies may legitimately differ", () => {
  expect(qualifiesForFreeShipping(550_000)).toBe(false);
  expect(requiresPurchaseApproval(550_000)).toBe(true);
});
~~~

The last test is not trying to force the two functions to differ; it proves **specified independence**. When one side's threshold changes, the other side's tests guard against unintended ripple changes.

### 9.3. Regression checks before extracting logic

Before consolidating a rule, verify:

1. **Boundary values:** exact threshold, just below, and just above.
2. **Units and rounding:** VND, percentages, taxes, and whether shipping is applied before or after discounts.
3. **Empty/invalid data:** where invalid inputs must be rejected according to the contract.
4. **Versions and timing:** whether quoted prices, committed prices, and new policies are used in the same step.
5. **Side effects:** whether the new shared part introduces I/O, state mutation, or different exceptions.
6. **All callers:** update all call sites, including background jobs, event consumers, and code outside the current module.

**Refactoring** must preserve expected behavior. If you discover two copies have **diverged and one is wrong**, determine which is right against the spec; do not pick whichever looks cleaner and force both to use it without tests.

## 10. Relationship with Shotgun Surgery and other smells

A rule duplicated in many places can cause a small change to touch many files. When that happens frequently and updates are easily missed, you may have both **Duplicate Code** and **Shotgun Surgery**.

| Smell | How it can co-occur with Duplicate Code | How to verify separately |
| --- | --- | --- |
| **Long Method** | Each flow both computes prices and performs I/O, burying shared formulas inside long functions | Inspect responsibilities and abstraction levels inside each function |
| **Large Class** | One class implements many rules that belong to different modules | Review the whole class and its independent reasons to change |
| **Feature Envy** | A discount helper manipulates too much data belonging to another domain object | Determine behavior ownership, not just field counts |
| **Duplicate Code** | One business decision is implemented in two or more places | Compare contracts, policy owners, versions, and history |
| **Shotgun Surgery** | One policy change forces edits across many independent areas, risking missed spots | Track similar PRs and actual edit locations |

Do not infer Shotgun Surgery solely because code appears in two places: they may never need to change together or may live in two independent bounded contexts. Nor is every multi-file change a smell; updating tests, docs, and clients when changing an API is a legitimate consequence.

Conversely, **Shotgun Surgery can exist without code clones**: the same rule may be expressed differently in pricing code, config, and a stored procedure, forcing every change across multiple systems. Diagnostic thinking must look at **where knowledge changes**, not just matching text.

## 11. When is intentional duplication acceptable?

There are situations where keeping logic separate is a sound design decision:

- **Two independent bounded contexts** with distinct concepts and lifecycles, even if their formulas match today.
- **Two rules with different authorities**, such as legal compliance and marketing campaigns, which can change independently.
- **Auto-generated code** from the same schema or compiler, which should not be refactored by hand; edit the generation source.
- **Independent examples/tests** sharing a few setup lines where each fixture expresses a distinct goal.
- **Independently deployed services** communicating via versioned contracts; sharing a single library could introduce unnecessary release coupling.

This does not mean "copy-paste freely." Document **why independence is desirable**, test each contract separately, and prevent coincidental similarity from misleading future maintainers into synchronizing every change. If two snippets implement *the exact same rule* and require continuous synchronization, finding a shared owner remains the stronger path.

### 11.1. Do not apply the "rule of three" mechanically

A critical rule may need a single source of truth on the **second copy** if divergence causes major damage. Conversely, three `>= 500_000` comparisons across three unrelated domains do not justify extracting a shared helper. The "rule of three" is just a reminder against premature abstraction, **not a substitute for verifying intent**.

### 11.2. Account for the cost of abstraction

A shared policy called by multiple services can:

- Create a central, governable point of change.
- Reduce missed-update bugs.
- Yet also force domains to deploy the same version together or add a hard-to-manage dependency.

Evaluate based on **true independence**, required consistency, and the system's distribution/versioning mechanism. In a monolith, a shared policy module may be simple. In a distributed system, you may need to publish policy versions, share configuration data, or enforce synchronized contracts rather than bundling every service into one shared code library.

## 12. Classification practice: duplicated rule or coincidental similarity?

Read each scenario and identify the **available evidence**, **what needs verification**, and the **recommended action**.

### Scenario A — Two checkout channels

Web and mobile apps both give GOLD members 10% off the item subtotal. Both codebases compute prices separately; when the promotion changes, product management always requires both to update the same day. Previously, a bug caused mobile to calculate 10% while web calculated 8%.

**Hint:** There is strong evidence of **one rule implemented in multiple places**, while the sharing mechanism must fit the architecture and each client's contract. You might move pricing to a versioned backend policy or centrally managed policy source, with contract tests on web/mobile. Do not merely release a new helper and assume all client versions synchronize automatically.

### Scenario B — Two 500,000 VND thresholds

Marketing uses 500,000 VND for free delivery; finance uses 500,000 VND for expense approval. There is no requirement that they change together.

**Hint:** **Two independent rules** that happen to share a value and operator. Keep distinct names and policies; test separately. You may share a money type or validation mechanism where appropriate.

### Scenario C — Same 10% multiplication in refunds and discounts

`calculateDiscount` and `calculateRefundFee` both multiply by 0.1. One discounts before tax; the other charges a post-delivery refund handling fee. The two policies are owned by different teams.

**Hint:** Shared arithmetic, **not the same rule**. Do not extract a shared `applyTenPercent()` just for `0.1`. Also inspect calculation bases, rounding, and applicability conditions for each flow.

### Scenario D — Two syntactically different subtotal formulas

Preview uses `reduce`, while checkout uses `for`; requirements confirm both must compute the same subtotal over the same unit-price snapshot. A past fix for negative quantities updated only preview.

**Hint:** Candidate **business-knowledge Duplicate Code** despite differing syntax. Write spec-based tests validating quantities, subtotals, and edge cases before extracting a shared function. If negative quantities are invalid, clarify where input validation belongs; do not bake an old bug into the shared helper.

### Scenario E — Two "7-day delay" calculators

One function calculates when to notify before a trial expires; another determines whether a payment is overdue by up to seven days. Both use the number 7 and the same date library.

**Hint:** Insufficient evidence to merge **policies**. Verify date definitions, timezones, inclusive/exclusive boundaries, and rule ownership. You can share a **standard date-handling library**, while keeping the two business decisions separate.

### Scenario F — Two modules holding the same tax table

Invoicing and accounting both need the same tax schedule by country and **transaction timestamp**. Currently each module stores its own copy; bugs have occurred when one copy was updated late.

**Hint:** Evidence of **the same versioned data/rule**; identify the policy owner and effective-time distribution mechanism, and add contract tests. Do not simply replace all past tax calculations with the latest schedule, because historical invoices must use the schedule effective at the proper time.

### Scenario G — Clone detector reports 92% similarity

Two DTO classes across two different protocols have 92% matching lines; one must preserve `snake_case` for API V1, while the other uses `camelCase` for event V2. No business change has ever forced both DTOs to change together.

**Hint:** Code similarity **is not enough** to conclude a duplicated policy. The two contracts have separate lifecycles; merging both DTOs into a shared type could couple versions unnecessarily. Check source schemas and consumers before proposing consolidation.

## 13. Refactoring decision template for reviews or issues

When filing an issue, describe the problem in terms of **the rule** and **change risk**:

~~~text
Title: Quote and checkout flows duplicate the same REMOTE fee schedule

Business source:
- Shared delivery policy managed by the operations team
- LOCAL = 0 VND, REMOTE = 50,000 VND for the current effective period

Findings:
- previewDeliveryFeeVnd() and checkoutDeliveryFeeVnd()
- Two places store the same fee table with slightly different code
- History includes a fee update where only one place was modified

Needs verification before merging:
- Does quote lock a price version or recalculate using current fees?
- Do the two flows have separate promotions/exceptions?

Plan:
- Place the fee rule into a policy/helper with a clear owner
- Keep wrappers if legacy APIs/callers require compatibility
- Test fee values and consistency under the same snapshot

Definition of done:
- No longer two independent sources implementing the same fee table
- Boundary, version, and relevant call-site tests pass
- Checkout behavior, error handling, and side effects preserve the contract
~~~

For coincidental similarity, an issue can record the opposite conclusion: "`qualifiesForFreeShipping` and `requiresPurchaseApproval` currently share the same threshold yet belong to two independent policies; **do not extract a shared helper**. Keep separate tests and thresholds per module." This is also a valuable technical conclusion because it prevents wrong abstractions during future cleanups.

## 14. Checklist before consolidating two code snippets

- [ ] Identified what **business knowledge** or technical mechanism is repeated, rather than comparing syntax alone?
- [ ] Do both places share the **same purpose, inputs, outputs, units, rounding, and exceptions**?
- [ ] Do both places share the **same policy owner, scope, and effective timing**?
- [ ] If rule A changes tomorrow, **must** rule B change under the same requirement?
- [ ] Inspected change history grouped by **business topic**, separated from formatting/migration/chore commits?
- [ ] Verified whether preview/checkout use different **price snapshots or policy versions**?
- [ ] Do tests use **expected values from the specification**, rather than merely comparing two functions to each other?
- [ ] If consolidating, do the new helper/policy name and boundary **belong to the right knowledge owner**?
- [ ] Does merging introduce new coupling, use-case conditional branches, or unnecessary deployment dependencies?
- [ ] If keeping separate, are the **rationale, naming, and independent tests** clear enough so future maintainers understand why not to merge?
- [ ] During refactoring, do call sites, behavior, error handling, rounding, and side effects still honor the contract?

**Key takeaway:** Two code snippets with identical text **are not necessarily Duplicate Code that needs fixing**, and two snippets with different syntax **can still duplicate the same business knowledge**. Work from **intent, ownership, reason to change, effective timing, and contract tests** to establish whether there is one rule or two. When there is truly **one business source of truth**, consolidating logic appropriately reduces divergence risk. When two policies are **independent in meaning and lifecycle**, keeping them separate is safer than creating a shared abstraction solely to cut down duplicated line counts.

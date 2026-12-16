# Identifying a Single Change That Requires Editing Many Places (Shotgun Surgery)

Product decides to raise the free-shipping threshold from **500,000 VND to 600,000 VND**. The change is only a single business rule, yet the development team has to modify the fee-estimation function on the cart page, the order-confirmation branch, the notification email, the customer-support screen, and the operations report. Two missed locations still calculate using the old threshold. After deployment, customers see one fee at checkout, while support agents explain a different amount.

This is the signature signal of **Shotgun Surgery**: **a single reason to change** triggers **small edits across many places that should not all know that detail**. The problem is not "editing five files is wrong." When changing a public API, it can be completely reasonable to update the implementation, migration, documentation, and multiple tests. What we need to find is **which knowledge is being duplicated and why multiple places must change together**.

The lesson **"Identifying a Single Change That Requires Editing Many Places (Shotgun Surgery)"** belongs to the **Shotgun Surgery** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. This module helps identify code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to assess risks around responsibility and maintainability, then uses context, tests, and metrics to choose an appropriate refactoring instead of fixing things mechanically.

**Learning outcomes:** you can recognize dispersed changes through code modification history and dependency paths; distinguish them from an intentional multi-layer change; map **one rule → usage sites**; write tests that catch out-of-sync behavior; determine where rule ownership belongs; and plan how to consolidate logic without corrupting finalized prices, order history, or API contracts.

## 1. What is Shotgun Surgery?

A Shotgun Surgery code smell appears when, **every time a concept changes**, maintainers must locate and edit **many related fragments of logic across different classes, modules, or layers**. Each edit might touch only one or two lines, but the combined impact creates risks:

- **Omissions:** one execution path continues using the old rule.
- **Inconsistency:** different screens, channels, or jobs handle the same concept in different ways.
- **High verification cost:** changing one rule requires understanding many callers, states, and tests.
- **Difficult code reviews:** small edits scattered across the codebase make it hard for reviewers to ensure all changes belong to the same reason to change.
- **Dependency leakage:** modules at the system boundary must know business details when they should only need an already-determined result.

### A pragmatic definition

Do not ask "how many files changed?" first. Ask:

> **If only one business decision changes, why do multiple places need to edit the same knowledge or the same formula?**

This is a question about **responsibility distribution**, not merely diff size.

### A short example

```ts
// checkout.ts
const free = afterDiscountVnd >= 500_000;

// email-preview.ts
const free = orderValueVnd >= 500_000;

// support-helper.ts
const free = netAmountVnd >= 500_000;
```

Three differently named variables may all be encoding **the same rule**. If the business semantics truly match, having to change the threshold in all three places is a signal worth investigating. However, if the email displays the **fee already charged in the past** while checkout calculates the **current fee**, forcing all three to use a single current constant could **break business correctness**. You must verify the meaning of the data before consolidating.

## 2. Distinguishing Shotgun Surgery from nearby smells

| Concept | Typical symptom | Distinguishing question |
| --- | --- | --- |
| **Shotgun Surgery** | One reason to change forces **multiple modules** to be edited. | "When one policy changes, which places must all be edited together?" |
| **Divergent Change** | **One module/class** is frequently edited for many unrelated reasons. | "Does this class hold too many different responsibilities?" |
| **Duplicate Code** | Two or more identical or nearly identical implementations. | "Is this the same knowledge with the same reason to change?" |
| **Feature Envy** | A method mainly uses the data and rules of another object. | "Which owner does this behavior actually belong to?" |
| **Message Chains** | Callers navigate deeply across multiple object relationships. | "Does changing internal structure force many callers to update access paths?" |
| **Large Class** | One class accumulates too much state and behavior. | "Should responsibilities be split instead of continuing to pile into one place?" |
| **Speculative Generality** | Creating premature abstractions for non-existent variants. | "Are we building a broad framework just to fix a few repeated edits?" |

**Shotgun Surgery and Divergent Change can co-occur**: a giant service changes for taxes, addresses, and shipping; at the same time, a shipping rule is copied across several other services. Refactoring must consider **both misplaced centralization and misplaced dispersion**, rather than picking just one label.

**Duplicate Code is not identical to Shotgun Surgery.** Two `formatMoney` implementations sharing the same algorithm might deserve sharing, whereas two calculations that look alike but belong to two **independent policies** may intentionally diverge later. Conversely, the same rule may be expressed with different formulas and variable names and go undetected by duplicate-code tools.

## 3. Observable signs in daily work

The following remarks are often signals:

1. "Whenever the fee tier changes, remember to update checkout, mobile API, report, and email."
2. "This place was fixed, but the nightly batch job still uses the old threshold."
3. "We need a manual checklist listing every file to edit for **the same rule**."
4. "A policy-change PR has a few lines changed across six unrelated controllers/services."
5. "Every module's tests pass, yet the data displayed between two flows differs."
6. "Renaming a concept or internal structure forces many consumers to change paths and conditions."
7. "To add a new status, every place with its own `switch` needs the same new case."
8. "The author of a change knew only one execution path; the remaining consumers were discovered after a bug."

No single piece of evidence is sufficient on its own. For example, a public enum change may **need** updates across different adapters. What to look for is **duplication of a decision that ought to have a single owner**, not every place reacting to a new contract.

### Code-level signals

| Code pattern | Risk to inspect | What may be legitimate |
| --- | --- | --- |
| The same monetary threshold hardcoded in many places | Changing rule is dispersed and easy to miss. | Historical test fixtures need to keep old values. |
| Multiple `if (order.status === ...)` describing the same transition permission | Domain logic is scattered. | UI only displays status rather than deciding state transitions. |
| Multiple `switch` statements on an enum for **the same decision** | Adding a new type requires editing everywhere. | Different projections/adapters may need independent mappings. |
| Multiple modules traverse nested state to compute the same fact | Structure and rules leak to consumers. | DTO adapters need to read external schemas. |
| Services implement the same tax/fee formula independently | May need a policy/domain service. | Taxes/fees apply under different jurisdictions and effective times. |
| Editing one field leads to updates across DTO, persistence, API, and test layers | Large blast radius. | That may be an intentional contract change, not a smell. |

## 4. Do not confuse a large diff with harmful dispersed change

Compare two situations:

**Situation A — suspicious:** raising the free-shipping threshold requires changing the expression `>= 500_000` to `>= 600_000` in three independent pricing functions. All three decide **the current fee for an order at checkout time**.

**Situation B — legitimate:** renaming the public field `shippingFeeVnd` to `deliveryFeeVnd` across the backend, OpenAPI schema, mobile client, data migration, and tests. These files are edited because **one contract spans different layers**, not necessarily because a formula was copied.

| Question | A | B |
| --- | --- | --- |
| Are multiple places independently **deciding the same thing**? | Highly likely. | Not necessarily; multiple places may simply transform a contract. |
| Is there a natural single owner for the logic? | Yes: the fee policy. | There may be a schema/API owner, while each layer keeps its own responsibility. |
| Can the number of places holding the same rule be reduced? | Usually yes. | Not necessarily fewer files when a contract changes. |
| Is it right to eliminate all cross-layer edits? | Not applicable. | Usually no; consumers must update to the contract. |

**Review rule:** identify **which fragment of logic duplicates responsibility**, rather than using the count of files changed or lines changed as the verdict.

## 5. Running case: changing the free-shipping threshold

Suppose a store has a rule applied **when confirming a new order**:

1. The currency unit is integer **VND**. The amount evaluated for the fee is `amountAfterDiscountVnd`.
2. If the post-discount amount is **at or above the threshold**, the shipping fee is **0 VND**.
3. If below the threshold: `city` zone charges **25,000 VND**, and `remote` zone charges **45,000 VND**.
4. The active rule has a threshold of **500,000 VND** (version `ship-v1`); product wants to raise it to **600,000 VND** (version `ship-v2`) for **newly confirmed orders**.
5. The finalized shipping price on old orders **must be preserved** when reprinting invoices or assisting customers. Changing the current policy does not retroactively alter finalized orders.
6. Inputs are validated at the boundary: monetary amounts are non-negative integers within `Number.isSafeInteger`; zone and policy version are valid. The example does not implement full validation, tax, or real carrier rate tables.

**Important:** there are **two distinct responsibilities**: *calculating a new fee* according to the policy selected at checkout, and *reading the charged fee* from order data. Merging both into "a function that computes the fee from the latest config" can fix one smell while introducing a historical-data bug.

### 5.1. Assumed data types

```ts
type DeliveryZone = "city" | "remote";

type CheckoutFacts = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

type CheckoutQuote = Readonly<{
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

type ConfirmedOrder = Readonly<{
  id: string;
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number; // Finalized fee, not a newly estimated fee.
  totalVnd: number;
  shippingPolicyVersion: string;
}>;
```

Each snippet in the **before** and **after** sections represents a design option for comparison. Similarly named classes/functions must not all be copied into the same file without reorganizing exports/imports.

## 6. Before refactoring: one decision scattered across many places

### 6.1. Checkout estimating for the cart

```ts
// checkout-estimate.ts
export function estimateShippingVnd(facts: CheckoutFacts): number {
  if (facts.amountAfterDiscountVnd >= 500_000) return 0;
  return facts.zone === "city" ? 25_000 : 45_000;
}
```

### 6.2. Confirming the order and recording the payable amount

```ts
// confirm-order.ts
export function confirmOrderBefore(
  id: string,
  facts: CheckoutFacts
): ConfirmedOrder {
  const shippingFeeVnd = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;

  return {
    id,
    amountAfterDiscountVnd: facts.amountAfterDiscountVnd,
    shippingFeeVnd,
    totalVnd: facts.amountAfterDiscountVnd + shippingFeeVnd,
    shippingPolicyVersion: "ship-v1",
  };
}
```

### 6.3. Customer support recalculating "to explain the fee"

```ts
// support-explanation.ts
export function explainShippingBefore(
  facts: CheckoutFacts
): string {
  const fee = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;
  return "Shipping fee: " + fee + " VND";
}
```

### 6.4. Receipt email performing yet another calculation

```ts
// receipt-email.ts
export function receiptFeeLineBefore(facts: CheckoutFacts): string {
  const fee = facts.amountAfterDiscountVnd >= 500_000
    ? 0
    : facts.zone === "city" ? 25_000 : 45_000;
  return "Shipping fee: " + fee + " VND";
}
```

The code above has **four independent fee-decision points**. On the surface each function is simple and can pass its own unit test. Yet changing a single threshold creates **four places to remember to update**, and having receipt/support **recalculate from facts** produces wrong results when an order was created under an older policy.

### 6.5. How does a missed edit cause divergence?

Suppose only checkout estimate and confirm order are updated to the 600,000 VND threshold, while support and email keep 500,000 VND.

| New order under `ship-v2` | New Checkout | New Confirm | Old Support | Old Email |
| --- | --- | --- | --- | --- |
| `amount=499_999`, city | 25,000 VND | 25,000 VND | 25,000 VND | 25,000 VND |
| `amount=500_000`, city | **25,000 VND** | **25,000 VND** | **0 VND** | **0 VND** |
| `amount=599_999`, remote | **45,000 VND** | **45,000 VND** | **0 VND** | **0 VND** |
| `amount=600_000`, city | 0 VND | 0 VND | 0 VND | 0 VND |

Bugs cluster around **the range from 500,000 VND to under 600,000 VND**. Tests that only use 100,000 VND or 900,000 VND will **fail to catch** the discrepancy even though the modules are out of sync.

**Signal to investigate:** it is not just that the literal `500_000` is repeated, but that different services all **decide the same fee**. In particular, receipt and support should never re-decide the fee for a confirmed order.

## 7. Mapping "one cause → many edits"

Before refactoring, write a sentence describing the **change reason**:

> "Change the free-shipping policy applied to newly confirmed orders."

Then record **where the condition is actually implemented**:

| Usage site | Why does it need the fee? | Should it own the threshold rule? | Evidence |
| --- | --- | --- | --- |
| Checkout estimate | Show the customer an estimate before confirmation. | **No**, it should call the active fee-calculation policy. | Match estimate with confirm-time fee under the same policy. |
| Confirm order | Decide the final fee and write the snapshot. | **Do not duplicate**, call the policy once. | Confirm persists the fee and policy version. |
| Receipt email | Display the **finalized** fee. | **No**. | Print from `ConfirmedOrder.shippingFeeVnd`. |
| Support view | Explain the **charged** fee. | **No**. | Read the order's snapshot/contract. |
| Ops report | Aggregate fees collected in a period. | **No** if reporting actual revenue collected. | Sum finalized fees, do not simulate current fees. |
| Policy module | Determine the fee for a new quote. | **Yes**, this is the designated owner. | Rule contract and tests. |

Two groups emerge clearly: **callers that need a current calculation** and **callers that need historical facts**. The right way to reduce Shotgun Surgery is not "have everyone call one function regardless of lifecycle point," but **place each decision with the right owner and pass results across boundaries**.

### Dispersion diagram before the change

```mermaid
flowchart TD
    C["A single free-threshold change"] --> A["Checkout calculates independently"]
    C --> B["Confirm calculates independently"]
    C --> D["Support calculates independently"]
    C --> E["Receipt calculates independently"]
    C --> F["Ops report calculates independently"]
    A --> G["Risk of missed updates / divergence"]
    B --> G
    D --> G
    E --> G
    F --> G
```

### A small matrix to classify changes

| If product changes... | Primary owner should be | Places that should not rewrite the formula |
| --- | --- | --- |
| Free-shipping threshold for new orders | `ShippingFeePolicy` | Receipt, support, historical analytics |
| How "25,000 VND" is formatted in emails | Email renderer/i18n | Fee-decision policy |
| JSON shape of the checkout API | API serializer/contract | Policy and reporting jobs |
| Displayed carrier name | UI/presenter or contract mapping | Fee-calculation function if carrier-independent |
| Zone-based fee rules | Corresponding policy version | Modules presenting finalized data |

**A single change may legitimately require multiple places to update**, but each place should change **for its own responsibility** rather than editing **repeated copies of the same business expression**.

## 8. Finding evidence in change history, not only reading current code

Shotgun Surgery often shows up clearest in **maintenance history**:

- Which commits edit **the same rule** across multiple modules?
- When changing a threshold, do authors consistently touch the same set of files?
- Are there bugfix commits like "forgot to update module X" or follow-up PRs fixing missed spots?
- Every time a zone/status/campaign is added, do multiple `if`/`switch` branches have to stay in sync?

### Illustrative Git commands

Run inside an appropriate repository with authorized paths. **The following commands are investigative guidelines**, not historical data from this project:

```bash
# Inspect commits and groups of files that change together.
git log --oneline --stat --since="6 months ago"

# For a known file, inspect its change history.
git log --oneline -- path/to/shipping-policy.ts

# Find commits that increased/decreased occurrences of a literal.
git log -S'500_000' -p -- path/to/relevant/folder

# Find commits whose patches modify lines matching a regex.
git log -G'freeThreshold|shippingFee|freeShipping' -p -- path/to/relevant/folder

# Compare files affected by a specific commit.
git show --name-only --format=fuller <commit-id>
```

`git log -S` tracks changes in **the occurrence count** of a string in diffs (it can miss edits on the same line where the count stays unchanged). `git log -G` searches patches modifying lines that match a **regular expression**. Function names or literals may have been renamed, formatted differently, or driven by config; **finding nothing via a command does not mean no duplicate rule exists**.

Do not conclude from **co-change** alone (two files frequently edited in the same commit). A large feature can legitimately touch multiple layers according to contract; a refactor can intentionally produce a large diff. To identify Shotgun Surgery, examine **why each line had to change**, not just which files appear together.

### Evidence table during PR review

| Collected data | Question to answer |
| --- | --- |
| Fee-calculation expressions across modules | Do they share semantics, point in time, and scope of application? |
| Most recent threshold-change commit | Did multiple places merely update the same literal? |
| Follow-up PRs fixing missed locations | Was there a real defect cost from scattered rules? |
| List of callers of a policy | Does each caller need a **new calculation** or **reading the finalized price**? |
| Related tests | Are there cross-boundary tests that detect discrepancies? |
| Number of places reading internal config | Are UI/infrastructure modules making business decisions? |

In a large repo, narrow the scope to **one specific policy** and map it; there is no need to scan the entire codebase to decide a small change.

## 9. Characterization tests: exposing out-of-sync behavior

Before deleting scattered logic, record **current behavior** and **required behavior**. Two kinds of tests serve different goals:

- **Characterization test:** documents what existing code currently returns, including known bugs.
- **Acceptance/regression test:** asserts what the product must return after the change, including policy applicability scope.

### 9.1. Choosing boundary values

```text
Policy ship-v1: free if amountAfterDiscountVnd >= 500_000.
Policy ship-v2: free if amountAfterDiscountVnd >= 600_000.

Key test points:
499_999   500_000   500_001   599_999   600_000   600_001
```

If you only test very low or very high amounts, out-of-sync versions can still return the same result.

### 9.2. An illustrative test catching out-of-sync behavior

```ts
import { expect, it } from "vitest";

it("estimate and confirmed fee must match under the same policy", () => {
  const facts: CheckoutFacts = {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  };

  // Two hypothetical functions already updated to ship-v2.
  const estimate = estimateShippingV2(facts);
  const confirmed = confirmOrderV2("ORD-01", facts);

  expect(estimate).toBe(45_000);
  expect(confirmed.shippingFeeVnd).toBe(estimate);
});
```

`estimateShippingV2` and `confirmOrderV2` here are **illustrative target names for tests after updating to v2**, not APIs defined in section 6. In a real project, import the actual new API and test against the same policy version. The test does not just assert that "they return the same number": it also pins **45,000 VND** so both cannot agree on the wrong old threshold.

### 9.3. Which test matters more than comparing two screens?

An integration test can:

1. Confirm a new order with policy version `ship-v2` and amount `550_000` in zone `remote`.
2. Verify the finalized fee is **45,000 VND**.
3. Generate a receipt email from **ConfirmedOrder** and verify the email shows **45,000 VND**.
4. Switch the active policy in the fixture to a newer version.
5. Reprint the receipt and verify it still shows **45,000 VND**.

**What needs protection is not just a number**, but the relationship between "the policy selected at confirmation time" and "historical prices not being recalculated."

## 10. After refactoring: one owner for the current calculation

For the case at hand, a simple choice is to move **the new fee-calculation rule** into a clearly named policy module and pass the policy as an immutable input.

### 10.1. Policy and facts represented explicitly

```ts
export type DeliveryZone = "city" | "remote";

export type CheckoutFacts = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

export type ShippingFeePolicy = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const SHIPPING_V1: ShippingFeePolicy = {
  version: "ship-v1",
  freeThresholdVnd: 500_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export const SHIPPING_V2: ShippingFeePolicy = {
  version: "ship-v2",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function calculateShippingFeeVnd(
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): number {
  if (facts.amountAfterDiscountVnd >= policy.freeThresholdVnd) {
    return 0;
  }
  return facts.zone === "city"
    ? policy.cityFeeVnd
    : policy.remoteFeeVnd;
}
```

**Why is this more than "putting 600,000 into a constant"?** A shared constant reduces literal duplication, but if four modules still implement **condition ordering, zones, discounts, and rounding rules** themselves, another policy change will still cause Shotgun Surgery. Consolidating **business decisions with the same reason-to-change** into one function/policy is the more important boundary.

Here `SHIPPING_V1` and `SHIPPING_V2` are immutable sample configurations by convention. TypeScript's `Readonly` does not deep-freeze at runtime; production code must control write access, validate inputs, and manage policy versions. Do not store **the active per-request policy** in a mutable module variable with a shared setter across requests.

### 10.2. Checkout estimation and confirmation share the policy

```ts
export type CheckoutQuote = Readonly<{
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

export type ConfirmedOrder = Readonly<{
  id: string;
  amountAfterDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
  shippingPolicyVersion: string;
}>;

export function quoteCheckout(
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): CheckoutQuote {
  const shippingFeeVnd = calculateShippingFeeVnd(facts, policy);
  return {
    amountAfterDiscountVnd: facts.amountAfterDiscountVnd,
    shippingFeeVnd,
    totalVnd: facts.amountAfterDiscountVnd + shippingFeeVnd,
  };
}

export function confirmOrder(
  id: string,
  facts: CheckoutFacts,
  policy: ShippingFeePolicy
): ConfirmedOrder {
  const quote = quoteCheckout(facts, policy);
  return {
    id,
    ...quote,
    shippingPolicyVersion: policy.version,
  };
}
```

In the example, `quoteCheckout` and `confirmOrder` use the same policy chosen by the caller/checkout boundary. In a real application, you must define **when the policy is locked in**: if the policy changes between estimation and confirmation, the two results can be valid yet different. The product needs clear rules on validity windows, versioning, optimistic checks, or requiring re-quoting. **Do not promise that sharing a function automatically guarantees every estimate equals the future confirmed charge.**

### 10.3. Receipt and support read the finalized fee, without recalculating

```ts
export function receiptShippingLine(order: ConfirmedOrder): string {
  return "Shipping fee: " + order.shippingFeeVnd + " VND";
}

export function supportShippingLine(order: ConfirmedOrder): string {
  return "Charged fee: " + order.shippingFeeVnd
    + " VND (policy " + order.shippingPolicyVersion + ")";
}

export function sumChargedShippingVnd(
  orders: readonly ConfirmedOrder[]
): number {
  return orders.reduce(
    (total, order) => total + order.shippingFeeVnd,
    0
  );
}
```

These three functions **do not need editing** when only the threshold for new orders changes. They read **confirmed and persisted facts**; they do not infer from the current policy. If the business asks to simulate "old orders under the new fee," that is a separate **simulation** use case, which should have a different name and explicitly pass the simulated policy.

### 10.4. Data-flow architecture after consolidating ownership

```mermaid
flowchart TD
    V["Explicitly selected ship-v1 / ship-v2 policy"] --> P["ShippingFeePolicy.calculate"]
    P --> Q["Checkout estimate"]
    P --> C["Confirm order"]
    C --> S["Save shippingFeeVnd + policyVersion"]
    S --> E["Receipt: display finalized fee"]
    S --> H["Support: explain finalized fee"]
    S --> R["Ops report: total collected fees"]
    V -. "do not recalculate old orders" .-> S
```

At the diagram level, multiple callers still exist, but **only one component is responsible for calculating new fees**. Display, storage, and aggregation are separated according to the data lifecycle.

## 11. Testing after centralizing the rule

### 11.1. Verifying the policy at boundary points

```ts
import { expect, it } from "vitest";
import {
  calculateShippingFeeVnd,
  SHIPPING_V1,
  SHIPPING_V2,
  quoteCheckout,
  confirmOrder,
  receiptShippingLine,
  supportShippingLine,
} from "./shipping";

it("v1 is free at exactly 500,000 VND", () => {
  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "city",
  }, SHIPPING_V1)).toBe(25_000);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 500_000, zone: "city",
  }, SHIPPING_V1)).toBe(0);
});

it("v2 keeps charging below 600,000 VND", () => {
  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 599_999, zone: "remote",
  }, SHIPPING_V2)).toBe(45_000);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 600_000, zone: "remote",
  }, SHIPPING_V2)).toBe(0);

  expect(calculateShippingFeeVnd({
    amountAfterDiscountVnd: 600_001, zone: "city",
  }, SHIPPING_V2)).toBe(0);
});

it("estimate and confirm with same facts/policy produce the same fee", () => {
  const facts = {
    amountAfterDiscountVnd: 550_000,
    zone: "remote" as const,
  };
  const estimate = quoteCheckout(facts, SHIPPING_V2);
  const confirmed = confirmOrder("ORD-NEW", facts, SHIPPING_V2);

  expect(estimate.shippingFeeVnd).toBe(45_000);
  expect(confirmed.shippingFeeVnd).toBe(estimate.shippingFeeVnd);
  expect(confirmed.totalVnd).toBe(595_000);
  expect(confirmed.shippingPolicyVersion).toBe("ship-v2");
});
```

These tests are written for the `shipping.ts` module after refactoring. Types/functions must be exported/imported appropriately when placed in a real project. **Do not put all similarly named functions from both before and after versions into the same file.**

### 11.2. Protecting the historical integrity of finalized fees

```ts
it("receipt and support do not recalculate fees of old orders", () => {
  const historical = confirmOrder("ORD-OLD", {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  }, SHIPPING_V1);

  expect(historical.shippingFeeVnd).toBe(0);
  expect(historical.shippingPolicyVersion).toBe("ship-v1");

  // Same facts under policy v2 produce a different fee.
  const current = confirmOrder("ORD-NEW", {
    amountAfterDiscountVnd: 550_000,
    zone: "remote",
  }, SHIPPING_V2);
  expect(current.shippingFeeVnd).toBe(45_000);

  expect(receiptShippingLine(historical))
    .toBe("Shipping fee: 0 VND");
  expect(supportShippingLine(historical))
    .toBe("Charged fee: 0 VND (policy ship-v1)");
});
```

The test intentionally uses **the same amount and zone** for old and new orders. It catches a bug where receipt/support accidentally calls the latest policy to recalculate.

### 11.3. Protecting change boundaries

If the product supports multiple merchants/regions with different policies, also test two **interleaved** requests where each policy is passed explicitly. The signature `calculateShippingFeeVnd(facts, policy)` accesses no mutable global state; hence each calculation depends only on its provided inputs. Still, TypeScript objects can be mutated through runtime aliases; production code needs controlled snapshots/configurations once a policy is locked.

If logic involves external I/O, integration tests are needed for policy selection, version persistence, transactions, and data synchronization. **Unit tests of pure functions do not by themselves prove whole-system consistency.**

## 12. Shotgun Surgery sometimes stems from structural coupling, not duplicate literals

A group of services might all write:

```ts
// Multiple consumers traverse the object graph to read the finalized delivery zone.
const zone = order.delivery.shippingPlan.destination.zone;
```

When the model changes `shippingPlan.destination` to `fulfillment.addressSnapshot`, every consumer has to update its access path. The root cause is **Message Chains / scattered structural knowledge**, and the maintenance symptom is **Shotgun Surgery**.

A possible fix is a meaningful domain API:

```ts
// If Order truly owns the delivery-destination snapshot:
const zone = order.deliveryZone();
```

Or a pure function in the Order module if the codebase uses records/DTOs. However, **do not add a getter for every single property** just to remove dots: `order.shippingCity()`, `shippingWard()`, `shippingPostalCode()`... can create **Middle Man**. Place **facts or behavior on the true owner**, rather than hiding a graph behind dozens of pass-throughs.

### It can also come from an enum handled in many places

```ts
// A state-transition permission policy is duplicated.
if (order.status === "paid" || order.status === "packed") {
  // Allow starting dispatch.
}
```

If the same invariant "which orders may be dispatched" appears in multiple command handlers, adding a `ready_for_dispatch` status forces edits in many places. The decision can be moved into the **domain owner** such as `order.canDispatch()` or a dedicated policy if it needs cross-aggregate information.

However, independent `switch` statements used for **different purposes** (translating status to UI labels, vendor API mapping, metrics tracking) should not automatically be merged into one shared mega-switch.

## 13. When not to consolidate — "duplicate code" without duplicate responsibility

### 13.1. Calculating a new fee differs from displaying an old fee

This is the easiest pair to confuse. A support function that "recalculates for convenience" looks like the policy, yet support should explain **the finalized price**, not simulate the new policy. Merging both into one function means a threshold change can retroactively alter old invoices.

### 13.2. Same formula in business logic, different contexts

```ts
// Suppose two domains have different contracts, even though they look identical.
function retailDiscountVnd(amount: number): number {
  return Math.floor(amount * 0.05);
}

function partnerRebateVnd(amount: number): number {
  return Math.floor(amount * 0.05);
}
```

Both functions use 5% today, yet **retail customers** and **partners** may change policies independently. Merging them due to syntactic similarity creates false coupling: changing partner rebates affects retail discounts. You need evidence of **the same reason to change**, not merely the same expression.

### 13.3. Many files change because of a public contract

Adding `shippingPolicyVersion` to order data may require changing the model, migration, serializer, API, tests, and documentation. This is a **legitimate cross-layer change** if each layer handles its own responsibility and does not independently decide the policy.

### 13.4. Boundary validation is not necessarily harmful duplication

The API boundary may validate external JSON, the domain constructor enforces invariants, and the database has constraints. Checks that all say "non-negative" sit at **different defense layers** serving different purposes. Do not delete a check layer just to reduce repetition if it protects a trust boundary or data integrity across other callers.

### 13.5. Intentional differences across versions

`ship-v1` and `ship-v2` may need to coexist to replay history or serve merchants that have not migrated yet. Do not replace every old literal with 600,000 VND. The issue is **multiple places choosing/calculating versions on their own** rather than using a versioned contract on the proper owner.

## 14. Choosing an owner without creating a "God Service"

A common mechanical fix is: "move every `if`, `enum`, and constant into `CommonRules`." This easily turns one code smell into **Large Class** or **Divergent Change**: every tax, shipping, membership, and payment rule forces the same class to change.

### Questions to find the owner

| Question | Guidance for defining boundaries |
| --- | --- |
| What decision does the rule serve? | Shipping price, eligibility, dispatch permission, format conversion...? |
| Who has authority to change the rule? | The team/domain managing the policy, not necessarily the calling controller. |
| Where are the required facts available? | Value object/aggregate/domain service or a policy with explicit inputs. |
| Does changing the rule require I/O? | If not, a pure function fits well; if yes, separate policy from orchestration. |
| Which consumers need a new calculation? | Inject/call the policy at the right scope instead of copying the formula. |
| Which consumers only need the result? | Receive an already-decided snapshot, event, read-model, or DTO. |
| Are there multiple versions/merchants? | Explicit versioned policy/strategy; avoid mutable global setters. |
| Does the chosen module have multiple reasons to change? | If yes, responsibilities may be piling into a large class. |

**Principle:** consolidate **knowledge that changes together**, not **every piece of code that looks alike**. Choose the module that owns the rule and provide other places with **sufficient outputs**.

### Frameworks are not always needed

If there is only one policy, a **well-named pure function** is often enough. When multiple variants actually share the same contract, strategy, DI, or a policy registry can be used. Do not build a plugin architecture, nested factories, and an interface per literal just because you spotted Shotgun Surgery.

## 15. Risks during refactoring and how to verify

| Proposed change | Risk | Test/mitigation |
| --- | --- | --- |
| Moving formula into a shared policy | Confusing pre-discount vs. post-discount amounts or rounding. | Boundary tests, characterization cases, unit verification. |
| Switching multiple callers to the policy | Missed sites still calculate locally; incomplete migration. | Search all decision sites, trace call paths, integration tests. |
| Removing fee recalculation in receipts | Legacy APIs lack the finalized fee field. | Verify persisted data/contracts; backfill history if needed. |
| Adding policy version | Version is not saved alongside the fee. | Test confirmation and persistence of both fee and version. |
| Reading new config per request | One request affects another via a mutable singleton. | Scope tests; per-request snapshot/injection. |
| Extracting policy from controller | Altering validation order, exceptions, or I/O. | Contract tests and side-effect review. |
| Introducing a new domain method | Entity must know many collaborators. | Review dependency direction and ownership. |
| Changing all callers in one big PR | Hard to verify each step and roll back. | Split migration, test in stages, inspect diffs. |

**The goal is not merely fewer files edited next time.** A successful change must preserve correct outcomes for the specified inputs and points in time while clarifying where decision authority lives.

## 16. Investigation and step-by-step refactoring workflow

```mermaid
flowchart TD
    A["A small request requires editing many places"] --> B["Write one clear change reason"]
    B --> C["List decision sites, read sites, write sites"]
    C --> D{"Do sites implement the same rule?"}
    D -- "No" --> E["Keep cross-layer changes if contract requires"]
    D -- "Yes" --> F["Separate new calculation from reading finalized data"]
    F --> G["Choose owner: suitable policy/domain/module"]
    G --> H["Write characterization and regression tests"]
    H --> I["Migrate callers one by one to the shared contract"]
    I --> J{"Preserved results, timing, and APIs?"}
    J -- "Not yet" --> K["Revisit boundaries/migration"]
    K --> F
    J -- "Yes" --> L["Remove duplicate logic, review diff, stop"]
    E --> L
```

**Concrete steps:**

1. **State the change in one sentence.** For example, "change the free-shipping threshold for new orders," not "clean up the whole shipping module."
2. **Find the decision points.** Search formulas, rule names, and equivalent conditions; record paths even without identical literals.
3. **Record read sites and write sites.** Which modules calculate, which only display, and where is the finalized price persisted?
4. **Classify each site's reason to change.** A UI formatter does not necessarily share logic with pricing.
5. **Choose the policy owner and represent inputs/outputs.** Is a version or effective date needed? Pass via explicit dependencies.
6. **Write tests that reproduce divergence.** Cover boundary points, multiple zones, old/new policies, historical orders, and error cases.
7. **Extract the pure part first.** Avoid changing email copy, database schemas, and retry behavior while moving the policy unless required.
8. **Migrate callers in groups.** Estimate/confirm call the policy; receipt/support read finalized data.
9. **Check contract impact.** Public APIs, event payloads, migrations, legacy data, versioning, and timing semantics.
10. **Review the diff and verify no decision sites were missed.** Passing tests in one module are not enough if other flows still compute locally.
11. **Re-measure the cost of change.** Next time the threshold changes, will the same formula still need updating in four places? Did a new God Service appear?
12. **Stop when sufficient.** Do not force policies with different reasons to change together just to achieve "zero repeated literals."

## 17. Common mistakes

**Replacing literals with a constant while leaving formulas scattered.** If tomorrow the policy becomes tiered by zone, every caller still has to change. Consolidate **the decision**, not just a number.

**Concluding Shotgun Surgery immediately upon seeing many edited files.** Contract updates, added tests, migrations, or adapter updates are legitimate multi-file changes.

**Merging because code looks alike rather than sharing a reason to change.** Two 5% discounts may belong to independent business lines. Coupling them creates new risk.

**Using the current policy to recalculate historical data.** Receipts and support may show a fee different from what was charged. Persist finalized snapshots/versions.

**Trying to move everything into `CommonUtils`.** A utility module without clear ownership mixes unrelated business rules, making reviews and changes harder.

**Letting the UI decide domain rules.** The UI may display an estimate; order confirmation must use the authoritative policy instead of duplicating expressions on the frontend and assuming both stay in sync.

**Using mutable global config per tenant.** Avoids one Shotgun Surgery while introducing *Global Data* and cross-request policy leakage.

**Moving everything into Order.** If Order must know campaigns, carriers, taxes, and all rate tables, *Large Class* or *Feature Envy* can emerge. Cross-object rules may belong in a separate policy.

**Changing behavior silently.** Switching from per-item to batch calculation, changing rounding, or shifting evaluation timing can introduce bugs even when the code looks "cleaner."

**Deleting repeated validation at trust boundaries.** Not every similar-looking check is redundant; layers guarding different inputs may need to stay.

**Relying solely on git co-change.** Two files edited together do not prove a single dispersed decision. Read the reason behind each changed line.

**Deleting legacy code without checking external consumers.** Public SDKs, running jobs, and historical data may require compatibility, versioning, and migration.

**Assuming one shared unit test replaces integration tests.** Policy unit tests matter, yet bugs can still hide in policy selection, fee persistence, or snapshot rendering.

## 18. Practice exercise: a scattered order-cancellation rule

Suppose a ticketing system allows **free cancellation** only when at least **24 hours** remain before the event starts. Currently three places decide this independently:

```ts
// customer-portal.ts
function canCancelInPortal(hoursBeforeStart: number): boolean {
  return hoursBeforeStart >= 24;
}

// support-console.ts
function canCancelInSupport(hoursBeforeStart: number): boolean {
  return hoursBeforeStart >= 24;
}

// refund-worker.ts
function refundPercent(hoursBeforeStart: number): number {
  return hoursBeforeStart >= 24 ? 100 : 0;
}
```

Product now proposes raising the **free-cancellation threshold to 48 hours** for **newly purchased** tickets. Previously purchased tickets keep the terms accepted at purchase time. In this example, `hoursBeforeStart` is a non-negative number of hours already computed at **the moment the system confirms the cancellation request**, not an arbitrary timestamp string. The example simplifies the policy to 100% or 0% refund; a real system may have exceptions, flat fees, or consumer-protection conditions.

### Questions

1. What is the **single change reason** scattered across three places? Which functions are independently deciding the same rule?
2. If only the portal is updated to 48 hours while support and the refund worker remain at 24 hours, what happens for a new ticket with `hoursBeforeStart = 36`?
3. Why must you **not** replace every literal `24` with `48` across the whole system if old tickets remain valid under prior terms?
4. Propose how to represent the policy by version / accepted ticket terms.
5. Which places should **evaluate eligibility**, and which should only **display the result**?
6. Write tests for boundaries `23.99`, `24`, `47.99`, `48` across both policies. Should floating-point precision / time granularity be considered?
7. If the refund worker must record a refund transaction and the portal only renders a cancel button, should worker I/O be put into the same policy?
8. Is a PR that updates policy, persistence, API, UI, and tests at once automatically Shotgun Surgery?

### Suggested solution: one policy, two versions

```ts
type CancellationTerms = Readonly<{
  version: "terms-v1" | "terms-v2";
  freeCancellationHours: number;
}>;

const TERMS_V1: CancellationTerms = {
  version: "terms-v1",
  freeCancellationHours: 24,
};

const TERMS_V2: CancellationTerms = {
  version: "terms-v2",
  freeCancellationHours: 48,
};

function canCancelForFree(
  hoursBeforeStart: number,
  terms: CancellationTerms
): boolean {
  return hoursBeforeStart >= terms.freeCancellationHours;
}
```

**Responsibilities:**

- At purchase time, the system **locks and persists the accepted terms/version** attached to the ticket.
- The portal can use the policy to **estimate cancellation eligibility** under the terms of the ticket being viewed.
- Backend cancellation confirmation **re-evaluates** the policy using authoritative timestamps and data, never trusting UI results.
- The refund worker receives the **confirmed decision/refund percentage** or checks the terms through a consistent contract; it manages refund I/O, retries, and idempotency without hardcoding thresholds.
- The UI presents the result and does not own eligibility rules.

### Tests for both versions and boundary points

```ts
import { expect, it } from "vitest";

it("terms-v1 keeps the 24-hour cutoff for purchased tickets", () => {
  expect(canCancelForFree(23.99, TERMS_V1)).toBe(false);
  expect(canCancelForFree(24, TERMS_V1)).toBe(true);
  expect(canCancelForFree(36, TERMS_V1)).toBe(true);
});

it("terms-v2 requires a full 48 hours for new tickets", () => {
  expect(canCancelForFree(36, TERMS_V2)).toBe(false);
  expect(canCancelForFree(47.99, TERMS_V2)).toBe(false);
  expect(canCancelForFree(48, TERMS_V2)).toBe(true);
});
```

In the example, `hoursBeforeStart` is supplied directly as a number of hours, so the tests can use 23.99 and 47.99. In production, **calculate from authoritative timestamps, specify timezones, and use integer precision (such as milliseconds)** to avoid hour-rounding bugs or unsynchronized clocks. Also test **exact threshold**, a few milliseconds before/after the threshold, and concurrent execution if the product requires it.

### Why consolidating only a predicate is not enough

A shared `canCancelForFree` function removes threshold literals from three modules, yet if the refund worker still **decides the refund amount itself**, another piece of business knowledge remains scattered. Make **the policy output** explicit (eligible, refund percentage/terms, reason) as well as the boundary where **the transaction is executed**, instead of merely reducing occurrences of `24`.

## 19. Self-check: is it truly Shotgun Surgery?

Classify the following four scenarios:

| Scenario | Suggested assessment | Reason |
| --- | --- | --- |
| Changing the rule for dispatchable orders requires editing the same condition in five command handlers. | **Strong candidate** | The same invariant/decision appears to be scattered. |
| Adding a meaningful new field to domain, DB migration, DTO, OpenAPI, and two clients. | **Insufficient to conclude** | This may be a legitimate cross-layer contract change. |
| Two independent customer segments both have a 10% discount and separate roadmaps. | **Uncertain** | Same formula, yet likely different reasons to change. |
| Renaming an internal property forces edits across dozens of services traversing deep object relationships. | **Strong candidate** | Message Chains disperse structural knowledge. |

A good verdict must go further and answer: **which shared owner do the changing points belong to, and does consolidating the logic reduce coupling while preserving distinct contracts?**

## 20. Checklist when reviewing a dispersed change

1. **Has a single change reason been stated clearly in one sentence?** If a PR contains multiple reasons, do not force them into one smell.
2. **How many places independently decide the same rule?** Separate places that calculate from places that only display or transform data.
3. **Do the expressions truly share semantics?** Are units, inputs, evaluation times, versions, exceptions, and owners the same?
4. **Does change history show repeated edits to the same formula?** Did you inspect diffs rather than co-change alone?
5. **Have there been missed updates or cross-flow discrepancies?** Those are valuable maintenance evidence.
6. **Are there tests at boundary points and across versions?** Could a threshold change easily be missed by tests far from the cutoff?
7. **Where does the rule belong?** Domain policy, aggregate, value object, service, or integration boundary?
8. **Are there modules that only need finalized results?** Are receipts, historical reports, and support recalculating erroneously?
9. **Is the policy passed/selected explicitly?** Is there a risk of mutable global config or tenant leakage?
10. **Have callers been migrated as planned?** Are any decision sites still computing the formula locally?
11. **Are all rules being dumped into `CommonUtils`/a God Service?** Has Divergent Change appeared in the new location?
12. **Are public APIs, schemas, or migrations affected?** Are contract tests and a transition plan in place?
13. **Are side effects and errors controlled?** Calculating money is distinct from recording a transaction or sending notifications.
14. **Do similar-looking snippets truly share a reason to change?** Do not merge retail discounts with partner rebates just because both are 5%.
15. **After refactoring, where must the next rule change be edited?** Have dispersed decisions been reduced without increasing overall coupling?
16. **Is there a stopping criterion?** One policy with clear ownership, explicit tests, and consumers using proper contracts may already be enough.

**Conclusion:** **Shotgun Surgery** is not defined by the number of files in a PR, but by **a single reason to change having to be re-implemented across multiple places lacking clear ownership boundaries**. To identify it accurately, trace change history, map decision sites, verify semantics and effective times, and test cases prone to going out of sync. When refactoring, **consolidate rules that truly change together**, while keeping a clear boundary between **calculating a new result** and **reading finalized data**; do not force independent contracts into a God Service. The goal is for business changes to happen **at the single responsible owner**, while callers simply use the appropriate result or contract.

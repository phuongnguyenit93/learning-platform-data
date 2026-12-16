# Distinguishing Centralized Decision Tables from Scattered Rules

In a commerce system, the order preview screen, the checkout step, and a customer support tool might all contain `if/else` branches to determine shipping fees. Initially, all three places apply the same policy. A few months later, the free-shipping threshold for VIP customers is updated at checkout but not on the preview screen. The two paths now output different amounts for the exact same order.

This is a common symptom of **Repeated Conditionals**: the same decision may be **encoded and maintained in multiple places**. However, the solution is not necessarily dumping every `if` into one giant function. You need to determine whether the branches represent **one business rule with a single source of truth** or **independent decisions** that merely happen to look similar.

This lesson belongs to the **Repeated Conditionals** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains how to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, using context, tests, and metrics to verify maintenance risks and then pick sensible refactorings rather than making mechanical edits. The topic here is distinguishing:

> **Centralized decision table:** a rule set placed at an explicit owner, with consistent priority order, coverage, versioning, and tests.
>
> **Scattered rules:** the same decision repeated across callers, controllers, services, or configs; each site can drift when policies change.

The goal is to ensure **each decision is maintained in the right place**, callers receive the same outcome when the contract requires it, and valid business differences remain clear.

## 1. What Are Repeated Conditionals?

A single conditional is not a code smell. `if`, `switch`, guard clauses, and pattern matching are normal constructs. What warrants investigation is **the same decision knowledge** appearing repeatedly and needing manual synchronization.

Example:

~~~ts
// At checkout:
if (customer.tier === "vip" && subtotalCents >= 5_000) {
  shippingFeeCents = 0;
}

// In preview, copied from an older policy version:
if (customer.tier === "vip" && subtotalCents >= 7_500) {
  shippingFeeCents = 0;
}
~~~

Both express the same idea—"VIP customers meeting the threshold get free shipping"—yet the two thresholds do not match. If current policy specifies a 5,000-cent threshold, preview has a bug. If the two flows intentionally calculate under **two different policy effective times**, the difference can be completely valid; you must know the version, applicability scope, and decision owner.

### 1.1. When Repeated Conditionals Create Risk

- **Duplicate Code:** the same rule is expressed via identical or near-identical expressions.
- **Shotgun Surgery:** changing one policy requires editing multiple files, making it easy to miss a caller.
- **Long Method / Large Class:** one flow packs many decisions about pricing, inventory, shipping, permissions, and errors.
- **Feature Envy:** an external service reads many attributes of another object to decide on behalf of the rule's owner.
- **Conditional complexity:** many branches and flags make edge cases or application order hard to determine.

The strongest signal is not "**there are many `if`s**" but "**a policy change forces remembering to edit `if`s in multiple places**".

### 1.2. Cases You Should Not Merge Immediately

| Situation | Looks similar | Reason it may need to stay separate |
| --- | --- | --- |
| Permission check in API vs. enabling a button hint in UI | Both inspect role and status | UI only supports UX; server must enforce authoritative permissions |
| Current shipping fee vs. legacy invoice fee | Same discount formula/branches | Historical invoices use a locked snapshot or policy version |
| Two campaigns both giving 10% off | Same constant and multiplication | Owners, timelines, and reasons to change can differ |
| Validation at HTTP boundary vs. domain invariant | Both check positive quantity | One checks input format; the other protects domain state |
| Shipping rules at checkout vs. preview | Same decision and same current policy | This is usually a candidate for **sharing one source of truth** |

**Rules with identical syntax do not necessarily share the same meaning; rules with the same meaning may differ in syntax.** Always compare policy, inputs, outputs, and reasons to change.

## 2. What Is a Centralized Decision Table?

A **decision table** presents the relationship between **input conditions** and **actions or outcomes**. Each row usually describes one set of cases. For multi-dimensional policies, a table can be easier to audit than branches copied across multiple services.

Illustrative shipping policy example:

- **International** delivery: flat fee by delivery method, no free shipping by customer tier.
- **Domestic express** delivery: flat fee 1,800 cents.
- **Domestic standard** delivery: VIP customers get free shipping from 5,000 cents; regular customers from 7,500 cents.
- Domestic standard orders below threshold: 500 cents fee.

| Order | Destination | Delivery | Tier | Minimum subtotal (cents) | Fee (cents) |
| --- | --- | --- | --- | ---: | ---: |
| 1 | International | Express | Any | 0 | 4,500 |
| 2 | International | Standard | Any | 0 | 2,500 |
| 3 | Domestic | Express | Any | 0 | 1,800 |
| 4 | Domestic | Standard | VIP | 5,000 | 0 |
| 5 | Domestic | Standard | Regular | 7,500 | 0 |
| 6 | Domestic | Standard | Any | 0 | 500 |

**Evaluation semantics:** scan top-to-bottom and take the **first matching row**. Row 6 is an intentional default for domestic standard delivery, not a fallback for invalid data. When a VIP customer has a 10,000-cent subtotal, both row 4 and row 6 match; **row 4 wins because it comes first**.

### 2.1. Components of a Proper Decision Table

| Component | Role | Questions to answer |
| --- | --- | --- |
| **Conditions** | Define the input domain: destination, delivery, tier, threshold | What are the valid values and measurement units? |
| **Outcomes/actions** | Fee, operation permission, status, or selected policy | Are there side effects or is it a pure calculation? |
| **Priority** | Resolves when multiple rows match | Is priority business intent or an accident of code order? |
| **Coverage** | Every valid input is handled or throws a clear error | Are there unmatched cases creating dangerous defaults? |
| **Version/effective time** | Distinguishes current policy from locked historical policy | Will editing the policy alter historical transactions? |
| **Ownership source** | Authoritative point for changing the decision | Who approves and tests the change? |
| **Traceability** | Ability to tell which row decided the outcome | When a bug occurs, is it easy to find the exact rule? |

A table does not need to live in a database or a complex rule engine. For small policies, a `const` table in one module and a pure decision function suffice. What matters is **a single owner** and **a clear contract**, not the storage format.

### 2.2. A Decision Table Is Not Automatically Better Than `if/else`

If a rule is simply `isExpired = now >= expiresAt`, a well-named pure function can be easier to maintain than creating a one-row table. If complex processing depends on sequential I/O, transactions, or state machines, a state-machine model or application workflow can fit better than a condition table.

Decision tables shine especially when **multiple input dimensions form combinations that need auditing**, cases can be clearly enumerated or grouped, and a policy set must stay synchronized across callers.

## 3. Diagnosis: One Decision or Multiple Independent Decisions?

Before extracting shared conditionals, build a **decision map**.

| Question | Evidence to find | What if the answers differ? |
| --- | --- | --- |
| Do two callers decide **the same thing**? | Business name, policy docs, product expectations | Do not merge solely due to similar expressions |
| Do they use **the same input domain**? | Customer tier, region, timestamp, unit, normalized data | Need an adapter or separate contracts |
| Do outputs have **the same meaning**? | Display fee, finalized fee, action permission, hint message | May share core decision while differing in orchestration |
| Same **policy version**? | Policy version, effective time, feature flag | May need snapshots or versioned policies |
| Same **owner**? | Business team, architecture, approved requirements | Sharing may create wrong coupling |
| When the rule changes, **must both change together**? | Co-change PRs, drift bugs, specifications | If not, keep separate policies |
| Different **side effects**? | Audit, email, DB, payment, errors | Share the pure decision; keep side effects in the right caller |

Key principle:

> **Two expressions returning the same value today do not necessarily share the same reason to change tomorrow.**

For instance, `isAdmin` for rendering a UI button and `isAdmin` for real authorization may use **the same authenticated permission data**, yet hiding a UI button must not become the security mechanism. A decision table may compute *action capability*, while the backend must still enforce authorization at the right time on authoritative data.

## 4. Before-Refactoring Example: Checkout and Preview Keep Disconnected Rules

Assume the team confirms **current shipping policy v3** matches the table in Section 2. The system uses a single currency represented in cents; subtotals are non-negative integers within JavaScript's safe integer range.

The two flows previously had separate logic:

~~~ts
// shipping-before.ts
export type Destination = "domestic" | "international";
export type Delivery = "standard" | "express";
export type CustomerTier = "regular" | "vip";

export type ShippingInput = Readonly<{
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier;
  subtotalCents: number;
}>;

export function checkoutShippingFee(
  input: ShippingInput
): number {
  if (input.destination === "international") {
    return input.delivery === "express" ? 4_500 : 2_500;
  }
  if (input.delivery === "express") return 1_800;

  if (
    (input.tier === "vip" && input.subtotalCents >= 5_000) ||
    (input.tier === "regular" && input.subtotalCents >= 7_500)
  ) {
    return 0;
  }
  return 500;
}

export function previewShippingFee(
  input: ShippingInput
): number {
  if (input.destination === "international") {
    return input.delivery === "express" ? 4_500 : 2_500;
  }
  if (input.delivery === "express") return 1_800;

  // Legacy code forgot to update the VIP threshold after policy change.
  if (input.subtotalCents >= 7_500) return 0;
  return 500;
}
~~~

For the case:

~~~ts
const example: ShippingInput = {
  destination: "domestic",
  delivery: "standard",
  tier: "vip",
  subtotalCents: 6_000,
};

checkoutShippingFee(example); // 0 cents — per policy v3.
previewShippingFee(example);  // 500 cents — drifted from policy v3.
~~~

This is not merely two similar code blocks; these are **two sites owning the same business knowledge that have drifted**. Keeping two independent implementations means every policy adjustment requires remembering to update both and running separate tests.

### 4.1. Do Not Call "Fixing Preview" Pure Refactoring

In the example, `previewShippingFee` previously genuinely returned 500 cents for a VIP with a 6,000-cent subtotal. Changing that value to 0 is an **observable behavior change**, even though it fixes a bug.

Transparent workflow:

1. Use **characterization tests** to record the current difference.
2. Check confirmed requirements: policy v3 gives VIPs free shipping from 5,000 cents.
3. Write a **business expectation** test and fix preview to match v3; review it as a bug fix.
4. Then migrate both callers to **one decision source** in a structural change protected by tests.

Do not bundle bug fixes and API migrations in a way that obscures traceability. In a real project, use consecutive commits/PRs or clearly delineate the behavior change from the refactoring.

### 4.2. What Might Be Hidden in Those Branches?

In real code, also check:

- Is `subtotalCents` the total **before** or **after** discounts, before or after tax?
- Is `domestic` determined by shipping address, warehouse, or billing address?
- Is `tier` the customer's current tier or a snapshot at order placement?
- Does express shipping ever become free during specific promotions?
- Are there remote-area or heavy-order surcharges?
- Is there an older policy for already-finalized orders?

If those dimensions affect the decision, the v3 table must be extended **intentionally**. Never fill in a default rule for an unverified case.

## 5. Refactoring: Decision Table with Explicit Order, Names, and Version

The example below creates a `decideShipping` function with no I/O, taking validated input and returning **the fee, matching rule ID, and policy version**. The table is internal to the module; callers cannot mutate table entries during calculation.

~~~ts
// shipping-policy.ts
export type Destination = "domestic" | "international";
export type Delivery = "standard" | "express";
export type CustomerTier = "regular" | "vip";

export type ShippingInput = Readonly<{
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier;
  subtotalCents: number;
}>;

export type ShippingDecision = Readonly<{
  feeCents: number;
  ruleId: string;
  policyVersion: string;
}>;

type ShippingRule = Readonly<{
  id: string;
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier | "any";
  minSubtotalCents: number;
  feeCents: number;
}>;

const POLICY_VERSION = "shipping-v3";

// Row order is part of the policy:
// specific cases precede default rows.
const RULES: readonly ShippingRule[] = [
  {
    id: "international-express",
    destination: "international",
    delivery: "express",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 4_500,
  },
  {
    id: "international-standard",
    destination: "international",
    delivery: "standard",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 2_500,
  },
  {
    id: "domestic-express",
    destination: "domestic",
    delivery: "express",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 1_800,
  },
  {
    id: "domestic-standard-vip-free",
    destination: "domestic",
    delivery: "standard",
    tier: "vip",
    minSubtotalCents: 5_000,
    feeCents: 0,
  },
  {
    id: "domestic-standard-regular-free",
    destination: "domestic",
    delivery: "standard",
    tier: "regular",
    minSubtotalCents: 7_500,
    feeCents: 0,
  },
  {
    id: "domestic-standard-base",
    destination: "domestic",
    delivery: "standard",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 500,
  },
];

export function decideShipping(
  input: ShippingInput
): ShippingDecision {
  // TypeScript does not replace runtime/HTTP validation.
  if (
    input.destination !== "domestic" &&
    input.destination !== "international"
  ) {
    throw new Error("Unsupported destination");
  }
  if (
    input.delivery !== "standard" &&
    input.delivery !== "express"
  ) {
    throw new Error("Unsupported delivery method");
  }
  if (input.tier !== "regular" && input.tier !== "vip") {
    throw new Error("Unsupported customer tier");
  }
  if (
    !Number.isSafeInteger(input.subtotalCents) ||
    input.subtotalCents < 0
  ) {
    throw new Error("Invalid subtotal in cents");
  }

  // Policy: first matching row wins.
  const matched = RULES.find((rule) =>
    rule.destination === input.destination &&
    rule.delivery === input.delivery &&
    (rule.tier === "any" || rule.tier === input.tier) &&
    input.subtotalCents >= rule.minSubtotalCents
  );

  if (!matched) {
    // Do not silently use an unapproved default fee.
    throw new Error("Shipping policy does not cover input");
  }
  return {
    feeCents: matched.feeCents,
    ruleId: matched.id,
    policyVersion: POLICY_VERSION,
  };
}
~~~

### 5.1. Distinct Benefits Over Two Independent `if` Blocks

- **Single owner:** checkout and preview do not maintain separate thresholds.
- **Auditable and reviewable:** the table displays all cases within policy scope.
- **Declared ordering:** avoids hiding precedence inside scattered conditionals.
- **Traceable:** `ruleId` explains why the fee is 0 or 1,800 cents.
- **Versioned:** `policyVersion` identifies which rules produced a quote.
- **Fails on uncovered inputs:** new inputs are not silently assigned an arbitrary fee.

This table fits because **every branch returns a fee value and performs no I/O**. If outcomes need to call a carrier service, fetch exchange rates, save transactions, or emit events, separate **pure decision-making** from **side-effect execution**. Do not put arbitrary network callbacks into every row just to turn the table into a generic "engine".

### 5.2. A Technical Limitation to Remember

`readonly ShippingRule[]` in TypeScript mainly prevents mutating the array **through references typed as readonly at compile time**. It does not guarantee absolute runtime immutability. In the example, `RULES` is an unexported module constant and the function only reads it. If policies are loaded from files/DB or have runtime update APIs, add **validation, write encapsulation, snapshots, and versioning** before sharing across requests.

Keeping the data table immutable within the module also prevents one request from accidentally altering rules for another. If policies change dynamically, define **when a snapshot transitions from v3 to v4** and how consistency is preserved within a transaction.

## 6. Connecting Callers to the Centralized Decision

Each caller still owns its own task, yet no longer rewrites **the fee-decision conditionals**.

~~~ts
// shipping-entry.ts
import {
  decideShipping,
  type ShippingInput,
  type ShippingDecision,
} from "./shipping-policy";

// Checkout uses the same policy to calculate the actual total fee.
export function checkoutShippingFee(
  input: ShippingInput
): number {
  return decideShipping(input).feeCents;
}

// Preview uses the same policy; may need to display the reason.
export function previewShippingDecision(
  input: ShippingInput
): ShippingDecision {
  return decideShipping(input);
}
~~~

If a legacy preview API returns `number`, you can **keep that signature** with an adapter calling `decideShipping(input).feeCents` while migrating consumers. Do not change return types or turn synchronous into asynchronous just to centralize conditionals.

Likewise, the checkout API **must make an authoritative decision** using verified data; never trust a fee submitted by the frontend merely because the frontend calls the same table.

### 6.1. Before and After Flow

~~~mermaid
flowchart TD
    subgraph Before["Before: scattered rules"]
      A["Checkout"] --> A1["if/else shipping fee A"]
      B["Preview"] --> B1["if/else shipping fee B"]
      C["Support tool"] --> C1["if/else shipping fee C"]
    end
    subgraph After["After: single decision source"]
      D["Checkout"] --> P["Shipping Policy v3 / Decision Table"]
      E["Preview"] --> P
      F["Support tool"] --> P
      P --> O["ShippingDecision<br/>fee, ruleId, version"]
    end
~~~

The after flow lets all callers **share one rule** when they genuinely share the contract. Display, order persistence, auditing, permission checks, or notifications remain in the appropriate caller. The goal is reducing **decision sites**, not creating a class that does everything.

## 7. Testing a Decision Table: Beyond Checking One Case

A decision table excels at turning confirmed rows into **structured tests**. The test suite should check **thresholds, precedence order, coverage, invalid cases, and cross-caller consistency**.

### 7.1. Testing Independent Cases from the Business Specification

Vitest example for `shipping-policy.ts`:

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import {
  decideShipping,
  type ShippingInput,
} from "./shipping-policy";

const scenarios: Array<{
  name: string;
  input: ShippingInput;
  feeCents: number;
  ruleId: string;
}> = [
  {
    name: "domestic standard VIP below threshold",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 4_999,
    },
    feeCents: 500,
    ruleId: "domestic-standard-base",
  },
  {
    name: "domestic standard VIP at threshold",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 5_000,
    },
    feeCents: 0,
    ruleId: "domestic-standard-vip-free",
  },
  {
    name: "regular customer below threshold",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "regular",
      subtotalCents: 7_499,
    },
    feeCents: 500,
    ruleId: "domestic-standard-base",
  },
  {
    name: "regular customer at threshold",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "regular",
      subtotalCents: 7_500,
    },
    feeCents: 0,
    ruleId: "domestic-standard-regular-free",
  },
  {
    name: "VIP express is not free",
    input: {
      destination: "domestic",
      delivery: "express",
      tier: "vip",
      subtotalCents: 20_000,
    },
    feeCents: 1_800,
    ruleId: "domestic-express",
  },
  {
    name: "international standard still charges fee",
    input: {
      destination: "international",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 20_000,
    },
    feeCents: 2_500,
    ruleId: "international-standard",
  },
  {
    name: "international express",
    input: {
      destination: "international",
      delivery: "express",
      tier: "regular",
      subtotalCents: 0,
    },
    feeCents: 4_500,
    ruleId: "international-express",
  },
];

describe("Shipping Policy v3", () => {
  for (const row of scenarios) {
    it(row.name, () => {
      const result = decideShipping(row.input);
      expect(result.feeCents).toBe(row.feeCents);
      expect(result.ruleId).toBe(row.ruleId);
      expect(result.policyVersion).toBe("shipping-v3");
    });
  }

  it("rejects invalid subtotal", () => {
    expect(() => decideShipping({
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: -1,
    })).toThrow("Invalid subtotal in cents");

    expect(() => decideShipping({
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: Number.NaN,
    })).toThrow("Invalid subtotal in cents");
  });
});
~~~

This test verifies **the deciding rule ID**, not just the fee amount. With a priority change that keeps the fee at 0 yet matches a different row, asserting `ruleId` flags the semantic or explanation-source shift for review.

### 7.2. Coverage Testing Across the Cartesian Product of Valid Dimensions

If the sets of `destination`, `delivery`, and `tier` are finite, you can test every combination with representative points around thresholds:

~~~ts
import { expect, it } from "vitest";
import { decideShipping } from "./shipping-policy";

it("every valid combination has a policy row", () => {
  const destinations = ["domestic", "international"] as const;
  const deliveries = ["standard", "express"] as const;
  const tiers = ["regular", "vip"] as const;
  const subtotals = [0, 4_999, 5_000, 7_499, 7_500, 20_000];

  for (const destination of destinations) {
    for (const delivery of deliveries) {
      for (const tier of tiers) {
        for (const subtotalCents of subtotals) {
          const result = decideShipping({
            destination, delivery, tier, subtotalCents,
          });
          expect(Number.isSafeInteger(result.feeCents)).toBe(true);
          expect(result.feeCents).toBeGreaterThanOrEqual(0);
          expect(result.ruleId.length).toBeGreaterThan(0);
        }
      }
    }
  }
});
~~~

This coverage suite checks **2 × 2 × 2 × 6 = 48** representative combinations. It catches missing rows or unexpected exceptions within the chosen domain, **without proving every case's fee is business-correct**. Keep tests with independent expectations as in Section 7.1, especially boundary threshold cases.

### 7.3. Testing Callers Share the Same Decision

~~~ts
import { describe, expect, it } from "vitest";
import { decideShipping } from "./shipping-policy";
import {
  checkoutShippingFee,
  previewShippingDecision,
} from "./shipping-entry";

describe("checkout and preview share Shipping Policy v3", () => {
  it("produces the same result for VIP at 6,000 cents", () => {
    const input = {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 6_000,
    } as const;

    const expected = decideShipping(input);
    expect(expected.feeCents).toBe(0);
    expect(checkoutShippingFee(input)).toBe(expected.feeCents);
    expect(previewShippingDecision(input)).toEqual(expected);
  });
});
~~~

This is an **adapter/caller consistency test**. If both call the same function that has a wrong formula, this test can still pass; therefore, combine it with **independent business tests**, contract tests, and policy reviews. Do not use "both paths return the same value" as sole proof that both are right.

## 8. Design Bugs Inside the Decision Table Itself

A decision table does not automatically eliminate code smells. It can create a centralized place that is **very hard to understand** if discipline around conditions, priorities, and versions is lacking.

### 8.1. Overlapping Rows Without Explicit Priority

Example:

~~~text
Row A: domestic + standard + VIP + subtotal >= 5000 → fee 0
Row B: domestic + standard + any + subtotal >= 0    → fee 500
~~~

At 6,000 cents, **both A and B match**. If an engine scans bottom-up or uses an unordered structure, results can change. In Section 5's example, top-to-bottom order is explicitly specified, so A beats B.

Explicitly decide on one model:

- **First match wins:** order/priority is part of the contract and must be tested.
- **Disjoint rows:** the system rejects or errors when two rows match simultaneously.
- **Multiple rules apply:** a result-combination algorithm (e.g., sum surcharges, pick maximum) is explicitly defined.

**Never accidentally mix all three models.** When a table is loaded from a DB, query order without an `ORDER BY` must not be treated as stable priority.

### 8.2. Overly Broad Fallback Hiding Business Gaps

~~~ts
// Anti-pattern: returning free shipping for any unrecognized case.
return { feeCents: 0, ruleId: "default" };
~~~

When a `remote-island` destination is added and someone forgets to update the table, this fallback can give free shipping unintentionally. Depending on the domain, fallback should be **a specific approved row** or a handleable error. The example module throws when no row matches.

### 8.3. Dead Rows Shadowed by Earlier Rows

If the row `domestic + standard + any + min=0` precedes the free VIP row, every domestic standard order matches the default row and **the VIP row is never selected**. This is a form of **unreachable rule** even though the table file looks complete.

Solution: test at thresholds and verify `ruleId`, check priority/coverage when adding rows, and review rows sharing general conditions. You can write a static validator for the table if the structure grows large enough.

### 8.4. Too Many Rows from Cross-Multiplying Independent Dimensions

If there are 10 customer tiers, 12 regions, 4 delivery methods, and 6 order statuses, a flat table of all combinations can explode. In that case:

- Separate **truly independent decisions** (e.g., zone calculation, discount eligibility, surcharge calculation);
- Use rules with clearly grouped conditions meaning "any";
- Use policy objects/strategies with business names for variants with distinct behavior;
- Define processing steps and intermediate data rather than stuffing every condition into one table.

Do not build a **God Table** holding authorization, taxes, shipping, refunds, and email just because all involve conditions. That can be **Large Class/Speculative Generality** in data form.

### 8.5. Data Rules vs. Side-Effect Rules

The example decision table returns **pure values**. If each row instead contains a callback writing to the DB, sending mail, or deducting inventory, match order and retries become transactional concerns. You must then separate where **decisions are made** from where **actions are executed**, along with error and idempotency contracts. A rule engine does not automatically solve transactions or security.

## 9. Versioning, Timing, and Policy Consistency

A table can be the source of truth for **current quotes**, yet must not automatically be reused to recalculate amounts for all **historical transactions**.

### 9.1. Current Decision vs. Locked Snapshot

| Situation | Authoritative data | How to handle |
| --- | --- | --- |
| Previewing fee for an unconfirmed order | Current policy selected for the request | Compute fresh from table and record `policyVersion` |
| Checkout about to confirm | Policy selected per contract at finalization | May need recalculation and verification against displayed price |
| Issued order | Recorded fee and policy version | Display snapshot; do not recalculate with current table |
| Policy change v3 → v4 | Approved decision, effective timestamp | Apply only under agreed migration/time rules |
| Auditing an old invoice | Locked input snapshot, version, and result | Reproduce when data suffices; do not arbitrarily overwrite |

A change from VIP 5,000 to 4,000 cents may be valid for **new** orders, yet must not change historical totals on issued invoices. This is not a reason to revert to scattered `if/else` statements; you may need **versioned tables** or appropriately persisted snapshot value objects.

### 9.2. Tenant- or Campaign-Dependent Policies

If each tenant has its own threshold, do not mutate a global `currentThreshold` variable per tenant request. Instead, the application boundary resolves **the verified tenant policy snapshot** and passes it to the appropriate decision maker.

In that case, you can have:

- One **shared contract for rule shape** and one evaluation algorithm;
- Multiple **versioned rule sets** per tenant/campaign;
- Shared tests for engine correctness and specification tests for each rule set.

Sharing how rules are *evaluated* does not mean sharing the same *policy data*. Do not put every tenant's thresholds into a single easily overwritten global constant.

### 9.3. A DB Table Is Not a Source of Truth If Callers Still Override It

A centralized database table solves nothing if checkout has `if (vip) overrideFee = 0`, preview still calculates a different fee on its own, and the refund worker uses a separate JSON file. You must locate **every decision point** and determine which exceptions are genuinely separate contracts.

What should be centralized is **policy ownership**. A database is merely one way to store policy; every consumer must use the right version and avoid reinterpreting conditions independently.

## 10. Step-by-Step Transition from Scattered Conditionals to a Decision Source

~~~mermaid
flowchart TD
    A["See similar if/switch across multiple places"] --> B["Map callers, policies, and reasons to change"]
    B --> C{"Truly the same decision and version?"}
    C -- "No" --> D["Keep policies independent; optionally share pure math"]
    C -- "Yes" --> E["Write boundary-case table and characterization tests"]
    E --> F{"Does current behavior diverge from requirements?"}
    F -- "Yes" --> G["Confirm policy and fix bug intentionally"]
    F -- "No" --> H["Preserve current contract"]
    G --> I["Place pure decision in a single owner"]
    H --> I
    I --> J["Declare priority, coverage, and version"]
    J --> K["Migrate callers via adapters if needed"]
    K --> L["Test business rules, callers, API, and unmatched cases"]
    L --> M{"Fewer edit sites without wrong coupling?"}
    M -- "Yes" --> N["Accept and monitor changes"]
    M -- "No" --> O["Adjust boundaries / revert"]
~~~

**Step 1 — Inventory related conditionals.** Read fee calculation sites, free-shipping conditions, configs, SQL, frontend, and batch jobs. Record owner, version, inputs, outputs, side effects, and consumers. Do not assume from a few similar lines that all share one rule.

**Step 2 — Identify the authoritative policy.** Check requirement docs, business decisions, PR history, and approved tests. If callers currently give different results, clarify which case is correct first.

**Step 3 — Draft the decision table on paper.** List dimensions and rows with conditions, outcomes, priority, fallback, and invalid cases. Do not rush to write an engine.

**Step 4 — Build a test safety net.** Capture legacy behavior, and add expected tests from independent policy. For numeric thresholds, test **just below, at, and above the threshold**; for overlapping rules, explicitly test the winning row.

**Step 5 — Separate decision from effect.** Put the pure decision logic in a business-named module; let callers continue owning order persistence, auditing, display, and error handling per their contracts.

**Step 6 — Migrate callers incrementally.** Adapters can preserve legacy APIs. Do not change all public signatures or turn sync into async during a conditional cleanup without a compatibility plan.

**Step 7 — Evaluate by cost of change.** How many decision-owning places must be edited for a threshold change? Did you introduce an overly generic `RuleEngineManager` or a slew of new flags? Do tests clearly show why a row matched?

## 11. Choosing Between Decision Table, Pure Function, and Polymorphism

| Structure | When appropriate | Risk if overused |
| --- | --- | --- |
| **Pure function with guard clauses** | Few branches, simple rules, directly readable | Callers may copy the function or rewrite logic |
| **Decision table** | Many combinations, clear enumerable conditions and outcomes | Ambiguous priority, shadowed rows, oversized table |
| **Value object / domain method** | Decision tied to an object's invariants | Putting I/O or out-of-scope policy into an entity |
| **Policy/Strategy** | Genuinely independent variants or different behaviors | Speculative Generality, too many classes and factories |
| **State machine** | Focus is state transitions and valid sequences | Confusing state decisions with fee config tables |
| **Dedicated rule engine** | Large rule volume, dynamic changes, governance/explanation needs | Operational, debugging, versioning, and update-permission costs |
| **Keep separate** | Policies with independent owners/reasons to change | May repeat a small calculation while avoiding wrong coupling |

**Do not use a table just to reduce `if` counts.** If a table demands a custom condition DSL, arbitrary callbacks, reflection, and multiple priority modes for just three business lines, the design cost can outweigh the benefit. Choose the smallest abstraction that can be described, tested, and changed easily.

### 11.1. Shared Part, Different Parts

Two flows may share **the fee calculation result**, yet checkout needs to finalize the amount and record a transaction, while preview only displays it. Instead of merging both whole use cases, share:

~~~text
Valid input + PolicySnapshot
             |
             v
  decideShipping(input) — pure function
             |
      ShippingDecision
          /       \
         v         v
 Checkout flow   Preview flow
 (save/lock)     (display)
~~~

Both use cases retain their separate responsibilities. This reduces duplication of **decision knowledge** without turning all behavior into one huge class or giving the frontend final fee authority.

## 12. Metrics and Evidence When Evaluating Refactoring Results

| Evidence/metric | Helps evaluate what? | Limitation |
| --- | --- | --- |
| **Sites maintaining one business condition** | Does the rule have one source of truth or still repeat? | Exclude display adapters that make no independent decisions |
| **File co-change** | Does a threshold change often require editing many places? | Multiple adapters may still legitimately change for protocol updates |
| **Drift bugs** | Is there history of preview/checkout calculating differently? | Bugs may stem from different input data or policy versions |
| **Table rows and dimensions** | Size/complexity of the policy | No universal threshold for "how many rows is bad" |
| **Overlapping, shadowed, and uncovered rules** | Are rules shadowed or cases unmatched? | Automated validators need proper understanding of priority semantics |
| **Boundary test coverage** | Are key thresholds and priorities protected? | High coverage does not prove business expectations are right |
| **Contract tests across consumers** | Do legacy callers keep expected API, errors, results, and version? | Does not replace independent policy specification tests |
| **Review/change time** | Can developers find edit points and understand causes faster? | Depends on codebase familiarity and requirement type |
| **Engine modes/flags count** | Is the abstraction absorbing unrelated policies? | Large domains may genuinely have many variants |

Before/after evaluation example:

- **Before:** changing the VIP threshold required updating three `if` blocks in checkout, preview, and support; one bug occurred when a place was forgotten.
- **After:** edit one row in the policy and one business test suite; every caller uses the same result per contract.

That is evidence of **reducing the scope of knowledge requiring synchronization**, not merely reducing lines of code. If after the change every caller still overrides the table with separate branches, the scattering problem is unsolved.

## 13. Exercises on Distinguishing Centralized from Scattered

### Scenario A — Three Places Calculate Fees, One Threshold Drifted

Checkout gives VIPs free domestic standard shipping from 5,000 cents, preview from 7,500 cents, and support from 5,000 cents. Policy v3 documentation confirms 5,000 cents.

**Question:** How should this be fixed to both cure the bug and prevent recurrence?

**Hint:** Record the discrepancy, add VIP tests at 4,999/5,000/6,000 cents, fix preview per confirmed policy, and migrate all consumers to one decision function. Attach version and rule ID if traceability is needed. Do not call changing 500 to 0 in preview a "behavior-preserving refactor".

### Scenario B — Two Policies Sharing the Same 10% Rate

A loyalty points program and a fee-refund program both use `Math.round(amount * 0.1)`. Marketing manages points; finance manages fee refunds.

**Question:** Should you create `SHARED_RATE = 0.1` for both?

**Hint:** Not yet. Two policies may coincidentally share a rate and change independently. You can share a mathematical rate-calculation helper with an explicit rounding contract, while keeping **policy sources and rates** independent.

### Scenario C — Table with Default Row First

A table scans top-to-bottom: the first row is `domestic + standard + any + min 0 → 500`, and the next row is `domestic + standard + VIP + min 5,000 → 0`.

**Question:** What is the bug, and which test catches it?

**Hint:** The general row shadows the VIP row, preventing the VIP row from ever being selected. A VIP test at 5,000 cents checking expected `ruleId`/fee will fail. Fix the priority or use a rule-shadowing check.

### Scenario D — UI Displays Permissions and Backend Checks Permissions

The UI hides the delete button for non-admin users. The backend also checks delete permissions by role, resource state, and tenant. Someone suggests letting only the UI check permissions to avoid duplication.

**Question:** Should you remove the backend check?

**Hint:** The UI is not a security boundary. The backend must check permissions on trusted data at operation time. Both can share a capability description for UX, without removing enforcement. Test direct requests bypassing the UI too.

### Scenario E — One Decision Table for Everything

The team builds a giant table containing tax rules, shipping, email sending, and order status updates. To share it, each row has flags `performPayment`, `notifyUser`, `applyTax`, and I/O callbacks.

**Question:** What is wrong with this table?

**Hint:** One table mixes multiple reasons to change and side effects. Split by decisions with real owners, keeping orchestration and transaction boundaries in use cases. Multiple small domain-aligned functions/tables are usually clearer than one generic engine.

### Scenario F — Historical Policy Differs from Current Policy

On an order's issue date, VIPs got free shipping from 7,500 cents. Today policy v3 uses 5,000 cents. Reporting wants to recalculate all orders using the v3 table to be "consistent".

**Question:** Should historical orders be recalculated with v3?

**Hint:** Finalized invoices must use historical fees or sufficient data and the policy version effective at that time. Do not force all records through current rules. Centralizing policy does not mean deleting version and snapshot info.

### Scenario G — Adding an Enum Value with a Fallback

The application adds `destination = "remote-island"`, yet the rule engine returns `feeCents = 0` for any unmatched case.

**Question:** What is the risk?

**Hint:** A free-shipping fallback can hide an undefined policy. Validate the value set and require rules/specs for the new region before enabling the feature. Test coverage across all enums and unmatched cases.

### Scenario H — Dynamic Fees from Carrier Services

Delivery fees depend on carrier responses, quote expiration, and package weight. A developer wants to write everything as table rows with an HTTP query expression in each row.

**Question:** How should the table be scoped?

**Hint:** A table can decide **which carrier/strategy** to query or selection criteria, while HTTP calls, timeouts, retries, effective times, and snapshot persistence need separate boundaries. Do not hide I/O inside an ostensibly pure table.

## 14. Checklist When Reviewing Repeated Conditionals

- [ ] Identified **which business rule** is repeated, not just counted similar `if`s.
- [ ] Checked that callers genuinely share **inputs, outputs, timing, and reasons to change**.
- [ ] Distinguished **pure decision logic** from orchestration, validation, auditing, and side effects.
- [ ] Identified **the authoritative source** and policy owner before merging.
- [ ] Written a table listing input dimensions, condition rows, outcomes, priority, fallback, and version.
- [ ] Checked for **overlapping, shadowed, uncovered** rows and invalid cases.
- [ ] Tested thresholds **just below / at / above**, winning rules, and `policyVersion`.
- [ ] Included **independent business-expectation tests** instead of just comparing two callers sharing one implementation.
- [ ] Separated **bug fixes** from behavior-preserving refactorings and planned public API changes.
- [ ] Protected historical data, policy versions, tenant permissions, and trusted input sources.
- [ ] Avoided creating a God Table, overly generic rule engine, or merging two independent policies.
- [ ] Evaluated edit-site reduction, drift bugs, and readability/testability after the change.

### Key Takeaways

**Repeated Conditionals becomes a code smell when the same business decision is maintained in scattered places and callers can produce different results after a policy change.** A centralized decision table clarifies full case coverage, priority order, versioning, and a single source of truth; yet it only fits when rows genuinely share one responsibility. Verify semantics and edge cases before merging, separate bug fixes from refactoring, keep side effects in the right use case, and use independent tests to ensure the table implements **the right rule**, not merely returning the same output to every caller.

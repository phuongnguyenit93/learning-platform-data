# Eliminating Duplicated Constants, Conditions, and Rules

An online store runs a promotion offering **free standard domestic shipping on orders reaching 300,000 VND**. This condition appears in cart preview, checkout, promotional banners, and confirmation emails. Each place has its own `if` block. When the business raises the threshold to 350,000 VND, the team has to search and edit multiple files; one missed location leaves the banner advertising free shipping while checkout still charges a fee.

This is a classic symptom of **Shotgun Surgery**: a small business change forces editing many locations across the system. Duplicated constants, conditions, and rules are often why changes ripple so widely. The issue is not merely identical lines of code; the issue is that **one decision with a single meaning has multiple places claiming ownership**.

This lesson belongs to the **Shotgun Surgery** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibility and maintainability, verifying with context, tests, and metrics before choosing an appropriate refactoring.

Core focus of the lesson:

> **Find the authoritative owner of each rule, centralize the decision in the right place, and let consumers receive results through an explicit contract. Not every matching number represents the same rule, and not every place that displays an outcome should recompute the rule itself.**

We will use the free-shipping example to distinguish **Duplicate Code** from **Shotgun Surgery**, decide which constants and conditions truly belong together, refactor in TypeScript, verify with tests, and handle historical snapshots so current policy changes never corrupt old transaction data.

## 1. How does Shotgun Surgery differ from Duplicate Code?

Both code smells often appear together yet describe two different perspectives:

- **Duplicate Code** is about the same logic or structure being repeated in multiple places.
- **Shotgun Surgery** is about **the cost of a change**: modifying one rule forces edits across multiple files, modules, or layers.

For example, three functions containing the same expression:

~~~ts
subtotalVnd >= 300_000
~~~

indicate duplication. When the threshold changes to 350,000 VND, three files must be edited; if one file is missed, behavior diverges. That is **Shotgun Surgery revealed through a concrete change**.

### 1.1. Distinguishing by evidence

| Signal | Duplicate Code | Shotgun Surgery |
| --- | --- | --- |
| Observation | Multiple identical or similar code fragments | One change request touches many places |
| Core question | Is the same logic repeated? | How many places must one reason to change edit? |
| Evidence | AST/text similarity, same conditions, same formulas | PR history, co-change, list of files edited for one rule |
| Risk | Logic diverges over time | Omissions, out-of-sync edits, scattered tests |
| Approach | Extract Function, shared policy, value object when semantics match | Return ownership to right module, centralize decision, narrow boundaries |

Not all similar-looking code should be merged. Two modules may both call `isEmpty()` with different reasons to change or different semantics. Conversely, two visually different pieces of code can implement the same rule and cause Shotgun Surgery.

### 1.2. Constants, conditions, and rules are three different things

| Type | Example | What must be clarified |
| --- | --- | --- |
| **Constant** | `FREE_SHIPPING_THRESHOLD_VND = 300_000` | Unit, applicability scope, decision source, and effective timing |
| **Condition** | `zone === "local" && speed === "standard"` | Does it carry the same meaning across callers or just matching syntax? |
| **Rule** | Free if local, standard, and subtotal meets threshold | Who owns the decision, edge cases, exceptions, and versioning? |

Moving a number into `constants.ts` may reduce **constant** duplication, yet if every caller still writes its own conditions and decides free shipping locally, the rule remains dispersed. The goal is **centralizing the decision**, not merely centralizing digits.

## 2. Define rule scope before consolidating

In our example, the rule is confirmed for one currency and one policy:

- Currency is **Vietnamese Dong (VND)**, stored as an integer.
- Local standard delivery (`local`, `standard`) is free if subtotal is **greater than or equal to 300,000 VND**.
- When not free: local standard is 15,000 VND; local express is 35,000 VND; remote standard is 45,000 VND; remote express is 80,000 VND.
- The threshold applies only to **merchandise subtotal**, never adding the shipping fee itself into subtotal to qualify.
- Valid subtotals are non-negative integers within JavaScript safe bounds.
- Excludes taxes, other discounts, weight, postal codes, holidays, tenants, membership tiers, or customs fees.

This is an **illustrative policy**. Real projects must confirm rules with business owners and authorized production data.

### 2.1. Ask "same number" or "same concept"?

Suppose two places both contain `300_000`:

- One uses it as the **free-shipping threshold**;
- One uses it as the **minimum order value to apply a voucher**.

The two numbers happen to match today yet have **different owners, reasons to change, and effective times**. Merging them into `MINIMUM_ORDER_AMOUNT` creates false coupling: changing voucher policy accidentally alters shipping eligibility.

Conversely, the same free-shipping rule might appear as `300_000` in one place, `300` (thousands of VND) in another, or `300000` in JSON. Different syntax, same semantics; establish one authoritative source and convert units cleanly.

### 2.2. Equivalence verification table

| Question | If identical | If different |
| --- | --- | --- |
| Who owns the decision? | Basis for sharing one policy | Keep separate policies |
| Applicability conditions? | Same zone, speed, subtotal | Split by scope or capability |
| Units and rounding? | Standardize value types/units | Convert at boundaries; do not merge carelessly |
| Effective timing? | Can share the same version | Store separate versions/snapshots |
| Do results carry the same meaning? | Share result types | Use unions or distinct contracts |
| Who is authorized to change it? | One owner can govern it | Do not create an artificial shared module |

Merge only when **semantics and ownership align**, not because variable names match.

## 3. Before refactoring: the same rule copied across many places

Suppose the codebase has four places independently deciding free shipping:

1. **Cart preview** calculates the fee to display before checkout.
2. **Checkout** calculates the fee to finalize.
3. **Banner** decides whether to display "this order qualifies for free shipping."
4. **Confirmation email** recalculates the fee to display to the customer.

The snippets below illustrate a codebase that duplicated the rule. They are not four recommended implementations.

### 3.1. Cart preview

~~~ts
// cart-preview-before.ts
type DeliveryZone = "local" | "remote";
type DeliverySpeed = "standard" | "express";

export function cartShippingFee(
  subtotalVnd: number,
  zone: DeliveryZone,
  speed: DeliverySpeed
): number {
  const FREE_SHIPPING_THRESHOLD = 300_000;

  if (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= FREE_SHIPPING_THRESHOLD
  ) {
    return 0;
  }
  if (zone === "local" && speed === "standard") return 15_000;
  if (zone === "local" && speed === "express") return 35_000;
  if (zone === "remote" && speed === "standard") return 45_000;
  return 80_000;
}
~~~

### 3.2. Checkout

~~~ts
// checkout-before.ts
export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): number {
  if (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= 300_000
  ) {
    return 0;
  }
  if (zone === "local" && speed === "standard") return 15_000;
  if (zone === "local" && speed === "express") return 35_000;
  if (zone === "remote" && speed === "standard") return 45_000;
  return 80_000;
}
~~~

### 3.3. Banner

~~~ts
// cart-banner-before.ts
export function shouldShowFreeShippingBanner(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): boolean {
  return (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= 300_000
  );
}
~~~

### 3.4. Confirmation email

~~~ts
// confirmation-email-before.ts
export function emailShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): number {
  const threshold = 300_000;
  const free = zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= threshold;
  return free ? 0 : (
    zone === "local"
      ? (speed === "standard" ? 15_000 : 35_000)
      : (speed === "standard" ? 45_000 : 80_000)
  );
}
~~~

Four code fragments express **one rule** yet have four decision points. Whenever the threshold, fees, or conditions change, the team must remember to update every place. A single error causes the same order to be quoted differently across cart, checkout, and email.

### 3.5. Impact diagram before the change

~~~mermaid
flowchart TD
    R["Request to change free-shipping threshold"] --> C["cart-preview-before.ts"]
    R --> K["checkout-before.ts"]
    R --> B["cart-banner-before.ts"]
    R --> E["confirmation-email-before.ts"]
    C --> D["300,000 VND rule"]
    K --> D
    B --> D
    E --> D
~~~

The diagram illustrates **four copies of the same decision**. On any change, each node is a spot that can be missed.

## 4. Diagnosis: not every consumer should recalculate the rule

Before refactoring, distinguish **places that decide the policy** from **places that need to use the outcome**.

| Consumer | True need | Appropriate responsibility |
| --- | --- | --- |
| Cart preview | Show estimated fee for current selections | Call the authoritative quoting use case |
| Checkout | Finalize the fee for the transaction | Calculate/re-verify server-side at confirmation time |
| Banner | Show whether the threshold is met | Read eligibility outcome from the quote |
| Confirmation email | Show the finalized fee on the order | Read the confirmed order's snapshot |

Especially important: **the confirmation email must not re-run the current policy**. If a customer places an order today under a 300,000 VND threshold and tomorrow it changes to 350,000 VND, emails for old orders must reflect the fee that was finalized, not recalculate under the new threshold.

### 4.1. Tracing the data flow

~~~text
Cart / Checkout
   → Quote request
      → Shipping policy (decision source)
         → ShippingQuote

Checkout
   → confirm transaction
      → persist fee + outcome + policy version on Order

Banner
   → read eligibility from ShippingQuote

Confirmation email
   → read persisted fee from Order snapshot
~~~

### 4.2. Do not make the frontend the source of truth

A shared TypeScript package can help avoid code duplication between frontend and backend, yet **must not turn the frontend into an authoritative source**. Users can tamper with JavaScript or send direct requests. The backend must still validate subtotal, zone, and speed and compute the fee when finalizing the transaction.

The frontend can share contract types to render server results or call a quoting API. If a pure shared library exists for preview, it remains only **a projected experience**; checkout must re-confirm against authoritative state and active policies at commit time.

### 4.3. Where should constants live?

| Data type | Possible owner | Example |
| --- | --- | --- |
| Threshold belonging to a stable domain rule | Domain policy/value object | Free-shipping threshold |
| Values changed operationally by date/tenant | Schema-validated, versioned, owned config | Zone rate tables effective from a date |
| Infrastructure configuration variables | Application/adapter config | Carrier API timeout |
| Presentation-only values | UI/presentation | Translated "Free shipping" label |
| Finalized transaction data | Snapshot on Order/Shipment | Applied fee and policy version |

Do not dump everything into one system-wide `constants.ts`. **A single source of truth** means each concept has its proper owner, not that every number in the project lives in the same file.

## 5. After refactoring: centralizing the decision in ShippingPolicy

We create a domain module responsible for calculating **one shipping quote** from validated inputs. This module owns the threshold and fee schedule within our example; callers receive a named result instead of writing conditions themselves.

### 5.1. Input and output contracts

~~~ts
// shipping-policy.ts
export type DeliveryZone = "local" | "remote";
export type DeliverySpeed = "standard" | "express";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  speed: DeliverySpeed;
}>;

export type ShippingQuote = Readonly<{
  feeVnd: number;
  freeShippingApplied: boolean;
  reason:
    | "local-standard-threshold"
    | "regular-rate";
  policyVersion: "shipping-v1";
}>;

const FREE_SHIPPING_THRESHOLD_VND = 300_000;
const MAX_SUBTOTAL_VND = 1_000_000_000;

const SHIPPING_FEES = {
  local: {
    standard: 15_000,
    express: 35_000,
  },
  remote: {
    standard: 45_000,
    express: 80_000,
  },
} as const;

function assertValidRequest(request: ShippingRequest): void {
  if (
    !Number.isSafeInteger(request.subtotalVnd) ||
    request.subtotalVnd < 0 ||
    request.subtotalVnd > MAX_SUBTOTAL_VND
  ) {
    throw new Error("Invalid subtotalVnd");
  }
  if (
    request.zone !== "local" &&
    request.zone !== "remote"
  ) {
    throw new Error("Invalid delivery zone");
  }
  if (
    request.speed !== "standard" &&
    request.speed !== "express"
  ) {
    throw new Error("Invalid delivery speed");
  }
}

export function quoteShipping(
  request: ShippingRequest
): ShippingQuote {
  assertValidRequest(request);

  const isEligibleForFreeShipping =
    request.zone === "local" &&
    request.speed === "standard" &&
    request.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

  if (isEligibleForFreeShipping) {
    return {
      feeVnd: 0,
      freeShippingApplied: true,
      reason: "local-standard-threshold",
      policyVersion: "shipping-v1",
    };
  }

  return {
    feeVnd: SHIPPING_FEES[request.zone][request.speed],
    freeShippingApplied: false,
    reason: "regular-rate",
    policyVersion: "shipping-v1",
  };
}
~~~

Key decisions live together:

- **One threshold** with a clear name and `VND` unit.
- **One single eligibility condition**.
- **One structured fee schedule** by zone and delivery speed.
- **One result** specifying whether free shipping applied, the reason, and the version.
- **Validation** at the domain boundary so callers cannot silently pass strings, negative numbers, or out-of-range values.

In TypeScript, `ShippingRequest` provides compile-time checking; runtime validation is still needed when data arrives from HTTP/JSON, databases, or external systems. `as const` preserves literal types for the fee schedule; it is neither a security mechanism nor remote-config validation.

### 5.2. Checkout uses the policy as its decision source

~~~ts
// checkout-after.ts
import {
  quoteShipping,
  type ShippingRequest,
  type ShippingQuote,
} from "./shipping-policy";

export type ConfirmedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  shippingQuote: ShippingQuote;
  payableShippingVnd: number;
}>;

export function prepareOrder(
  orderId: string,
  request: ShippingRequest
): ConfirmedOrder {
  const quote = quoteShipping(request);
  return {
    orderId,
    subtotalVnd: request.subtotalVnd,
    shippingQuote: quote,
    payableShippingVnd: quote.feeVnd,
  };
}
~~~

`prepareOrder` illustrates creating order data from a quote. A real system still needs **user authentication, authoritative subtotal lookup, address and cart-status validation, transactions, and durable persistence**. Never trust a `subtotalVnd` sent by the client as verified.

### 5.3. Cart preview calls the same quoting use case

~~~ts
// cart-preview-after.ts
import {
  quoteShipping,
  type ShippingRequest,
} from "./shipping-policy";

export function previewShipping(request: ShippingRequest) {
  return quoteShipping(request);
}
~~~

This illustrates an internal call. If the cart runs in a browser while the authoritative policy runs on the backend, the browser should **call the quoting API** and receive a `ShippingQuoteDto` instead of importing server domain modules. Both sides can share pure schemas/contracts when suitable, yet the backend still calculates and verifies at confirmation time.

### 5.4. Banner reads the eligibility outcome instead of copying conditions

~~~ts
// cart-banner-after.ts
import { type ShippingQuote } from "./shipping-policy";

export function shouldShowFreeShippingBanner(
  quote: ShippingQuote
): boolean {
  return quote.freeShippingApplied;
}
~~~

The banner does not need to know whether the threshold is 300,000 or 350,000 VND, nor how zone and speed combine. It needs only **the policy's decision outcome**.

### 5.5. Email reads the transaction snapshot instead of re-running the policy

~~~ts
// confirmation-email-after.ts
import { type ConfirmedOrder } from "./checkout-after";

export function shippingLineForEmail(
  order: ConfirmedOrder
): string {
  return order.shippingQuote.feeVnd === 0
    ? "Shipping fee: Free"
    : "Shipping fee: " +
      order.shippingQuote.feeVnd + " VND";
}
~~~

The email uses **the result persisted with the order**. If the policy changes in the future, old orders keep the fee that was applied. In a real product, the snapshot must be persisted and versioned; `ConfirmedOrder` in this snippet is an illustrative type, not a transaction or persistence guarantee.

### 5.6. Diagram after refactoring

~~~mermaid
flowchart TD
    A["Cart preview / API"] --> P["ShippingPolicy.quoteShipping"]
    B["Checkout use case"] --> P
    P --> Q["ShippingQuote: fee + eligibility + version"]
    Q --> C["Banner renders result"]
    Q --> D["Checkout saves snapshot on Order"]
    D --> E["Confirmation email reads snapshot"]
~~~

One place **decides the active policy**; other places use the result appropriately along their lifecycles. That eliminates duplicated constants, conditions, and rules without coupling every component directly to a global config file.

## 6. Testing: proving only one decision remains

Refactoring requires testing two things:

1. **The policy yields the right results** across thresholds and variants.
2. **Consumers do not re-implement the rule**, relying instead on policy outcomes or snapshots.

The Vitest snippets below are **illustrative test templates, not executed against a project repository**. When integrating, match your actual library version, fixtures, and module contracts.

### 6.1. Policy tests at threshold boundaries

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

describe("shipping policy", () => {
  it("is free at the exact local standard threshold", () => {
    expect(quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    })).toEqual({
      feeVnd: 0,
      freeShippingApplied: true,
      reason: "local-standard-threshold",
      policyVersion: "shipping-v1",
    });
  });

  it("is not free right below the threshold", () => {
    expect(quoteShipping({
      subtotalVnd: 299_999,
      zone: "local",
      speed: "standard",
    }).feeVnd).toBe(15_000);
  });

  it("does not apply free shipping to express delivery", () => {
    expect(quoteShipping({
      subtotalVnd: 500_000,
      zone: "local",
      speed: "express",
    })).toMatchObject({
      feeVnd: 35_000,
      freeShippingApplied: false,
      reason: "regular-rate",
    });
  });

  it("does not apply local threshold to remote zone", () => {
    expect(quoteShipping({
      subtotalVnd: 900_000,
      zone: "remote",
      speed: "standard",
    }).feeVnd).toBe(45_000);
  });

  it("preserves the four-case fee schedule", () => {
    const cases = [
      ["local", "standard", 15_000],
      ["local", "express", 35_000],
      ["remote", "standard", 45_000],
      ["remote", "express", 80_000],
    ] as const;

    for (const [zone, speed, expected] of cases) {
      const quote = quoteShipping({
        subtotalVnd: 100_000,
        zone,
        speed,
      });
      expect(quote.feeVnd).toBe(expected);
      expect(quote.freeShippingApplied).toBe(false);
    }
  });

  it("rejects negative or non-safe-integer subtotal", () => {
    expect(() => quoteShipping({
      subtotalVnd: -1,
      zone: "local",
      speed: "standard",
    })).toThrow("Invalid subtotalVnd");

    expect(() => quoteShipping({
      subtotalVnd: Number.NaN,
      zone: "local",
      speed: "standard",
    })).toThrow("Invalid subtotalVnd");
  });
});
~~~

Cases **299,999 and 300,000** clearly distinguish `>` from `>=`. Testing all four zone/speed combinations avoids accidentally changing regular fees when adjusting the free-shipping condition.

### 6.2. Consumer tests using the shared outcome

~~~ts
// shipping-consumers.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";
import { shouldShowFreeShippingBanner } from "./cart-banner-after";
import { shippingLineForEmail } from "./confirmation-email-after";
import { prepareOrder } from "./checkout-after";

describe("consumers share the same policy outcome", () => {
  it("banner reflects quote eligibility", () => {
    const quote = quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    });
    expect(shouldShowFreeShippingBanner(quote)).toBe(true);
  });

  it("checkout persists applied fee and version", () => {
    const order = prepareOrder("order-1", {
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    });
    expect(order.payableShippingVnd).toBe(0);
    expect(order.shippingQuote.policyVersion).toBe("shipping-v1");
  });

  it("email reads fee from order snapshot", () => {
    const order = prepareOrder("order-2", {
      subtotalVnd: 100_000,
      zone: "remote",
      speed: "standard",
    });
    expect(shippingLineForEmail(order))
      .toBe("Shipping fee: 45000 VND");
  });
});
~~~

These tests prove the illustrative functions consume **the same policy outcome**, yet do not prove DB persistence, API auth, or that browsers never recalculate. Those boundaries need dedicated integration/contract tests.

### 6.3. Snapshot tests stay unchanged when active policy changes

A crucial principle: **a new policy version must not recalculate historical orders**. For illustration, suppose the next version raises the threshold to 350,000 VND:

~~~ts
// policy-version.test.ts
import { expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

const quoteWithV1 = quoteShipping({
  subtotalVnd: 320_000,
  zone: "local",
  speed: "standard",
});

it("created quote preserves version and outcome from application time", () => {
  expect(quoteWithV1).toEqual({
    feeVnd: 0,
    freeShippingApplied: true,
    reason: "local-standard-threshold",
    policyVersion: "shipping-v1",
  });
});
~~~

The test above only proves that **the in-memory snapshot value** stays unchanged after creation. It does not actually implement `shipping-v2`; do not treat this snippet as a complete migration test. When multiple real versions exist, test reading a v1 order after v2 has deployed and confirm email/reports still use the finalized fee.

### 6.4. Characterization tests for legacy code

If a system currently has four copies, record outputs for representative cases before deleting them and compare against the new policy. However, **do not compare only the four old functions against each other**: they might share a bug or already be out of sync. Independent expectation tests derived from the new business requirement remain the ultimate baseline.

## 7. Consolidating constants and rules without creating a God Module

A common refactor moves every value into:

~~~ts
// Anti-pattern: global constants.ts
export const FREE_SHIPPING = 300_000;
export const VOUCHER_MINIMUM = 300_000;
export const VIP_MINIMUM = 300_000;
export const REPORT_PAGE_SIZE = 300_000;
~~~

This snippet intentionally illustrates grouping numbers by **matching numeric value** rather than meaning. If the voucher minimum changes to 400,000 VND, an editor could accidentally impact shipping. A giant constants file can turn into a **God Module** with unclear edit authority.

### 7.1. Group by ownership and semantics

Instead of:

~~~text
shared/constants.ts
  FREE_SHIPPING = 300000
  VOUCHER_MINIMUM = 300000
  VIP_MINIMUM = 300000
~~~

organize as:

~~~text
shipping/
  shipping-policy.ts
  shipping-policy.test.ts

promotion/
  voucher-eligibility.ts
  voucher-eligibility.test.ts

membership/
  vip-policy.ts
  vip-policy.test.ts
~~~

Modules can share **value objects** like `Money` or integer-validation helpers, without sharing a business constant just because numbers happen to equal.

### 7.2. When the rule is frequently changing configuration

If operations staff adjust the shipping threshold without code deploys, store it in versioned configuration:

~~~ts
type ShippingPolicyConfig = Readonly<{
  version: string;
  effectiveFrom: string;
  freeShippingThresholdVnd: number;
  fees: Readonly<{
    localStandardVnd: number;
    localExpressVnd: number;
    remoteStandardVnd: number;
    remoteExpressVnd: number;
  }>;
}>;
~~~

Configuration needs:

- Schema and validation on load, never trusting raw JSON blindly;
- Clear units and applicability scope;
- Version, effective time, and approver/source metadata;
- Cache/refresh policy and failure behavior when config is invalid;
- Traceability of which config version applied to an order.

**Do not pass raw config into every caller** so they write conditions themselves. The policy remains responsible for interpreting configuration and producing business decisions.

### 7.3. Not every rule should be turned into config

If a condition is stable, clearly owned, and changes only alongside software releases, an internal constant inside the domain policy can be simpler and easier to review than a config server. Adding a configuration system introduces versioning, caching, edit-permission, and rollback risks.

Externalize rules to config only when **independent change cadence and governance** are confirmed.

## 8. Data with different lifecycles: current vs. historical

Shotgun Surgery can be solved with a single policy, yet that does not mean **every place reads the current policy at all times**.

### 8.1. Preview needs the active policy

When users switch delivery zone or speed, cart preview needs a quote reflecting **the latest selection** and currently active policy. Calling the quote use case for a fresh result is right.

### 8.2. Checkout must re-verify before finalizing

Between viewing preview and confirming, prices can expire or config can change. Checkout must:

1. Fetch subtotal and delivery details from authoritative sources;
2. Verify version/expiry or generate a fresh quote per contract;
3. Calculate/reconcile the fee at confirmation time;
4. Persist a snapshot of the fee, delivery type, policy version, and audit facts.

Never trust a `feeVnd` echoed back by the browser as final.

### 8.3. Emails and historical reports need snapshots

An order confirmed under `shipping-v1` with a 0 VND fee must keep showing 0 VND even after `shipping-v2` raises the threshold. Emails, invoices, and reports must never re-run the current policy to recreate past figures.

~~~ts
type ConfirmedShippingSnapshot = Readonly<{
  zone: "local" | "remote";
  speed: "standard" | "express";
  feeVnd: number;
  freeShippingApplied: boolean;
  policyVersion: string;
  quotedAt: string;
}>;
~~~

Snapshots must retain sufficient audit data while avoiding storing unnecessary personal data. When snapshot schemas evolve, provide migrations and backward-compatible readers for older versions.

### 8.4. Do not confuse centralization with recomputing everything at runtime

**One owner of the logic** does not mean **every consumer calls it at the same lifecycle point**. Cart can call the current policy; order history reads finalized outcomes. Those are two distinct needs, even though the same policy originally produced the result.

## 9. When conditions look identical yet differ semantically

A team may spot two places both writing:

~~~ts
if (subtotalVnd >= 300_000) {
  // ...
}
~~~

Yet one checks **subtotal before voucher**, while the other checks **amount after voucher**. Same number, same operator, different measured quantity. Merging them into `isEligible(subtotalVnd)` without clarification increases business bugs.

### 9.1. Name quantities by what is measured and when

Avoid vague names like `amount`, `total`, `minimum`. Prefer:

- `itemsSubtotalBeforeDiscountVnd`;
- `payableItemsSubtotalVnd`;
- `shippingFeeVnd`;
- `freeShippingThresholdVnd`.

Longer names clarify **unit, source, and timing**. If distinct quantities appear in the same type, use value objects or separate fields.

### 9.2. Group conditions by meaning

~~~ts
type FreeShippingEligibilityInput = Readonly<{
  itemsSubtotalBeforeDiscountVnd: number;
  zone: "local" | "remote";
  speed: "standard" | "express";
}>;

function qualifiesForLocalStandardFreeShipping(
  input: FreeShippingEligibilityInput,
  thresholdVnd: number
): boolean {
  return (
    input.zone === "local" &&
    input.speed === "standard" &&
    input.itemsSubtotalBeforeDiscountVnd >= thresholdVnd
  );
}
~~~

The function name expresses **one specific decision**, not a catch-all `isEligible` for every promotion type. In a complete policy, `thresholdVnd` comes from an authoritative, validated config/constant source; do not let callers pass arbitrary thresholds and treat the outcome as official policy.

## 10. Migrating usage sites and deleting copies safely

Do not delete all conditions at once in a large system. You can migrate consumer by consumer while avoiding a prolonged period with two uncontrolled sources of truth.

### Step 1 — Inventory the copies

Search for related expressions, variable names, and conditions:

- `FREE_SHIPPING`, `MINIMUM_SHIPPING`, `shippingThreshold`;
- `zone === "local"` combined with `speed === "standard"`;
- Fee amounts `15_000`, `35_000`, `45_000`, `80_000`;
- Test fixtures and operational docs mentioning the threshold.

Text/AST search finds only **candidates**; additional rules may live in databases, templates, SQL, or external APIs.

### Step 2 — Confirm the owner and specification

Document units, conditions, boundary marks, delivery types, effective dates, exceptions, and approvers. Never pick a buggy copy as canonical simply because it happens to live in checkout.

### Step 3 — Write policy tests before migrating callers

Lock down below-threshold, exact-threshold, above-threshold, zone/speed variants, invalid inputs, and regular fees. For historical data, write tests verifying snapshots stay untouched under a new policy.

### Step 4 — Create one named policy

Move **the constant, condition, and fee-table lookup** into the proper module. Keep input APIs meaningful and return outcomes stating eligibility, fee, reason, and version as needed.

### Step 5 — Migrate callers according to their roles

- Cart preview consumes the quote result.
- Checkout calculates/re-verifies server-side and saves the snapshot.
- Banner reads only `freeShippingApplied`.
- Email reads the finalized snapshot.

Never move logic from backend to UI just so both can call the same function.

### Step 6 — Keep compatibility if APIs are already published

If another package calls the old function, keep a temporary wrapper:

~~~ts
// Compatibility wrapper during migration.
export function checkoutShippingFeeLegacy(
  request: ShippingRequest
): number {
  return quoteShipping(request).feeVnd;
}
~~~

This wrapper preserves only **the fee-returning contract** of the legacy function within scope. If the legacy function had side effects, permissions, errors, or different parameters, preserve full behavior rather than copying this snippet blindly. Mark it deprecated, measure usage, and set clear removal criteria.

### Step 7 — Remove copies and verify no second source remains

Once callers migrate, search again for old names, old literals, and conditions. Check whether SQL views, templates, or other configs still hold the same business decision. Copies inside explanatory docs or historical fixtures may need to stay; not every `300_000` string is production logic.

### Step 8 — Review actual change scope

Observe the number of edited places on the next threshold update. If only the policy/config and its tests change without touching four consumers, you have evidence that responsibility is properly centralized.

## 11. Pitfalls when consolidating rules

### 11.1. Creating a giant `constants.ts`

Grouping numbers by matching value mixes policies with different owners. Group by **semantics and reason to change**, not arithmetic.

### 11.2. Consolidating only the constant without consolidating the condition

~~~ts
const FREE_SHIPPING_THRESHOLD_VND = 300_000;

// Three places still decide locally:
const a = zone === "local" && speed === "standard" &&
  subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
const b = zone === "local" && speed === "standard" &&
  itemsTotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
const c = zone === "local" && speed === "standard" &&
  amountAfterVoucherVnd >= FREE_SHIPPING_THRESHOLD_VND;
~~~

The constant now lives in one place, yet **the evaluated quantity** differs across sites. Determine whether that is a bug or three distinct rules; do not force them into a shared helper just to reduce line count.

### 11.3. Cramming every policy into one manager

`PricingManager` can gradually absorb shipping, vouchers, membership, tax, loyalty, payment, and campaigns. Adding one policy then edits a massive class, creating **Large Class** and continuing Shotgun Surgery inside the module.

Split by **bounded context/owner** and expose clean interfaces; share only genuine value types or common utilities.

### 11.4. Letting the client calculate and trusting the result

If the frontend sends `shippingFeeVnd: 0` and the backend saves it directly, users can tamper with requests. The server must verify via authoritative policy, order state, and source data.

### 11.5. Recalculating history using the current rule

Old emails/receipts can break when policy changes. Finalized snapshots must be persisted with timing and version, not reconstructed from current constants.

### 11.6. Sharing code via packages without sharing ownership

A `shared-pricing` library imported by frontend, backend, reporting, and batch jobs can become an uncontrolled change magnet. Clarify **who is allowed to publish/version it**, which data is trusted, and whether the backend re-verifies. A shared package is only a code-distribution mechanism; it does not decide business-rule ownership.

### 11.7. Using remote config without versioning

If config updates while checkout is in flight, cart preview might use the old threshold while checkout uses the new one. Define **config snapshot timing**, quote versions, and expired-policy handling. Never let a single request read mutable config multiple times at different moments without clear semantics.

### 11.8. Automating an unstable rule

If teams are A/B testing two different free-shipping programs by region, merging them into one global rule erases legitimate differences. Align on owner, scope, and versioning before centralizing. **Centralizing one decision does not mean forcing independent decisions into one.**

## 12. Choosing refactoring techniques by duplication type

| Symptom | Technique to consider | When suitable | What to avoid |
| --- | --- | --- | --- |
| Same business condition appears across callers | **Extract Function / Move Function** into owned policy | Same semantics, timing, and data source | Overly generic function, vague name |
| Repeated number with the same meaning | **Replace Magic Number with Symbolic Constant** | Same unit, owner, and lifecycle | Grouping matching values with different meanings |
| Same rule with data varying by version | **Introduce Parameter Object / Policy Snapshot** | Need to capture inputs/config once per use case | Global mutable config read arbitrarily |
| Multiple callers compute and display results | **Centralize Decision + DTO/Projection** | Callers only need outcomes | Making UI the decision authority |
| Rule depends on data across multiple aggregates | **Domain Service/Policy** | Does not belong to a single entity | God Service or service knowing everything |
| Conditions share syntax yet differ semantically | **Keep separate, name by domain** | Different owner, unit, timing, or scope | Merging merely to reduce lines |
| Copies across legacy layers | **Compatibility Adapter + Migration** | Public APIs need phased transition | Keeping wrappers indefinitely |
| Policy has multiple versions | **Versioned Policy/Configuration** | Needs audits, effective dates, and rollback | Failing to save applied version on finalized results |

There is no requirement that all logic live inside a class. A **pure function** can be the best decision home; a **domain service** fits when coordinating multiple inputs; a **policy config** fits when business needs independent updates. Technique should follow ownership, not a preference for creating classes.

## 13. Measuring the reduction in Shotgun Surgery

After refactoring, do not merely report "removed 40 duplicate lines." Evaluate by **change scope and dispersion defects**.

| Metric/evidence | Before refactoring | Target after refactoring | Limitation |
| --- | --- | --- | --- |
| Places deciding free shipping | Multiple callers | One authoritative policy | UI may render projected estimates, never as final authority |
| Production files edited when threshold changes | Cart, checkout, banner, email | Policy/config and needed boundaries | Docs/migrations may still be needed |
| Repeated `if` branches across consumers | Many places | Consumers use result | No need to delete presentation conditions |
| Bugs from cart/checkout price drift | Possible | Reduced via single policy/version | Must observe production data |
| Co-change across files | Edited together for one rule | Co-change concentrated on owner | Correlation does not prove causation |
| Test fixtures duplicating the rule | Many tests hardcode threshold | Centralized policy tests, consumer contract tests | Integration tests still required |
| Policy version field on orders | Possibly missing | Snapshot/version present when audits need it | Not every rule needs persisted versions |
| Places reading dynamic config | Many places | One place resolves policy snapshot | Cache/refresh still needs testing |

### 13.1. Using change history

Pick several recent PRs related to thresholds or fee schedules:

- Which files changed together?
- Were any spots missed and fixed later in hotfixes?
- Which tests repeated the same conditions?
- Did a policy change force UI/backend/reporting to release in lockstep?
- Were there incidents from preview and checkout using different versions?

After centralizing, monitor the next few changes to verify **the number of edit sites actually drops**. Never conclude from a single refactoring PR alone.

### 13.2. Do not optimize file count at all costs

A policy change may legitimately update policy, tests, API schema, and migrations. The goal is not forcing every PR to touch one file. The goal is **not forcing consumers to re-edit the same decision** or manually sync multiple copies.

## 14. Practice scenarios

### Scenario A — Free-shipping threshold repeated in four places

Cart, checkout, banner, and email all contain `subtotal >= 300_000`. After a threshold change, one file still holds the old number.

**Hint:** centralize the decision in shipping policy, have cart/checkout consume quotes, banner read eligibility, and email read finalized snapshots. Test exact threshold and right below threshold.

### Scenario B — Two equal numbers with different owners

Free shipping and voucher eligibility both equal 300,000 VND. The team proposes a shared `MINIMUM_ORDER_VND`.

**Hint:** verify owners, pre- vs. post-voucher subtotal, scope, and timing. If semantics differ, keep separate constants despite equal current values.

### Scenario C — Only the constant was consolidated

All modules import `FREE_SHIPPING_THRESHOLD`, yet each still writes its own `zone`, `speed`, and subtotal condition.

**Hint:** literal duplication fell, yet the business decision remains dispersed. Move both conditions and fee-schedule selection into the authoritative policy; callers use the outcome.

### Scenario D — Old email changes fee when config changes

An email is regenerated from order ID months later, executes the new policy, and displays a fee different from what was paid.

**Hint:** read the finalized snapshot containing fee, policy version, and audit facts. If snapshots are missing, migration requires an approved rule; never run the current policy to guess history.

### Scenario E — UI and backend import the same package

Frontend and backend both call `quoteShipping()`; a user tampers with the request to send fee 0.

**Hint:** the backend must fetch authoritative subtotal and recalculate/verify the quote. Shared packages help preview and contract consistency, never replacing server-side validation.

### Scenario F — Policy varies by tenant

Tenant A gets free shipping from 300,000 VND; tenant B from 500,000 VND. The team proposes a global constant.

**Hint:** this is scoped configuration. Build a policy config with tenant, version, effective date, validation, and owner; snapshot the applied policy onto quote/order. Never store `currentTenant` mutably on a singleton.

### Scenario G — Same condition, different measured quantity

One module checks subtotal before voucher, another after voucher. Both use `>= 300_000`.

**Hint:** determine the exact specification and name quantities explicitly. Do not merge functions until confirming both quantities and timings are equivalent.

### Scenario H — An oversized policy manager

`PricingManager` holds shipping, vouchers, tax, membership, loyalty, and payment; every change edits the same class.

**Hint:** centralize by bounded context and owner. Separate shipping policy from vouchers/tax; share only genuine value types or common utilities.

### Scenario I — Fee schedule changes by effective date

New shipping rates start on the first of the month; orders placed earlier must keep old rates.

**Hint:** policy version/effective date must resolve by business timestamp. Persist snapshots on orders and test orders both before and after the effective date.

### Scenario J — A similar condition purely for display

Banner wants to show "Spend 50,000 VND more for free shipping," yet must not compute the threshold itself because it varies by tenant.

**Hint:** the API can return `remainingAmountVnd` or eligibility facts calculated by the policy. UI only formats and displays. Ensure the amount uses the right subtotal and version.

### Scenario K — Two truly independent promotions

Standard local shipping is free; a separate campaign grants VIP members free shipping in all zones with a different budget and end date.

**Hint:** do not force them into one confusing general condition. Keep two independent policies and let a use case apply them in business-confirmed precedence/order. Test conflicts and stacking explicitly.

## 15. Review checklist before removing duplicates

- [ ] Listed all locations containing related **constants, conditions, and rules**.
- [ ] Verified whether copies share **semantics, units, scope, and timing**.
- [ ] Identified the authoritative owner and data source for the rule.
- [ ] Distinguished **Duplicate Code** from **Shotgun Surgery** using a concrete change scenario.
- [ ] Determined which consumers need **decisions** vs. only **outcomes to display/record**.
- [ ] Placed the rule in the domain policy, service, or config with proper responsibility.
- [ ] Avoided merging equal numbers with different reasons to change into one shared constant.
- [ ] Defined units, valid ranges, boundary conditions, and rounding rules.
- [ ] Added tests below threshold, at threshold, above threshold, and across zone/speed variants.
- [ ] Verified callers do not re-implement conditions after constants were consolidated.
- [ ] Kept backend as the authoritative source when finalizing transactions.
- [ ] Distinguished active policy from historical snapshots and applied versions.
- [ ] Checked config versioning, effective dates, and cache/refresh if policies update dynamically.
- [ ] Preserved public APIs or defined an explicit compatibility/migration plan.
- [ ] Verified no God Module, God Service, global mutable state, or Middle Man was created.
- [ ] Checked co-change, edited file counts, and real bugs over subsequent changes.

### Key takeaway

**Shotgun Surgery happens when a decision changes in one place while update responsibilities are dispersed across many other places.** Find duplicated constants, conditions, and rules; verify they truly share semantics, owner, and timing; then centralize **the decision** inside an authoritative policy. Cart and checkout can share quoting, the banner displays eligibility, and historical emails read finalized snapshots. Never just move numbers into a constants file, never merge rules with different owners, and never let the frontend become the source of truth. Verify with **threshold tests, contracts, version snapshots, co-change history, and the edit footprint of subsequent changes**. Good refactoring makes business changes easier to manage while keeping every consumer's contract intact.

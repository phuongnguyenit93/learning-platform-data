# Considering Moving Data Instead of Only Moving the Method

A method that heavily uses fields of another object is often suspected of **Feature Envy**: behavior appears more "interested" in data elsewhere than in its own class's data. The common reflex is **Move Method**—relocating the method into the class holding the most frequently read fields. Yet that reflex can be wrong: the method may belong to an **independent policy**, require data from multiple objects, or perform I/O that does not belong inside an entity. In such cases, **moving data to its proper owner**, **passing a meaningful snapshot**, or **adjusting data boundaries** can be clearer and safer than moving the method.

This lesson belongs to the **Misplaced Behavior** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them with context, tests, and metrics, and choose suitable refactoring techniques instead of editing mechanically. In this lesson, the central question is:

> **When behavior needs substantial data from elsewhere, is the behavior in the wrong place, or are the data itself, its lifecycle, and the interface supplying it in the wrong place?**

We will distinguish **Move Method**, **Move Field**, **elevating data into a value object/snapshot**, **passing data across boundaries**, and **keeping a domain service or adapter** when appropriate. The goal is not cramming every formula into one class, but placing ownership where **invariants, decisions, and sources of truth** belong.

## 1. Why Field Access Count Alone Cannot Decide Move Method

Consider a shipping fee calculation taking an order:

~~~ts
function shippingFeeCents(
  order: Order,
  speed: DeliverySpeed
): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  if (
    order.destinationZone === "local" &&
    speed === "standard" &&
    subtotal >= 10_000
  ) {
    return 0;
  }
  return speed === "express" ? 1_800 : 500;
}
~~~

This function reads several fields of `Order`, yet we **cannot immediately conclude** that the whole function should become `Order.shippingFeeCents()`. Consider:

- Shipping fees change according to **carrier policies**, not the lifecycle of order data.
- One order may need quotes for multiple delivery options; placing rate formulas and tables inside `Order` forces the entity to know multiple strategies.
- Fees can depend on zone configs, policy versions, effective dates, or external services.
- Behavior here consumes order data, yet the **pricing decision owner** may be `ShippingPolicy`.

This short snippet only illustrates ownership separation; fees in the final branch do not capture every zone and delivery method. A complete example will be built in the following sections.

### 1.1. Look at "Reasons to Change," Not Only Fields Read

| Question | If Answer Leans Toward Data Object | If Answer Leans Toward Policy / Service |
| --- | --- | --- |
| Who owns the invariant being checked? | Entity/aggregate must protect its own state | Rule depends on external policies or data |
| When does the rule change? | When the entity's lifecycle/concept changes | When rates, taxes, campaigns, or external systems change |
| Are multiple objects needed for the decision? | Mainly internal data of one entity | Multiple aggregates, policy versions, configs, or ports |
| Is there I/O, retries, transactions, or access control? | Generally should not be placed directly inside entity | Orchestrated at application/integration layer |
| Can the method run on an immutable snapshot? | Can be a domain method or pure function | Can be a domain service/policy taking value objects |
| If moved, how does coupling change? | Fewer state-mutation sites and clearer invariants | Risks forcing the entity to import frameworks, rate tables, or SDKs |

A count like "7 reads on `order`, 1 read on `this`" helps spot Feature Envy candidates, **not serve as an automatic rule to move the method**.

### 1.2. Three Questions to Separate

**(1) Who owns the data?** For instance, must a confirmed order's shipping address belong to an order snapshot, or be read from the customer's live profile?

**(2) Who decides?** For example, does the rate table belong to an independent shipping policy or to an order's intrinsic invariant?

**(3) Who orchestrates?** For example, once the fee is computed, who persists the quote, processes payment, and emits events?

A sound design may involve three distinct owners. Simply because `ShippingPolicy` reads `Order.destinationZone` does not mean the policy belongs inside `Order`.

## 2. "Moving Data" Has Multiple Meanings

The phrase "moving data" in refactoring is easily conflated. Clarify whether you are **transferring ownership**, **passing values across a boundary**, or **snapshotting data at a point in time**.

| Technique or Change Direction | Primary Change | Example | What to Check |
| --- | --- | --- | --- |
| **Move Field** | Change which class owns a field | `destinationZone` leaves calculator to join `ShippingQuote` | Lifecycle, invariants, and old callers |
| **Introduce Parameter Object** | Group parameters sharing one context into a named object | `ShippingQuoteInput` holding zone, speed, order value | Avoid creating vague "data bags" and new coupling |
| **Preserve Whole Object** | Pass a meaningful object instead of splitting primitives | Pass `ShippingAddress` instead of `country, region, postalCode` | Pass only what fits the boundary; avoid exposing excessive state |
| **Snapshot / Value Object** | Capture needed values and keep them consistent within a use case | Selected shipping zone for quote v3 | Behavior differs if previously reading "live" data |
| **Data Transfer / Adapter** | Translate validated data into domain/policy inputs | From API DTO to `ShippingQuote` | Units, normalization, privacy, and versioning |
| **Move Method** | Relocate execution logic to the behavior's rightful owner | `order.confirm()` protects status | Avoid pulling I/O and backward dependencies into entity |
| **Extract Domain Service / Policy** | Keep decision in an independent component | `ShippingPolicy.feeFor(quote)` | Who holds versions, state, and source of truth |

**Move Field** changes **data ownership**. **Passing a DTO or snapshot** does not necessarily change original ownership; it may simply create a **copy serving a single decision**. These two affect contracts and maintainability in very different ways.

### 2.1. Moving Data Does Not Mean Endless Copying

Consider:

~~~ts
function calculateFee(
  zone: string,
  tier: string,
  subtotalCents: number,
  delivery: string
): number {
  // Fee rules...
  return 0;
}
~~~

Four primitive parameters make it easy for callers to swap argument order or units. A `ShippingQuoteInput` with named fields and types helps. However, piling on `ShippingContextManager`, `ShippingContextFacade`, and `ShippingInputWrapper` just forwarding to each other is **low-value indirection**, not improved ownership.

If a policy only needs `destinationZone` and `subtotalCents`, do not pass the entire `Customer` object containing email, phone number, and sensitive profile fields just to avoid typing two parameters.

## 3. Diagnosis: Move Method or Move Data?

Suppose `OrderManager` reads `order.status`, `order.lines`, and `order.paymentState` to assign `status = "confirmed"`. If the rule "an order can only be confirmed when conditions hold" is an **order invariant**, `Move Method` or creating `Order.confirm()` may be right. Especially if multiple callers assign `status` directly, this also signals Data Class.

Conversely, suppose `ShippingPolicy` reads `order.destinationZone`, `order.lines`, and a regional rate table. If the rate table is managed independently, it may be better to:

1. Keep **shipping data** on `Order` or `ShippingQuote` matching its lifecycle.
2. Pass a **meaningful snapshot** to `ShippingPolicy`.
3. Keep the **fee-deciding method** inside the policy.
4. Keep order saving, carrier calls, and notifications in the appropriate use case.

### 3.1. Initial Decision Matrix

| Signal | Priority Investigation Direction | Why |
| --- | --- | --- |
| External method directly mutates multiple entity fields to protect an invariant | **Move Method / Encapsulate Field** | Entity needs control over state-transition paths |
| A field lives in a shared service despite having per-order or per-request lifecycle | **Move Field / move into scoped context** | Data outlives its true owner |
| Multiple primitives consistently travel together in one use case | **Introduce Parameter Object** | Expresses inputs clearly and prevents unit/order mistakes |
| Calculation depends on an independently changing policy | **Keep domain service/policy**, pass named inputs | Avoids coupling policy dependencies into entity |
| Method both decides and writes DB / calls network | **Separate decision from orchestration/I/O** | Avoid pushing side effects into invariant-holding objects |
| Historical transaction value read from live customer profile | **Capture transaction-scoped snapshot** | Prevents historical data from "drifting" on later edits |
| Two business domains merely share similar data shapes | **Keep independent ownership** | Same shape does not imply same reason to change |

These are **heuristics**, not a formula with pre-cooked answers. Always check callers, contracts, bug history, and tests before changing design.

## 4. Running Example: Shipping Zone Misplaced Inside Calculator

Suppose a retail application has an **order draft** `OrderDraft` with an ID and line items. Shipping fee rules:

- **Zone:** `local` or `remote`.
- **Speed:** `standard` or `express`.
- **Subtotal:** total cents of the line items.
- Domestic (`local`) standard shipping is free if subtotal is **at least 10,000 cents**.
- Otherwise: local standard **500 cents**, local express **1,800 cents**, remote standard **2,500 cents**, remote express **4,200 cents**.

Unit prices are non-negative integers and quantities are positive integers; all additions/multiplications lie within JavaScript's safe integer range. Data is validated at the boundary before entering the illustrative calculation. Taxes, multiple currencies, weight surcharges, and time-varying rates are out of scope here.

### 4.1. Initial Data Types

~~~ts
// shipping-types.ts
export type ShippingZone = "local" | "remote";
export type DeliverySpeed = "standard" | "express";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type OrderDraft = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;

export function subtotalCents(
  lines: readonly OrderLine[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
}
~~~

`OrderDraft` does not contain a shipping zone. Instead, a calculator is instantiated with the zone, as though it were configuration of the calculator itself.

### 4.2. Before: Per-Quote Data Held Inside the Calculator Object

~~~ts
// shipping-before.ts
import {
  type DeliverySpeed,
  type OrderDraft,
  type ShippingZone,
  subtotalCents,
} from "./shipping-types";

export class ShippingCalculatorBefore {
  constructor(
    private readonly destinationZone: ShippingZone
  ) {}

  feeFor(
    draft: OrderDraft,
    speed: DeliverySpeed
  ): number {
    const subtotal = subtotalCents(draft.lines);

    if (
      this.destinationZone === "local" &&
      speed === "standard" &&
      subtotal >= 10_000
    ) {
      return 0;
    }

    if (this.destinationZone === "local") {
      return speed === "express" ? 1_800 : 500;
    }
    return speed === "express" ? 4_200 : 2_500;
  }
}

export function quoteShippingBefore(
  draft: OrderDraft,
  zone: ShippingZone,
  speed: DeliverySpeed
): number {
  // Public API in example receives zone separately on each call.
  return new ShippingCalculatorBefore(zone).feeFor(
    draft,
    speed
  );
}
~~~

This design **can run fine** when a fresh calculator is created per quote. However, `destinationZone` has a **per-quote/per-order lifecycle**, not the durable lifecycle of a *fee-calculation algorithm*.

If a developer reuses a calculator instance across orders:

~~~ts
const localCalculator = new ShippingCalculatorBefore("local");

const orderA: OrderDraft = {
  id: "A",
  lines: [{ unitPriceCents: 4_000, quantity: 1 }],
};
const orderB: OrderDraft = {
  id: "B",
  lines: [{ unitPriceCents: 12_000, quantity: 1 }],
};

localCalculator.feeFor(orderA, "standard"); // 500.
localCalculator.feeFor(orderB, "standard"); // 0.
~~~

If order B actually ships `remote`, the last line computes in the **wrong context**: the caller has no way to pass B's true zone because the zone is baked into the instance. This signals misplaced **data boundaries**, not necessarily a reason to move `feeFor` into `OrderDraft`.

### 4.3. Diagnosing Responsibilities

| Component | What It Holds or Does Now | What Should It Own? |
| --- | --- | --- |
| `OrderDraft` | ID and line items | Current data of the draft order |
| `ShippingCalculatorBefore` | Zone of a single quote + fee formula | Fee rules; **should not retain per-quote zone** if calculator can be reused |
| Entry function `quoteShippingBefore` | Accepts `draft`, `zone`, `speed` | Data-passing boundary and preserves existing caller signature |
| Shipping policy | Thresholds and fee tiers | Single source of truth with versions/owners as rules grow complex |

**Likely flaw in the current design:** the constructor mixes **quote-scoped data** into an object easily mistaken for a **reusable policy**. A clean refactoring moves the zone into **`ShippingQuote`**, keeping the fee method in the policy.

## 5. After Refactoring: Move Data into Snapshot, Keep Method in Policy

Instead of a calculator holding `destinationZone`, we create a **meaningful input value** for a fee decision, containing order ID, shipping zone, and line items snapshotted at quote time. `ShippingPolicy` receives this value and the delivery speed.

### 5.1. TypeScript: One Clear Data Source and One Pure Policy

~~~ts
// shipping-after.ts
import {
  type DeliverySpeed,
  type OrderDraft,
  type OrderLine,
  type ShippingZone,
  subtotalCents,
} from "./shipping-types";

export type ShippingQuote = Readonly<{
  orderId: string;
  destinationZone: ShippingZone;
  lines: readonly OrderLine[];
}>;

export function createShippingQuote(
  draft: OrderDraft,
  destinationZone: ShippingZone
): ShippingQuote {
  // Flat data: copy each line and array;
  // do not retain mutable references from caller.
  const copiedLines = Object.freeze(
    draft.lines.map((line) => Object.freeze({ ...line }))
  );
  return Object.freeze({
    orderId: draft.id,
    destinationZone,
    lines: copiedLines,
  });
}

export class ShippingPolicy {
  feeFor(
    quote: ShippingQuote,
    speed: DeliverySpeed
  ): number {
    const subtotal = subtotalCents(quote.lines);

    if (
      quote.destinationZone === "local" &&
      speed === "standard" &&
      subtotal >= 10_000
    ) {
      return 0;
    }

    if (quote.destinationZone === "local") {
      return speed === "express" ? 1_800 : 500;
    }
    return speed === "express" ? 4_200 : 2_500;
  }
}

// Compatibility adapter: still three arguments returning a number.
export function quoteShippingAfter(
  draft: OrderDraft,
  zone: ShippingZone,
  speed: DeliverySpeed
): number {
  const quote = createShippingQuote(draft, zone);
  return new ShippingPolicy().feeFor(quote, speed);
}
~~~

Here **`feeFor` stays on `ShippingPolicy`** because fee tiers and thresholds belong to the shipping policy. What moved is the **shipping zone**, from calculator instance state into part of the **decision's input**.

`ShippingQuote` also answers: "which **zone** and **line items** did this calculation use?" It is a meaningful domain value, not an empty intermediary class added just to multiply objects.

### 5.2. Benefits to Ownership and Reusability

- A `ShippingPolicy` instance **carries no zone state from previous requests**, so it can be reused across different quotes without context leakage.
- `destinationZone` appears directly on **`ShippingQuote`**, which describes a decision with concrete inputs.
- Copied line items keep quote data **safe from external mutation through input aliases** within the example's flat data types.
- `quoteShippingAfter` preserves an equivalent synchronous signature to `quoteShippingBefore` for callers using the single-call entry point.
- Later, if you need to compare two delivery speeds for the same quote, the same `ShippingQuote` can be passed to the policy with `"standard"` or `"express"`.

### 5.3. What Is **Not** Yet Proven?

The new version does not automatically prove:

- Shipping fees are business-accurate across all countries/currencies;
- Rate tables are versioned and updated on schedule;
- `ShippingQuote` is hydrated solely from trusted, authorized sources;
- No legacy consumer depends on `ShippingCalculatorBefore` as a published API;
- The zone captured in a quote is always the final zone at order confirmation;
- Data is immutable across all runtime scenarios if callers cast types or introduce nested objects.

In this example, `Readonly` helps at compile time; shallow `Object.freeze` covers the quote, array, and each line containing only primitives. `Object.freeze` is not a general solution for `Date`, `Map`, class instances, or deeply nested structures.

### 5.4. Flow After Placing Data and Policy Properly

~~~mermaid
flowchart TD
    A["Caller / Checkout"] -->|"draft + properly scoped zone"| B["createShippingQuote"]
    B -->|"snapshot: zone + lines"| C["ShippingQuote"]
    C --> D["ShippingPolicy.feeFor"]
    E["deliverySpeed"] --> D
    D --> F["feeCents"]
    F --> G["Application use case: display or lock fee"]
    G --> H["Persist snapshot when transaction is confirmed"]
~~~

The key distinction is that **the policy has read access** to make a decision, yet **does not own per-order data**, and the **use case** decides whether to lock, persist, or publish the result.

## 6. Testing Behavior Preservation Before and After

When moving where data is held, protect the **outputs, data sources, versions, and side effects** observed by consumers. For this pure formula, write a test matrix covering both value ranges and boundaries.

### 6.1. Vitest Suite for Fee Tiers

Assuming `shipping-types.ts`, `shipping-before.ts`, and `shipping-after.ts` are saved side by side:

~~~ts
// shipping.test.ts
import { describe, expect, it } from "vitest";
import { quoteShippingBefore } from "./shipping-before";
import {
  ShippingPolicy,
  createShippingQuote,
  quoteShippingAfter,
} from "./shipping-after";
import {
  type DeliverySpeed,
  type OrderDraft,
  type ShippingZone,
} from "./shipping-types";

const draft: OrderDraft = {
  id: "order-1",
  lines: [{ unitPriceCents: 1_000, quantity: 5 }],
};

const scenarios: Array<{
  zone: ShippingZone;
  speed: DeliverySpeed;
  subtotalCents: number;
  expectedFeeCents: number;
}> = [
  {
    zone: "local",
    speed: "standard",
    subtotalCents: 9_999,
    expectedFeeCents: 500,
  },
  {
    zone: "local",
    speed: "standard",
    subtotalCents: 10_000,
    expectedFeeCents: 0,
  },
  {
    zone: "local",
    speed: "express",
    subtotalCents: 20_000,
    expectedFeeCents: 1_800,
  },
  {
    zone: "remote",
    speed: "standard",
    subtotalCents: 20_000,
    expectedFeeCents: 2_500,
  },
  {
    zone: "remote",
    speed: "express",
    subtotalCents: 20_000,
    expectedFeeCents: 4_200,
  },
];

describe("shipping fee after moving data", () => {
  for (const scenario of scenarios) {
    it(
      "preserves fee for zone " + scenario.zone +
      ", speed " + scenario.speed +
      ", subtotal " + scenario.subtotalCents,
      () => {
        const input: OrderDraft = {
          id: "test",
          lines: [{
            unitPriceCents: scenario.subtotalCents,
            quantity: 1,
          }],
        };

        expect(
          quoteShippingAfter(
            input,
            scenario.zone,
            scenario.speed
          )
        ).toBe(scenario.expectedFeeCents);

        expect(
          quoteShippingBefore(
            input,
            scenario.zone,
            scenario.speed
          )
        ).toBe(scenario.expectedFeeCents);
      }
    );
  }

  it("one policy evaluates different zones without leaking state", () => {
    const policy = new ShippingPolicy();
    const local = createShippingQuote(draft, "local");
    const remote = createShippingQuote(draft, "remote");

    expect(policy.feeFor(local, "standard")).toBe(500);
    expect(policy.feeFor(remote, "standard")).toBe(2_500);
    expect(policy.feeFor(local, "standard")).toBe(500);
  });
});
~~~

Boundary tests prevent accidentally altering `>=`; the local → remote → local test proves a reused policy retains no zone state from prior calls. Still, comparing two versions for equal outputs **does not prove the original policy was right**—you still need independent expected values from verified requirements.

### 6.2. Testing Ownership: Mutating Input Data Does Not Affect Snapshot

~~~ts
import { expect, it } from "vitest";
import {
  ShippingPolicy,
  createShippingQuote,
} from "./shipping-after";
import { type OrderDraft } from "./shipping-types";

it("created quote does not change when caller mutates lines", () => {
  const lines = [
    { unitPriceCents: 1_000, quantity: 5 },
  ];
  const original: OrderDraft = {
    id: "order-2",
    lines,
  };
  const quote = createShippingQuote(original, "local");
  const policy = new ShippingPolicy();

  expect(policy.feeFor(quote, "standard")).toBe(500);

  // External code mutates the order draft's data.
  lines[0].quantity = 20;
  lines.push({ unitPriceCents: 1_000, quantity: 1 });

  expect(policy.feeFor(quote, "standard")).toBe(500);
  expect(quote.lines).toHaveLength(1);
});
~~~

This tests the **snapshot semantics** of `ShippingQuote`. It does not itself prove another database transaction cannot alter prices or addresses; when locking fees, systems may still need **version tokens, transactions, optimistic locking, or policy re-evaluation**.

### 6.3. Testing Caller Contracts

When `quoteShippingBefore` is a **public API used by other packages**, you cannot simply delete its name and replace it with `quoteShippingAfter` and call it internal refactoring. Keep an adapter with the **exact export name, types, parameter order, sync/async signature, and error behavior** until a versioning plan retires it.

Checklist:

| Contract Surface | Before | Desired After |
| --- | --- | --- |
| Inputs | `draft, zone, speed` | Preserved on legacy facade |
| Output | Synchronous cents integer | Synchronous cents integer, not turned into a Promise |
| Below/at threshold cases | Per current policy | Results preserved |
| Exported class methods | `ShippingCalculatorBefore` might be used directly | Audit consumers before removing/deprecating |
| Domain snapshot | Previously no `ShippingQuote` object | Named internal boundary added without forcing old callers to adopt it |
| Validation and errors | Depends on existing boundary | Do not silently add or alter contract |

In the snippet, `quoteShippingAfter` is named for easy side-by-side comparison. In a real codebase, a compatibility facade normally **keeps the legacy public name** and swaps its internal implementation; contract tests should invoke the consumer's exact entry point.

## 7. Two Very Different Changes: Passing a Snapshot vs. Transferring Field Ownership

The example above moved `destinationZone` from the calculator into a **transient quote value**. Yet there is a larger decision: **where should a confirmed order store its shipping zone?**

### 7.1. Before: Always Reading the Current Zone on Customer Profile

~~~ts
type CustomerProfile = {
  id: string;
  currentShippingZone: ShippingZone;
};

function quoteForCustomer(
  draft: OrderDraft,
  customer: CustomerProfile,
  speed: DeliverySpeed
): number {
  return quoteShippingAfter(
    draft,
    customer.currentShippingZone,
    speed
  );
}
~~~

If `customer.currentShippingZone` changes between two calls, the result changes. For **live quoting**, this can be right if business rules expect reading the latest choice.

### 7.2. Upon Order Confirmation: Zone Must Be an Order Snapshot

~~~ts
type ConfirmedShipment = Readonly<{
  orderId: string;
  destinationZone: ShippingZone;
  shippingFeeCents: number;
  policyVersion: string;
}>;
~~~

A confirmed order may need to persist **locked shipping zone, locked fee, and policy version**. Later edits to the customer's profile must never silently alter historical shipment data.

Moving `destinationZone` from `CustomerProfile` onto a **confirmed shipment record** can be the right ownership decision, yet it is **not strictly behavior-preserving** compared to always reading `currentShippingZone`. This is a **temporal/snapshot semantics change**, requiring contract sign-off and historical data tests.

**Distinguish clearly:**

- **Behavior-preserving refactoring on current calls:** passing `zone` via `ShippingQuote` while still selecting the zone from the live source at call time.
- **Intentional business change:** after confirmation, reading the zone persisted on the shipment rather than the changing zone on the customer's profile.

Do not label both "behavior-preserving Move Field" merely because the fee formula looks identical.

### 7.3. Questions for a True Move Field

Before moving a field between two classes:

1. **Which lifecycle does the data belong to?** Customer, order, shipment, transaction, or request?
2. **Who creates and updates the value?** Are callers using public setters?
3. **Who is responsible for validation?** Does the field have invariants tied to other state?
4. **Copy or reference?** Is a snapshot needed to prevent aliasing?
5. **Must one source of truth be maintained during migration?** If the field exists in both places temporarily, how do they stay in sync?
6. **Do persisted data and serializers change?** Do ORM/JSON/DB schemas and event consumers depend on the old field?
7. **Are there versions or effective timestamps?** Especially for pricing, taxes, addresses, and policies.

If two fields across two classes share a name yet **differ in meaning and lifecycle**, merging them just to eliminate Duplicate Code can corrupt historical records.

## 8. Another Example: Move Currency to Invoice, Not Formatter to Domain

Consider a `ReceiptFormatter` converting an amount into a display string. It takes an `Invoice` yet holds `currency` in its constructor:

~~~ts
// receipt-before.ts
type Currency = "USD" | "VND";

type InvoiceBefore = Readonly<{
  id: string;
  totalMinorUnits: number;
}>;

class ReceiptFormatterBefore {
  constructor(private readonly currency: Currency) {}

  render(invoice: InvoiceBefore): string {
    return invoice.totalMinorUnits.toString() +
      " " + this.currency;
  }
}
~~~

If each issued invoice has its **own finalized currency**, currency is **data of the invoice**, not stable state of a reusable formatter. Moving `render` into `Invoice` would couple domain to presentation rules, locales, fonts, PDF rendering, or UI. An alternative:

~~~ts
// receipt-after.ts
type Currency = "USD" | "VND";

type Invoice = Readonly<{
  id: string;
  totalMinorUnits: number;
  currency: Currency;
}>;

class ReceiptFormatter {
  render(invoice: Invoice): string {
    return invoice.totalMinorUnits.toString() +
      " " + invoice.currency;
  }
}
~~~

**Presentation** behavior remains in the formatter; **document currency** travels with the invoice. This is a clear example of **Move Field instead of Move Method**.

These render snippets use `toString` and concatenate the currency symbol solely to illustrate ownership; **they are not complete currency formatters**. USD and VND represent minor units differently, so real applications must use a proper `Money` model, rounding rules, and tested locales.

### 8.1. Why "Where Currency Lives" Matters

If the renderer is reused to print a USD invoice followed by a VND invoice, a constructor holding the first currency causes the next render to display the wrong currency. If old invoices do not store currency and always fall back to today's default currency, a config change corrupts historical records.

However, if `currency` is actually a **user's display currency preference** (e.g., picking a temporary conversion unit in a dashboard), it belongs in `PresentationPreferences` or `CurrencyConversionContext`, **not as a fixed field on invoice**. A solution right for "document currency" can be wrong for "viewer's preferred display currency."

This is why **data semantics and reason to change** matter more than the syntactic location of a read.

## 9. Cases Where Move Method Is Better Than Move Field

Do not swing to the opposite extreme of "always move data, never move methods." Some behaviors clearly belong to the **invariants of the state-owning object**.

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

class OrderData {
  constructor(
    public status: OrderStatus,
    public readonly lineCount: number
  ) {}
}

class ConfirmOrderServiceBefore {
  confirm(order: OrderData): void {
    if (order.status !== "draft" || order.lineCount === 0) {
      throw new Error("Cannot confirm order");
    }
    order.status = "confirmed";
  }
}
~~~

If another caller can directly execute `order.status = "confirmed"`, the invariant is bypassed. An entity exposing `confirm()` while hiding its status field is better:

~~~ts
class Order {
  private status: OrderStatus = "draft";

  constructor(private readonly lineCount: number) {
    if (!Number.isSafeInteger(lineCount) || lineCount < 0) {
      throw new Error("Invalid line count");
    }
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "draft" || this.lineCount === 0) {
      throw new Error("Cannot confirm order");
    }
    this.status = "confirmed";
  }
}
~~~

Here **Move Method / Encapsulate Field** fits because `confirm` directly protects `Order`'s state and invariants. Moving `status` into `ConfirmOrderService` would tear the order's state away from its real owner.

Still, `confirm()` only protects one in-memory instance. When two requests update the same order in the database, you still need **transactions, optimistic locking, or equivalent concurrency control** at the persistence boundary.

### 9.1. Distinguishing Domain Methods from Application Orchestration

If confirmation also calls a payment gateway, reserves inventory, writes the order, and publishes events, **I/O orchestration** still belongs in an application service or workflow; do not move all of it into `Order.confirm()` just because it is called from one place.

One clean split:

~~~text
ConfirmOrderUseCase
  ├─ load Order from repository
  ├─ gather required external facts
  ├─ order.confirm()             # internal invariant
  ├─ repository.save(order)      # persistence
  └─ publish event per contract  # integration
~~~

In real systems, design atomicity, outbox, idempotency, and failure policies properly. The diagram allocates responsibilities without automatically guaranteeing cross-system transactions.

## 10. When Should You Only Pass Data Across a Boundary Without Changing Ownership?

Sometimes a calculation already lives properly in a policy, yet takes too many parameters because callers repeatedly invoke getters on another entity:

~~~ts
// Version passing scattered primitives.
function deliveryEstimate(
  zone: ShippingZone,
  speed: DeliverySpeed,
  weightGrams: number,
  subtotalCents: number
): number {
  // Illustrative calculation...
  return 0;
}
~~~

A `DeliveryEstimateInput` with named fields and units can be clearer:

~~~ts
type DeliveryEstimateInput = Readonly<{
  zone: ShippingZone;
  speed: DeliverySpeed;
  weightGrams: number;
  subtotalCents: number;
}>;

function deliveryEstimate(
  input: DeliveryEstimateInput
): number {
  // Apply separately defined policy.
  return 0;
}
~~~

These two snippets illustrate **API shape** only, so `return 0` is not a shipping-fee algorithm. The takeaway is that **data needed for a decision is named and passed explicitly**, rather than moving the entire behavior onto whichever object holds the fields.

### 10.1. When Is Introduce Parameter Object Valuable?

- A group of inputs is consistently used together for the same use case.
- Fields carry meaningful units that need clarity: `weightGrams`, `subtotalCents`.
- Multiple methods share the same **decision context**, where passing separate arguments is error-prone.
- Input data needs versioning or snapshotting for audits and tests.
- Fields must be validated under one unified contract.

**Risk:** a `GenericContext` with 40 fields passed freely across services turns into a **hand-passed global data object**. A parameter object should be **small, domain-meaningful, and well-scoped**.

### 10.2. Preserve Whole Object Does Not Mean Passing Whole Aggregates Unconditionally

If a policy needs `ShippingAddress` with country, region, and postal code, passing that whole value object beats splitting three strings. However, passing the **entire `Customer`** with payment profiles and personal details increases coupling and exposes unnecessary data surface.

A practical question: **does the policy caller actually need customer identity, or only normalized shipping facts?** Passing a focused, meaningful value object generally reduces coupling better than passing a whole entity.

## 11. Impact on Cohesion, Coupling, and Reasons to Change

Changing field or method placement should be judged by **cohesion** and **coupling**, not lines of code.

### 11.1. Grouping Data and Behavior by Lifecycle

| Data / Behavior | Typical Natural Lifecycle | Owner to Investigate |
| --- | --- | --- |
| Default email, current contact address | Customer profile | `CustomerProfile` |
| Address chosen for a transaction | Specific quote / order / shipment | `ShippingQuote` or `Shipment` |
| Amount on an issued invoice | Immutable document history | `Invoice` / stored snapshot |
| Active shipping rate table | Policy version | `ShippingPolicy` |
| Date/currency format by viewer locale | Display requirement | Presenter/formatter |
| Order status-transition checks | Order lifecycle | `Order` / domain module |
| Calling payment SDK | Provider integration | Adapter / payment port |
| Load → decide → save sequence | Use case / transaction | Application service |

When components with **different reasons to change** are lumped together, you often get:

- **Large Class:** entity housing rate tables, HTML rendering, emails, and SQL.
- **Feature Envy:** external service reaching into entity state to manage invariants.
- **Shotgun Surgery:** policy change forcing edits across many classes because data/logic are scattered.
- **Duplicate Code:** callers re-implementing the same formula.
- **Data Class:** entity reduced to getters/setters while all decisions live outside.

Moving data to the right place can **reduce two kinds of coupling**: the policy no longer holds per-request fields, and callers no longer assemble internal details to run calculations.

### 11.2. Reducing References Alone Does Not Prove Good Design

For example, deleting `ShippingPolicy` and putting fees inside `Order.shippingFeeCents()` makes the method access only fields of its own class. Yet if every rate-table change requires redeploying the domain entity and touching dozens of objects, you have **reduced local Feature Envy while increasing architectural coupling**.

Similarly, moving every field from `Order` into `QuoteCalculator` so the method only reads `this` is a hollow victory: the calculator turns into a **per-request data holder** and breaks order data lifecycles.

## 12. Diagnostic Workflow and Refactoring Selection

~~~mermaid
flowchart TD
    A["Method reads lots of data from another class"] --> B["Identify responsibility, invariants, and reason to change"]
    B --> C{"Does behavior protect entity's internal state?"}
    C -- "Yes" --> D["Consider Move Method + Encapsulate Field"]
    C -- "No" --> E{"Is method a policy, presenter, or I/O boundary?"}
    E -- "Yes" --> F["Keep behavior with rightful owner"]
    E -- "Unclear" --> G["Analyze data, side effects, consumers, and history"]
    G --> F
    F --> H{"Does data have the wrong owner/lifecycle?"}
    H -- "Yes" --> I["Move Field or scope-matched snapshot"]
    H -- "No" --> J["Introduce Parameter Object / Preserve Whole Object if helpful"]
    I --> K["Check schema, aliasing, versioning, and contracts"]
    J --> K
    D --> K
    K --> L["Write behavior, invariant, caller, and side-effect tests"]
    L --> M{"Preserves contracts and reduces coupling?"}
    M -- "Yes" --> N["Accept; document clear owner"]
    M -- "No" --> O["Adjust or separate bug fix/migration"]
~~~

### Step 1 — Describe the Symptom with a Concrete Example

For example: "`ShippingCalculator` keeps `destinationZone` in its constructor even though it is per-quote data; callers trying to reuse the calculator across orders apply the wrong zone." This is testable and better than "reads too many fields of another class."

### Step 2 — Trace Data and Behavior Paths

Identify where each field is **created, updated, persisted, and read**. Mark where **business decisions**, **orchestration**, and **data conversions** occur. Inspect callers and runtime boundaries, not just the method body.

### Step 3 — Ask Whether the Field Belongs to Its Holder's Lifecycle

If a variable represents **current request** state yet lives inside a **process-wide singleton**, ownership is wrong. If a field is a **document snapshot** yet pulls from a **live profile**, timing is wrong. If a field is a shared versioned rate table, do not copy the entire table onto every entity without clear need.

### Step 4 — Define Allowed Scope of Change

A change may affect **public APIs, DB schemas, JSON DTOs, event payloads, reflection, identity**, or legacy consumers. Distinguish:

- Internal refactoring preserving outputs and side effects;
- Changing data ownership while keeping compatibility adapters;
- Intentional business changes when capturing snapshots or shifting truth sources;
- Data migrations and contract versioning.

Do not bundle these under one "Move Field" label when they carry different risks.

### Step 5 — Pick the Smallest Technique That Delivers Real Value

| Confirmed Issue | Technique to Consider | Risk When Applying |
| --- | --- | --- |
| External method mutates entity state | Move Method, Encapsulate Field | Pulling I/O or independent policies into entity |
| Per-order field kept in shared service | Move Field to quote/order/snapshot | Confusing live data with locked data |
| Multiple primitives for one decision | Introduce Parameter Object | Creating an overly broad bag/context |
| Operation needs fields sharing an invariant | Preserve Whole Object / value object | Passing overly broad entities, exposing PII |
| Policy needs data from multiple aggregates | Domain Service / Policy + input snapshot | Creating a "God" service and scattering rules |
| Formatting/persistence reads many fields | Keep adapter/formatter in proper layer | Coupling presentation/ORM into domain |
| Multiple callers rebuild same decision | Extract shared policy, test semantics | Merging two policies with distinct reasons to change |

### Step 6 — Migrate Callers Incrementally, Keep Boundaries as Needed

If an old field was public and external consumers use it, keep an adapter/deprecated accessor during migration. Yet if the same data lives in **two writable places**, establish one **source of truth** and sync mechanism; never leave two "temporary" mutable copies around indefinitely.

### Step 7 — Re-Verify After Refactoring

Maintainers should be able to answer:

- Where is the shipping zone sourced from and when is it captured?
- Where do fee tables change?
- If the customer's address changes, do unconfirmed quotes and finalized invoices change?
- Who is allowed to change order status?
- When policies or SDKs change, must domain entities change?

If answers are no clearer than before, relocating data or methods may not have delivered real value.

## 13. Technical Risks When Moving Data

### 13.1. Aliasing and Mutable Data

If `ShippingQuote` holds `draft.lines` directly without copying, callers can mutate quantities after the quote is created, silently altering recalculations. A `readonly OrderLine[]` in TypeScript only restricts operations through that typed reference; **it does not prevent another mutable alias from mutating the data**.

For lines holding only primitives, copying each line suffices in the example. For nested options or special objects like `Date`/`Map`, design proper value objects or defensive copies. Do not use `JSON.parse(JSON.stringify(...))` as a general deep clone for domain data.

### 13.2. Concurrency and Transactions

Snapshotting in a single request stabilizes calculation inputs **in memory**, yet does not resolve conflicts against database writes. One request may read address v1 while another updates address to v2, and the first still persists based on stale data. Version checks, optimistic locking, transactions, or confirmed consistency mechanisms remain necessary.

### 13.3. Mapping and Serialization

Moving a field from `Customer` to `Order` may require column migrations, JSON schema updates, event updates, and ORM mappings. Legacy quotes lacking a zone need an explicit strategy: read historical snapshots, apply approved defaults, or reject incomplete records. **Do not backfill live addresses onto historical records** if doing so alters transaction meaning.

### 13.4. Security and Privacy

Do not pass a full customer profile into a policy solely to read `destinationZone`. Passing more data than needed widens PII exposure and compliance surface. A clean boundary for the policy is a normalized `ShippingZone` resolved by a trusted component.

### 13.5. Performance and Copy Overhead

Creating fresh snapshots on every fee lookup costs $O(n)$ in line count. For small carts this is usually negligible; for massive datasets or hot paths, measure CPU, memory, and allocations. Use **immutable shared values**, copy-on-write, or versioned caches instead of deep-copying everywhere.

Still, dropping snapshots in favor of shared mutable references can cause subtle bugs. Base decisions on **ownership + benchmarks**, not assumptions like "copying is always slow" or "immutability is free."

## 14. Evidence and Metrics to Evaluate Design

| Evidence | What It Helps Answer | Limitation |
| --- | --- | --- |
| **Method–field affinity** | Whose data does the method use most? | Does not infer ownership or independent policies |
| **Direct field write sites** | Are there paths bypassing invariants? | Mappers and migrations may have legitimate write rights |
| **Co-change / commit history** | Does one policy change touch many classes? | Correlation does not prove wrong responsibility |
| **Pass-through fields across layers** | Is data being forwarded through multiple wrappers? | Security/I/O boundaries may still require adapters |
| **Reconfiguration count on shared services** | Is per-request state living on long-lived instances? | Must examine actual DI scopes |
| **A → B → A consistency tests** | Does request B's data alter request A's behavior? | Does not cover all interleavings or storage |
| **Historical data drift bugs** | Are snapshots mixed with live data? | Must identify root cause, not just count bugs |
| **Class size / complexity** | Did Move Method create a Large Class / God Object? | Line count alone does not measure quality |
| **Test / fixture cost** | Does a pure calculation require ORM, HTTP, or DI container? | Integration tests are still needed for real boundaries |
| **Snapshot latency / memory** | Does copying impact real hot paths? | Does not measure design understandability |

A particularly telling metric is **how many places must change for one business reason**. If changing shipping fees touches only `ShippingPolicy` and its tests—instead of `Order`, `Customer`, formatters, and controllers—you have practical evidence of better boundaries.

## 15. Misconceptions to Avoid

**"If a method reads many fields of another class, always Move Method."** No. It may be a formatter, mapper, or policy sitting in the right place.

**"Move a field to whichever class reads it most."** No. That class might be a shared service; putting per-request fields there creates shared mutable state or lifecycle bugs.

**"Moving data does not change logic, so it always preserves behavior."** Not if you switch from live data to snapshots, alter read timing, validation, serialization, or aliasing. Such changes need tests and are sometimes intentional bug fixes or feature changes.

**"Passing the whole entity into a policy is always handier than passing a few fields."** It can create broad coupling and expose sensitive data; pick value objects or input snapshots matching real needs.

**"DTOs with many fields must have many methods."** No. Boundary DTOs can be intentionally passive. Data Class smell occurs when domain invariants **lack a reliable owner**.

**"Move Field means keeping two copies and syncing later."** Dual write sources drift easily; if a transition period is needed, define a clear source of truth and migration/compatibility plan.

**"Immutable snapshots solve concurrency automatically."** No. They fix values for one calculation; transaction conflicts still require storage-level solutions.

**"Keeping methods in the same class as fields is always best design."** Not if doing so couples the entity to external APIs or policies with different reasons to change.

**"Good refactoring reduces class count."** No. Sometimes adding a `ShippingQuote` value object clarifies ownership; sometimes deleting an empty wrapper is right.

## 16. Practice Scenarios

### Scenario A — Order Confirmation Rule Sitting in Controller

A controller reads `order.status`, `order.lineCount`, and assigns `order.status = "confirmed"`. Another batch job performs a similar assignment and once forgot to check for empty orders.

**Question:** Move data or move method?

**Hint:** This is an **order invariant**; prefer creating `Order.confirm()` or a domain module with one guard, while encapsulating fields. Do not move `status` to the controller to be "near the method." Keep DB/transaction orchestration in the use case.

### Scenario B — Formatter Holding Currency in Constructor

`ReceiptFormatter` is reused to render USD and VND invoices, yet currency lives on the formatter instance; output depends on which invoice was rendered first.

**Question / Hint:** If currency is finalized data of the document, move it onto `Invoice` or an invoice snapshot and have the formatter read `invoice.currency`. Do not move HTML/locale formatting into domain just because the formatter reads many fields.

### Scenario C — ShippingPolicy Consuming Full Customer Profile

`ShippingPolicy` accepts `Customer`, reads `customer.profile.contact.address.region` and `customer.addressOverride` solely to compute a zone. It also gains visibility into emails, phone numbers, and unrelated tokens.

**Hint:** A boundary or adapter is responsible for resolving a validated `ShippingZone`; pass `ShippingZone` or `ShippingQuoteInput` to the policy. Do not Move Method onto `Customer`; that couples fee tables to customer profiles.

### Scenario D — Current Address Differs from Locked Address

A system displays last year's orders using the customer's current default shipping address. When the customer edits their address, historical invoices and shipping labels change retroactively.

**Hint:** Distinguish **live profile** from **order/shipment snapshot**. Moving data to a transaction-lifecycle owner makes sense, yet changing historical data sources is a **bug fix and migration**, not pure behavior-preserving refactoring. Test legacy records and confirmation timing.

### Scenario E — Taxes Varying by Policy Version

`Invoice` holds a `TaxCalculator` and calls a tax API on every render. A developer wants to put all tax tables inside `Invoice` because they use many invoice fields.

**Hint:** Invoices should keep **finalized tax amounts and policy versions** per contract; tax calculation rules belong in a separate policy/domain service. Do not pull I/O into entities just to reduce Feature Envy.

### Scenario F — A Generic Context with 45 Fields

A team replaces multiple parameters with `EverythingContext` and passes it through every service. Soon the shipping service reads card data and the payment service modifies shipping zones.

**Hint:** That is an overly broad **data bag**, causing coupling and privacy risks. Split into `ShippingQuoteInput` and `PaymentInput` per use case and data owner. A Parameter Object adds value when it **carries one clear concept**, not when dumping all application state.

### Scenario G — Service Holding Mutable tenantId

`ShippingPolicyService` is injected as a singleton; before each request, the controller calls `service.setTenant(tenantId)`. Two interleaved requests read the wrong tenant.

**Hint:** Per-request tenant context does not belong on a singleton. Pass an authenticated context or scoped policy snapshot; test A → B → A and async interleaving. Moving the method onto tenant would not fix DI/lifecycle bugs either.

### Scenario H — Move Field Breaks APIs

`Customer.currentZone` was moved to `Order.destinationZone`, yet legacy consumers still call `customer.currentZone` for fresh quotes and the ORM was not updated.

**Hint:** **Both fields likely have distinct meanings**: the customer's current default versus the zone locked for an order. You need not delete one blindly. Use adapters, migrations, schema/contract updates, and define clearly when zone is copied from profile to order.

### Scenario I — Apparent Feature Envy Is Only a Mapper

`InvoiceDtoMapper.toJson(invoice)` reads 12 fields of `Invoice` without making business decisions; it serializes data to API v2 JSON.

**Hint:** Mappers reading many fields at boundaries are legitimate, not a reason to Move Method onto `Invoice`. If multiple mappers duplicate currency conversion rules, share pure conversions or value objects while keeping serialization in adapters.

## 17. Checklist: Move Data or Move Method?

- [ ] Identified **why the method is considered misplaced**, beyond counting getters.
- [ ] Documented **invariants, data sources, behavior owner, and reasons to change**.
- [ ] Distinguished **true Move Field** from **passing a snapshot/DTO** across a boundary.
- [ ] Checked whether data has an **entity, request, tenant, policy, or historical document lifecycle**.
- [ ] Checked whether the method belongs in a **domain service, adapter, formatter, or application layer**.
- [ ] Verified moving the method does not pull **I/O, SDKs, UI, or persistence** into domain.
- [ ] Avoided passing whole entities carrying sensitive data when policies need only value objects.
- [ ] Tested boundaries and independent expected policy results before and after.
- [ ] Tested **local → remote → local** or multi-scope sequences to catch wrongly retained context.
- [ ] Verified snapshots cannot be mutated via aliases, without falsely assuming snapshots solve transactions.
- [ ] Evaluated callers, public APIs, serialization, ORMs, event schemas, and historical data.
- [ ] Separated **behavior-preserving refactoring** from business changes caused by shifting data-read timing.
- [ ] Measured or observed performance impacts when copying large datasets.
- [ ] Compared coupling, cohesion, edit sites, and testability after the change.

### Key Takeaway

**When a method uses substantial data from elsewhere, do not reflexively move the method.** Ask whether the data truly belongs where it is currently stored, whether data and behavior share the same lifecycle and reason to change, and whether the decision belongs to an independent policy or I/O boundary. Sometimes **Move Method** protects invariants; other times **Move Field**, a **value object/snapshot**, or named inputs clarify responsibility without pulling bad dependencies. The best decision is verified by **contracts, tests, change history, and real maintenance costs**—not by counting methods and fields per class.

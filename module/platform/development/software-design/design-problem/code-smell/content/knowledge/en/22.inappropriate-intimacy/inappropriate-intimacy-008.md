# Verifying Reduced Coupling Rather Than Merely Adding Forwarding Layers

Two classes can be split into separate files, complete with interfaces and facades, yet still depend too deeply on each other's internal details. For example: a receipt renderer knows the customer lives at `order.customer.profile.displayName`, line items at `order.pricing.lines`, and shipping fees at `order.fulfillment.shipping.feeMinor`. Whenever order storage changes, multiple screens and jobs must be edited. Merely adding `OrderFacade.getCustomer()` and letting callers keep traversing `.profile.displayName` adds another call layer **without reducing the internal knowledge callers must hold**.

That is the core issue of **Inappropriate Intimacy** (*dependence on internal details*): components know or interfere too much with each other's representations, lifecycles, and invariants. This code smell often accompanies **Feature Envy, Message Chains, Data Class, Duplicate Code, and Shotgun Surgery**.

This lesson belongs to the **Dependence on Internal Details** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains identifying code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying through context, tests, and metrics, and choosing evidence-backed refactorings rather than mechanical edits.

Focus of this lesson:

> **A change truly reduces coupling only when callers know less about internal structures and rules, hold contracts aligned with their own responsibilities, and internal detail changes stop cascading widely. Counts of intermediary classes or function-call hops are not measures of success.**

## 1. Recognizing Dependence on Internal Details

**Coupling** is the degree to which components depend on one another. Every interacting system has coupling; what matters is **what it depends upon**. Depending on a clearly named, stable contract is normal. Depending on field paths, storage types, private method call order, or external SDK exceptions can cause internal changes to ripple across many places.

Common symptoms:

- A class continually traverses deep chains like `order.customer.profile.preferences.locale`.
- Callers directly mutate collections, states, or fields of another object to achieve business outcomes.
- Code in module A imports `internal` classes, ORM entities, or SDK request types belonging to module B.
- Renaming a field, storage layout, or schema forces edits across multiple presenters, services, and jobs.
- Tests for a small feature must construct an entire object tree and deep mocks of another module.
- Two classes know each other's lifecycle details: A must call `prepare()`, mutate fields, and then call `commit()` on B.
- Interfaces merely repeat the original object's getters; consumers still must understand deeply nested structures.

### 1.1. Distinguishing kinds of coupling

| Coupling type | Example | Why does it matter? |
| --- | --- | --- |
| **Meaningful contract coupling** | `receiptView.totalMinor` from a stable read model | Caller knows the display value, not how source data is organized |
| **Representation coupling** | `order.pricing.lines[0].unitPriceMinor` | Caller knows internal schemas and how lines are stored |
| **Internal behavior coupling** | Caller must invoke `order.beginEdit()` before modifying specific fields | Caller carries knowledge of object ordering and lifecycle |
| **Invariant coupling** | Controller manually sets `order.status = "confirmed"` | Bypasses the domain's validity checkpoints |
| **SDK/infrastructure coupling** | Domain imports `PaymentProviderSdkResponse` | Swapping SDKs ripples into the domain |
| **Temporal coupling** | Renderer always reads current customer profile to print old receipts | Data view unintentionally shifts over time |

**There is no rule "fewer dependencies is always better in every case."** A new adapter may add one dependency edge while freeing 20 consumers from depending on an SDK. Value lies in the **direction and stability of dependency edges**, not just the total edge count.

### 1.2. When is direct access not a smell?

A DTO defined for HTTP transport or a public data structure designed for computation may intentionally let callers read fields directly. When the representation **is the contract itself**, accessing `response.status` is not Inappropriate Intimacy merely because there is a dot.

Trouble appears when callers know things **not promised to be stable** or use those paths to enforce rules belonging to another owner. Identify architectural boundaries, data owners, and change expectations before labeling a code smell.

## 2. Why Does Merely Adding a Forwarding Layer Fail to Reduce Coupling?

Suppose the initial code is:

~~~ts
function recipientName(order: OrderRecord): string {
  return order.customer.profile.displayName;
}
~~~

A hasty refactoring creates a facade:

~~~ts
class OrderFacade {
  constructor(private readonly order: OrderRecord) {}

  getCustomer() {
    return this.order.customer;
  }

  getPricing() {
    return this.order.pricing;
  }

  getFulfillment() {
    return this.order.fulfillment;
  }
}

function recipientNameThroughFacade(facade: OrderFacade): string {
  return facade.getCustomer().profile.displayName;
}
~~~

In this snippet, `OrderRecord` is an illustrative type for the internal structure; the full definition is in Section 4. The facade simply returns internal objects. Callers now know `OrderFacade` in addition, yet **still know `profile.displayName`**, and can even mutate returned objects if they are mutable.

### 2.1. A forwarding layer can make things worse

| Criterion | Initial direct access | Adding facade returning internal objects |
| --- | --- | --- |
| Caller knows `profile.displayName` path | Yes | **Still yes** |
| Caller knows internal `Customer` representation type | Yes | **Still yes** via return type |
| When `profile` changes to `identity` | Must edit caller | **Still must edit caller** |
| Number of components to trace | Fewer | One extra layer |
| Invariants protected | Not necessarily | Unimproved if mutable objects are returned |
| New contract aligned with use case | Not yet | **Not yet** |

This is the **Middle Man** hazard: the new class mostly delegates without hiding what needs hiding, preserving compatibility, validating or transforming semantics, or establishing a useful architectural boundary.

### 2.2. Yet not every short facade is redundant

A facade can be **valuable even in a few lines** if it:

- Keeps a public contract stable while implementations change;
- Translates DTOs or SDK errors into business domain types;
- Checks authorization at the right boundary and keeps dangerous state away from callers;
- Selects versions/implementations per contract;
- Encapsulates internal details callers no longer see;
- Exposes an API meaningful to its users rather than repeating field paths.

For example, `order.receiptFacts()` can help if it is a **stable semantic projection** owned by the rightful owner without exposing internal structure. Yet creating dozens of forwarding getters like `getCustomerName()`, `getProfile()`, and `getPaymentResult()` while leaving callers to coordinate policies can increase navigation cost.

## 3. Verification Criterion: Reducing Required Knowledge, Not Just Call Counts

Before editing, describe a change scenario:

> "Move recipient name storage from `customer.profile.displayName` to an internal `recipient.label` field without changing committed receipt data or formats."

Ask:

1. **Who must edit code?** Only the assigned translator, or every renderer?
2. **Who must update tests?** Do core presentation tests still construct internal order trees?
3. **Who sees the schema?** Which interfaces still import persistence's `OrderRecord` type?
4. **Who can mutate state?** Do callers still hold references to mutable arrays/objects?
5. **Who calculates rules?** Is totals logic decided in one place or summed independently by each consumer?
6. **What stays preserved?** Outputs, errors, side effects, ordering, and public APIs?

A post-refactoring design meets its goal when **purely internal order changes no longer force receipt consumers to understand and change along with them**.

### 3.1. Distinguishing real progress from cosmetic progress

| Post-change symptom | Cosmetic progress | Meaningful progress |
| --- | --- | --- |
| Adding an interface | Interface returns entire internal objects | Interface describes needed values/operations using independent types |
| Adding a facade | `getCustomer().profile` | `toReceiptFacts()` supplies contracted facts |
| Reducing getter chains in callers | Hides chains in multiple proxies; callers still calculate | One place converts/checks; callers only render |
| Changing order schema | Multiple renderers still change | Only adapter/projection and its tests change |
| Presentation tests | Must construct large entity/ORM graphs | Constructs only a small, semantic `ReceiptFacts` |
| Mutation rights | Getter allows mutating underlying arrays | Immutable snapshots/defensive copies when needed |
| SDK coupling | Wraps SDK yet still returns `SdkResponse` | Maps results and errors to application contracts |

You do not need to hit every row in a single edit. Pick **one boundary and one concrete change** to evaluate, then expand under control.

## 4. Running Example: Receipt Renderers Know the Order Model Too Deeply

Suppose a system has **confirmed orders**; both email and screen receipts display ID, recipient, payable amount, and currency. Internal data shape:

- Recipient info lives at `customer.profile.displayName`.
- Line-item prices live at `pricing.lines`; each line has `unitPriceMinor` and `quantity`.
- Shipping fee lives at `fulfillment.shipping.feeMinor`.
- Orders have status `draft` or `confirmed`.

The example uses `USD` and `EUR`, with integer amounts in **each currency's minor unit** (cents for both). No exchange-rate conversion, taxes, refunds, or recalculating historical invoices occurs. Inputs are assumed validated at the boundary: non-negative unit prices and fees, positive integer quantities, all sums/products within safe integer range. This is an example of a **read-data contract**, not a complete payment system implementation.

### 4.1. Exposed internal representation

~~~ts
// internal-order.ts
export type Currency = "USD" | "EUR";

export type OrderRow = Readonly<{
  orderId: string;
  state: "draft" | "confirmed";
  customer: Readonly<{
    profile: Readonly<{
      displayName: string;
    }>;
  }>;
  pricing: Readonly<{
    currency: Currency;
    lines: readonly Readonly<{
      unitPriceMinor: number;
      quantity: number;
    }>[];
  }>;
  fulfillment: Readonly<{
    shipping: Readonly<{
      feeMinor: number;
    }>;
  }>;
}>;
~~~

In TypeScript, `Readonly` types only express compile-time intent; they **do not freeze data at runtime**. What matters in this example is that both consumers depend directly on a structure **not tailored for receipts**.

### 4.2. Before: two consumers both know deep details and compute totals themselves

~~~ts
// receipt-before.ts
import { type OrderRow } from "./internal-order";

export function renderReceiptEmail(order: OrderRow): string {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  return (
    "Receipt " + order.orderId + " for " +
    order.customer.profile.displayName + ": " +
    payableMinor + " " + order.pricing.currency
  );
}

export function renderReceiptScreen(order: OrderRow): string {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  return (
    order.customer.profile.displayName + " | " +
    payableMinor + " " + order.pricing.currency
  );
}
~~~

Both renderers perform distinct formatting duties yet:

- Share knowledge of internal names `profile`, `pricing.lines`, and `shipping.feeMinor`.
- Duplicate the `itemsMinor + shippingFee` formula.
- Duplicate the `confirmed` check, even though receipt eligibility belongs to generating receipt facts rather than email/screen formatting.
- Must change if the internal schema changes, even when the display contract stays unchanged.

If one place updates fee addition and forgets the other, **Duplicate Code** issues can arise. If changing a field path forces editing many presenters, **Shotgun Surgery** can occur. That is stronger evidence than merely saying "there are many dots."

### 4.3. Dependency paths before refactoring

~~~mermaid
flowchart LR
    A["Email renderer"] --> I["Internal OrderRow"]
    B["Screen renderer"] --> I
    I --> C["customer.profile.displayName"]
    I --> D["pricing.lines"]
    I --> E["fulfillment.shipping.feeMinor"]
    A --> F["Sums money itself"]
    B --> G["Sums money itself"]
~~~

Changing data layout in `OrderRow` ripples into both renderer A and renderer B. This diagram illustrates **representation coupling**, not merely runtime call paths.

## 5. Inadequate Option: Adding a Facade That Still Exposes Representation

An insufficient fix:

~~~ts
// Should not be treated as a finished refactoring.
class OrderReadFacade {
  constructor(private readonly order: OrderRow) {}

  getCustomer() {
    return this.order.customer;
  }

  getPricing() {
    return this.order.pricing;
  }

  getFulfillment() {
    return this.order.fulfillment;
  }
}

function renderViaFacade(facade: OrderReadFacade): string {
  const customerName =
    facade.getCustomer().profile.displayName;
  const shipping =
    facade.getFulfillment().shipping.feeMinor;
  const lines = facade.getPricing().lines;
  const items = lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  return customerName + " | " + (items + shipping);
}
~~~

In this snippet, `OrderRow` is the type from `internal-order.ts`. Wrapper methods only **change the path used to fetch data**, without changing what callers must know or decide themselves.

**If the schema changes** from `customer.profile.displayName` to `recipient.label`, callers still need edits. **If the pricing rule changes**, callers are still summing themselves. This is a **forwarding layer without a real boundary**.

Compare:

~~~text
Before:   renderer → OrderRow.customer.profile.displayName
Weak:     renderer → facade.getCustomer().profile.displayName
Better:   renderer → ReceiptFacts.recipientName
                      ^
                      |
               projector/adapter
                      ^
                      |
                  OrderRow
~~~

In the third approach, renderers do not know `profile` or `shipping`; the projector is the sole place knowing how to derive receipt facts. **A projector must hold genuine responsibility**, not merely proxy through getters.

## 6. After Refactoring: A Use-Case-Specific Data Contract

We introduce a **`ReceiptFacts`** type—decided facts ready for rendering a receipt. It contains no ORM entities, line-item arrays, or customer sub-objects.

### 6.1. The contract renderers actually need

~~~ts
// receipt-contract.ts
import { type Currency } from "./internal-order";

export type ReceiptFacts = Readonly<{
  orderId: string;
  recipientName: string;
  payableMinor: number;
  currency: Currency;
}>;
~~~

In this example `Currency` is a small shared union type. In a real codebase, **if `Currency` is exported from an "internal-order" file full of persistence details**, place it in a stable value-type/contract module, or define a boundary-specific currency type. The aim is keeping renderers from importing a private package just for an enum.

To demonstrate completely decoupling compile-time dependencies, an independent contract can be written:

~~~ts
// receipt-contract.ts — option fully decoupled from internal-order
export type ReceiptCurrency = "USD" | "EUR";

export type ReceiptFacts = Readonly<{
  orderId: string;
  recipientName: string;
  payableMinor: number;
  currency: ReceiptCurrency;
}>;
~~~

**Subsequent code snippets use the second option.** Do not declare both `ReceiptFacts` types in the same file simultaneously; the two blocks are **mutually exclusive alternatives** shown to compare boundaries.

### 6.2. A projector with real responsibility

~~~ts
// receipt-projection.ts
import { type OrderRow } from "./internal-order";
import { type ReceiptFacts } from "./receipt-contract";

export function projectReceipt(order: OrderRow): ReceiptFacts {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsMinor = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceMinor * line.quantity,
    0
  );
  const payableMinor =
    itemsMinor + order.fulfillment.shipping.feeMinor;

  // Project only receipt values permitted for display.
  // Fields in the example are all primitives, leaking no internal arrays.
  return Object.freeze({
    orderId: order.orderId,
    recipientName: order.customer.profile.displayName,
    payableMinor,
    currency: order.pricing.currency,
  });
}
~~~

Unlike a forwarding facade, `projectReceipt` owns concrete duties:

1. **Checks eligibility to generate a receipt** via `confirmed` status.
2. **Centralizes the single calculation** of payable total within the example's scope.
3. **Projects and names data** in receipt semantics rather than storage schema.
4. **Minimizes exposed data**: does not pass the entire customer/payment/order graph to renderers.
5. **Freezes a small value snapshot** of data for one rendering pass.

Note: if `payableMinor` is an amount already locked and persisted with the transaction, **do not recalculate it from line items under current policy**. This example assumes total payable is defined as line sum plus shipping fee, and those fields are authoritative snapshots. For real paid orders, the projector should likely read a saved `order.chargedAmountMinor` instead of summing itself; changing the value source is a separate business decision.

### 6.3. Renderers know only the facts needed to format

~~~ts
// receipt-renderers.ts
import { type ReceiptFacts } from "./receipt-contract";

export function renderReceiptEmailFacts(
  facts: ReceiptFacts
): string {
  return (
    "Receipt " + facts.orderId + " for " +
    facts.recipientName + ": " +
    facts.payableMinor + " " + facts.currency
  );
}

export function renderReceiptScreenFacts(
  facts: ReceiptFacts
): string {
  return (
    facts.recipientName + " | " +
    facts.payableMinor + " " + facts.currency
  );
}
~~~

Neither renderer **imports `OrderRow`**, knows `pricing.lines` or `customer.profile`, or computes amounts itself. Both retain their distinct output formats as required and can be tested with a four-field object.

This is not "shoving everything into one class": rules for producing facts belong to the projector; email and screen formatting remain owned by their respective renderers. When formatting adds HTML escaping, locales, or accessibility, that handling remains in presentation with matching tests.

### 6.4. Preserving compatible entry points while consumers haven't migrated

If `renderReceiptEmail(order)` and `renderReceiptScreen(order)` were already used by callers in the application, you can keep a **thin adapter at the boundary**:

~~~ts
// receipt-entry.ts
import { type OrderRow } from "./internal-order";
import { projectReceipt } from "./receipt-projection";
import {
  renderReceiptEmailFacts,
  renderReceiptScreenFacts,
} from "./receipt-renderers";

export function renderReceiptEmail(order: OrderRow): string {
  return renderReceiptEmailFacts(projectReceipt(order));
}

export function renderReceiptScreen(order: OrderRow): string {
  return renderReceiptScreenFacts(projectReceipt(order));
}
~~~

This adapter still delegates, yet **differs from the pointless facade in Section 5**: it preserves a **legacy entry contract** during migration while placing a **semantic transformation** at the boundary. Core renderers no longer depend on internal representation.

If the old functions are genuinely **external public APIs**, keep the exact export names, locations, signatures, and behavior per compatibility policy. `receipt-entry.ts` here shows a reasonable adapter location; in a real project you may need to keep the original module path by replacing the implementation inside the existing public file. Remove the adapter only after confirming no consumers depend on the old contract.

### 6.5. Dependency graph after refactoring

~~~mermaid
flowchart LR
    A["Email renderer"] --> C["ReceiptFacts: stable contract"]
    B["Screen renderer"] --> C
    D["Receipt projector"] --> C
    D --> I["Internal OrderRow"]
    L["Legacy entry / adapter"] --> D
    L --> A
    L --> B
~~~

**One** place still understands the order schema: the projector. **Two** renderers understand only the receipt contract. The runtime call chain may be one hop longer, yet **representation coupling decreased**. That is precisely why function-call hop counts should not measure coupling.

## 7. Testing: Proving Behavior Is Preserved

Refactoring a data boundary can accidentally alter **displayed values, errors, snapshot timing, or currency units**. Tests must lock down contracts before editing and verify outcomes afterward.

### 7.1. Characterization and public-output tests

Vitest example with the files from Sections 4 and 6:

~~~ts
// receipt.test.ts
import { describe, expect, it } from "vitest";
import { type OrderRow } from "./internal-order";
import {
  renderReceiptEmail as renderEmailBefore,
  renderReceiptScreen as renderScreenBefore,
} from "./receipt-before";
import {
  renderReceiptEmail,
  renderReceiptScreen,
} from "./receipt-entry";

const confirmedOrder: OrderRow = {
  orderId: "o-42",
  state: "confirmed",
  customer: {
    profile: { displayName: "An" },
  },
  pricing: {
    currency: "USD",
    lines: [
      { unitPriceMinor: 1_000, quantity: 2 },
      { unitPriceMinor: 500, quantity: 1 },
    ],
  },
  fulfillment: {
    shipping: { feeMinor: 300 },
  },
};

describe("receipt compatibility", () => {
  it("preserves email content", () => {
    expect(renderReceiptEmail(confirmedOrder)).toBe(
      "Receipt o-42 for An: 2800 USD"
    );
    expect(renderReceiptEmail(confirmedOrder)).toBe(
      renderEmailBefore(confirmedOrder)
    );
  });

  it("preserves screen content", () => {
    expect(renderReceiptScreen(confirmedOrder)).toBe(
      "An | 2800 USD"
    );
    expect(renderReceiptScreen(confirmedOrder)).toBe(
      renderScreenBefore(confirmedOrder)
    );
  });

  it("still rejects drafts", () => {
    const draft: OrderRow = {
      ...confirmedOrder,
      state: "draft",
    };
    expect(() => renderReceiptEmail(draft))
      .toThrow("Receipt requires confirmed order");
    expect(() => renderReceiptScreen(draft))
      .toThrow("Receipt requires confirmed order");
  });
});
~~~

These tests capture **outputs and exceptions** at the legacy entry and cross-check implementations. However, if the prior implementation violated requirements, comparing the two can preserve a bug. You need independent tests from specifications, especially for rounding, taxes, finalized amounts, and legacy data handling.

### 7.2. Testing renderers without constructing an entire OrderRow

~~~ts
// receipt-renderers.test.ts
import { describe, expect, it } from "vitest";
import {
  renderReceiptEmailFacts,
  renderReceiptScreenFacts,
} from "./receipt-renderers";
import { type ReceiptFacts } from "./receipt-contract";

describe("receipt renderer uses stable facts", () => {
  const facts: ReceiptFacts = {
    orderId: "o-42",
    recipientName: "An",
    payableMinor: 2_800,
    currency: "USD",
  };

  it("formats email", () => {
    expect(renderReceiptEmailFacts(facts)).toBe(
      "Receipt o-42 for An: 2800 USD"
    );
  });

  it("formats screen", () => {
    expect(renderReceiptScreenFacts(facts)).toBe(
      "An | 2800 USD"
    );
  });
});
~~~

This is **important boundary evidence**: presentation tests no longer need to know `customer.profile`, `pricing.lines`, `shipping`, or ORM objects. They use only the required contract.

However, **green tests alone do not prove structural dependencies are gone**. Combine them with checking imports, parameter types, dependency graphs, and change history. A renderer might have unit tests using facts while production still imports internal objects in another branch.

### 7.3. Testing the projector in the right place with the right math

~~~ts
// receipt-projection.test.ts
import { describe, expect, it } from "vitest";
import { type OrderRow } from "./internal-order";
import { projectReceipt } from "./receipt-projection";

describe("receipt projection", () => {
  const row: OrderRow = {
    orderId: "o-7",
    state: "confirmed",
    customer: {
      profile: { displayName: "Mai" },
    },
    pricing: {
      currency: "EUR",
      lines: [
        { unitPriceMinor: 225, quantity: 2 },
        { unitPriceMinor: 120, quantity: 1 },
      ],
    },
    fulfillment: {
      shipping: { feeMinor: 80 },
    },
  };

  it("projects accurate presentation facts", () => {
    expect(projectReceipt(row)).toEqual({
      orderId: "o-7",
      recipientName: "Mai",
      payableMinor: 650,
      currency: "EUR",
    });
  });

  it("does not return raw internal objects", () => {
    const facts = projectReceipt(row);
    expect(Object.isFrozen(facts)).toBe(true);
    expect("customer" in facts).toBe(false);
    expect("pricing" in facts).toBe(false);
    expect("fulfillment" in facts).toBe(false);
  });
});
~~~

This test protects **minimal data bounds**. Do not interpret `Object.freeze` as total security: access control lives at boundaries, and copies containing sensitive fields still need authorization, masking/escaping, and retention policies.

## 8. Truly Verifying Reduced Coupling with an Internal Change Scenario

A stronger check than "both tests are green" is simulating an **internal structural change** while the receipt contract stays fixed.

Suppose the new storage version stores:

- Recipient name at `recipient.label` instead of `customer.profile.displayName`;
- Locked line-item total at `amounts.itemsMinor`;
- Shipping fee at `amounts.deliveryMinor`.

### 8.1. Internal data type v2

~~~ts
// internal-order-v2.ts
export type OrderRowV2 = Readonly<{
  orderId: string;
  state: "draft" | "confirmed";
  recipient: Readonly<{
    label: string;
  }>;
  amounts: Readonly<{
    itemsMinor: number;
    deliveryMinor: number;
    currency: "USD" | "EUR";
  }>;
}>;
~~~

Here `amounts.itemsMinor` is assumed to be the **locked line-item total with the same meaning** as the v1 line sum. If v2 includes taxes, discounts, adjustments, or new monetary rules, the sum may **not be equivalent**; that is a business change needing separate confirmation, not merely a schema swap.

### 8.2. Only the projector changes to understand v2

~~~ts
// receipt-projection-v2.ts
import { type OrderRowV2 } from "./internal-order-v2";
import { type ReceiptFacts } from "./receipt-contract";

export function projectReceiptV2(
  order: OrderRowV2
): ReceiptFacts {
  if (order.state !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  return Object.freeze({
    orderId: order.orderId,
    recipientName: order.recipient.label,
    payableMinor:
      order.amounts.itemsMinor + order.amounts.deliveryMinor,
    currency: order.amounts.currency,
  });
}
~~~

**`receipt-renderers.ts` needs no edits.** Renderer tests do not need v2 fixture updates either. The change affects only the component *responsible for translating internal data to the receipt contract* and schema-reading sites at the proper layer.

If multiple data versions coexist, use two projectors during migration or a mapper dispatching by version. Do not make renderers check `"profile" in order` to branch between v1/v2; that pushes coupling right back into consumers.

### 8.3. Interpreting the outcome

| Consequence of changing `OrderRow` v1 → v2 | Before | After |
| --- | --- | --- |
| Code edits knowing internal field names | Email and screen renderers | Projector/adapter at boundary |
| Renderer unit-test fixture updates | Yes | No |
| Changing receipt-fact calculation/creation | Two separate calculations | One translation source |
| Changing public output | Must not happen silently | Still must not happen silently |
| Additional runtime hop | Possibly none | Possibly one extra projector |
| Verification of reduced coupling | Multiple consumers impacted | Consumers unaware of v1/v2 schemas |

This is an **assessment on a constructed example**, not empirical measurements from a real codebase. To conclude a real project improved, check dependency graphs, consumer packages, and actual changes across PRs.

## 9. Changes That Can Still Leak Coupling Despite Having a Projection

### 9.1. New contract is an overly broad "data bag"

If `ReceiptFacts` carries the entire `Customer`, `Order`, `PaymentProviderResponse`, and `ShippingQuote` and each renderer picks fields itself, you merely renamed the object. Contracts should carry **data actually needed for decisions or display**, with clear types and semantics.

Yet do not split into dozens of anonymous primitive parameters either. A well-named `ReceiptFacts` helps when those fields share the **receipt-generation lifecycle**.

### 9.2. Projection still duplicates business rules

If `projectReceipt`, `projectInvoicePdf`, and `projectTaxReport` all sum line items with three different formulas, **Duplicate Code** and single-source-of-truth issues remain. Identify which values belong to **current policy** and which are **locked in the transaction**.

Calculations may belong in a domain service/value object; projectors should only consume **authoritative results** for presentation. Never silently apply a new policy to historical data while "reducing coupling."

### 9.3. One shared projector for all use cases becomes a God Object

If every email, API, financial report, admin screen, and payment DTO must pass through `UniversalOrderFacade`, that component can become a new **Large Class/Middle Man**. Split along **meaningful boundaries**: receipt projection, shipping view, payment adapter, etc., sharing value types where semantics match.

### 9.4. Using mutable internal data and returning aliases

~~~ts
// Risk if returning the actual internal array to callers.
function getReceiptLines(order: MutableOrder) {
  return order.pricing.lines;
}
~~~

In this snippet, `MutableOrder` illustrates an entity with a mutable collection. If callers can `push` or edit `quantity`, entity state changes outside controlled paths. Projections can use **defensive copies**, immutable value objects, or query APIs; TypeScript `readonly` alone is insufficient at runtime.

### 9.5. Hiding fields while still making callers drive the lifecycle

~~~text
caller:
  order.beginUpdate()
  order.setStatus("confirmed")
  order.recalculateTotals()
  order.commitUpdate()
~~~

Renaming to `facade.beginUpdate()` and `facade.setStatus()` still forces callers to know the order's **internal sequence**. If the invariant is "only confirm valid orders," an API like `order.confirm()` or a clearly contracted use case may fit better, because **the owner guards the invariant**.

Do not confuse reducing getter counts with reducing **behavioral coupling**.

## 10. When to Use Move Method, Hide Delegate, Extract Class, or Keep an Adapter?

| Confirmed issue | Technique to consider | Goal | Warning |
| --- | --- | --- | --- |
| Caller knows internal object chains | **Hide Delegate** via semantic API or projection | Caller needs no deep structural knowledge | Avoid generating forwarding getters per field |
| External service mutates entity state | **Move Method / Encapsulate Field** | Invariants guarded at owning entity | Do not push I/O and external policies into entities |
| Two classes share state with unclear ownership | Controlled **Extract Class** or **Move Field** | Clear data/behavior owner | Check lifecycles and schema migrations |
| Multiple consumers read the same display data | **Read model/projection** | Contract tailored to use case, less schema knowledge | Do not use DTOs to hold arbitrary business logic |
| Domain depends on SDK types | **Adapter/Anti-Corruption Layer** | Map external data and errors to app contracts | Do not leak SDK types back through interfaces |
| Multiple layers just call one another | **Remove Middle Man / Inline Method** when eligible | Eliminate layers adding no value | Keep public facades when needed for compatibility |
| Two classes share an independent policy | **Domain service/Policy** accepting clear inputs | Centralized rules without making entities know SDKs | Avoid creating a God Service |

**Hide Delegate** can reduce coupling when it shields **representation changes**, yet it adds a delegation step. Choose it only when **contract-stability gains outweigh navigation cost**. A simple forwarding call is not wrong on its own; what decides is the **value of the boundary**.

### 10.1. When behavior belongs inside an entity

~~~ts
class Order {
  private status: "draft" | "confirmed" = "draft";

  confirm(hasItems: boolean): void {
    if (this.status !== "draft" || !hasItems) {
      throw new Error("Cannot confirm order");
    }
    this.status = "confirmed";
  }
}
~~~

This illustrates a **business-intent API**, not a complete order model. In a real system, `hasItems` should be determined from data owned by the entity/aggregate or trusted facts; if callers can pass `true` arbitrarily, they can still break invariants.

Conversely, putting HTML email logic, SDK calls, or PDF rendering into `Order` merely because they read many order fields couples the entity to the wrong boundaries.

### 10.2. A behavioral adapter differs from a ceremonial wrapper

A payment adapter can translate:

- Application currency codes/units into provider format;
- Provider timeouts/rate limits into application-understood errors;
- Transaction IDs and provider statuses into domain outcomes;
- Retry/idempotency rules per designed contract.

If `PaymentPort` still returns the full `SdkChargeResponse` and consumers read `.data.result.status_code`, the new layer **has not isolated the SDK**. Reducing coupling requires **independent contract types** and adapter tests when the SDK changes.

## 11. Keeping Compatibility While Reducing Coupling Step by Step

Do not delete every legacy public API immediately just because it exposes `OrderRow`. Split into two scopes:

1. **Inside new modules:** renderers accept `ReceiptFacts`, unaware of schemas.
2. **At compatibility boundaries:** an adapter still accepts `OrderRow` for legacy callers and projects it to `ReceiptFacts`.

Once callers migrate, gradually phase out exporting `OrderRow`. Removing old types/entry points outright is a **contract-lifecycle decision** that may need semantic versioning, migration, and contract tests.

### 11.1. What to preserve

| Aspect | Risk during refactoring | How to verify |
| --- | --- | --- |
| Public API / module paths | Consumers fail to import or lack parameters | Build/typecheck and consumer contract tests |
| Return values | Altered content or currency units | Independent expected-value tests and edge cases |
| Exceptions | Changed error types/codes or throw timing | Error-contract tests |
| Ordering / side effects | Audits/emails called extra times or skipped | Use-case integration tests |
| Serialization | JSON fields or schemas change | Contract/schema tests |
| Historical data | Recalculating prices with current policy | Verify snapshots and policy versions |
| Authorization | Projection exposes info caller may not view | Access-control tests at authoritative boundaries |
| Performance | Extra objects/copies on hot paths | Profiling/benchmarks with representative data |

If the system *previously* leaked data via a public API, fixing the leak is an **intentional security/behavior change**. Never disguise it under a "structure-only refactor" label. Separate refactoring from bug fixes and migrations for clear review, rollback, and impact communication.

### 11.2. Choosing the smallest useful boundary

With two renderers reading the same facts, one `ReceiptFacts` and one projector can suffice. Avoid adding `ReceiptFactsManager`, `ReceiptProjectionFacade`, and `ReceiptViewExecutor` if they merely call each other.

Focus on **where decisions happen** and **contracts that rarely change**. That is how you fix Inappropriate Intimacy without spawning extra Middle Men.

## 12. Diagnosis and Verification Workflow via Change Scenarios

~~~mermaid
flowchart TD
    A["Suspected Inappropriate Intimacy"] --> B["Record where internal details are read/written"]
    B --> C["Pick one schema or invariant change scenario"]
    C --> D{"Does consumer genuinely need that representation?"}
    D -- "Yes: contracted public DTO" --> E["Keep valid access; test contract"]
    D -- "No" --> F["Identify owner of data, behavior, and version"]
    F --> G{"Is logic an intrinsic entity invariant?"}
    G -- "Yes" --> H["Move Method/Encapsulate Field"]
    G -- "No" --> I["Meaningful projection, policy, or adapter"]
    H --> J["Preserve APIs/side effects where needed"]
    I --> J
    J --> K["Test behavior + dependency limits"]
    K --> L{"When schema changes, do consumers need fewer edits?"}
    L -- "Yes" --> M["Evaluate cost and accept"]
    L -- "No" --> N["Revisit contract: did we only add forwarding?"]
~~~

**Step 1 — Pick one concrete behavior.** For instance receipt generation, rather than judging an entire codebase with "two modules are too intimate." List the leaked field paths, internal types, states, and call sequences.

**Step 2 — Identify data owners.** Separate storage data, business domain, read models, and external contracts. Which data is a locked snapshot? Which varies per request/tenant? Are any callers permitted to mutate directly?

**Step 3 — State a falsifiable hypothesis.** "Changing `customer.profile.displayName` to `recipient.label` only requires editing the projector, not renderers" is testable. "Code looks cleaner" is not.

**Step 4 — Record behaviors to preserve.** List outputs, errors, side effects, ordering, rounding, currency units, API contracts, and historical data. If legacy behavior is buggy, separate bug fixes or new policies from behavior-preserving refactoring.

**Step 5 — Create a semantic boundary.** This can be an entity query, value object, projection, or adapter. Callers should see **what their responsibility needs**, not the raw internal structure under a new name.

**Step 6 — Migrate consumers incrementally.** Keep compatibility adapters at entry points if needed. Move renderer tests onto small `ReceiptFacts` fixtures; projector tests verify mapping from source data.

**Step 7 — Run a "mock schema change."** See which files v2 schema touches. You do not necessarily have to migrate production schemas to test this: a planned design or small experimental branch works, without presenting hypothetical counts as empirical metrics.

**Step 8 — Inspect new costs and risks.** A good projection should not become a God Object, leak PII, incur expensive clones, or shift pricing versions. If you only added a few proxies, revisit the design.

## 13. Measuring and Observing Coupling Practically

| Indicator | Pragmatic question | Limitations |
| --- | --- | --- |
| **Imports of private/ORM/SDK types in consumers** | Does the consumer still know implementation? | An import can be valid inside the owning module |
| **Deep access paths across boundaries** | Are chains like `a.b.c.d` exposed? | Syntactic depth does not prove bad coupling on its own |
| **Consumers edited when one internal field changes** | Do representation changes ripple widely? | Public contract changes may validly require consumer updates |
| **Co-change / PR history** | Do files repeatedly change together for one rule? | Correlation does not prove causation |
| **Public API surface** | Does the API expose internal objects and write access? | Overly narrow APIs can multiply delegation layers |
| **Fixture / test complexity** | Do presentation tests have to build entire graphs? | Integration tests still need real objects |
| **Forwarding hops carrying no responsibility** | Are there Middle Men? | Compatibility facades and boundary adapters still have value |
| **Schema-change test result** | Must renderers still change for v2? | Test scenario must represent real changes |
| **Invariant-bypass bugs** | Do consumers corrupt state? | Must find root cause, not just count bugs |
| **CPU / memory / latency** | Are projections/copies costly on hot paths? | Performance does not prove coupling is justified |

There is no standard threshold like "three dots is a smell" or "one facade is enough." Evaluate via **change paths, owners, and observable impact**.

### 13.1. Before/after on the example, not a real benchmark

| Target | Before refactor | After refactor |
| --- | --- | --- |
| Renderers know `OrderRow` | Both email and screen | No; only adapter/projector |
| Renderers know `customer.profile` | Yes | No |
| Where order total is computed in example | Two renderers | One projector |
| Renderer unit tests build order tree | Yes | No, use small facts |
| When schema changes v1 → v2 | Multiple renderers change | Only related projector/adapter |
| Total call steps | Fewer | Possibly more |
| Responsibility boundaries | Blurry | Clear use-case projection |

A fair conclusion for the example is **representation coupling has narrowed**, not "fewer classes" or "proven the entire system has zero coupling."

## 14. When Should You Not Create a New Projection/Facade?

### 14.1. Data is already a stable public DTO

A `ReceiptResponseDto` whose fields are governed by API versioning can be read directly by renderers; adding `ReceiptResponseFacade.getTotal()` just to return `dto.total` helps little if it hides no real volatility.

### 14.2. The problem is bypassed invariants, not read paths

If multiple controllers directly assign `order.status = "confirmed"`, the solution is usually **encapsulating the state transition** on the owning domain object/module, not creating another DTO holding `status` while still letting callers mutate freely.

### 14.3. A tiny calculation with one controlled caller

If a private helper has one caller and depends on no external representation outside its module, adding layers of abstraction increases navigation cost. Keep a clearly named function and test it at the right scope.

### 14.4. Splitting classes that still change for the exact same reason

An adapter + projector + formatter split makes sense when they **genuinely have independent responsibilities and reasons to change**. If three classes merely call one another and always change together for every edit, the split may not add value.

### 14.5. Sharing unnecessary sensitive data

A projection carrying an entire customer profile to an email renderer widens exposure of personal information. Include only required data; authoritative backends must check whether the caller is allowed to view or send receipts. Reducing coupling must never compromise authorization and security.

## 15. Practical Scenarios

### Scenario A — Facade returns raw internal object

`OrderFacade.getCustomer()` returns `CustomerEntity`; outside callers still write `customer.profile.contact.address.region`. When address schema changes, 12 consumers need edits.

**Question:** Has coupling been reduced?

**Hint:** Not meaningfully. The facade fails to hide deep structure. Identify what consumers truly need: `ShippingRegion`, `RecipientAddress`, or a named operation. Create a value object/projection at the right boundary, then test a schema change to verify fewer places change.

### Scenario B — Payment adapter returns SDK types

The domain depends on `PaymentProviderSdkResponse` even though the team created `PaymentGatewayFacade.charge()`. When the provider changes `response.data.state.code`, multiple domain classes break.

**Hint:** The adapter forwards instead of shielding against the SDK. Map to an application-owned `ChargeResult`, translate defined errors, keep SDK types in the integration layer, and write contract tests. Do not stack extra middle layers all returning `SdkResponse`.

### Scenario C — Renderers read the entire Order

Both email and screen receipts calculate totals from `order.pricing.lines`, read recipient from `order.customer.profile`, and check `confirmed` themselves.

**Hint:** Consider `ReceiptFacts` and a projector; keep presentation separate. Ensure the money source is the contracted value rather than recalculating settled transactions under today's policy. Test both outputs and dependency boundaries.

### Scenario D — DTO is already a public contract

A frontend receives `ReceiptResponseDto` with `recipientName`, `payableMinor`, and `currency`. A developer creates `ReceiptFacade` with three getters just returning those fields.

**Hint:** Check whether there is a genuine compatibility, transformation, or representation-hiding need. If not, the facade only adds navigation cost. Reading a public DTO directly aligns with its contract.

### Scenario E — Entity fails to guard its own invariants

An admin controller directly edits `order.status` and `order.lines` through public setters. A new facade with `setOrderStatus()` still permits arbitrary status jumps.

**Hint:** The problem is **mutation authority and invariants**, not merely access paths. Consider `Order.confirm()`, `Order.cancel()`, or a domain module centralizing guards while restricting setters; storage-level transaction/concurrency controls are still required.

### Scenario F — Presentation tests must build 20 ORM objects

An email-formatting test has to construct a fake database, payment entity, shipping entity, and customer profile just to get `recipientName` and total amount.

**Hint:** That signals fixture coupling. With a stable `ReceiptFacts`, renderer tests need only the relevant fields. Still test the projector/adapter separately with real ORM data or repository contracts.

### Scenario G — Projection makes historical prices shift to today's rates

After introducing `ReceiptProjector`, the team uses `CurrentDiscountPolicy` to compute `payableMinor` for all paid orders. Customers see last year's receipts change under new promotions.

**Hint:** That is a **source-of-truth and timing bug**, not a benefit of projections. Historical receipts must read locked/snapshotted figures from the right version. Fixing this may be a bug fix or business migration and must be verified separately.

### Scenario H — Splitting into five behaviorless layers

`ReceiptController → ReceiptFacade → ReceiptManager → ReceiptDelegate → ReceiptFormatter`, yet the first four layers merely pass `OrderRow` through and return the string. None has distinct contracts, transactions, logging, or authorization.

**Hint:** Multiple forwarding layers do not reduce coupling if the formatter still knows `OrderRow` deeply. Consider removing middle men and establishing **one meaningful conversion boundary** if needed; keep only layers genuinely protecting public contracts or handling orchestration.

### Scenario I — One projection for the entire company

The team builds `UniversalCustomerView` holding email, address, cards, purchase history, risk flags, and permissions, passing it to every service to avoid "entity coupling."

**Hint:** An overly wide projection easily turns into a **God DTO** and exposes unnecessary data. Split by use case and read permissions: shipping input, receipt facts, risk decision input. Keep contracts minimal and versioned when needed.

## 16. Checklist for Verifying Reduced Inappropriate Intimacy

- [ ] Selected **one concrete internal change scenario** to evaluate coupling.
- [ ] Distinguished how **public contracts** differ from **private representations**.
- [ ] Listed sites importing `internal`, ORM, SDK types, and deep field chains.
- [ ] Checked whether callers directly mutate state, pass mutable aliases, or bypass invariants.
- [ ] Identified who owns **data, behavior, decisions, and lifecycle**.
- [ ] Chose projections/value objects/domain methods/adapters **by responsibility**, not dot counts.
- [ ] Verified the new interface **does not return raw internal objects** under a new name.
- [ ] Avoided creating facades/managers/delegates that merely call one another without distinct contracts.
- [ ] Tested outputs, errors, side effects, currency units, snapshots, and compatibility with legacy consumers.
- [ ] Wrote consumer unit tests using small contracts, and projector tests at internal boundaries.
- [ ] Simulated a v1 → v2 schema change to see **whether consumers still need edits**.
- [ ] Checked consumer imports no longer depend on implementations unnecessarily.
- [ ] Avoided God DTOs, God Services, and placing I/O/SDK/serialization in the wrong layers.
- [ ] Checked sensitive data, authorization, mutation, timing, and policy versions.
- [ ] Assessed copying overhead, latency, and new layers on hot paths where relevant.
- [ ] Documented gains by change blast radius, test clarity, and bug history, not merely class counts.

### Key Takeaways

**Reducing dependence on internal details is not creating another object to forward calls.** What matters is that **consumers know only contracts aligned with their responsibilities**, without needing to understand storage schemas, private call sequences, external SDKs, or arbitrarily mutable state. A projection, domain method, or adapter has value when it **absorbs real volatility, centralizes rules, and protects invariants**. Verify with behavioral tests, import/dependency graphs, and a concrete schema-change scenario: if internal changes still force a wave of consumer edits, the refactoring may have merely added another Middle Man layer.

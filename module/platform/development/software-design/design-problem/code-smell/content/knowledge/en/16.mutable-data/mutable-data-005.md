# Distinguishing Source Data from Recomputable Derived Values

> **Chapter:** Mutable Data  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verifying risks to responsibility and maintainability through context, tests, and metrics, then refactoring intentionally.

An object may hold both **source data** such as line items, quantities, unit prices, and discounts alongside **derived values** such as subtotal and amount due. If all of these values can be modified separately, a single update branch forgetting to recompute the total leaves the state **self-contradictory**: the line items say one number while the `amountDueCents` field says another.

This is a key manifestation of the **Mutable Data** smell: multiple places have write access to interdependent values, breaking invariants and forcing edits to coordinate across too many sites. The usual improvement is to **keep a single source of truth** and compute remaining values when needed. However, not every formula-computed value should be removed from storage: **a finalized order price, a valid price quote, a captured payment amount, or an audit snapshot** can be source data for *a contract at a specific point in time*, even though a formula initially produced it.

This lesson shows how to **classify by semantics, timing, and ownership** before choosing recomputation, caching, storing snapshots, or designing immutable data. The goal is to reduce the risk of **Duplicate Code, Feature Envy, and Shotgun Surgery** around the same state, not simply reducing the number of fields in a class.

After this lesson, you will be able to:

- Distinguish **source data (source of truth)**, **derived values**, **cached copies/projections**, and **finalized snapshots**.
- Determine when a value can be recomputed from complete inputs, stable rules, and at the right point in time.
- Identify risks from storing interdependent quantities simultaneously in mutable form.
- Move calculation rules to the data owner while preserving invariants and required APIs.
- Decide between **compute on demand**, memoization with invalidation, materialized views, and historical snapshots.
- Verify results, edge cases, output immutability, errors, and persistence compatibility before/after refactoring.

## 1. "Source Data" and "Derived Value" Are Context-Dependent Concepts

Source data is data that **a model or business boundary treats as authoritative**. A derived value is a result that can be deterministically computed from source data and **corresponding rules**, at the exact moment it is needed.

For instance, in an **editable shopping cart**, the system stores the unit price added to the cart, quantity, and discount. Then:

```text
itemsSubtotalCents = Σ(unitPriceCents × quantity)
amountDueCents      = max(0, itemsSubtotalCents - discountCents)
```

These two values can be **derived**: if all inputs, units, and calculation rules remain complete, they can be recomputed from the cart. In this example, taxes, shipping fees, exchange rates, or other adjustments are not yet included.

Yet at the moment **an order is finalized**, the system may have to store `finalizedAmountCents` as the amount accepted per the quote at placement. Even though that number was originally **computed**, in the finalized-order model it can become **source data of a historical contract**. Recomputing it later using current price tables or discount policies can produce errors.

### Four Categories to Identify

| Category | Identification Question | Example | Typically Appropriate Management |
| --- | --- | --- | --- |
| **Source data** | What is authorized to change or finalized from an authoritative source? | `quantity`, unit price when added to cart | Persist, validate, and govern write permissions |
| **Derived value** | Can it be deterministically computed from source data and same-version rules? | Cart `subtotalCents` | Compute on demand or conditionally cache |
| **Cache / projection** | Is it a copy for fast reads, rebuildable from authoritative sources? | Display total materialized in a read model | Single update owner, invalidation/rebuild, defined staleness |
| **Finalized snapshot** | Is it evidence of a decision at a specific point in time? | `finalizedAmountCents` on a confirmed order | Keep immutable or adjust via traceable records |

**Key point:** a field can be "derived" on the shopping cart screen yet be "source" for an issued receipt. The decision depends on **semantics and lifecycle**, not merely whether a formula exists.

## 2. The Test: Can a Value Actually Be Recomputed?

Before deleting an aggregate field, answer:

| Question | If "Yes" | If "No / Unclear" |
| --- | --- | --- |
| **Sufficient inputs?** | All data and units are available in the same scope | May need to store a snapshot or recover missing sources |
| **Deterministic formula?** | Same inputs and same rule version yield the same output | Value depends on randomness, time, config, or external data |
| **Policy versioned?** | Can compute using the exact rule originally applied | Current rule may differ from rule at finalization |
| **Correct timing?** | Recomputes for the exact queried state/snapshot | State has already changed, making result differ from history |
| **Accuracy/reconciliation required?** | Recomputing does not erase transaction evidence | Contract requires preserving captured or issued numbers |
| **Acceptable cost?** | Computing on demand is fast enough | May need cache/projection with sync mechanism |
| **Single clear writer?** | All updates go through the data owner | Multiple writers cause cache, source fields, and snapshots to diverge |
| **Verifiable?** | Tests and contracts verify formula, units, and rounding | Do not switch models purely on intuition |

A practical rule of thumb: **if you delete field X and recompute from remaining fields, can the system always reproduce the exact meaning of X at read time?** Until proven, do not call X redundant data.

### "Source" Data Is Not Necessarily Manual User Input

A price from an external pricing system may be **computed by another system**, yet serve as the **authoritative input price** for the cart currently serving the user. In that case, recomputing unit price from the live catalog may not match the price held in the quote. "Source of truth" is an **ownership contract**, not a label meaning "entered by hand, therefore source".

## 3. Mutable Data Signals When Source and Derived Values Are Both Written

| Observation | Design Risk | Evidence to Look For |
| --- | --- | --- |
| `lines`, `subtotalCents`, `amountDueCents` all have setters | Any caller can create an inconsistent state | Does any place skip the recomputation step? |
| Every method changing quantity calls `recalculateTotals()` | Adding a new method risks forgetting invalidation | Bug history, existing mutation paths |
| Multiple services compute `subtotal` with the same formula | **Duplicate Code** and potential **Shotgun Surgery** | Do formulas and boundary conditions share the same policy? |
| A view deeply reads `cart.lines` and computes totals itself | Possible **Feature Envy** | Should total belong to the cart/domain policy? |
| One class holds inputs, totals, shipping, email sending | Possible **Large Class** | Do responsibility groups change independently? |
| Long Method edits quantity, updates totals, cache, and DB | Ordering and side effects hard to control | Can pure calculation be separated from I/O? |
| Two places concurrently write the same derived field | Competing "two sources of truth" | Where are owner, versioning, and transactions? |

Do not conclude solely from field counts or complexity scores. A derived value stored for **performance or querying** can still be sound if it is a cache with a clear owner and can be verified. The problem lies in **a derived copy being treated as an independent source without consistency maintenance**.

## 4. Case Study: An Editable Cart Storing Two Redundant Totals

Assume a cart has:

- `lines`: each line holds `sku`, positive integer `quantity`, and non-negative integer `unitPriceCents`; each SKU appears only once.
- `discountCents`: fixed discount, non-negative integer.
- `subtotalCents`: sum of `unitPriceCents × quantity`.
- `amountDueCents`: `max(0, subtotalCents - discountCents)`.

Policy **allows discount to exceed subtotal** while amount due stays non-negative; unused discount does not become store credit. This is an **illustrative rule** to avoid conflating with negative-amount bugs; a real product may forbid discounts exceeding subtotal or use different rules. Examples use integer cents of a specific currency and do not cover taxes, fees, refunds, or extreme overflow inputs.

### 4.1. Code Before Refactoring: Two Totals Stored as Mutable State

```ts
type CartLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

function validateLine(line: CartLine): void {
  if (!line.sku.trim()
      || !Number.isSafeInteger(line.unitPriceCents)
      || line.unitPriceCents < 0
      || !Number.isSafeInteger(line.quantity)
      || line.quantity <= 0) {
    throw new Error("Invalid cart line");
  }
}

class CartDraft {
  private readonly lines: CartLine[] = [];
  private discountCents = 0;
  private subtotalCacheCents = 0;
  private amountDueCacheCents = 0;

  addLine(line: CartLine): void {
    validateLine(line);
    if (this.lines.some(item => item.sku === line.sku)) {
      throw new Error("Duplicate SKU");
    }
    this.lines.push({ ...line });
    this.refreshTotals();
  }

  changeQuantity(sku: string, quantity: number): void {
    const index = this.lines.findIndex(line => line.sku === sku);
    if (index < 0) throw new Error("SKU not found");
    const updated = { ...this.lines[index], quantity };
    validateLine(updated);
    this.lines[index] = updated;
    this.refreshTotals();
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
    this.refreshTotals();
  }

  subtotalCents(): number {
    return this.subtotalCacheCents;
  }

  amountDueCents(): number {
    return this.amountDueCacheCents;
  }

  private refreshTotals(): void {
    this.subtotalCacheCents = this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    this.amountDueCacheCents = Math.max(
      0, this.subtotalCacheCents - this.discountCents
    );
  }
}
```

The code above **does not exhibit an active bug**: every existing mutating method calls `refreshTotals()`. Yet it forces developers to remember an extra obligation after every edit to source data.

Suppose a new feature adds `removeLine` and the author forgets to refresh:

```ts
// Example of an easy-to-introduce bug if added to the old version:
removeLine(sku: string): void {
  const index = this.lines.findIndex(line => line.sku === sku);
  if (index < 0) throw new Error("SKU not found");
  this.lines.splice(index, 1);
  // Forgot refreshTotals(): totals still reflect old lines.
}
```

This `removeLine` snippet **only illustrates a bug that could be introduced later**, not part of the complete implementation above. Tests calling only `addLine()` and `applyDiscountCents()` can still pass; a line-removal test catches the drifted state.

### 4.2. Dependencies Between Fields

```mermaid
flowchart LR
    L["lines: unitPriceCents + quantity"] --> S["subtotalCents = sum(lines)"]
    D["discountCents"] --> A["amountDueCents"]
    S --> A
    A --> U["Checkout UI / quote preview"]
    S --> V["Cart summary"]
```

The diagram shows `subtotalCents` depends on `lines`; `amountDueCents` depends on `subtotalCents` and `discountCents`. They are **derived values**, not independently editable data, within the scope of an **unfinalized cart**.

If all are stored in mutable form, two invariants must be protected:

```text
subtotalCacheCents === Σ(line.unitPriceCents * line.quantity)
amountDueCacheCents === max(0, subtotalCacheCents - discountCents)
```

As update paths multiply, more places can break these two invariants. The clearest issue is not caching itself, but **a cache without clear benefit that adds synchronization obligations**.

## 5. After Refactoring: Store Inputs, Compute Derived Values on Read

A straightforward approach is to store only `lines` and `discountCents`. Pricing methods compute from **current state**. This is an **alternative version** of `CartDraft` for the previous section; do not declare two classes with the same name in the same scope.

```ts
class CartDraft {
  private readonly lines: CartLine[] = [];
  private discountCents = 0;

  addLine(line: CartLine): void {
    validateLine(line);
    if (this.lines.some(item => item.sku === line.sku)) {
      throw new Error("Duplicate SKU");
    }
    this.lines.push({ ...line });
  }

  changeQuantity(sku: string, quantity: number): void {
    const index = this.lines.findIndex(line => line.sku === sku);
    if (index < 0) throw new Error("SKU not found");
    const updated = { ...this.lines[index], quantity };
    validateLine(updated);
    this.lines[index] = updated;
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  amountDueCents(): number {
    return Math.max(0, this.subtotalCents() - this.discountCents);
  }

  snapshot(): {
    lines: CartLine[];
    discountCents: number;
    subtotalCents: number;
    amountDueCents: number;
  } {
    const subtotalCents = this.subtotalCents();
    return {
      lines: this.lines.map(line => ({ ...line })),
      discountCents: this.discountCents,
      subtotalCents,
      amountDueCents: Math.max(0, subtotalCents - this.discountCents)
    };
  }
}
```

### What Changed and What Didn't?

- `lines` and `discountCents` remain **state owned by the cart**.
- `subtotalCents()` and `amountDueCents()` keep the same read API as before, without two cached fields that can drift.
- Data-updating commands no longer have to remember calling `refreshTotals()`.
- `snapshot()` returns derived values **computed in the same read** and copies lines containing primitive fields; callers mutating the returned object cannot mutate the cart.
- Validation, errors, formulas, and clamping policy for existing usage paths are preserved from the previous example.

**Getters are not always right:** if summing tens of millions of lines at very high frequency, recomputing on every read can be costly. Then caching/materialization is a reasonable candidate, provided you design **invalidation and ownership** instead of abandoning consistency rules.

### Unresolved Risks in the Example

- `subtotalCents()` can exceed the safe integer limit if line count/prices/quantities are huge. The example lacks a total limit constraint; real monetary systems must validate or use appropriate numeric types.
- In the example, lines only contain primitives and are copied on add/snapshot; if data contains nested objects or mutable arrays, corresponding copy/immutable strategies are needed.
- Never use `snapshot()` of an editable cart to claim a transaction has been finalized. Finalizing a price is a different **lifecycle transition and contract**.

## 6. When **Not** to Recompute: Finalized Amounts Are Historical Source of Truth

Assuming "a value computed by a formula is always derived data" is a common design mistake. Compare two contexts:

| Context | What Should Be Shown? | Appropriate Source of Truth |
| --- | --- | --- |
| Editable shopping cart | Current amount per current lines and discount | Cart's `lines` + `discountCents` + current rules |
| Issued quote still within validity | Price committed within the quote's scope | Snapshot of quote prices and terms |
| Confirmed order | Amount accepted at placement | `finalizedAmountCents` or authoritative transaction/snapshot record |
| Captured payment | Actual amount confirmed by gateway | Recorded payment transaction/event |
| Outstanding receivable balance | Result of effective ledger entries and payments | Ledger/reconciliation per accounting contract |

Suppose a pre-order cart had two lines with `subtotal=2500` and `discount=300`, so `amountDue=2200` cents. Later the catalog price increases or voucher policy changes. If the order was finalized at 2200 cents, **do not recompute the receipt by reading current prices** and claim the new number is "more accurate".

### Illustrative Snapshot Model

```ts
type FinalizedOrder = Readonly<{
  id: string;
  currency: "USD";
  finalizedAtEpochMs: number;
  finalizedAmountCents: number;
  pricingPolicyVersion: string;
}>;

function amountOnReceiptCents(order: FinalizedOrder): number {
  // Receipt uses the finalized amount of this exact order.
  return order.finalizedAmountCents;
}
```

This is an example of **an order using USD**; not every currency uses cents like USD. The purpose of `finalizedAmountCents` is to **preserve historical truth**, not act as a cache to arbitrarily recompute or overwrite. Policy version aids traceability, yet **knowing only the version is insufficient** if old rules or external data sources can no longer be reproduced.

### Derived Data at Time A Can Become Source Data at Time B

```mermaid
flowchart LR
    A["Editable cart: lines + discount"] --> B["Compute current amountDue"]
    B --> C["Customer confirms / policy finalizes"]
    C --> D["Order finalized: finalized amount"]
    D --> E["Receipt / audit"]
    A --> F["Change quantity or discount"]
    F --> B
```

From `A` to `B`: derived amount is recomputed as source data changes. After `C`: the amount in `D` carries the meaning of **committed**. On finalized data, any needed adjustment might be an accounting entry/refund/credit or a new event, **not silently overwriting the old number**.

## 7. Caches, Memoization, and Materialized Views: Storing Derived Values Remains Valid

When a formula is expensive or data is queried constantly, "derived" does not mean recomputing on every read. Three common options exist:

| Option | Characteristics | When Suitable | Main Risk |
| --- | --- | --- | --- |
| **Compute on demand** | Does not store derived value | Cheap formula, inputs at hand, moderate frequency | Repeated computation may cost CPU |
| **Internal cache/memoization** | Stores result with input version | Read-heavy, write-light, owner controls mutation | Forgotten invalidation → stale cache |
| **Persisted projection/materialized view** | Stores query results in storage | Large aggregations, reporting/read models | Lag, replay, event ordering, rebuild strategy |

### 7.1. Caches Must Have a Key and Expiration/Invalidation Rule

If every change to `lines` or `discountCents` passes through one owner, you can increment `version` on successful mutation. The cache is used only when the cache version matches the cart version:

```ts
type Totals = Readonly<{
  subtotalCents: number;
  amountDueCents: number;
}>;

class CartTotalsCache {
  private version = 0;
  private cached?: { version: number; totals: Totals };

  // Call after an operation mutating source data completes successfully.
  invalidateAfterMutation(): void {
    this.version += 1;
    this.cached = undefined;
  }

  read(computeFromCurrentSource: () => Totals): Totals {
    if (this.cached?.version === this.version) {
      return this.cached.totals;
    }
    const totals = computeFromCurrentSource();
    this.cached = { version: this.version, totals };
    return totals;
  }
}
```

This is a **model illustrating the invalidation idea**, not a class dropped straight into `CartDraft` above. In a real design, whoever owns the source data must also control the cache; if callers forget to call `invalidateAfterMutation()`, the old bug returns. Using a version token works when **no mutation path bypasses the owner**; do not create a public cache that every caller must manually synchronize.

If a derived value depends on **exchange rates, clocks, policy versions, or external service prices**, the cache version must reflect those dependencies too, or use appropriate TTL/invalidation and staleness rules. Incrementing version only when editing the cart will not refresh data fetched elsewhere.

### 7.2. Materialized Views Are Copies With Consistency Rules

In a separated read/write architecture, an `order_summary` table might store totals for reporting. When source data changes, the system updates the projection via transaction or event; **eventual consistency** may apply.

You must define:

- **Authoritative source:** event log, transactional database, or finalized snapshot?
- **Acceptable latency:** how stale a result can users tolerate?
- **Update mechanism:** transaction, outbox, queue, change data capture?
- **Idempotency/ordering:** how are duplicate, late, or out-of-order events handled?
- **Rebuildability:** can the projection be rebuilt from the origin?
- **Drift monitoring:** are there metrics or reconciliation processes?

Cache staleness is a **risk to manage**, not proof that caching is inherently wrong. Yet a projection must not become an **independent write source** unless the contract allows it.

### 7.3. When Computation Is No Longer "Pure", the Problem Gets Harder

If `calculateTotal()` calls `Date.now()`, random, an exchange-rate service, or a database, the result no longer depends solely on `lines` and `discountCents`. To reproduce it, you must snapshot **external data, timestamp, and policy version**. Otherwise, deleting the total field and "recomputing anytime" can yield a different answer.

A helpful design approach is passing **data fetched at the right point in time** into a pure calculation:

```ts
type PricingContext = Readonly<{
  policyVersion: string;
  shippingFeeCents: number;
}>;

function calculateQuotedAmountCents(
  subtotalCents: number,
  discountCents: number,
  context: PricingContext
): number {
  return Math.max(
    0,
    subtotalCents - discountCents + context.shippingFeeCents
  );
}
```

In this example `policyVersion` is kept for traceability; the formula does not directly use it. In a real system, a policy version might select **a different algorithm**. Simply adding a version field to an object does not prove formulas remain equivalent over time.

## 8. Tests Protecting Source–Derived Relationships Before/After Refactoring

**Characterization tests** record currently confirmed behavior for comparison across structural changes. When fixing a known synchronization bug, state clearly that it is an **intentional behavioral change**, rather than equating it with pure refactoring.

Tests use **Vitest**; they can run against either version of `CartDraft` in Sections 4 and 5, without declaring both under the same name:

```ts
import { describe, expect, it } from "vitest";

describe("CartDraft derived totals", () => {
  it("computes subtotal and amount due from source data", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
    cart.addLine({ sku: "B", unitPriceCents: 250, quantity: 2 });
    cart.applyDiscountCents(300);

    expect(cart.subtotalCents()).toBe(2500);
    expect(cart.amountDueCents()).toBe(2200);
  });

  it("changing quantity updates both derived totals correctly", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
    cart.addLine({ sku: "B", unitPriceCents: 250, quantity: 2 });
    cart.applyDiscountCents(300);

    cart.changeQuantity("A", 3);
    expect(cart.subtotalCents()).toBe(3500);
    expect(cart.amountDueCents()).toBe(3200);
  });

  it("does not make amount due negative when discount is large", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 200, quantity: 1 });
    cart.applyDiscountCents(500);

    expect(cart.subtotalCents()).toBe(200);
    expect(cart.amountDueCents()).toBe(0);
  });

  it("invalid inputs do not update state", () => {
    const cart = new CartDraft();
    cart.addLine({ sku: "A", unitPriceCents: 400, quantity: 2 });

    expect(() => cart.changeQuantity("A", 0))
      .toThrow("Invalid cart line");
    expect(() => cart.applyDiscountCents(-1))
      .toThrow("Invalid discount");
    expect(() => cart.addLine({
      sku: "A", unitPriceCents: 10, quantity: 1
    })).toThrow("Duplicate SKU");

    expect(cart.subtotalCents()).toBe(800);
    expect(cart.amountDueCents()).toBe(800);
  });
});
```

These tests verify **the accepted contract** on both implementations. When adding line deletion or price editing paths, tests must cover the new path to avoid accidentally leaving a stale cache.

### 8.1. Snapshot-Specific Test for the After Version

```ts
it("snapshot is not a path to mutate cart source data", () => {
  const cart = new CartDraft();
  cart.addLine({ sku: "A", unitPriceCents: 1000, quantity: 2 });
  const view = cart.snapshot();

  view.lines[0] = { sku: "A", unitPriceCents: 10, quantity: 1 };
  view.discountCents = 900;

  expect(cart.subtotalCents()).toBe(2000);
  expect(cart.amountDueCents()).toBe(2000);
});
```

This test illustrates a snapshot **copying the outer layer and primitive fields**; with nested data, design deep copies or immutable values. Do not run this test on the "before" class since it lacks `snapshot()`; it is a test for **the new API**.

### 8.2. Test Preventing Recomputation of Finalized Amounts

```ts
it("receipt keeps finalized amount, not computed from current cart", () => {
  const finalized: FinalizedOrder = {
    id: "O-1",
    currency: "USD",
    finalizedAtEpochMs: 1750000000000,
    finalizedAmountCents: 2200,
    pricingPolicyVersion: "2025-A"
  };

  const editedCart = new CartDraft();
  editedCart.addLine({
    sku: "A", unitPriceCents: 1500, quantity: 2
  });

  expect(editedCart.amountDueCents()).toBe(3000);
  expect(amountOnReceiptCents(finalized)).toBe(2200);
});
```

The example has no real link between the new cart and finalized order; the test stresses that **the display source for a receipt is the finalized record**, not a price computed from live data. In a real system, add API/database/event tests, order-freezing rules, and valid adjustment entries.

### 8.3. Testing Invariant Relationships Instead of Single Examples Only

You can add property-based tests over valid inputs or fixed-seed test loops to verify:

```text
subtotalCents(cart) == sum(line.unitPriceCents * line.quantity)
amountDueCents(cart) == max(0, subtotalCents(cart) - discountCents(cart))
amountDueCents(cart) >= 0
```

These are **relationships to test within allowable arithmetic bounds**, not slogans applying to every currency. When using JavaScript `number` with huge inputs, addition can lose precision; maintaining real invariants requires range constraints or switching to appropriate numeric types.

## 9. Watch Out for Mutable Data Leaking Past Ownership Boundaries

Even without storing derived totals, an exposed mutable reference can cause trouble:

```ts
class UnsafeCart {
  readonly lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }> = [];
}

const cart = new UnsafeCart();
cart.lines.push({ unitPriceCents: 100, quantity: 1 });
cart.lines[0].quantity = -10; // Bypasses validation if caller can mutate.
```

`readonly` on an **array property** in TypeScript only prevents reassigning the property itself, not `push()` or mutating elements. `ReadonlyArray<T>` blocks some mutations at type-check time, yet does not deep-freeze objects at runtime. Therefore choose one of these approaches:

- Private/encapsulated state, with all modifications going through methods obligated to maintain invariants.
- Immutable records/values and pure functions returning validated new states.
- Snapshots/copies when returning data to callers or mappers.
- Transaction/version synchronization in storage when multiple concurrent writers exist.

If two modules both independently update `discountCents` and `amountDueCents`, merely adding `getAmountDue()` does not fix **multiple write sources**.

## 10. Persistence: Derived Does Not Mean Immediately Deleting DB Columns

Switching from an internal cache to computing on read **does not necessarily** require dropping `subtotal_cents` or `amount_due_cents` columns from the database. In real projects, distinguish:

| Case | Approach | What to Verify |
| --- | --- | --- |
| Legacy DTO has total fields for UI | Mapper computes from domain state to preserve legacy contract | JSON payload and `null`/missing field handling |
| DB table has derived total column for queries | May keep as a persisted projection | Update owner, transactions, rebuild mechanism |
| Finalized order has `finalized_amount` | Keep as authoritative snapshot | Never overwrite when live catalog/policy changes |
| Obsolete cache with no remaining callers | Can remove after inventory | Public APIs, reports/BI/jobs outside repo |
| Data migration from old schema | Can use expand–migrate–contract based on compatibility | Legacy data, client versions, rollback |
| Event payload requires total value | Compute/freeze at the exact moment event is emitted | Semantic versioning, contract tests, duplicate event handling |

### Concurrency Issue: Multiple Writers Can Break Invariants Despite Correct Domain Methods

Suppose two requests read the same cart; one changes quantity and the other applies a discount. Each request calculates the right total from **its own snapshot**, yet if both DB records are overwritten unchecked, the final state can suffer a *lost update*. Compute-on-demand resolves **synchronizing derived fields within one instance**, without guaranteeing transactions across multiple writers.

Where needed, evaluate optimistic locking/version checks, transaction isolation, atomic updates, or event sourcing per the real system. Concurrency/integration tests supplement unit tests rather than being automatically implied by writing pure getters.

## 11. Common Wrong Choices

### 11.1. Deleting Every Computable Field, Including Finalized Prices

A developer sees `finalizedAmountCents`, thinks "this can be recomputed from lines", and deletes it from confirmed orders. If prices, taxes, vouchers, exchange rates, or policies change after finalization, receipts can change. **Distinguish contract snapshots from caches** before deleting.

### 11.2. Keeping Derived Totals Public to "Save Computation"

```ts
type MutableCart = {
  lines: CartLine[];
  subtotalCents: number;
  amountDueCents: number;
};
```

This structure can be valid as a **snapshot DTO**, yet dangerous if callers are allowed to independently mutate all three fields and assume they stay consistent. There must be a clear owner and update rules, or switch to a read-only API.

### 11.3. Caching in One Place, Mutating in Another

Every `addItem` path calls invalidation, yet a cron job or mapper directly updates source data in the DB. The cache remains stale. Inventory **all writers**, including admin tools, migrations, workers, event consumers, and logic outside the main application.

### 11.4. Recomputing Historical Data Using Current Rules

Reading old line items while applying current price tables alters history. Reconstructing requires knowing **locked prices, policy versions, external inputs, and effective timestamps**. Even when reconstructible, finalized records may still need to be stored for legal/business audit contracts.

### 11.5. Treating Every Cached Value as "Two Sources of Truth" to Delete

Caching may be necessary for performance or integration; what must be eliminated is **two independent write sources lacking consistency mechanisms**. A cache with versioning, invalidation, TTL, rebuilds, and a clear owner is not necessarily a smell.

### 11.6. Changing Evaluation Order or Data-Fetch Timing During Refactoring

If the old function fetched the exchange rate once and summed, while the new version fetches the rate per line, results and I/O counts can change. If previously computed from a checkout snapshot and now computed at display time, business meaning can break. "Just removing a cache column" does not exempt checking side effects or read timing.

### 11.7. Over-Abstracting Just Because Many Fields Are Related

A `CartEverythingService` holding inputs, caches, event emission, DB updates, historical prices, and payment gateways can replace Mutable Data with a **Large Class**. Place formulas/validation with the data owner, keeping I/O orchestration and cross-system contracts at appropriate boundaries.

## 12. Decision Process: Store or Recompute?

```mermaid
flowchart TD
    A["Stored value spotted that can be computed by formula"] --> B["Identify meaning and timing"]
    B --> C{"Is it a snapshot / finalized value?"}
    C -- "Yes" --> D["Keep per historical and audit contract"]
    C -- "No" --> E["Check complete inputs + policy version"]
    E --> F{"Recomputable accurately and validly?"}
    F -- "No / unclear" --> G["Investigate dependencies or keep snapshot"]
    F -- "Yes" --> H["Evaluate computation cost"]
    H --> I{"Compute on demand good enough?"}
    I -- "Yes" --> J["Keep source only, compute on read"]
    I -- "No" --> K["Cache/projection with owner and invalidation"]
    J --> L["Test invariants, API, persistence"]
    K --> L
    D --> L
    G --> L
```

### Step 1 — Map the State

List source fields, derived fields, snapshots, caches, write/read sites, and external sources. Do not rely on names: a field named `total` could be the current amount due or the captured amount.

### Step 2 — Write the Formula and List Dependencies

E.g. `subtotal = sum(lines)`; `amountDue = max(0, subtotal - discount)`. Record timing, currency, rounding policy, price table, and external inputs if any. If two places use different formulas, confirm whether they are **independent rules or a missed-update bug**.

### Step 3 — State Invariants and Owner

Who can change `lines`? Who decides `discountCents`? Can amounts on an issued receipt be changed? Derived data is only stable when one owner manages **mutations and calculation rules**.

### Step 4 — Write Baseline Tests Along Usage Paths

Test adding lines, changing quantities, applying discounts, verifying errors leave data untouched, API payloads, and finalized snapshots. For cached values, test invalidation across every mutation path; for finalized values, test insulation from new policies.

### Step 5 — Refactor in One Small Step

For cheap derived values: replace stored fields with computation on source data, preserving read method signatures or boundary mappers. For necessary caches: define versioning/invalidation/owner; never let callers edit cached results directly.

### Step 6 — Check Persistence and Concurrency

Verify schemas/DTOs/events with consumers; add integration tests when ORMs, transactions, eventual consistency, or reporting queries depend on derived fields. Never drop columns or alter historical pricing paths unprompted.

### Step 7 — Evaluate Risk and Cost After Refactoring

Ask: does a `quantity` change still force editing three fields and multiple services? Can invalid contradictory states be created through valid APIs? Has read frequency raised CPU significantly? Are finalized prices preserved accurately? Success is **fewer sources of truth, accurate semantics, and lower maintenance cost**, not fewer fields at any cost.

## 13. Metrics and Evidence for Prioritization

| Signal | Helps Examine | Does Not Prove |
| --- | --- | --- |
| Number of mutable derived fields in a domain object | Where out-of-sync updates happen easily | Every field must be deleted |
| Number of methods needing to call `refreshTotals` | Sync burden when adding mutations | Caching is always harmful |
| Number of bugs where totals mismatch lines | Evidence consistency was broken | Caused solely by cache; could be policy or external data |
| Number of direct writers to state | Coupling and invariant-bypass risk | Every writer is invalid; could be a controlled mapper |
| On-demand computation time | Whether caching or projection is needed | Higher CPU automatically requires storing everything |
| Cache hit/miss, staleness, rebuild time | Operation of derived storage mechanisms | Cache is accurate at every moment |
| PRs modifying many places when formula changes | Shotgun Surgery/Duplicate Code | Syntactically similar changes share the same business rule |
| Contract tests for historical snapshots | Protection level for finalized values | All audit requirements are met |

Do not apply a fixed threshold like "more than two derived values is a smell". Prioritize **important, frequently changing data with multiple write paths and past drift**, while evaluating recomputation cost.

## 14. Practice Exercises

### Exercise A — Source and Derived Data in a Cart

A cart stores `lines`, `discountCents`, `subtotalCents`, and `amountDueCents`. A form edits `quantity`, yet one branch forgets to update the two totals. Which source of truth will you choose, what API changes will you make, and how will you test?

*Hint:* For an editable cart, use line items and discount as inputs; compute totals from current state. Test adding/editing quantities, large discounts, input errors, and verify no mutable references leak.

### Exercise B — Paid Amount Differs from Current Quote

An order captured **2200 cents**. The next day the catalog raises prices and the cart calculation returns **3000 cents**. Should the receipt amount be rewritten to 3000 to "stay in sync"?

*Hint:* No. `capturedAmount` or `finalizedAmount` is evidence of the prior transaction/contract. Distinguish recomputing a quote from traceable payment adjustments.

### Exercise C — Cache Depending on External Variables

The application caches `estimatedDeliveryFee` based on `weightGrams` and a fee table updated daily by an external service. The cache is cleared only when weight changes. Why can this be wrong, and how should dependencies be managed?

*Hint:* The result also depends on the fee table version or effective timestamp. You need cache keys/invalidation or TTL per contract and to identify the authoritative source; for finalized quotes, keep a fee snapshot.

### Exercise D — "Readonly" Yet Still Mutable

A class declares `readonly lines: CartLine[]` and returns `this.lines` via a getter. A controller calls `push` or edits `quantity` directly. What invariants can this break?

*Hint:* `readonly` does not automatically make an array immutable. Keep mutation behind the owner's API; use copies/immutable representations when returning data, and test that callers cannot alter source state.

### Exercise E — Two Requests Updating the Cart Concurrently

Request A increases quantity, request B applies a discount on the same cart. Each request computes the right total inside its own instance, yet the DB ultimately loses A's change. Does removing the `subtotalCents` field fix this?

*Hint:* No. This is a concurrency/lost-update problem at the storage layer; it needs transactions/version checks/atomic updates and matching integration tests.

### Exercise F — Should a Total Column Be Dropped?

A reporting table stores `dailyRevenueCents` aggregated from millions of transactions. Recomputing on every query is very slow, and up to 5 minutes of lag is acceptable. Should the summary table be dropped simply because it is derived?

*Hint:* Not necessarily. This can be an appropriate materialized projection. You need a source owner, lag definition, idempotent updates, rebuild strategy, drift checks, and staleness metrics.

### Decision Note Template for a Field

```text
Field:                  amountDueCents
Context:                Editable CartDraft
Meaning:                Current payable amount of the cart
Origin:                 lines + discountCents
Formula:                max(0, subtotal - discount)
Unit:                   USD cents, integer in the example
Timing:                 As of current cart read
Source data writers:    CartDraft.addLine/changeQuantity/applyDiscount
Reconstructible:        Yes, when inputs and policy are complete
Compute cost:           Measure at real scale
Decision:               Compute on demand; do not store mutable cache
Contracts to keep:      Read API, outputs, errors, snapshot mapper
Counter-example:        finalizedAmountCents of a finalized order
Tests:                  Add/change/discount/error, historical receipt
Remaining risks:        Overflow, external policy, multi-writer transactions
```

## Key Takeaways

**Distinguish source data from derived values by semantics, timing, and ownership.** For editable objects, if a value can be computed deterministically from source data and complete rules, prefer **one source of truth** and compute on read; use caching when performance truly requires it, with an owner, invalidation, and tests. For **finalized prices, transaction amounts, or historical snapshots**, do not delete or recompute them using current policies simply because a formula exists. Verify via **callers, invariants, tests, metrics, rule versions, and persistence contracts**, avoiding separate updates to interdependent mutable values. Good refactoring reduces contradictory states **while preserving business truth and observable behavior**.

# Encapsulating Data with Rules to Protect Valid State

**Encapsulation** is not merely changing `public` properties to `private` and generating getters/setters. The goal is placing **data and the rules deciding how that data may change** within the same responsibility boundary. Every write path into state must pass through that boundary, making it hard for other components to accidentally produce an invalid object.

In the **Design Foundations** chapter of the Code Smell module, this mindset helps identify symptoms such as *Data Class* (mainly holding data and setters), *Feature Envy* (external methods manipulating another object's data excessively), *Duplicate Code* (business checks repeated everywhere), and *Shotgun Surgery* (changing one rule forces editing many callers). These are signals to investigate, not reasons to force every object into becoming a large class.

This lesson answers four questions: **what is valid state, who is allowed to change it, which boundary should hold the rules, and how to verify whether encapsulation truly helps?**

## 1. Invariants: What Must Always Hold True?

An **invariant** is a condition that must hold across all observable states of an object after any public operation completes successfully. For an `Order`, let us provisionally define business rules:

1. Each line item has a non-empty `sku`; `quantity` is a positive integer; `unitPrice` is a non-negative integer in VND.
2. Each `sku` appears at most once in an order. For consistency, the example normalizes SKU with `trim()` and compares case-sensitively.
3. The total amount across lines is a JavaScript safe integer (`Number.isSafeInteger`); no multiplication or sum may exceed exact representation limits.
4. An order in `draft` status can add lines and update quantities. Once `submitted`, order contents cannot change.
5. Transitioning `draft → submitted` is only allowed when the order has at least one line; submitting twice is forbidden.

These rules are defined by the **example context**. A real system might merge duplicate SKUs, allow free items, include `paid` or `cancelled` statuses, or compute VAT. In that case, rewrite invariants to match the real domain rather than treating illustrative rules as universal standards.

We can distinguish three kinds of conditions:

| Condition Type | Question | Example |
| --- | --- | --- |
| **Precondition** | Is the operation's input valid? | `addLine` accepts a positive integer quantity |
| **Object invariant** | After a successful operation, is the object still consistent? | All lines have positive quantity; total is a safe integer |
| **Postcondition** | What has the operation committed to? | After `submit()` succeeds, `status === "submitted"` |

One invariant may require multiple preconditions and coordinated updates. For example, updating quantity must check not only the new `quantity`, but also whether the new `total` overflows the safe integer range.

## 2. Before: Open Data and Rules Living Outside

The following TypeScript example lets other components write directly into the object:

```ts
type OrderStatus = "draft" | "submitted";

type OrderLine = {
  sku: string;
  unitPrice: number; // VND
  quantity: number;
};

class MutableOrder {
  status: OrderStatus = "draft";
  lines: OrderLine[] = [];
}

function submitOrder(order: MutableOrder): void {
  if (order.status !== "draft") {
    throw new Error("ORDER_NOT_DRAFT");
  }
  if (order.lines.length === 0) {
    throw new Error("EMPTY_ORDER");
  }
  order.status = "submitted";
}

const order = new MutableOrder();
order.lines.push({ sku: "BOOK", unitPrice: 100_000, quantity: 1 });
submitOrder(order);

// Another caller can still mutate a submitted order:
order.lines[0].quantity = -5;
// And can bypass submitOrder altogether:
order.status = "draft";
```

The `submitOrder` function validates, yet **cannot control all write paths**. Controllers, handlers, jobs, or tests can mutate `lines` and `status` directly. When validation policy changes, developers must trace every getter/setter call or array access to see where rules still apply.

| Symptom to Inspect | Risk |
| --- | --- |
| Writing directly to `order.lines` from many places | Bypasses quantity, SKU, and amount-limit checks |
| Arbitrary setter for `status` | Skips states, mutates finalized orders |
| Controller A and job B both check for empty orders | Rules are duplicated; prone to drift when business changes |
| External functions repeatedly read `Order` data to decide whether edits are allowed | State-transition decision responsibility is separated from the data |

This is a symptom of missing change boundaries, not proof of a bug merely because fields are `public`. A DTO used solely for transferring data, holding no business invariants, may be completely fine with public properties.

## 3. After: Exposing Only Valid Actions

We redesign `Order`'s API around **business intent**: `addLine`, `changeQuantity`, and `submit`. Internal state uses JavaScript `#` private fields; external code receives only a snapshot of line items, never the internal array. Calculations and checks run before mutation to avoid leaving the object half-updated if an operation throws.

```ts
type OrderStatus = "draft" | "submitted";

type OrderLine = Readonly<{
  sku: string;
  unitPrice: number; // VND, integer
  quantity: number;
}>;

class Order {
  #status: OrderStatus = "draft";
  #lines: OrderLine[] = [];

  get status(): OrderStatus {
    return this.#status;
  }

  get lines(): ReadonlyArray<OrderLine> {
    // Copy both array and each element: do not leak internal references.
    return this.#lines.map((line) => ({ ...line }));
  }

  get total(): number {
    return this.#lines.reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0
    );
  }

  addLine(candidate: OrderLine): void {
    this.requireDraft();

    const sku = candidate.sku.trim();
    if (sku.length === 0) {
      throw new Error("INVALID_SKU");
    }
    if (
      !Number.isSafeInteger(candidate.quantity) ||
      candidate.quantity <= 0
    ) {
      throw new Error("INVALID_QUANTITY");
    }
    if (
      !Number.isSafeInteger(candidate.unitPrice) ||
      candidate.unitPrice < 0
    ) {
      throw new Error("INVALID_PRICE");
    }
    if (this.#lines.some((line) => line.sku === sku)) {
      throw new Error("DUPLICATE_SKU");
    }

    const amount = candidate.unitPrice * candidate.quantity;
    if (
      !Number.isSafeInteger(amount) ||
      !Number.isSafeInteger(this.total + amount)
    ) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    // Mutate only after all checks succeed.
    this.#lines.push({
      sku,
      unitPrice: candidate.unitPrice,
      quantity: candidate.quantity,
    });
  }

  changeQuantity(sku: string, quantity: number): void {
    this.requireDraft();
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const index = this.#lines.findIndex((line) => line.sku === sku);
    if (index < 0) {
      throw new Error("LINE_NOT_FOUND");
    }
    const original = this.#lines[index]!;
    const nextAmount = original.unitPrice * quantity;
    if (!Number.isSafeInteger(nextAmount)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    const previousAmount = original.unitPrice * original.quantity;
    const nextTotal = this.total - previousAmount + nextAmount;
    if (!Number.isSafeInteger(nextTotal)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    this.#lines[index] = { ...original, quantity };
  }

  submit(): void {
    this.requireDraft();
    if (this.#lines.length === 0) {
      throw new Error("EMPTY_ORDER");
    }
    this.#status = "submitted";
  }

  private requireDraft(): void {
    if (this.#status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
  }
}
```

Usage example:

```ts
const order = new Order();
order.addLine({ sku: "BOOK", unitPrice: 100_000, quantity: 2 });
order.changeQuantity("BOOK", 3);
order.submit();

console.log(order.total);  // 300000
console.log(order.status); // "submitted"

// order.changeQuantity("BOOK", 4); // Throws ORDER_NOT_DRAFT
// order.status = "draft";          // Type-check error: read-only
// order.lines.push(...);           // Type-check error: readonly array
```

**Core point:** Callers do not decide in which state `Order` may be modified. A caller only requests an action, and `Order` determines whether that action is valid. Consequently, a request to change the rule "can a submitted order have its quantity edited?" has a clear place to inspect.

## 4. Reading Impact on Responsibility, Dependencies, and State

Compare by **state mutation paths** rather than just counting getters, setters, or lines:

| Scenario | Before: `MutableOrder` | After: `Order` |
| --- | --- | --- |
| Adding a line with negative quantity | Caller can `push` directly | `addLine` rejects with `INVALID_QUANTITY` |
| Submitting an empty order | `submitOrder` blocks it, yet other callers can assign `status` | Only `submit()` changes status and requires at least one line |
| Adding a duplicate SKU line | Public array offers no self-protection | `addLine` checks for existing SKU |
| Changing quantity after submit | Can mutate `lines` elements | `changeQuantity` calls `requireDraft` before mutating |
| Exceeding exact monetary integer range | Can silently produce incorrect totals | `addLine` and `changeQuantity` verify line amount and new total |
| Caller retains input/output references | Can mutate data externally without object knowing | `Order` stores copies and returns a snapshot copying each line |
| Testing rules | Must audit all callers mutating state | Centralized public API to test valid and invalid inputs |

This is a shift in **decision ownership**, not just file layout. `Order` is responsible for preserving the conditions that belong to itself. Controllers or services no longer need to remember to check `status`, then integers, then recalculate total before updating quantity. The object performs the operation as a whole.

### Why Adding Getters/Setters Alone Is Not Enough

The snippet below still has holes even though storage properties are `private`:

```ts
class WeakOrder {
  private items: OrderLine[] = [];

  getItems(): OrderLine[] {
    return this.items; // Leaks the internal array itself!
  }

  setStatus(status: OrderStatus): void {
    // Caller is allowed to force any status.
    this.status = status;
  }

  private status: OrderStatus = "draft";
}
```

A caller can call `getItems().push(...)` to bypass every check. `setStatus("submitted")` likewise does not express submit preconditions; it merely assigns a value. APIs should favor domain-meaningful actions such as `submit`, `changeQuantity`, `cancel` (if the business supports cancellation), with appropriate preconditions.

### Copying Data Is Also Part of Encapsulation

`ReadonlyArray` and `Readonly<T>` only prevent certain writes **at TypeScript type-check time**. They do not freeze objects at runtime and do not protect against plain JavaScript, type assertions, or leaked references. Therefore, the example proactively copies in both directions:

```ts
const source = { sku: "BOOK", unitPrice: 100_000, quantity: 2 };
const order = new Order();
order.addLine(source);

source.quantity = -9;      // Only mutates source.
console.log(order.total);  // Still 200000.

const view = order.lines;
// Next line intentionally casts to simulate non-readonly JS code:
(view[0] as { quantity: number }).quantity = -9;
console.log(order.total);  // Still 200000.
```

For nested data like `options: { ... }` or `address: { ... }`, shallow copying with `{ ...line }` is **not enough**: intentional deep copying, immutable structures, or truly immutable value objects are required. Never directly return internal mutable `Map`, `Set`, `Date`, arrays, or objects if they hold state that must be protected.

## 5. Which Boundary Should Own Validation?

Good encapsulation does not mean an entity must do everything itself. Place rules where sufficient information exists to decide and where all relevant mutation paths must pass.

| Boundary | Appropriate Responsibility | Example |
| --- | --- | --- |
| **API / input boundary** | Validate untrusted payload shape, types, formats, and request limits | Parse JSON into an `OrderLine` whose `sku` is a string |
| **Entity / domain object** | Protect single-object invariants and internal state transitions | Forbid editing `submitted` orders; line items have positive quantity |
| **Domain service / policy** | Rules spanning multiple objects or policy variants that do not fit one object | Calculate discounts across membership and campaigns |
| **Application service** | Orchestrate data access, authorization, external system calls | Load order, verify edit permission, call `order.submit()`, save |
| **Database / transaction** | Guard against concurrent updates or bypassing the object, keep integrity constraints | Unique constraints, version checks, atomic updates |

For example, `Order` can ensure its own state is not changed illegally, yet **cannot by itself prove the authenticated caller has permission to edit another customer's order**. That is typically the application service's responsibility based on verified access rights. Likewise, a valid `Order` instance in memory does not guarantee two concurrent requests won't overwrite each other in the database.

A reasonable flow for a quantity-change request:

```text
HTTP/CLI message
    │
    ▼
Parse + validate input data
    │
    ▼
Application service (check authorization, load order)
    │
    ▼
Order.changeQuantity(sku, quantity)
    │  ├─ only editable in draft
    │  ├─ positive integer quantity
    │  └─ valid new amount
    ▼
Repository saves within transaction + version check
    │
    ▼
Return result / emit event after successful save
```

At the API boundary, TypeScript types do not replace runtime validation for untrusted payloads. For example, `candidate.sku.trim()` in `Order.addLine` assumes the caller has already converted the payload into an `OrderLine` with a proper `sku` string. If the API receives JSON with `sku: null` and casts it directly into the entity, it can throw a JavaScript type error instead of a domain error. Parse and validate shape first; the entity still protects essential invariants even when callers do not know pricing policies or order lifecycle rules.

**In-memory invariants and persistence consistency are two separate problems.** If two processes concurrently read an order at version `v=3`, mutate it, and save, one process can overwrite the other's work. Use optimistic locking (update `WHERE id=? AND version=3` and increment version), transactions, or an equivalent mechanism. If the system has multiple DB write paths, DB constraints should help protect data when the object is bypassed. For orders stored under older versions, the path that rehydrates objects from the database must also validate or deliberately handle invalid legacy state.

## 6. Verifying with Tests: Invariants Must Hold Across All Public Paths

The test example below uses Vitest and the `Order` class from section 3. Tests focus on **post-operation state**, including failure cases where the object must retain its prior data intact.

```ts
import { describe, expect, it } from "vitest";

describe("Order invariants", () => {
  it("cannot submit an empty order", () => {
    const order = new Order();

    expect(() => order.submit()).toThrow("EMPTY_ORDER");
    expect(order.status).toBe("draft");
    expect(order.lines).toEqual([]);
  });

  it("rejects invalid lines without mutating state", () => {
    const order = new Order();
    expect(() =>
      order.addLine({ sku: "A", unitPrice: 100_000, quantity: -1 })
    ).toThrow("INVALID_QUANTITY");

    expect(order.total).toBe(0);
    expect(order.lines).toHaveLength(0);
  });

  it("normalizes SKU and rejects duplicate SKUs", () => {
    const order = new Order();
    order.addLine({ sku: " A ", unitPrice: 100, quantity: 2 });

    expect(() =>
      order.addLine({ sku: "A", unitPrice: 100, quantity: 1 })
    ).toThrow("DUPLICATE_SKU");
    expect(order.lines).toHaveLength(1);
    expect(order.lines[0]!.sku).toBe("A");
    expect(order.total).toBe(200);
  });

  it("disallows edits or resubmission after submission", () => {
    const order = new Order();
    order.addLine({ sku: "A", unitPrice: 100, quantity: 2 });
    order.submit();

    expect(() => order.changeQuantity("A", 3))
      .toThrow("ORDER_NOT_DRAFT");
    expect(() => order.addLine({
      sku: "B", unitPrice: 100, quantity: 1,
    })).toThrow("ORDER_NOT_DRAFT");
    expect(() => order.submit()).toThrow("ORDER_NOT_DRAFT");
    expect(order.total).toBe(200);
    expect(order.status).toBe("submitted");
  });

  it("does not update when new total exceeds safe integer range", () => {
    const order = new Order();
    order.addLine({
      sku: "A",
      unitPrice: Number.MAX_SAFE_INTEGER,
      quantity: 1,
    });

    expect(() => order.changeQuantity("A", 2))
      .toThrow("AMOUNT_OVERFLOW");
    expect(order.lines[0]!.quantity).toBe(1);
    expect(order.total).toBe(Number.MAX_SAFE_INTEGER);
  });

  it("cannot be mutated through external references", () => {
    const order = new Order();
    const input = { sku: "A", unitPrice: 10, quantity: 2 };
    order.addLine(input);

    input.quantity = 999;
    (order.lines[0]! as { quantity: number }).quantity = 999;

    expect(order.lines[0]!.quantity).toBe(2);
    expect(order.total).toBe(20);
  });
});
```

In a real system, add tests for allowed state transitions, rehydration from storage, callers using plain JavaScript or untrusted inputs, concurrent updates, and transaction boundaries. If orders have large line counts, measure the cost of recalculating `total` and scanning arrays by SKU before optimizing with an indexed structure; the sample code prioritizes invariant clarity.

## 7. Identifying Code Smells and Choosing the Right Level of Encapsulation

Do not conclude "needs refactoring" merely upon seeing a class with public fields. Look for **evidence of a rule needing protection that is currently scattered or easily bypassed**:

| Observed Symptom | Questions to Verify | Possible Change Direction |
| --- | --- | --- |
| Many places check `status === "draft"` before mutating data | Has any edit path forgotten the check? Is the rule genuinely identical? | Move mutation operation and preconditions into the entity |
| Controllers manipulate `order.lines` directly | Can callers create negative quantities, duplicate SKUs, or wrong totals? | Keep collection private, expose clearly named actions |
| Changing a rule forces editing many callers | Do those places share one responsibility or differ intentionally? | Centralize shared invariants; keep distinct policies at their proper boundaries |
| Tests must spin up a database just to test submit preconditions | Does the status check genuinely require I/O? | Test the entity independently; push persistence to application services |
| `Order` class increasingly knows SDKs, email, payment | Is it pulling in responsibilities outside order state? | Keep the entity focused on invariants; leave I/O in services/adapters |

After scoping, you can record the number of direct state write paths, duplicates of the same check, bug history from invalid states, modules touched when a rule changes, and test setup difficulty. These metrics **help prioritize**; they do not automatically prove every public field is a code smell or every class needs an interface.

### Not All Data Needs a Behavioral Entity

- **DTOs, API responses, event payloads:** primary purpose is transporting data; types, schema validation, and immutable structures usually fit better than a class full of methods.
- **Value objects:** values like `Money`, `EmailAddress`, or `DateRange` can be constructed through a validating factory and remain immutable throughout their lifetime. No setters or internal mutators are needed.
- **Lifecycle entities:** `Order` has state-transition operations, so placing rules inside the same object centralizes mutation authority.
- **Rules depending on external systems or multiple aggregates:** consider domain services, application services, and transactions rather than stuffing everything into a "God Object."

In the example above, safe integers were used to avoid floating-point representation bugs in the lesson. For multi-currency money, exchange rates, taxes, or decimals, consider a `Money` value object using appropriate minor units/decimals and well-defined rounding rules. Creating such an abstraction must be driven by real requirements.

### Refactoring and Business Changes Must Be Separated

Suppose old code **allowed** submitting empty orders and such records exist in the database. A new version rejecting empty orders introduces an **intentional behavioral change**, no longer a pure behavior-preserving refactoring. Before enabling the new rule, inspect existing data, write characterization tests for legacy behavior, confirm requirements with domain owners, prepare a legacy data handling plan, and test compatibility flows.

Similarly, if several components mutate the `lines` array directly, replacing them with `addLine` and `changeQuantity` requires inspecting every caller. Some may rely on replacing lines, removing lines, or merging SKUs that the new API does not yet support. A good encapsulation boundary must express **all valid business actions**, not merely lock fields and force callers to work around it.

## 8. Reading and Discussion Exercises

**Scenario A.** A nightly data-sync job calls `order.lines.push(...)`. After making `lines` private, the job fails to compile. Should we reopen a writable getter or add an action?

Hint: determine the job's true purpose. If it adds lines while the order is still `draft`, use `addLine`. If the job must adjust `submitted` orders to handle operational discrepancies, that is a *different use case* requiring its own rules, permissions, and audit trail. Never work around it by returning a mutable array.

**Scenario B.** Two concurrent requests both read a `draft` order, each adds a different SKU, and both save. Each temporary object satisfies every invariant. Why can data still be lost?

Hint: single-object invariants do not prevent *lost updates* at the storage boundary. Concurrency control, version checks, or transactions matching storage semantics are required.

**Scenario C.** An `OrderResponse` DTO has all `public readonly` fields and no business methods. Must we create an `OrderResponseService` or turn it into a domain entity?

Hint: no. If the DTO only carries a snapshot to the API, this simple design fits its purpose. Ask whether the object owns invariants and a lifecycle that needs protection.

**Scenario D.** A team proposes replacing `changeQuantity` with `setLines` for flexibility. What could be lost?

Hint: `setLines` widens the mutation surface; callers may have to understand duplicate SKUs, totals, statuses, and update rules themselves. If the business genuinely needs whole-cart replacement, define a `replaceLines` action with clear preconditions and postconditions that validates all new data before replacing.

## 9. Review Checklist

1. Are valid states and allowed state transitions explicitly documented?
2. Do all creation and mutation paths (constructor, factory, methods, deserialization, jobs, migrations) preserve required invariants?
3. Do getters, collections, and nested objects expose mutable internal references?
4. When an operation fails, is prior state left intact?
5. Do the rules inside the entity belong to the entity's responsibility, or actually belong to authorization, transactions, or external policies?
6. Are there tests for happy paths, rejected paths, boundary states, and historical data?
7. Do maintenance benefits outweigh abstraction overhead, caller migration cost, and existing data impact?

**Conclusion:** Encapsulating data with rules is not about hiding as many fields as possible. It is about creating a boundary where **state changes only through valid actions**, rules can be tested locally, and business changes rarely spill into unrelated parts. When spotting code smells tied to responsibility or maintainability, use context, tests, and change evidence to choose a proportionate refactoring.

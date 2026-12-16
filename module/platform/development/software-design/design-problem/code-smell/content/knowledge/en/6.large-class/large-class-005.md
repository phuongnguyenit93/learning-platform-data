# Moving Related Data and Behavior Together When Splitting Classes

> **Chapter:** Large Class  
> **Topic:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL`

A class with many data fields and methods is not necessarily a bad design. **Large Class** becomes a signal worth examining when a class manages multiple unrelated responsibilities, frequently changes for different reasons, and forces every edit to understand and test too many things. The **Extract Class** technique can improve design by assigning one responsibility group to a new class. However, moving methods while leaving data behind, or moving data while leaving rules in the old class, can introduce **Feature Envy, bidirectional dependencies, and the risk of breaking invariants**.

This lesson explains how to find **groups of data and behavior sharing the same responsibility**, move them together, preserve genuinely necessary business boundaries, and verify the split using context, tests, and metrics. This is a concrete application of diagnosing code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery **before choosing a refactoring**, rather than splitting classes mechanically by line count.

After studying this lesson, you will be able to:

- Distinguish **a class that is large due to a unified capability** from **a class that is large due to mixed responsibilities**.
- Use a *method – data field – reason to change* matrix to find Extract Class boundaries.
- Extract **state, rules, and the methods protecting that state** into the same location.
- Preserve required APIs, execution order, invariants, encapsulation, and observable behavior.
- Detect splitting mistakes: sharing mutable references, sprawling getters/setters, circular dependencies, persistence changes, and transaction shifts.
- Write before/after tests to evaluate benefits rather than merely trusting reduced line counts.

## 1. Why Must Data and Behavior Move Together?

Consider an `Order` class that holds line items and discount rules while also tracking order status and publishing events. If all pricing calculations are extracted into `OrderCalculator` while `lines`, `discountCents`, and validation rules remain on `Order`, the new class must ask `Order` for a great deal:

```ts
// Illustrates a design prone to Feature Envy.
class OrderCalculator {
  amountDueCents(order: OrderData): number {
    const subtotal = order.getLines().reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
    return subtotal - order.getDiscountCents();
  }
}
```

If `OrderData` exposes `setDiscountCents` or returns the `lines` array for outsiders to mutate, **who is responsible for protecting the rule "discount does not exceed subtotal"?** If `Order` and `OrderCalculator` each hold part of the invariant, every change must coordinate across multiple places. Before splitting, the responsibility was at least inside one class; after a bad split, the classes can become **more tightly coupled**.

A better direction is for the new class to **own the related data, data-updating behavior, calculations, and invariant checks**. The old class retains orchestration of the rest and calls only **business-meaningful methods**.

| Splitting approach | Who owns data? | Who decides rules? | Risk |
| --- | --- | --- | --- |
| **Move methods only** | Old class | New class deeply reads old class's data | Feature Envy, excessive getters |
| **Move fields only** | New class | Old class repeatedly fetches and mutates new class's data | Inappropriate anemic model, state leakage |
| **Move both related data and behavior** | New class | New class is responsible for invariants of that data group | Grounded potential to raise cohesion if boundary is right |
| **Move everything to new class** | New class | New class also hoards unrelated responsibilities | Merely relocates the Large Class elsewhere |

**Goal:** establish clear ownership for each policy while maintaining broader-scope invariants in the appropriate class or aggregate.

## 2. What Signs Show a Class Is Mixing Responsibilities?

Instead of asking "is the class over 300 lines?", ask **what forces it to change**.

| Observed sign | Responsibility hypothesis | Evidence to look for |
| --- | --- | --- |
| One group of methods uses only pricing fields; another uses only shipping status | Two relatively independent responsibility clusters exist | Method–field matrix, call flows, tests per policy |
| Editing discount algorithm often modifies a class containing notifications and reporting | Class exhibits **Divergent Change** | Request/PR history; specific reasons for each change |
| Several methods in `ReceiptService` repeatedly manipulate `Order.lines` and `Order.discount` | Logic belongs to another object/policy | Does the rule truly belong to order, pricing table, or receipt? |
| Multiple classes independently compute the same fee | **Duplicate Code** and **Shotgun Surgery** risk | Do both calculations share the same pricing, timing, and rounding contract? |
| Hard to write discount tests without setting up database, email, and workflow | Responsibility boundaries may be suboptimal | Can pure calculations and invariants be extracted for isolated testing? |

**Sharing a field does not automatically mean sharing a responsibility**, nor does two methods sharing no fields mean they must be split. For example, a use-case orchestrator may hold no internal state while still having one clear goal. Conversely, a "god class" whose every method reads `context` can still mix many independent policies.

### Responsibilities and Invariants

An **invariant** is a condition that must hold true at contractually defined times, for example:

- Purchased quantity must be a positive integer.
- Unit price must be expressed in the currency unit and be non-negative in the illustrative problem.
- Applied discount must not exceed the item subtotal.
- An order in `PLACED` status cannot have its items or discount modified.

The first three relate to **pricing data**. The last is an **order lifecycle rule**. When splitting, do not force all four into one class just so every check sits side by side. Keep track of **who has authority to execute changes**: `Order` can guard whether the order is in an editable state, while `OrderPricing` guards the validity of pricing data.

## 3. Finding Boundaries via a Data – Method – Reason-to-Change Matrix

Suppose `Order` holds fields `lines`, `discountCents`, `status`, `publisher`, and the methods below.

| Method | `lines` | `discountCents` | `status` | `publisher` | Primary reason to change |
| --- | :---: | :---: | :---: | :---: | --- |
| `addItem` | ✓ |  | ✓ |  | Item line structure/validation and edit permission |
| `applyDiscountCents` | ✓ | ✓ | ✓ |  | Discount policy and edit permission |
| `subtotalCents` | ✓ |  |  |  | How line items are summed |
| `amountDueCents` | ✓ | ✓ |  |  | Rules for determining payable amount |
| `place` | ✓ | ✓ | ✓ | ✓ | Transitioning status and publishing order-placed event |
| `getStatus` |  |  | ✓ |  | Querying order lifecycle |

The matrix suggests **the `lines` + `discountCents` + calculation cluster** and **the `status` + order placement orchestration cluster**. Yet `addItem` and `applyDiscountCents` sit at the intersection of both responsibilities: they apply data rules while checking lifecycle edit permission.

This is precisely where **nuanced responsibility division** is needed: the new class takes **calculations and data validation**, while `Order` continues blocking operations once the order is placed. Having a call pass through two classes is reasonable when each class protects a different invariant.

```mermaid
flowchart TD
    A["Observe Large Class"] --> B["List fields + methods"]
    B --> C["Group by data and invariants"]
    C --> D["Group by reasons to change"]
    D --> E{"Responsibility boundaries clear?"}
    E -- "Not yet" --> F["Verify further with call sites, tests, history"]
    F --> C
    E -- "Yes" --> G["Move related data and behavior"]
    G --> H["Preserve cross-component invariants"]
    H --> I["Test behavior, API, persistence"]
```

## 4. Before Splitting: An `Order` Doing Too Much

The following TypeScript example is a **minimal** order model. Amounts use integer `cents` for a single currency and exclude taxes, shipping fees, post-placement adjustments, or refunds. In a real system, proper money types and exact overflow/rounding rules are needed. Events are emitted via a `publisher` dependency to illustrate side effects.

```ts
type OrderLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

type OrderStatus = "DRAFT" | "PLACED";

interface EventPublisher {
  publishPlaced(
    event: { orderId: string; amountCents: number }
  ): Promise<void>;
}

class Order {
  private readonly lines: OrderLine[] = [];
  private discountCents = 0;
  private status: OrderStatus = "DRAFT";

  constructor(
    readonly id: string,
    private readonly publisher: EventPublisher
  ) {}

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    this.ensureDraft();
    if (!sku.trim() || !Number.isSafeInteger(unitPriceCents)
        || unitPriceCents < 0 || !Number.isSafeInteger(quantity)
        || quantity <= 0) {
      throw new Error("Invalid order line");
    }
    this.lines.push({ sku, unitPriceCents, quantity });
  }

  applyDiscountCents(value: number): void {
    this.ensureDraft();
    if (!Number.isSafeInteger(value) || value < 0
        || value > this.subtotalCents()) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
  }

  amountDueCents(): number {
    return this.subtotalCents() - this.discountCents;
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  async place(): Promise<void> {
    this.ensureDraft();
    if (this.lines.length === 0) {
      throw new Error("Empty order");
    }
    await this.publisher.publishPlaced({
      orderId: this.id,
      amountCents: this.amountDueCents()
    });
    this.status = "PLACED";
  }

  private ensureDraft(): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not editable");
    }
  }
}
```

### Notable Observations

**Pricing responsibility group:** `lines`, `discountCents`, `addItem` (line validation), `applyDiscountCents` (threshold validation), `subtotalCents`, `amountDueCents`. **Lifecycle responsibility group:** `status`, `ensureDraft`, `place`, `getStatus`. `publisher` relates to side effects when the order transitions state.

This is **not yet a conclusion** that `Order` must be split: in many domain models, an `Order` aggregate owning both pricing and lifecycle can be completely reasonable. Verify whether pricing rules change independently, are hard to test, or routinely force edits alongside lifecycle logic. Assuming evidence shows pricing is an extractable responsibility, we proceed to the next step.

### Existing Contract to Preserve

| Behavior | Pre-split expectation |
| --- | --- |
| Order creation | Starts in `DRAFT` |
| Add valid item | Positive integer quantity, non-negative integer unit price |
| Add invalid item | Throws `Invalid order line`; line not added |
| Apply invalid discount | Throws `Invalid discount`; keeps previous discount |
| Calculation | `subtotal = Σ(unitPriceCents × quantity)`; `amountDue = subtotal - discount` |
| Place empty order | Throws `Empty order`; no event published |
| Place valid order | Publishes event with `orderId` and amount, then switches `status` to `PLACED` |
| Publisher error | `place` Promise rejects, `status` remains `DRAFT` in illustration |
| Edit after placement | Throws `Order is not editable` |

Note: `publisher` may have already performed an external side effect before throwing; the example only asserts **in-memory** state if the Promise rejects. In a real system, transactions/outbox/idempotency must be inspected; never assume "no event was emitted."

## 5. Splitting Properly: `OrderPricing` Owns Both Data and Rules

We create `OrderPricing` and move `lines`, `discountCents`, calculations, and pricing-policy checks **together**. `Order` still guards editability and orchestrates order placement.

```ts
class OrderPricing {
  private readonly lines: OrderLine[] = [];
  private discountCents = 0;

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    if (!sku.trim() || !Number.isSafeInteger(unitPriceCents)
        || unitPriceCents < 0 || !Number.isSafeInteger(quantity)
        || quantity <= 0) {
      throw new Error("Invalid order line");
    }
    this.lines.push({ sku, unitPriceCents, quantity });
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0
        || value > this.subtotalCents()) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
  }

  amountDueCents(): number {
    return this.subtotalCents() - this.discountCents;
  }

  hasItems(): boolean {
    return this.lines.length > 0;
  }
}

class Order {
  private readonly pricing = new OrderPricing();
  private status: OrderStatus = "DRAFT";

  constructor(
    readonly id: string,
    private readonly publisher: EventPublisher
  ) {}

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    this.ensureDraft();
    this.pricing.addItem(sku, unitPriceCents, quantity);
  }

  applyDiscountCents(value: number): void {
    this.ensureDraft();
    this.pricing.applyDiscountCents(value);
  }

  subtotalCents(): number {
    return this.pricing.subtotalCents();
  }

  amountDueCents(): number {
    return this.pricing.amountDueCents();
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  async place(): Promise<void> {
    this.ensureDraft();
    if (!this.pricing.hasItems()) {
      throw new Error("Empty order");
    }
    await this.publisher.publishPlaced({
      orderId: this.id,
      amountCents: this.pricing.amountDueCents()
    });
    this.status = "PLACED";
  }

  private ensureDraft(): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not editable");
    }
  }
}
```

### Why Does This Approach Improve Boundaries?

- `OrderPricing` **owns the state** `lines` and `discountCents`, and **owns the rules** for pricing calculations and validation. Other classes cannot directly mutate these fields.
- `Order` **owns lifecycle state** and decides when edits are permitted. Existing methods can still be called by callers; `Order` checks `DRAFT` and delegates.
- `OrderPricing` knows nothing about `OrderStatus`, email, or publishers; pricing can be tested independently of external communication.
- `Order` does not duplicate the calculation formula; it simply asks the policy owner for the amount to include in the event.

Delegating methods like `Order.amountDueCents()` are **not necessarily a code smell**: they can be a reasonable part of `Order`'s public contract. When this API no longer needs to be kept, the team can slim down the adapter in a separately verified change. Do not remove every method on the old class immediately just to "reduce line count."

```mermaid
classDiagram
    class Order {
        -OrderStatus status
        -OrderPricing pricing
        -EventPublisher publisher
        +addItem()
        +applyDiscountCents()
        +amountDueCents()
        +place()
    }
    class OrderPricing {
        -OrderLine[] lines
        -number discountCents
        +addItem()
        +applyDiscountCents()
        +subtotalCents()
        +amountDueCents()
        +hasItems()
    }
    class EventPublisher {
        <<interface>>
        +publishPlaced()
    }
    Order *-- OrderPricing : owns
    Order --> EventPublisher : publishes event
```

**Crucial point:** do not expose `pricing` publicly for callers to freely mutate prices. If `Order` returns the mutable `OrderPricing` object, callers could call `pricing.addItem()` even after the order is `PLACED`, bypassing `ensureDraft()`. Keep lifecycle protection at the right boundary.

## 6. Boundary Options and Situations Where Not to Split

**Extract Class is not synonymous with dumping every similar method into a helper.** Several reasonable models exist:

| Circumstance | Viable approach | What must be considered |
| --- | --- | --- |
| A cluster of data and rules belongs solely to one order and changes together | `OrderPricing` class owned by `Order` | Do not leak mutable data across the boundary |
| Fee tables depend on market, customer, and time | Extract `PricingPolicy`/domain service; store price snapshot on order | Distinguish pricing policy from finalized price |
| Multiple classes share a pure algorithm | Extract Function with explicit arguments or value object | No need to create stateful classes when there is no state ownership |
| An aggregate protects invariants across price, inventory, and status | Keep related invariants on aggregate root; split internally with care | Do not split transactions/invariants across independent owners |
| Class has many lines yet is a highly cohesive, stable, easy-to-test algorithm | Keep intact or apply local Extract Method | Cost of adding a class may outweigh benefit |

An important question: **can the new class be described in one specific sentence without listing unrelated tasks?** `OrderPricing` is responsible for "maintaining line item data, discount amounts, and computing order totals per the example's rules." That matches the moved data and behavior.

## 7. Common Mistakes When Moving Data and Behavior

### 7.1. Moving Data While Leaving Rules in the Old Class

```ts
// Design prone to creating unnecessary dependencies.
class PricingData {
  lines: OrderLine[] = [];
  discountCents = 0;
}

class OrderCalculator {
  amountDueCents(data: PricingData): number {
    return data.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    ) - data.discountCents;
  }
}
```

Any caller can set `data.discountCents` to a negative number or exceed the subtotal. If this were merely an **immutable DTO validated at another boundary**, it might be valid; but for mutable state needing invariant protection, this model easily introduces bugs. Place update and validation behavior alongside the data owner, or switch to immutable values with controlled constructors.

### 7.2. Moving Methods While Leaving Data in the Old Class

The new class receives `getLines()`, `getDiscount()`, and multiple accessors to compute results itself. Over time, it needs to understand `Order`'s internal structure and may require synchronized multi-step reads. If a function merely transforms independent data, passing a **well-defined snapshot/DTO** may be right; if the new class is expected to **own update policies**, move the related data and invariants along with the behavior.

### 7.3. Returning Externally Mutable References

```ts
// Avoid when the list is internal state that must be protected.
getLines(): OrderLine[] {
  return this.lines;
}
```

Callers can `push`, `splice`, or mutate `quantity` or `unitPriceCents` without validation. Returning `ReadonlyArray<OrderLine>` provides only a **type-level** constraint in TypeScript; it does not copy the array or guarantee runtime immutability, especially if elements remain mutable or external JavaScript interacts with it. When exporting data, consider appropriately copied snapshots, immutable values, or dedicated read APIs.

### 7.4. Ignoring Cross-Class Invariants

After splitting, `OrderPricing.addItem()` may be pricing-valid yet still **forbidden** after an order has been placed. Thus `Order.addItem()` must still enforce `ensureDraft()`. Moving `ensureDraft()` into pricing forces pricing to know about Order status; that may signal a wrong boundary. If business rules require an invariant spanning multiple objects, maintain coordination in the appropriate aggregate/transaction.

### 7.5. Creating Two Sources of Truth for the Same State

If after splitting both `Order.lines` **and** `OrderPricing.lines` exist, the two sides can drift out of sync. Designate **a single owner**, with other classes accessing via defined contracts. During migration you may temporarily retain old and new representations, but you must have a sync/reconciliation plan and a timeline to drop the redundant data.

### 7.6. Abusing Inheritance or Creating Circular Dependencies

Do not make `OrderPricing` a subclass of `Order` just to access a few `protected` fields. An "is-an-order" relationship makes no sense for pricing. Likewise, if `Order` holds `OrderPricing` and `OrderPricing` holds a back-reference to the entire `Order`, reuse/testing and lifecycle management become harder. Prefer **owned composition** and communication via narrow contracts where appropriate.

### 7.7. Changing Transactions, Async Timing, or Data-Read Timing

Refactoring might move `loadPrice()` outside a transaction, or move `await save()` after `publish()`. Snapshots, side-effect order, and error handling can then change. Preserving the calculation method is not enough: verify call flows, persistence, rollback/commit, retries, and error cases. Renaming is not proof of behavioral equivalence.

## 8. How to Verify After Splitting with Tests

Before editing, write **characterization tests** describing existing behavior confirmed with domain experts. After splitting, run those same tests against the legacy API and add independent tests for the new responsibility.

### Baseline Test Cases

| Scenario | Input data | Expected outcome |
| --- | --- | --- |
| Multi-item calculation | `A: 2 × 300`, `B: 1 × 400` | Subtotal `1000` cents |
| Valid discount | Subtotal `1000`, discount `150` | Amount due `850` cents |
| Discount exceeds subtotal | Subtotal `1000`, discount `1100` | `Invalid discount`, retains previous value |
| Invalid quantity | `quantity = 0` | `Invalid order line`, subtotal unchanged |
| Place empty order | No lines | `Empty order`, does not publish |
| Place valid order | Amount due `850` | Publishes event with amount `850`, then status `PLACED` |
| Publisher failure | `publishPlaced` Promise rejects | `place` rejects; in-memory status stays `DRAFT` |
| Edit pricing after placement | Call `applyDiscountCents` or `addItem` | `Order is not editable` |

### Behavior Tests at the `Order` Class Boundary

The snippet below illustrates using **Vitest**, referencing the types/classes from the example above (in a real project, import them accordingly):

```ts
import { describe, expect, it, vi } from "vitest";

describe("Order after Extract Class", () => {
  it("calculates prices and publishes event in business order", async () => {
    const publishPlaced = vi.fn(async () => {});
    const order = new Order("O-100", { publishPlaced });

    order.addItem("A", 300, 2);
    order.addItem("B", 400, 1);
    order.applyDiscountCents(150);

    expect(order.subtotalCents()).toBe(1000);
    expect(order.amountDueCents()).toBe(850);
    expect(order.getStatus()).toBe("DRAFT");
    expect(publishPlaced).not.toHaveBeenCalled();

    await order.place();

    expect(publishPlaced).toHaveBeenCalledExactlyOnceWith({
      orderId: "O-100",
      amountCents: 850
    });
    expect(order.getStatus()).toBe("PLACED");
    expect(() => order.addItem("C", 100, 1))
      .toThrow("Order is not editable");
    expect(() => order.applyDiscountCents(100))
      .toThrow("Order is not editable");
  });

  it("invalid discount does not corrupt pricing state", () => {
    const order = new Order("O-101", {
      async publishPlaced() {}
    });
    order.addItem("A", 500, 2);
    order.applyDiscountCents(100);

    expect(() => order.applyDiscountCents(1100))
      .toThrow("Invalid discount");
    expect(order.amountDueCents()).toBe(900);
    expect(() => order.addItem("B", 100, 0))
      .toThrow("Invalid order line");
    expect(order.subtotalCents()).toBe(1000);
  });

  it("publisher error preserves order placement rejection", async () => {
    const order = new Order("O-102", {
      async publishPlaced() { throw new Error("Publisher failed"); }
    });
    order.addItem("A", 200, 1);

    await expect(order.place()).rejects.toThrow("Publisher failed");
    expect(order.getStatus()).toBe("DRAFT");
  });
});
```

**Test limitations:** A fake publisher checks payload and in-memory state; it does not prove the system delivers events *exactly once* or rolls back across a network. If events or databases are part of the contract to preserve, appropriate integration/contract tests are required. Avoid changing test expectations merely because code was split: when expectations change, there must be an independent business reason.

### Dedicated Tests for the Extracted Class

The example below checks pricing rules without constructing `EventPublisher`:

```ts
it("OrderPricing protects its own discount data", () => {
  const pricing = new OrderPricing();
  pricing.addItem("A", 600, 1);
  pricing.applyDiscountCents(250);

  expect(pricing.amountDueCents()).toBe(350);
  expect(() => pricing.applyDiscountCents(-1))
    .toThrow("Invalid discount");
  expect(pricing.amountDueCents()).toBe(350);
});
```

The verifiable benefit is that **pricing tests do not depend on order status or the publisher**, while tests at the `Order` boundary still guarantee the rule "once placed, cannot edit." If the result is having to construct more classes and mocks than before just to compute a subtotal, revisit the boundary.

## 9. Persistence and Migration: Code Movement Does Not Mean Storage Movement

In the example, `lines` and `discountCents` reside in memory. In real projects, those fields may live in a database, JSON, ORM entity, event, or cache. **Extract Class is a code-structure change; it does not implicitly require changing storage schemas.**

Choose an appropriate strategy:

| Situation | Potentially suitable approach | Required verification |
| --- | --- | --- |
| New code while legacy DB table still stores `order_lines`, `discount` | Repository/mapper maps legacy data into `OrderPricing` | Round-trip read–write loses no fields |
| DTO/API still exposes `lines`, `discountCents` at `Order` level | Adapter converts at API boundary | Legacy clients read/write as before |
| ORM auto-maps fields by class structure | Adjust mapping/embedded types per framework | Migrations, transactions, and lazy loading do not change unexpectedly |
| `OrderPlaced` event carries `amountCents` | Preserve schema, semantics, and emission timing | Contract tests for payload and side-effect order |
| Actual schema change is needed | Plan versioned/expand–migrate–contract compatibility if required | Legacy data, legacy clients, rollback capability |

**An easy mistake:** the new class holds a reference to an array supplied by an external mapper and mutates it directly. If the repository/caller still holds that array, updates can occur outside the business API. When designing rehydration from storage, decide explicitly between **copying or sharing**, which validations run on load, and the distinction between "loading an already-confirmed snapshot" and "performing an add-item business operation."

If `OrderPricing` became an instance shared across multiple orders, mutating one order would affect another. In the example, each `Order` creates **its own** `OrderPricing`. Sharing a **stateless** pricing-policy service is different from sharing per-order **mutable state**.

## 10. Metrics for Guidance, Not Replacing Design Decisions

| Signal | Can help reveal | Cannot prove |
| --- | --- | --- |
| **LOC / method count / field count** | Class has too much to read at once | Low cohesion or mandatory Extract Class |
| **LCOM and variants** | Method clusters sharing few fields | Correct business boundaries; variants use different formulas |
| **Coupling / dependency count** | Class knows too much infrastructure or other domains | Which dependencies are necessary vs risky |
| **Commit/PR history** | Multiple reasons to change concentrated in one class | Whether commits editing multiple areas indicate mixed responsibilities |
| **Time / test fixtures** | Testing pricing requires setting up full workflow | That all test dependencies reflect bad design |
| **Bug regressions / change impact** | Pricing edits routinely break unrelated parts | Causality without reading concrete cases |

After Extract Class, measure **effort to change a policy**, number of edit points, ability to write isolated tests, and new dependencies. If line count decreases while introducing circular dependencies, public getters/setters, and state bugs, the refactoring went in the wrong direction.

## 11. Step-by-Step Practice Workflow for Splitting Classes

```mermaid
flowchart TD
    A["Pick a real change scenario"] --> B["Mark fields, methods, invariants, side effects"]
    B --> C["Group by data and reasons to change"]
    C --> D["Verify with code, tests, history"]
    D --> E{"Clear boundary and benefit?"}
    E -- "Not yet" --> F["Keep as-is or gather more evidence"]
    E -- "Yes" --> G["Write characterization tests"]
    G --> H["Extract Class: move data + behavior"]
    H --> I["Preserve cross-class invariants and needed API"]
    I --> J["Test logic, contracts, transactions"]
    J --> K{"Behavior and design meet goals?"}
    K -- "Not yet" --> L["Adjust boundary / revert small step"]
    L --> H
    K -- "Met" --> M["Document decision and limitations"]
```

### Step 1 — State the Reason for Splitting

For example: "Changing discount policy requires editing and testing a class managing the entire order lifecycle; testing pricing requires faking a publisher." Define the desired outcome: **test pricing separately** and **single owner of billing calculation**.

### Step 2 — Map Responsibility Clusters and Invariants

List methods, read/written fields, reasons to change, callers, events, and transactions. Clarify which invariants stay solely inside the extracted group and which must remain on `Order`. Do not use "both functions accept `Order`" as proof they belong in the same class.

### Step 3 — Lock Down the Existing Contract

Write tests for formulas, errors, states, side effects, and edge cases. If legacy behavior contains a confirmed bug, plan the bug fix separately; avoid mixing it with refactoring, which obscures why test outcomes changed.

### Step 4 — Move One Cohesive Group

Bring **private data**, **data-manipulating methods**, and **validation rules** into the new class. Keep instantiation and data passing clear. If the old class has a public API, use controlled delegating methods before migrating callers to the new API.

### Step 5 — Inspect Post-Split Boundaries

Look for leaked mutable data, new getters/setters, the new class reading deeply into the old class, duplicated rules, circular references, and unintentionally split transactions. If two classes both mutate an invariant without an orchestration point, revisit responsibility assignment.

### Step 6 — Run Tests and Re-Evaluate Goals

Compare before/after outputs and errors; run contract/integration tests if DB, API, or events are affected. Test impact with a hypothetical pricing change: which files need edits? Which tests need setup? Keep the design only when **responsibilities are clearer and cost of change drops**.

## 12. Practice Exercises

### Exercise A — Is Moving Methods Alone Enough?

A `CustomerService` contains `loyaltyPoints`, `tier`, and `emailTemplate` along with methods `addPoints`, `upgradeTier`, and `sendNewsletter`. The team decides to extract `LoyaltyCalculator` while leaving `loyaltyPoints` and `tier` on `CustomerService`, providing getters/setters for the new class. State two risks and sketch a better split.

**Hint:** `LoyaltyCalculator` may suffer from Feature Envy, and callers could bypass point/tier invariants. Consider a `LoyaltyAccount` owning points, tier, and update methods; the newsletter channel remains a separate responsibility. Confirm boundaries by rules and lifecycle before splitting.

### Exercise B — Where Does the Invariant Live?

`OrderPricing` allows `addItem()`, while `Order` has `status = PLACED`. If `getPricing(): OrderPricing` is returned to external callers, they could add items after placement. Where should the design be fixed?

**Hint:** Do not expose pricing's mutation API outside the Order boundary. Route pricing mutations through `Order` to enforce lifecycle checks; expose only safe read-only data if genuinely needed.

### Exercise C — Should You Split Because LCOM Is High?

`OrderWorkflow` is a stateless orchestrator whose methods share few fields, so a tool reports high LCOM. The class handles one clear use case, has independent tests, and rarely changes. Should Extract Class be performed immediately?

**Hint:** Insufficient evidence. Field-access-based LCOM has limitations on stateless classes. Inspect reasons to change, business flow clarity, and test costs before deciding.

### Exercise D — Moving Fields and Persistence Changes

After extracting `OrderPricing`, the ORM stops writing `discountCents` to the legacy column. Pricing unit tests are still green. Is the refactoring complete?

**Hint:** No. Persistence read/write behavior is part of the contract requiring verification. Inspect mapping, legacy/new data round-trips, transactions, and repository contracts. Pure unit tests do not catch ORM errors.

### Exercise E — Is the New Class Actually Better?

Before splitting, `Order` had 250 lines and the team only needed to change one formula. After splitting, every pricing change requires editing `OrderPricing`, `OrderMapper`, `Order`, and `OrderPricingAdapter`; three classes share one mutable object. How do you evaluate the outcome?

**Hint:** Fewer lines in the original class does not prove improvement. Check whether rules are truly centralized, why multiple classes must change, and whether redundant mappings can be removed or stable contracts used. Data-synchronization risk may have increased.

### Extract Class Review Sheet Template

```text
Large Class candidate: Order
Change to support:     Modify pricing rules
Data cluster:          lines, discountCents
Behavior cluster:      addItem/validate, applyDiscount, subtotal, amountDue
Receiving class:       OrderPricing
Invariants at pricing: quantity > 0, discount within bounds
Invariants at Order:   PLACED orders cannot be modified
Interface boundary:    Order delegates under control, no mutable pricing leaked
Behavior to preserve:  Amounts, errors, events, state-transition order
Risks:                 Persistence, mutable references, transaction/event
Tests:                 Pricing logic, Order states, public API, mapping
Success criteria:      Single rule source, independent tests, no bad coupling added
```

## Takeaways

**Extract Class is effective when moving data, behavior, and invariants belonging to the same responsibility to a clear owner.** Moving fields or methods in isolation easily creates Feature Envy, exposes mutable state, and increases coupling. For **Large Class**, evaluate via method–field clusters, reasons to change, tests, and metrics; keep cross-responsibility invariants at the right boundaries; re-verify APIs, persistence, side effects, and errors. The destination is **code that is easy to understand, edit, test, and requires minimal synchronization**, not a short class at all costs.

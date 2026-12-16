# Preserving Existing Contracts While Splitting Responsibilities

A class can grow over time by continuously absorbing new tasks: calculating prices, processing orders, updating inventory, sending notifications, and exporting reports. When a small change forces a developer to read hundreds of unrelated lines, this can be a sign of **Large Class**. A common improvement is **Extract Class** or **Move Method** to place each responsibility where it belongs. Yet if splitting the class causes callers to receive different values, different errors, or side effects in a different order, the refactoring has unintentionally altered behavior.

This lesson belongs to the **Large Class** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is to recognize responsibility and maintainability risks, analyze existing contracts before splitting a class, verify with context, tests, and metrics, and then select evidence-based refactoring techniques. Code smells such as **Long Method, Duplicate Code, Feature Envy**, and **Shotgun Surgery** can also appear alongside Large Class, though not every sign demands splitting the class.

## 1. Large Class Is a Signal, Not a Verdict

**Large Class** refers to a situation where a class becomes hard to understand or maintain because it holds too much data, behavior, and reasons to change. Line count, method count, field count, or branch count are **initial signals**; they are not sufficient to prove a class is poorly designed.

Distinguish two cases:

| Situation | What to consider |
| --- | --- |
| A large class holds a domain model with tightly coupled invariants, such as an aggregate that must stay consistent within one transaction | Splitting the class can break invariant-protection boundaries and raise coordination cost |
| A class handles pricing, saving orders, and emitting notifications; each part changes per requests from different teams | Independent responsibilities may exist, making Extract Class or moving logic worth considering |

A class with few lines can still carry multiple responsibilities, while a long class that is highly stable and conceptually consistent may need no intervention. Before modifying, formulate a falsifiable hypothesis:

> This class concentrates independently changing responsibilities, making pricing rule edits prone to affecting the order-saving flow. If the hypothesis holds, we will see method groups sharing few invariants, edit histories driven by distinct causes, and difficulty isolating parts in tests. If most methods jointly uphold one business invariant, reconsider the split proposal.

Useful evidence includes **change history**, root causes of defects, where data is owned, method dependencies, tests, side effects, and the cost of implementing a typical request. Do not use a threshold like "over 300 lines must split" as a rigid rule.

## 2. What Contracts Must Be Preserved When Splitting a Class?

A **contract** is what callers (*caller/consumer*) are entitled to rely upon. When a class is already used by controllers, other services, plugins, background jobs, or external applications, moving responsibilities to new classes must preserve active commitments.

| Contract category | Questions to answer | Example defect caused by splitting |
| --- | --- | --- |
| **Public interface** | Are class names, constructors, methods, parameters, return types, visibility, overloads, and async behavior preserved? | Renaming **CheckoutService.submit** to **OrderPosting.submit** breaks existing callers |
| **Preconditions** | Which inputs are valid? Which conditions cause operations to fail? | New class rejects a single-item cart even though old class accepted it |
| **Postconditions** | What must return values and post-operation state be? | Altering discount rules or rounding behavior during Extract Class |
| **Errors and exceptions** | What error types, error codes, error timing, and retry behavior are promised? | Previously threw **EMPTY_CART**, now returns an empty result |
| **Side effects** | What do data writes, external calls, event emissions, and their ordering signify? | Emitting **order.created** before saving the order |
| **State invariants** | Which attributes must always stay consistent with each other? | Two classes both update inventory without protecting atomicity |
| **Identity / lifecycle** | Do callers depend on shared instances, caches, observers, locks, or callbacks? | Creating a new helper on every call loses cache or splits state in two |
| **Extensibility** | Do subclasses override methods or do plugins look up names via reflection? | New method calls helper directly, bypassing an override callers relied on |
| **Integration contracts** | Are JSON, databases, events, APIs, and metadata unchanged? | Renaming an internal field alters a public JSON key |

For methods, a contract can be expressed in terms of:

- **Preconditions:** what callers must satisfy before calling.
- **Postconditions:** guaranteed outcomes and effects when executed within valid bounds, including specified failure modes.
- **Invariants:** conditions that must remain true for the object's state or the overall transaction.

**Preserving behavior** does not mean keeping private variables, directory structures, or method counts identical. However, do not assume everything inside the old class is an internal detail: public methods, callbacks, serialized properties, reflection-inspected methods, or concurrency behavior can all be observable at external boundaries.

## 3. Defining Responsibility Boundaries Before Extract Class

Suppose a large **CheckoutService** class has these behavior groups:

~~~text
CheckoutService (before)
├── validate cart
├── calculate subtotal
├── calculate promotion
├── calculate final total
├── submit order
├── save order
└── publish order.created
~~~

The diagnostic question is not "how many classes should we split into?" but rather:

1. **Which method groups change for the same reason?** Discount formulas may change independently of how orders are persisted.
2. **Who owns data and invariants?** A pure calculation can be separated from storage behavior; an atomic transaction may need to remain under one orchestration entry point.
3. **Which class serves callers?** If many places call **CheckoutService**, removing it immediately may cause Shotgun Surgery across callers.
4. **Which dependencies are necessary?** Does a pricing-only class need a database connection or event bus? If not, extracting it can enable isolated testing.
5. **Are there hidden dependencies?** One method might call another public method overridden by a subclass, access mutable state, rely on when an error is thrown, or register callbacks.

One possible responsibility split is:

~~~text
             Existing callers
                    |
                    v
          CheckoutService (facade)
            /             \
           v               v
   PricingPolicy       OrderPosting
   - quote             - save
                       - publish event
~~~

A **Facade** or thin orchestrating class keeps the existing entry gate, while extracted classes own logic matching their responsibilities. A facade is not needed in every case: if the class has only one easily controlled internal caller, moving directly may make sense. But when a public contract already exists, a forwarding layer is one way to reduce compatibility risk.

## 4. Before/After Example: Splitting Classes While Preserving API and Execution Order

In this abridged example, **CheckoutService** calculates quotes and persists orders. In a real system, the class might hold many more calculations, integrations, and callbacks; here only enough is kept to show contract-preservation risks.

### 4.1. Existing Contract

Assume the agreed API and rules are as follows:

1. **new CheckoutService(store, bus)** is the constructor existing callers use.
2. **quote(lines, coupon)** returns a new object with exact properties **subtotalVnd**, **discountVnd**, and **totalVnd**; an empty cart throws **EMPTY_CART**.
3. A valid cart has at least one line; each line has a non-negative integer price, a positive integer quantity, and additions/multiplications stay within the safe integer range. Coupon is **NONE** or **SAVE10**.
4. For **SAVE10**, apply a 10% discount when subtotal is at least 500,000 VND; final total is rounded once via **Math.round**.
5. **submit(orderId, lines, coupon)** invokes the quoting rule, saves the order, then publishes **order.created**, and finally returns that same quote object.
6. If quoting throws, neither saving nor event publishing may occur. If saving fails, no event is published. If publishing fails, that error propagates to the caller; the example does not automatically roll back the save operation.

These points are an **illustrative contract**, not default rules for every checkout system. A production system usually requires transactions, outbox, idempotency, and stricter error handling; adding them is a separate specification change and should not be mixed into an Extract Class step.

### 4.2. Types and Interfaces Shared by Both Versions

~~~ts
export type Coupon = "NONE" | "SAVE10";

export type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

export type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export interface OrderStore {
  save(order: { id: string; totalVnd: number }): void;
}

export interface EventBus {
  publish(event: {
    type: "order.created";
    orderId: string;
    totalVnd: number;
  }): void;
}
~~~

### 4.3. Before: One Class Holding Both Pricing and Order-Submission Flow

The snippet below uses the types from Section 4.2:

~~~ts
export class CheckoutService {
  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {}

  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotalVnd = 0;
    for (const line of lines) {
      subtotalVnd += line.unitPriceVnd * line.quantity;
    }

    const discountVnd =
      coupon === "SAVE10" && subtotalVnd >= 500_000
        ? subtotalVnd * 0.1
        : 0;

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: Math.round(subtotalVnd - discountVnd),
    };
  }

  submit(
    orderId: string,
    lines: readonly CartLine[],
    coupon: Coupon
  ): Quote {
    const quote = this.quote(lines, coupon);
    this.store.save({ id: orderId, totalVnd: quote.totalVnd });
    this.bus.publish({
      type: "order.created",
      orderId,
      totalVnd: quote.totalVnd,
    });
    return quote;
  }
}
~~~

Worth noting: **submit** calls **this.quote**, not a static function or a duplicate copy of the calculation. In TypeScript, public methods can be overridden by subclasses. If a consumer has a subclass overriding **quote**, switching **submit** to call a helper directly can change behavior even if the default calculation is identical.

### 4.4. After: Separating Pricing and Order Posting, Preserving Public Class

The types **Coupon, CartLine, Quote, OrderStore, EventBus** above remain unchanged. Both extracted classes are purely internal details:

~~~ts
class PricingPolicy {
  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotalVnd = 0;
    for (const line of lines) {
      subtotalVnd += line.unitPriceVnd * line.quantity;
    }

    const discountVnd =
      coupon === "SAVE10" && subtotalVnd >= 500_000
        ? subtotalVnd * 0.1
        : 0;

    return {
      subtotalVnd,
      discountVnd,
      totalVnd: Math.round(subtotalVnd - discountVnd),
    };
  }
}

class OrderPosting {
  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {}

  complete(orderId: string, quote: Quote): Quote {
    this.store.save({ id: orderId, totalVnd: quote.totalVnd });
    this.bus.publish({
      type: "order.created",
      orderId,
      totalVnd: quote.totalVnd,
    });
    return quote;
  }
}

export class CheckoutService {
  private readonly pricing = new PricingPolicy();
  private readonly posting: OrderPosting;

  constructor(
    private readonly store: OrderStore,
    private readonly bus: EventBus
  ) {
    this.posting = new OrderPosting(store, bus);
  }

  quote(lines: readonly CartLine[], coupon: Coupon): Quote {
    return this.pricing.quote(lines, coupon);
  }

  submit(
    orderId: string,
    lines: readonly CartLine[],
    coupon: Coupon
  ): Quote {
    const quote = this.quote(lines, coupon);
    return this.posting.complete(orderId, quote);
  }
}
~~~

After the change:

- Constructor, class name, and both public methods remain unchanged.
- Empty-cart checks, formulas, discount threshold, and rounding are unchanged.
- Execution order remains **quote → store.save → bus.publish → return quote**.
- **submit** still goes through **this.quote**, preserving override capability that callers may rely on.
- A single **PricingPolicy** lives for the lifetime of **CheckoutService**, avoiding casually creating and discarding stateful objects on every call. In this example the policy is stateless; in real classes, check lifecycles carefully before moving.
- **OrderPosting** receives the existing dependencies; callers do not need to construct extra objects or change initialization.

Design outcome: **PricingPolicy** is responsible for calculation rules, **OrderPosting** is responsible for the side-effect sequence, and **CheckoutService** serves as the compatibility gate and orchestrator. Splitting is meaningful when those responsibilities genuinely need to evolve and be tested independently; a small example does not mean every two-method class needs three new classes.

### 4.5. Verifying from the Caller's Perspective

Place tests at the **public boundary**, running the same test suite before and after moving code. Example with Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CheckoutService,
  type EventBus,
  type OrderStore,
} from "./checkout";

describe("CheckoutService contract", () => {
  it("preserves quote and save-before-publish order", () => {
    const calls: string[] = [];
    const store: OrderStore = {
      save: (order) => {
        calls.push("save:" + order.id + ":" + order.totalVnd);
      },
    };
    const bus: EventBus = {
      publish: (event) => {
        calls.push("publish:" + event.orderId + ":" + event.totalVnd);
      },
    };
    const service = new CheckoutService(store, bus);

    const quote = service.submit(
      "ORD-1",
      [{ sku: "SKU-1", unitPriceVnd: 500_000, quantity: 1 }],
      "SAVE10"
    );

    expect(quote).toStrictEqual({
      subtotalVnd: 500_000,
      discountVnd: 50_000,
      totalVnd: 450_000,
    });
    expect(calls).toEqual([
      "save:ORD-1:450000",
      "publish:ORD-1:450000",
    ]);
  });

  it("does not save order or publish event when cart is empty", () => {
    const calls: string[] = [];
    const service = new CheckoutService(
      { save: () => { calls.push("save"); } },
      { publish: () => { calls.push("publish"); } }
    );

    expect(() => service.submit("ORD-2", [], "NONE"))
      .toThrow("EMPTY_CART");
    expect(calls).toEqual([]);
  });

  it("does not publish if saving order fails", () => {
    const calls: string[] = [];
    const service = new CheckoutService(
      { save: () => { calls.push("save"); throw new Error("DB_DOWN"); } },
      { publish: () => { calls.push("publish"); } }
    );

    expect(() => service.submit(
      "ORD-3",
      [{ sku: "SKU-1", unitPriceVnd: 10_000, quantity: 1 }],
      "NONE"
    )).toThrow("DB_DOWN");
    expect(calls).toEqual(["save"]);
  });

  it("preserves extension point via quote method", () => {
    class CustomCheckout extends CheckoutService {
      override quote() {
        return {
          subtotalVnd: 100,
          discountVnd: 0,
          totalVnd: 100,
        };
      }
    }
    const saved: number[] = [];
    const service = new CustomCheckout(
      { save: (order) => { saved.push(order.totalVnd); } },
      { publish: () => {} }
    );

    expect(service.submit("ORD-4", [], "NONE").totalVnd).toBe(100);
    expect(saved).toEqual([100]);
  });
});
~~~

The last test intentionally uses a subclass to catch a subtle change: if the refactored version calls **pricing.quote** directly inside **submit**, that test fails or an empty cart throws instead of going through the override. If the real class is not designed for inheritance and has no such callers, preserving this behavior may be unnecessary; however, verify rather than assume.

Beyond the example, add tests matching the real contract: carts right at the discount threshold, multiple line items, rounding behavior, **publish** failure cases, post-serialization JSON shapes, database connections, and event consumers. Single-class unit tests cannot guarantee all integrations remain compatible.

## 5. Seemingly Harmless Changes That Break Contracts

| Operation during class splitting | Why can it be dangerous? | How to verify |
| --- | --- | --- |
| Replacing **this.quote** with **new PricingPolicy().quote** inside **submit** | Bypasses caller overrides/callbacks or alters state lifecycle | Check subtypes, hooks, and execution tests |
| Moving **publish** ahead of **save** | Consumers receive events before data is ready; errors occur in a different order | Test side-effect order, integration with event consumers |
| Instantiating a new helper per call | Shared caches, counters, or state may be lost | Inspect state and object creation counts |
| Moving state fields from old class to two independent classes | Related invariants may no longer be guarded atomically | Test sequential updates, transactions, and concurrent access |
| Switching from throwing errors to returning **null** | Callers may ignore errors or proceed with wrong results | Contract tests for error cases |
| Renaming public classes/methods | Source/binary/API compatibility may break | Search external callers, build consumers, run integration tests |
| Merging similar calculations into one utility class | Two distinct policies may get forced to change together | Cross-check rule owners, boundary tests, and change history |
| Moving database operations outside the transaction | Partial writes or inconsistent event emissions | Test failure paths, transaction boundaries, rollback/outbox mechanisms |

Note that behavior preservation is defined relative to the **agreed input domain and contract**. Not every micro-performance shift or private rename is a bug. Conversely, reducing latency while losing promised atomicity is a significant behavioral change.

## 6. Shared State and Invariants: The Hardest Part of Large Class

In many large classes, data is not truly independent. For instance, an inventory object tracks:

~~~text
onHand = actual stock in warehouse
reserved = stock reserved for orders
available = onHand - reserved
~~~

An invariant may require **0 ≤ reserved ≤ onHand** in every observable state. Splitting into an **InventoryReservation** class and an **InventoryAdjustment** class where both can update counts without sharing the same guard can let two concurrent threads leave `reserved` greater than `onHand`.

Distinguish two kinds of splitting:

- **Splitting behavior while keeping one state owner:** helpers propose calculations or rules, while the aggregate/controller owns state transitions and transactions.
- **Splitting state as well:** appropriate only when new invariant boundaries and safe cross-component coordination mechanisms are defined.

A conservative path when evidence is incomplete is extracting **pure** calculations first (writing no state and causing no side effects), keeping orchestration and commits in the existing responsible class. Only after adding tests and understanding invariants should you consider changing state ownership boundaries.

For systems with concurrent access, also inspect mutexes/locks, transaction isolation, DI lifecycles (*singleton* vs *per-request*), caches, observer registrations, and multi-instance execution. Moving where a variable lives can accidentally alter its sharing scope, even if its name and type stay the same.

## 7. Step-by-Step Responsibility Splitting to Reduce Risk

A practical workflow suited for legacy code:

1. **Bound the Large Class and measure the problem.** Record responsibility groups, reasons to change, edit frequency, regression defects, hard-to-write tests, and coupling. Look for counter-evidence before deciding to split.
2. **Map APIs and callers.** List constructors, public/protected methods, exported types, default parameters, exceptions, extension hooks, serialization, and external systems outside the repository using them.
3. **Record a behavioral baseline.** Write or complete *characterization tests* and contract tests for inputs/outputs, side effects, failures, invariants, and important edge cases.
4. **Group methods by responsibility and invariants.** Move only methods/data genuinely sharing reasons to change; flag places sharing state or transactions.
5. **Extract Class in small slices.** Move a pure calculation or low-dependency method group first. Keep wrappers/delegation on the old class if needed to preserve callers.
6. **Verify and review after every step.** Run appropriate tests, compare call ordering, results, errors, public APIs, dependencies, and data flows. If any discrepancy outside allowed contract bounds appears, fix or revert that step.
7. **Evaluate benefits before deciding the next step.** Does the old class have fewer reasons to change? Does each new part have a coherent responsibility? Are callers being forced to know too many new classes?

Decision model:

~~~text
Identify Large Class signals
             |
             v
Form hypothesis on responsibility/risk
             |
             v
Verify via callers + history + tests
             |
         +---+---+
         |       |
  Insufficient  Sufficient evidence
   evidence          |
         |           v
  Gather more     Document contract and invariants
  observations       |
                     v
              Extract a small slice
                     |
                     v
               Test + review
                     |
              +------+------+
              |             |
            PASS           FAIL
              |             |
          Evaluate      Fix/revert
          benefits      the last step
~~~

Do not rename classes, methods, schemas, and transaction flows all at once if the goal is solely splitting responsibilities. When a new requirement genuinely demands changing behavior, separate it into a *bug fix* or feature with its own tests.

## 8. Choosing Which Technique and When

| Technique | Suitable when | How to preserve contract | What to avoid |
| --- | --- | --- | --- |
| **Extract Class** | A group of data and methods has a distinct responsibility extractable with clear boundaries | Keep old class as facade/delegator, protect invariants and constructors | Splitting by line count or creating too many pass-through classes |
| **Move Method** | Behavior belongs to another object's data/invariants | Keep method forwarding if callers still use it; check visibility and overrides | Moving orchestration across many dependencies into an entity |
| **Extract Function** | A piece of logic has clear intent and few state dependencies | Preserve result, calculation order, exceptions, and side effects | Extracting code relying on many mutable variables with unclear lifecycles |
| **Introduce Facade / Delegation** | Many callers need the old API while internals change | Keep methods and signatures at old gate; delegate to new class | Keeping two competing logic sources or back-and-forth call cycles |
| **Move Field / Encapsulate Field** | Need to move state to the logical owner of a responsibility | Protect getters/setters, identity, transactions, and invariants | Duplicating state into two unsynchronized places |
| **Extract Interface** | Callers only need part of behavior and current interface is too wide | Have a compatibility strategy for existing types/APIs | Forcing all consumers to switch immediately without a migration plan |

Techniques should be chosen according to **verified problems**. For instance, a class that is large due to many CRUD methods with clear transaction boundaries might not need Extract Class yet; splitting it into spontaneous classes can increase dependency counts and flow-comprehension costs.

## 9. Measuring Design Gains Without Mechanical Optimization

After splitting responsibilities, you can track:

| Metric / evidence | What can it indicate? | Limitations |
| --- | --- | --- |
| Reasons to change per class | Are responsibilities more focused? | Hard to measure automatically; requires reading issues and domain context |
| Clusters of methods and shared fields | Is cohesion inside each class clearer? | Low field sharing is not necessarily wrong in every pattern |
| Coupling and dependency direction | Did the new class reduce unnecessary dependencies? | Adding wrappers can also increase call depth |
| Files/classes touched per business change | Did Shotgun Surgery risk drop? | A valid cross-layer requirement can still edit multiple files |
| Time to understand and edit the same rule type | Did practical maintainability improve? | Influenced by requirement difficulty and team experience |
| Regression defects and isolated tests | Do side effects propagate less between responsibilities? | High coverage does not prove contracts are preserved |

If **LOC** drops in the old class while total dependencies rise, reading one rule requires traversing many classes, or integration tests become harder, the refactoring may not have succeeded. Conversely, a facade with several forwarding methods can be a worthwhile cost to preserve compatibility, even if system-wide line count rises.

## 10. Practice Scenarios

### Scenario A — Splitting an Invoice Generation Class

**BillingService** currently calculates tax, generates invoice PDFs, and saves records. The team wants to extract **TaxCalculator**, **PdfRenderer**, and **InvoiceRepository** and delete **BillingService** immediately.

**Question:** what must be checked before deleting the old class?

**Hint:** which constructors, public methods, and return shapes are callers using? What error conditions, tax/save/export ordering, file-emission timing, and permissions are promised? If many callers still depend on it, keeping **BillingService** as a facade and migrating each responsibility with proper tests can be safer than forcing all callers to change at once.

### Scenario B — Inventory Invariants

An **Inventory** class manages **onHand** and **reserved**. After splitting into **StockLedger** and **ReservationManager**, the two are persisted in two separate services. Under concurrent access, **reserved** sometimes exceeds **onHand**.

**Question:** is this a naming error, a responsibility-splitting error, or a contract-preservation error?

**Hint:** inspect inventory contracts and invariants, transaction boundaries, update coordination mechanisms, isolation, and where data is read. If the invariant was previously protected by one aggregate, splitting state too without redesigning consistency alters behavior. It cannot be fixed simply by renaming classes or adding unit tests to the two separate services.

### Scenario C — Subclass Extending Behavior

A system has a subclass **InternationalCheckoutService** overriding **quote** to apply different fee rules. After Extract Class, **CheckoutService.submit** calls **PricingPolicy.quote** directly, while the public **quote** method on the old class only forwards direct calls.

**Question:** why are all PricingPolicy tests green while the system can still be wrong?

**Hint:** previously **submit** called **this.quote**, allowing the subclass to participate in the outcome. After refactoring, the direct call bypassed the extension point; behavior for callers using the subclass changed. Check method dispatch, overrides, and tests at the **submit** boundary of supported subtypes.

### Scenario D — Many Files Modified

When moving promotion logic from a large class to **PromotionPolicy**, three new files were added and five test files needed updates. A reviewer concludes this is Shotgun Surgery and asks to revert.

**Question:** is the number of edited files enough to prove quality decreased?

**Hint:** no. Distinguish one-time migration costs from ongoing costs of future changes; check whether responsibilities are more centralized, whether callers changed contracts, and whether future promotion edits will touch fewer unrelated parts. New tests can be positive evidence if they clarify contracts, even when file count increases.

## 11. Checklist Before Completing Extract Class

Answer these before marking a change as a safe refactoring:

1. **Real problem:** what comprehension difficulty, coupling, or change risk is Large Class causing? Is there evidence beyond line counts?
2. **Boundaries:** which responsibility groups are independent? Which data and invariants must remain with a single owner?
3. **Callers:** do public APIs, constructors, return types, extension points, reflection, and external consumers still work?
4. **Outputs:** are values, formats, thresholds, ordering, and null/exception behavior preserved per contract?
5. **Side effects:** are persistence ordering, event emissions, transactions, rollbacks, retries, and idempotency still accurate?
6. **State:** were extra mutable copies created, or were helper lifecycles, caches, observers, or dependency sharing scopes altered?
7. **Tests:** do appropriate unit, contract, integration, and error/boundary tests provide strong enough evidence?
8. **Design outcome:** does each new class have an easy-to-explain, independently changeable responsibility? Did unnecessary pass-through classes or circular dependencies appear?
9. **Change classification:** if a required behavioral change was discovered, was it separated into a dedicated bug fix, business change, or compatibility plan?

## Takeaways

- **Large Class is a signal to diagnose**, not an order to split classes by line count.
- **Preserving existing contracts** includes APIs, inputs, outputs, exceptions, side effects, ordering, invariants, lifecycles, and extension points callers rely on.
- **Extract Class combined with facade/delegation** often allows improving internal responsibilities while preserving old call gates; use only when context warrants it.
- **Tests at caller boundaries and failure paths** are especially important. Testing a new helper alone does not sufficiently cover end-to-end behavior, transactions, or subtypes.
- **Rely on evidence** from code, change history, tests, metrics, and domain context to select refactorings; if a change requires modifying the contract, manage it explicitly as a separate behavioral change.

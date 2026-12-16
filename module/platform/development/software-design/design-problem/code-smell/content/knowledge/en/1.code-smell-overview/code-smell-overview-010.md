# Reading a Before-and-After Change Example by Responsibility, Dependencies, and Behavior

Code with a *code smell* does not necessarily behave incorrectly. The issue usually lies in how a small requirement change forces developers to edit unrelated parts, makes isolated testing hard, and risks accidentally altering existing behavior. Therefore, when reading a refactoring, do not look only at whether a method got shorter or more classes appeared. Ask three questions: **which responsibilities were separated, which dependencies changed, and was observable behavior preserved?**

This lesson belongs to the **Code Smell Overview** chapter, using a simple checkout example to practice reading before/after code. This reading method applies when analyzing signs such as Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery: a sign is only an invitation to investigate; context, tests, and cost of change determine whether refactoring is warranted.

## 1. Context and Behavioral Contract

A service accepts a shopping cart, calculates the payable amount, captures payment, saves the order, and sends a notification. To keep focus on code structure, the example assumes prices are supplied by a trusted source and payment, storage, and notification gateways operate via minimal interfaces. In a real system, validating prices from a trusted source would be its own responsibility.

Current rules:

1. An empty cart throws error `EMPTY_CART`. Quantity must be a positive integer; unit price must be a non-negative integer within JavaScript's safe integer range. Invalid cart lines throw error `INVALID_ITEM`.
2. `subtotal` equals the sum of `unitPrice × quantity`. Code `SAVE10` gives a 10% discount on `subtotal`, rounded down to whole currency units; other codes receive no discount.
3. Shipping fee is `0` if **pre-discount subtotal** is `500_000` or greater; otherwise `30_000`. Total equals `subtotal - discount + shipping`.
4. Strictly in order, the system **charges payment -> saves order -> sends notification**, then returns `orderId` and `total`. If any I/O step throws, the checkout call also throws. No compensation or retry mechanism exists in this example.

Data types shared by both versions (TypeScript):

```ts
type CartLine = {
  sku: string;
  unitPrice: number; // VND, integer
  quantity: number;
};

type CheckoutInput = {
  customerId: string;
  lines: CartLine[];
  coupon?: string;
};

type PriceBreakdown = {
  subtotal: number;
  discount: number;
  shipping: number;
  total: number;
};

type SavedOrder = PriceBreakdown & {
  customerId: string;
  lines: CartLine[];
  paymentId: string;
};

type CheckoutResult = { orderId: string; total: number };

type CheckoutDeps = {
  payments: {
    charge(customerId: string, amount: number): Promise<string>;
  };
  orders: {
    insert(order: SavedOrder): Promise<string>;
  };
  notifications: {
    send(customerId: string, orderId: string, total: number): Promise<void>;
  };
};
```

`CheckoutDeps` represents I/O ports so the example stays readable and easy to replace with fakes during testing. These ports belong to this example's contract and do not imply every project must create three separate abstraction layers.

## 2. Before Refactoring: One Method Carries Multiple Reasons to Change

```ts
class CheckoutServiceBefore {
  constructor(private readonly deps: CheckoutDeps) {}

  async checkout(input: CheckoutInput): Promise<CheckoutResult> {
    if (input.lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotal = 0;
    for (const line of input.lines) {
      if (
        !Number.isSafeInteger(line.unitPrice) ||
        line.unitPrice < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("INVALID_ITEM");
      }
      subtotal += line.unitPrice * line.quantity;
    }

    const discount =
      input.coupon === "SAVE10" ? Math.floor(subtotal * 0.1) : 0;
    const shipping = subtotal >= 500_000 ? 0 : 30_000;
    const total = subtotal - discount + shipping;

    const paymentId = await this.deps.payments.charge(
      input.customerId,
      total
    );
    const orderId = await this.deps.orders.insert({
      customerId: input.customerId,
      lines: input.lines,
      subtotal,
      discount,
      shipping,
      total,
      paymentId,
    });
    await this.deps.notifications.send(input.customerId, orderId, total);

    return { orderId, total };
  }
}
```

Read the code by **reasons to change**, rather than counting lines:

| Task group in `checkout` | When must it change? | Related dependencies |
| --- | --- | --- |
| Validate cart, compute subtotal, promotions, and shipping fee | Changing product, voucher, or shipping rules | Data and pricing rules |
| Capture payment | Changing payment method, error codes, or payment gateway integration | `payments`, async I/O |
| Persist order | Changing order schema or payment recording | `orders`, async I/O |
| Send confirmation | Changing notification channel or content | `notifications`, async I/O |

This method is not necessarily a "Long Method" merely because of line count. A more meaningful signal is that **pricing calculation rules and I/O task orchestration are intertwined in one place**. If pricing rules change often, someone updating pricing must work inside a method that also charges payments, writes data, and sends notifications. Testing the pricing algorithm alone also requires constructing at least the checkout service context. That is evidence of mixed responsibilities; if pricing changes very rarely and code is stable, the benefit of splitting classes may be small.

Before editing, record precisely what users or external systems observe. Given a cart with one line of SKU A, unit price `200_000`, quantity `2`, and coupon `SAVE10`:

| Value | Current result |
| --- | ---: |
| `subtotal` | 400,000 VND |
| `discount` | 40,000 VND |
| `shipping` | 30,000 VND |
| `total` | **390,000 VND** |

One cannot arbitrarily shift the free-shipping threshold to *post-discount total*: that is a business change, no longer behavior-preserving refactoring.

## 3. After Refactoring: Separating Pure Pricing from Orchestration

We apply **Extract Class / Extract Function** in moderation: move input validation and price calculation into a component unaware of payments, databases, or notifications. `CheckoutServiceAfter` retains responsibility for orchestrating I/O steps. Class names reflect responsibilities, while formulas and call order stay unchanged.

```ts
class PriceCalculator {
  calculate(
    lines: ReadonlyArray<CartLine>,
    coupon?: string
  ): PriceBreakdown {
    if (lines.length === 0) {
      throw new Error("EMPTY_CART");
    }

    let subtotal = 0;
    for (const line of lines) {
      if (
        !Number.isSafeInteger(line.unitPrice) ||
        line.unitPrice < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("INVALID_ITEM");
      }
      subtotal += line.unitPrice * line.quantity;
    }

    const discount =
      coupon === "SAVE10" ? Math.floor(subtotal * 0.1) : 0;
    const shipping = subtotal >= 500_000 ? 0 : 30_000;
    const total = subtotal - discount + shipping;

    return { subtotal, discount, shipping, total };
  }
}

class CheckoutServiceAfter {
  constructor(
    private readonly deps: CheckoutDeps,
    private readonly prices: PriceCalculator = new PriceCalculator()
  ) {}

  async checkout(input: CheckoutInput): Promise<CheckoutResult> {
    const quote = this.prices.calculate(input.lines, input.coupon);

    const paymentId = await this.deps.payments.charge(
      input.customerId,
      quote.total
    );
    const orderId = await this.deps.orders.insert({
      customerId: input.customerId,
      lines: input.lines,
      ...quote,
      paymentId,
    });
    await this.deps.notifications.send(
      input.customerId,
      orderId,
      quote.total
    );

    return { orderId, total: quote.total };
  }
}
```

Notably, `PriceCalculator.calculate` takes only the data needed to compute prices, returns values, and performs no I/O. Dozens of discount or free-shipping boundary scenarios can be tested synchronously. `CheckoutServiceAfter` still knows the business sequence and still depends on three I/O ports; there is no claim that all dependencies vanished.

### Reading the Change Across Three Axes

| Evaluation axis | Before | After | Meaning |
| --- | --- | --- | --- |
| **Responsibility** | `checkout` both calculates prices and orchestrates | `PriceCalculator` prices; `CheckoutServiceAfter` orchestrates | Promotion changes reside primarily inside the calculator |
| **Dependencies** | Pricing rules sit inside an I/O-dependent method | Calculator depends only on data; checkout service depends on calculator and I/O ports | Testing pricing rules requires no payment/database/notification setup |
| **Return behavior** | `{ orderId, total }` | Unchanged | Callers keep the existing contract |
| **External behavior** | Charge payment -> save order -> send notification | Unchanged | Order and payloads can be verified via fakes |
| **Errors** | Invalid data fails before I/O; I/O errors propagate | Unchanged | Neither swallows errors nor introduces new side effects |

Conceptual dependency diagram:

```text
Before:
  CheckoutServiceBefore
    ├─ validation and pricing rules
    ├─ payments (I/O)
    ├─ orders (I/O)
    └─ notifications (I/O)

After:
  CheckoutServiceAfter
    ├─ PriceCalculator ──> cart data (no I/O)
    ├─ payments (I/O)
    ├─ orders (I/O)
    └─ notifications (I/O)
```

The improvement is not fewer arrows, but the **dependency boundary**: branch-heavy calculation logic is separated from external side-effect mechanics. When integrating real SDKs, adapters can implement the existing I/O ports; no extra adapters are needed just for "clean architecture" without an actual need.

## 4. Verifying Behavior Preservation with Characterization Tests

*Characterization tests* record what the running version actually does, including surprising rules. They are especially helpful when code smells appear in legacy code lacking complete business documentation. Below are illustrative Vitest tests applying the **exact same test suite** to both before and after.

```ts
import { describe, expect, it } from "vitest";

function fakeDeps(events: string[]) {
  const saved: SavedOrder[] = [];
  const deps: CheckoutDeps = {
    payments: {
      async charge(_customerId, amount) {
        events.push("charge:" + amount);
        return "pay-1";
      },
    },
    orders: {
      async insert(order) {
        saved.push(order);
        events.push("save:" + order.total);
        return "ord-1";
      },
    },
    notifications: {
      async send(_customerId, _orderId, _total) {
        events.push("notify");
      },
    },
  };
  return { deps, saved };
}

for (const Service of [CheckoutServiceBefore, CheckoutServiceAfter]) {
  describe(Service.name, () => {
    it("preserves amounts, saved record, and task order", async () => {
      const events: string[] = [];
      const { deps, saved } = fakeDeps(events);
      const result = await new Service(deps).checkout({
        customerId: "c-1",
        lines: [{ sku: "A", unitPrice: 200_000, quantity: 2 }],
        coupon: "SAVE10",
      });

      expect(result).toEqual({ orderId: "ord-1", total: 390_000 });
      expect(saved[0]).toMatchObject({
        subtotal: 400_000,
        discount: 40_000,
        shipping: 30_000,
        total: 390_000,
        paymentId: "pay-1",
      });
      expect(events).toEqual([
        "charge:390000",
        "save:390000",
        "notify",
      ]);
    });

    it("applies free shipping based on pre-discount subtotal", async () => {
      const events: string[] = [];
      const { deps, saved } = fakeDeps(events);
      await new Service(deps).checkout({
        customerId: "c-1",
        lines: [{ sku: "B", unitPrice: 250_000, quantity: 2 }],
        coupon: "SAVE10",
      });

      expect(saved[0]).toMatchObject({
        subtotal: 500_000,
        discount: 50_000,
        shipping: 0,
        total: 450_000,
      });
    });

    it("rejects empty cart before any I/O", async () => {
      const events: string[] = [];
      const { deps } = fakeDeps(events);
      await expect(
        new Service(deps).checkout({ customerId: "c-1", lines: [] })
      ).rejects.toThrow("EMPTY_CART");
      expect(events).toEqual([]);
    });

    it("preserves error when notification fails", async () => {
      const events: string[] = [];
      const { deps } = fakeDeps(events);
      deps.notifications.send = async () => {
        events.push("notify");
        throw new Error("MAIL_FAILED");
      };
      await expect(
        new Service(deps).checkout({
          customerId: "c-1",
          lines: [{ sku: "A", unitPrice: 200_000, quantity: 2 }],
        })
      ).rejects.toThrow("MAIL_FAILED");
      expect(events).toEqual([
        "charge:430000",
        "save:430000",
        "notify",
      ]);
    });
  });
}
```

In the last test, without a voucher `total = 400_000 + 30_000 = 430_000`. Notification fails **after** payment was charged and the order saved; both versions throw `MAIL_FAILED`. That is a design risk worth solving with idempotency, a transactional outbox, or appropriate async handling, yet changing error recovery must be a separate task with its own requirements and tests. Quietly adding rollback/refund during this refactoring would alter behavior.

Follow-up test cases should cover invalid coupon codes, zero/negative quantities, invalid unit prices, multi-line carts, and failures during payment or order persistence. In real code, also compare order schemas, emitted events, notification content, key logs/audits, and write timing. The illustrative tests above guard selected behaviors; they **do not prove** equivalence across all inputs and infrastructure failures.

## 5. How to Read a Refactoring During Code Review

A helpful verification sequence:

1. **Bound the old behavior.** Identify inputs, outputs, errors, formulas, I/O order, and transaction boundaries. Write representative tests for the area about to change first.
2. **Name the reasons for change.** Point out what changes when pricing policy changes versus when the payment gateway or notification template changes. Multiple independent reasons in one component signal responsibilities worth reviewing.
3. **Sketch before/after dependencies.** Does the new component take less data, depend on fewer infrastructure mechanics, and allow isolated testing? Or did it merely move the same code into a "Helper" class still needing the entire service?
4. **Compare behavior.** Cross-check formulas, rounding values, boundary conditions, side-effect order, and error propagation. Test both happy paths and critical failures.
5. **Assess cost.** Does splitting code genuinely make pricing edits easier and cut real risk? Weigh new class counts, public APIs, business stability, operational complexity, and caller migration effort.

In the example, things you should *not* sneak in when asked only to refactor include: changing `subtotal >= 500_000` to `total >= 500_000`; turning unknown coupon codes into errors; reordering order save and payment charge; or swallowing errors from the notification service. Those may be sensible improvement proposals, yet all require separate behavioral discussion and testing.

Do not deduce that measurements such as line count, cyclomatic complexity, dependency count, or coverage alone prove a code smell. They help spot hotspots. Stronger evidence includes change history, actual bugs, time to add tests, and edit propagation across components. In a small program not adding new pricing rules, the original version may still be the pragmatic choice.

## 6. Self-Check

Before reading the answer, try answering yourself:

- To change only the free-shipping threshold, where must you edit in each version? In the after version, do you need to fake the database or payment to test this formula?
- If email sending fails after the order is saved, does the refactoring above change the transaction outcome or how the error is reported?
- If the team proposes adding ten interfaces, five factories, and a service locator, what evidence shows that level of abstraction is worthwhile?

**Comparison hint:** In the before version, edit and test pricing logic right inside `CheckoutServiceBefore`; in the after version, edit `PriceCalculator` and run pure tests. Email failure still propagates after charging payment and saving the order. A new class or interface has value only when creating a needed responsibility boundary, test seam, or substitutability requirement.

**Key takeaway:** Reading "before/after" does not stop at seeing tidier code. Be able to explain which responsibilities changed, which dependencies were isolated, and what evidence demonstrates **observable behavior remains preserved**. That is the foundation for recognizing code smells and choosing refactoring techniques by context rather than editing code mechanically.

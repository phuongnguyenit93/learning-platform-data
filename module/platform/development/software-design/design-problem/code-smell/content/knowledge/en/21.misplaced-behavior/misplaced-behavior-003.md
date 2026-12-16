# Distinguishing Business Orchestration from Deep Access into Another Object's Internals

**Misplaced Behavior** is a signal that a piece of code is carrying a responsibility that properly belongs to another object or component. A common manifestation is **Feature Envy**: a method repeatedly pulls data from another object, inspects its internal fields, and makes decisions on behalf of the object that owns the rule. When policy changes, every place that understands those details must change too, easily introducing **Duplicate Code** or **Shotgun Surgery**.

However, **not every method that calls across multiple objects is Feature Envy**. An application service may need to load an order, request the chargeable amount, invoke a payment gateway, persist state, and announce the result. That is legitimate **business orchestration** when the service coordinates meaningful contracts rather than reconstructing another object's internal invariants.

In the **Misplaced Behavior** chapter of the Code Smell module, we learn to identify responsibility boundaries using context, tests, and maintenance cost. Just like Long Method, Large Class, Duplicate Code, or Shotgun Surgery, metrics such as field access counts or method call counts are only starting points for investigation; **do not Move Method mechanically**.

Specific goals:

- Recognize the difference between **"orchestrating a use case"** and **"re-implementing internal rules of another object."**
- Identify **the owner of data, invariants, and reasons to change**, rather than merely counting getters.
- Compare a TypeScript example before and after moving price calculation from a checkout service into the order.
- Separate what must stay in the application service: I/O, authorization, transactions, retries, persistence, and multi-system coordination.
- Use characterization tests, dependency diagrams, and review questions to choose **Move Method**, **Extract Function**, a domain policy, or **leaving code as is**.

## 1. Two Collaborations That Look Similar but Have Different Responsibilities

Suppose a checkout service does the following:

```ts
// Signal worth inspecting: the service knows every field of each order line.
const amount = order.getLineSnapshots().reduce(
  (sum, line) =>
    sum + line.quantity * (line.unitPriceVnd - line.discountPerUnitVnd),
  0
);

// A clearer form of coordination:
const amountToCharge = order.amountToChargeVnd();
await paymentPort.charge(order.id, amountToCharge);
order.markPaid();
```

The first snippet knows how to read `quantity`, `unitPriceVnd`, and `discountPerUnitVnd`, knows the pricing formula, and knows the summation logic. If a discount rule changes, the service must change as well. The second snippet asks the order to compute the **chargeable amount** via its own contract; the service coordinates charging and updating the outcome.

The difference is not merely "fewer dots":

| Code Signal | Responsibility Question | Initial Direction |
| --- | --- | --- |
| Service loops through every order line to compute totals and apply discounts | Does the order own line structure and this pricing rule? | Consider moving calculation into `Order` |
| Service calls `order.amountToChargeVnd()` | Is it requesting a meaningful domain result? | Usually valid collaboration |
| Service calls `paymentPort.charge(...)` | Is charging money an external side effect beyond the domain object? | Keep at orchestration/integration boundary |
| Service loads `Order` and saves via repository | Does DB access belong to the application layer? | Do not move I/O into the entity just to reduce calls |
| Report reads multiple order fields to build a projection | Is it actually deciding an order invariant? | Likely a valid read model/query |
| A policy evaluates limits across **multiple** orders and customer balance | Does a single `Order` have sufficient data and ownership? | Consider a separate domain service/policy |

**Core question:** "Who has sufficient context and bears responsibility when this rule changes?" Reading multiple properties of another object does not automatically mean the method belongs inside that object.

## 2. Separating Domain, Application, and Integration Before Refactoring

The running example is a simplified e-commerce order. We deliberately select rules **intrinsic to an order** to examine misplaced behavior:

1. An order has a non-empty `id`, at least one line item, and a status of `draft` or `paid`.
2. Each line has a non-empty `sku`, a positive integer `quantity`, a non-negative integer `unitPriceVnd`, and a non-negative integer `discountPerUnitVnd` not exceeding `unitPriceVnd`. All values lie within JavaScript's safe integer range; currency is VND.
3. The chargeable price of a line is `quantity × (unitPriceVnd - discountPerUnitVnd)`; the order total is the sum of lines. Both product and sum must be safe integers.
4. Only `draft` orders can be sent for payment, and they transition to `paid` only after the payment port call **succeeds** in the example model.
5. If amount calculation fails or the payment port errors, the order must not be marked `paid`. Errors preserve the exact names defined in the examples.
6. There are no taxes, shipping fees, exchange rates, refunds, multi-step transactions, or product price updates after order creation. Those requirements need separate contracts in real systems.

In this model:

- **Order** owns its line items, their validity invariants, price calculation, and the `draft` to `paid` transition.
- **Checkout application service** owns the **orchestration order** of obtaining the chargeable amount, calling the payment port, and marking the order paid on success. In a real system, the service also coordinates repositories, idempotency, user permissions, and transactions.
- **Payment port/adapter** owns communication with the external provider, not summing individual order lines.

| Question | Appropriate Owner in Example | Why |
| --- | --- | --- |
| Does per-unit discount exceed unit price? | `Order` upon creation | Invariant of each order line |
| What is the order's total amount? | `Order` | Computed over data the order owns |
| Should an already paid order be charged again? | `Order` guards state; service directs flow | Order state-transition rule |
| When should the payment provider be called? | Application service | Side-effect and workflow coordination |
| How are network errors from the payment provider handled? | Adapter/service and retry policy | Not an internal detail of an order line |
| Is the caller allowed to pay for another customer's order? | Authorization boundary / application service | Needs caller identity, not just order data |

These rules are **assumptions for this lesson**, not a general-purpose checkout specification. Using integer VND and per-unit discounts isolates the concept of ownership; real systems may need money value objects, pricing timestamps, rounding rules, and historical records.

## 3. Types and Validation for the Example

To focus on responsibility boundaries, both before and after versions share one function that creates **validated order-line snapshots**. Sharing input validation lets us distinguish relocating **total calculation** from altering validation contracts.

```ts
type OrderStatus = "draft" | "paid";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  discountPerUnitVnd: number;
}>;

type PaymentResult = Readonly<{
  status: "paid";
  amountVnd: number;
}>;

interface PaymentPort {
  charge(orderId: string, amountVnd: number): Promise<void>;
}

function validateOrderId(raw: string): string {
  const id = raw.trim();
  if (id.length === 0) {
    throw new Error("EMPTY_ORDER_ID");
  }
  return id;
}

function validateAndCopyLines(
  lines: ReadonlyArray<OrderLine>
): ReadonlyArray<OrderLine> {
  if (lines.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  return lines.map((line) => {
    const sku = line.sku.trim();
    if (sku.length === 0) {
      throw new Error("EMPTY_SKU");
    }
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.discountPerUnitVnd) ||
        line.discountPerUnitVnd < 0) {
      throw new Error("INVALID_AMOUNT");
    }
    if (line.discountPerUnitVnd > line.unitPriceVnd) {
      throw new Error("DISCOUNT_EXCEEDS_PRICE");
    }

    // Copy detached from line objects the caller might retain.
    return Object.freeze({
      sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
      discountPerUnitVnd: line.discountPerUnitVnd,
    });
  });
}
```

`Readonly` and `ReadonlyArray` are TypeScript compile-time constraints only; `Object.freeze` here protects each copied line object against direct mutation at runtime. Untrusted JSON input still needs a schema parser checking shapes before calling this function (for instance, avoiding `line.sku.trim()` on a non-string). The snippet demonstrates **boundary-checked typed data**, not a comprehensive JSON validation library.

One key point: an order's internal data may be encapsulated, yet the service still has to know **the snapshot shape** if the order's API forces callers to compute totals themselves. Returning copies from a getter mitigates direct mutation risk, **without solving misplaced behavior**.

## 4. Before Refactoring: Checkout Service Knows Line-Item Structure

In the initial version, `OrderBefore` stores line items and manages status. Yet the external service computes the total by reading full line snapshots:

```ts
class OrderBefore {
  readonly id: string;
  private readonly lines: ReadonlyArray<OrderLine>;
  private status: OrderStatus = "draft";

  constructor(rawId: string, inputLines: ReadonlyArray<OrderLine>) {
    this.id = validateOrderId(rawId);
    this.lines = validateAndCopyLines(inputLines);
  }

  getLineSnapshots(): ReadonlyArray<OrderLine> {
    return this.lines.map((line) => ({ ...line }));
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  markPaid(): void {
    if (this.status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
    this.status = "paid";
  }
}

class CheckoutBefore {
  constructor(private readonly paymentPort: PaymentPort) {}

  async checkout(order: OrderBefore): Promise<PaymentResult> {
    if (order.getStatus() !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }

    // Service understands price, discount, and arithmetic details of each line.
    let amountVnd = 0;
    for (const line of order.getLineSnapshots()) {
      const unitPayableVnd =
        line.unitPriceVnd - line.discountPerUnitVnd;
      const linePayableVnd = line.quantity * unitPayableVnd;
      if (!Number.isSafeInteger(linePayableVnd)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }

      const nextTotal = amountVnd + linePayableVnd;
      if (!Number.isSafeInteger(nextTotal)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      amountVnd = nextTotal;
    }

    await this.paymentPort.charge(order.id, amountVnd);
    order.markPaid();
    return { status: "paid", amountVnd };
  }
}
```

Suppose there are two line items:

```ts
const orderBefore = new OrderBefore("order-42", [
  {
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 150_000,
    discountPerUnitVnd: 10_000,
  },
  {
    sku: "PEN",
    quantity: 1,
    unitPriceVnd: 80_000,
    discountPerUnitVnd: 0,
  },
]);

// (150000 - 10000) * 2 + 80000 = 360000 VND.
```

Looking at `CheckoutBefore.checkout`, there are **two distinct responsibility groups**:

1. **Order's internal calculation:** subtracting discount, multiplying quantity, checking overflow, and summing lines.
2. **Payment flow orchestration:** verifying checkout eligibility, invoking the payment gateway, and recording success.

The first group must know the internal structure of `OrderBefore`. If the discount rule changes to "line-level discount capped at line total," services computing via `discountPerUnitVnd` may all require synchronized edits. The second group is doing legitimate work: it knows to call the payment port once it has the amount, without needing per-line internals.

**Check carefully before concluding:** this is a **Feature Envy candidate**, not a guaranteed defect. If `OrderBefore` were merely a DTO received from another system without owning pricing rules, or if this service were genuinely a dedicated **pricing policy** shared across orders, computing the total there could be right. We choose to move it here because **the example specification assigns pricing calculation to Order**.

### "Reading Another Object" Is Not Always Wrong

Reporting code calling `order.getLineSnapshots()` to print an invoice or build a read model may need line items and labels. That does not mean the report is usurping Order, provided it **does not re-implement state-transition rules or decide chargeable amounts** using duplicated business logic. Projections sometimes need raw figures; distinguish **querying data** from **making decisions**.

## 5. After Refactoring: Move Method for Calculation, Keep Orchestration in Service

We move the calculation from `CheckoutBefore` into `OrderAfter.amountToChargeVnd`. `OrderAfter` owns line-item data and pricing invariants; the application service no longer pulls snapshots to calculate totals itself:

```ts
class OrderAfter {
  readonly id: string;
  private readonly lines: ReadonlyArray<OrderLine>;
  private status: OrderStatus = "draft";

  constructor(rawId: string, inputLines: ReadonlyArray<OrderLine>) {
    this.id = validateOrderId(rawId);
    this.lines = validateAndCopyLines(inputLines);
  }

  amountToChargeVnd(): number {
    this.requireDraft();

    let amountVnd = 0;
    for (const line of this.lines) {
      const unitPayableVnd =
        line.unitPriceVnd - line.discountPerUnitVnd;
      const linePayableVnd = line.quantity * unitPayableVnd;
      if (!Number.isSafeInteger(linePayableVnd)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }

      const nextTotal = amountVnd + linePayableVnd;
      if (!Number.isSafeInteger(nextTotal)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      amountVnd = nextTotal;
    }
    return amountVnd;
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  markPaid(): void {
    this.requireDraft();
    this.status = "paid";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
  }
}

class CheckoutAfter {
  constructor(private readonly paymentPort: PaymentPort) {}

  async checkout(order: OrderAfter): Promise<PaymentResult> {
    const amountVnd = order.amountToChargeVnd();
    await this.paymentPort.charge(order.id, amountVnd);
    order.markPaid();
    return { status: "paid", amountVnd };
  }
}
```

In the new version:

- `OrderAfter.amountToChargeVnd()` reads `this.lines` directly without exposing line structure to checkout. When line calculation changes per **Order's shared rules**, one owner handles it.
- `OrderAfter.markPaid()` guards the transition from `draft` to `paid`, preventing callers from setting `status` directly.
- `CheckoutAfter.checkout()` still **calls multiple components**, fulfilling its rightful role: asking the domain for the chargeable amount, invoking the payment port, and recording the status.
- `PaymentPort` remains an external dependency rather than being stuffed into `OrderAfter`. An entity should not send network requests just to "do everything itself."

The code adheres to the **input-normalized contract** from Section 3. Do not arbitrarily introduce new discount rules, taxes, shipping fees, or capture timing. If those rules are needed, determine their **owners** and business tests first.

### Two Dependency Flows Before and After

```mermaid
flowchart TD
  subgraph Old["Before: checkout knows order details"]
    A["CheckoutBefore"] --> B["OrderBefore.getLineSnapshots()"]
    B --> C["OrderLine: quantity, unitPrice, discount"]
    A --> D["Multiplies/sums/checks overflow itself"]
    A --> E["PaymentPort.charge"]
    A --> F["OrderBefore.markPaid"]
  end
  subgraph New["After: responsibilities follow boundaries"]
    G["CheckoutAfter"] --> H["OrderAfter.amountToChargeVnd"]
    H --> I["Order line data + invariants"]
    G --> J["PaymentPort.charge"]
    G --> K["OrderAfter.markPaid"]
  end
```

The diagram does not mean "an application service may only call one method." It illustrates that the service **does not need to know how Order implements its internal rules**. Loading, saving, calling adapters, and authorization can still require multiple intentional steps.

### Avoid Moving Too Much Behavior into Order

An "all-in-one" method like `order.checkoutAndCharge(paymentGateway, userPermissions, repository)` would force the domain entity to know SDKs, databases, and caller identities. That can produce a **Large Class**, make invariants hard to test without spinning up infrastructure, and risk circular dependencies between domain and application layers. **Move Method** fits only the behavior sharing the same owner and reason to change as Order's data.

In practice, a **pricing domain service** or `OrderPricingPolicy` can also be the right home if prices depend on tax statutes, cross-order campaigns, exchange rates, or market feeds outside a single Order. Avoid forcing every rule onto an entity merely because it reads a few of the entity's fields.

## 6. Why "Tell, Don't Ask" Is Not a Ban on Getters

*Tell, Don't Ask* encourages asking an object to **perform meaningful behavior** instead of extracting data and recreating its decision externally:

```ts
// Asking too deeply to decide business logic externally:
const total = order.getLineSnapshots().reduce(
  (sum, line) =>
    sum + line.quantity * (line.unitPriceVnd - line.discountPerUnitVnd),
  0
);

// Tell / domain-meaningful query:
const payable = order.amountToChargeVnd();
```

Yet getters and queries are not inherently bad. An API reading `order.id` for logging or `order.getStatus()` for display is completely valid. A UI rendering line items has good reason to read snapshots. What matters is **where the rule-deciding logic lives**, not how many dots appear.

Similarly, the **Law of Demeter** advises limiting deep navigation along object chains, yet counting expressions like `order.customer.address.country` is not enough for a verdict. For DTOs or read-only query data, a property chain can be natural; for domain objects, code navigating `order.customer.address.region.taxRate` to compute fees itself may signal unclear rule boundaries.

| Code Snippet | Careful Diagnosis |
| --- | --- |
| `order.getStatus()` to render a UI badge | State query can be legitimate |
| `order.amountToChargeVnd()` to request chargeable total | Communicating via meaningful API |
| `order.getLineSnapshots()` then computing discounts in multiple services | Feature Envy / Duplicate Code candidate |
| `repository.load(orderId)` then `payment.charge(...)` | Application service I/O orchestration |
| `shippingPolicy.feeFor(order, destination)` | Can be valid policy if needing multi-object data |
| `order.customer.address.country` to build a read-only projection | Insufficient evidence of misplaced behavior |

**A useful yardstick:** If a rule changes, which object must be edited? Does the caller rely only on a meaningful public contract, or must it understand internal details of multiple classes? Does knowledge duplication increase or decrease?

## 7. Characterization Tests: Checking Boundaries Before and After

When applying **Move Method**, protect the existing contract first: VND totals, discount handling, safe-integer overflow errors, the `draft` precondition, and **payment port call count**. A good refactoring reduces the service's coupling to internals without changing what the customer pays.

The Vitest suite below runs a shared contract suite across `CheckoutBefore` and `CheckoutAfter`. We build two adapters so tests do not depend on where calculation code lives:

```ts
import { describe, expect, it } from "vitest";

type CheckoutScenario = {
  checkout(): Promise<PaymentResult>;
  status(): OrderStatus;
};

type CheckoutVariant = {
  name: string;
  create(
    orderId: string,
    lines: ReadonlyArray<OrderLine>,
    port: PaymentPort
  ): CheckoutScenario;
};

const variants: CheckoutVariant[] = [
  {
    name: "before: service calculates each line itself",
    create(orderId, lines, port) {
      const order = new OrderBefore(orderId, lines);
      const service = new CheckoutBefore(port);
      return {
        checkout: () => service.checkout(order),
        status: () => order.getStatus(),
      };
    },
  },
  {
    name: "after: Order owns the calculation",
    create(orderId, lines, port) {
      const order = new OrderAfter(orderId, lines);
      const service = new CheckoutAfter(port);
      return {
        checkout: () => service.checkout(order),
        status: () => order.getStatus(),
      };
    },
  },
];

const validLines: ReadonlyArray<OrderLine> = [
  {
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 150_000,
    discountPerUnitVnd: 10_000,
  },
  {
    sku: "PEN",
    quantity: 1,
    unitPriceVnd: 80_000,
    discountPerUnitVnd: 0,
  },
];

function recordingPort(
  calls: Array<readonly [string, number]>
): PaymentPort {
  return {
    async charge(orderId, amountVnd) {
      calls.push([orderId, amountVnd]);
    },
  };
}

for (const variant of variants) {
  describe(variant.name, () => {
    it("computes correct amount and calls payment port exactly once", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create(
        " order-42 ", validLines, recordingPort(calls)
      );

      expect(scenario.status()).toBe("draft");
      await expect(scenario.checkout()).resolves.toEqual({
        status: "paid",
        amountVnd: 360_000,
      });
      expect(calls).toEqual([["order-42", 360_000]]);
      expect(scenario.status()).toBe("paid");
    });

    it("prevents charging a second time once instance is marked paid", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create(
        "order-42", validLines, recordingPort(calls)
      );

      await scenario.checkout();
      await expect(scenario.checkout())
        .rejects.toThrow("ORDER_NOT_DRAFT");
      expect(calls).toEqual([["order-42", 360_000]]);
    });

    it("does not mark paid when payment port fails", async () => {
      const calls: Array<readonly [string, number]> = [];
      const port: PaymentPort = {
        async charge(id, amount) {
          calls.push([id, amount]);
          throw new Error("PAYMENT_UNAVAILABLE");
        },
      };
      const scenario = variant.create("order-42", validLines, port);

      await expect(scenario.checkout())
        .rejects.toThrow("PAYMENT_UNAVAILABLE");
      expect(calls).toEqual([["order-42", 360_000]]);
      expect(scenario.status()).toBe("draft");
    });

    it("rejects discount exceeding unit price", () => {
      const calls: Array<readonly [string, number]> = [];
      expect(() => variant.create("x", [{
        sku: "BOOK",
        quantity: 1,
        unitPriceVnd: 100,
        discountPerUnitVnd: 101,
      }], recordingPort(calls))).toThrow("DISCOUNT_EXCEEDS_PRICE");
      expect(calls).toEqual([]);
    });

    it("rejects non-integer or non-positive quantities", () => {
      const calls: Array<readonly [string, number]> = [];
      for (const quantity of [0, -1, 1.5, Number.NaN]) {
        expect(() => variant.create("x", [{
          sku: "BOOK",
          quantity,
          unitPriceVnd: 100,
          discountPerUnitVnd: 0,
        }], recordingPort(calls))).toThrow("INVALID_QUANTITY");
      }
      expect(calls).toEqual([]);
    });

    it("rejects empty order or blank id", () => {
      const calls: Array<readonly [string, number]> = [];
      const port = recordingPort(calls);
      expect(() => variant.create("x", [], port))
        .toThrow("EMPTY_ORDER");
      expect(() => variant.create("   ", validLines, port))
        .toThrow("EMPTY_ORDER_ID");
      expect(calls).toEqual([]);
    });

    it("detects overflow in line multiplication", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create("x", [{
        sku: "BOOK",
        quantity: 2,
        unitPriceVnd: Number.MAX_SAFE_INTEGER,
        discountPerUnitVnd: 0,
      }], recordingPort(calls));

      await expect(scenario.checkout())
        .rejects.toThrow("LINE_TOTAL_OVERFLOW");
      expect(calls).toEqual([]);
      expect(scenario.status()).toBe("draft");
    });

    it("detects overflow when summing lines", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create("x", [
        {
          sku: "BOOK",
          quantity: 1,
          unitPriceVnd: Number.MAX_SAFE_INTEGER,
          discountPerUnitVnd: 0,
        },
        {
          sku: "PEN",
          quantity: 1,
          unitPriceVnd: 1,
          discountPerUnitVnd: 0,
        },
      ], recordingPort(calls));

      await expect(scenario.checkout())
        .rejects.toThrow("ORDER_TOTAL_OVERFLOW");
      expect(calls).toEqual([]);
      expect(scenario.status()).toBe("draft");
    });
  });
}
```

**What is proven within the example scope:** given the same valid order, both organizations yield **360,000 VND** and call the port once; validation/calculation errors occur before any I/O; port errors do not transition the object to `paid`. Tests assert concrete expected values rather than merely checking that two implementations happen to agree.

Testing a repeated checkout after completion only shows that **one sequential instance** will not charge twice. It **does not prove** protection against double charging across multiple processes or when a provider accepts the transaction yet returns a timeout. Those cases belong to orchestration, repositories, idempotency keys, and payment protocols outside this pure model.

### Testing Isolation from Caller's Mutable Data

Because both constructors use `validateAndCopyLines`, loaded data does not silently change if the caller mutates its input array afterward:

```ts
it("loaded order-line snapshots do not depend on caller array", async () => {
  const input = [{
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 100_000,
    discountPerUnitVnd: 10_000,
  }];
  const calls: Array<readonly [string, number]> = [];
  const order = new OrderAfter("x", input);

  input[0].quantity = 99;
  const result = await new CheckoutAfter(recordingPort(calls))
    .checkout(order);

  expect(result.amountVnd).toBe(180_000);
  expect(calls).toEqual([["x", 180_000]]);
});
```

This can matter in real systems, though it is **not the main point of Move Method**. We preserved defensive copying in both versions to avoid changing too many things at once. If original production code still allows callers to mutate order lines directly, locking down that API is a **separate contract tightening** that must be discovered and verified across all callers.

### Do Not Turn Orchestration Tests into Algorithm Tests

After refactoring, `OrderAfter.amountToChargeVnd` can be unit-tested in isolation (without a payment port), while `CheckoutAfter` can be tested with a fake port to verify sequence and outcome. **Do not test only the amount-calculating method** and assume the whole checkout is safe: failures during charging, persistence, or event publishing still require integration tests at the proper layer.

## 8. Valid Business Orchestration Can Touch Many Objects

An application service is not a "code smell" simply because it calls multiple dependencies. In a real checkout, it may need to:

1. Authenticate caller identity and verify authorization on the order.
2. Load the order and version from a repository.
3. Ask the order to validate and provide the valid chargeable amount.
4. Prepare a transaction reference/idempotency key for the payment gateway.
5. Call the payment port with timeouts and handle provider result states per contract.
6. Persist payment status with proper transaction/version checks.
7. Publish events or update read models once committed, via a reliable mechanism.

These steps **have distinct ordering and side effects**. A service calling repository, port, and entity generally fits the application layer's role. It does not need to know `discountPerUnitVnd` or how each line is multiplied.

A responsibility diagram:

```mermaid
flowchart TD
  Caller["HTTP / job / command"] --> App["CheckoutApplicationService"]
  App --> Auth["Authorization / idempotency"]
  App --> Repo["OrderRepository"]
  Repo --> Domain["Order: amount + invariants + state"]
  App --> Domain
  App --> Gateway["PaymentPort / provider adapter"]
  App --> Persistence["Transaction + outbox (when needed)"]
```

The diagram shows **boundaries**, not a transaction order guaranteed to suffice for every payment gateway. A standard DB transaction alone cannot make a network charge atomic with updating order status.

### Note on Errors and Concurrency in the Example

In `CheckoutAfter`, there is an `await` between `order.amountToChargeVnd()` and `order.markPaid()`. During that window, another request could process the same order on a different instance, or the provider might capture funds while the client times out. Therefore:

- Checking `draft` in memory is **insufficient** to stop two processes from both charging.
- If the payment port throws, the example object remains `draft`, yet **you cannot assume** the provider did not charge; transactions must be reconciled by ID/idempotency key.
- If charging succeeds yet persisting order status fails, blind retries can double-charge.
- Real payment state machines, DB constraints, appropriate transactions, reconciliation, and idempotency must be designed in the **orchestration/infrastructure layer**.

This is why you **should not merge `PaymentPort` into `Order`** just so the service "calls fewer things." Placing pricing logic in Order clarifies responsibility, without automatically solving distributed systems problems.

### Domain Service and Application Service Are Not Identical

A **domain service/policy** can own business rules not wholly belonging to one entity, such as deciding payment eligibility based on **the order, credit profile, and contract status**. An **application service** orchestrates loading data, permissions, transactions, and external adapters. A domain policy can receive already-prepared data and return a pure decision instead of querying databases and making HTTP calls itself.

Example:

```ts
type CreditLimitSnapshot = Readonly<{
  remainingVnd: number;
}>;

function canUseCreditForOrder(
  payableVnd: number,
  credit: CreditLimitSnapshot
): boolean {
  if (!Number.isSafeInteger(payableVnd) || payableVnd < 0 ||
      !Number.isSafeInteger(credit.remainingVnd) ||
      credit.remainingVnd < 0) {
    throw new Error("INVALID_CREDIT_INPUT");
  }
  return payableVnd <= credit.remainingVnd;
}
```

This function reads **two concepts**: payable amount and remaining credit. Attaching it to `Order` forces orders to know credit-limit lifecycles; attaching it to a credit DTO forces DTOs to know checkout policy. A named domain policy with explicit inputs is worth considering. Note the example decides a simple eligibility check only and **does not reserve credit**; updating limits alongside actual transactions still requires concurrency protection.

## 9. When Should You Not Move Method?

### 9.1. Behavior Belongs to a Read Model or Query Use Case

A dashboard listing top-selling products reads many orders, aggregates quantities by SKU, and displays results. No single `Order` **owns** store-wide statistics. Moving reporting algorithms into `Order` just because they access `line.quantity` misplaces responsibility in the opposite direction.

With CQRS or reporting, selected data can be read-only DTOs/projections; query services are allowed to know shapes for aggregation. What to guard against is letting reporting code mutate Order invariants directly.

### 9.2. Rule Requires Data from Multiple Entities or External Policies

Taxes depend on shipping destination, item category, and legal statutes; discounts depend on marketing campaigns; shipping fees depend on carriers. If `Order` lacks full ownership/context, cramming everything into the entity creates a **Large Class** or **reverse Feature Envy** (Order deeply reading other entities' data).

Alternatives include a `PricingPolicy`, domain service, or value objects expressing the math. `Order` can still own *finalized amounts* and order invariants while external valuation rules reside in appropriate components.

### 9.3. Behavior Is Orchestration with Side Effects

If a service calls repositories, sends payment requests, writes to an outbox, and manages retries, it orchestrates I/O and use-case lifecycles. Moving the entire method into an entity to cut call counts couples domain to infrastructure. **Extract the pure rules** into domain and keep orchestration in the service.

### 9.4. Read Object Is Merely a DTO or I/O Record

An `OrderLine` coming from an external API may be a data structure, not a domain entity. Forcing DTOs to carry full behavior just because a mapper reads many properties yields low-value abstractions. In such systems, a module/function dedicated to mapping or validation is completely reasonable.

### 9.5. Rules Match Only by Coincidence

Two services share a "10% deduction" calculation, yet one is a promotional discount and the other is a management fee with a separate contract. Merging them into `Order.discount()` couples two independent lifecycles. Look for **shared knowledge**, not merely shared syntax.

### 9.6. Target Object Is Already Overloaded

An `Order` already housing dozens of use cases, repository queries, report exports, payment handling, and logistics is not where you should dump more logic merely because it holds `lines`. You may need to extract policies, value objects, and application services before deciding where a new method goes.

| Context | Direction Worth Considering | Warning |
| --- | --- | --- |
| Intrinsic pricing of Order lines | **Move Method** into Order or line value object | Preserve input validation and overflow behavior per contract |
| Repeated stateless predicate | **Extract Function** with clear name | Do not accidentally share cross-domain rules |
| Decision using multi-aggregate data | **Domain Service / Policy** | Do not create pass-through services without real responsibility |
| Orchestrating payment, repository, outbox | **Application service** | Do not re-implement domain pricing logic |
| Aggregating dashboards from read data | **Query/Projection service** | Avoid treating read models as write sources of truth |
| Integrating SDKs and converting formats | **Adapter / Anti-corruption layer** | Keep SDK types out of domain |

## 10. Process for Verifying Behavioral Boundaries

Before applying Move Method or Extract Class, walk through this sequence:

1. **Inspect initial conditions.** What data does the method read, where does it write, does it perform I/O, and which callers depend on its contract?
2. **Pinpoint the real decision.** Separate **computing/checking an invariant** from orchestrating steps. Locate code deciding "is this allowed," "what is the total," or "what is the next status."
3. **Find the owner and reason to change.** Who owns the data? Who is accountable if the rule changes? Is code calling many getters just to recreate a calculation already known elsewhere?
4. **Map dependencies.** If moved, would the target object depend backward on services, databases, SDKs, or other entities? Would circular dependencies appear?
5. **Document contracts and characterization tests.** Check normal values, boundary values, errors, validation order, side effects, and post-error state; protect **existing allowed behavior**, not just one happy path.
6. **Choose the smallest sufficient change.** Move pure calculations to the owner if appropriate; use value objects/policies for wider scopes; keep application orchestration out of domain.
7. **Migrate callers deliberately.** Update call sites one by one, protecting public APIs/DI as needed without leaving both old and new formulas as two sources of truth.
8. **Re-read the design from the caller's perspective.** Is the caller requesting a meaningful behavior (like `amountToChargeVnd`), or still peeking at internal fields? Are responsibilities clearer?
9. **Evaluate with evidence.** When rules change, are fewer places edited? Can domain tests run without I/O? Did over-splitting introduce Large Class, Lazy Class, or extra coupling?

### Metrics Are Signals, Not Verdicts

| Signal | May Suggest | What Cannot Be Concluded From It Alone |
| --- | --- | --- |
| Method uses many getters of another object | Possible Feature Envy | Mandatory Move Method |
| Pricing change requires editing multiple services | Potential Shotgun Surgery | Owner must be Order in every project |
| Moving logic into Order removes payment mock from tests | Clearer domain boundary | End-to-end checkout is now safe |
| Service has many dependencies | Possibly carrying too many responsibilities | All calls are wrong; orchestration inherently coordinates |
| Multiple fields accessed via dot chains | Coupling to internal structure may be high | Every projection/getter is a code smell |
| Related methods co-change in commits | May share a reason to change | Must definitely be merged into one class |

Conclusions drawn from static metrics like getter counts, call counts, line counts, or LCOM are weak without **contract context and change history**. For rules governing money, permissions, or critical data, prioritize tests and caller analysis before major structural changes.

## 11. Ways of "Relocating Behavior" That Make Designs Worse

### 11.1. Moving All Service Code into the Entity

A method `order.checkout(paymentClient, repository, metrics)` may look true to "objects do their own work," yet it mixes **pricing rules**, **I/O**, **persistence**, and **observability**. Order acquires multiple reasons to change and becomes painful to test without infrastructure fakes.

The solution is moving only **Order's internal decisions** while keeping workflow in the application service. If the service grows too long, Extract Function can clarify individual orchestration steps without burdening the domain entity with the entire flow.

### 11.2. Banning Getters at All Costs

An entity may need to expose data for display, auditing, or integration, provided read access does not expose state mutation or encourage callers to duplicate critical rules. Eliminating every getter can spawn dozens of awkward methods solely for formatting data or force domain objects to know UI.

**Separate two questions:** what information needs to be exported, and who holds authority to **make business decisions** using that information?

### 11.3. Moving Behavior to the "Most Read" Object

Suppose a service computes discounts from `Order`, `CustomerTier`, and a marketing campaign. The fact that `Order` has the most fields read does not mean it owns the entire discount policy. A wrong Move Method can couple Order deeply to data whose lifecycle it does not control.

A separate policy consuming properly prepared inputs may fit much better. **Access counts do not replace ownership relationships.**

### 11.4. Moving the Method Yet Leaving the Formula Duplicated

If after adding `Order.amountToChargeVnd()`, `CheckoutBefore` still loops through order lines in another code path, two sources of truth persist. Policy edits can produce inconsistent results. Do not stop at "created the method"; **migrate relevant callers** and delete redundant formulas when safe.

### 11.5. Creating a Generic Helper Without an Accountable Owner

`GlobalOrderUtils.calculate(lines)` removes the formula from the application service, yet if callers must still extract Order's internal prices, discounts, and status, coupling has not been resolved. Pure helpers can be **very sensible** when logic does not belong to an entity and receives well-scoped inputs; however, a generically named utility does not establish ownership.

### 11.6. Adding a Facade Just to Hide Call Chains

`CheckoutFacade.calculate(order)` forwards a single call to `order.amountToChargeVnd()` without owning any contract or orchestration steps. Without compatibility or architectural reasons, it creates a **Middle Man / Lazy Class** without reducing who must understand the policy.

A facade can be worth keeping when hiding external APIs, stabilizing public contracts, or genuinely orchestrating. Judge by **boundary value**, not line count.

### 11.7. Breaking Public APIs While Forgetting Consumers

`OrderBefore.getLineSnapshots()` might be used by reports or partners. Deleting it simply because checkout no longer needs it breaks legitimate consumers. In this lesson, `OrderAfter` is written for comparison; in real systems, audit all callers and keep snapshot APIs if read responsibilities remain, or plan a migration.

### 11.8. Changing Behavior While Calling It Refactoring

In the example, both `OrderBefore` and `OrderAfter` reject discounts exceeding unit prices. If moving the method silently allows negative totals to represent refunds, that is a **policy change**, not just Move Method. Likewise, switching from integer VND to decimal rounding requires requirement confirmation and tests.

Separate **moving responsibility** from **fixing bugs or adding features** so behavior changes remain easy to trace.

### 11.9. Confusing Encapsulation with Transactional Guarantees

`OrderAfter.markPaid()` protects state on one instance. It does not prevent two processes from processing the same order concurrently, does not prove a gateway hasn't charged during a timeout, and does not make DB writes atomic with payment. Using unit tests to claim checkout prevents double-charging overreaches the evidence.

## 12. Exercises on Distinguishing Orchestration from Deep Access

**Scenario A — Summing in a controller.** An HTTP controller loops `order.lines`, calculates each line after discount, and sends the total to payment. Three other controllers do the same. Where should the calculation live?

Hint: if line pricing is an Order invariant under a shared policy, consider `Order.amountToChargeVnd()` or an internal pricing value object. Controllers/application services ask for the amount and orchestrate I/O. Write characterization tests for discounts, boundaries, overflow, and before/after outcomes.

**Scenario B — Report reading many Order lines.** A month-end report groups revenue by SKU across thousands of orders while reading order dates. Is this Feature Envy for accessing `OrderLine` deeply?

Hint: not by default. This may be report-specific query/projection logic belonging to no single Order. If it recalculates payable prices instead of using locked historical values, audit policy accuracy and audit data separately.

**Scenario C — Service calling many dependencies.** A service loads an order, authenticates the caller, requests the amount, calls the payment port, and saves the result. A reviewer suggests moving everything into Order because the service "calls many classes."

Hint: call count is not proof of misplaced behavior. Side-effect orchestration belongs to the service; pricing and internal transitions belong to Order. Check transactions, idempotency, and tests rather than moving I/O into the entity.

**Scenario D — Calculating loyalty points across multiple objects.** Reward points depend on order subtotal, customer tier, active campaigns, and monthly caps. Should we write `Order.calculateRewardPoints(customer, campaign, ledger)`?

Hint: Order does not own the lifecycles of customers, campaigns, and ledgers. A `RewardPolicy` or domain service receiving snapshots can own the rule while the application service loads data and coordinates saving points. Separate pure policy from transaction handling.

**Scenario E — DTO holding data.** A service maps a vendor API payload into `OrderLine`, reading many DTO properties. Should the mapper move into the SDK's DTO?

Hint: usually not. Mappers/adapters isolate your system from vendor formats. DTOs do not need business methods. Check whether the service is **converting data** or **making invariant-based decisions**.

**Scenario F — Very deep getter chain.** Display code accesses `order.customer.contactAddress.country` in a dashboard. A reviewer flags a Law of Demeter violation and asks for `order.countryForDashboard()`.

Hint: examine whether this is a stable read model/projection and who owns address data. Putting a dashboard-only method on Order couples two unrelated responsibilities. Only if the chain breaks internal encapsulation or repeats in business logic should you consider a meaningful API or dedicated projection.

**Scenario G — Logic moved yet old formula still alive.** `Order.amountToChargeVnd()` exists, yet an invoicing worker still calculates `qty × (price - discount)`. What needs checking?

Hint: check why the worker calculates it itself: live quote, locked price, or interpreting historical records? If it shares the same rule, switch to the shared API/value to prevent drift. If historical invoices preserve snapshot amounts different from current prices, do not merge mechanically.

**Scenario H — Payment succeeded yet saving Order failed.** The payment provider charged, `markPaid()` ran in memory, but the repository reported a conflict. Can `checkout()` simply be retried immediately?

Hint: do not retry blindly. Reconcile the transaction by ID/idempotency key, protect persistence versions, and design appropriate recovery or payment workflows. Order encapsulation does not resolve network side effects.

**Scenario I — Is renaming/relocating the method enough?** `CheckoutService.computeOrderTotal(lines)` was moved to `Order.computeTotalFrom(lines)`, still accepting arbitrary caller-supplied lines without verifying they belong to that order.

Hint: relocating a method alone does not ensure **data ownership**. If Order computes from its own data, it should read its own lines or take a clearly contracted value object. If the calculation is truly independent of Order state, a separate pricing function/service may make more sense.

## 13. Review Checklist: Valid Collaboration or Feature Envy?

### Responsibility Diagnosis

- Is the code **making business decisions** or deliberately orchestrating workflow steps?
- Do the read fields share the same owner, invariants, and reason to change?
- Does the accessed object offer enough domain API so callers need not inspect internals?
- Is logic copied across multiple controllers/services, forcing multi-place edits per policy change?
- If moved, does the target object truly own sufficient data and semantics to perform the work?

### Reviewing Dependencies and Consequences

- Does moving pull SDKs, HTTP, repositories, authorization, or transactions into the entity?
- Does behavior needing multi-aggregate data belong in a separate domain policy rather than one entity?
- Are queries/reports/read models being forced into entities just because they read many fields?
- Do consumers still need public getters/snapshots, and are there compatibility contracts to preserve?
- Does the new code introduce circular dependencies, Large Classes, or valueless forwarding layers?

### Verification

- Do tests protect amounts, units, discounts, boundaries, errors, side effects, and post-error states?
- Are **structural changes** separated from **policy changes**?
- When payment or DB persistence fails, do idempotency/transaction/concurrency boundaries have clear owners?
- After refactoring, can a reader point to **one accountable place** when the pricing formula changes?
- Does updating a rule reduce edit points without introducing unreasonable coupling?

**Key takeaway:** Misplaced Behavior does not mean "a method calls many objects." Look at **who makes the decision and who owns the knowledge being used**. When a service digs into multiple fields of Order to compute totals itself, it is a Move Method candidate if the rule belongs to Order. When a service asks Order for the amount, invokes the payment port, and manages the workflow, that can be **legitimate business orchestration**. Use context, tests, and change scope to determine boundaries rather than counting dots or pushing all logic into one class.

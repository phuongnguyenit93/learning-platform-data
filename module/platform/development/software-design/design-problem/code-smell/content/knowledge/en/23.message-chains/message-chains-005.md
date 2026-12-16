# Moving Processing to Where the Necessary Information Is Owned

> **Chapter:** Message Chains  
> **Focus:** When a component must traverse multiple intermediate objects to fetch data and then process it itself, it may know too much about another component's internal structure. One refactoring direction is **moving the right decision/calculation to where the relevant information and invariants live**, so callers use a meaningful contract rather than depending on structural chains. This must be verified by responsibility, tests, and consumer scope; never apply it mechanically to every nested access path.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **Message Chains** via getter/field chains like **a.getB().getC().getD()**, without mistaking an intentional DTO or JSON schema for a code smell.
2. Analyze **who owns the information**, **who is making the decision**, and **who needs the result**, finding where processing belongs near its data or invariants.
3. Distinguish and combine **Move Method**, **Extract Function**, **Hide Delegate**, **Encapsulate Collection**, **Introduce Value Object**, and **read models/projections** according to the real problem.
4. Protect **behavior, ordering, null cases, immutability, currency, side effects, and compatibility** when shortening call chains or moving behavior to another object.
5. Use tests, change history, and dependency maps to evaluate whether coupling actually decreased or whether meaningless intermediate layers were merely added.

## 1. What Are Message Chains and Why Can They Hurt Maintainability?

A **message chain** is a path a caller must traverse across multiple objects to get what it needs:

~~~typescript
const currencyCode =
  checkout.order.customer.profile.preferences.currency.code;
~~~

Or in object style:

~~~text
checkout
  .getOrder()
  .getCustomer()
  .getProfile()
  .getPreferences()
  .getCurrency()
  .getCode()
~~~

The caller does not merely know the **currency code**. It also knows Checkout holds Order, Order accesses Customer, Customer has Profile, Profile has Preferences, and Preferences holds Currency. If one link reorganizes while the output still needs to be a currency code, the caller may have to change **merely because the representation changed**.

An even more notable sign is when the caller **does not stop at reading**, and uses the fetched details to perform business logic:

~~~typescript
const totalVnd = checkout.order.details.lines.reduce(
  (sum, line) =>
    sum + line.product.pricing.unitPrice.amountVnd * line.quantity,
  0
);
~~~

The checkout function must understand **where unit price lives on each line**, **how quantity is stored**, and **the line-total formula**. If that belongs to the order line / order's responsibility, this is a candidate for **moving processing to where the information is owned**.

**Important point:** A long chain is a **signal to ask questions**, not automatic proof of a flawed design.

### 1.1. Three Forms to Distinguish

| Form | Example | Diagnostic question |
| --- | --- | --- |
| **Navigating to read one value** | **order.customer.profile.displayName**. | Is this a DTO with a public schema or an unstable internal representation? |
| **Navigating then computing itself** | **line.product.pricing.unitPrice.amountVnd × line.quantity**. | Does the calculation belong to Line's responsibility? |
| **Navigating then mutating state** | **order.payment.internal.status = "PAID"**. | Is the caller bypassing invariant ownership or creating invalid states? |

The second and third forms usually warrant closer investigation, especially if the same rule appears across multiple callers. Still, even a pure retrieval function can create unnecessary coupling if the representation changes frequently.

### 1.2. Dot Count Is Not a Quality Metric

~~~typescript
const city = apiResponse.customer.shippingAddress.city;
~~~

If **apiResponse** is JSON/DTO with a schema consumers are permitted to know, reading nested fields can be completely reasonable. Conversely:

~~~typescript
const canConfirm =
  order.state.payment.internal.providerPayload.status === "CAPTURED";
~~~

This chain may be **shorter** than a long getter chain yet far more concerning: domain logic knows a payment provider's internal response payload. Evaluate **knowledge boundaries**, do not count **"."** characters.

## 2. “Where the Information Is Owned” Is Not Necessarily the Deepest Object

A familiar heuristic is **moving behavior closer to the data it needs**. Yet “close to data” does not mean **pushing all code onto the object at the end of the chain**.

Example:

~~~text
Checkout
    └── Order
         └── OrderLine
              └── ProductSnapshot
                   └── UnitPrice
                        └── amountVnd
~~~

If the caller wants **a line's extended total**, a sensible place can be **OrderLine**, because it combines **quantity** with **unit price**.

If the caller wants **the order's merchandise subtotal**, a sensible place can be **Order**, because it owns the line list and aggregation.

If the caller wants to know **whether an order qualifies for free standard shipping in Vietnam**, that decision may belong to **ShippingPolicy**. Order can supply subtotal as input, without needing to know markets, delivery methods, promotions, or carrier configurations.

If the caller wants **to display totals and fee labels on the UI**, formatting and localization typically belong to the **presentation layer**, not OrderLine.

### 2.1. Illustrative Responsibility Map

| Information/rule | Suitable owner in example | What consumers should receive |
| --- | --- | --- |
| Locked unit price of a line | **OrderLine** or price value object on the line. | **lineTotalVnd()** instead of a path through ProductSnapshot. |
| Quantity of a line | **OrderLine**. | **units()** or clearly named query result. |
| Merchandise subtotal of an order | **Order**, based on its OrderLines. | **subtotalVnd()**. |
| Total unit count in an order | **Order**, summed across OrderLines. | **totalUnits()**. |
| Free shipping eligibility rule | **ShippingPolicy**, by market/mode and subtotal. | **isEligibleForFreeShipping(...)**. |
| Display string, localized currency | **Presenter/formatter**. | Numeric data and currency code per contract. |
| Permission check and request handling | **Application/API boundary**. | Validated input and needed domain data. |

There is no single “right class” for every system. In a data-oriented design, summation may live in a **module function** accepting OrderSnapshot rather than a class method. The criterion remains **a single place accountable for the decision**, clear contracts, and minimal unnecessary representation dependency.

### 2.2. Moving Behavior Differs from Merely Hiding the Path

These two styles carry different meanings:

~~~typescript
// Only hides the path: the client still implements the policy.
const priceVnd = line.getUnitPriceAmountVnd();
const totalVnd = priceVnd * line.getQuantity();

// Moves the calculation to where both related facts live.
const totalVnd = line.lineTotalVnd();
~~~

The first can be a transitional step, yet the caller still decides **unit price × quantity**. The second puts **the line-total calculation rule** alongside the price and quantity management. If the locked price representation changes later, callers do not need to update the formula.

However, **lineTotalVnd()** should only hold rules OrderLine genuinely owns. If taxes/fees depend on country, customer, or time-based policies, do not stuff all those laws into an order line.

## 3. Identifying via Relationships Between Callers and Data

Instead of rushing to add **getX()** methods, map out:

1. **What result does the caller need?** A total, state-transition eligibility, shipping address, display data, or a write command?
2. **Which objects are traversed?** A domain model, DTO, ORM record, SDK, or API payload?
3. **Which fields does the processing need?** Do those fields belong to one object/invariant or multiple independent sources?
4. **Who currently owns the rule?** An entity, domain service, policy, adapter, or the caller itself?
5. **If internal representation changes, should the caller reasonably have to change?**
6. **Do multiple callers duplicate the chain and formula?**
7. **Are there extension points or external-repo contracts to preserve?**

### 3.1. Common Signals

| Signal | Risk | Verification step |
| --- | --- | --- |
| Multiple callers use the same **a.b.c.d** chain. | Changing one link breaks many modules. | Inspect call sites, classify DTO vs internals, check change history. |
| Callers use deep fields to compute the same formula. | Duplicate Code, Feature Envy, Shotgun Surgery. | Confirm it is genuinely the **same rule**. |
| Caller navigates to a collection and calls **push/splice**. | Exposes mutable state, bypasses invariants. | Identify owner and read/write contracts. |
| Methods merely forward through multiple classes. | Middle Man, lengthens reading path. | Does the wrapper add semantics, compatibility, or authorization? |
| Dense getters while entity has no behavior. | Domain model may be used as raw data structure. | Does this domain need invariants/lifecycle or is it intentionally data-oriented? |
| Code depends on a vendor's internal DTO. | SDK changes leak into business logic. | Which adapter should own contract translation? |
| Adding one new field forces edits to many presentation helpers. | Data coupling or missing read model. | Can a consumer-oriented projection/DTO be created? |
| Tests mock **getA().getB().getC()** chains. | Tests depend on structure rather than behavior. | Can we test via public contracts and domain-closer fixtures? |

### 3.2. Finding the Right Question About Change

Suppose **ProductSnapshot** changes from:

~~~typescript
product.pricing.unitPrice.amountVnd
~~~

to:

~~~typescript
product.priceAtPurchase.valueVnd
~~~

If every checkout screen, email, invoice, and batch job must be edited **even though the line-total formula did not change**, that is strong evidence ProductSnapshot's representation spread too far.

Conversely, if screens read a **publicly published schema**, changing the field is **a contract change**. You cannot conclude from seeing many edits alone; versioning and adapters may be needed instead of Move Method.

## 4. End-to-End Example: Checkout Reading Deep into Each Line's Unit Price

Suppose a platform selling books and learning videos has a **build checkout preview** use case. The illustrative contract is confirmed as follows:

- An Order contains lines whose **VND unit prices were locked at order creation time**; do not read current catalog list prices when building the preview.
- Each line has **SKU**, **quantity** as a positive integer, and **amountVnd** as a non-negative integer.
- **subtotalVnd** equals the sum of **quantity × amountVnd** across all lines.
- **totalUnits** is the sum of unit quantities, not the line count.
- Eligibility for **free standard shipping** holds only when **market = VN**, **mode = STANDARD**, and **subtotalVnd is 500,000 or more**.
- For **EXPRESS** or **SG**, free-shipping eligibility under this illustrative policy is **false**.
- The function only constructs preview data; it does **not** write to DB, charge payment, reserve inventory, or send notifications.
- Boundary JSON has already been parsed/validated; integer totals must remain within JavaScript's safe integer range.

These conditions and amounts **serve only this lesson** and do not represent a real business's actual policy. In real systems, separately confirm currency units, limits, rounding, discounts, taxes, versioning, and snapshot rules.

### 4.1. Nested Input Model Currently in Use

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingSelection = Readonly<{
  market: Market;
  mode: DeliveryMode;
}>;

type OrderLineSnapshot = Readonly<{
  product: Readonly<{
    sku: string;
    pricing: Readonly<{
      unitPrice: Readonly<{
        amountVnd: number;
        currency: "VND";
      }>;
    }>;
  }>;
  quantity: number;
}>;

type OrderRecord = Readonly<{
  id: string;
  details: Readonly<{
    lines: readonly OrderLineSnapshot[];
  }>;
}>;

type CheckoutInputBefore = Readonly<{
  order: OrderRecord;
  shipping: ShippingSelection;
}>;

type CheckoutPreview = Readonly<{
  orderId: string;
  subtotalVnd: number;
  totalUnits: number;
  qualifiesForFreeStandardShipping: boolean;
}>;
~~~

Here **pricing.unitPrice.amountVnd** is understood as a **VND price snapshot locked inside the order**, not a live reference to a catalog whose price changes over time. If it were the current price from a product catalog, moving code into OrderLine **would not automatically solve price-history issues**; verify where snapshots are stored.

### 4.2. Before Refactoring: Checkout Knows the Deep Path and Formula

~~~typescript
function qualifiesForFreeStandardShipping(
  subtotalVnd: number,
  shipping: ShippingSelection
): boolean {
  return shipping.market === "VN"
    && shipping.mode === "STANDARD"
    && subtotalVnd >= 500_000;
}

function buildCheckoutPreviewBefore(
  input: CheckoutInputBefore
): CheckoutPreview {
  const subtotalVnd = input.order.details.lines.reduce(
    (sum, line) =>
      sum + line.product.pricing.unitPrice.amountVnd * line.quantity,
    0
  );

  const totalUnits = input.order.details.lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  );

  return {
    orderId: input.order.id,
    subtotalVnd,
    totalUnits,
    qualifiesForFreeStandardShipping:
      qualifiesForFreeStandardShipping(subtotalVnd, input.shipping)
  };
}
~~~

This function **has no proven bug** for valid inputs. The issue is that **structural knowledge and decision authority** are placed awkwardly:

1. Checkout knows Order has **details.lines**.
2. Checkout knows OrderLine contains **product.pricing.unitPrice.amountVnd**.
3. Checkout knows each line's **unit price × quantity** formula.
4. Checkout knows how to aggregate across all lines.
5. Checkout also invokes the free-shipping policy, a separate responsibility.

To change unit-price representation, developers must edit checkout even though **business outputs are unchanged**. If email and invoice share similar formulas, they may be affected as well.

**Do not conclude the function's entire processing must move into Order.** Line and order totals can move, yet shipping policy should stay a separate boundary.

### 4.3. Dependency Diagram Before Refactoring

~~~mermaid
flowchart TD
    C["Checkout preview builder"] --> O["OrderRecord.details"]
    O --> L["lines[]"]
    L --> P["product.pricing"]
    P --> U["unitPrice.amountVnd"]
    L --> Q["quantity"]
    U --> M["Checkout computes line totals and subtotal itself"]
    Q --> M
    M --> S["Shipping free-standard rule"]
    S --> R["CheckoutPreview"]
~~~

In this diagram, **Checkout must walk down to the deepest representation before computing**. An internal change from product snapshot to line snapshot can ripple up to the preview builder.

## 5. Step 1: Move Line-Total Calculation to OrderLine

The calculation **amountVnd × quantity** needs exactly **two pieces of information belonging to the same line**. When OrderLine owns **quantity and locked unit price**, a **lineTotalVnd()** method is a verifiable choice.

~~~typescript
class OrderLine {
  private constructor(
    private readonly sku: string,
    private readonly quantity: number,
    private readonly unitPriceVnd: number
  ) {}

  static fromSnapshot(snapshot: OrderLineSnapshot): OrderLine {
    return new OrderLine(
      snapshot.product.sku,
      snapshot.quantity,
      snapshot.product.pricing.unitPrice.amountVnd
    );
  }

  lineTotalVnd(): number {
    return this.unitPriceVnd * this.quantity;
  }

  units(): number {
    return this.quantity;
  }
}
~~~

**What changed:**

- Only **OrderLine.fromSnapshot** understands the input's **product.pricing.unitPrice** structure.
- Consumers using **OrderLine.lineTotalVnd()** do not need to know which field stores the price.
- The line-total calculation has one named source.
- **units()** lets the aggregation layer obtain quantity without touching internal representation.
- No new validation was added during this structural move; inputs still must satisfy Section 4 assumptions.

### 5.1. Is This Move Method or Extract Function?

If **CheckoutBuilder.calculateLineTotal(line)** originally existed yet primarily used **OrderLine**'s data, moving it onto OrderLine aligns with **Move Method**.

If an expression was merely repeated inside a function, you can first **Extract Function** into **lineTotalVnd(line)** and then evaluate ownership. In a data-oriented architecture, keeping a pure function in the OrderLine module may fit better than creating a class just to hold a method.

What matters most is that **interfaces and responsibilities become clear**, not that class syntax is required to be considered right.

### 5.2. Why Not Move Everything into UnitPrice?

**UnitPrice** knows the price of **one unit**, not necessarily the line's **quantity**. Writing:

~~~typescript
unitPrice.calculateLineTotalVnd(quantity)
~~~

can still make sense if UnitPrice is a **specialized value object supporting multiplication by quantity**. However, if line calculation involves volume discounts, line taxes, product identity, or valid quantities, **OrderLine** may be the better owner.

A small operation can have more than one reasonable home. Choose based on **invariants and confirmed types of change**, not a rule to always push methods to the last object in the chain.

### 5.3. Do Not Let the Factory Become a Backdoor for Callers to Walk the Structure

**fromSnapshot** reads **product.pricing.unitPrice** because it sits at the **data conversion boundary**. That can be intentional coupling between an input DTO and the domain.

Other use cases should not construct OrderLine and then call a getter like **getProduct().getPricing().getUnitPrice()** to calculate totals. If the snapshot schema changes, only the boundary mapper/factory needs to change while the domain API stays stable.

## 6. Step 2: Move Aggregation to the Collection Owner

Order owns the OrderLine collection in this example, so Order can expose **subtotalVnd()** and **totalUnits()**.

~~~typescript
class Order {
  private constructor(
    readonly id: string,
    private readonly lines: readonly OrderLine[]
  ) {}

  static fromRecord(record: OrderRecord): Order {
    const lines = record.details.lines.map(
      line => OrderLine.fromSnapshot(line)
    );
    return new Order(record.id, lines);
  }

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.lineTotalVnd(),
      0
    );
  }

  totalUnits(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.units(),
      0
    );
  }
}
~~~

**Responsibility split across two levels:**

- **OrderLine** knows price/quantity of one line and computes **lineTotalVnd**.
- **Order** knows which lines belong to the order and sums them into **subtotalVnd**.
- **Checkout** does not need to know the path to **product.pricing.unitPrice.amountVnd**.

If Order later stores lines in a Map, groups lines, or changes snapshot construction, the checkout builder can still simply call **order.subtotalVnd()** and **order.totalUnits()**.

### 6.1. Avoid Exposing a Mutable Collection Through a Getter

A weaker solution:

~~~typescript
class OrderWithLeakyGetter {
  constructor(public readonly lines: OrderLine[]) {}

  getLines(): OrderLine[] {
    return this.lines;
  }
}
~~~

Callers can still do:

~~~typescript
orderWithLeakyGetter.getLines().splice(0, 1);
~~~

A getter shorter than the old chain **does not automatically protect ownership**. In the post-refactoring example, Order keeps the collection private and does not let checkout mutate or iterate over it directly because checkout only needs aggregated results.

If consumers need line-by-line details for display, an **order.linesSnapshot()** returning a read model or contracted projection can be used; exposing a mutable domain collection is not required.

### 6.2. Do Not Create Methods for Meaningless Access Steps

Avoid creating a cascade of wrappers:

~~~text
Checkout.getOrder()
  -> Order.getLines()
  -> OrderLine.getProduct()
  -> Product.getPricing()
  -> Pricing.getUnitPrice()
  -> UnitPrice.getAmount()
~~~

If **after refactoring callers must still string together that entire chain**, we only moved where getters are declared without reducing coupling. **subtotalVnd()** is meaningful because it hides both **the path and the aggregation**.

## 7. Step 3: Keep Policy Independent in ShippingPolicy

The goal is moving **processing to the right responsibility**, not dumping all checkout logic into Order. Free shipping eligibility depends on **market**, **delivery mode**, and **subtotal**, not solely data inside Order.

~~~typescript
class ShippingPolicy {
  qualifiesForFreeStandardShipping(
    subtotalVnd: number,
    selection: ShippingSelection
  ): boolean {
    return selection.market === "VN"
      && selection.mode === "STANDARD"
      && subtotalVnd >= 500_000;
  }
}

function buildCheckoutPreviewAfter(
  order: Order,
  shipping: ShippingSelection,
  policy: ShippingPolicy
): CheckoutPreview {
  const subtotalVnd = order.subtotalVnd();

  return {
    orderId: order.id,
    subtotalVnd,
    totalUnits: order.totalUnits(),
    qualifiesForFreeStandardShipping:
      policy.qualifiesForFreeStandardShipping(
        subtotalVnd,
        shipping
      )
  };
}
~~~

**What was achieved:**

1. Checkout only knows the **Order API** and **ShippingPolicy API**, not internals of each line.
2. Order does not have to know **VN/SG** or delivery modes, avoiding reverse dependencies on shipping.
3. ShippingPolicy does not need to know the **order.details.lines** tree; it receives **subtotalVnd** as sufficient business data for the illustrative decision.
4. If Order changes representation, Checkout does not edit formulas.
5. If free-shipping thresholds change, edit ShippingPolicy and test the policy directly.

### 7.1. Clearer Dependencies, No Framework Needed Yet

In the example, **ShippingPolicy** is a small class naming the boundary. If the policy has no state or dependencies, a pure function:

~~~typescript
function qualifiesForFreeStandardShipping(
  subtotalVnd: number,
  selection: ShippingSelection
): boolean {
  return selection.market === "VN"
    && selection.mode === "STANDARD"
    && subtotalVnd >= 500_000;
}
~~~

is also reasonable. No Strategy, Factory, or DI container is needed when only a single fixed rule is confirmed.

### 7.2. When Shipping Fees Need More Data

If new requirements add **weight, delivery zone, order timestamp, and customer conditions**, the policy may need a **ShippingContext** with validated fields. Still, do not pass the entire Order object so the policy walks **Order.customer.account.shippingPreferences...** itself.

Select **minimal yet sufficient** semantic inputs; create a **ShippingQuoteInput** or value object if values must travel together to preserve invariants.

### 7.3. Diagram After Separating Responsibilities

~~~mermaid
flowchart TD
    C["Checkout preview builder"] -->|"subtotalVnd(), totalUnits()"| O["Order"]
    O -->|"lineTotalVnd(), units()"| L["OrderLine"]
    L --> P["Locked unit price + quantity"]
    C -->|"subtotal + market + mode"| S["ShippingPolicy"]
    S -->|"free-shipping decision"| C
    C --> R["CheckoutPreview DTO"]
~~~

Navigation chains do not have to disappear from the **entire system**. They are **confined to the responsible owner or boundary mapping**, rather than leaking into every consumer.

## 8. How Do Before and After Differ in Maintenance?

| Criterion | Before | After |
| --- | --- | --- |
| **Does Checkout know line representation?** | Yes: **product.pricing.unitPrice.amountVnd**. | No: only calls **Order.subtotalVnd()**. |
| **Owner of line-total formula** | Checkout. | **OrderLine.lineTotalVnd()**. |
| **Owner of line aggregation** | Checkout. | **Order.subtotalVnd()** and **totalUnits()**. |
| **Free-shipping policy** | Policy function receiving subtotal/market/mode. | Stays in dedicated policy, not stuffed into Order. |
| **Changing how unit price is stored** | May force edits to Checkout, email, invoice if sharing the chain. | Centralized in mapper/OrderLine per contract. |
| **Testability** | Must construct entire data tree to test any calculation at Checkout. | Test line, order, and shipping separately; keep preview integration tests. |
| **Overengineering risk** | Fewer classes, yet representation leaks deeply. | Clear owners; avoid adding valueless wrappers. |

Coupling reduction should be weighed against **real requirements**. If the codebase has only one place reading a JSON snapshot and the schema is published and stable, the before approach may already be simple enough. Do not create new domain objects merely because you see multiple dots.

## 9. Test Suite Confirming Behavior and Ownership Shift

### 9.1. Input Data Case

Choose two lines:

| SKU | Unit price VND | Quantity | Line total VND |
| --- | ---: | ---: | ---: |
| BOOK-1 | 150,000 | 2 | 300,000 |
| VIDEO-1 | 100,000 | 2 | 200,000 |
| **Total** | | **4 units** | **500,000** |

With **VN/STANDARD**, it meets the **500,000 VND** free-shipping threshold. With VN/EXPRESS and SG/STANDARD, it is not free under the example contract.

### 9.2. Before and After Regression Tests

~~~typescript
// Jest/Vitest; assumes types/functions/classes from Sections 4–7
// are imported from the before and after versions.
describe("message chain refactoring for checkout", () => {
  const record: OrderRecord = {
    id: "order-1",
    details: {
      lines: [
        {
          product: {
            sku: "BOOK-1",
            pricing: {
              unitPrice: { amountVnd: 150_000, currency: "VND" }
            }
          },
          quantity: 2
        },
        {
          product: {
            sku: "VIDEO-1",
            pricing: {
              unitPrice: { amountVnd: 100_000, currency: "VND" }
            }
          },
          quantity: 2
        }
      ]
    }
  };

  const vnStandard: ShippingSelection = {
    market: "VN", mode: "STANDARD"
  };
  const policy = new ShippingPolicy();

  const expected: CheckoutPreview = {
    orderId: "order-1",
    subtotalVnd: 500_000,
    totalUnits: 4,
    qualifiesForFreeStandardShipping: true
  };

  it("preserves expected checkout data", () => {
    const before = buildCheckoutPreviewBefore({
      order: record, shipping: vnStandard
    });
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(record), vnStandard, policy
    );

    expect(before).toEqual(expected);
    expect(after).toEqual(expected);
  });

  it.each([
    [{ market: "VN", mode: "EXPRESS" }, false],
    [{ market: "SG", mode: "STANDARD" }, false]
  ] as const)(
    "preserves shipping distinction for %j",
    (shipping, expectedFree) => {
      const before = buildCheckoutPreviewBefore({
        order: record, shipping
      });
      const after = buildCheckoutPreviewAfter(
        Order.fromRecord(record), shipping, policy
      );

      expect(before.qualifiesForFreeStandardShipping)
        .toBe(expectedFree);
      expect(after).toEqual(before);
    }
  );

  it("keeps the threshold boundary below 500000", () => {
    const oneUnitShorter: OrderRecord = {
      id: "order-2",
      details: {
        lines: record.details.lines.map((line, index) =>
          index === 1 ? { ...line, quantity: 1 } : line
        )
      }
    };
    const before = buildCheckoutPreviewBefore({
      order: oneUnitShorter, shipping: vnStandard
    });
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(oneUnitShorter), vnStandard, policy
    );

    expect(before.subtotalVnd).toBe(400_000);
    expect(before.qualifiesForFreeStandardShipping).toBe(false);
    expect(after).toEqual(before);
  });

  it("handles empty order consistently", () => {
    const empty: OrderRecord = {
      id: "empty", details: { lines: [] }
    };
    const after = buildCheckoutPreviewAfter(
      Order.fromRecord(empty), vnStandard, policy
    );
    expect(after).toEqual({
      orderId: "empty",
      subtotalVnd: 0,
      totalUnits: 0,
      qualifiesForFreeStandardShipping: false
    });
  });
});
~~~

Tests protect **expected outputs from the contract**, not merely comparing two implementations. The tests do not prove data received over HTTP was validated or that nothing external still uses the old chain; inspect related boundaries as well.

### 9.3. Test Guarding Against Aliasing Input Data

In the example, **OrderLine.fromSnapshot** stores a number value, not a reference to the **product/pricing** object. If a caller mutates the snapshot after Order is created, Order should not change its locked price.

~~~typescript
const mutableLine = {
  product: {
    sku: "BOOK-1",
    pricing: {
      unitPrice: {
        amountVnd: 150_000,
        currency: "VND" as const
      }
    }
  },
  quantity: 2
};
const record: OrderRecord = {
  id: "order-snapshot",
  details: { lines: [mutableLine] }
};

const order = Order.fromRecord(record);
mutableLine.product.pricing.unitPrice.amountVnd = 1;

// Price inside Order is a creation-time snapshot, unaffected by input mutation.
expect(order.subtotalVnd()).toBe(300_000);
~~~

Note: **Readonly** in TypeScript helps mainly at compile time; it does not automatically copy or freeze objects at runtime. Here the **fromSnapshot** boundary extracts a primitive **number**, holding no reference to the original mutable price object. When nested objects are kept in the domain, verify copy/ownership strategies separately.

### 9.4. Testing Across Three Levels

| Level | Useful tests | Why? |
| --- | --- | --- |
| **OrderLine** | Price times quantity, 0 if contract permits, large numbers. | Confirms the calculation sits on the right owner. |
| **Order** | Multi-line sum, empty lines, totalUnits as unit count. | Confirms aggregation does not drift. |
| **Checkout/Shipping** | 500,000 threshold, market/mode, expected preview. | Confirms orchestration and policy boundary. |
| **API/persistence** | Runtime validation, locked snapshot, data from older versions. | Do not infer from unit tests that migration/external contracts are all sound. |

## 10. Cases Involving **null**, Missing Data, and Fallbacks

A call chain may use optional chaining:

~~~typescript
const email =
  account?.profile?.contacts?.primaryEmail ?? null;
~~~

When switching to **account.primaryEmail()**, confirm which situations were previously distinguished:

- **account** has not been loaded.
- **profile** has not been created.
- **contacts** does not exist.
- **primaryEmail** is null, undefined, or an empty string.
- Data is **unauthorized** to access due to missing permissions.

A new getter returning **""** instead of **null** already changed the contract even if the UI appears similar.

### 10.1. Do Not Hide the Difference Between “Absent” and “Not Loaded”

~~~typescript
type EmailLookup =
  | { kind: "FOUND"; email: string }
  | { kind: "MISSING" }
  | { kind: "NOT_LOADED" };
~~~

If business logic must distinguish three cases, a named contract can be clearer than an optional chain returning undefined. Yet **do not build a complex discriminated union** if the product genuinely just needs an optional email with no differing behavior.

### 10.2. Where Defaults Are Handled Also Belongs to Responsibility

~~~typescript
// Caller guesses a fallback itself:
const country = customer.address?.countryCode ?? "VN";
~~~

Defaulting country to **VN** can miscalculate shipping fees or processing rights when an address is missing. Identify **the source of the default rule**: do requirements truly permit a fallback or must an error be returned?

Converting to **customer.getShippingCountry()** does not automatically authorize keeping an arbitrary fallback; test missing-data cases per contract.

### 10.3. Do Not Change Exception Behavior Unexpectedly

If the old chain threw when a link was null, while the new method returns **null** to be “safe,” behavior changed. That may be an intentional improvement, yet it is no longer a behavior-preserving refactoring. Keep bug fixes and structural refactors distinct in tests/reviews.

## 11. When Information Spans Multiple Sources, a Policy Can Beat Move Method

A formula needing data from **Order**, **Customer**, **ShippingProvider**, and **PromotionCampaign** does not naturally have the last object in a chain as its owner.

Example:

~~~typescript
type FreeShippingInput = Readonly<{
  subtotalVnd: number;
  market: Market;
  mode: DeliveryMode;
  membershipTier: "REGULAR" | "GOLD";
}>;

function qualifiesForPromotion(
  input: FreeShippingInput
): boolean {
  return input.market === "VN"
    && input.mode === "STANDARD"
    && (input.subtotalVnd >= 500_000 ||
        input.membershipTier === "GOLD");
}
~~~

This is **a new policy for illustration only**, not an automatic modification of the checkout example's policy. If a GOLD feature is confirmed, a **PromotionPolicy** or **ShippingPolicy** can own the decision, receiving named inputs; Order does not need to access **customer.account.membership.tier** itself.

### 11.1. Benefits of Explicit Inputs

- The policy states the exact information it needs.
- Avoids importing Customer/Order trees or external SDKs.
- Threshold, GOLD, market, and mode cases can be tested independently.
- Makes it clear at which boundary data was validated/locked.
- Changing Customer representation does not force changing the formula.

Yet if passing **50 discrete parameters**, a parameter object or value object may be needed. Passing an **AppContext** holding tokens, database, logger, account, tenant, cart, and profile just to read tier hides dependencies again.

### 11.2. Do Not Bundle Independent Policies Merely Because They Read the Same Object Tree

Suppose an email formatter and a shipping policy both read **customer.profile.locale**. They both read locale, yet their reasons to change differ:

- The formatter needs locale to display text.
- The shipping policy may not need locale, needing a validated **market** instead.

Do not create **CustomerEverythingPolicy** to gather every method looking at Customer. Share contracted data while keeping decision ownership aligned with each domain.

## 12. Hide Delegate: Useful, Yet Not an End in Itself

**Hide Delegate** reduces callers' need to know a delegated object's structure:

~~~typescript
// Before: client knows Manager lives inside Department on Employee.
const manager = employee.department.manager;

// After: employee exposes a meaningful query,
// if the business treats manager as employee information.
const manager = employee.getManager();
~~~

Benefit: when organization structure shifts from **department.manager** to another layout, callers using **getManager** may not need edits.

However, if every class merely forwards a getter:

~~~text
Checkout.getManager()
  -> Order.getManager()
  -> Customer.getManager()
  -> Department.getManager()
~~~

the internal chain still exists and can create **Middle Man**, even though consumers see a short method. Ask **who genuinely owns the “manager” contract** and whether a read-layer query belongs better than scattering getters everywhere.

### 12.1. Hide Delegate vs. Move Method

| Technique | Essence | When to consider |
| --- | --- | --- |
| **Hide Delegate** | Expose a query/delegating API so callers do not know the path to the delegate. | Callers only need a result across a volatile internal chain. |
| **Move Method** | Move the calculation/decision itself to the component owning data or invariants. | Callers are doing the owner's job, duplicating the same formula/rule. |
| **Extract Function** | Name a piece of processing and isolate inputs/outputs. | Want to clarify intent before deciding location/ownership. |
| **Extract Class** | Split a distinct responsibility out of an existing object. | One object holds multiple genuine reasons to change. |
| **Introduce Parameter Object** | Group meaningful shared inputs. | A policy needs cohesive parameters or coupled invariants. |
| **Read Model/Projection** | Publish consumer-oriented data instead of exposing entity internals. | UI, APIs, reports need multiple read fields, not entity rule execution. |

Sometimes **Hide Delegate** alone suffices. In the line-total example, **Move Method** adds more value because callers do not merely read unit price—they also **decide the multiplication and summation**.

## 13. Avoid Moving Behavior to the Wrong Layer

Some choices appear to “shorten the chain” while increasing coupling:

### 13.1. Putting presentation into entities

~~~typescript
// Risk: Order must know locale, formatting, and UI details.
order.renderCheckoutHtml("vi-VN");
~~~

If Order only owns money and lines, **rendering HTML** is a separate responsibility. A better contract can be **order.subtotalVnd()** + **MoneyFormatter**/presenter. The domain does not need to import UI frameworks or stylesheets.

### 13.2. Putting provider I/O into value objects

~~~typescript
// Risk: line item makes network calls itself to fetch fees.
await orderLine.fetchCourierFeeFromProvider();
~~~

A line does not necessarily own shipping providers. Adding I/O turns a pure calculation asynchronous and hard to test. Let the application service fetch external data, then pass it to an appropriate policy or operation.

### 13.3. Dumping everything into a God Object

An **Order** can start small and balloon as every caller moves deep chains onto it: money, inventory, permissions, email, analytics, PDF export, retries, webhooks.

**Move Method** does not mean “if order appears in the chain, dump everything onto Order.” Inspect **reasons to change** and which data/invariants Order must protect.

### 13.4. Exposing many public setters/getters without protecting invariants

~~~typescript
class OrderWithSetters {
  setUnitPriceVnd(value: number): void { /* ... */ }
  setQuantity(value: number): void { /* ... */ }
  setSubtotalVnd(value: number): void { /* ... */ }
}
~~~

If **subtotalVnd** is derived from price and quantity, three setters can create inconsistent values. A more meaningful API can be **changeQuantity(sku, quantity)** with validity checks and computed subtotal on read, or confirmed snapshot/immutability mechanisms.

### 13.5. “No chain” yet dependencies remain hidden

~~~typescript
function subtotalVnd(): number {
  return GlobalOrderContext.getCurrentOrder().computeSubtotal();
}
~~~

The function has no long chain at the caller, yet now depends on **Global Data**. If two requests share the singleton context, orders can bleed across requests. Passing a specific **Order** or snapshot into the use case per scope is better.

## 14. Side Effects, Lazy Loading, and Performance of Message Chains

A getter chain can look like field access while actually **performing I/O**:

~~~typescript
const total = await order.getLinesFromRepository()
  .then(lines => calculateSubtotal(lines));
~~~

If **getLines** uses ORM/proxy lazy loading, moving a method can alter:

- Database query counts.
- Data loading timing.
- Transaction scope and session lifecycle.
- Errors when data has not been loaded yet.
- Caching, invalidation, or lazy proxy behavior.

### 14.1. Avoiding N+1 When “Moving a Method onto the Entity”

Consider a list report of 1,000 Orders. If each call to **order.subtotalVnd()** lazy-loads lines, the system may run one query for orders and 1,000 queries for lines.

You cannot conclude a refactoring succeeded just because the API is shorter. You may need:

- Bounded eager/batched loading.
- Database-level projection/aggregate queries if the report only needs totals.
- Read models storing total snapshots per consistency requirements.
- Pure domain methods operating on preloaded data while loading is orchestrated by the application/query layer.

**Do not put DB queries into OrderLine.lineTotalVnd()** when the original calculation was pure. That changes behavior, performance, and testability.

### 14.2. Separating Read Data from Control Data

A list page may need **100,000 aggregated records**. Hydrating full Order entities per row just to read subtotal may be unsuitable. A read model/projection at the query boundary reduces load while still hiding internal schemas from UI.

What matters is that **confirmed total rules** stay consistent between command and read paths. If cached totals are used, define clear update/versioning policies; do not silently maintain two independent formulas that can drift.

### 14.3. Arithmetic Rules Cannot Be Changed Arbitrarily

In the VND example, **amountVnd × quantity** uses number. When prices or quantities are large or totals exceed **Number.MAX_SAFE_INTEGER**, precision can be lost. Refactoring from number to **Money/BigInt** or decimal:

- Requires confirming units, currency, and rounding policies.
- **JSON serialization** of BigInt differs from number.
- Boundary tests and legacy data must be updated.
- Is an intentional model/contract change, not just Move Method.

The benefit of the OrderLine boundary is having **one primary place** to update price representation when real requirements arise.

## 15. Preserving Contracts, Errors, and Historical Data

### 15.1. A Deep Chain Can Belong to a Public Contract

If **product.pricing.unitPrice.amountVnd** is an SDK schema published to partners, fields cannot be deleted immediately just because internals switched to **lineTotalVnd()**. Distinguish:

- **Internal representation** of the domain can change after migrating callers.
- **Public schemas/APIs** with consumers may need preservation, versioning, or deprecation.
- **Database schemas** with historical data require migration/rehydration.
- **Generated code/plugins** may rely on field names even if internal static search misses them.

Maintaining a compatibility adapter/facade during migration can be right. Yet do not maintain **two independent line-total formulas**.

### 15.2. Preserving Error Order and Input Validation

Suppose checkout previously:

1. Checked read permission on the order.
2. Validated shipping input.
3. Fetched order data.
4. Computed subtotal.

If switching to **Order.fromRecord** and calling **subtotalVnd()** before permission checks, information may leak or returned error types may change.

**Refactoring must not arbitrarily change security-check order**, exceptions, or side effects. Tests must cover critical error flows within the contract scope.

### 15.3. Locked Snapshots Must Not Be Recomputed from Current Catalog Prices

A Product's catalog price can change after an order is confirmed. If OrderLine uses **CatalogProduct.currentPriceVnd()** on every calculation, historical invoices can change totals when reopened.

In the example, OrderLine is built from the **order line's price snapshot**, so changing prices on source objects afterward does not alter results. In real products, locked records may also need currency, discount version, tax rules, effective dates, and decision evidence. **Moving a method near data does not automatically create historical snapshots**; the data contract must be verified separately.

### 15.4. Concurrency and Transactions Remain Concerns to Check

An **order.subtotalVnd()** method being accurate on one instance does not prevent two concurrent requests from loading/editing/saving Order and overwriting each other. If OrderLine quantities are edited during checkout, determine when snapshots lock and apply transactions/optimistic concurrency/idempotency as required.

**Reducing Message Chains** improves architecture and coupling. It does not replace storage consistency mechanisms.

## 16. Related Code Smells and How to Distinguish Them

| Smell | Relation to Message Chains | What to distinguish |
| --- | --- | --- |
| **Inappropriate Intimacy** | Caller knows representation too deeply and may mutate another module's invariants. | A DTO under a public schema has deep fields yet is not necessarily wrong. |
| **Feature Envy** | Method primarily uses another object's data to make decisions. | Reading contracted data in presentation can be reasonable. |
| **Middle Man** | Hiding chains with many pointless forwarding methods can create a new smell. | Compatibility adapters or use-case facades can still carry value. |
| **Shotgun Surgery** | Changing one object's representation forces edits in many chain-using callers. | Genuine public contract changes may validly require consumer updates. |
| **Duplicate Code** | Multiple callers compute **price × quantity** after getter chains. | Two calculations similar in syntax yet differing in policy should not necessarily merge. |
| **Long Method** | Long chains plus conditionals and steps make control flow hard to read. | Extracting functions does not necessarily shift ownership; pick the right home. |
| **Large Class** | Stuffing all data-reading methods into Order to remove chains can create a God Object. | An aggregate with many cohesive behaviors sharing invariants can be valid. |
| **Mutable Data** | Getters expose collections/nested objects for callers to mutate outside owner. | Read-only DTOs with public fields can be completely appropriate. |
| **Global Data** | Hiding chains behind singletons/service locators increases implicit dependencies. | Process-scoped immutable config is a legitimate need. |
| **Data Clumps** | Several nested fields always passed together may need a value/parameter object. | Do not wrap merely because two values appear together once. |
| **Speculative Generality** | Creating registries/strategies for every link when only one use case exists. | Real test/I-O/contract boundaries may justify early abstraction. |

### 16.1. Why Can Two Smells Share the Same Symptom?

A **CheckoutService** reading **order.customer.profile.membership.tier** and computing a discount:

- Has **Message Chains** because the caller navigates through multiple objects.
- May have **Feature Envy** because the decision relies heavily on Customer/Membership data.
- May have **Inappropriate Intimacy** if the caller inspects private fields or mutates state itself.
- May have **Shotgun Surgery** if changing membership structure requires editing email, checkout, and batch jobs.

You do not need to “cure” each smell name with a separate pattern. Pick one change that **reduces the shared root cause**: place the policy on its rightful owner and give callers the contract they need.

## 17. Step-by-Step Refactoring Workflow

### Step 1 — Record a verifiable symptom

For example: “Changing how locked unit price is represented forces Checkout, email, and invoice to edit the same **product.pricing.unitPrice.amountVnd** expression; all three also multiply quantity themselves.”

This is a concrete hypothesis, better than “too many dots.”

### Step 2 — Find all consumers within permitted scope

Scan chain readers, getters, mappers, serializers, DI/config, ORMs, plugins, tests, and public APIs. Mark clearly **checked**, **unchecked**, and **out of scope**. **Finding zero usages in one repo** does not prove zero external consumers.

### Step 3 — Write an ownership table

Determine what **OrderLine** owns, what **Order** owns, what **ShippingPolicy** decides, and what **Checkout** merely orchestrates. When data spans different domains, consider policies or input contexts rather than stuffing into one entity.

### Step 4 — Establish expected behavior and characterization tests

Test subtotal, totalUnits, free-shipping threshold, empty cases, market/mode, and snapshots. For code with I/O, add error and side-effect tests. If an old bug is discovered, separate the intentional bug fix from structural refactoring.

### Step 5 — Move one small calculation first

Extract **lineTotalVnd** and move it to OrderLine or its module. Verify compiler and relevant tests. Do not simultaneously change schemas, rounding, validation, and the entire payment flow.

### Step 6 — Move aggregation to the collection owner

Add **Order.subtotalVnd()** and **Order.totalUnits()**. Ensure callers do not need to know **Order.details.lines**. If UI needs details, provide a contracted read model rather than a mutable collection.

### Step 7 — Keep policies and boundaries in their proper places

The preview function still invokes ShippingPolicy. Do not move HTTP/SDKs, UI formatting, timezones, or authorization into Order simply because old code sat in a chain.

### Step 8 — Migrate callers and preserve compatibility intentionally

Migrate Checkout first, then email/invoice/jobs per scope. Keep old shims calling the new API if contracts must stay intact. Avoid having two places maintain independent copies of the same rule during migration.

### Step 9 — Remove no-longer-needed internal access

Once all supported consumers have migrated, narrow exports/getters or update mappers. For public APIs, follow deprecation and versioning policies; do not delete immediately merely because internal tests pass.

### Step 10 — Evaluate against the next change

Try switching representation from **unitPrice.amountVnd** to **priceAtPurchase.valueVnd**. If only the data mapper/OrderLine needs edits while Checkout stays intact, that is evidence of reduced coupling. Also measure performance and query counts if lazy loading exists.

## 18. Comparative Scenarios: When to Move Processing and When Not To

### Scenario A — UI reading a public schema

A component reads **apiResponse.customer.address.city** to render. The API schema is versioned and designed for consumers.

**Assessment:** This can be normal data reading. There is no need to create a Customer class with **getCity()** just for fewer dots. If the API schema changes frequently, a frontend adapter/projection can isolate churn better.

### Scenario B — Services computing line totals themselves

Email, checkout, and invoice all write **line.product.price.amount × line.quantity** on the same order's snapshot.

**Assessment:** If it is a single source of truth, moving **lineTotal** to the owner and **subtotal** to Order/policy module can cut duplication. For finalized invoices, use historical snapshots, not current catalog prices.

### Scenario C — Getter exposing a mutable array

**Cart.getLines().push(...)** is called from controllers, workers, and UI state adapters.

**Assessment:** Risk lies in **external mutation of collection outside owner**; apply Encapsulate Collection and commands like **addLine**. Returning another getter that still exposes the same array does not solve the issue.

### Scenario D — Information lives across multiple domains

Checking free shipping requires market, subtotal, delivery mode, and tier. A developer plans to move all logic into Customer because the old chain started with **customer.profile...**.

**Assessment:** Customer does not own all the data. A dedicated policy receiving explicit inputs usually fits better, avoiding Customer importing Order/Shipping or creating cycles.

### Scenario E — A forwarding-only facade

**Checkout.getCustomerTier() → Order.getCustomerTier() → Customer.getTier() → Membership.getTier()**; controllers still compute loyalty discounts themselves.

**Assessment:** Risks merely creating Middle Man. Determine who owns discount policy; move the decision to the policy rather than adding getters.

### Scenario F — ORM lazy loading

The new **Order.subtotalVnd()** calls **order.getLines()** to lazy-load from the DB. A report lists 2,000 orders and each triggers a query.

**Assessment:** The API looks cleaner while performance worsens. Query projections, preloading, or batch fetching may fit; keep domain methods pure when possible.

### Scenario G — Chain into a payment SDK

**order.payment.providerSdk.currentTransaction.state** is used by a controller to decide whether to mark PAID.

**Assessment:** Potential Inappropriate Intimacy with SDK and Order invariants. An adapter verifies callbacks and returns **VerifiedPayment**; Order decides transitions; application orchestration persists/commits.

### Scenario H — Nulls carrying different meanings

**account.profile?.manager?.email ?? ""** is converted into **account.getManagerEmail()** always returning an empty string.

**Assessment:** Verify whether **no manager**, **data not loaded**, and **access denied** are equivalent. The getter may need Option/Result or contract-defined exceptions rather than swallowing errors.

### Scenario I — Small Money value object

**Money** holds amount and currency, checks same-currency addition, and multiplies by quantity. A team wants to remove it to reduce class count.

**Assessment:** It can be a good owner for currency invariants. Do not equate “fewer classes” with “less coupling”; moving calculations into OrderLine can use Money internally rather than plain numbers when real requirements exist.

### Scenario J — Deep chain in a tree algorithm

A parser reads **node.children[i].token.position.offset** against a stable AST schema.

**Assessment:** The algorithm needs to know the tree/token structure as a contract. No need to add **node.getOffsetForChildAt(i)** everywhere if it bloats the API. Consider ownership, schema stability, and actual churn.

### Scenario K — Refactoring introduces a cycle

Checkout no longer accesses Product, yet Order imports ShippingPolicy, and ShippingPolicy imports Order to read tier.

**Assessment:** Reduced chains at the caller yet introduced bidirectional coupling. Check which inputs each policy needs; pass subtotal and market to the policy and keep Order independent of shipping.

### Scenario L — Changing a public schema

A partner SDK publishes **order.details.lines[].product.pricing.unitPrice**. Internals switched to OrderLine and the team wants to delete the field from the API immediately.

**Assessment:** Requires migration/deprecation/versioning and contract tests. Internal refactoring does not permit breaking unconfirmed public contracts.

### Scenario M — Confusing snapshot data with live data

An invoice reconstructs **currentProduct.price** from the catalog instead of the sold price.

**Assessment:** Moving the method to Product can worsen the bug because the owner of current price is not the owner of locked price. Put transaction price in OrderLineSnapshot and test history.

### Scenario N — Tests coupled to internal getters

A unit test mocks **order.getDetails().getLines()[0].getProduct().getPricing()...** to verify fees.

**Assessment:** The test depends on representation. Testing domain behavior via **subtotalVnd** and policy via simple inputs is more resilient; for mappers/schemas, keep appropriate contract tests.

## 19. Self-Check Exercises

### Exercise 1 — Looking at the chain is not enough

~~~typescript
const city = dto.customer.deliveryAddress.city;
~~~

**Question:** Must processing be turned into **dto.getCity()**?

**Hint:** No. If this is a public DTO/schema, consumers are permitted to read fields. Check whether representation is volatile internals and whether domain logic is misplaced.

### Exercise 2 — Who owns the multiplication?

Checkout computes **line.product.pricing.unitPrice.amountVnd × line.quantity** for each line.

**Question:** Where should the calculation live if the line owns locked price and quantity?

**Hint:** **OrderLine.lineTotalVnd()** or an OrderLine module function is a good candidate. The product catalog does not necessarily own order quantities.

### Exercise 3 — Who owns subtotal?

After adding **OrderLine.lineTotalVnd()**, Checkout still calls **order.getLines().reduce(...)**.

**Question:** How can coupling be reduced further?

**Hint:** If Order owns the collection and order totals, **Order.subtotalVnd()** can centralize aggregation; Checkout reads only the result.

### Exercise 4 — Do not move the wrong policy

Free shipping eligibility depends on **market, mode, subtotal**. Someone proposes moving it onto Order because Checkout already gets subtotal from Order.

**Question:** What counterargument matters?

**Hint:** Does Order truly own market/mode and policy lifecycles? If it belongs to shipping, keep ShippingPolicy accepting subtotal and ShippingSelection explicitly.

### Exercise 5 — Short getter, yet dangerous

~~~typescript
const lines = order.getLines();
lines[0].quantity = 999;
~~~

**Question:** The Message Chain vanished, so is the design safe now?

**Hint:** Not yet; the getter returns a mutable reference, allowing callers to break invariants. Ownership, snapshot/read models, or guarded commands are needed.

### Exercise 6 — New dependency cycle

To avoid a chain, Order imports ShippingPolicy; ShippingPolicy imports Order and Customer.

**Question:** Risks and alternative?

**Hint:** Can create bidirectional coupling, hard to test and extend. Pass named inputs like subtotal/market/mode to the policy instead of importing entire objects.

### Exercise 7 — An oversized context

**PricingPolicy.calculate(appContext)** receives an object containing token, user, logger, DB connection, cart, and shipping config even though it only reads subtotal and market.

**Question:** Is this an explicit API?

**Hint:** It has a named input yet real dependencies are hidden. Pass a small Pricing/ShippingContext or minimal meaningful values.

### Exercise 8 — Unexpected lazy loading

In a 1,000-order report, every call to **order.subtotalVnd()** triggers a query for lines.

**Question:** Why can we not conclude the refactoring succeeded from code alone?

**Hint:** Possible N+1. Measure query counts/latency and pick appropriate eager loading, batching, or read projections.

### Exercise 9 — Live price or historical price?

An order sold at 100,000; the catalog is now 120,000. After refactoring, OrderLine calls **Product.currentPrice()**.

**Question:** What went wrong?

**Hint:** Data source shifted to live data. Order snapshots must keep locked prices per contract; test that catalog changes do not alter invoices.

### Exercise 10 — Silent fallback

The old chain **customer.address?.countryCode** returned undefined when address was missing; the new **getCountryCode()** returns **"VN"**.

**Question:** Is this a behavior-preserving refactoring?

**Hint:** Not if the fallback was unrequested. Verify missing-address handling and error/notification policies.

### Exercise 11 — Forwarding-only classes

Three new classes appear so consumers call **getUnitPriceAmountVnd()**, yet they still multiply quantity, round, and sum totals in many places.

**Question:** Why was the root cause not solved?

**Hint:** Only Hide Delegate was applied without moving decisions to the owner. Identify where calculations belong and avoid Middle Man layers.

### Exercise 12 — Changing representation

**unitPrice.amountVnd** changes to **priceAtPurchase.valueVnd**. Before refactoring, seven callers needed edits; afterward, only the OrderLine mapper changed.

**Question:** What is this evidence of? What else must be checked?

**Hint:** Reduced representation coupling. Still verify currency, snapshots, public APIs, persistence, and performance if data fetching changed.

### Exercise 13 — Public API

A partner SDK publishes the **order.details.lines** structure for partner plugins. New internal code uses **Order.subtotalVnd()**.

**Question:** Can the old JSON field be removed immediately?

**Hint:** Not while supported contracts exist. Check external-repo consumers, deprecation/versioning, and migration.

### Exercise 14 — Accessing data inside an adapter

An adapter reads **paymentResponse.data.transaction.status.code** to convert to **VerifiedPayment**.

**Question:** Is this automatically a Message Chains smell?

**Hint:** This may be the right responsibility at the provider boundary; adapters are allowed to know external schemas. It becomes a smell if controllers/Order everywhere also know SDK structure.

### Exercise 15 — A problem needing two data sources

Calculating insurance premiums needs user age, product type, risk level, and history from an external system.

**Question:** Should all logic move into Person because the access chain starts at Person?

**Hint:** Not necessarily. A domain policy/use case receiving validated inputs may fit better. Owning one field does not automatically make an object the owner of the entire decision.

### Exercise 16 — Verifying instead of counting dots

A code review finds 14 deep access chains: 10 belong to public DTOs, 2 belong to an AST, and 2 sit in domain services computing business rules from other objects.

**Question:** Which part should be prioritized for investigation?

**Hint:** The two chains in domain services deserve priority if they cause duplicated policies, broken invariants, or Shotgun Surgery. Do not refactor all 14 merely by dot count.

## 20. Diagnostic and Decision Note Template in Code Review

| Item | Evidence to record |
| --- | --- |
| **Callers and current chain** | Which functions access which objects/fields/getters? |
| **Result actually needed** | A value, a decision, a read projection, or a state-changing action? |
| **Data classification** | Internal representation, DTO, ORM, SDK, AST, or schema-governed public API? |
| **Misplaced processing** | Which calculation, invariant, or state update is the caller doing for the owner? |
| **Proposed owner** | OrderLine, Order, policy, adapter, query projection, or module function? Why? |
| **Inputs actually needed** | Info from one object or multiple domains? Should a small parameter object be used? |
| **Callers and contracts** | Imports, DI, plugins, public exports, generated code, ORM, and external-repo consumers? |
| **Counterevidence** | Stable DTO/schema, tree algorithm, dedicated adapter, or already reasonable scope? |
| **Minimal solution** | Move Method, Hide Delegate, Extract Function, Encapsulate Collection, read model, or keep? |
| **Post-move risks** | God Object, Middle Man, cycles, global state, lazy load/N+1, stale snapshots? |
| **Behavior protection** | Tests for expected totals, error order, null/defaults, currency, side effects, data history. |
| **Migration** | Which callers move, which shims stay, when to remove, which version/schema updates? |
| **Success criteria** | Fewer consumers knowing internals, rules on right owners, representation changes stay contained. |

## Key Takeaways

- **Message Chains is a coupling signal, not a verdict based on dots.** Chains on public DTOs or ASTs may be the exact data contract needed.
- **Moving a piece of processing to the rightful owner** is often more valuable than adding getters just to shorten chains. OrderLine can compute line totals; Order aggregates; ShippingPolicy decides fees by context.
- **Do not move all business logic onto the object at the end of the chain.** When decisions span multiple domains, use policies/use cases with explicit inputs and keep I/O at proper boundaries.
- **Hide representation, not important dependencies.** Avoid getters returning mutable collections, service locators, giant contexts, or forwarding-only Middle Man chains.
- **Preserve contracts for nulls, errors, ordering, locked prices, and public data.** Move Method does not automatically preserve validation, snapshots, persistence, or API compatibility.
- **Test across levels of responsibility:** line calculation, order totals, policy, preview, and integration when needed; include expected results independent of old code.
- **Measure both change cost and performance.** A shorter API causing N+1 queries or broken transactions is not a successful refactoring.
- **Never apply refactorings mechanically.** Choose techniques based on real responsibilities, tests, callers, and confirmed maintenance risks.

When encountering a chain **a.b.c.d**, do not immediately ask “how do I reduce this to one dot?” Ask: **“What result or behavior does the caller genuinely need?”, “Whose information and invariants does that processing rely on?”, and “If the owner changes representation, which consumers should not have to change?”** Answering those three questions with context and tests moves the right processing to where the needed information is owned, rather than merely hiding a long chain behind a new intermediate layer.

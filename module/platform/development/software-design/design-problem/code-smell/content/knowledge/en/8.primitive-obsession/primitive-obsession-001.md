# Recognizing Primitive Obsession

**Primitive Obsession** is a *code smell* that occurs when code overuses basic data types such as `string`, `number`, `boolean`, or raw structures to represent domain concepts **that already have their own meaning, rules, and behavior**. In such cases, software ends up relying on convention to remember whether a `number` represents money in dong or cents, whether a `string` is a currency code or a customer ID, or whether a group of three parameters must always travel together.

The problem does not lie in `string` or `number` themselves. They are normal, necessary tools. The smell appears when **callers must remember or repeat business knowledge** that the data type cannot express or protect. Common risks include passing the wrong value of the same type, creating meaningless states, inconsistent data validation, and having to edit many places when a rule changes.

This lesson belongs to the **Primitive Obsession** chapter in the Code Smell module. It is one of the signs to recognize alongside Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery in order to improve responsibilities and maintainability. You need to evaluate based on context, actual bugs, data usage, and tests; **do not mechanically turn every primitive into a class**.

After this lesson, you will be able to explain the signs of Primitive Obsession, distinguish it from reasonable use of basic types, identify data lacking semantics, try a refactoring approach, and verify whether the new structure makes the system clearer, safer, and easier to maintain.

## 1. Primitives Do Not Express Enough Domain Meaning

Consider the signature:

```ts
function calculateTotal(
  subtotal: number,
  discount: number,
  shipping: number,
  currency: string
): number;
```

Reading this signature alone, a caller does not know:

- Are the three numbers in the major unit or minor unit of currency (VND in dong, USD in cents)?
- Can they be negative, floating-point, `NaN`, or outside the safe integer range?
- Which currency does the return value belong to? Is the caller allowed to add the result to a value in another currency?
- Can `discount` exceed `subtotal`? Who enforces this condition?
- Does `currency` accept any string or only a set of supported codes?

If the answers exist only in comments, documentation, or `if` statements repeated across many callers, the data types convey too little about the business contract. A developer could accidentally call `calculateTotal(subtotal, shipping, discount, currency)`: the program still compiles because both parameters are `number`, yet their meanings are swapped.

Compare several types with the meanings they may be hiding:

| Simple representation | Meaning to verify | Sign worth investigating |
| --- | --- | --- |
| `amount: number` | Money, reward points, weight, or percentage? | Having to remember units and limits in many places |
| `currency: string` | Allowed currency codes | Checking the code set in every service; passing an invalid one still compiles |
| `status: string` | Status with valid values and valid transitions | Many magic strings, scattered transition conditions |
| `email: string` | Normalized/verified email address? | The same validation rule repeated across many callers |
| `start: number`, `end: number` | Time range with condition `start <= end` | Every function checks it, and the order is easy to swap |
| `customerId: string`, `orderId: string` | Two identifiers from different domains | Easy to mistakenly swap two strings of the same type |
| `enabled: boolean` | Business choice or multiple modes? | `submit(order, true, false)` is hard to read at the call site |

**Not every row in the table requires creating a class.** For example, `status` with a few fixed states can use a union type; a `start`/`end` pair that appears in only one simple calculation can stay as is. Encapsulation is only useful when it reduces misunderstanding, places rules in their rightful owner, or creates a genuine validation boundary.

## 2. Recognizing Signs from Code and Change History

A piece of code can exhibit multiple signs at once. Primitive Obsession is often easy to spot through the following patterns:

1. **Parade of same-type parameters:** a string of `string`/`number` parameters passing through multiple layers, while each value carries a different meaning. Swapping positions still passes type checking.
2. **Data groups that always travel together:** `amount` and `currency`, or `startAt` and `endAt`, passed together across many functions without an owner protecting their consistency. This can also be *Data Clumps*.
3. **Repeated validation:** multiple places independently check `amount >= 0`, valid currency, or `startAt <= endAt`. This can simultaneously be *Duplicate Code*.
4. **Magic values:** values such as `"PENDING"`, `"PAID"`, `0`, `1`, or arbitrary strings representing states/modes without clear names and contracts.
5. **Behavior following the primitive:** whenever money is processed, callers must convert units, round, check currency, and add/subtract. Logic tied to the same concept ends up scattered across many places.
6. **Comments just to decode parameters:** "`x` is in cents", "`t` is UTC milliseconds". A unit-suffixed name or meaningful type helps more than a comment that easily becomes stale.
7. **Bugs appearing at integration boundaries:** API A sends milliseconds, API B expects seconds; two identifiers are both strings; a measurement value lacks a unit so invalid data slips through.

Distinguish **observation** from **conclusion**:

| What is observed | Hypothesis to verify | Useful evidence |
| --- | --- | --- |
| Three `number` parameters are often passed together | Values risk being swapped or having wrong units | Call sites, bug reports, real data examples |
| Same money-checking logic appears in multiple modules | Rules are duplicated and may diverge | Search for condition variants, existing tests |
| Many `if (status === "...")` statements | Scattered state rules | State transition contract, change history |
| APIs use the name `amount` but with different units | Prone to conversion/serialization bugs | Schemas, integration docs, boundary tests |
| Changing a currency rule requires editing many places | Possible Shotgun Surgery | Diffs across policy changes |

You cannot diagnose this solely by counting primitives in a class. The same `number` may be a natural choice for coordinates, indices, or pure loops; a small application might not need a complex value object system. The key question is: **is business meaning being hidden to the point that it increases risk or change cost?**

## 3. Before Refactoring Example: Money Separated from Its Unit

Suppose a checkout service calculates the payable amount from three components: item subtotal, discount amount, and shipping fee. For simplicity, the example supports only `VND` and `USD`, where:

- Every amount is represented as an **integer in the minor currency unit**: VND in dong, USD in cents.
- Amounts must be non-negative and JavaScript safe integers.
- Discount must not exceed subtotal.
- Total payable equals `subtotal - discount + shipping` and must remain within the safe integer range.
- There is no currency conversion; all three amounts in a quote must be in the same currency.

This is the **contract of the example**, not a replacement for real-world currency/payment rules, where Decimal, BigInt, tax handling, exchange rates, and rounding policies may be required.

The initial version uses primitives throughout:

```ts
type RawCheckoutQuote = {
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
  currency: string;
};

function calculatePayableMinorBefore(
  quote: RawCheckoutQuote
): number {
  if (quote.currency !== "VND" && quote.currency !== "USD") {
    throw new Error("UNSUPPORTED_CURRENCY");
  }

  for (const amount of [
    quote.subtotalMinor,
    quote.discountMinor,
    quote.shippingMinor,
  ]) {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_AMOUNT");
    }
  }
  if (quote.discountMinor > quote.subtotalMinor) {
    throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
  }

  const payableMinor =
    quote.subtotalMinor - quote.discountMinor + quote.shippingMinor;
  if (!Number.isSafeInteger(payableMinor)) {
    throw new Error("AMOUNT_OVERFLOW");
  }
  return payableMinor;
}

const total = calculatePayableMinorBefore({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
  currency: "VND",
});
// total === 390_000; the return type is just number.
```

In this isolated example, the names `subtotalMinor`, `discountMinor`, and `shippingMinor` already supply part of the semantics. The code also performs validation, so we cannot declare it wrong. The smell becomes clearer when **many other places** also have to remember the "Minor" and currency conventions and duplicate similar checks for refunds, vouchers, or billing.

The `number` type cannot distinguish `1_000` VND from `1_000` USD cents. Passing a missing or wrong `currency` can produce an arithmetically valid amount that is wrong in the domain. Furthermore, the `total` result carries no unit information; if a caller plugs it into a payment request that defaults to USD, the contract has been misunderstood.

The goal of the refactoring examined next is to **keep the unit and invariants alongside the monetary amount**, so operations have a clear API and validation is not scattered. You do not need to create `Money` just because you see two `number` values being added.

## 4. After Refactoring: Putting Money and Shared Rules into a Value Object

One approach is to apply **Replace Primitive with Object**, creating a *value object* that carries both the amount and currency together, validates input at creation time, and protects operations. Because the example only allows non-negative amounts, we name the class `NonNegativeMoney` rather than claiming that *every* monetary value in the system must be non-negative.

```ts
type Currency = "VND" | "USD";

class NonNegativeMoney {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    // Prevent field mutation at runtime via plain JavaScript or type casts.
    Object.freeze(this);
  }

  static fromMinorUnits(
    minorUnits: number,
    currency: string
  ): NonNegativeMoney {
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    if (!Number.isSafeInteger(minorUnits) || minorUnits < 0) {
      throw new Error("INVALID_AMOUNT");
    }
    return new NonNegativeMoney(minorUnits, currency);
  }

  add(other: NonNegativeMoney): NonNegativeMoney {
    this.requireSameCurrency(other);
    const sum = this.minorUnits + other.minorUnits;
    if (!Number.isSafeInteger(sum)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    return NonNegativeMoney.fromMinorUnits(sum, this.currency);
  }

  subtract(other: NonNegativeMoney): NonNegativeMoney {
    this.requireSameCurrency(other);
    if (other.minorUnits > this.minorUnits) {
      throw new Error("NEGATIVE_RESULT");
    }
    return NonNegativeMoney.fromMinorUnits(
      this.minorUnits - other.minorUnits,
      this.currency
    );
  }

  private requireSameCurrency(other: NonNegativeMoney): void {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
  }
}
```

The difference lies in **encapsulated semantics**:

- `minorUnits` and `currency` reside in the same value; passing a monetary amount does not require passing a number and a unit string separately.
- The factory rejects negative numbers, non-integers, `NaN`, `Infinity`, and unsupported currencies.
- `add` and `subtract` will not add or subtract values of different currencies and will not produce negative numbers or values outside the safe integer range.
- The result of an operation is another `NonNegativeMoney`; operations do not mutate source objects.
- TypeScript marks properties `readonly`; `Object.freeze(this)` adds runtime protection for the two primitive fields, though it does not make arbitrary nested structures immutable.

A value object handles **rules of the monetary amount itself**; conditions tied to checkout policy remain in the business orchestration layer:

```ts
type CheckoutQuote = {
  subtotal: NonNegativeMoney;
  discount: NonNegativeMoney;
  shipping: NonNegativeMoney;
};

function calculatePayableAfter(
  quote: CheckoutQuote
): NonNegativeMoney {
  // A quote must use the same currency for all line items.
  if (
    quote.subtotal.currency !== quote.discount.currency ||
    quote.subtotal.currency !== quote.shipping.currency
  ) {
    throw new Error("CURRENCY_MISMATCH");
  }

  // This is a checkout policy, not a rule for all Money values.
  if (quote.discount.minorUnits > quote.subtotal.minorUnits) {
    throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
  }

  return quote.subtotal.subtract(quote.discount).add(quote.shipping);
}

const quote: CheckoutQuote = {
  subtotal: NonNegativeMoney.fromMinorUnits(400_000, "VND"),
  discount: NonNegativeMoney.fromMinorUnits(40_000, "VND"),
  shipping: NonNegativeMoney.fromMinorUnits(30_000, "VND"),
};

const payable = calculatePayableAfter(quote);
console.log(payable.minorUnits); // 390000
console.log(payable.currency);   // "VND"
```

A rule can sit in two different places depending on need, but you should **avoid having both places own it**. `NonNegativeMoney.subtract` guards against negative results in every money subtraction of this kind. `calculatePayableAfter` knows about the "discount exceeds subtotal" error and uses an error message appropriate for the checkout use case. If the code grows to include many discount policies, a `DiscountPolicy` may be appropriate; only add one when there is a clear enough reason to change.

### Integrating Legacy Data Through a Conversion Boundary

APIs, JSON, or databases may still store integer fields and currency as before. You do not need to change the entire schema immediately to take advantage of value objects internally:

```ts
function parseCheckoutQuote(
  raw: RawCheckoutQuote
): CheckoutQuote {
  return {
    subtotal: NonNegativeMoney.fromMinorUnits(
      raw.subtotalMinor, raw.currency
    ),
    discount: NonNegativeMoney.fromMinorUnits(
      raw.discountMinor, raw.currency
    ),
    shipping: NonNegativeMoney.fromMinorUnits(
      raw.shippingMinor, raw.currency
    ),
  };
}

function calculatePayableMinorFromRaw(
  raw: RawCheckoutQuote
): number {
  return calculatePayableAfter(parseCheckoutQuote(raw)).minorUnits;
}
```

Thanks to the adapter, legacy callers can still receive a `number` in **minor units** as before, while internal logic uses `NonNegativeMoney`. When a result needs to be returned with its unit over an API, an explicit contract decision is required; arbitrarily changing a JSON field type from a number to an object during a refactoring can break clients.

The following snippet shows a mistake that was previously hard to spot with primitives:

```ts
const inVnd = NonNegativeMoney.fromMinorUnits(1_000, "VND");
const inUsd = NonNegativeMoney.fromMinorUnits(1_000, "USD");

// Previously, 1000 + 1000 was still a valid number addition.
// After refactoring, adding different currencies is rejected:
// inVnd.add(inUsd) -> throws CURRENCY_MISMATCH
```

This is a new safeguard against data combinations that **could not be represented accurately in the RawCheckoutQuote input**, since the old input only had a single shared currency field. For valid inputs under the old contract, we must still cross-check to ensure formulas, errors, and outputs remain unchanged.

## 5. Choosing the Right Refactoring for Each Symptom

`NonNegativeMoney` should not be applied to every situation. The following techniques solve different problems:

| Actual problem | Technique that may fit | Note |
| --- | --- | --- |
| `number` with its own unit, operations, and invariants | **Replace Primitive with Object** / value object | Negative values, rounding, currency, and overflow must match domain rules |
| 3–5 parameters often travel together and are easy to swap | **Introduce Parameter Object** | Check whether the data group shares common responsibility and behavior |
| A conditional block repeated around a primitive | **Extract Function** or move behavior into a value object | Do not force a use-case policy into a general value type unreasonably |
| `status: string` only used within a fixed set of states | **Union type** / enum / value-restricted type | If complex state transitions exist, an owner must guard the lifecycle |
| `CustomerId` and `OrderId` are both `string` | **Branded/nominal type** or ID value object | Type branding usually protects only at compile time; runtime input validation is still required |
| `sendEmail(user, true)` is hard to understand | **Named parameter/options object** or clearly named method | Not necessary to create a class for a single boolean |
| Integer is just an internal loop counter | Keep `number` | Creating a `LoopCounter` class usually adds no value |

A **value object** is an object identified by its *value* and can encapsulate rules; an **entity** has its own *identity* and lifecycle. `Money` is typically passed around as a value; `CustomerAccount` is typically an entity. Do not turn monetary values into entities with IDs, repositories, and CRUD just to avoid primitives.

### Another Example: Status Using Magic Strings

```ts
function canShip(status: string): boolean {
  return status === "PAID" || status === "PACKED";
}
```

This signature accepts any string, even though the domain may only use a few states. A lightweight step is to narrow the type:

```ts
type OrderStatus = "PENDING" | "PAID" | "PACKED" | "CANCELLED";

function canShip(status: OrderStatus): boolean {
  return status === "PAID" || status === "PACKED";
}
```

A union type catches certain bugs at compile time and enables tooling autocomplete. It **does not validate untrusted JSON at runtime**; APIs still need parsing and validation. If actual rules also cover valid state transitions, the order-managing object or a state policy itself must protect transitions; a union type alone is not enough.

## 6. Verifying Before and After with Characterization Tests

A change is called a **refactoring** when it preserves observable behavior within the contract being protected. Moving from primitives to value objects can change internal signatures or add checks; therefore, clearly distinguish what merely reorganizes code from what introduces a new rule.

In the checkout example, we keep the function that takes `RawCheckoutQuote` and returns a minor-unit integer via an adapter. The same suite of test cases should run against both `calculatePayableMinorBefore` and `calculatePayableMinorFromRaw`.

The following Vitest example illustrates testing both success and error paths:

```ts
import { describe, expect, it } from "vitest";

describe("checkout quote before and after refactoring", () => {
  const successfulCases: Array<{
    name: string;
    quote: RawCheckoutQuote;
    expectedMinor: number;
  }> = [
    {
      name: "VND purchase with discount and shipping fee",
      quote: {
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
        currency: "VND",
      },
      expectedMinor: 390_000,
    },
    {
      name: "USD order in cents, no discount",
      quote: {
        subtotalMinor: 1_250,
        discountMinor: 0,
        shippingMinor: 250,
        currency: "USD",
      },
      expectedMinor: 1_500,
    },
    {
      name: "full item discount, shipping fee still charged",
      quote: {
        subtotalMinor: 50_000,
        discountMinor: 50_000,
        shippingMinor: 15_000,
        currency: "VND",
      },
      expectedMinor: 15_000,
    },
    {
      name: "zero total is also valid",
      quote: {
        subtotalMinor: 0,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedMinor: 0,
    },
  ];

  for (const { name, quote, expectedMinor } of successfulCases) {
    it(name, () => {
      expect(calculatePayableMinorBefore(quote)).toBe(expectedMinor);
      expect(calculatePayableMinorFromRaw(quote)).toBe(expectedMinor);
    });
  }

  const rejectedCases: Array<{
    name: string;
    quote: RawCheckoutQuote;
    expectedError: string;
  }> = [
    {
      name: "unsupported currency",
      quote: {
        subtotalMinor: 10,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "EUR",
      },
      expectedError: "UNSUPPORTED_CURRENCY",
    },
    {
      name: "negative amount",
      quote: {
        subtotalMinor: -1,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedError: "INVALID_AMOUNT",
    },
    {
      name: "non-integer amount",
      quote: {
        subtotalMinor: 10.5,
        discountMinor: 0,
        shippingMinor: 0,
        currency: "USD",
      },
      expectedError: "INVALID_AMOUNT",
    },
    {
      name: "discount exceeds subtotal",
      quote: {
        subtotalMinor: 100,
        discountMinor: 101,
        shippingMinor: 0,
        currency: "VND",
      },
      expectedError: "DISCOUNT_EXCEEDS_SUBTOTAL",
    },
    {
      name: "payable amount overflow",
      quote: {
        subtotalMinor: Number.MAX_SAFE_INTEGER,
        discountMinor: 0,
        shippingMinor: 1,
        currency: "VND",
      },
      expectedError: "AMOUNT_OVERFLOW",
    },
  ];

  for (const { name, quote, expectedError } of rejectedCases) {
    it(name, () => {
      expect(() => calculatePayableMinorBefore(quote))
        .toThrow(expectedError);
      expect(() => calculatePayableMinorFromRaw(quote))
        .toThrow(expectedError);
    });
  }

  it("value object must not mix currencies when adding", () => {
    const vnd = NonNegativeMoney.fromMinorUnits(1_000, "VND");
    const usd = NonNegativeMoney.fromMinorUnits(1_000, "USD");
    expect(() => vnd.add(usd)).toThrow("CURRENCY_MISMATCH");
    expect(vnd.minorUnits).toBe(1_000);
    expect(vnd.currency).toBe("VND");
  });

  it("does not mutate created values after operations", () => {
    const a = NonNegativeMoney.fromMinorUnits(100, "USD");
    const b = NonNegativeMoney.fromMinorUnits(20, "USD");
    const result = a.subtract(b);
    expect(result.minorUnits).toBe(80);
    expect(a.minorUnits).toBe(100);
    expect(b.minorUnits).toBe(20);
  });
});
```

These test cases are useful because they state **explicit quantitative behavior**, rather than merely comparing two versions against each other and assuming matching outputs are automatically right. Testing error paths as well helps catch cases where refactoring accidentally alters validation order or public error types.

For a real system, you may need to add anomalous inputs such as `NaN`, `Infinity`, overflow values, negative numbers, and unsupported currencies; and test serialization/deserialization boundaries, historical data, and sending amounts to the payment gateway. The tests above **do not prove equivalence across all states or integrated systems**—they only protect the selected scenarios. You do not need to run them as part of reading this documentation; the code is provided so learners understand the verification workflow.

### Behavior Changes Must Be Separated into Distinct Requirements

Suppose the old version allowed negative numbers to represent refunds, or floored `10.5` down to `10` before sending payment. Directly using `NonNegativeMoney` from the new example would **reject** those values. That is a behavior change, even if the class name and code look "cleaner."

Similarly, if a new standard requires every item in a quote to carry its own currency and previously ignored mismatches when adding, switching to `CURRENCY_MISMATCH` checks is a new rule that must be agreed upon. Never silently treat additional conditions as safe refactoring.

When existing logic contradicts expectations, capture the old behavior with tests, verify requirements, and separate **bug fixes or rule changes** from structural changes. This allows the consequences of each step to be evaluated independently.

## 7. Choosing Boundaries: Values, Entities, and Orchestration Layers

Another mistake is moving every check related to a primitive into a single class. Placing rules on the wrong side of a boundary can create a **new Large Class** or introduce **Feature Envy** between classes.

| Rule | Suitable place to consider | Reason |
| --- | --- | --- |
| Monetary amount within valid range, with unit; add/subtract same currency | `NonNegativeMoney` (value object) | Belongs to the monetary value itself |
| Discount does not exceed item subtotal | Checkout pricing/application policy | Depends on the relationship among items in a transaction |
| Whether a customer may use a voucher | Domain policy/service | May require customer state, expiration, and campaign rules |
| Whether a customer ID can access another account | Authorization boundary | Depends on caller and permissions, not the shape of `CustomerId` |
| Whether a JSON payload has required fields of the right type | Input parser/validator | External data does not automatically have TypeScript types at runtime |
| Whether balance updates across requests remain consistent | Transaction/database/application service | A value object alone does not resolve write contention |

Suggested data flow:

```text
HTTP / message / database record
        │
        ▼
Parse & validate input shape
        │
        ▼
Create value objects from raw primitives
        │
        ▼
Domain / application policy
  ├─ combine meaningful values
  └─ apply use-case rules
        │
        ▼
Serialize output / persist / send to provider
```

Primitives still appear at **system boundaries**: JSON, SQL, network protocols, and many SDKs commonly exchange numbers or strings. The goal of refactoring is to place conversion at controllable points, not to eliminate primitives completely from the codebase.

For monetary values, choosing minor units also has limits: JavaScript's `number` only represents integers accurately within the safe integer range. If the business deals with very large totals or complex decimal rounding rules, a more suitable numeric representation must be chosen. A value object class **cannot fix** the limits of the underlying numeric representation.

## 8. When Should You Not Refactor Yet?

**The biggest warning when learning Primitive Obsession is creating too many types simply because they sound "object-oriented."** Consider the following cases:

- **Short-lived and obvious data:** `const count = items.length` or `for (let index = 0; ... )` has a narrow scope and no special domain invariants.
- **Data-transfer-only DTOs:** an API response with `priceMinor` and `currency` may need primitives to preserve the JSON contract. It can be converted into a value object after internal parsing, without exposing the class over the network.
- **Logic appearing in only one place:** if a small group of fields is read in one clear function and rarely changes, creating a new class can force readers to jump files for no benefit.
- **Real performance requirements:** in loops processing very large volumes of data, allocating many objects can create measurable overhead. You can keep array/primitive representations inside specialized computation paths and validate boundaries with a meaningful API.
- **Rules are not yet clear enough:** if it is unverified whether balances can go negative, whether a time range includes its end timestamp, or whether an identifier is case-sensitive, a value object with wrong invariants will bundle and amplify misunderstandings.
- **New type only renames without protecting anything:** `class CustomerName { value: string }` with arbitrary setters may offer no more benefit than a type alias or branded type.

Avoid both extremes: leaving all meaning hidden in primitives, and adding a class for every string. The right level of abstraction is one that makes **intent clearer at call sites** and gives **changing rules a single responsible home**.

## 9. Investigation Process and Refactoring Priorities

You can use the following sequence during code reviews or bug investigations:

1. **Identify domain concepts.** Which `string`/`number` values have specific names, units, bounds, or behavior? Ask domain owners about ambiguous conditions.
2. **Locate usage sites.** How many callers create, validate, add/subtract, convert units, serialize, or persist the value? Do any places handle it differently?
3. **Identify bugs and maintenance costs.** Look for unit-mismatch bugs, swapped parameters, policy changes requiring edits across many files, or tests repeating the same invariant. Do not rely solely on `number` counts.
4. **Document the current contract with examples and tests.** Confirm valid/invalid inputs, boundary values, error types, and API behavior. Pay special attention to historical data and callers outside the module.
5. **Choose the minimal sufficient technique.** Rename with units, use a union type, parameter object, branded type, or value object. Create an object when there is concrete benefit for invariants/behavior, not by default.
6. **Migrate at stable boundaries.** Parse from primitives once, operate with meaningful types in the domain, serialize on the way out. Avoid changing public APIs, schemas, and event contracts all at once.
7. **Cross-check behavior and remove replaced duplication.** Compare before/after tests, verify callers, errors, currency boundaries, and conversion methods. Avoid maintaining two sources of rules.
8. **Re-evaluate after the change.** Can callers still pass the wrong value? When a rule changes, how many places need edits? Are tests simpler and rules easier to locate?

If a project uses money in many places, you can refactor **one data flow** first to observe the impact, rather than changing the entire codebase in one large diff. Keep a time-bounded adapter when compatibility is needed, and remove old paths once all callers have migrated to avoid duplicated checks.

### Using Metrics as Signals, Not Verdicts

| Measurable signal | What it can help uncover | What it cannot prove |
| --- | --- | --- |
| Repetition count of currency or amount checks | Scattered logic | Every duplicate has the same domain meaning |
| Number of same-type parameters in public methods | Risk of swapping arguments | All of them belong in a single class |
| Frequency of multi-module edits when money policies change | Coupling or Shotgun Surgery | Root cause is definitely primitives |
| Bug reports about wrong units/parameters | Real evidence of risk | A single value object will eliminate all bugs |
| Ability to write unit tests without I/O | Rules can be isolated | Every domain needs dedicated entities or classes |

Even a 5-line function can suffer from Primitive Obsession if mixing up units causes severe consequences; a 500-line class might have nothing to do with this issue. Metrics assist investigation in context—they are not an automatic formula for declaring a code smell.

## 10. Practice Scenarios

**Scenario A — Swapping two identifiers.** A controller calls `cancelOrder(customerId, orderId)`, both `string`. Logs show an incident where arguments were swapped because both were named `id`. What changes would you consider?

Hint: use clearer parameter names; use branded types `CustomerId`/`OrderId` or identifier value objects if they carry multiple rules or are passed widely. Validate IDs from JSON at runtime because TypeScript branding does not validate strings automatically.

**Scenario B — Mixing time units.** A provider returns `expiresAtSeconds`, while the system uses `nowMs`. The code compares them directly and bugs occur only for certain events. Should you create a `Time` class immediately?

Hint: first confirm units and boundary conversions, use clear naming, and add concrete value tests. If the system repeatedly converts seconds/milliseconds across many places, unit-aware types or a clear time API can reduce mistakes. There is not yet enough evidence to mandate adding a class.

**Scenario C — Negative monetary amounts.** The system uses negative values to book refunds. A teammate proposes replacing every `amount: number` with `NonNegativeMoney` from this lesson. What would go wrong?

Hint: negative values carry valid meaning in the ledger; applying a non-negative invariant system-wide could block business workflows. You must classify value domains and decide between signed `Money` or suitable `Debit`/`Credit` types before refactoring.

**Scenario D — Order status.** Many modules check `status === "PAID"`, `status === "PENDING"`, and allow free-form updates. Is switching to a union type enough?

Hint: a union constrains values at compile time, while rules like `PENDING → PAID`, forbidding `CANCELLED → PAID`, and persistence synchronization must be enforced in the entity/application service and database where appropriate.

**Scenario E — Oversized class after refactoring.** You group email, phone number, currency, status, money, reward points, and dates into a `DomainPrimitiveUtils` class. Why might this be a step backward?

Hint: there is no single cohesive business responsibility. Whenever any group of rules changes, every team edits the same class; this recreates a Large Class and increases coupling. Separate by actual concepts and invariants, not by the generic label "primitive."

**Scenario F — Untrusted input.** A JSON request sends `amountMinor: "200"` (a string), yet code uses a TypeScript type cast to call `NonNegativeMoney.fromMinorUnits`. Are `readonly` or a private constructor safe enough?

Hint: no. Runtime parsing and validation are required. The example's factory uses `Number.isSafeInteger`, so it will reject a string when actually invoked; other boundaries also need appropriate type-checked validation. Never use type assertions to bypass validation.

## 11. Checklist When Reading Code with Many Primitives

- Can you **clearly state the meaning and unit** of every `string`, `number`, and `boolean` at the call site?
- Are there types with the same representation but **different value domains** that could be swapped by mistake?
- Do values **travel together** and need to maintain a shared invariant?
- Are validation, unit conversion, rounding, or operations repeated across multiple callers?
- Does a rule change force edits across multiple modules or cause real bugs?
- Would a value object or constrained type keep data valid from creation to use?
- Do APIs, storage, and external providers need adapters when changing internal types?
- Do tests already protect existing behavior, boundary values, and error paths?
- Does the new abstraction have the right responsibility and just enough complexity?

**Key takeaway:** Primitive Obsession is a sign that **business meaning is living outside the data types**, forcing the program to rely on conventions, comments, and scattered checks. Start with evidence of confusion or maintenance pain; then choose clearer names, constrained types, parameter objects, or value objects as needed. A good refactoring does not need to eliminate every primitive: it helps readers understand the data, protects rules in the right place, and preserves verified behavior.

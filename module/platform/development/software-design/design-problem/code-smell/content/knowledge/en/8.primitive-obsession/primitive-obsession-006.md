# Encapsulating Values with Validity Rules in Meaningful Types

In many systems, prices, discount rates, identifiers, time ranges, or order statuses are represented with primitive types such as `number`, `string`, and `boolean`. That is not automatically wrong. The problem emerges when **concepts with their own business rules are treated as meaningless values**, forcing every site to remember units, valid ranges, and how to combine them. This is the smell commonly known as **Primitive Obsession**.

This lesson belongs to the **Primitive Obsession** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. In this module, learners recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with context, tests, and metrics, and select suitable refactorings. This lesson's topic is one way to address Primitive Obsession: **encapsulating values together with validity rules in meaningful types** so callers work with domain concepts rather than repeatedly checking loose numbers and strings.

## 1. When Does Using Primitives Become a Design Problem?

Consider an illustrative function calculating an amount after discount:

~~~ts
function payable(
  price: number,
  quantity: number,
  discount: number,
  currency: string
): number {
  return Math.round(price * quantity * (1 - discount));
}

const total = payable(1_499, 2, 0.15, "USD");
~~~

Looking at the signature, we do not yet know:

- Is `price` in **USD**, **cents**, or another unit?
- Does `discount` use a decimal `0.15`, a percentage `15`, or basis points `1500`?
- Can `quantity` be 0, negative, or fractional?
- Under which rule and at which step is the result rounded?
- Is `currency` for display only, or must it be checked when adding two amounts?

The function can still be called with `payable(1499, -2, 15, "USDD")`; TypeScript sees only primitives matching the signature. Input values can be **semantically** wrong despite matching the **technical type**.

In large systems, these checks often repeat in many places:

~~~ts
// In the checkout screen.
if (priceCents < 0) throw new Error("invalid price");

// In the payment service.
if (amount < 0 || !Number.isInteger(amount)) {
  throw new Error("invalid amount");
}

// In the invoicing flow.
if (currency === "USD") {
  // ... rounds and formats in its own way
}
~~~

These checks look similar yet easily diverge on rules: one place allows `0`, another does not; one requires integers, another forgets; one rounds per line, another rounds on the total. That is why Primitive Obsession can drag along **Duplicate Code**, **Long Parameter List**, and widespread edits (**Shotgun Surgery**).

Primitive Obsession is not defined by a fixed threshold like "more than three `number` parameters." It is a **hypothesis about missing a domain model capable of protecting invariants**.

## 2. Core Concept: Values Traveling with Invariants

An **invariant** is a condition that must hold for every valid instance within a defined context. For example:

| Concept | Values to store | Invariant or rule |
| --- | --- | --- |
| **Non-negative monetary amount** | Minor units and currency | Non-negative; addition must share currency; rounding rules must not be bypassed |
| **Discount rate** | Basis points or specified representation | Within 0 to 100%; input must have an explicit unit |
| **Item quantity** | Integer | In the example, quantity must be a non-negative integer |
| **Time range** | Start and end timestamps | Both timestamps valid; start not after end |
| **Order identifier** | Convention-issued string | Matches format; not confused with customer identifier |
| **Email address** | Contact string | Validated at boundary; normalized per system policy |

Putting this data and these rules into a **value object**, named type, or small module with a clear contract helps:

1. **Centralize validity checks** when creating values.
2. **Express meaning in APIs**: `Money` and `DiscountRate` communicate far more than two `number` parameters.
3. **Isolate valid operations**: `money.add(other)` and `discount.applyTo(money)` replace unchecked addition/multiplication.
4. **Reduce repeated validation across callers**, as long as no path creates invalid objects.
5. **Place rules in their rightful owner**, making changes easier to test and review centrally.

### 2.1. How Does a Value Object Differ from an Entity?

A **value object** is typically distinguished by **value**: two amounts of 1,000 USD cents have the same meaning in calculations regardless of where they were created. An **entity** is distinguished by **identity across a lifecycle**: two orders with the same total are still two different orders because their IDs and histories differ.

For example:

- `Money(1000, "USD")` is a value object; comparison should check amount and currency.
- `Order(id="ord_1")` is an entity: its total can change while the order keeps its identity.
- `OrderId` can be a meaningful value type, yet an `OrderId` alone does not hold the full lifecycle of `Order`.

In JavaScript, two separately constructed objects **are not equal under `===`**, even if all properties match. If value objects must be compared, define a value-based equality method or use an appropriate comparison mechanism.

## 3. From Primitives to Meaningful Types: `Money` and `DiscountRate` Example

Suppose a quoting application supports **USD and EUR**, both measured in **cents**, using only **non-negative amounts**. Customers can receive a discount from 0% to 100%. To avoid floating point when storing money, the example uses `bigint` for cents and integer `number` from 0 to 10,000 for rates in **basis points** (10,000 bps = 100%).

This is an **illustrative contract**. Real financial systems must also specify taxes, stacked discounts, exchange rates, currencies with different decimal places, auditing, and refund rules.

### 3.1. Naming the Two Concepts

Instead of defining:

~~~ts
function total(price: number, count: number, rate: number): number {
  return Math.round(price * count * (1 - rate));
}
~~~

We want an API that reads like:

~~~ts
const price = Money.fromCents(1_499n, "USD");
const discount = DiscountRate.fromBasisPoints(1_500);
const payable = priceAfterDiscount(price, 2, discount);

// 2 items × 1,499 cents = 2,998 cents.
// 15% discount: 449.7 cents, rounded to 450 cents.
// Payable: 2,548 cents.
~~~

Readers do not have to remember whether `0.15` is a decimal fraction or 15%; amounts carry their currency in their type; post-discount calculation is named after the domain.

### 3.2. Implementing Value Objects with Validation

A complete TypeScript example that can live in `pricing.ts`. Using `bigint` ensures intermediate calculations over cents and basis points in this example do not suffer floating-point error:

~~~ts
export type Currency = "USD" | "EUR";

/** Non-negative monetary value in cents for USD/EUR. */
export class Money {
  private constructor(
    public readonly cents: bigint,
    public readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static fromCents(cents: bigint, currency: Currency): Money {
    if (typeof cents !== "bigint" || cents < 0n) {
      throw new RangeError("Amount must be non-negative bigint cents");
    }
    if (currency !== "USD" && currency !== "EUR") {
      throw new RangeError("Unsupported currency");
    }
    return new Money(cents, currency);
  }

  times(quantity: number): Money {
    if (!Number.isSafeInteger(quantity) || quantity < 0) {
      throw new RangeError("Quantity must be a non-negative integer");
    }
    return Money.fromCents(
      this.cents * BigInt(quantity),
      this.currency
    );
  }

  add(other: Money): Money {
    this.requireSameCurrency(other);
    return Money.fromCents(this.cents + other.cents, this.currency);
  }

  subtract(other: Money): Money {
    this.requireSameCurrency(other);
    if (other.cents > this.cents) {
      throw new RangeError("Negative result is not allowed");
    }
    return Money.fromCents(this.cents - other.cents, this.currency);
  }

  equals(other: Money): boolean {
    return this.cents === other.cents &&
      this.currency === other.currency;
  }

  private requireSameCurrency(other: Money): void {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
  }
}

/** 0..10_000 basis points = 0..100%. */
export class DiscountRate {
  private constructor(public readonly basisPoints: number) {
    Object.freeze(this);
  }

  static fromBasisPoints(basisPoints: number): DiscountRate {
    if (
      !Number.isInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new RangeError("Discount must be 0..10_000 bps");
    }
    return new DiscountRate(basisPoints);
  }

  discountFor(amount: Money): Money {
    // Half-cent rounding up for non-negative amounts.
    const discountCents =
      (amount.cents * BigInt(this.basisPoints) + 5_000n) / 10_000n;
    return Money.fromCents(discountCents, amount.currency);
  }
}

export function priceAfterDiscount(
  unitPrice: Money,
  quantity: number,
  discount: DiscountRate
): Money {
  const subtotal = unitPrice.times(quantity);
  return subtotal.subtract(discount.discountFor(subtotal));
}
~~~

Key design decisions here:

- Constructors are `private`, so normal TypeScript code must go through `fromCents` and `fromBasisPoints` instead of creating invalid instances directly.
- **Runtime** checks live at creation time. TypeScript helps only at compile time; data arriving from HTTP, JSON, or JavaScript still needs checking when executing.
- `Money` carries **currency**, forbidding adding USD to EUR. Adding two amounts in different units requires a conversion operation with defined exchange rate and timestamp; never add them implicitly.
- `readonly` and `Object.freeze(this)` prevent mutating properties on these example instances after creation. Every operation returns a new instance.
- `DiscountRate` enforces the 0–10,000 basis points range; callers no longer have to agree independently on `0.15`, `15`, and `1500`.
- `Money` in this example represents only **non-negative** money. If the domain needs negative balances or negative adjustments, design an explicit type or operation accordingly rather than quietly removing checks.

**Technical note:** this example uses `bigint`, requiring an ES2020 or equivalent target/runtime. `JSON.stringify` does not serialize `bigint` values automatically; APIs and storage must convert to string/number per an explicit contract. `Object.freeze` also does not replace input validation and does not deep-freeze nested mutable structures if a value object contains them.

### 3.3. Where Are Invariants Enforced?

| Invariant | Enforced in | What if only primitives were used? |
| --- | --- | --- |
| Cannot create negative money | `Money.fromCents` | Every caller must remember to check sign |
| Only contract-defined currencies supported | `Money.fromCents` | Easy to pass arbitrary strings or mix up units |
| Cannot add mismatched currencies | `Money.add` | `100 USD + 50 EUR` can become `150` with no warning |
| Cannot pass negative/fractional quantity | `Money.times` | Pricing calculations can receive invalid quantities |
| Discount within 0–100% | `DiscountRate.fromBasisPoints` | `-20` or `15000` can slip through |
| Consistent discount rounding | `DiscountRate.discountFor` | Each site may round differently |
| Final amount non-negative | `Money.subtract` | Unchecked subtraction can yield out-of-contract negatives |

A good design does more than rename `number` to `Money`; it makes **invalid operations harder to express** and centralizes rules where they can be tested.

## 4. Testing Value Objects by Contract, Not Just Construction

Value objects are most valuable when tests describe **invariants and behavior**, not just successful construction. Vitest example, assuming the code in section 3 is exported from `pricing.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  DiscountRate,
  Money,
  priceAfterDiscount,
} from "./pricing";

describe("Money", () => {
  it("adds same-currency money and preserves value semantics", () => {
    const a = Money.fromCents(500n, "USD");
    const b = Money.fromCents(200n, "USD");
    const sum = a.add(b);

    expect(sum.cents).toBe(700n);
    expect(sum.currency).toBe("USD");
    expect(a.cents).toBe(500n); // Does not mutate input.
    expect(sum.equals(Money.fromCents(700n, "USD"))).toBe(true);
  });

  it("rejects negative money and cross-currency addition", () => {
    expect(() => Money.fromCents(-1n, "USD")).toThrow(RangeError);
    expect(() =>
      Money.fromCents(500n, "USD")
        .add(Money.fromCents(500n, "EUR"))
    ).toThrow("Currency mismatch");
  });

  it("rejects invalid quantities", () => {
    const price = Money.fromCents(100n, "USD");
    expect(() => price.times(-1)).toThrow(RangeError);
    expect(() => price.times(1.5)).toThrow(RangeError);
  });
});

describe("DiscountRate", () => {
  it("rejects out-of-bounds rates", () => {
    expect(() => DiscountRate.fromBasisPoints(-1))
      .toThrow(RangeError);
    expect(() => DiscountRate.fromBasisPoints(10_001))
      .toThrow(RangeError);
    expect(() => DiscountRate.fromBasisPoints(12.5))
      .toThrow(RangeError);
  });

  it("computes discount and rounds per convention", () => {
    const price = Money.fromCents(1_499n, "USD");
    const discount = DiscountRate.fromBasisPoints(1_500);

    expect(priceAfterDiscount(price, 2, discount).cents)
      .toBe(2_548n);
    // 105 cents minus 10% = 10.5 cents, rounded to 11 cents off.
    expect(
      priceAfterDiscount(
        Money.fromCents(105n, "USD"),
        1,
        DiscountRate.fromBasisPoints(1_000)
      ).cents
    ).toBe(94n);
  });
});
~~~

**Test scope:** these tests verify a set of rules defined by the example. Real systems also need edge-case testing, policy correctness verification, and integration tests at API/payment boundaries. Never skip testing merely because a type is labeled "safe."

## 5. HTTP/JSON Boundaries: Validate Before Creating Value Objects

TypeScript **cannot automatically guarantee that network data has the right shape at runtime**. A client can send:

~~~json
{
  "cents": "-1000",
  "currency": "USDD"
}
~~~

Suppose the JSON money contract uses `cents` as a **non-negative decimal integer string** to avoid precision loss, and `currency` as `USD` or `EUR`. Convert from `unknown` to `Money` at the boundary:

~~~ts
import { Money } from "./pricing";

export function parseMoneyDto(value: unknown): Money {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    throw new TypeError("Expected money object");
  }

  const fields = value as Record<string, unknown>;
  if (
    typeof fields.cents !== "string" ||
    !/^\d+$/.test(fields.cents)
  ) {
    throw new TypeError("cents must be decimal digits");
  }
  if (fields.currency !== "USD" && fields.currency !== "EUR") {
    throw new TypeError("Unsupported currency");
  }

  return Money.fromCents(BigInt(fields.cents), fields.currency);
}

export function moneyToDto(money: Money): {
  cents: string;
  currency: "USD" | "EUR";
} {
  return {
    cents: money.cents.toString(),
    currency: money.currency,
  };
}
~~~

Ideal data flow:

~~~mermaid
flowchart LR
    A["HTTP/JSON: unknown"] --> B["Validate and parse DTO"]
    B --> C["Valid Money/DiscountRate"]
    C --> D["Business rules"]
    D --> E["Convert value objects to DTO"]
    E --> F["JSON/storage"]
~~~

Once past validation, business logic can require `Money` instead of re-parsing strings in every function. If a schema validation library is used, apply the same principle; no specific library is required to understand the concept.

**Never treat `as Money` as validation.** A type assertion merely tells TypeScript to trust that a value has that type; it runs no constructor and checks no invariants. Likewise, data deserialized from an ORM/JSON does not automatically become a `Money` instance with methods and a valid contract.

## 6. Other Meaningful Types: Not Just Money

### 6.1. Time Ranges Must Have Valid Ordering

Two separate `Date` parameters easily allow an inverted range, and JavaScript's `Date` is mutable. Store timestamps inside an immutable type:

~~~ts
export class TimeRange {
  private constructor(
    private readonly startMillis: number,
    private readonly endMillis: number
  ) {
    Object.freeze(this);
  }

  static between(start: Date, end: Date): TimeRange {
    const from = start.getTime();
    const to = end.getTime();
    if (!Number.isFinite(from) || !Number.isFinite(to)) {
      throw new RangeError("Invalid date");
    }
    if (from > to) {
      throw new RangeError("Start must not be after end");
    }
    return new TimeRange(from, to);
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return Number.isFinite(time) &&
      time >= this.startMillis &&
      time <= this.endMillis;
  }

  getStart(): Date {
    return new Date(this.startMillis);
  }
}
~~~

In this example, the range is **inclusive of both endpoints**. Real systems may need half-open intervals `[start, end)`, timezones, business calendars, or local-date rules; express these clearly in names, tests, and contracts. Storing milliseconds internally prevents callers from mutating a `Date` after construction to break the invariant.

### 6.2. Identifiers with the Same Representation but Different Kinds

If `OrderId` and `CustomerId` are both `string`, code can pass the wrong one without the compiler noticing:

~~~ts
function loadOrder(orderId: string): void {
  // ...
}

const customerId = "customer_42";
loadOrder(customerId); // Accepted by TypeScript.
~~~

When you only need compile-time type distinction, a **branded type** with a validating factory can be used:

~~~ts
declare const orderIdBrand: unique symbol;
export type OrderId = string & {
  readonly [orderIdBrand]: "OrderId";
};

export function parseOrderId(raw: string): OrderId {
  if (!/^ord_[a-z0-9]+$/.test(raw)) {
    throw new TypeError("Invalid order id");
  }
  return raw as OrderId;
}

function loadOrder(orderId: OrderId): void {
  // ...
}

loadOrder(parseOrderId("ord_42"));
// loadOrder("customer_42"); // Compile-time type error.
~~~

A branded type **creates no runtime object**; it is lightweight and suits cases needing only a type marker and boundary parser. It is **not absolute safety**, however: `as OrderId`, unvalidated JS data, or `any` access can bypass checks. If the concept also has complex rules or behavior, a true value object may fit better.

### 6.3. Closed Value Sets Instead of Free-Form Strings

For a status with a finite list:

~~~ts
type OrderStatus = "created" | "paid" | "cancelled";

function canShip(status: OrderStatus): boolean {
  return status === "paid";
}
~~~

A simple **union type** already makes the API clearer than `status: string` without necessarily creating a class. When receiving JSON, still verify the string belongs to the allowed set. If statuses carry **transition rules** or side effects requiring protection, place transitions inside the domain object responsible for maintaining invariants.

## 7. Choosing Encapsulation Form Proportionate to Cost

Not every meaningful type needs a class. Encapsulation should match behavior and usage breadth:

| Solution | Fits when | Limitations to remember |
| --- | --- | --- |
| **Type name / union type** | Finite value set or expressing API intent | Ineffective if runtime validation is skipped |
| **Branded type + parser** | Distinguishing multiple `string`/`number` roles | Brand can be bypassed by casts; carries no runtime behavior |
| **Parameter object / record** | Group of fields traveling together with shared role | Grouping fields alone does not enforce invariants |
| **Immutable value object** | Validity rules and operations needed consistently across sites | Adds constructors/factories, DTO mappings, and methods |
| **Domain entity / aggregate** | Identity, lifecycle, state, and invariants evolving across actions | Much heavier than a value object; do not use for small strings |
| **Keep primitive** | Simple local calculations with no domain semantics to protect | Re-evaluate if rules begin repeating in multiple places |

For example, a local `sum(a: number, b: number)` does not need `SummableNumber`. A graphics function taking `x, y` coordinates may accept a `Point` if coordinates always travel together, yet does not always need a heavy class. The goal is clarifying **actual rules**, not maximizing type count.

### 7.1. Value Objects Do Not Replace Every Validation Layer

A valid `Money` tells you **a value is non-negative and in a supported currency**. It does not prove:

- Whether the customer is allowed to buy the product or receive the discount;
- Whether the caller is permitted to use this currency on the account;
- Whether sufficient balance or credit limit exists;
- Whether an exchange rate or discount policy is still active at transaction time;
- Whether the final total complies with tax laws and product business rules.

Rules depending on **transaction context, permissions, external data, or multi-entity state** normally belong in the corresponding domain service, aggregate, or use case. Never cram all conditions into `Money`'s constructor.

### 7.2. Unit and Precision Issues

A monetary value object must state clearly:

1. **Unit:** cents, dong, or minor units per currency;
2. **Value domain:** whether negatives are allowed; storage limits;
3. **Rounding:** for tax, discounts, allocation; line-level vs. total-level rounding;
4. **Currency conversion:** never convert implicitly without exchange rate and timestamp;
5. **Serialization:** interfaces with JSON, databases, and external systems;
6. **Historical consistency:** finalized invoices must never be recalculated automatically using today's policy.

The section 3 example uses `bigint` for integer arithmetic, yet still needs an explicit rounding rule (section 3 rounds half a cent up for non-negative discounts). Other applications may use an exact decimal library or banker's rounding; what matters is that **the same concept consistently uses one confirmed rule**.

## 8. Roadmap for Refactoring from Primitives to Meaningful Types

Do not replace every `string` and `number` across a codebase in one pass. Start at a spot where data meaning and error risk are clear.

~~~mermaid
flowchart TD
    A["Multiple primitives with business rules"] --> B["Find bugs, repeated checks, and data flow"]
    B --> C["Identify concepts sharing invariants"]
    C --> D{"Are rules stable and clearly owned?"}
    D -- "Not yet" --> E["Clarify contract; keep simple representation"]
    D -- "Yes" --> F["Choose union / brand / parameter object / value object"]
    F --> G["Write parser/factory and test valid/invalid values"]
    G --> H["Migrate one flow, keep boundary adapters if needed"]
    H --> I["Check data, serialization, and legacy contracts"]
    I --> J{"Did bugs and change cost drop?"}
    J -- "Yes" --> K["Gradually expand to appropriate callers"]
    J -- "No" --> L["Adjust design or keep primitive"]
~~~

**Step 1 — Pinpoint the smell with evidence.** For instance: "Three services validate discounts differently; a bug passed 15 instead of 0.15," rather than "code uses too many `number`s."

**Step 2 — Write the contract before designing the type.** State units, valid range, edge cases, data ownership, policy timing, and side effects. Distinguish **derived values** from **locked snapshots**.

**Step 3 — Create a small, accurately named type.** Start from the duplicated check; avoid building hierarchies, registries, or generic interfaces before real variants exist.

**Step 4 — Move validation to the creation boundary.** Constructors/factories accept and validate inputs; internal APIs accept validated types. If data crosses JSON/ORM, build bidirectional contract-validated mappings.

**Step 5 — Preserve behavior during migration.** Add tests first, migrate a small group of callers, and keep adapters for legacy APIs if needed. Pay close attention to rounding, error types, storage formats, effective dates, and arithmetic correctness.

**Step 6 — Evaluate after the change.** Did repeated checks drop? Can callers still swap units, currencies, or IDs? Are tests simpler? Did multi-layer conversion/boxing, performance shifts, or new data dependencies appear?

### 8.1. Separate Structural Changes from Business Changes

Suppose legacy code used `Math.round` on floating-point numbers, while the new value object computes with integers and division rounding. Even with the same intended formula, **results can differ at edge cases**. Until confirmed as an approved change, compare old/new outputs on representative datasets and test rounding boundaries.

Fixing a unit-mismatch bug or changing tax rules should be managed as an **intentional behavior change**. Refactoring aims to improve structure while typically preserving observable behavior; do not bundle both goals and make it hard to trace why amounts changed.

## 9. Relationships with Other Code Smells

| Code smell | What can Primitive Obsession contribute to? | What to check before refactoring |
| --- | --- | --- |
| **Long Method** | A function both computes and checks multiple loose values and units | Is there a cohesive group of value rules worth encapsulating? |
| **Large Class** | A class accumulates numerous primitive fields and validation logic for unrelated concepts | Which invariants genuinely belong to one responsibility? |
| **Duplicate Code** | Every caller validates emails, money, or percentages in its own way | Do those places share semantics, or do rules differ by version? |
| **Feature Envy** | An external function reads multiple primitive fields of an object to enforce rules itself | Which object owns the invariant, and should behavior move closer to data? |
| **Shotgun Surgery** | Changing rounding or value limits requires editing many files | Can one source of truth for operations reduce edit scope? |
| **Long Parameter List** | A function takes many `string`/`number` arguments easy to reorder | Do parameters naturally form a value object or parameter object? |

There is no mechanical rule "Primitive Obsession → create a class for every field." Sometimes a union type suffices. Sometimes the real flaw is a policy scattered across services, and creating `Money` alone does not fix who owns that policy.

## 10. When Should You **Not** Create a Value Object?

### 10.1. Values Without Independent Domain Rules

A `pageIndex` variable used inside one local loop, or `length` for sizing an array, rarely needs a class. Without unit-confusion risk or repeated invariants, primitives can be clearer.

### 10.2. Encapsulation Overhead Exceeds Benefits

A very high-frequency data-processing library may be sensitive to allocations and conversions. In some runtimes, wrapping values in new objects per operation carries noticeable cost. Benchmark under realistic load before altering hot paths. Value objects can use leaner representations if design demands it, yet **performance reasons must be measured**, not guessed.

### 10.3. New Types Create Dependency Cycles

If `Money` must import `OrderService`, `PaymentRepository`, and `HttpRequest` just to check whether an amount is valid, the boundary was drawn in the wrong place. Value objects should usually hold **intrinsic invariants**, while checks relying on permissions, account state, or networks belong in the layer owning the use case.

### 10.4. Assuming a Type Stays Valid Forever

A `DateRange` valid at creation time does not prove a meeting room is still available at booking time. A validly formatted `EmailAddress` does not prove the mailbox exists. A `DiscountRate` between 0 and 100% does not prove the customer qualifies for that discount. **Types protect intrinsic rules; system context still has its own rules.**

### 10.5. Value Objects for the Wrong Concept

If `CustomerId` and `OrderId` are merged into `AnyId`, the compiler loses the chance to distinguish the two kinds. If `Money` is merged with `Points` merely because both can be integers, addition can accidentally mix currency and loyalty points. **Boundaries must follow meaning and reasons to change**, not merely underlying data types.

## 11. Diagnostic Practice

### Scenario A — Percentage Passed with Wrong Unit

A team has two APIs: `applyDiscount(price, 0.15)` and `calculateTax(price, 15)`. A developer reuses a `rate` variable, making the result off by a factor of 100.

**Question:** Is this a Primitive Obsession issue? What fix is well-grounded?

**Hint:** this is concrete evidence of two rate/unit concepts represented by an ambiguous `number`. Define each API's contract and choose `DiscountRate`, `TaxRate`, or a shared `Percentage` **only if they truly share invariants and rounding**. Test conversions across fractions, percents, and basis points; do not automatically merge tax and discount policies into one class.

### Scenario B — Two Identifier Kinds Are Both Strings

`loadInvoice(customerId)` compiles without error because parameter and argument are both `string`. As a result, queries return empty or wrong records.

**Question / Hint:** Give `InvoiceId` and `CustomerId` distinct types; validate at boundaries. If only compile-time distinction is needed, branded types may suffice. If each identifier needs formatting/normalization rules, consider value objects. Guard against forced type casts.

### Scenario C — Monetary Data Must Preserve History

An old invoice records `chargedCents = 9000` and `currency = "USD"`. Current pricing rules have changed; an engineer suggests stopping persistence of `chargedCents` and recalculating from the cart on every display.

**Hint:** a finalized amount is a historical fact, not necessarily a value derived from today's rules. A `Money` value object helps express units and invariants, yet you still need a **transaction snapshot** and data-compatibility checks. Do not turn a refactoring into a change in accounting records.

### Scenario D — Start and End Dates Passed Separately

Different endpoints validate `startDate <= endDate` in different ways. One endpoint forgets and generates a report for an inverted time range.

**Hint:** a `TimeRange` with a factory checking ordering and clear endpoint semantics can centralize the invariant. Ensure date parsing, timezones, and timestamp representation are consistent, and test invalid dates and empty ranges.

### Scenario E — Allocation Overhead in High-Throughput Paths

A pipeline processing tens of millions of data points creates a new `Money` at every calculation step. Benchmarks show higher allocation/GC pressure and latency exceeding SLO.

**Hint:** keep meaningful domain contracts at boundaries, while considering optimized internal representations backed by benchmarks and tests confirming invariants remain intact. Do not conclude value objects are wrong everywhere; adjust where and how they are used to meet both correctness and performance.

## 12. Checklist When Reviewing Primitive Obsession

- [ ] Identified the **domain concept** being encoded as a primitive, rather than merely spotting `string` or `number`.
- [ ] Found evidence of unit mix-ups, repeated checks, invalid values, or multiple sources of truth.
- [ ] Defined valid ranges, invariants, units, rounding rules, and equality semantics.
- [ ] Identified **who owns** the validation and when data is considered valid.
- [ ] Selected a suitable form: union, brand, parameter object, value object, or keeping primitives.
- [ ] Constructors/factories/parsers block bad data from entering business logic; never rely on TypeScript casts for runtime validation.
- [ ] Verified immutability when objects contain `Date`, arrays, or other mutable objects.
- [ ] Designed serialization and reconstruction from JSON/databases matching the data type.
- [ ] Tests cover valid values, edge cases, invalid values, operations, and backward compatibility.
- [ ] Refactoring preserves existing behavior or separates approved rule changes explicitly.
- [ ] Evaluated added costs for dependencies, conversions, and performance.

### Key Takeaway

**Primitive Obsession becomes a problem when meaningful values with validity rules are scattered into `number`/`string` values that cannot guard their own invariants.** Value objects, named types, and validating boundary factories help data carry its own semantics, cut down duplicated checks, and make APIs harder to misuse. Encapsulate **the right concepts and the right rules**, verified with tests and real context; do not create classes just to replace every primitive.

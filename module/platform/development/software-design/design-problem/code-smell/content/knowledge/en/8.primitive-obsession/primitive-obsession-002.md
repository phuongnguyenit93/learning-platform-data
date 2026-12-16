# Distinguishing Appropriate Simple Data from Domain Concepts That Need Dedicated Types

A `number` variable can represent retry count, age, monetary amount, or duration. A `string` can be a display name, order ID, customer ID, or payment status. Technically, those values share the same primitive type; from a domain perspective, **they have different meanings, validity rules, and usage**.

This leads to a design question: **when should you keep `number`, `string`, and `boolean` simple, and when should you introduce dedicated data types for domain concepts?** Choosing dedicated types too early complicates the code; keeping everything as primitives for too long can cause bugs to repeat across many places.

In the **Primitive Obsession** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we practice recognizing *Primitive Obsession* based on context, tests, and evidence of responsibility and maintenance risk. This way of thinking also applies when analyzing *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*: **do not replace data types out of habit**, but choose refactorings whose behavior can be verified.

## 1. What Is Primitive Obsession and What Is It Not?

*Primitive Obsession* is a code smell that appears when a **domain concept with its own rules** is continually represented by separate primitive values, forcing its meaning and invariants to be remembered or checked in many places.

For example:

```ts
function transfer(
  fromAccountId: string,
  toAccountId: string,
  amount: number,
  currency: string
): void {
  // ...
}
```

This signature is syntactically valid, yet it fails to communicate:

- `fromAccountId` and `toAccountId` can be swapped and TypeScript will still accept it; are these two distinct roles that need protection?
- Is `amount` in dong, cents, a decimal amount, or can it be negative?
- Which codes does `currency` accept? `"VND"`, `"USD"`, or any string?
- Can a `VND` amount be added to a `USD` amount without conversion?

**Not every primitive variable is a smell.** Values such as loop `index`, `retryCount`, clear internal flags, or a one-off display string are usually completely appropriate. The goal is not to "eliminate primitives," but to **name and enforce business rules at the appropriate boundaries**.

### Recognizing by Real-World Impact

| Observation in code | Question to verify | Possible conclusion |
| --- | --- | --- |
| Same `amount >= 0` check in many places | Is this a shared invariant of **one kind of money**? | May need `NonNegativeAmount` or `Price`; not necessarily all `Money` is non-negative. |
| Many functions take `customerId: string` and `orderId: string` | Have there been swapped-ID bugs or poor readability at call sites? | Can use branded types or ID wrappers. |
| Statuses `"paid"`, `"pending"` as loose strings | Are there typos, missed branches, or invalid values? | A union type/enum may be enough. |
| A `startDate`, `endDate` pair always travels together | Who guarantees the start is before the end? | Can create `DateRange` if that relationship has stable meaning. |
| A function takes `pageSize: number` in one file | Are there repeated rules and real confusion? | Can keep `number` and validate at input. |
| Formatting logic for a label uses `text: string` | Does `text` have its own domain behavior? | Usually no value object is needed. |

Do not use a count of variables or statements as an automatic threshold. **Evidence of bugs, repetition of the same invariant, and difficulty of change** matter far more than how many `string` or `number` values you see.

## 2. Decision Criteria: Keep a Primitive or Create a Dedicated Type?

To pick the right boundary, evaluate five factors:

1. **Does it have independent business meaning?** `Money`, `OrderId`, and `DateRange` usually carry their own meaning; `loopIndex` rarely does.
2. **Are there invariants worth protecting?** For instance, an ID must follow a certain format, a start date cannot follow an end date, or two monetary amounts can only be added if they share the same unit.
3. **Does behavior travel with the data?** For example, money needs addition, comparison, and currency checks; a date range can check whether a date falls within it.
4. **Are there multiple usage sites or past bugs?** If the same validation/conversion logic is repeated across services, a dedicated type can centralize a single source of rules.
5. **Is the conversion and usage overhead justified?** Wrappers add code, APIs, serialization, and sometimes memory allocations; weigh this against the error-prevention benefit.

### Initial Selection Matrix

| Data and context | Usually sufficient choice | Reason |
| --- | --- | --- |
| Index in an internal loop | `number` | No domain concept to protect. |
| Retry count used in one function | `number` + name `retryCount` | A simple invariant can be checked right at the receiving boundary. |
| Status with a few fixed values | String literal union, e.g., `"pending" | "paid"` | Constrains valid values at the type level without needing a class. |
| Two IDs that are both strings, easy to swap | Branded types or ID wrappers | Distinguishes domain roles at compile time; requires runtime validation. |
| Monetary amount with units and multiple operations | `Money` value object | Bundles amount checks, unit, and operations to prevent mixing currencies. |
| Two timestamps with a relational invariant and multiple operations | `DateRange`/`Period` | Keeps checks and behavior belonging to the same concept in one place. |
| A short set of options used in only one API | Options object/interface | Clarifies the call; unlikely to need a class or value object with behavior. |

These are **starting suggestions**, not mandatory rules. A high-performance system or external protocol may store primitives at the transport layer and use specialized types in high-risk domain areas.

## 3. Running Example: Money as a `number` Without a Unit

Suppose a payment app uses Vietnamese dong (integer VND) for domestic fees and integrates with an international service that returns amounts in the **currency's minor unit**: for example, USD in cents. Each currency is represented by a `number` in the legacy system:

```ts
function calculatePayable(subtotal: number, shipping: number): number {
  return subtotal + shipping;
}

const subtotalVnd = 200_000; // 200,000 dong
const shippingUsdCents = 500; // 5.00 USD (cents)

const wrongTotal = calculatePayable(subtotalVnd, shippingUsdCents);
// 200_500: the code runs, yet the addition is meaningless in the domain.
```

Variable names at the caller include units, yet **the function signature does not protect the unit**. The type checker sees only two `number` values. This is a stronger signal than an ordinary `number` calculation, because errors can corrupt real money.

### 3.1. Clarify the Contract Before Refactoring

For this example, the conventions are:

- `VND` uses dong (no fractional sub-unit in this example); `USD` uses cents.
- A monetary amount consists of an **integer value in minor units** and a **currency code**.
- Two values may only be added if they share the same currency.
- Negative monetary amounts are allowed at the `Money` layer because refunds, adjustment entries, or balances can be negative. The "non-negative selling price" rule will be enforced at a more appropriate concept.
- Inputs must be JavaScript safe integers (`Number.isSafeInteger`); larger value ranges require a different integer mechanism.
- Addition does not perform automatic currency conversion; currency conversion is a separate domain operation requiring exchange rates, timestamps, and rounding rules.

Describing the contract first helps avoid a refactoring that appears to "just wrap a type" while silently altering business rules.

### 3.2. Create a `Money` Value Object with Just Enough Responsibility

```ts
type Currency = "VND" | "USD";

class Money {
  private constructor(
    private readonly minorUnits: number,
    public readonly currency: Currency
  ) {}

  static fromMinorUnits(value: number, currency: Currency): Money {
    if (!Number.isSafeInteger(value)) {
      throw new RangeError("Amount must be a safe integer");
    }
    return new Money(value, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }

    const sum = this.minorUnits + other.minorUnits;
    return Money.fromMinorUnits(sum, this.currency);
  }

  toMinorUnits(): number {
    return this.minorUnits;
  }
}
```

A **value object** here represents a **value**, not an independent identity like a customer record. It is created in a valid state, its properties cannot be mutated after creation, and addition returns a **new object**. Making the `constructor` private prevents normal TypeScript code from instantiating it while bypassing the factory.

```ts
const subtotal = Money.fromMinorUnits(200_000, "VND");
const shipping = Money.fromMinorUnits(30_000, "VND");
const payable = subtotal.add(shipping);

payable.toMinorUnits(); // 230_000
payable.currency;       // "VND"

const usdShipping = Money.fromMinorUnits(500, "USD");
subtotal.add(usdShipping); // Throws due to currency mismatch.
```

`add` now prevents silent cross-unit addition. Keeping the arithmetic inside `Money` avoids duplicating currency checks in every service.

**Limitation to understand:** TypeScript checks types only at compile time and does not turn JSON data into `Money`; runtime validation is still required. This class illustrates only money addition and unit safety; real financial software also requires rounding rules, amount limits, exchange rates, taxes, absolute values, and an appropriate accounting model.

### 3.3. Protect "Non-Negative Selling Price" at the Right Layer

Do not force `value >= 0` into every `Money` object, because a refund or negative adjustment may be valid. Rather than forcing the entire `Money` domain to be positive, validate in the **selling price context**:

```ts
function createProductPrice(amount: Money): Money {
  if (amount.toMinorUnits() < 0) {
    throw new RangeError("Product price cannot be negative");
  }
  return amount;
}
```

This simple step demonstrates the principle: **check an invariant at the concept it belongs to**. If many places share the "non-negative price" invariant and related behavior, you can evolve toward a `ProductPrice` value object. If it is used only once at a small boundary, a validation function can suffice.

### 3.4. Tests for the Dedicated Type's Rules

```ts
import { expect, it } from "vitest";

it("adds two amounts in the same currency correctly", () => {
  const first = Money.fromMinorUnits(200_000, "VND");
  const second = Money.fromMinorUnits(30_000, "VND");

  const total = first.add(second);
  expect(total.currency).toBe("VND");
  expect(total.toMinorUnits()).toBe(230_000);
  expect(first.toMinorUnits()).toBe(200_000); // Does not mutate inputs.
});

it("rejects adding different currencies", () => {
  const vnd = Money.fromMinorUnits(200_000, "VND");
  const usd = Money.fromMinorUnits(500, "USD");

  expect(() => vnd.add(usd)).toThrow("Cannot add different currencies");
});

it("rejects unsafe numbers", () => {
  expect(() => Money.fromMinorUnits(Number.NaN, "VND")).toThrow();
  expect(() => Money.fromMinorUnits(1.5, "VND")).toThrow();
  expect(() => Money.fromMinorUnits(Number.MAX_SAFE_INTEGER + 1, "VND"))
    .toThrow();
});
```

Tests for `Money` are important, yet they **do not replace integration tests for money calculations**. When migrating legacy calculations to the new type, verify that displayed values, rounding, API outputs, payments, invoices, and persistence remain equivalent to the approved contract.

## 4. Not Every Case Needs a Class: Choosing the Level of Abstraction

There are multiple ways to express domain intent, offering different levels of protection.

### 4.1. Clear Naming for Primitives

```ts
function calculateShippingFeeVnd(
  subtotalVnd: number,
  freeShippingThresholdVnd: number
): number {
  return subtotalVnd >= freeShippingThresholdVnd ? 0 : 30_000;
}
```

For a small helper used only in a VND flow with already-validated inputs, unit-suffixed naming is a practical improvement. If there are no currency-mixing bugs and the function does not cross domain boundaries, **you do not need to create `Money` just to wrap two numbers**.

### 4.2. Type Aliases: Aid Readability, Not Type Distinction

```ts
type CustomerId = string;
type OrderId = string;

function findOrder(id: OrderId): void {
  // ...
}

const customerId: CustomerId = "cus-42";
findOrder(customerId); // Still accepted by TypeScript.
```

Aliases clarify intent in signatures, yet provide no distinction during type checking. For IDs that are easily swapped across services, a further step may be needed.

### 4.3. Branded Types: Distinction at Compile Time

```ts
declare const customerIdBrand: unique symbol;
declare const orderIdBrand: unique symbol;

type CustomerId = string & {
  readonly [customerIdBrand]: true;
};
type OrderId = string & {
  readonly [orderIdBrand]: true;
};

function parseCustomerId(raw: string): CustomerId {
  if (!/^cus-[0-9]+$/.test(raw)) {
    throw new Error("Invalid customer ID");
  }
  return raw as CustomerId;
}

function parseOrderId(raw: string): OrderId {
  if (!/^ord-[0-9]+$/.test(raw)) {
    throw new Error("Invalid order ID");
  }
  return raw as OrderId;
}

function loadOrder(id: OrderId): void {
  // ...
}

const customerId = parseCustomerId("cus-42");
const orderId = parseOrderId("ord-7");

loadOrder(orderId);    // Valid.
// loadOrder(customerId); // Type error if uncommented.
```

The `cus-...` and `ord-...` patterns **are purely hypothetical conventions for the example**. In real systems, ID formats must come from existing data contracts. Branded types let TypeScript distinguish the two roles **when code obeys the type checker**. They **do not attach a runtime brand tag to the value**, do not prevent deliberate `as OrderId` casts, and do not automatically validate HTTP/JSON inputs. The factory/parser is where input validation lives.

### 4.4. Value Objects: When Invariants and Behavior Need Grouping

A `Money` object has `add`, currency checks, and value-representation methods enforcing rules alongside data. For `DateRange`, you might need endpoint validation plus `contains` and `overlaps` operations. In these situations, a value object lets **a concept protect its own invariants**.

Comparison:

| Solution | What does it protect? | Main limitation |
| --- | --- | --- |
| Name `amountVnd` | Readers understand the unit when seeing the variable. | Type checker still sees `number`. |
| `type AmountVnd = number` | Makes signatures easier to read. | Does not prevent passing a semantically wrong `number`. |
| Branded type `AmountVnd` | Distinguishes roles at compile time. | Needs runtime parser/validation; carries no behavior. |
| `Money` value object | Bundles invariants, unit, and operations. | Adds APIs, conversion overhead, serialization, and versioning. |

**Choose the minimal level sufficient to reduce real risk.** Do not create a class every time you see a `string`; nor does branding alone solve all business risks.

## 5. Business Invariants Differ from Data Format

A dedicated type can protect **format** or **semantics**; these two goals are not identical.

### 5.1. Valid Format Does Not Mean Business Validity

A string that looks like an email address does not guarantee the mailbox exists or that the user owns it. A `CustomerId` matching a regex does not guarantee the customer exists in the database. `OrderStatus = "paid"` is only a valid status-kind value, not proof that the order was successfully paid.

Therefore, distinguish:

- **Types and parsers:** protect data shape, value ranges, units, and invariants checkable locally.
- **Domain services/repositories:** verify entity existence, usage permissions, active policies, and conditions depending on external state.
- **Workflows/transactions:** control state transitions, concurrent data updates, and side effects.

Do not cram database queries into value object constructors. A value object like `Money` should have stable value semantics even without network access.

### 5.2. Two Concepts Sharing a Unit Can Have Different Invariants

For example, `ProductQuantity` and `InventoryQuantity` are both integers:

- Purchase quantity on an order line usually must be **greater than 0**.
- Inventory stock can **equal 0**.
- For returns or stock adjustments, a negative **delta** can be valid.

If you create one `PositiveNumber` type and use it everywhere, it will wrongly forbid zero stock; if you use `number` everywhere, many places may forget to validate. Names and invariants must reflect the **actual role** of the data rather than merging seemingly similar domains just because both are numbers.

```ts
function parseOrderQuantity(raw: number): number {
  if (!Number.isSafeInteger(raw) || raw <= 0) {
    throw new RangeError("Order quantity must be a positive integer");
  }
  return raw;
}

function parseStockQuantity(raw: number): number {
  if (!Number.isSafeInteger(raw) || raw < 0) {
    throw new RangeError("Stock quantity cannot be negative");
  }
  return raw;
}
```

These two functions intentionally **return `number`** after validation. If the invariant is already controlled at a nearly single boundary, this may be an appropriately simple solution. If these values continue passing through many layers and repeatedly get confused, they can be promoted to two separate types in a subsequent refactoring step.

### 5.3. Time Ranges Have Boundaries That Need Expression

```ts
function filterOrders(from: Date, to: Date) {
  // Is `from` inclusive, `to` exclusive, or are both inclusive?
}
```

When date ranges appear across many APIs, a `DateRange` can enforce `from <= to` and explicitly express **inclusive/exclusive** semantics. However, you must define timezones, calendar dates vs. absolute instants, and local DST transitions. Simply wrapping two `Date` values in a class does not automatically solve these time rules.

## 6. Strong Signs It Is Time to Create a Domain Type

After reading callers and change history, the following evidence is usually worth noting:

| Evidence | Risk | Direction to try |
| --- | --- | --- |
| Multiple places check the same regex or numeric condition | Rules drift apart and code is duplicated | Shared parser/factory; value object if behavior is also needed. |
| Same group of fields `amount` + `currency` must travel together | Missing units or adding mismatched currencies | `Money` or a validated composite type. |
| Bugs occurred from swapping `customerId`/`orderId` | Two `string` values without role distinction | Branded IDs, type wrappers, or named parameter objects. |
| Many scattered `if (status === "...")` checks | Unconstrained statuses, inconsistent transitions | Union/enum first; state machine/domain service if transition rules are needed. |
| Changing one invariant requires editing many places | A form of *Shotgun Surgery* | Centralize logic in an owning concept. |
| A method takes many related primitives | *Long Parameter List* and possible *Data Clumps* | Parameter Object/value object for truly cohesive data groups. |

You still need to trace the real cause. Repeating `age >= 18` may reflect **different age policies**; merging them into a single `Age` with one shared threshold can introduce bugs. **Do not extract the same type merely because conditions look syntactically identical.**

## 7. When Is Keeping Primitives a Good Decision?

Primitives have advantages: easy to understand, few intermediate layers, simple to pass/persist, and highly compatible with protocols. Consider keeping primitives if:

1. **The data is strictly local detail.** `index`, `counter`, or `elapsedMs` inside a single function rarely needs an object just to hold a value.
2. **Rules are clear and live in one place.** `pageSize` is validated at the API endpoint and then used only for pagination slicing; adding a wrapper may bring little benefit.
3. **Semantics are unstable or exploratory.** Creating `CustomerScore` prematurely with many methods before policies stabilize can lock the system into the wrong abstraction.
4. **Compatibility or conversion costs outweigh benefits.** Storage schemas and APIs may continue accepting `string`/`number`, while the domain layer uses validated dedicated types.
5. **Code runs in high-volume data-processing paths.** Allocating an object per value can carry real cost. Decisions should rest on benchmarks and throughput requirements, not speculation.

Unit-suffixed naming, readable type aliases, input validation, and boundary tests are often **sufficient small improvements**. Abstraction should grow in proportion to risk and domain behavior, not personal preference for classes.

### Example That Does Not Need a Value Object

```ts
function clampPageSize(requested: number): number {
  if (!Number.isFinite(requested)) return 20;
  return Math.max(1, Math.min(100, Math.trunc(requested)));
}
```

In a pagination endpoint, this rule can be clear and sufficiently tested. If the page-size policy becomes a shared contract across multiple services, or `requested` always travels with other parameters, then evaluate adding a type or options object.

## 8. Incremental Refactoring: From Primitives to Dedicated Types

Replacing every `number` or `string` at once in a large system can break APIs, persisted data, or client code. Choose a narrow boundary and measure effectiveness.

```mermaid
flowchart TD
    A["Observe easily confused primitive or repeated invariant"] --> B["Find callers, bugs, and current rules"]
    B --> C{"Clear domain risk?"}
    C -- "Not yet" --> D["Keep primitive, apply proper naming/tests"]
    C -- "Yes" --> E["Choose exact concept and invariants"]
    E --> F["Write tests and parser at boundary"]
    F --> G["Introduce small type/value object"]
    G --> H["Migrate one flow, compare before/after results"]
    H --> I{"Behavior and contract preserved?"}
    I -- "No" --> J["Fix within step scope or revert"]
    J --> E
    I -- "Yes" --> K["Evaluate benefit, migrate more as needed"]
```

### Step 1 — State the Concrete Problem

For example: "Two callers pass `shippingUsdCents` into a VND addition function; the type checker does not catch it." This statement is more useful than "there are too many `number` values." For `CustomerId`, record swapped-argument bugs or duplicated validation across layers.

### Step 2 — Define Before and After Contracts

Describe valid values, edge cases, error behavior, units, rounding, and validation ownership. For `Money`, decide whether operations across two currencies are allowed or must be rejected. Avoid imposing a "never negative" rule if refunds exist.

### Step 3 — Choose the Least Disruptive Change

You can start with **renaming to include units** (`amount` → `amountVnd`), adding a boundary parser, or introducing a type alias/union. Only introduce branding or a value object if confusion and multiple invariants persist.

### Step 4 — Maintain Clear Conversion Boundaries

An API/JSON payload typically contains primitives. Convert from raw payload to domain type **once at the boundary**, then use that type throughout the domain:

```ts
type RawMoney = {
  amountMinor: number;
  currency: string;
};

function parseMoney(raw: RawMoney): Money {
  if (raw.currency !== "VND" && raw.currency !== "USD") {
    throw new Error("Unsupported currency");
  }
  return Money.fromMinorUnits(raw.amountMinor, raw.currency);
}

function serializeMoney(value: Money): RawMoney {
  return {
    amountMinor: value.toMinorUnits(),
    currency: value.currency,
  };
}
```

This example assumes `raw` **has already had its shape checked by the ingestion layer**. If input arrives directly from untrusted JSON, the parser must accept `unknown` and verify that `raw` is truly an object, `amountMinor` is a `number`, and `currency` is a `string` before calling `parseMoney`. Do not use TypeScript type assertions to pretend external data is already valid.

### Step 5 — Preserve Behavior When Moving Operations

Before and after refactoring, tests must compare the right units and formulas against the contract. If introducing `Money` uncovers a pre-existing cross-currency addition bug, that is a **bug fix needing its own business test**—do not present the entire diff as "just refactoring."

### Step 6 — Evaluate the New Costs

After migrating one use case, check whether:

- Adding money, checking units, and handling errors are clearer.
- Callers still have to convert back and forth between `Money ↔ number` constantly.
- Many pass-through wrappers were introduced, making debugging harder.
- Serialization, ORM, validation, tracing, and performance costs are acceptable.
- `Money` should stay inside the domain layer while returning schema-clear primitives for APIs.

If a dedicated type does not reduce bugs or usage friction, stop at a simpler solution.

## 9. Common Mistakes When Handling Primitive Obsession

**Creating a class for every `string`/`number`.** Many wrappers with no invariants or behavior make code cluttered. A dedicated type should express a real concept, not just add syntactic wrapping.

**Believing type aliases provide nominal safety.** `type OrderId = string` still accepts any string. If roles must be separated, use branded types/wrappers, parsers, and appropriate tests.

**Checking only at compile time.** Data from HTTP, queues, databases, or external JavaScript does not carry brands or class instances automatically. Validate at boundaries and handle conversion errors explicitly.

**Merging concepts with the same type but different invariants.** `Money` can be negative in accounting entries; `ProductPrice` usually cannot. `StockQuantity` can be 0; `OrderQuantity` usually must be greater than 0.

**Putting rules dependent on external systems inside value objects.** Checking that `CustomerId` matches a format is local; checking whether the customer exists, whether the account is locked, or whether purchase permissions remain belongs in a repository/domain service.

**Changing calculations while wrapping types.** Replacing decimals with minor-unit integers may be the right direction, yet it affects rounding and APIs. Document the new contract clearly, plan data migration, and add tests; do not call it a pure rename/refactor when results change.

**Ignoring serialization/deserialization boundaries.** JSON does not preserve class prototypes. `JSON.parse` returns plain objects, which do not automatically have `Money.add`; rebuild them via factories/parsers.

**Forgetting numeric representation limits.** `Number.isSafeInteger` checks individual inputs, yet addition or multiplication can still exceed the safe integer range. Operations must verify results; systems needing high precision can use `bigint` or a decimal library as required.

**Using a dedicated type as a "data bag."** A `BusinessContext` holding user, order, price, locale, and flags does not turn them into a single concept. It can hide dependencies and create new smells.

## 10. Practice Exercises

Consider a ticket booking API:

```ts
function reserveTickets(
  eventId: string,
  userId: string,
  quantity: number,
  unitPrice: number,
  currency: string,
  expiresAt: string
): Promise<string> {
  // ...
}
```

**Question 1:** Which values risk misuse even though TypeScript allows compilation? Do not base your conclusion solely on having six parameters.

**Question 2:** Pick the **two highest-priority small improvements** given bug reports of swapped `eventId` and `userId`, alongside upcoming support for USD payments.

**Question 3:** `quantity` must always be greater than 0; `expiresAt` must be after the current time when creating a reservation. Should both rules be put into a single generic `PositiveValue` or an all-in-one class?

**Question 4:** If `expiresAt` is an ISO 8601 string with multiple ways to interpret timezones, does merely creating `type Expiry = string` solve the problem?

### Solution Hints

`eventId`/`userId` are both `string`, so positions can be swapped; `unitPrice` has an unclear unit; `currency` can hold unsupported values; `quantity` can be negative/non-integer; `expiresAt` may lack a timezone or be parsed in local time.

Two improvements backed by clear evidence are: **(1)** distinguishing `EventId` and `UserId` using parsers + branded types or ID wrappers; **(2)** establishing an explicit monetary boundary like `Money` for ticket price with minor-unit conventions and currency checks. Both must include tests, contract checks, and caller updates within controlled scope.

`quantity > 0` is an invariant of ticket quantity; `expiresAt` depends on the current time and reservation policy. You can use `TicketQuantity` to protect quantity, whereas checking whether a reservation is still valid requires considering the **clock**, system state, and execution time. A generic `PositiveValue` cannot properly express these different rules.

The alias `Expiry = string` does not validate format, timezone, or temporal relationships. Parse it into an unambiguous absolute instant, validate data at the boundary, and inject a clock into the service for testing. Changing how expiration dates are interpreted can alter business behavior, so it must be classified and verified separately.

### Edge Case Verification Table

| Input value | What to confirm |
| --- | --- |
| `quantity = 0`, `-1`, `1.5` | Rejected if contract requires positive integers. |
| `unitPrice = -100` | Is a negative ticket price invalid, unlike refund ledger entries? |
| `currency = "US"` | Rejected or normalized according to an existing spec; never guess. |
| Event ID passed into user ID position | Caught by the type checker or parser? |
| `expiresAt` missing timezone | Handled explicitly by parser and contract, without relying on implicit local timezone. |
| VND money added to USD money | Blocked unless passed through an approved conversion step. |

## 11. Decision Checklist

Before creating a new domain type or keeping a primitive, ask yourself:

1. **What domain concept does the data represent?** Does that concept have a clear name and responsibility?
2. **Are there stable invariants to protect?** Format rules, value bounds, units, or relationships with other data?
3. **Is there evidence of real risk?** Argument-swapping bugs, repeated checks, edits across many places, hard-to-test code?
4. **Does the invariant belong to the value or to the system?** What is checked locally versus what needs a repository, clock, or transaction?
5. **What is the smallest useful abstraction?** Variable name, type alias, union, brand, parser, options object, or value object?
6. **Does the new type clarify callers and reduce coupling?** Or does it merely add an extra layer of indirection?
7. **Are there external data conversions needed?** JSON, database, API, ORM, message queue?
8. **Are operations and error handling preserved?** Units, rounding, boundaries, overflow, sign, and immutability?
9. **Are there compatibility, operational, or performance costs to measure?** Can flows be migrated incrementally and rolled back?
10. **Is there a clear stopping condition?** Stop once the new type resolves a substantiated risk—do not expand just for the sake of using classes.

**Remember:** Primitives are necessary tools; *Primitive Obsession* arises when **important business meaning is lost in under-protected `string`, `number`, and `boolean` values**. Choose a dedicated type when it expresses invariants, behavior, and data relationships of real value; keep data simple when naming, validation, and tests suffice. The right decision is proven by **context, preserved behavior, and lower maintenance cost**, not by the number of classes created.

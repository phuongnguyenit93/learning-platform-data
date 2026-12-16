# Avoiding Wrapper Types Without Semantics or Rules to Protect

When code uses many **string**, **number**, or **boolean** values, developers may suspect **Primitive Obsession**: over-relying on primitive types to represent domain concepts, causing validation rules to be duplicated, data to be passed mistakenly, and value meanings to become unclear. A commonly suggested fix is creating a **Value Object**, dedicated named type, or wrapper class for each value.

However, if every integer is wrapped in a class containing just one **value** field and a getter, the system can end up with more classes without clearer responsibilities. A new type name does not necessarily add a rule, prevent a bug, or aid maintenance. **Do not cure Primitive Obsession by creating wrappers mechanically.** Determine whether there is semantics, an invariant, an operation, or a boundary to protect before deciding to introduce an abstraction.

This lesson belongs to the **Primitive Obsession** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is to use context, tests, and maintenance signals to distinguish valuable wrapper types from wrappers that merely bloat the code. This judgment connects to other smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**: adding a new type must solve a verified problem rather than merely tidying up counts or surface appearance.

## 1. What Signal Is Primitive Obsession?

**Primitive Obsession** arises when an important business concept is represented solely by primitive values while its accompanying rules are scattered across multiple locations. For example:

- A monetary amount is just a **number**, revealing nothing about unit, currency, rounding, or valid range.
- A date range is two separate **string**s; callers compare them and handle timezones on their own.
- Order ID and customer ID are both **string**s, easily swapped when calling multi-argument functions of the same type.
- A discount rate is **0.1** in one place and **10** in another, even though both mean 10%.
- Order statuses are arbitrary strings, leading to typos and inconsistent handling branches.

These symptoms **may** indicate a missing domain language, a missing centrally guarded invariant, or duplicated validation logic. On the other hand, using a **number** in a function adding two numbers, a **boolean** for a true/false question, or a **string** for free-form text can be completely appropriate.

| Observation | Hypothesis to verify | Example evidence |
| --- | --- | --- |
| Multiple places check that an amount is non-negative | A shared monetary rule is being duplicated | Identical checks and error codes across flows; bugs where one place missed it |
| Many methods take two string identifiers | Risk of swapping IDs of two different entities | Bugs or tests for confusing **customerId** with **orderId** |
| All calculations just read a plain number | Creating a wrapper class may add no meaning | No dedicated rules, no cases treating the new type as a concept |
| A new class provides only **getValue()** | The abstraction may add only unwrapping steps | Callers constantly call the getter to perform primitive operations |

The count of **number/string/boolean** occurrences in a repository is not sufficient criteria to declare a code smell. What matters is **which responsibilities attach to those values, what real risks exist, and what the new abstraction will improve**.

## 2. What Is a Wrapper Type? What Can and Cannot It Do?

A *wrapper type* holds a value or group of values behind a named interface. There are several levels:

- **Type alias:** gives a new name to an existing type, aiding code readability or documentation without necessarily creating compile-time type distinction.
- **Branded/opaque type:** creates type distinction at the type-checking level to prevent mixing structurally identical values.
- **Value Object:** represents a concept by value, typically carrying invariants and meaningful operations, favoring immutability and value-based equality.
- **Domain Entity:** has business identity and lifecycle; it differs from a Value Object even though it may hold primitives.

Using the **class** keyword does not automatically create a true Value Object. Consider a class that merely stores a number:

~~~ts
class LineCount {
  constructor(public readonly value: number) {}
}

function printLineCount(count: LineCount): string {
  return String(count.value);
}
~~~

If **LineCount** is constructed once only to be printed in one place, has no domain rules, needs no distinction from other values, and forces callers to wrap and unwrap numbers constantly, it may be unnecessary abstraction cost. TypeScript's **readonly** also enforces only at type-checking time and does not freeze the object at runtime.

In this case:

~~~ts
function printLineCount(count: number): string {
  return String(count);
}
~~~

can be clearer and more fitting. Still, if the system constrains line counts to a valid range, performs specialized operations, or frequently confuses line counts with page counts, a dedicated named type can become worthwhile. **Evaluate based on semantics, not solely from type names.**

## 3. Four Valid Reasons That Can Justify a Wrapper Type

### 3.1. There Is a Distinct Domain Concept to Express

An amount of **100,000 VND** is not at all equivalent to **100,000 USD**. For logic that must protect currencies, a **Money** type can hold amount and unit, rejecting cross-currency addition or requiring explicit conversion rules.

Conversely, in a helper that simply sums array element counts, do not create **CountOfElements** if there is no additional meaning callers must understand.

### 3.2. There Are Invariants or Validity Conditions at Construction

**DateRange** can enforce **start ≤ end**; **DiscountPercent** can enforce integers from **0 to 100**; **PositiveQuantity** can enforce positive integers. When the same condition repeats in multiple places, centralizing validation in one place reduces bugs and avoids **Duplicate Code**.

Adding new validation, however, can **change program behavior**. Before moving validation into a wrapper type, confirm existing preconditions and how errors are reported to callers.

### 3.3. There Are Operations Belonging to the Value Itself

A **Money** type can define currency-aware addition, comparison, and rounding; **DateRange** can define overlap checks; **Dimensions** can compute volume in consistent units.

When such logic is used together in multiple places, placing it close to the data improves cohesion. If a class has only getters while all operations stay duplicated outside, reconsider the wrapper's benefit.

### 3.4. Preventing Mix-Ups Between Values Sharing the Same Storage Type

**OrderId** and **CustomerId** may both be strings while belonging to different identity domains. A type distinguished by the type system lets the compiler catch argument swaps, even without allocating a runtime object.

This is an important case: **a new type can add value through compile-time semantic distinction even without complex data validation**. Thus, the lesson title does not mean "create wrappers only when validation exists"; the right question is whether the new type brings **concrete meaning and protective benefit**.

## 4. Anti-Pattern Example: Wrapping Every Number in a Class

Consider a pagination flow:

~~~ts
class PageNumber {
  constructor(public readonly value: number) {}
}

class PageSize {
  constructor(public readonly value: number) {}
}

function slicePage<T>(
  items: readonly T[],
  page: PageNumber,
  size: PageSize
): T[] {
  const start = page.value * size.value;
  return items.slice(start, start + size.value);
}
~~~

This snippet does not prove **PageNumber** and **PageSize** are wrong. If they are system-wide canonical types with explicit rules (e.g., 0-based pages, sizes from 1 to 100), they can be helpful. Yet if this is just a small internal helper, neither class checks invariants nor owns operations, and call sites become **new PageNumber(2), new PageSize(20)**, we have added object kinds without proving benefit.

A simpler choice in a small scope:

~~~ts
function slicePage<T>(
  items: readonly T[],
  pageIndex: number,
  pageSize: number
): T[] {
  const start = pageIndex * pageSize;
  return items.slice(start, start + pageSize);
}
~~~

The name **pageIndex** expresses 0-based indexing far better than an ambiguous **page**. If the API already validates at the boundary and the helper receives only valid values, adding wrappers across every layer creates redundant conversion work. If many callers pass unvalidated external data directly, investigate again before keeping primitives.

The core issue is **which bug you want to prevent, which rule you want to centralize, and which responsibility you want to clarify**. Never measure quality by the number of "domain-wrapped" classes.

## 5. Main Example: `DiscountPercent` with Explicit Invariants and Operations

Suppose a system receives integer prices in VND and discount rates in **integer percentage points from 0 to 100**. In multiple places, developers previously confused **10** with **0.1** and duplicated rate checks. This is a well-founded case to consider **DiscountPercent**: the name distinguishes the scale, the factory centralizes the invariant, and the discount calculation lives with the same concept.

### 5.1. Existing Contract to Preserve

The function **payableAfterDiscount(priceVnd, discountPercent)** is assumed to follow this contract:

1. **priceVnd** is a non-negative safe integer within the supported numeric range.
2. **discountPercent** is an integer from **0** to **100**, representing *percentage points*, not a 0-to-1 ratio.
3. If price is invalid, the function throws **RangeError("INVALID_PRICE")**; if rate is invalid, it throws **RangeError("INVALID_DISCOUNT")**. Price is checked **before** rate.
4. The result is **Math.round(priceVnd * (100 - discountPercent) / 100)**, rounded once at the end.
5. The function mutates no state, performs no I/O, and does not alter arguments.

These rules form an **illustrative contract**, not a universal rule for every e-commerce platform. Using **number** here keeps focus on structure; real financial systems must evaluate precision, numeric limits, and specialized rounding rules.

### 5.2. Before Refactoring: Primitives with Rules Inside the Function

~~~ts
export function payableAfterDiscount(
  priceVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(priceVnd) || priceVnd < 0) {
    throw new RangeError("INVALID_PRICE");
  }
  if (
    !Number.isInteger(discountPercent) ||
    discountPercent < 0 ||
    discountPercent > 100
  ) {
    throw new RangeError("INVALID_DISCOUNT");
  }
  return Math.round(
    priceVnd * (100 - discountPercent) / 100
  );
}
~~~

If this is only **one small function** and validation is duplicated nowhere, creating a new class may not pay off. In this example, we assume the rate is used across multiple rules and protecting the scale is a confirmed need.

### 5.3. After Refactoring: Putting Invariant and Calculation into a Named Type

~~~ts
class DiscountPercent {
  #points: number;

  private constructor(points: number) {
    this.#points = points;
  }

  static from(points: number): DiscountPercent {
    if (
      !Number.isInteger(points) ||
      points < 0 ||
      points > 100
    ) {
      throw new RangeError("INVALID_DISCOUNT");
    }
    return new DiscountPercent(points);
  }

  applyTo(priceVnd: number): number {
    return Math.round(priceVnd * (100 - this.#points) / 100);
  }
}

// Existing public API remains unchanged.
export function payableAfterDiscount(
  priceVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(priceVnd) || priceVnd < 0) {
    throw new RangeError("INVALID_PRICE");
  }
  return DiscountPercent.from(discountPercent).applyTo(priceVnd);
}
~~~

The **from** method guarantees the rate stays in **0..100**. The **#points** field is private at JavaScript runtime, reducing the chance of external callers mutating a valid value after creation. The **applyTo** operation states the type's purpose clearly. This class is just an internal detail of the example; if exported to new consumers, its usage should be designed as an API with its own contract.

The refactored version still:

- Checks price before rate, keeping the original error type and error message.
- Keeps the public signature of two **number** parameters; callers do not have to construct new objects.
- Preserves the formula, operand order, and single rounding at the end.
- Changes no thresholds, data, or side effects.

**Conditional benefit:** if multiple other domain operations use this rate, moving them into **DiscountPercent** can reduce scattered logic. If the type is used in only one place and all operations are trivial, the cost of class creation, conversion, and extra checks may outweigh the value delivered.

### 5.4. Testing the Public Contract and Edge Cases

Using Vitest to run the exact same test suite against the before and after versions:

~~~ts
import { describe, expect, it } from "vitest";
import { payableAfterDiscount } from "./discount";

describe("payableAfterDiscount", () => {
  it("preserves results at 0% and 100%", () => {
    expect(payableAfterDiscount(500_000, 0)).toBe(500_000);
    expect(payableAfterDiscount(500_000, 100)).toBe(0);
  });

  it("applies percentage points and rounds at the end", () => {
    expect(payableAfterDiscount(199_995, 10)).toBe(179_996);
    expect(payableAfterDiscount(1, 50)).toBe(1);
  });

  it("rejects out-of-range and non-integer rates", () => {
    expect(() => payableAfterDiscount(1_000, -1))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
    expect(() => payableAfterDiscount(1_000, 101))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
    expect(() => payableAfterDiscount(1_000, 0.1))
      .toThrow(new RangeError("INVALID_DISCOUNT"));
  });

  it("preserves checking price before rate", () => {
    expect(() => payableAfterDiscount(-1, 101))
      .toThrow(new RangeError("INVALID_PRICE"));
  });

  it("rejects unsafe integer prices", () => {
    expect(() => payableAfterDiscount(Number.NaN, 10))
      .toThrow(new RangeError("INVALID_PRICE"));
    expect(() => payableAfterDiscount(Number.MAX_SAFE_INTEGER + 1, 10))
      .toThrow(new RangeError("INVALID_PRICE"));
  });
});
~~~

A test comparing only two versions against each other is insufficient: if both share the same wrong formula, they still produce matching results. Expectations **179,996**, **500,000**, and the error messages above rely on the independently documented contract. When working with legacy code, add characterization tests for critical actual behaviors and separate bug fixes from refactoring.

## 6. If You Only Need Compile-Time Type Safety, Do You Need a Class?

**Not always.** When order IDs and customer IDs are both strings, you can leverage TypeScript's *branded types* to prevent argument swaps without creating runtime objects:

~~~ts
declare const orderIdBrand: unique symbol;
declare const customerIdBrand: unique symbol;

type OrderId = string & {
  readonly [orderIdBrand]: true;
};

type CustomerId = string & {
  readonly [customerIdBrand]: true;
};

function findOrder(orderId: OrderId): void {
  // Look up order by normalized ID
}

function parseOrderId(raw: string): OrderId {
  if (!raw.startsWith("ORD-")) {
    throw new Error("INVALID_ORDER_ID");
  }
  return raw as OrderId;
}

const orderId = parseOrderId("ORD-123");
findOrder(orderId);
~~~

Here, **OrderId** and **CustomerId** are structurally distinct during type checking, while remaining plain strings at runtime. TypeScript catches a **CustomerId** passed where **OrderId** is expected when data is properly typed. However:

- Branded types protect only at **compile time** and perform no runtime checks by themselves.
- Casts like **as OrderId**, **any** values, direct JavaScript callers, or unparsed inputs can still bypass type checking.
- **parseOrderId** above checks only a simple illustrative rule; real systems must use agreed formats and trusted sources.
- You do not need to brand every string. Pick value domains with real swap risk and significant impact.

If a value needs specialized behavior, runtime-protected immutability, or complex interactions, a true Value Object may fit better than a brand. Conversely, branding clarifies semantics at zero runtime cost when your project's type-checking ecosystem enforces it.

## 7. Options Between Primitives and Value Objects

Before creating a wrapper, compare these intervention levels:

| Option | When to consider | Limitations |
| --- | --- | --- |
| **Keep primitive, rename more clearly** | Simple meaning, low risk, e.g., **timeoutMs** instead of **timeout** | Compiler still allows mixing multiple **number**s of the same role |
| **Type alias** | Expressing intent in signatures or documentation | In TypeScript, an alias of **number** stays compatible with **number**, adding no constraint |
| **Union/enum** | Finite set of valid values: **"PENDING" \| "PAID" \| "CANCELED"** | Does not replace complex invariants or business state transitions |
| **Branded/opaque type** | Domains share storage type yet need compile-time distinction | Does not validate at runtime; adds casting/typing boilerplate |
| **Validation function/constructor at boundary** | Verify input once before passing deeper | Passing raw values widely still leaves readers unsure whether validation occurred |
| **Value Object** | Shared invariants, operations, and semantics used as a concept | Adds objects, APIs, and mapping overhead; requires equality/serialization design |
| **Add no new type** | No evidence of risk or abstraction benefit yet | Document rationale and revisit when requirements change |

A name like **PriceVnd** sometimes already resolves missing-unit ambiguity; you do not necessarily need a single-field **PriceVnd** class. If the system later needs currency-safe addition, non-negativity guards, and unified rounding, you can evolve toward a Value Object.

### Distinguishing a Value Object from a "Data Bag"

A multi-field type grouped merely because fields travel together is not necessarily a meaningful Value Object. For example, a **RequestContext** holding a logger, database, request ID, pricing policy, and locale may serve as a task context, yet is not an immutable domain value meant for value-based equality. Never use the term "Value Object" to legitimize an arbitrary object.

## 8. The Cost of Meaningless Wrappers

A getter-only wrapper can carry concrete costs:

1. **More conversion sites:** callers box a **number**, helpers unbox it, and mappers re-wrap it when producing JSON. Tracing a data flow gets longer.
2. **Higher coupling:** many modules import the new type just for a simple value; renaming or changing the wrapper's constructor ripples across layers.
3. **Equality confusion:** two newly constructed objects holding the same value are not equal under JavaScript's **===** operator by default.
4. **Serialization risks:** an API **number** can accidentally become an object with a **value** field if the wrapper is serialized directly.
5. **Framework friction:** ORMs, serializers, forms, schemas, or math libraries may require adapters instead of accepting primitive values.
6. **Masking responsibilities:** a large class may look more "domain-driven" with lots of wrappers while checks and rules stay scattered outside.

JavaScript example:

~~~ts
class CountBox {
  constructor(readonly value: number) {}
}

const a = new CountBox(5);
const b = new CountBox(5);

console.log(a === b); // false: two distinct object references
console.log(a.value === b.value); // true: same primitive value
~~~

If the domain requires **value equality**, the Value Object must provide or use an appropriate comparison mechanism and define which fields determine equality. Do not assume wrapping a **number** in a class automatically grants value-comparison semantics.

### Serialization Contracts Can Break Even When Arithmetic Does Not Change

Suppose before extracting types, a DTO emits:

~~~json
{
  "orderId": "ORD-10",
  "amountVnd": 150000
}
~~~

If a **MoneyVnd** object is assigned directly to **amountVnd**, the JSON may turn into an object or drop expected fields depending on serialization behavior. Clients can break even though amount calculation did not change. When using internal Value Objects, map explicitly at boundaries:

~~~ts
type InvoiceDto = {
  orderId: string;
  amountVnd: number;
};

type MoneyVnd = Readonly<{ value: number }>;

function toDto(
  invoice: { orderId: string; amount: MoneyVnd }
): InvoiceDto {
  return {
    orderId: invoice.orderId,
    amountVnd: invoice.amount.value,
  };
}
~~~

Here **MoneyVnd** is merely an illustrative mapping type, not a full Value Object. What must be preserved are **the JSON keys and value types consumers rely on**. Any decision to change public DTO shape must be managed as a contract change.

## 9. Diagnosing with Context, Tests, and Metrics

To decide whether a primitive needs an abstraction, start with a concrete hypothesis:

> Discount rates passed as raw **number** across many places are causing scale bugs and inconsistent validation. If true, bug history, tests, and call sites will show **0.1** confused with **10** or divergent validation checks. If calculations are simple, single-use, and confirmed free of similar risk, creating a wrapper class may not be justified.

A diagnostic table:

| Question | Evidence to inspect | Impact on decision |
| --- | --- | --- |
| Does the value have its own domain concept? | Requirements docs, domain names, how teams refer to the value | A named type can help if it clarifies the contract |
| Are invariants duplicated? | Validation in APIs, services, domain, tests, and bug fixes | If yes, consider centralizing invariants |
| Are there specialized operations? | Calculations, comparisons, unit conversions, rounding | A Value Object can keep data and behavior together |
| Are same-type values often swapped? | Bug history, reviewer comments, multi-argument same-type signatures | Branded types or value types can prevent this error class |
| How many callers must wrap/unwrap? | Data-flow diagrams, mapper count, imports, and test mocks | High overhead for little gain favors keeping primitives |
| Does any public contract change? | API schemas, DB, events, serialization, and consumers | Needs adapters/migrations—never silently alter wire formats |
| Is there a simpler option? | Renaming, type aliases, enums, validation helpers, small functions | Prefer the solution matching verified risk |

Supporting metrics can include **count of duplicated validation sites**, **unit/type mix-up bugs**, **edit sites when a rule changes**, **time to understand call sites**, **coupling added by the new type**, and **adapters existing solely to box/unbox data**. Metrics must be read in context; fewer lines of code or more classes do not prove better design on their own.

### When Should You Hold Off on Refactoring?

If a value travels inside one small function, has a clear name, carries no dedicated rules, cannot be confused with another value, and imposes no significant change cost, **keeping the primitive is a well-founded decision**. Record the condition to revisit—for example, when a shared validation rule emerges or a new consumer must distinguish value domains.

## 10. Preserving Behavior When Replacing Primitives with Value Objects

A successful refactoring preserves what callers are promised:

- **Input domain and validation:** do not silently tighten, loosen, or reorder error checks.
- **Calculation results:** units, thresholds, precision, operation order, and rounding rules.
- **Signatures/APIs:** callers outside the repository may still depend on old types and call patterns.
- **Data and serialization:** JSON, events, DB columns, or stored records must not shift shape unintentionally.
- **Side effects and lifecycle:** constructing new objects may affect identity, caches, observers, or dependency injection if the system relies on them.
- **Committed performance:** extra object allocations may affect critical paths; measure under realistic load if performance budgets exist.

A practical workflow:

~~~text
Identify primitive suspected of causing bugs
                 |
                 v
State concept + invariant or risk
                 |
                 v
Verify callers, requirements, tests, and history
                 |
          +------+------+
          |             |
     No clear gain   Evidence found
          |             |
    Keep primitive      v
                 Choose abstraction level
                 (name, alias, brand, VO)
                          |
                          v
                  Write contract tests
                          |
                          v
                  Refactor in one small step
                          |
                          v
                  Compare before/after
~~~

If the new value needs stricter checks or business requirements change, handle the **validation change** as a separate step with its own specification and new tests. When transitioning public APIs, keep adapters with legacy signatures during migration.

## 11. How Does Primitive Obsession Relate to Other Code Smells?

| Code smell | Possible connection | Avoid mechanical fixes |
| --- | --- | --- |
| **Long Method** | A function repeatedly validates, converts units, and computes over primitives | Creating getter-only wrappers while leaving all responsibilities in the function |
| **Large Class** | Class concentrates many rules for money, dates, and identifiers | Spawning dozens of classes just to lower primitive field count without separating responsibilities |
| **Duplicate Code** | Rules checking rates, units, or formats are copied | Extracting shared validation when cases truly share the same contract |
| **Feature Envy** | A method repeatedly reads properties of a domain value elsewhere | Moving logic onto a data type without reviewing rule ownership and coupling |
| **Shotgun Surgery** | Changing one validity threshold requires editing many validators and callers | Replacing all primitives with one shared GodValueObject across unrelated concepts |

Value Objects can reduce certain smells, yet can also introduce new smells when poorly designed. For instance, unrelated modules depending on a single **CommonValue** holding options for every domain cause small changes to ripple widely. That signals poorly defined responsibilities.

## 12. Practice Scenarios

### Scenario A — Customer ID and Order ID

Two functions accept **customerId: string** and **orderId: string**; the system previously suffered swapped-argument bugs, yet has no special behavior beyond storing and looking up IDs.

**Question:** Do you need two classes each holding one **value** field?

**Hint:** The argument-swapping risk is real, so type distinction is needed. In TypeScript, branded types and boundary parsers solve this without runtime object allocations. A getter-only class may add little benefit; weigh validation needs, serialization, frameworks, and API compatibility.

### Scenario B — Report Date Range

Callers repeatedly pass **startDate** after **endDate**, and each service checks the relationship differently and returns different errors.

**Question:** How can a **DateRange** type help?

**Hint:** There is a clear domain concept and invariant. A factory can check date ordering, and methods like **contains()** or **overlaps()** belong naturally with the value. Still, clarify whether dates are instants or calendar dates, timezones, inclusive/exclusive boundary conditions, error types, and serialization before changing contracts.

### Scenario C — Retry Count

An internal helper takes **retryCount: number** and only writes it to logs. All callers already validate inputs at the boundary; no domain rules or past bugs exist.

**Question:** Should you create a **RetryCount** class with a getter and constructor?

**Hint:** No clear benefit is visible yet. Keeping **number** with a specific name can be simpler. If the system later defines value bounds, backoff calculation, or needs to distinguish **maxAttempts** from attempts made, re-evaluate the abstraction using new evidence.

### Scenario D — Money in a Multi-Currency System

The team uses **number** for amounts, with each service assuming a unit on its own. Some flows added VND amounts to USD values after skipping conversion.

**Question:** Is this an appropriate place for a **Money** Value Object?

**Hint:** There is a clear business risk. A money type can store amount and currency, restrict addition to matching units, and require explicit conversion. Choose an appropriate numeric representation, rounding rules, and exchange-rate handling. Never simply create **class Money { value: number }** and continue adding freely.

### Scenario E — API Returning a Number

A public API returns **amountVnd: number**; the team wants to change the field to a **MoneyVnd** object while introducing internal domain types.

**Question:** Why does this risk breaking the contract? Is there a compatible approach?

**Hint:** Consumers may add, compare, or display the numeric value directly. If JSON turns into an object, old clients can fail. Map at the boundary to continue emitting **amountVnd: number**, or manage an intentional schema change with versioning/migration when genuinely needed.

## 13. Checklist Before Creating a Wrapper Type

1. **Meaning:** Can I explain which domain concept the new type represents that a variable name alone cannot express?
2. **Evidence:** What bug, duplicated validation, domain mix-up, or maintenance pain needs solving?
3. **Invariants:** Is there a validity rule important enough to guard in one place? Does the new type alter committed error handling?
4. **Behavior:** Are there meaningful operations belonging to the value, or does the type only add getters/setters?
5. **Type-system benefit:** If only compile-time domain distinction is needed, are type aliases/brands/unions sufficient?
6. **Scope:** How many callers, mappers, serializers, and frameworks must adapt to the wrapper?
7. **Contracts:** Are public signatures, JSON, events, DBs, results, errors, and precision preserved?
8. **Post-change benefit:** Does it reduce real bugs or change risk, or merely increase class count and reduce primitive count?
9. **Alternatives:** Could renaming, extracting functions, centralizing validation, enums, or leaving it as is solve the problem at lower cost?

## Key Takeaways

- **Primitive Obsession is a signal to investigate**, not a rule that every **string**, **number**, or **boolean** needs a wrapper class.
- **A wrapper type adds value when it protects semantics, invariants, operations, or domain distinction.** A wrapper holding only **value** does not necessarily improve design.
- **Choose a proportional level of abstraction**: clear names, aliases, unions, branded types, validation functions, or Value Objects depending on real risk and need.
- **Preserve contracts during refactoring**: especially validation, error ordering, calculations, serialization, and existing caller APIs.
- **Rely on context, tests, and maintenance signals** to decide between creating a new type and keeping primitives. Avoid curing a code smell with an abstraction that creates unnecessary coupling and conversion churn.

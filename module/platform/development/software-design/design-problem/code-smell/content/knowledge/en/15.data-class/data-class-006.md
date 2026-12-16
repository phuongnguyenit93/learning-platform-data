# Evaluating Immutable Data Models and Functional Organization

An **OrderData** class contains public fields, getters/setters, and almost no behavior. Several other services access those fields to validate quantities, calculate prices, and change status. Upon review, the team deems it a **Data Class** and wants to move every calculation into methods on the class.

Yet another team intentionally uses **immutable data records** paired with **pure functions**: data expresses state, functions in a domain module express rules, and the orchestration layer handles only I/O. In that design, a record without methods **does not mean lacking responsibility**. Rules still have an owner, are easy to test, and never mutate input data.

Two situations can look identical when counting methods alone. Therefore, when encountering a **Data Class**, the question is not “does the class have enough methods yet?”, but **“Are invariants, decisions, and data ownership clearly expressed and protected at the right boundaries?”**

This lesson belongs to the **Data Class** chapter of the Code Smell module. We will distinguish the risk of pushing behavior outside data from functional immutable designs, evaluate using context, tests, and metrics, and select appropriate refactorings rather than applying **Move Method** or **Extract Class** mechanically.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **suspicious Data Class** from **DTOs**, immutable records, snapshots, events, and functional domain models.
2. Recognize signs of leaking invariants: fields freely mutable, multiple callers duplicating rules, or a business calculation implemented in many places.
3. Design pure functions that accept data and return results or new states without mutating input arguments.
4. Understand the limitations of **Readonly**, **Object.freeze**, structural typing, and immutable data in TypeScript/JavaScript.
5. Choose among **immutable model + domain functions**, **value objects with methods**, or **lifecycle-managing aggregates** based on actual requirements.
6. Verify refactorings with tests covering invariants, boundary values, data mapping, side effects, and external contracts.

## 1. Data Class Is a Diagnostic Signal, Not a Ban on Pure Data

**Data Class** typically describes a class with many fields or getters/setters while meaningful behavior sits in other classes. Dangerous symptoms appear when any caller can **freely mutate fields** and **independently define how to interpret** them. A rule change can force multiple services to change together, causing Duplicate Code or Shotgun Surgery.

However, a **data-only structure** can be a completely intentional choice:

| Structure | Typical purpose | Does it need business methods? |
| --- | --- | --- |
| **DTO (Data Transfer Object)** | Transfer data across APIs, messages, or layers. | Usually no; it serves the data-transfer contract. |
| **Read model / projection** | Hold data optimized for queries, reports, or display. | Not necessarily; it usually makes no business decisions. |
| **Event / snapshot** | Record what occurred or state at a point in time. | Usually treated as immutable data, not a flow-control object. |
| **Immutable record of a functional domain** | Express state cleanly for pure functions to process. | May have no methods; rules live in named functions/modules. |
| **Mutable entity with only setters** | Represents domain state yet allows arbitrary caller mutation. | Suspicious if invariants and state transitions are scattered. |
| **Value object** | Protects units, invariants, and meaningful operations. | May have methods, or be modeled with factories + pure functions. |

A structure can contain **zero methods** and still fulfill its architectural role properly. Conversely, adding dozens of getters, setters, **toString**, or helpers to a class does not cure a Data Class if **business decisions still lack an owner**.

### 1.1. Two Questions Before Labeling a Smell

**Question A: Is this object designed to hold data or to guard behavior?**

If it is a DTO describing a partner's JSON payload, having no domain behavior can be right. If it is an **Order** and every caller directly mutates **status**, **total**, or **paidAt**, investigate whether business invariants are left unguarded.

**Question B: If a rule changes, where do you edit?**

If a pure function **cartSubtotalVnd** owns subtotal calculation and all flows call it, ownership can be clear even if **Cart** has no methods. If APIs, jobs, and screens each multiply **unitPrice × quantity** themselves, behavior is scattered and risks drifting.

**Do not judge solely by dot-notation syntax.** **cart.subtotal()** and **subtotalVnd(cart)** can express the same responsibility if contracts, immutability, and usage are properly controlled.

## 2. Distinguishing Misplaced Behavior from Functional Models

In a *rich domain model* OOP design, state and related behavior usually reside on the same object. In a *functional domain* model, data can be separated from functions while still **living inside one cohesive module/policy**, with explicit data flow and no hidden mutations.

Both approaches can work well. The difference is not “how many classes exist,” but how well they uphold these principles:

- **Invariants are protected:** invalid states cannot be created or maintained through valid APIs.
- **Rules have an owner:** changing a policy does not require editing uncontrolled copies.
- **Data flow is explicit:** who provides inputs, who receives outputs, and when side effects occur.
- **Testable:** critical logic can be tested without booting the entire infrastructure.
- **Stable semantics:** names, units, statuses, and results accurately reflect the business domain.

### 2.1. Comparing Three Organizational Approaches

| Criterion | Abused mutable Data Class | Immutable data + pure functions | Rich domain object/aggregate |
| --- | --- | --- | --- |
| State | Callers can typically mutate directly. | Never mutates original; returns new value. | Encapsulated, changed through valid actions. |
| Business rules | Scattered across services, helpers, callers. | In clearly named domain functions/modules. | In methods or policies interacting with the aggregate. |
| Reason to change | Hard to locate, may require editing many places. | Clear when functions are organized by concept. | Clear when the object has cohesive responsibility. |
| Testing | Often requires heavy state setup or mocks. | Pure functions are easy to table-test with data. | State transitions and invariants testable on the object. |
| Specific risks | Setters break invariants, duplicated behavior. | Bypassed factories, deeply nested mutable references, I/O leaking into functions. | Bloated aggregates, infrastructure coupling, hard-to-trace state mutations. |
| Best fit | Not a design target. | Calculations/data transformations and value-representable state. | Identity, lifecycle, and strict transition constraints. |

A DTO may still be typed as **mutable** due to a framework or serializer, yet that does not prove the domain permits arbitrary changes. DTO–domain boundaries must be distinguished and enforced.

## 3. Running Example: Shopping Cart and Scattered Rules

Suppose a retail application has rules within this lesson's scope:

- A cart line consists of **sku**, **unitPriceVnd**, and **quantity**.
- **sku** must be a non-blank string, unique within the cart.
- **unitPriceVnd** is a non-negative safe integer; **quantity** is a safe integer greater than 0.
- Cart total is the sum of **unitPriceVnd × quantity** and must remain representable as a safe integer.
- An empty cart has a total of **0 VND**.
- When adding a line or changing quantity, the **previous state** must remain intact for comparison or continued use.

These rules are **illustrative assumptions**. In real products, unit prices may need a Money value object, SKUs may have normalization rules, a cart may allow the same SKU across multiple lines for product variants, and price verification must re-run at checkout. Cross-check specifications before refactoring.

### 3.1. Mutable Version with Exposed Data Fields

~~~typescript
type MutableCartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

class CartData {
  lines: MutableCartLine[] = [];
}

function addCartLineMutable(
  cart: CartData,
  line: MutableCartLine
): void {
  cart.lines.push(line);
}

function calculateTotalInCheckout(cart: CartData): number {
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function calculateTotalInReport(cart: CartData): number {
  // Another place independently computes the same rule.
  let total = 0;

  for (const line of cart.lines) {
    total += line.unitPriceVnd * line.quantity;
  }

  return total;
}
~~~

These functions may produce identical numbers for simple inputs, yet **no boundary protects the data**. A caller can append negative quantities or mutate prices directly:

~~~typescript
const cart = new CartData();

addCartLineMutable(cart, {
  sku: "BOOK-1",
  unitPriceVnd: 90_000,
  quantity: 2
});

cart.lines[0].quantity = -100; // Not prevented by CartData.
cart.lines.push({
  sku: "BOOK-1",
  unitPriceVnd: Number.NaN,
  quantity: 1
});
~~~

The issue is not merely **CartData having few methods**. The issues are:

1. **Invariants** sit outside the object or go completely unchecked.
2. **Callers** can construct invalid states.
3. **The total calculation rule** has copies that can diverge.
4. **Update behavior** leaves unclear whether the original object is mutated.

This case is a candidate for improvement. Yet multiple reasonable solutions exist; there is no rule forcing every function to become a method on **CartData**.

## 4. Redesigning into Immutable Data and Domain Functions

We choose a functional-style design: **Cart** is a read-only data record, while **createCart**, **addCartLine**, **changeCartLineQuantity**, and **cartSubtotalVnd** are named functions owned together by a cart module.

The goal of this example is **never mutating input data** and ensuring all provided operations produce a valid cart. To illustrate runtime safety, the factory copies and freezes objects in a structure containing only primitive leaf fields.

### 4.1. Data and Factory with Invariant Validation

~~~typescript
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  lines: ReadonlyArray<CartLine>;
}>;

function createCart(lines: ReadonlyArray<CartLine> = []): Cart {
  const seenSkus = new Set<string>();
  let totalVnd = 0;

  for (const line of lines) {
    if (typeof line.sku !== "string" ||
        line.sku.trim() === "") {
      throw new Error("INVALID_SKU");
    }

    if (seenSkus.has(line.sku)) {
      throw new Error("DUPLICATE_SKU");
    }
    seenSkus.add(line.sku);

    if (!Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0) {
      throw new RangeError("INVALID_UNIT_PRICE_VND");
    }

    if (!Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      throw new RangeError("INVALID_CART_QUANTITY");
    }

    const lineTotal = line.unitPriceVnd * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new RangeError("CART_TOTAL_OVERFLOW");
    }

    totalVnd += lineTotal;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new RangeError("CART_TOTAL_OVERFLOW");
    }
  }

  const frozenLines = Object.freeze(
    lines.map(line => Object.freeze({ ...line }))
  );

  return Object.freeze({ lines: frozenLines });
}
~~~

The factory checks **every line, SKU uniqueness, and safe totals** before returning data. In this example, the structure has fixed depth: Cart contains an array of CartLine, and each line contains only **string/number**. Copying and freezing both the array and each line produces a frozen value graph within the declared structure.

**Do not assume Object.freeze automatically deep-freezes any object.** It freezes only the direct object passed to it. Here we explicitly call **Object.freeze** on each line before freezing the array and Cart. If CartLine held nested objects, Dates, or Maps, this alone would not suffice to guarantee runtime immutability inside.

This snippet also assumes inputs are typed as TypeScript **CartLine**. When receiving **unknown** data from HTTP/JSON, verify that values are valid objects with properly typed fields before calling the factory; accessing **line.sku** on null would raise a technical error instead of the desired business error.

### 4.2. Adding a Line Returns a New Cart

~~~typescript
function addCartLine(
  cart: Cart,
  newLine: CartLine
): Cart {
  return createCart([...cart.lines, newLine]);
}
~~~

The function **does not call push**, does not mutate **cart.lines**, and stores no mutation in global state. It builds a new input array and lets the factory re-validate the entire state.

The benefit of this simple approach is keeping invariants centralized in the factory. In exchange, each update pays the cost of **iterating and copying** proportional to cart size; this trade-off is acceptable for many small shopping carts, though you should not assume it is optimal for massive datasets.

### 4.3. Changing Quantity Returns a New State

~~~typescript
function changeCartLineQuantity(
  cart: Cart,
  sku: string,
  newQuantity: number
): Cart {
  const exists = cart.lines.some(
    line => line.sku === sku
  );

  if (!exists) {
    throw new Error("CART_LINE_NOT_FOUND");
  }

  const nextLines = cart.lines.map(line =>
    line.sku === sku
      ? { ...line, quantity: newQuantity }
      : line
  );

  return createCart(nextLines);
}
~~~

The newly returned structure alters only the quantity of the line matching the SKU. The factory remains responsible for checking **positive integer quantities**, safe totals, and all other invariants; there is no need to duplicate that logic in every update function.

**Error ordering** in this example is: if the SKU does not exist, throw **CART_LINE_NOT_FOUND** before checking quantity. If business rules require validating quantity first, that is a different contract to align on. Do not accidentally change ordering during refactoring.

### 4.4. Total Calculation Is a Pure Function

~~~typescript
function cartSubtotalVnd(cart: Cart): number {
  return cart.lines.reduce(
    (total, line) =>
      total + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

Within the scope where **Cart is created via createCart** without bypassing checks, the factory has already confirmed that all products and sums are safe integers. Thus this calculation can safely consume the guaranteed data.

**Important limitation:** type **Cart** is currently a TypeScript structural type. Another caller can still construct a structurally compatible object without calling **createCart**. To guarantee only validated Carts circulate codebase-wide, use a branded type exported only from the module, a class with a private constructor, or boundary validation APIs. This sample design **does not by itself block every unsafe cast or untyped JavaScript call**.

### 4.5. Testing Before and After States

~~~typescript
const empty = createCart();

const withBook = addCartLine(empty, {
  sku: "BOOK-1",
  unitPriceVnd: 90_000,
  quantity: 2
});

const withPen = addCartLine(withBook, {
  sku: "PEN-1",
  unitPriceVnd: 12_500,
  quantity: 1
});

const updated = changeCartLineQuantity(
  withPen,
  "BOOK-1",
  3
);

console.log(cartSubtotalVnd(empty));    // 0
console.log(cartSubtotalVnd(withBook)); // 180000
console.log(cartSubtotalVnd(withPen));  // 192500
console.log(cartSubtotalVnd(updated));  // 282500
~~~

Each variable represents a **snapshot**. Creating **updated** does not alter **withPen**, **withBook**, or **empty**. This property is helpful for tests, undo/redo, audit logs, or data pipelines, though not a reason to use immutable models in every system.

## 5. “No Methods” Does Not Mean “Missing Domain Behavior”

A common Data Class misconception is seeing **Cart** with just one **lines** field and concluding “we must Move Method into Cart.” In the design above:

- **createCart** owns the conditions for valid state creation.
- **addCartLine** owns the intent of adding a line.
- **changeCartLineQuantity** owns the intent of changing quantity.
- **cartSubtotalVnd** owns the subtotal formula.
- Functions sit together in **a clearly named domain module** with a constrained public API.

Thus, behavior is not **lost**; it is merely expressed as **functions accepting state** rather than **methods on state**. To judge the design, evaluate whether functions are cohesive, share a contract, and are used consistently.

### 5.1. Distinguishing Two Superficially Similar Patterns

**Pattern A: Risky “Anemic Model”**

~~~typescript
function checkout(cart: CartData): number {
  // Computes total independently at checkout.
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function generateInvoice(cart: CartData): number {
  // Computes total again independently during invoice generation.
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

Both places interpret the data themselves; the same rule can drift apart. If setters also permit negative prices, the harm becomes even clearer. The problem is **lacking an owner for rules and invariants**, not lacking method syntax.

**Pattern B: Owned “Functional Core”**

~~~typescript
function checkoutSubtotal(cart: Cart): number {
  return cartSubtotalVnd(cart);
}

function invoiceSubtotal(cart: Cart): number {
  return cartSubtotalVnd(cart);
}
~~~

Both callers use the same calculation defined in the domain module. In real code, wrappers like **checkoutSubtotal** and **invoiceSubtotal** may not be needed if they merely delegate without protecting separate contracts; this example simply illustrates usage boundaries.

**Evaluation rule:** if a decision is implemented in one clearly named, tested location, there is no mandatory need to convert it into a method.

### 5.2. When Is a Behavior-Rich Class More Reasonable?

If an object has **identity**, must manage a **state lifecycle**, or must uphold invariants spanning multiple operations, methods encapsulated inside an entity/aggregate can help constrain invalid state transitions.

For instance, an **OrderAggregate** may allow **confirm()** only when the order is DRAFT and has line items; **cancel()** follows different rules after confirmation. Allowing callers to construct arbitrary **{status: "CONFIRMED"}** records can break invariants without a controlled transition API.

Even when choosing an immutable state machine returning a new Order, you must still own transition rules and guard concurrent updates at the storage layer. **Pure functions do not replace transactions, locking, or idempotency.**

## 6. Technical Limits of “Immutability” in TypeScript/JavaScript

**Immutability** exists at multiple levels. Failing to distinguish them leads to the false assumption that “adding Readonly is enough.”

### 6.1. Readonly Is a Type-Check Barrier, Not Runtime Protection

~~~typescript
type Shipment = Readonly<{
  carrierId: string;
  deliveredAtMs: number | null;
}>;

const shipment: Shipment = {
  carrierId: "carrier-1",
  deliveredAtMs: null
};

// TypeScript blocks ordinary assignment:
// shipment.carrierId = "carrier-2";
~~~

When fully type-checked, **Readonly** restricts property assignments. Yet the JavaScript runtime does not freeze the object; code using **any**, unsafe casts, or plain JavaScript can still modify the data.

**ReadonlyArray** is likewise a type-level guard and does not stop another mutable reference from calling **push**.

### 6.2. Object.freeze Only Freezes Shallowly

~~~typescript
const raw = {
  line: { quantity: 2 }
};

Object.freeze(raw);

// This can still mutate the nested object inside:
raw.line.quantity = 3;
~~~

**Object.freeze(raw)** freezes only direct properties of **raw**. **raw.line** is a separate object and remains unfrozen. Deep freezing must account for actual data structures, including reference cycles and special object types.

In the Cart example, each CartLine is copied and frozen, the array is frozen, and finally Cart is frozen; all leaf fields are primitives. Thus we protect that specific graph without claiming a universal deep-freeze algorithm for arbitrary data.

### 6.3. Date, Map, and Objects with Internal State

A **Date** has mutating methods like **setTime**. Calling Object.freeze on a Date does not prevent those methods from altering internal time state. **Map** and **Set** also have operations mutating internal storage that ordinary freezing does not convert into persistent collections.

Therefore, if an immutable record needs a timestamp, store validated **epoch milliseconds** or standardized time strings per contract instead of mutable Date references. If Date/Map/Set are used, use copying, wrappers, or suitable data structures.

### 6.4. Structural Typing Can Bypass Factories

~~~typescript
const notValidated: Cart = {
  lines: [{
    sku: "",
    unitPriceVnd: -10,
    quantity: 0
  }]
};
~~~

In shape, this object matches the declared **Cart** yet violates business invariants. This shows that **Readonly** and **factories** provide strong guarantees only when callers actually use the intended API.

You can strengthen barriers by **not exporting raw data types for direct construction**, using classes with private constructors, branded types constructible only by factories, or enforcing parsers at boundaries. Never claim type checks can replace runtime validation at HTTP/JSON boundaries.

### 6.5. Immutability Has Costs

Creating new state can require:

- Copying arrays, maps, or objects, increasing allocations.
- Re-checking invariants, potentially repeating work on large datasets.
- Managing many snapshots if retaining long histories.
- Applying **structural sharing** or persistent data structures to reduce cost when needed.

For small shopping carts, full copying is easy to understand and good enough. For structures with millions of elements updated continuously, measure actual performance, pick appropriate data structures, and watch for mutable reference sharing risks. **Immutable is neither inherently faster nor inherently too slow to use.**

## 7. Functional Core and Imperative Shell: Where Does I/O Go?

An immutable model shines when cleanly divided into:

- **Functional core:** functions computing and transforming state from explicit inputs, without calling HTTP, databases, system clocks, or notifications.
- **Imperative shell:** orchestration reading data, fetching current time, calling domain functions, saving results, and executing side effects.

Simple example:

~~~typescript
type CartRepository = {
  saveSnapshot: (cart: Cart) => Promise<void>;
};

async function addLineAndSave(
  previous: Cart,
  line: CartLine,
  repository: CartRepository
): Promise<Cart> {
  const next = addCartLine(previous, line);
  await repository.saveSnapshot(next);
  return next;
}
~~~

**addCartLine** is a pure transformation from old state to new state. **addLineAndSave** is orchestration with side effects, handling storage errors and repository contracts. If saving fails, the function rejects; the example omits retries or transaction management.

In a real system, if multiple requests concurrently add lines to a cart in the database, two requests can read the same snapshot and overwrite each other. **An immutable Cart does not prevent lost updates on its own.** Versioning, conditional updates, transactions, optimistic concurrency, or equivalent storage mechanisms are needed based on business requirements.

### 7.1. Responsibility Separation Diagram

~~~mermaid
flowchart TD
  API["HTTP / Job / UI"] --> PARSE["Parse & validate input"]
  PARSE --> APP["Application service"]
  APP --> CORE["Functional core: Cart + domain functions"]
  CORE --> APP
  APP --> DB["Repository / transaction"]
  APP --> EVENT["Event / notification"]
~~~

This boundary does not mean every system must follow pure functional programming. It is a way to **reduce coupling between domain rules and infrastructure** so testing and policy changes become clearer.

### 7.2. Do Not Put Context-Dependent Decisions into Pure Data Structures

A shopping cart knows **its price total from recorded unit prices**, yet checking **live inventory**, **active promotions**, or **item purchase eligibility** depends on changing external data.

Do not add **isInStock()** to Cart if that method queries the database while the cart is defined as a pure immutable value. An **InventoryPolicy** or application service can check fresh data at the time of operation while ensuring consistency during stock reservation.

**Internal invariants** and **rules relying on external systems** must be separated by ownership, even though both read cart data.

## 8. When Is a Data Class Truly Worth Refactoring?

The signals below are generally stronger than getter/setter count:

| Signal | Why suspicious | Needs verification |
| --- | --- | --- |
| Multiple callers directly assign critical domain fields. | Can bypass invariants or valid state transitions. | Are there tests for invalid update paths? |
| Services compute the same decision from a group of fields. | Rule is duplicated and may drift over time. | Do the expressions truly follow the same policy? |
| Fields are exposed and callers interpret their meaning themselves. | Unclear conceptual boundaries; possible Feature Envy. | Is the caller a legitimate adapter/presenter? |
| Changing one invariant requires editing many places. | Sign of Shotgun Surgery or missing owner. | Do those places share the same reason to change? |
| Data is serialized and reconstructed without validation. | Objects in invalid states can enter the domain. | Where do parsing and runtime validation happen? |
| Business tests force mocking many services to compute one pure number. | Logic may be mixed with I/O. | Can a pure function with a clear contract be extracted? |
| Units or roles are guessed only from short variable names. | Easy to confuse money/currency, timestamp/duration. | Would a value object or unit-qualified name add real value? |

Before refactoring, determine **actual responsibilities**. An external DTO may intentionally skip domain policy validation; that responsibility sits at the parser or domain boundary. Cramming **calculateShippingFee** into an HTTP DTO mixes the transport layer with the business layer.

## 9. Choose Techniques by Root Cause, Not Smell Label

| Confirmed situation | Potentially suitable option | Risk when applied mechanically |
| --- | --- | --- |
| Mutable fields let callers break invariants. | **Encapsulate Field**, factory, and valid update operations; or immutable model. | Creating getters/setters alone still allows invalid values. |
| Multiple places compute the same formula from a data object. | **Extract Function** into domain module, or **Move Method** into value object. | Accidentally merging two policies with different contexts. |
| A group of fields always travels together and shares invariants. | **Introduce Parameter Object / Extract Class / Value Object**. | Creating a big data bag while rules stay scattered. |
| Complex lifecycle state transitions. | Behavior-rich entity/aggregate or pure state machine. | Letting callers construct arbitrary states, ignoring concurrency. |
| Data model is already a DTO/snapshot. | **Keep data-only**, enforce contracts in adapters. | Pushing domain logic into DTOs and tying architecture to wrong layers. |
| Functional-style module has immutable state and pure functions. | **Keep functional organization** if rule ownership is clear. | Moving functions into class methods solely to chase “rich domain.” |
| Class is too large, carrying many reasons to change. | Split responsibilities into appropriate modules/policies/aggregates. | Stuffing all data into one object with unrelated methods. |

**Move Method** is not the default answer for every Data Class. In a functional design, converting calculations into methods can increase coupling or hinder reuse as pure functions without improving invariants. Conversely, when an entity has identity and transition rules were pushed into services, moving behavior into the entity can keep callers from bypassing rules easily.

## 10. Testing an Immutable Model and Pure Functions

### 10.1. Testing Outputs and Non-Mutation of Prior Snapshots

The following examples use Jest/Vitest style, assuming the types and functions above are declared or imported in the same test module.

~~~typescript
describe("immutable Cart", () => {
  it("preserves previous snapshots when adding and updating", () => {
    const empty = createCart();

    const withBook = addCartLine(empty, {
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 2
    });

    const withPen = addCartLine(withBook, {
      sku: "PEN-1",
      unitPriceVnd: 12_500,
      quantity: 1
    });

    const updated = changeCartLineQuantity(
      withPen,
      "BOOK-1",
      3
    );

    expect(cartSubtotalVnd(empty)).toBe(0);
    expect(cartSubtotalVnd(withBook)).toBe(180_000);
    expect(cartSubtotalVnd(withPen)).toBe(192_500);
    expect(cartSubtotalVnd(updated)).toBe(282_500);

    expect(withPen.lines.find(
      line => line.sku === "BOOK-1"
    )?.quantity).toBe(2);
  });

  it("rejects duplicate SKU and invalid quantity", () => {
    const first = createCart([{
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 2
    }]);

    expect(() => addCartLine(first, {
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 1
    })).toThrow("DUPLICATE_SKU");

    expect(() =>
      changeCartLineQuantity(first, "BOOK-1", 0)
    ).toThrow("INVALID_CART_QUANTITY");
  });

  it("freezes the value graph used in this example", () => {
    const cart = createCart([{
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 1
    }]);

    expect(Object.isFrozen(cart)).toBe(true);
    expect(Object.isFrozen(cart.lines)).toBe(true);
    expect(Object.isFrozen(cart.lines[0])).toBe(true);
  });
});
~~~

These tests protect **outputs** and **prior snapshots**, rather than merely checking method count. Checking **Object.isFrozen** reflects a specific technical choice of the example; if replaced by persistent collections or another data-preservation design, contract tests verifying **input state is not mutated** matter more than tests forcing freeze calls.

### 10.2. Boundary and Safe Arithmetic Tests

| Input | Expected | What it protects |
| --- | --- | --- |
| Empty cart | Total 0 VND | Baseline path. |
| Blank SKU | Rejects INVALID_SKU | Prevents undefined line items. |
| Two lines with same SKU | Rejects DUPLICATE_SKU | Assumed uniqueness. |
| Unit price -1 | Rejects INVALID_UNIT_PRICE_VND | Non-negative price. |
| Quantity 0 or 1.5 | Rejects INVALID_CART_QUANTITY | Positive integer. |
| NaN, Infinity, exceeds safe integer | Rejects at corresponding field | Prevents invalid numeric inputs. |
| Price × quantity product exceeds safe integer | Rejects CART_TOTAL_OVERFLOW | Prevents precision overflow. |
| Non-existent SKU when changing quantity | Rejects CART_LINE_NOT_FOUND | Update contract. |
| Valid quantity change | Old Cart unchanged, new Cart has new total | Observable immutability. |

In systems handling real money, choose **bigint** or a suitable Money type, and confirm rounding, tax, and unit rules. Such matters must come from specifications, not by changing types unilaterally during a refactoring aimed solely at fixing Data Class.

### 10.3. Testing Pure Functions via Counterexamples

A function is considered pure in this illustrative model if, given the same valid **Cart**, it returns the same result, mutates no data, and calls no I/O or system clock. You can check:

- **Consistency:** cartSubtotalVnd(cart) returns the same number across repeated calls.
- **Immutability:** adding a line does not alter the previous Cart.
- **Order independence:** if SKUs are unique and totals do not depend on order, reversing line order does not change subtotal.
- **Validity:** every Cart constructed via the factory API has valid lines and a safe-integer subtotal.
- **Preservation:** changing one SKU's quantity does not alter SKUs or prices of other lines.

For property-based testing, generate **valid Carts** within safe data bounds. Generating arbitrary numbers without bounding overflow can make tests fail because valid guards trigger, not because the calculation is buggy.

### 10.4. Contract and Integration Tests Remain Essential

Unit tests on createCart do not confirm that the API, CSV importer, or database serializer **actually calls createCart** when bringing data into the domain. Boundary tests are needed to catch paths bypassing parsers/factories.

If the domain returns a new Cart yet the repository saves only partial lines or overwrites another request's changes, pure-function tests still pass. Use integration tests and ensure storage-layer consistency proportionate to real risks.

## 11. Diagnosing Before Refactoring: What to Observe?

A sound Data Class diagnosis carries **maintenance or behavioral evidence**, not just “this class lacks methods.”

| Signal/metric | How to use | Limitations |
| --- | --- | --- |
| **Number of field write sites** | Find callers that can break invariants. | Mutable DTOs for serializers may be valid exceptions. |
| **Number of rule copies** | Detect duplicated calculations or validations across modules. | Syntactically similar rules can have different semantics. |
| **Number of edit sites per policy** | Assess Shotgun Surgery risk. | Legitimate cross-layer contract changes can still edit multiple files. |
| **Test complexity for formulas** | Many mocks for a pure calculation suggest logic mixed with I/O. | Some real business logic genuinely needs external system info. |
| **Number of unvalidated creation paths** | Assess risk of producing invalid states. | Static types do not observe all runtime inputs. |
| **Frequency of mutation/aliasing bugs** | Provides concrete evidence for immutable snapshots. | Zero logged bugs does not mean zero risk. |
| **Copying/GC overhead** | Decide whether structural sharing or a different design is needed. | Do not infer performance from line counts or organization style. |
| **Time to understand and modify a policy** | Assess whether ownership became clearer. | Needs real cases and review feedback, not a single impression. |

If a project already follows a functional model, **having no methods on records** is expected. Check whether functions are well organized and tested before calling it a smell.

## 12. Step-by-Step Decision and Refactoring Process

### Step 1 — Identify the Structure's Role

Is it a DTO, snapshot, read model, event, functional record, value object, or entity with identity and lifecycle? Do not move logic into a DTO just because it has many fields.

### Step 2 — Record Invariants and Where They Can Break

For the cart: unique SKUs, positive integer quantity, non-negative VND price, safe subtotal. Find places calling **push**, **splice**, assigning directly, or forging data with **as Cart** to skip validation. Confirm these rules genuinely reflect business requirements.

### Step 3 — Find Current Rule Ownership

If three services each have a total calculation function, do they truly share one formula and purpose? If yes, establish one implementation source. If one computes **discounted price** while another computes **pre-tax subtotal**, do not merge them just because both multiply quantities.

### Step 4 — Write Specification and Characterization Tests

Protect outputs, edge cases, errors, and state-changing operations. Where legacy code already behaves incorrectly, classify **bug fixes** separately instead of calling every change behavior-preserving refactoring. Crucial tests cover not just formulas, but **not mutating prior state** when adopting an immutable model.

### Step 5 — Pick the Smallest Reasonable Owner

You can place the factory and pure functions in a **Cart domain module**, or build a value object/aggregate if invariants and lifecycle warrant object encapsulation. The goal is clarifying behavior and boundaries, not “every function must become a method.”

### Step 6 — Bring Data In Through Verified Boundaries

Create parsers/mappers for HTTP/CSV/DB converting raw inputs into valid states. When switching from a mutable entity to immutable snapshots, decide how the repository serializes/deserializes and handles updates. Do not let callers bypass valid creation paths.

### Step 7 — Migrate Callers and Remove Legacy Logic Incrementally

Replace hand-rolled totals with cartSubtotalVnd; replace push/direct assignment with addCartLine/changeCartLineQuantity. When many callers use legacy types, create forwarding adapters, protect contracts, and gradually remove mutation paths.

### Step 8 — Review the Whole Flow and Measure Outcomes

Do critical rules now have a single owner? Are invariants preserved at every entry point? Are tests easier to understand? Did changes that previously touched many files narrow in scope? Is the cost of creating new snapshots acceptable?

**Stop when evidence shows the design is clear and safe**; there is no need to keep turning every data type into a class with methods.

## 13. Common Pitfalls

### 13.1. Calling Move Method on Every Data-Only Object

**Symptom:** HTTP DTOs begin containing payment processing or database logic because “DTOs must have behavior.”

**Remedy:** Define each layer's responsibilities. DTOs can be pure data contracts; policies and domain modules handle business logic.

### 13.2. Calling Data Readonly While Mutable Aliases Remain

**Symptom:** One site retains a reference to the original array and alters its contents after Cart is created, causing the “immutable” snapshot to change too.

**Remedy:** Copy data on entry, avoid sharing mutable references, use freezing or persistent structures where needed; test that mutating legacy inputs does not affect snapshots.

### 13.3. Treating Object.freeze as Default Deep Freeze

**Symptom:** The outer object is frozen yet nested Dates, Maps, or inner objects can still mutate.

**Remedy:** Understand the exact data structure, eliminate mutable aliases, or use models holding only validated immutable values.

### 13.4. Dumping All Functions into One “DomainUtils”

**Symptom:** Cart, pricing, inventory, shipping, and customer functions all sit in one giant module.

**Remedy:** Organize by **concept and reason to change**, not by the superficial commonality that everything is a pure function. Functional design still needs responsibility boundaries.

### 13.5. Returning New State While Ignoring Concurrent Updates

**Symptom:** Two requests read the old Cart concurrently, each creates a new Cart and saves it; the last write drops one request's update.

**Remedy:** Optimistic locking, versioning, or transactions at the repository. Do not expect immutable data to solve concurrency across processes.

### 13.6. Extracting Functions That Leak Infrastructure Details

**Symptom:** **cartSubtotalVnd** makes HTTP calls, reads the database, or reads the system clock itself.

**Remedy:** Identify external inputs needed and pass them into pure functions, or place I/O in the application service. Not everything must be pure, yet boundaries must be explicit.

### 13.7. Creating a New Object Without Protecting Semantics

**Symptom:** Grouping unitPrice and quantity into CartLine while still allowing flows to pass negative prices or fractional quantities, and calculations stay duplicated across sites.

**Remedy:** Contract-aligned factories/validators, clearly owned business functions, and cross-boundary tests. Grouping fields alone does not remove the smell.

## 14. Relations to Other Code Smells

| Code smell | Possible relationship |
| --- | --- |
| **Feature Envy** | External helpers continually read data and decide invariants of a domain object; yet a pure function in the same module or a presenter reading a DTO can be completely reasonable. |
| **Duplicate Code** | Multiple callers multiply price and quantity and check the same preconditions in their own ways. |
| **Shotgun Surgery** | Changing a cart rule forces editing APIs, jobs, and invoices because each interprets data itself. |
| **Primitive Obsession** | CartLine holds numbers and strings lacking unit or invariant constraints. |
| **Data Clumps** | sku/price/quantity travel together and may warrant an explicit line-item concept. |
| **Large Class** | Trying to move all behavior into one CartService or Cart entity can create a class with too many responsibilities. |
| **Long Method** | Checkout orchestration mixes validation, totaling, inventory, payment, and notifications; a functional core can be extracted. |

These relationships suggest **hypotheses**, not proof that refactoring is needed. Before selecting a technique, confirm who truly owns the policy and which change is causing risk.

## 15. Self-Assessment Exercises

### Exercise A — Is an Immutable Record a Data Class to Eliminate?

An application uses **Readonly<OrderSummary>** holding reporting data. Formatting functions live in presenters and there are no state mutations or business rules on the record.

**Analysis guide:** No evidence this is a smell. OrderSummary can be a properly scoped **read model/DTO**. Do not move presentation rules into the domain just so the object gets methods.

### Exercise B — Getters/Setters Allowing Invariants to Break

An OrderItem class has **setQuantity(number)** allowing quantity -2. Services must check before calling it.

**Analysis guide:** Clear risk because **setQuantity** does not guard invariants. You can encapsulate the field and validate in an update method, or use an immutable record + factory + update function. Choose based on the active paradigm and protect all creation/update paths.

### Exercise C — Should cartSubtotalVnd Become a Method?

The codebase uses an immutable Cart and a module with createCart, addCartLine, and cartSubtotalVnd. Every caller uses the same function, tests are thorough, and no rules are duplicated.

**Analysis guide:** No compelling reason. The functional design still has clear ownership. Converting it into a method solely to make Cart “rich” may yield no semantic or maintenance benefit.

### Exercise D — Does Readonly Prevent a Date from Mutating?

An event declares **Readonly<{ occurredAt: Date }>**. A caller invokes **event.occurredAt.setTime(...)**.

**Analysis guide:** Readonly only blocks property reassignment at the type level; it does not make Date immutable. You can store a standardized timestamp as a number/string, copy the Date, or use an appropriate abstraction and check boundaries.

### Exercise E — Does Immutability Prevent Two Requests from Overwriting?

Two requests concurrently read cart snapshot version 5, each adds a line and saves a new snapshot. The repository allows unconditional overwrites.

**Analysis guide:** No. Each snapshot is immutable, yet competing updates still cause lost updates. Conditional writes/versioning/transactions and integration tests are required.

### Exercise F — When Should an Aggregate with Behavior Be Used?

An order has states **DRAFT**, **CONFIRMED**, and **CANCELLED**, allowing confirmation only when line items exist; after confirmation, prices cannot change.

**Analysis guide:** There are lifecycle invariants requiring a valid state-transition API. This can be an OOP aggregate with methods or a pure state machine with immutable data; what matters is disallowing arbitrary caller state assignment and protecting persistence consistency.

### Exercise G — Keeping Raw Data in Adapters While Using Domain Factories

A CSV importer receives quantity as a string. The team wants **CartLine** to hold strings directly to avoid conversion.

**Analysis guide:** That leaks CSV formatting into the domain. The adapter should parse formatting, report clear format errors, and call createCart or domain factories to enforce quantity invariants. The two layers have distinct responsibilities.

## 16. Code Review Checklist

Before commenting on a Data Class, answer:

- **Role:** Is this a DTO, event, snapshot, functional record, value object, or lifecycle entity?
- **Invariants:** Are there fields callers can mutate directly to corrupt data?
- **Ownership:** Do formulas and decisions have one clear home or are they scattered?
- **Immutability:** Is Readonly only at the type level, or have aliases and nested data been handled at runtime where needed?
- **Inputs:** Do parsers/factories validate external data?
- **Design:** Do pure functions in the module express responsibilities well enough, or is a class/aggregate needed to guard identity and transitions?
- **I/O:** Can domain logic be tested independently of HTTP, databases, and the system clock?
- **Concurrency:** Does persistence prevent lost updates when required?
- **Testing:** Are outputs, boundaries, non-mutation, and integration contracts tested?
- **Cost:** How much copying, indirection, coupling, and surface area does the new approach add?

A helpful pull-request comment might read:

> **Observed issue:** CartData allows callers to mutate lines; three services calculate subtotal themselves, and one path accepts negative quantities.  
> **Invariants to protect:** unique SKUs, positive integer quantity, non-negative VND unit price, safe total.  
> **Approach:** use an immutable Cart built via factory; place add/change/subtotal in the same domain module.  
> **Unchanged:** use cases still determine pricing, inventory, and I/O per their own responsibilities; do not move persistence logic into Cart.  
> **Verification:** boundary-value tests, before–after snapshots, caller mappings, and storage contracts.  
> **Done criteria:** no arbitrary mutation paths remain; each rule has one owner and test coverage.

This comment specifies **concrete risks** and **safety nets** much more clearly than saying “Data Class is a code smell, turn all functions into methods.”

## Conclusion

A data-only structure **is not automatically a Data Class needing fixes**. DTOs, events, snapshots, and immutable records in functional designs often have clear reasons to exist without methods. Intervention is needed when **invariants are left unguarded, callers mutate data directly, and the same business decision is duplicated across the system**.

Functional organization can solve this through **valid data constructed via factories**, **pure functions owning rules**, **new states instead of hidden mutation**, and **an orchestration layer managing I/O**. Yet you must understand the limits of Readonly, Object.freeze, structural typing, and concurrency; no single keyword guarantees end-to-end safety. When an object genuinely has identity or a complex lifecycle, a behavior-rich aggregate or controlled state machine may fit better.

**Evaluate responsibility boundaries, invariants, consistency, and maintenance evidence before deciding to Move Method, create a new class, or keep immutable data with pure functions. The goal is a model that is easy to understand and hard to misuse, not increasing the method count on a class.**

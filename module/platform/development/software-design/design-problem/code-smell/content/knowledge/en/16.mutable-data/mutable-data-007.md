# Using Immutable Data and Defensive Copies Appropriately

A function may return the right result on its first run and fail on the second simply because another object mutated the array it held a reference to. Sorting a list for display can accidentally reverse the order inside a cache. A getter returning an order date can let callers change that date with `setTime()`, even though the class has no setter. These are common symptoms of **Mutable Data**: state is modified along multiple paths, making it hard for readers to tell **who owns the data, when it changes, and which invariants still hold**.

This lesson belongs to the **Mutable Data** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them via context, tests, and metrics, and select targeted refactorings rather than applying mechanical fixes. Here we focus on two techniques:

- **Immutable data:** instead of mutating a shared value in place, represent updates by creating a new value under a clear contract.
- **Defensive copy:** copy data at boundaries where data enters or leaves so one side cannot accidentally modify state owned by the other.

The goal is **not to ban every mutation**. Local, unshared mutation is often simple and efficient. Use immutability and copies where they **reduce aliasing risk, protect business invariants, and clarify responsibility for change**.

## 1. Understanding the Root Problem: Mutation, Aliasing, and Ownership

**Mutation** means changing the state of an existing object, such as assigning properties, editing array elements, calling `push`, `sort`, `Date.setTime`, or modifying the contents of a `Map`.

**Aliasing** occurs when multiple variables or components hold references to **the same object**. When one side mutates the object, the other side sees the change without direct notification.

~~~ts
const lines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];

const previewLines = lines; // Does not create a copy.
previewLines[0].quantity = 8;

console.log(lines[0].quantity); // 8
~~~

`previewLines` and `lines` are two variables pointing to the same array and the same inner elements. An assignment in the display layer changed the data used for billing.

### 1.1. When Does This Become a Code Smell?

Consider a rule change or bug-investigation scenario:

> "Checkout occasionally calculates totals using a new quantity, even though the cart data loaded earlier was right. It is unclear where the quantity was changed."

If multiple layers can mutate `cart.lines`, you have to trace controllers, UI, caches, pricing calculators, and event handlers to find who mutated it. A single shared variable couples **read paths** and **write paths** tightly together.

| Observation | Potential Risk | What Needs Verification |
| --- | --- | --- |
| Multiple modules hold the same mutable reference | One module mutates, causing unexpected results in another | Who creates, holds, and is permitted to update the object? |
| Public getter returns internal array/object | Callers can bypass validation | Are there invariants to protect when mutating data? |
| `sort()`, `reverse()`, `splice()` on an input array | Function causes undeclared side effects | Do callers expect the input to remain unchanged? |
| Data mutated after being passed to an async task | Processing uses a snapshot inconsistent with start time | Is a fixed version of state needed per request? |
| Cache stores mutable objects and returns raw references | Consumers accidentally alter shared cache entries | What are the ownership and invalidation policies? |
| Same flag/field mutated from many places | Uncontrolled invariants and state transitions | Should mutating operations be encapsulated in a domain object? |

A simple mutation in a loop on a local variable **is not a smell just because there is an assignment**. The issue is **unpredictable shared state**, not the presence of the `let` keyword.

### 1.2. Internal Invariants and Cross-Component Invariants

For a shopping cart, for example:

- `quantity` must be a positive integer for every selected line.
- `unitPriceCents` must be a non-negative integer.
- One version of a cart with the same data must yield the same total under the same pricing policy.
- Building a preview must not arbitrarily alter the original cart.

If callers can assign `cart.lines[0].quantity = -5`, constructor validation becomes meaningless because data **can be corrupted after validation**. Decide where invariants are guarded: a domain object, a module of pure functions with clear contracts, or a controlled state-management layer.

## 2. Distinguishing Four Ways to Hold and Pass Data

| Approach | Example | Mutation Sharing Possible? | Best Fit When |
| --- | --- | --- | --- |
| **Pass mutable reference** | `service.run(lines)` and service stores `lines` directly | Yes, if either side mutates | Clear ownership contract, short scope, mutation expected |
| **Shallow copy** | `const copy = [...lines]` | New array, **element objects still shared** | Elements are immutable or only array structure changes |
| **Deep or selective copy** | `lines.map(line => ({ ...line }))` for flat data | Copied elements not shared; deeply nested data needs further handling | Boundaries requiring independent write ownership |
| **Immutable value and updates returning new values** | `nextCart = cart.withQuantity("A", 2)` | Callers cannot mutate old state via valid API | Need stable snapshots, undo, or centralized change rules |

Distinguish three concepts:

1. **Type-level read-only:** the compiler prevents assignment through a reference typed `readonly`.
2. **Runtime immutability:** the object cannot be mutated via valid runtime and data-model paths.
3. **Independent ownership:** no external mutable reference can alter data that a component considers its own.

They are related, not identical. An object typed `readonly` can still be altered via a mutable alias. A new array from a shallow copy can still share inner objects.

## 3. Common TypeScript/JavaScript Misconceptions

### 3.1. `readonly` Does Not Copy and Does Not Lock at Runtime

~~~ts
type Line = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

const original: Line[] = [
  { sku: "A", unitPriceCents: 500, quantity: 1 },
];

const view: readonly Line[] = original;
original[0].quantity = 9;

console.log(view[0].quantity); // 9
~~~

`readonly Line[]` prevents operations changing **array structure via `view`** during type-checking; it does not lock `Line` objects inside, and `original` remains a mutable alias. Nor should you assume casting `as readonly Line[]` protects data parsed from JSON.

Even with `Readonly<Line>`, TypeScript still primarily protects at **compile time**. JavaScript runtime code, external data, and type casts can bypass type constraints.

### 3.2. Spread Copy Is a Shallow Copy

~~~ts
const original = [
  { sku: "A", quantity: 1 },
];
const shallow = [...original];

shallow.push({ sku: "B", quantity: 2 });
console.log(original.length); // 1: array structures are separate.

shallow[0].quantity = 99;
console.log(original[0].quantity); // 99: element is still shared.
~~~

To create an independent copy for **flat line records** above, you can write:

~~~ts
const copied = original.map((line) => ({ ...line }));
copied[0].quantity = 3;
console.log(original[0].quantity); // 99, unchanged by copied.
~~~

If `line` contains `metadata`, `options`, or nested objects, `{ ...line }` is still a **shallow copy per line**. Determine the required protection depth from the contract and data structure.

### 3.3. `Object.freeze` Only Freezes Shallowly

~~~ts
const config = Object.freeze({
  rates: { vip: 0.1 },
});

config.rates.vip = 0.2; // Nested object remains mutable.
~~~

`Object.freeze(config)` locks **direct** properties of `config`, without recursively freezing `rates`. A custom `deepFreeze` function must handle circular references, arrays, special objects, `Map`/`Set`, proxies, and other runtime cases; it should not be applied blindly to every object.

**Important note:** `Object.freeze(new Date(...))` does not necessarily prevent `setTime()` from changing internal time state inside `Date`. Freezing a `Map` also does not prevent `map.set()` from modifying internal entries. For types with special mutable internals, use **primitive values, wrappers, copies, or controlled read-only APIs**.

### 3.4. `const` Does Not Mean Contents Are Immutable

~~~ts
const order = {
  lines: [{ quantity: 1 }],
};
order.lines[0].quantity = 10; // Valid.
~~~

`const` prevents reassigning **variable `order`**, not mutating object properties. This is the fundamental distinction between a **non-reassignable binding** and an **unchangeable value**.

## 4. Before Refactoring: Cart Mutated Unintentionally

Suppose an application has a shopping cart for display and total calculation. Input data consists of lines with `sku`, unit price in cents, and quantity. The initial code keeps the passed reference directly and returns that same reference:

~~~ts
// cart-before.ts
export type CartLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

export class ShoppingCart {
  constructor(
    private readonly lines: CartLine[]
  ) {}

  getLines(): CartLine[] {
    return this.lines;
  }

  totalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }
}
~~~

Two mutation paths without calling any cart-modifying method:

~~~ts
import { ShoppingCart } from "./cart-before";

const incomingLines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];
const cart = new ShoppingCart(incomingLines);

incomingLines[0].quantity = 5; // Mutation via old input reference.
console.log(cart.totalCents()); // 5_000.

const displayedLines = cart.getLines();
displayedLines[0].quantity = -2; // Mutation via getter.
console.log(cart.totalCents()); // -2_000.
~~~

The code still runs, yet negative totals and external state edits can violate business invariants. Even if `ShoppingCart` checked positive quantities in the constructor, subsequent mutations can break that precondition. This is a clear example of **Data Class/Mutable Data and incomplete encapsulation**, not simply "needing to change `let` to `const`".

### 4.1. Tracing the Mutating Actor

When debugging, determine:

- Where was the array created, and who holds the same reference?
- Does `getLines()` return a copy or raw internal state?
- Does any consumer call `sort`, `splice`, `push`, or assign element properties?
- Does any async task hold a reference and use it after UI updates?
- Which invariants were verified at input, and do they still hold at point of use?

Each question helps distinguish **ownership/aliasing bugs** from **pricing-formula bugs**. Simply clamping `totalCents()` to 0 can hide negative-data corruption instead of solving the root cause.

## 5. After Refactoring: Defending Both Directions of the Boundary

Define the contract for the example:

- A cart is a **usage-immutable snapshot**: once created, it cannot be mutated via the public API.
- To change quantity, callers call `withQuantity`; the method returns **a new `ShoppingCart`**.
- SKU must be a non-empty string, unique within a cart; quantity must be a positive integer, unit price a non-negative integer.
- Cart total (cents) and each line total must stay within JavaScript's safe integer range.
- `snapshot()` returns **copies** so UI or serializers can use them without mutating cart state.

### 5.1. Complete Illustrative TypeScript Code

~~~ts
// shopping-cart.ts
export type CartLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

export type CartSnapshot = {
  cartId: string;
  lines: CartLine[];
};

export class ShoppingCart {
  private constructor(
    private readonly cartId: string,
    private readonly lines: readonly Readonly<CartLine>[]
  ) {}

  static create(
    cartId: string,
    inputLines: readonly Readonly<CartLine>[]
  ): ShoppingCart {
    if (typeof cartId !== "string" || !cartId.trim()) {
      throw new Error("Cart id is required");
    }
    if (!Array.isArray(inputLines)) {
      throw new Error("Cart lines must be an array");
    }

    const seenSku = new Set<string>();
    let subtotalCents = 0;
    const copiedLines = inputLines.map((line) => {
      if (
        !line || typeof line.sku !== "string" ||
        !line.sku.trim() || seenSku.has(line.sku)
      ) {
        throw new Error("Missing or duplicate SKU");
      }
      if (
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid price or quantity");
      }

      const lineTotal = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(lineTotal)) {
        throw new Error("Line total exceeds safe integer range");
      }
      subtotalCents += lineTotal;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Cart total exceeds safe integer range");
      }

      seenSku.add(line.sku);
      // Copy each line: keep no aliases from caller.
      return Object.freeze({
        sku: line.sku,
        unitPriceCents: line.unitPriceCents,
        quantity: line.quantity,
      });
    });

    // Both the copied array and each line are frozen.
    return new ShoppingCart(
      cartId,
      Object.freeze(copiedLines)
    );
  }

  totalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  withQuantity(sku: string, newQuantity: number): ShoppingCart {
    if (!Number.isSafeInteger(newQuantity) || newQuantity <= 0) {
      throw new Error("Quantity must be a positive integer");
    }

    let found = false;
    const updated = this.lines.map((line) => {
      if (line.sku !== sku) return line;
      found = true;
      return { ...line, quantity: newQuantity };
    });
    if (!found) throw new Error("SKU not found");
    return ShoppingCart.create(this.cartId, updated);
  }

  snapshot(): CartSnapshot {
    return {
      cartId: this.cartId,
      // Create both a new array and new line objects on output.
      lines: this.lines.map((line) => ({ ...line })),
    };
  }
}
~~~

This models a **simple cart with flat lines**, so copying the array and each line suffices. If each line carries metadata, configuration, or deeply nested options objects, extend copying or use corresponding immutable value objects. Do not infer that `{ ...line }` protects arbitrary data structures.

### 5.2. Protecting Both Incoming and Outgoing Data

~~~mermaid
flowchart LR
    A["Caller: mutable input array"] -->|"create + validate + copy"| B["ShoppingCart: isolated state"]
    B -->|"snapshot + copy"| C["UI/serializer: mutable copy"]
    B -->|"withQuantity creates new"| D["Next ShoppingCart version"]
    A -. "cannot mutate B via old alias" .-> B
    C -. "cannot mutate B via snapshot" .-> B
~~~

If you copy only **incoming data**, callers can still mutate state through a getter returning the internal array. If you copy only **outgoing data**, constructor aliases can still corrupt state after validation. Protect **both directions** at boundaries requiring independent ownership.

### 5.3. Usage: Updating via New Values

~~~ts
import { ShoppingCart } from "./shopping-cart";

const rawLines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];

const version1 = ShoppingCart.create("cart-1", rawLines);
const version2 = version1.withQuantity("A", 3);

console.log(version1.totalCents()); // 1_000.
console.log(version2.totalCents()); // 3_000.

rawLines[0].quantity = 999; // Does not alter either cart.
const editableSnapshot = version2.snapshot();
editableSnapshot.lines[0].quantity = 20;

console.log(version1.totalCents()); // Still 1_000.
console.log(version2.totalCents()); // Still 3_000.
~~~

`withQuantity` expresses **intent to change**. When comparing before/after or supporting undo, `version1` remains intact. You do not need complex event sourcing or persistent collections just to get this benefit in a small cart.

### 5.4. Important Limitations of the Example

- TypeScript's `private` and `readonly` restrict the API at compile time. For stronger runtime hiding, `#private` fields can be used, though untrusted external data still requires validation.
- `Object.freeze` works here because each line only holds **strings and numbers**. Do not draw the same conclusion for `Date`, `Map`, `Set`, or objects with deeply nested mutable references.
- `snapshot()` intentionally creates a **modifiable copy** for local UI manipulation. That does not alter `ShoppingCart`.
- `ShoppingCart.create` re-validates all data whenever `withQuantity` creates a new version. For large carts, consider the O(n) cost and potentially design more efficient immutable state sharing.
- The example does not yet handle price changes over time, inventory reservations, taxes, multiple currencies, concurrent transactions, or issued invoice snapshots. Those rules need their own owners and tests.

## 6. Writing Tests to Prove Unintended Aliasing Is Gone

Testing only that `totalCents()` returns the right value once **does not prove safety**. Test mutating input after creation, mutating output after reading, and confirming old values stay unchanged when creating new versions.

Vitest example (assuming Section 5 code lives in `shopping-cart.ts`):

~~~ts
import { describe, expect, it } from "vitest";
import { ShoppingCart } from "./shopping-cart";

describe("ShoppingCart: immutability and defensive copying", () => {
  it("is unaffected when caller mutates input after creation", () => {
    const incoming = [
      { sku: "A", unitPriceCents: 600, quantity: 2 },
    ];
    const cart = ShoppingCart.create("c-1", incoming);

    incoming[0].quantity = 500;
    incoming.push({
      sku: "B", unitPriceCents: 5_000, quantity: 1,
    });

    expect(cart.totalCents()).toBe(1_200);
    expect(cart.snapshot().lines).toHaveLength(1);
  });

  it("is unaffected when caller mutates snapshot", () => {
    const cart = ShoppingCart.create("c-2", [
      { sku: "A", unitPriceCents: 1_000, quantity: 1 },
    ]);

    const exposed = cart.snapshot();
    exposed.lines[0].quantity = -4;
    exposed.lines.push({
      sku: "B", unitPriceCents: 800, quantity: 2,
    });

    expect(cart.totalCents()).toBe(1_000);
    expect(cart.snapshot().lines).toEqual([
      { sku: "A", unitPriceCents: 1_000, quantity: 1 },
    ]);
  });

  it("withQuantity does not mutate prior version", () => {
    const before = ShoppingCart.create("c-3", [
      { sku: "A", unitPriceCents: 500, quantity: 1 },
    ]);
    const after = before.withQuantity("A", 4);

    expect(before.totalCents()).toBe(500);
    expect(after.totalCents()).toBe(2_000);
    expect(before.snapshot().lines[0].quantity).toBe(1);
    expect(after.snapshot().lines[0].quantity).toBe(4);
  });

  it("rejects invalid quantity without mutating state", () => {
    const cart = ShoppingCart.create("c-4", [
      { sku: "A", unitPriceCents: 100, quantity: 1 },
    ]);
    expect(() => cart.withQuantity("A", 0))
      .toThrow("Quantity must be a positive integer");
    expect(() => cart.withQuantity("missing", 2))
      .toThrow("SKU not found");
    expect(cart.totalCents()).toBe(100);
  });

  it("rejects duplicate SKU or total overflowing safe integer range", () => {
    expect(() => ShoppingCart.create("c-5", [
      { sku: "A", unitPriceCents: 100, quantity: 1 },
      { sku: "A", unitPriceCents: 200, quantity: 1 },
    ])).toThrow("Missing or duplicate SKU");

    expect(() => ShoppingCart.create("c-6", [
      { sku: "A", unitPriceCents: Number.MAX_SAFE_INTEGER, quantity: 2 },
    ])).toThrow("Line total exceeds safe integer range");
  });
});
~~~

These are **illustrative contract tests** for `ShoppingCart` usage. For existing code where callers rely on direct mutation, add **characterization tests** before refactoring to capture old behavior and plan migration. Switching from mutable to immutable can be a real API change, not always a strictly compatible refactoring.

### 6.1. Testing Mutation at the Exact Boundaries

A test more valuable than checking `readonly` types does:

1. Create object from mutable input.
2. Mutate original input.
3. Verify object retains creation-time data.
4. Obtain snapshot and mutate snapshot.
5. Verify object remains unchanged.
6. Create new version via named API.
7. Verify both old and new versions are accurate without sharing unintended mutations.

If data contains deep references, attempt to mutate **every relevant nested structure**: child arrays, records, Dates, or Maps. Tests on flat data do not prove deep immutability.

## 7. Special Cases: Date, Map, Set, and Deeply Nested Data

### 7.1. Date Is Mutable Even When Declared Readonly

~~~ts
class ReservationUnsafe {
  constructor(public readonly bookedAt: Date) {}
}

const originalDate = new Date("2026-01-02T10:00:00Z");
const reservation = new ReservationUnsafe(originalDate);
originalDate.setUTCFullYear(2030);

console.log(reservation.bookedAt.getUTCFullYear()); // 2030.
reservation.bookedAt.setTime(0); // Date can be mutated via getter.
~~~

`readonly bookedAt: Date` only forbids assigning a different `Date` instance through the TypeScript API; it does not prevent `setTime` from mutating object contents.

A simple defense is **storing epoch milliseconds** or copying `Date` in both directions:

~~~ts
export class ReservationWindow {
  private constructor(
    private readonly bookedAtMillis: number
  ) {}

  static fromDate(date: Date): ReservationWindow {
    const millis = date.getTime();
    if (!Number.isFinite(millis)) {
      throw new RangeError("Invalid booking date");
    }
    return new ReservationWindow(millis);
  }

  getBookedAt(): Date {
    // Caller can mutate the returned Date,
    // without altering internal bookedAtMillis.
    return new Date(this.bookedAtMillis);
  }
}
~~~

If you need to preserve **display timezones, local dates, or business calendars**, epoch milliseconds alone do not capture all semantics. Add timezone/locale and corresponding rules. Copying protects write access, not time-domain modeling.

### 7.2. ReadonlyMap and ReadonlySet Are Primarily Type Contracts

~~~ts
const mutable = new Map<string, number>();
mutable.set("A", 1);

const view: ReadonlyMap<string, number> = mutable;
mutable.set("A", 7);

console.log(view.get("A")); // 7.
~~~

`ReadonlyMap` prevents callers from calling `set` **through the readonly-typed variable**. The `mutable` alias can still edit it. When Map data needs independence, create a copy `new Map(source)`; yet this remains a shallow copy for **object values**. To avoid exposing an internal Map, provide **query methods** or copied entry snapshots.

Similarly, `Object.freeze(map)` does not lock internal `set` or `delete` operations on a Map. The same applies to Set. Never confuse freezing an object wrapper with freezing collection semantics.

### 7.3. `structuredClone` Is Not a "Clone Everything" Button

Modern JavaScript may offer `structuredClone`, useful when data matches shapes supported by the structured clone algorithm, including many arrays, objects, Maps, Sets, and Dates. However:

- Not every value is cloneable, such as functions or certain platform objects.
- Prototypes, methods, and private state of custom classes are **not preserved as a complete domain instance**.
- Cloning an entire data graph can cost memory and time; it can also break identity or shared-reference semantics the program relies on.
- **Transfer** mode transfers buffer ownership and detaches the source buffer; those semantics differ from keeping the original intact.

For critical domain data, prefer **explicitly mapping DTO → value object/domain object**, validating at the boundary, and copying only fields entering new ownership. Do not use `JSON.parse(JSON.stringify(value))` as a general deep copy: it drops or alters values like `Date`, `undefined`, `BigInt`, `Map`, circular references, and more.

## 8. Distinguishing Immutable Snapshots from Live Updating State

Not everywhere needs long-lived immutability. Three needs typically differ:

| Need | Model to Consider | Risk of Wrong Choice |
| --- | --- | --- |
| **Computing against a fixed data version** | Immutable snapshot or defensive copy | Result changes mid-flight due to caller mutation |
| **Updatable UI state** | Immutable updates, reducer/store with clear API, or controlled internal mutation | UI misses state changes, hard to rollback/undo |
| **Object owning a lifecycle inside a transaction** | Encapsulated mutation in aggregate/domain object | Pushing all state into shared objects, bypassing invariants |
| **Performance buffer or algorithm workspace** | Local mutable array/buffer, exclusive ownership | Excessive copying wastes memory/CPU |
| **Finalized historical record** | Versioned stored snapshot with controlled updates | Recomputing under current policy corrupts history |

A state manager can **use internal mutation** to produce immutable outputs for consumers. A domain aggregate can hold private mutable fields and permit changes only through methods like `confirm()`. These designs remain sound when **who can mutate, when, and under what conditions** are clearly controlled.

### 8.1. Changing Data via Copy-on-Write

For simple objects, update intentionally with spread:

~~~ts
type UserProfile = Readonly<{
  id: string;
  displayName: string;
  settings: Readonly<{
    theme: "light" | "dark";
    notificationsEnabled: boolean;
  }>;
}>;

function changeTheme(
  profile: UserProfile,
  theme: "light" | "dark"
): UserProfile {
  return {
    ...profile,
    settings: { ...profile.settings, theme },
  };
}
~~~

Both the outer object and `settings` are newly created. Unchanged parts can be shared **provided they are genuinely treated as immutable**. That is the idea behind **structural sharing**: avoiding cloning everything on every operation.

If a caller still holds a mutable alias to `profile.settings`, sharing that part can introduce bugs. Structural sharing is safe only when shared parts have protected immutability conventions.

### 8.2. Sorting Without Mutating Caller Data

~~~ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

function sortedByPrice(
  products: readonly Product[]
): Product[] {
  // Copy the array first because sort() mutates in place.
  return [...products].sort(
    (a, b) => a.priceCents - b.priceCents
  );
}
~~~

Here copying **only the array** suffices if `Product` objects are not mutated during sorting. If callers might mutate each `Product` afterwards and the output needs to be an independent snapshot, copy the elements too. Deep-copying every object is unnecessary just to perform a simple sort.

Some modern runtimes support `toSorted()`, returning a new array, though target runtime versions must be checked. Neither `toSorted` nor `[...products].sort` deep-copies element objects automatically.

## 9. Async, Caches, and Concurrency: What Immutability Helps With and What It Does Not

### 9.1. Snapshotting Before Awaiting Async Work

~~~ts
type DraftOrder = {
  id: string;
  lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }>;
};

async function sendDraftForReview(
  draft: DraftOrder,
  send: (data: DraftOrder) => Promise<void>
): Promise<void> {
  const snapshot: DraftOrder = {
    id: draft.id,
    lines: draft.lines.map((line) => ({ ...line })),
  };
  await send(snapshot);
}
~~~

This example copies the lines **before the asynchronous call** so subsequent UI edits to `draft` do not alter `snapshot`. However, `send` could intentionally mutate its argument and this snapshot object itself remains mutable; if you need to shield snapshots from internal consumers, use immutable contracts or freeze/copy at appropriate boundaries.

An in-memory snapshot **does not guarantee the database record stays at the same version**. If two requests edit the same order concurrently, use optimistic locking, version tokens, transactions, or other synchronization per contract.

### 9.2. "Check Then Use" Across `await` Can Go Stale

~~~ts
if (order.status === "draft") {
  await loadExternalPolicy();
  // While waiting, shared state may be altered elsewhere.
  await repository.save(order);
}
~~~

If `order` is shared mutable state, the first check may no longer hold after `await`. Using an immutable snapshot gives one task a **consistent view of one version**, yet does not resolve storage conflicts or write authority across two tasks. Proper concurrency control is still required at the persistence boundary.

### 9.3. Caches Should Not Hand Out Live Mutable State

If a cache returns **the exact stored object**, one screen can accidentally edit data used by another request. Strategies include:

- Caching immutable value objects.
- Returning snapshots/copies when consumers may edit their own copy.
- Exposing query APIs that never leak internal collections.
- Managing versions and invalidation when source data changes.

Choose based on **mutation likelihood and copy cost**, rather than deep-cloning every cache hit blindly.

## 10. When Should Controlled Mutation Be Used?

**Mutation is not always harmful.** In many algorithms, creating an array and updating it locally is simple and efficient:

~~~ts
function cumulativeTotals(
  amounts: readonly number[]
): number[] {
  const result: number[] = [];
  let sum = 0;
  for (const amount of amounts) {
    sum += amount;
    result.push(sum);
  }
  return result;
}
~~~

Here `sum` and `result` are created inside the function and never shared with callers while being built. Their mutation **never alters input data** and is easy to follow.

Situations where mutation can be reasonable:

- Internal workspace buffers in algorithms, clear ownership, no escaping aliases.
- Large data structures needing frequent updates under measured performance constraints.
- Domain objects managing their own state through invariant-checking methods.
- Transactions/aggregates holding transient state before commit with proper synchronization.

Conversely, heavy use of globals, mutable singletons, unrestricted public setters, or returning internal collection references to callers usually makes changes hard to control.

### 10.1. Assessing Performance Costs

Copying an `n`-element array typically takes time and memory proportional to `n`. Deep copying may traverse the entire data graph and create many allocations. Naive immutable updates inside large loops can incur far higher cost than local mutation.

| Technique | Benefit | Cost / Risk |
| --- | --- | --- |
| Shallow clone before `sort` | Preserves source array order | O(n) allocation for new array; elements remain shared |
| Copy each line at input/output | Prevents cross-boundary mutation on flat records | O(n) time/memory per copy |
| Deep copy entire data | Severs nested aliases | Resource-intensive; can break identity/prototypes/semantics |
| Immutable update with structural sharing | Avoids copying unchanged branches | Requires every shared branch to obey immutability |
| Exclusive internal mutation | Low allocations, easy hot-path optimization | Must prevent escaping aliases and protect invariants |

If a path has strict latency, CPU, or memory budgets, benchmark with **representative data** before and after. Do not skip defensive copies at critical boundaries just assuming "copying is always slow"; nor deep-clone huge data on every read without a protection need.

## 11. Risk- and Scope-Driven Refactoring Process

~~~mermaid
flowchart TD
    A["Shared mutable data spotted"] --> B["Identify where data is created, held, and mutated"]
    B --> C["List invariants and caller contracts"]
    C --> D{"Does write access need sharing?"}
    D -- "Yes, controlled" --> E["Keep owned mutation; clarify API and synchronization"]
    D -- "No" --> F["Choose snapshot, defensive copy, or immutable update"]
    F --> G{"Deeply nested or special types?"}
    G -- "Yes" --> H["Map/copy structure properly, check Date/Map/Set"]
    G -- "No" --> I["Suitable shallow copy + element protection if needed"]
    H --> J["Test aliasing, invariants, and consumers"]
    I --> J
    E --> J
    J --> K["Measure performance and check compatibility"]
    K --> L{"Preserves contracts and reduces risk?"}
    L -- "Yes" --> M["Complete within chosen scope"]
    L -- "No" --> N["Adjust or revert"]
~~~

### Step 1 — State the Specific Symptom

For example: "When the UI sorts search results, the original list order in the cache changes", or "a class has private fields yet its getter returns a modifiable array". Reproducible statements like these are far more useful than "there is too much mutable data".

### Step 2 — Trace Reference Paths

Read constructors, factories, getters, setters, repositories, caches, event handlers, and async calls. Map who owns the original object, who receives the same reference, and who can mutate it. In JavaScript, also check `sort`, `splice`, `push`, object assignments, `Map.set`, `Set.add`, Date setters, and libraries that might mutate inputs.

### Step 3 — Confirm Invariants and External Contracts

If callers were previously permitted to mutate an array directly to update state, changing a getter to return a copy **will alter behavior**: callers mutate the copy while the source object stays unchanged. Clarify whether that was a bug being fixed or an active contract relied upon by consumers. For public APIs, deprecation or adapters may be needed before switching fully to immutability.

### Step 4 — Choose the Smallest Meaningful Protection Point

| Problem | Candidate Technique | Caution |
| --- | --- | --- |
| Constructor keeps mutable array from caller | **Defensive Copy on Input** | Object elements need copying or immutable guarantees |
| Getter returns internal collection | **Defensive Copy on Output** / query API | Avoid excessive cloning on large datasets |
| Public field allows invalid states | **Encapsulate Variable/Field**, guarded methods | May affect legacy callers; need contract tests |
| Function mutates input despite computational name | **Separate Query from Modifier**, produce new result | Check whether consumers rely on old side effects |
| State updated from many places | **Immutable update** or clear ownership | Does not solve multi-transaction race conditions alone |
| Deeply nested shared structure | Immutable value objects / structural sharing | Avoid shallow copies giving false safety |
| Hot path requiring mutation | Keep internal mutation with no escaping aliases | Needs profiling/benchmarking and invariant tests |

### Step 5 — Write "Mutated Input" and "Mutated Output" Tests

For functions or classes with independent ownership, verify at least:

1. Mutating old input after creation does not affect the object.
2. Mutating output/snapshot does not affect the object.
3. Updates via valid APIs produce accurate new states.
4. Prior versions stay intact if contracts promise immutability.
5. Invalid data is still rejected at the boundary.
6. Synchronized state (databases, caches, events) is handled at the proper boundary.

### Step 6 — Compare Behavior and Cost

Run unit tests and integration/contract tests as needed. Check DTO shapes, serialization, object identity, equality, boundary conditions, and temporal consistency. On hot paths, benchmark allocations, latency, and memory. If copying breaks valid behavior, adjust boundaries instead of silently altering meaning.

## 12. Relationship to Other Code Smells

| Code Smell | Role Mutable Data May Play | Investigation Direction |
| --- | --- | --- |
| **Long Method** | Multiple steps mutate the same object, forcing readers to track state per step | Split phases, limit shared variables, or use named outputs |
| **Large Class** | One class holds mutable fields for unrelated responsibilities | Reassign ownership by invariants and reasons to change |
| **Duplicate Code** | Multiple places copy, validate, normalize, or update the same data | Confirm shared semantics, then centralize rules |
| **Feature Envy** | A service repeatedly mutates fields of another domain object | Move behavior to the owner or expose meaningful APIs |
| **Shotgun Surgery** | One state change requires updating multiple consumers/caches/observers | Define source of truth, reduce direct mutation sites |
| **Data Class** | Object holds only public fields/setters, letting many callers break invariants | Encapsulate Field, Move Method, or controlled domain modules |
| **Mutable Data** | Multiple aliases or unclear update timing | Defensive copies, immutable updates, ownership, and tests |

There is no automatic rule "Mutable Data → `Object.freeze` everywhere". Good changes protect the right invariants without turning every small update into giant copies or artificial boundaries.

## 13. Scenarios Requiring Different Judgments

### Scenario A — Input Array Sorted Inside a Reporting Function

~~~ts
function sortedSales(sales: Sale[]): Sale[] {
  return sales.sort((a, b) => a.amountCents - b.amountCents);
}
~~~

`sort` mutates the caller's array. If the function's contract is "return a sorted list without mutating input", use `[...sales].sort(...)` or `toSorted` when runtime supports it. If callers intentionally require in-place sorting to avoid allocation, switching to a copy can violate the contract. Test and clarify naming/types.

### Scenario B — Getter Returns Date Without a Setter

An `Invoice` has `readonly issuedAt: Date`. A caller grabs `issuedAt`, calls `setFullYear`, and alters the issue date. This is an alias to a mutable object. Store epoch milliseconds or return a fresh `new Date(...)`; for finalized historical invoices, protect state and write matching tests.

### Scenario C — Cache Returns Shared Object Across Requests

A cache stores `customerPreferences` and hands the exact object to each request. Request A edits `theme` to preview, and request B sees unexpected output.

**How to evaluate:** determine whether the cache owns state or only provides snapshots; use immutable value objects, copy-on-read, or a controlled update API. If preferences contain deeply nested data, shallow-copying the outer object is insufficient.

### Scenario D — Loop Building an Array of Millions of Items

A telemetry pipeline builds a new result array via `push` inside an internal function without sharing the array during construction. Someone asks to replace it with spread on each iteration to stay "immutable".

**How to evaluate:** local mutation with clear ownership is reasonable. Spreading after every element can create massive unnecessary copies. Keep appropriate complexity and publish the result only at the boundary; benchmark if constrained.

### Scenario E — Order State Shared Across Async Tasks

A mutable `Order` object is passed to confirmation, email-sending, and cache-update tasks. While the email task awaits I/O, status and address are updated.

**How to evaluate:** capture a snapshot of fields needed for sending at the confirmed business moment, yet still inspect transactions, versioning, and idempotency. Immutable snapshots prevent mid-task data changes, **not distributed transaction inconsistencies**.

### Scenario F — `structuredClone` Used to Clone a Domain Entity

A team calls `structuredClone(order)` expecting the clone to retain `order.confirm()`, private state, and constructor invariants. The result no longer behaves like a domain entity.

**How to evaluate:** do not use generic cloning to replace domain-object reconstruction. Export an appropriate snapshot DTO, validate, and hydrate via a factory; test round-trips, schema versions, and historical data.

### Scenario G — Every Read Deep-Clones "To Be Safe"

A service returns a large data tree, deep-cloning the whole tree on every query. Profiling shows soaring allocations and p99 latency breaching limits. The data is actually read-only and kept internal after hydration.

**How to evaluate:** confirm whether consumers truly need mutable copies. Provide controlled read-only views, value objects, query APIs, or shallow snapshots when elements are protected. Re-measure after changes and verify no new mutation path opened.

## 14. Mutable Data Review Checklist

- [ ] Identified **who creates, owns, and has permission to modify** the data.
- [ ] Located potential shared aliases: inputs, getters, caches, events, closures, async tasks.
- [ ] Distinguished **`const`, `readonly`, `Object.freeze`** from true runtime immutability.
- [ ] Checked **shallow copy vs. deeply nested structures**, not just copying the outer array.
- [ ] Checked `Date`, `Map`, `Set`, class instances, or special types with mutable semantics.
- [ ] Confirmed **business invariants**, units, valid values, and effective timing.
- [ ] Checked whether callers depend on direct mutation, reference identity, or legacy side effects.
- [ ] Wrote tests for **input mutation, output mutation, new-version updates, and invalid data**.
- [ ] Distinguished in-memory snapshots from **database synchronization and concurrent transactions**.
- [ ] Applied defensive copies at required boundaries and local mutation where appropriate.
- [ ] Considered O(n) cost, allocations, structural sharing, and hot-path benchmarks.
- [ ] Verified refactoring clarified **ownership and change paths**, not just syntax.

### Key Takeaways

**Immutable data and defensive copies are valuable when they stop one component from altering state that another component owns or depends on.** Start from specific aliasing and invariant problems, copy at the proper depth on both input and output, and provide meaningful update APIs when new versions are needed. Do not mistake `readonly` or shallow `Object.freeze` for absolute immutability; nor abandon efficient local mutation when properly controlled. The right refactoring makes behavior **easier to understand, easier to verify, and safer**, at an appropriate cost.

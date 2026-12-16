# Detecting Unintended State Changes via Shared References

Imagine a user opening an order preview screen. The screen only needs to display items sorted by SKU and attach a "bulk purchase" label. Yet after opening the screen, the item list in the shopping cart changes order, and the product properties in memory also gain the label. **An operation expected to only read data has accidentally modified state observed by other parts of the system.**

This is a classic scenario of the **Mutable Data** code smell: multiple components hold references to the same modifiable object or structure while the boundaries of **who is allowed to mutate, when it mutates, and who observes the changes** are unclear.

In the **Mutable Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson focuses on **how to detect unintended state changes via shared references**. Like smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, or *Shotgun Surgery*, symptoms must be verified with data flow, context, tests, and evidence; do not turn every object into an immutable structure by rote formula.

**Learning objectives:** recognize aliases and mutation, analyze propagation through shared objects, spot hidden writes, test a function expected to be "read-only", refactor using copies or new results, and recognize cases where intentional mutation remains appropriate.

## 1. The Issue Is Not Just "Using `let` Instead of `const`"

In JavaScript/TypeScript, a variable referencing an object can be copied **without copying the object**. Two variables pointing to the same object are called **aliases**. Mutating properties through one alias can be observed from the other.

```ts
const cart = {
  status: "draft",
  items: [{ sku: "BOOK-01", quantity: 1 }],
};

const anotherView = cart; // Both variables reference the same object.
anotherView.items[0].quantity = 3;

console.log(cart.items[0].quantity); // 3
console.log(anotherView === cart);    // true
```

`const` prevents **reassigning the binding** `cart`, but it does not prevent mutating object properties or array elements underneath that binding.

A function may contain no `cart = ...` line at all and still change `cart.items[0].quantity` or the `cart.items` array. Therefore, searching only for direct assignments to variable names is **insufficient** to detect mutation.

### Key Terms to Distinguish

| Concept | Practical Definition | Example |
| --- | --- | --- |
| **Shared reference** | Multiple variables/components reference the same object or collection. | `const view = order.address` |
| **Alias** | Another name for accessing the same object. | `const other = original` |
| **Mutation** | Changing the state of an existing object. | `item.quantity++`, `items.sort(...)` |
| **Unexpected mutation** | A change that a caller's contract or observing component does not expect. | A `preview` function mutating the live cart. |
| **Shallow copy** | Creates a new outer object/array, while nested objects inside may still share references. | `{ ...order }`, `[...items]` |
| **Defensive copy / snapshot** | Creates data independent deep enough for the fields needing protection at a boundary. | Mapping needed fields into a new DTO. |
| **Immutable value** | A value that does not change after creation, under a contract enforced at an appropriate level. | `Money` value object whose addition returns a new instance. |

**Mutable does not mean wrong.** An order transitioning from `draft` to `submitted` can be a valid business mutation. The smell appears when **effects are not clearly owned, predicted, or verified**, leading to data being mutated from places thought to be read-only.

## 2. Inspect the Reference Graph Before Tracing Bugs

Two components can share **the root object**, **a nested array**, or **items inside the array**. As long as even one level remains shared, mutations can still propagate.

```ts
const product = {
  sku: "P-01",
  tags: ["fragile"],
};

const cart = {
  items: [product],
};

const screenItems = cart.items;           // Same array.
const firstProduct = cart.items[0];       // Same element object.
const copiedCart = { ...cart };           // New outer object.
const copiedItems = [...cart.items];      // New outer array.

console.log(screenItems === cart.items);           // true
console.log(copiedCart === cart);                   // false
console.log(copiedCart.items === cart.items);       // true
console.log(copiedItems === cart.items);            // false
console.log(copiedItems[0] === cart.items[0]);      // true

firstProduct.tags.push("gift");
console.log(copiedItems[0].tags); // ["fragile", "gift"]
```

**Takeaways from the example:**

- `{ ...cart }` creates a new outer object, yet `items` still points to the old array.
- `[...cart.items]` creates a new array; each element object still points to the old object.
- Copying one level may be **sufficient** if you only need to sort the new array without mutating items; it is **insufficient** if code also mutates item properties or nested structures.

### Relationship Diagram

```mermaid
flowchart TD
    C["cart"] --> A["items: Array"]
    U["screenItems"] --> A
    K["copiedCart"] --> A
    A --> P["product P-01"]
    I["firstProduct"] --> P
    P --> T["tags: Array"]
    S["copiedItems: new Array"] --> P
```

This diagram shows **two different arrays can still hold the same element**. When investigating, ask: **which value is actually being mutated, and what reference paths reach it?**

## 3. Hidden Writes Frequently Overlooked

Not every mutation is written with an `=` sign. Learn to spot operations that mutate existing objects/arrays:

| Operation | What Can It Mutate? | What to Check |
| --- | --- | --- |
| `items.push(item)`, `splice`, `pop`, `shift` | Contents and length of the original array. | Are any aliases holding the array? |
| `items.sort(compare)`, `reverse()` | **Order of the original array**, not just display order. | Does the caller expect the source array to keep its order? |
| `item.tags.push("bulk")` | Nested array inside an item. | Is this item used anywhere else? |
| `order.totalVnd += feeVnd` | Property of an existing object. | Who owns the write? |
| `Object.assign(target, patch)` | Properties on **target**. | Is `target` a shared object? |
| `map.set(key, value)`, `set.add(value)` | Contents of `Map` or `Set`. | Is the collection shared by other parts? |
| `date.setHours(...)` | Contents of a `Date` object. | Does another component hold the same `Date` instance? |
| Library functions suffixed `InPlace` or APIs with output parameters | May mutate data passed in. | Read the API contract and tests, do not guess from the name. |
| Setters, proxies, or domain methods | May update state indirectly. | Trace actual calls and side effects. |

For example, `Array.prototype.sort` and `reverse` mutate **the receiver array**. `map` and `filter` create a new result array, yet **their callbacks can still mutate element objects**. An API returning a new value does not guarantee every operation inside is pure.

```ts
const items = [{ sku: "A", quantity: 1 }];

const labels = items.map(item => {
  item.quantity += 1; // Mutation, even though map is used.
  return item.sku;
});

console.log(items[0].quantity); // 2
console.log(labels);            // ["A"]
```

If a function is named `get...`, `preview...`, or `calculate...` yet writes to its inputs, a shared cache, or a service, that is a **signal to inspect the naming contract and side effects**; do not draw conclusions from the name prefix alone.

## 4. Walkthrough Case: Cart Preview Accidentally Mutates Source Data

Suppose a checkout system holds the cart in a shared store. The checkout screen and cart screen both reference the items. Confirmed requirements:

1. The preview displays items in **ascending SKU order**.
2. For line items with quantity **3 or more**, the preview adds a `"bulk"` label to the **displayed label list** if not already present.
3. The preview computes `lineTotalVnd = unitPriceVnd × quantity` and sums into `totalVnd`.
4. **Building the preview must not mutate the source cart**, including original item ordering and original tag lists.
5. Monetary and quantity values are already validated at the boundary; arithmetic stays within JavaScript's safe integer range.

In this case, item order and source tags are meaningful data: another screen uses them. If they are mutated, the preview screen's own output may look right, making the bug easy to overlook.

### 4.1. Before Refactoring: Write Boundaries Hidden

```ts
type MutableCartItem = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  tags: string[];
};

type MutableCart = {
  items: MutableCartItem[];
};

type PreviewLine = Readonly<{
  sku: string;
  lineTotalVnd: number;
  labels: readonly string[];
}>;

type CartPreview = Readonly<{
  lines: readonly PreviewLine[];
  totalVnd: number;
}>;

function buildCartPreview(cart: MutableCart): CartPreview {
  // sort mutates the cart.items array in place.
  const orderedItems = cart.items.sort((a, b) =>
    a.sku.localeCompare(b.sku)
  );

  const lines = orderedItems.map(item => {
    // push mutates the tags array inside the shared item.
    if (item.quantity >= 3 && !item.tags.includes("bulk")) {
      item.tags.push("bulk");
    }

    return {
      sku: item.sku,
      lineTotalVnd: item.unitPriceVnd * item.quantity,
      labels: [...item.tags],
    };
  });

  return {
    lines,
    totalVnd: lines.reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    ),
  };
}
```

Because the function returns a new preview object, a reviewer might assume it does nothing besides computation. Yet there are **two mutations** on the source data:

- `cart.items.sort(...)` changes the order of the `items` array on the cart.
- `item.tags.push("bulk")` mutates tags of qualifying items, even though `labels: [...item.tags]` on a later line creates a new array.

### 4.2. Observing the Bug Across Two Components Holding References

```ts
const cart: MutableCart = {
  items: [
    {
      sku: "Z-09",
      unitPriceVnd: 10_000,
      quantity: 3,
      tags: ["fragile"],
    },
    {
      sku: "A-01",
      unitPriceVnd: 20_000,
      quantity: 1,
      tags: [],
    },
  ],
};

const cartScreenItems = cart.items;
const selectedItem = cart.items[0]; // Item Z-09.

const preview = buildCartPreview(cart);

console.log(preview.lines.map(line => line.sku));  // ["A-01", "Z-09"]
console.log(preview.totalVnd);                    // 50_000
console.log(cartScreenItems.map(item => item.sku)); // ["A-01", "Z-09"]
console.log(selectedItem.tags);                   // ["fragile", "bulk"]
console.log(cartScreenItems === cart.items);      // true
```

This is a standalone example using `buildCartPreview` from Section 4.1. `cartScreenItems` aliases the source array; `selectedItem` aliases item `Z-09`. After opening the preview:

1. The cart screen observes that **item ordering changed** even though no sort was requested.
2. The component rendering `selectedItem` sees the `"bulk"` tag appear even though the user has not edited the cart.
3. Any tests checking only `preview.totalVnd === 50_000` can **pass** while the no-mutation contract is violated.

**Note:** because `sort` reorders the array, `selectedItem` remains the `Z-09` object even when `cart.items[0]` has become `A-01`. This also creates a risk where a component storing the "selected item" by **index** diverges from a component storing the item by **reference**.

### 4.3. Mapping Read and Write Paths

```mermaid
flowchart LR
    UI["CartScreen"] --> AR["cart.items"]
    P["buildCartPreview"] -->|sort: writes order| AR
    AR --> ITEM["CartItem Z-09"]
    D["SelectedItemPanel"] --> ITEM
    P -->|push: writes tags| TAG["Z-09.tags"]
    ITEM --> TAG
    P --> OUT["New CartPreview"]
```

The path `CartScreen → cart.items` is not a call path of the preview feature. Yet because both share the array, a write inside preview **becomes an observable change in CartScreen**. That is why reading only the call graph is not enough; you must trace the **reference graph** and write operations.

## 5. Refactoring to Keep Output While Avoiding Source Mutation

Keep display rules, SKU ordering, and calculations the same as before; only remove the unintended mutations.

### 5.1. Use a New Array for Sorting and Build Separate Display Labels

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  tags: readonly string[];
}>;

type Cart = Readonly<{
  items: readonly CartItem[];
}>;

type PreviewLine = Readonly<{
  sku: string;
  lineTotalVnd: number;
  labels: readonly string[];
}>;

type CartPreview = Readonly<{
  lines: readonly PreviewLine[];
  totalVnd: number;
}>;

export function buildCartPreview(cart: Cart): CartPreview {
  // Copy outer array; sort only mutates the copy.
  const orderedItems = [...cart.items].sort((a, b) =>
    a.sku.localeCompare(b.sku)
  );

  const lines = orderedItems.map(item => {
    // Do not write to item.tags: the bulk label belongs only to the preview.
    const labels = [...item.tags];
    if (item.quantity >= 3 && !labels.includes("bulk")) {
      labels.push("bulk");
    }

    return {
      sku: item.sku,
      lineTotalVnd: item.unitPriceVnd * item.quantity,
      labels,
    };
  });

  return {
    lines,
    totalVnd: lines.reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    ),
  };
}
```

In the snippet above, the types and function are presented as an **independent replacement** for Section 4.1—do not put two same-named definitions in one file. Preview results remain:

| Result | Before | After |
| --- | --- | --- |
| SKU order in preview | `A-01`, `Z-09` | `A-01`, `Z-09` |
| Labels on line `Z-09` | `["fragile", "bulk"]` | `["fragile", "bulk"]` |
| Total amount | 50,000 VND | 50,000 VND |
| Order in source cart | **Changed** | **Preserved** |
| Tags on source item `Z-09` | **Added "bulk"** | **Preserved** |

This is not merely cosmetic: it **fixes a side-effect bug** in the example because the contract stated that the preview operation must be read-only. In a real codebase, get acceptance tests or owner confirmation before declaring an old side effect a bug; if a caller accidentally relied on the mutation, migrate that caller according to an approved design.

### 5.2. Why Is a Shallow Copy Sufficient Here?

`[...cart.items]` creates a new array whose elements are still **the same objects**. That is **safe within the fixed function** because it only reads each item's properties, does not reassign `item.quantity`, does not write to `item.tags`, and does not pass the alias to a collaborator that might mutate it.

If a later step did `orderedItems[0].quantity++` or passed the item to a mutating function, copying the array alone would **no longer be enough**. The rule is to **copy to the depth needed to isolate writes that can actually occur**, without assuming "spread means immutable".

### 5.3. Testing Both Output and Input State

Vitest example (assuming `buildCartPreview` is exported from `cart-preview.ts` as above):

```ts
import { expect, it } from "vitest";
import { buildCartPreview } from "./cart-preview";

it("builds accurate preview while preserving the entire source cart", () => {
  const cart = {
    items: [
      {
        sku: "Z-09",
        unitPriceVnd: 10_000,
        quantity: 3,
        tags: ["fragile"],
      },
      {
        sku: "A-01",
        unitPriceVnd: 20_000,
        quantity: 1,
        tags: [],
      },
    ],
  };

  const before = structuredClone(cart);
  const originalItems = cart.items;
  const originalFirstItem = cart.items[0];

  const result = buildCartPreview(cart);

  expect(result).toEqual({
    lines: [
      { sku: "A-01", lineTotalVnd: 20_000, labels: [] },
      { sku: "Z-09", lineTotalVnd: 30_000, labels: ["fragile", "bulk"] },
    ],
    totalVnd: 50_000,
  });
  expect(cart).toEqual(before); // Does not mutate any source data.
  expect(cart.items).toBe(originalItems);
  expect(cart.items[0]).toBe(originalFirstItem);
});

it("repeated calls do not accumulate tags on the source", () => {
  const cart = {
    items: [{
      sku: "Z-09",
      unitPriceVnd: 10_000,
      quantity: 3,
      tags: ["fragile"],
    }],
  };

  const first = buildCartPreview(cart);
  const second = buildCartPreview(cart);

  expect(first).toEqual(second);
  expect(cart.items[0].tags).toEqual(["fragile"]);
  expect(first.lines[0].labels).toEqual(["fragile", "bulk"]);
});

it("does not add bulk label when quantity is below 3", () => {
  const result = buildCartPreview({
    items: [{
      sku: "A-01", unitPriceVnd: 20_000,
      quantity: 2, tags: ["fragile"],
    }],
  });

  expect(result.lines[0].labels).toEqual(["fragile"]);
  expect(result.totalVnd).toBe(40_000);
});
```

`structuredClone` is used here with **plain data objects** in an environment supporting this API; it creates a deep copy of supported data structures to compare before/after values. Do not assume it can copy functions, every class instance, resource handles, or all framework objects. If the runtime lacks support, build a manual schema-based snapshot or use an appropriate tool.

Checking `toEqual(before)` confirms **source values did not change**, while `toBe(originalItems)` and `toBe(originalFirstItem)` ensure the **reference identity** of the array and item was not unexpectedly replaced either. Repeated-call testing helps catch functions that accidentally accumulate state across invocations.

**Note:** these tests do not "prove all code is immutable"; they protect the contract of the tested call path. In a real system, add integration tests for stores, persistence, or subscribers that might observe side effects.

## 6. Secondary Symptom: Effects Appear Far From Their Origin

Mutation through shared references is hard to diagnose because **where the bug manifests is not where the bug is created**:

1. **A creates and owns the data.** For example, `CartStore` holds `cart.items`.
2. **B receives the same reference.** For example, the preview component receives `cart`.
3. **B mutates the object.** `sort` or `push`, sometimes buried deep inside a helper.
4. **C observes unexpected state.** For example, the cart screen, inventory checks, or callbacks using the same item.

When a bug reports "screen A reorders itself", reading only the statements in screen A may never find the root cause. You must trace **the data source and all sites with write access**.

### Using a Writer–Reader Table

| Shared Data | Who Creates/Owns? | Who Reads? | Who Can Write? | Desired Rule |
| --- | --- | --- | --- | --- |
| `cart.items` | Cart store | Cart view, checkout preview, audit | Cart-editing actions | Preview must not sort the source array. |
| `CartItem.tags` | Cart store | Preview, cart badges | Approved tag-management actions | Derived labels may only be built in preview. |
| `order.shippingAddress` | Order aggregate | UI, label service | Valid address-change command | Must not be mutated by a formatter. |
| `config.rateTable` | Configuration service | Pricing, reporting | Configuration update workflow | Must not be mutated by read-only services. |

This table represents **ownership assumptions** for learning practice, not a description of every architecture. In a real system, owners and write permissions must come from actual designs, contracts, and call paths.

### Runtime Traces Help Verify, Not Replace, Contracts

When investigating in dev/test environments, you can:

- Set breakpoints at write points such as `sort`, `splice`, `set`, or setters.
- Check identity with `===` for objects suspected of being shared.
- Record before/after value snapshots **in a controlled scope** to pinpoint which call caused the divergence.
- Trace actions/events dispatched before the bug appeared, including asynchronous operation order.
- Temporarily use mutation-detection helpers in test/dev according to runtime capabilities, without treating them as replacements for business tests.

Do not dump full order data or personal information into production logs for debugging; prefer non-sensitive IDs, action names, and necessary metadata per security policy.

## 7. Effects of `Readonly`, `Object.freeze`, and Copies

The following techniques address **different layers of the problem**:

| Technique | What Does It Protect? | What Does It Not Protect Automatically? |
| --- | --- | --- |
| `const binding` | Prevents reassigning the variable name in scope. | Does not prevent mutating nested properties/objects. |
| `Readonly<T>` | Type checker restricts assignment to top-level properties where that type is used. | Does not prevent runtime mutation; not automatically deep-readonly. |
| `readonly T[]` | Type checker restricts mutating operations through the array reference typed as readonly. | Does not automatically make nested item objects immutable. |
| `Object.freeze(obj)` | Prevents changing top-level properties at runtime where supported. | **Shallow** by default, does not freeze nested objects; Map/Set have separate internal behavior. |
| `{ ...obj }` | New outer object. | Nested objects/arrays may still be aliases. |
| `[...items]` | New outer array. | Element objects may still share references. |
| Schema-based snapshot/defensive copy | Isolates data needing protection from objects that might be mutated later. | Does not guarantee concurrency, transactional consistency, or external state. |
| Immutable value object | Groups invariants and behavior returning new values per contract. | Does not automatically handle all ORM, JSON, or external API interactions. |

### Example: `Readonly` Is Not Deep Freeze

```ts
type Profile = Readonly<{
  name: string;
  preferences: { theme: "light" | "dark" };
}>;

const profile: Profile = {
  name: "Lan",
  preferences: { theme: "light" },
};

// profile.name = "Mai"; // TypeScript will report an error.
profile.preferences.theme = "dark"; // Still compiles.
```

If you want deeper immutability at the type level, declare nested readonly or use a suitable deep-readonly type, **alongside clear ownership and object construction rules**. TypeScript types are erased at runtime, so other JavaScript code or a mutable alias can still mutate the same object.

### Example: `Object.freeze` Is Also Shallow by Default

```ts
const settings = Object.freeze({
  region: "VN",
  shipping: { minOrderVnd: 500_000 },
});

settings.shipping.minOrderVnd = 300_000;
console.log(settings.shipping.minOrderVnd); // 300_000
```

`Object.freeze` here only freezes the outer object; `shipping` remains mutable. For objects like `Date`, `Map`, and `Set`, understand the APIs that mutate **internal state**; freezing the outer object does not block `date.setTime(...)` or `map.set(...)` by default. If a truly immutable snapshot is required, choose a representation and mechanism suited to the data managed.

## 8. A Harder Bug: Shared References Across `await`

JavaScript can interleave asynchronous tasks within the same process. Between two blocks across an `await`, another callback or request can mutate a shared object. Two concurrent CPU threads are not needed for this bug to appear.

```ts
type Address = {
  street: string;
  city: string;
};

type OrderDraft = {
  id: string;
  address: Address;
};

async function authorizeAndCreateLabel(
  draft: OrderDraft,
  authorize: (orderId: string) => Promise<void>,
  createLabel: (address: Address) => Promise<void>
): Promise<void> {
  const addressForLabel = draft.address; // Alias, not yet a snapshot.
  await authorize(draft.id);
  await createLabel(addressForLabel);
}
```

Suppose after `authorize` begins, another screen still allows editing `draft.address.city`. When `authorize` finishes, `addressForLabel` sees **the new city**, even though the variable was assigned before `await`. If business rules require keeping **the address at the moment order confirmation began**, this is a bug.

### 8.1. Choose the Observation Point According to Contract

If confirmation must capture an address snapshot at the start:

```ts
async function authorizeAndCreateLabel(
  draft: OrderDraft,
  authorize: (orderId: string) => Promise<void>,
  createLabel: (address: Readonly<Address>) => Promise<void>
): Promise<void> {
  // Address here only has two strings: shallow copy suffices.
  const addressAtConfirmation = {
    street: draft.address.street,
    city: draft.address.city,
  };
  const orderId = draft.id;

  await authorize(orderId);
  await createLabel(addressAtConfirmation);
}
```

If the address has nested fields like `location.coordinates`, copy/normalize enough fields so no relevant mutable alias remains. Also, do not assume `createLabel` does not mutate its input solely because its signature takes `Readonly<Address>`; runtime behavior and non-TypeScript modules must be inspected.

### 8.2. Snapshots Do Not Replace Consistency Controls

In some businesses, **capturing the address before payment** is right. In others, the address must be **locked at order placement** or data version verified before creating a shipping label. If a user edits the address mid-flight, the system may need to:

- Set status to `submitted` and forbid further direct edits.
- Use version/optimistic locking to detect changes.
- Read data from a committed order record.
- Ensure payment, label creation, and events have ordering/transactions or proper compensating mechanisms.

**This is a business and consistency decision**, not completely solved by `{ ...address }`. When refactoring, do not change when a snapshot is taken without verifying the contract.

## 9. When Mutation Is Intentional and Should Be Kept

There is no rule that every state change must be eliminated. An order aggregate commonly needs to transition state via commands:

```ts
type OrderStatus = "draft" | "submitted";

class Order {
  private status: OrderStatus = "draft";

  submit(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be submitted");
    }
    this.status = "submitted";
  }

  getStatus(): OrderStatus {
    return this.status;
  }
}
```

Here `submit` **intends to mutate state**, enforces transition rules itself, and has an accurate name. The situation would be different if `getStatus` secretly called `submit`, or a formatter mutated `status` through a shared object.

Mutation can make sense when:

- A clear owner is responsible for the object's entire lifecycle.
- The API **explicitly states** the write operation, with preconditions, postconditions, and error handling.
- Callers know when state changes rather than depending on a hidden side effect.
- Mutation is needed for performance/data volume, backed by measurements and bounded sharing scope.
- Frameworks or ORMs require specific state-mutation mechanisms; invariants and transactions must be protected per contract.

**Do not turn every mutation into copying huge structures**, because that also carries memory, compute, and synchronization costs. Reduce the **scope and surprise** of mutation before trying to ban it entirely.

### Choosing a Technique Based on the Observed Problem

| Symptom | Technique / Direction to Try | Verification Criteria |
| --- | --- | --- |
| Query, formatter, or preview mutates input | **Separate Query from Modifier**, produce new result | Output stays accurate; input is untouched. |
| Source array gets sorted/reversed in a read-only helper | **Defensive copy** of array before operation | Source order unchanged; items not mutated afterwards. |
| Multiple places edit the same object fields | **Encapsulate Variable/Field** and move mutation to owner | Callers retain needed contract, invariants hold. |
| An object goes through multiple meaning-changing phases | **Split Variable** or explicit state model | Intentional update steps are not lost. |
| Value state needs immutable representation | **Replace Reference with Value** or value object by context | Copying/equality/serialization match semantics. |
| Mutable data shared across requests | Isolate state per request, snapshot, or immutable boundary | No data leaks and no new races introduced. |
| Valid mutation in an aggregate | Keep clearly named write method checking invariants | State transitions, transactions, and events match contract. |

No technique is automatically right. For example, **Replace Reference with Value** fits when data carries value semantics; do not copy an entity with independent identity and lifecycle without considering ownership.

## 10. Diagnostic Process for State Changes via Aliases

```mermaid
flowchart TD
    A["Unexpected value change detected"] --> B["Identify mutated object/array"]
    B --> C["Map aliases: who creates, reads, holds reference"]
    C --> D["Find direct and indirect writers"]
    D --> E["Check owner/reader contracts"]
    E --> F{"Is mutation intentional?"}
    F -- "Yes" --> G["Encapsulate mutation and test invariants"]
    F -- "No" --> H["Test unchanged input, build separate output/snapshot"]
    G --> I["Run tests, inspect diff, check remaining aliases"]
    H --> I
    I --> J{"Behavior correct with no side effects?"}
    J -- "No" --> K["Investigate further, fix, or revert"]
    K --> B
    J -- "Yes" --> L["Document ownership boundary and stop"]
```

A practical process small enough for code reviews:

1. **Name the exact data that changed.** E.g. "order of `cart.items` changed after opening preview", not just "state is wrong".
2. **Identify the data owner.** Who creates the object? Who has permission to mutate it? Is it a snapshot, cache, UI state, or entity?
3. **List aliases.** Find places holding the array/object, shallow copies, and references passed to other methods.
4. **Find all writes.** Not only `=` but also `sort`, `push`, `splice`, setters, `Map.set`, `Date.set...`, and mutating libraries.
5. **Confirm read/write timing.** Especially with callbacks, events, `await`, caches, singletons, or cross-request state.
6. **Write a reproducing test.** Check before/after state, identity to preserve, output, and relevant subscribers.
7. **Pick the smallest change.** Copy at the right depth, build a new projection, move mutation to an owning command, or capture a snapshot at the boundary.
8. **Re-verify.** Run typecheck/tests/integration per risk level, inspect the diff, verify no changes to I/O order, errors, persisted data, or external APIs.
9. **Stop once the goal is met.** You do not need to rewrite the whole project to an immutable architecture just to fix a `sort` mutating the wrong array.

### Evidence and Tool Limitations

| Evidence | Helps Confirm | Cannot Prove Alone |
| --- | --- | --- |
| `===` between two objects | Two variables point to the same object at check time. | Does not verify all nested objects inside both structures. |
| Comparing before/after snapshots | Which values changed within test scope. | Does not necessarily pinpoint the exact statement causing the bug. |
| Readonly type/checker | Writes violating types within type-check scope. | Does not stop mutable aliases or unchecked runtime code. |
| Breakpoint at writer | Write site and call stack of the observed run. | Does not cover every rare branch or untriggered async path. |
| Integration tests | Behavior across store, API, or persistence in test scenarios. | Does not absolutely guarantee all environments and concurrent interactions. |
| Count of places mutating same state | Suggests coupling risk and unclear ownership. | No fixed count threshold automatically defines a design smell. |

## 11. Relationship to Other Code Smells

| Related Smell | What Can Mutable Data Cause? | Verification Question |
| --- | --- | --- |
| **Long Method** | A long method mutates many intermediate variables, making state at each step hard to trace. | Which variables are outputs, which are mutated via alias, can pure functions be extracted? |
| **Large Class** | A large class both owns and lets many methods mutate shared state. | Which fields have separate owners, is Extract Class needed? |
| **Feature Envy** | An external helper reads and writes too many properties of another object. | Does the behavior truly belong to the data owner, or is it an independent calculation? |
| **Duplicate Code** | State update rules are duplicated in multiple places and gradually diverge. | Is there one shared invariant to centralize, or independent policies? |
| **Shotgun Surgery** | Changing one field forces many writers/readers to change alongside. | Should state be encapsulated behind a more stable interface? |
| **Long Parameter List** | A function receives many mutable objects and mutates them unexpectedly. | Can it return clearer results, limit aliases, or group data meaningfully? |
| **Data Clumps** | Multiple state properties always travel together yet are mutated piecemeal. | Is there a value object or shared valid state needing protection? |

**Be careful:** splitting a *Long Method* by turning temporary variables into fields on a singleton so multiple methods can mutate them can **worsen the Mutable Data smell**. Refactoring must consider both responsibilities and data flow, not just reducing method length.

## 12. Practice Exercise: Address Mutated by a Formatter

Consider a shipping label generator. Two components both hold the order's address:

```ts
type Address = {
  street: string;
  city: string;
  countryCode: "VN" | "SG";
};

type Order = {
  id: string;
  shippingAddress: Address;
};

function formatShippingLabel(address: Address): string {
  address.street = address.street.trim();
  address.city = address.city.trim();
  return address.street + ", " + address.city
    + " (" + address.countryCode + ")";
}

const order: Order = {
  id: "ORD-1",
  shippingAddress: {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    countryCode: "VN",
  },
};

const formAddress = order.shippingAddress;
const label = formatShippingLabel(order.shippingAddress);
```

**Business assumption:** the formatter only produces a label with leading/trailing whitespace trimmed; an address on an order not yet edited via a confirmation command must retain **the raw values** so the user can continue editing in the form.

### Questions

1. How many references to the same `Address` object are explicitly shown in the example? Are `order.shippingAddress` and `formAddress` the same object?
2. Which statements mutate state unexpectedly? Can `label` be right while source data is wrong?
3. If the input is replaced by `const cloned = { ...order }` and then `formatShippingLabel(cloned.shippingAddress)` is called, does that solve the bug? Why?
4. Rewrite `formatShippingLabel` so it returns the same label string **without mutating `Address`**.
5. If the address later has `location: { lat, lon }` and the formatter adjusts coordinates, what copying approach is sufficient? What else must be checked?
6. If the business confirms it needs to **normalize and save** the address when the user clicks "Confirm", should that live in the formatter or in a command with a clear name, tests, and owner?

### Suggested Solution

`order.shippingAddress` and `formAddress` are two reference paths to **the same object**. `formatShippingLabel` mutates `street` and `city` via property assignments. The produced `label` has the correctly trimmed label, yet `formAddress.street` simultaneously changed to `"12 Tran Phu"` even though the user never confirmed.

`{ ...order }` is a shallow copy: `cloned` differs from `order`, yet `cloned.shippingAddress === order.shippingAddress` is still `true`. If the formatter mutates `cloned.shippingAddress`, the original order is still modified.

Fix for the formatter:

```ts
type ReadonlyAddress = Readonly<{
  street: string;
  city: string;
  countryCode: "VN" | "SG";
}>;

function formatShippingLabel(address: ReadonlyAddress): string {
  const street = address.street.trim();
  const city = address.city.trim();
  return street + ", " + city + " (" + address.countryCode + ")";
}
```

Here `street` and `city` are **new strings** returned by `trim`; no assignment is written back to the input object. With this type, TypeScript also warns when code attempts `address.street = ...` during type-checking, though true non-mutation still needs tests.

```ts
import { expect, it } from "vitest";
import { formatShippingLabel } from "./shipping-label";

it("formats label without mutating source address", () => {
  const address = {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    countryCode: "VN" as const,
  };
  const before = { ...address };

  const label = formatShippingLabel(address);

  expect(label).toBe("12 Tran Phu, Da Nang (VN)");
  expect(address).toEqual(before);
});
```

In the test example, `formatShippingLabel` is assumed to be exported from `shipping-label.ts`; the implementation needs `export` added when placed in an actual module.

If there is a nested `location` that gets mutated, shallow copy retains the old coordinate reference; you must create a new child object/map fields individually or use a schema-appropriate snapshot mechanism. When the business wants to normalize **and persist** data, that is an **intentional state-changing command** like `confirmShippingAddress(...)`: check permissions, invariants, transactions, and appropriate tests rather than letting a formatter write on its own.

### Quick Self-Check

| Situation | How to Assess |
| --- | --- |
| `const x = shared; x.value = 2` | Mutates shared object; `const` does not stop it. |
| `const y = { ...shared }; y.nested.value = 2` | Can still mutate nested object referenced by `shared`. |
| `const sorted = [...items].sort(compare)` | Does not change order of `items`, **provided the callback does not mutate items**. |
| `items.map(item => { item.tags.push("x"); return item; })` | Creates a new array yet still mutates the source items. |
| `readonly tags: readonly string[]` | Blocks many writes through this type at compile time; not a deep freeze at runtime. |
| `await externalCall(); use(sharedAddress)` | May use newer state if alias changed while waiting. |
| `order.submit()` changes `status` after validation | Intentional mutation if it belongs to the right owner and contract. |

## 13. Checklist for Reviewing State Changes via Shared References

1. **Which object actually changed?** Have you distinguished outer array, elements, nested objects, and source data?
2. **Which aliases see that object?** Which components, caches, stores, callbacks, or requests hold a reference?
3. **Are any writes hidden behind methods?** `sort`, `push`, `Map.set`, `Date.set...`, setters, or libraries?
4. **Does the function contract permit writing?** Is a preview/query function accidentally altering input?
5. **Is state ownership defined?** Who has permission to change it, at what business step, and what validation is needed?
6. **How deep are copies being used?** Does spreading/copying an array still retain aliases to nested objects?
7. **Are `Readonly` and `Object.freeze` understood accurately?** Is code mistakenly relying on deep or runtime protection?
8. **Is data-capture timing right?** Could `await`, listeners, or concurrent requests mutate state between steps?
9. **Are input-protection tests written?** Comparing before/after values, results, repeated calls, and identity when contract requires?
10. **Does refactoring alter behavior relied upon by consumers?** Do bug fixes need to be separated from pure structural changes?
11. **Are there performance or compatibility risks?** Copying large data, ORM proxies, public APIs, module state, serialization?
12. **Are stopping criteria clear?** Have unexpected mutations been removed at necessary boundaries without rewriting the whole application?

**Conclusion:** State changes via shared references harm maintainability not because objects are mutable, but because **one component can alter data that another component expects to stay unchanged**. To diagnose accurately, trace **object identity → aliases → write sites → affected readers → ownership contract**, then use reproducing tests and pick the right level of copying, encapsulation, or intentional mutation. Doing so clarifies responsibilities, reduces state-propagation risks, and keeps the system adaptable without banning every mutation.

# Tracking Multiple Places That Can Mutate the Same Value

> **Chapter:** Mutable Data  
> **Focus:** When the result of a calculation or business state can be changed from multiple locations, readers must trace all write paths — including indirect changes via references, callbacks, storage, or asynchronous operations. This lesson guides you in verifying root causes, setting ownership boundaries, and choosing appropriate refactorings instead of banning all forms of mutation.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **variable reassignment**, **mutating object contents**, **mutating via an alias**, and **mutating shared data outside the process**.
2. Map all **read – write – reference-passing** sites of a value, even when mutations occur in helpers, callbacks, setters, event handlers, or another execution flow.
3. Recognize the risks of multiple writers: **broken invariants**, partial updates, out-of-sync derived data, silent effects on callers, **lost updates**, and unpredictable execution order.
4. Distinguish **Mutable Data** from Long Method, Large Class, Feature Envy, Shotgun Surgery, and situations where local mutation remains completely reasonable.
5. Use evidence from contracts, data flow, tests, bug history, and concurrency characteristics to choose **Encapsulate Variable**, **Encapsulate Collection**, **Separate Query from Modifier**, immutable snapshots, **Change Reference to Value**, or transactions/versioning where appropriate.

## 1. When Does Mutable Data Become a Code Smell?

**Mutable data** is data that can be changed after creation. Change itself is not a bug: a loop counter, a cache with clear ownership, an entity updating state through a business API, or a database transaction can all be sound designs.

Risk arises when an important value has **multiple write paths that consumers cannot see or control**, forcing maintainers to remember the entire interaction history just to determine its value at a point in time.

~~~typescript
type CartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

const lines: CartLine[] = [
  { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 1 }
];

const checkoutLines = lines;
checkoutLines[0].quantity = 2;

// lines[0].quantity is now 2 as well.
~~~

**checkoutLines** and **lines** reference the same array and the same inner object. There is no direct assignment to **lines[0]** at the mutation site, yet the value read through **lines** changed.

A practical design warning is: **"To know why this field has its current value, how many places with write access do I have to find and inspect?"**

### 1.1. Three Questions More Important Than the Count of `let`

| Question | Why It Matters | Signs to Inspect |
| --- | --- | --- |
| **Who owns the data?** | A clear boundary is needed to decide valid values and when changes are allowed. | Public mutable fields, objects passed across many layers, global caches. |
| **Who can write?** | All write paths must obey the same invariants and business ordering. | Open setters, direct mutation through nested objects, listeners, plugins. |
| **Who depends on the value?** | Changes can affect places holding the same reference or reading later. | UI, pricing quotes, database saves, background jobs, events. |

If many components **only read** an unchanged value, that is not "multiple writers". If multiple operations **write through a controlled API**, the risk may already be significantly reduced even if the entity remains mutable.

### 1.2. Distinguishing Mutation from Variable Reassignment

~~~typescript
let currentCart = { totalVnd: 100_000 };
const originalCart = currentCart;

currentCart = { totalVnd: 200_000 }; // Reassigns the currentCart binding.
// originalCart.totalVnd is still 100_000.

originalCart.totalVnd = 300_000;     // Mutates the old object.
// originalCart.totalVnd is 300_000.
// currentCart.totalVnd is still 200_000.
~~~

**Reassigning a variable** makes the variable point to another value/object; **mutating an object field** changes state observed by every alias of that object. In JavaScript/TypeScript, primitives like **number**, **string**, and **boolean** are not mutated "inside"; operations produce new values and reassign them. For objects/arrays, multiple variables can hold the same reference.

Do not conclude a method is "pure" just because it does not reassign its parameters: **the method can still mutate the object passed into it**.

## 2. Indirect Mutation Forms Easily Overlooked

### 2.1. Aliases of the Same Object

~~~typescript
const order = {
  customer: { name: "An", address: { city: "Da Nang" } }
};

const customer = order.customer;
customer.address.city = "Hue";

// order.customer.address.city is also "Hue".
~~~

The direct write occurs at **customer.address.city**, yet someone reading **order.customer.address.city** might not see any function mutating **order**. When tracing data, identify the shared **object identity**, not just a single variable name.

### 2.2. Spread and Shallow Copies Do Not Sever All Links

~~~typescript
const original = {
  id: "ord-1",
  destination: { countryCode: "VN", city: "Ha Noi" }
};

const copy = { ...original };
copy.id = "ord-2";
copy.destination.city = "Da Nang";

// original.id is still "ord-1".
// original.destination.city has become "Da Nang".
~~~

**{...original}** creates a new outer object, but **destination** remains a shared nested object. Similarly, **[...items]** creates a new array without automatically cloning each element object.

### 2.3. `const` Does Not Make Objects Immutable

~~~typescript
const settings = { retry: { attempts: 3 } };
settings.retry.attempts = 5; // Valid.
~~~

**const** only prevents reassigning the **settings** binding. It does not prevent mutating fields inside the object.

### 2.4. `Readonly` Is a Type-Checking Constraint

~~~typescript
type ReadonlyOrder = Readonly<{
  id: string;
  tags: string[];
}>;

const order: ReadonlyOrder = {
  id: "ord-1",
  tags: ["priority"]
};

// order.id = "ord-2"; // TypeScript reports an error for reassigning id.
order.tags.push("gift"); // Nested array can still be mutated.
~~~

**Readonly** here is **shallow**. Even with a **DeepReadonly** structure provided by a library or type utility, type constraints do not replace runtime validation and change control; JavaScript code, type casts, reflection, or other APIs can bypass static restrictions.

### 2.5. Getters, Setters, and Methods Can Hide Write Paths

~~~typescript
class Account {
  private balanceVnd = 0;

  set balance(valueVnd: number) {
    this.balanceVnd = valueVnd;
  }

  get balance(): number {
    return this.balanceVnd;
  }
}
~~~

The assignment **account.balance = 10_000** actually invokes the setter. If the setter is public and does not enforce invariants, any caller can create an invalid balance. Searching only for **balanceVnd = ...** inside the class will not reveal all **write triggers** elsewhere.

### 2.6. Harder-to-Spot Sources of Mutation

| Write Path | Example | What to Check |
| --- | --- | --- |
| **Helper receiving a mutable object** | **normalizeInput(order)** mutates fields on order. | Does the contract state the helper mutates input? What aliases do callers hold? |
| **Callback/listener** | **onChange(state => state.count++)**. | Who registers and invokes the callback, and when does it run? |
| **Closure** | Multiple functions mutate **let cacheValue** inside a factory. | Which functions can hold and mutate the same closed-over variable? |
| **State store/framework** | Actions, reducers, middleware, effects, or store setters. | Which paths can update the same key, and how is state immutability guaranteed? |
| **ORM/tracked entity** | Object read from a Unit of Work is modified and then flushed. | Is there dirty checking, identity map, cascades, or hooks writing to the DB? |
| **Cache/Map/Set** | **cache.get(id).status = ...**, **map.set(key, value)**. | Is the returned value a mutable reference? Does the cache have shared scope? |
| **Plugin/event handler** | Handler edits shared context or updates records. | Which consumers have call and write access, even outside the repo? |
| **Database/shared storage** | Two services write the same row or key. | Transactions, optimistic locking, retries, and data versioning. |

Not every case requires the same fix. First, **identify the target and sharing scope**: same object in one process, same file, same cache, same database row, or same stored message.

## 3. Tracing a Value Along the **Read – Write – Alias – Effect** Path

For complex data, instead of asking "Who calls this method?", ask:

1. **Where is the value created?** API input, constructor, database, cache, file, or a computation?
2. **Which names/references point to it?** Are there shallow copies, nested fields, array elements, closures, or identity maps?
3. **What write paths exist?** Field assignments, **push/splice/sort**, mutable methods, setters, callbacks, ORM flushes, or database updates?
4. **What conditions allow writing?** Status, role, transaction, balance checks, timing conditions, and business rules?
5. **Who reads after a write?** Calculation functions, UI, logs, serializers, event publishers, or background jobs?
6. **Who determines ordering?** Synchronous call flow, **await**, queues, retries, other requests, or external systems?

### 3.1. Distinguishing Definition, Mutation, and Read

~~~typescript
const cart = {
  lines: [{ sku: "BOOK-1", quantity: 1, unitPriceVnd: 100_000 }]
};
const currentLines = cart.lines;            // Creates alias.
const firstLine = currentLines[0];          // Aliases line-item object.
firstLine.quantity = 3;                     // Writes through alias.
const quantity = cart.lines[0].quantity;    // Reads: 3.
~~~

Trace table:

| Step | Location | Kind | Same Original Data? | Consequence |
| --- | --- | --- | --- | --- |
| 1 | **cart.lines** | Initializes array and line-item object. | Source. | quantity = 1. |
| 2 | **currentLines = cart.lines** | Creates alias to array. | Yes. | No copy. |
| 3 | **firstLine = currentLines[0]** | Creates alias to object. | Yes. | No copy. |
| 4 | **firstLine.quantity = 3** | Field write. | Yes. | Mutates object observed via cart. |
| 5 | **cart.lines[0].quantity** | Field read. | Yes. | Reads 3. |

When debugging, follow **object identity** and reference relationships; searching for the string **cart.lines[0].quantity =** will miss the write at step 4.

### 3.2. Mapping Ownership and Impact Paths

~~~mermaid
flowchart LR
    A["CartState.lines\nArray + CartLine objects"] --> B["Catalog UI\naddLineFromCatalog"]
    A --> C["Mobile sync\nsetQuantityFromMobile"]
    A --> D["Import job\nreplaceLinesFromImport"]
    A --> E["Checkout\nquoteCart"]
    A --> F["Preview component\nholds lines alias"]
    B -- "write" --> A
    C -- "write" --> A
    D -- "write" --> A
    E -- "read" --> A
    F -- "read via alias" --> A
~~~

In the diagram, the same array object can be touched from multiple sources. **Read** paths by themselves do not corrupt data; the risk is that **three write paths** might not share the same validation, and a preview holding an alias can observe changes after thinking the data was finalized.

### 3.3. Write-Site Inventory Table

| Location | Mutated Data | Pre-Mutation Condition | Invariant to Keep | Affected Readers |
| --- | --- | --- | --- | --- |
| Catalog add | **cart.lines.push(...)** | Cart is still OPEN. | Line has valid SKU and quantity. | Checkout, preview, serializer. |
| Mobile quantity | **line.quantity = ...** | Cart OPEN, SKU exists. | Valid quantity, total calculated accurately. | Checkout and all aliases of line. |
| Import replace | **lines.splice(...)** | Cart OPEN. | Overall array structure valid. | Preview holding array reference. |
| Checkout status | **cart.status = ...** | Cart OPEN, eligible. | Finalized cart cannot be illegally modified. | Catalog, mobile, persistence. |

This table is an **initial hypothesis** that must be checked against real code and requirements. A complete table must also document writes coming from ORMs, caches, listeners, and other processes if present.

## 4. Walkthrough Example: A Shopping Cart With Multiple Allowed Writers

Suppose a system selling educational products has three cart update paths: the catalog UI adds items, the mobile app changes quantities, and a sync job replaces all line items.

To focus on mutable boundaries, this lesson uses an **illustrative contract**:

- The cart has status **OPEN** or **CHECKED_OUT**; only OPEN allows changing lines.
- Each line has an SKU, unit price in VND, and quantity; for comparison examples, input data is already valid and SKUs are unique within a cart.
- Subtotal is the sum of **unitPriceVnd × quantity**, excluding tax/fees/discounts.
- **Full import operation** preserves lines in the order submitted.
- Update paths must not modify lines of a CHECKED_OUT cart.
- Code only manages state **in memory**, without implementing persistence or protecting against concurrent updates from multiple requests.

These assumptions are pedagogical examples, **not default rules for every cart system**. Negative quantities, oversized prices, duplicate SKUs, permissions, and selling-price snapshots require separate specification.

### 4.1. Before Refactoring: Standalone Functions Receiving a Mutable Object

~~~typescript
type CartStatus = "OPEN" | "CHECKED_OUT";

type CartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type CartState = {
  status: CartStatus;
  lines: CartLine[];
};

function addLineFromCatalog(
  cart: CartState,
  line: CartLine
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  cart.lines.push({ ...line });
}

function setQuantityFromMobile(
  cart: CartState,
  sku: string,
  quantity: number
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  const line = cart.lines.find(item => item.sku === sku);
  if (!line) throw new Error("Unknown SKU");
  line.quantity = quantity;
}

function replaceLinesFromImport(
  cart: CartState,
  lines: readonly CartLine[]
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  cart.lines.splice(
    0,
    cart.lines.length,
    ...lines.map(line => ({ ...line }))
  );
}

function quoteSubtotalVnd(cart: CartState): number {
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

These three write paths **do not necessarily have bugs** with valid input: they all check OPEN and preserve the calculation. The latent design issues are:

1. Any caller with **CartState** can call **cart.lines.push(...)**, **cart.lines[0].quantity = ...**, or **cart.status = ...** without going through the functions above.
2. The OPEN rule is duplicated across three functions; adding a LOCKED status or update permission forces maintainers to check multiple places.
3. Readers of **quoteSubtotalVnd** cannot tell how many places might mutate lines between two calls.
4. **replaceLinesFromImport** preserves array identity using **splice**; anything holding an alias to **cart.lines** sees the new contents. Changing to **cart.lines = newLines** leaves old aliases holding the old array — a reference-behavior change that must be checked.
5. If write authority spreads to other modules, different parties may apply different validation and produce inconsistent invariants.

**Why not eliminate all mutation immediately?** A mutable cart with clear boundaries can still be easy to understand, save copies, and fit an entity with a lifecycle. The first goal is **a single owner of the modification rules**, not forcing every operation to return a new object.

### 4.2. A Write Bypassing the API Causes a Subtle Bug

~~~typescript
const cart: CartState = {
  status: "OPEN",
  lines: [{ sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 1 }]
};

const previewLines = cart.lines;
const previewFirstLine = previewLines[0];

// Another screen holds the reference and mutates directly:
previewFirstLine.quantity = 10;

// Checkout calculates 1,000,000 VND, even though setQuantityFromMobile was never called.
const subtotalVnd = quoteSubtotalVnd(cart);
~~~

Here, the quoting function is completely accurate for the **state it receives**, yet the source of the quantity change is hidden behind an alias. If a product bug reports "cart quantity increased by itself", **reading quoteSubtotalVnd alone is not enough** to find the root cause.

### 4.3. Defining Ownership Boundaries Before Creating a Class

Refactoring hypothesis: the cart needs a **single owner of lines and status**; all mutating operations must go through an API with business names, while readers receive a **snapshot** instead of internal mutable references.

This justifies considering **Encapsulate Collection** and **Encapsulate Variable**, not necessarily splitting out a separate service class for every operation.

### 4.4. After: Class Owns Mutation, Callers Receive Copies to Read

~~~typescript
class ShoppingCart {
  private status: CartStatus = "OPEN";
  private readonly lines: CartLine[] = [];

  addLine(line: CartLine): void {
    this.ensureOpen();
    this.lines.push({ ...line });
  }

  setQuantity(sku: string, quantity: number): void {
    this.ensureOpen();
    const line = this.lines.find(item => item.sku === sku);
    if (!line) throw new Error("Unknown SKU");
    line.quantity = quantity;
  }

  replaceLines(lines: readonly CartLine[]): void {
    this.ensureOpen();
    this.lines.splice(
      0,
      this.lines.length,
      ...lines.map(line => ({ ...line }))
    );
  }

  checkout(): void {
    this.ensureOpen();
    this.status = "CHECKED_OUT";
  }

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  getStatus(): CartStatus {
    return this.status;
  }

  getLinesSnapshot(): ReadonlyArray<Readonly<CartLine>> {
    return this.lines.map(line => ({ ...line }));
  }

  private ensureOpen(): void {
    if (this.status !== "OPEN") {
      throw new Error("Cart is not open");
    }
  }
}
~~~

Within the scope where **CartLine only contains primitive fields**, **map(line => ({...line}))** creates a new array and new line objects, so callers never receive the same internal references. The **ReadonlyArray<Readonly<CartLine>>** return type also helps TypeScript flag edits on the snapshot; the new copies are what provide runtime protection for inner objects, not just the **Readonly** keyword.

**Before/After Comparison:**

| Aspect | Public CartState | ShoppingCart |
| --- | --- | --- |
| Who can modify line items? | Any party holding a reference to cart/lines. | Through public API **addLine**, **setQuantity**, **replaceLines**; lines field is not exposed via standard API. |
| OPEN condition | Duplicated in helpers. | Centralized in **ensureOpen**. |
| How read data is passed | Can expose internal array/objects. | **getLinesSnapshot** creates copies for consumers. |
| Subtotal calculation | From current lines. | Still from current lines, same formula. |
| Updating CHECKED_OUT cart | Helpers have guards, but direct callers can bypass them. | Mutation API has guards; avoids exposing public status setter. |
| Structural change | Loose functions and public state. | One entity/state owner with meaningful methods. |

There is no absolute security boundary here: the JavaScript runtime and reflection/casting APIs have limits, and code in the same process can still intentionally bypass encapsulation. For callers adhering to the public contract, this design significantly reduces **unowned write paths**.

### 4.5. Choosing Where to Handle Validation

The post-refactoring code **does not yet add positive-quantity or unique-SKU checks**, because the purpose of this step is to preserve the behavior of valid update paths in the example.

If the product confirms:

- **quantity** must be a positive integer;
- **unitPriceVnd** must be a finite, non-negative integer within bounds;
- each SKU may appear only once in a cart;
- a CHECKED_OUT cart accepts no updates;

then validation should be added **at input boundaries and/or the owner**, with clear tests and error-handling policies. That may be a **behavioral change** for inputs the old code accepted, so do not silently bundle it into a PR labeled purely "refactor".

If requirements demand merging lines with duplicate SKUs rather than rejecting them, **addLine** must also be designed according to the confirmed rule. Method names should reflect actual behavior.

## 5. Verifying Refactoring with State and Alias Tests

### 5.1. Tests Preserving Behavior of Valid Usage Paths

The following Jest/Vitest example assumes the types, helpers, and **ShoppingCart** from Section 4 are in import scope:

~~~typescript
describe("cart mutation ownership", () => {
  const book: CartLine = {
    sku: "BOOK-1",
    unitPriceVnd: 100_000,
    quantity: 1
  };
  const video: CartLine = {
    sku: "VIDEO-1",
    unitPriceVnd: 50_000,
    quantity: 2
  };

  it("preserves totals for the same supported operations", () => {
    const before: CartState = {
      status: "OPEN",
      lines: []
    };
    const after = new ShoppingCart();

    addLineFromCatalog(before, book);
    after.addLine(book);
    addLineFromCatalog(before, video);
    after.addLine(video);

    expect(quoteSubtotalVnd(before)).toBe(200_000);
    expect(after.subtotalVnd()).toBe(200_000);

    setQuantityFromMobile(before, "BOOK-1", 3);
    after.setQuantity("BOOK-1", 3);

    expect(quoteSubtotalVnd(before)).toBe(400_000);
    expect(after.subtotalVnd()).toBe(400_000);

    const replacement = [
      { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 }
    ];
    replaceLinesFromImport(before, replacement);
    after.replaceLines(replacement);

    expect(quoteSubtotalVnd(before)).toBe(200_000);
    expect(after.subtotalVnd()).toBe(200_000);
  });

  it("does not let a returned snapshot modify internal lines", () => {
    const cart = new ShoppingCart();
    cart.addLine(book);

    const snapshot = cart.getLinesSnapshot();
    // Cast only to simulate a JS consumer or cast bypassing
    // compile-time Readonly restrictions.
    (snapshot[0] as CartLine).quantity = 99;

    expect(cart.subtotalVnd()).toBe(100_000);
    expect(cart.getLinesSnapshot()[0].quantity).toBe(1);
  });

  it("rejects writes after checkout via public methods", () => {
    const cart = new ShoppingCart();
    cart.addLine(book);
    cart.checkout();

    expect(() => cart.setQuantity("BOOK-1", 2))
      .toThrow("Cart is not open");
    expect(() => cart.addLine(video))
      .toThrow("Cart is not open");
    expect(cart.subtotalVnd()).toBe(100_000);
  });
});
~~~

The first test compares results within **the defined valid input range**. It does not prove equivalence for every input combination, especially if new validation is added later. The snapshot test simulates a consumer deliberately mutating **the copy**; simulating the cast serves to prove the runtime boundary, not to encourage using **as** to bypass constraints in production code.

### 5.2. Testing an "Unintended Impact" Case

~~~typescript
const cart = new ShoppingCart();
cart.addLine({
  sku: "BOOK-1",
  unitPriceVnd: 100_000,
  quantity: 1
});

const snapshot = cart.getLinesSnapshot();
cart.setQuantity("BOOK-1", 5);

// Snapshot holds data as of capture time, does not change automatically.
expect(snapshot[0].quantity).toBe(1);
// Current data still reflects valid operations through the owner.
expect(cart.getLinesSnapshot()[0].quantity).toBe(5);
~~~

Two requirements must be distinguished:

- **Semantically immutable snapshot:** used to hold data finalized at a point in time.
- **Live view:** needs to always reflect current state, which can be implemented with a subscription/store under a clear contract.

Do not automatically replace every live view with a snapshot: UI may need to update when state changes. What matters is that the read contract **clearly states whether the value is a snapshot or a live reference**, and consumers must not mutate outside allowed boundaries.

### 5.3. Testing Only One Writer Is Not Enough

A test that only calls **ShoppingCart.setQuantity** will not catch code in another module still operating directly on an old **CartState** or a cache holding the same object. Beyond unit tests, you need to:

- Audit callers creating or holding references to the old structure.
- Check all import, sync, API, job, and event handler paths.
- Search for direct assignments and array/object mutating methods.
- Run integration tests for serialization, persisted data, and UI update mechanisms if any.
- Verify no write door remains via getters returning internal mutable objects.

Only when you understand **the scope of write paths** can you evaluate whether encapsulation has addressed the root cause.

## 6. Local Mutation Can Be the Simplest Design

Do not turn this lesson into a rule that "all **let** and **push** are wrong".

~~~typescript
function sumQuantities(
  lines: readonly Readonly<CartLine>[]
): number {
  let sum = 0;

  for (const line of lines) {
    sum += line.quantity;
  }

  return sum;
}
~~~

Here **sum** is an accumulator inside a small function, with a single clear write path inside the loop and never shared outside. Replacing it with **reduce** may suit a coding style, but does not automatically make it more correct.

### 6.1. Heuristic for Distinguishing Controlled Mutation

| Situation | Typical Risk Level | Why |
| --- | --- | --- |
| An accumulator variable in a small pure function. | Low if flow is clear. | Short lifecycle, no aliases, few write sites. |
| Mutable entity behind an API enforcing invariants. | Can be acceptable. | Has ownership boundary and tests protecting state. |
| Mutable DTO passed through many functions and modules. | Needs investigation. | Callers may mutate unexpectedly; contract is unclear. |
| Shared cache storing mutable objects returned directly to callers. | Higher. | One caller can alter data seen by every reader. |
| Global mutable state touched by multiple requests. | High without control. | Hard to reason about ordering and lifecycle; risk of races/lost updates. |
| Same database row updated by multiple workers. | Needs transaction/concurrency policy. | In-process object encapsulation does not guarantee cross-process consistency. |

Evaluation also depends on bug impact, change frequency, access permissions, and verification mechanisms. There is no single "maximum assignments" threshold suitable for every system.

## 7. Using Value Objects and Immutable Data When Relationships Must Be Protected

When multiple places modify fields with **coupled invariants**, an **immutable value object** or a function returning a new value can reduce invalid intermediate states.

Example of **TimeInterval** with the condition **startMs < endMs**:

~~~typescript
type TimeInterval = Readonly<{
  startMs: number;
  endMs: number;
}>;

function createTimeInterval(
  startMs: number,
  endMs: number
): TimeInterval {
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs)) {
    throw new Error("Time must be finite");
  }
  if (startMs >= endMs) {
    throw new Error("Start must precede end");
  }
  return Object.freeze({ startMs, endMs });
}

function moveInterval(
  interval: TimeInterval,
  offsetMs: number
): TimeInterval {
  if (!Number.isFinite(offsetMs)) {
    throw new Error("Offset must be finite");
  }
  return createTimeInterval(
    interval.startMs + offsetMs,
    interval.endMs + offsetMs
  );
}
~~~

Instead of letting multiple functions separately edit **startMs** and then **endMs**, the factory validates **the pair together** before publishing a new result. **Object.freeze** in this example suffices for two top-level number fields; nested objects require different measures.

However, creating new immutable values does not by itself solve **who is allowed to replace the reference to the interval**. If multiple requests write **booking.interval = newInterval**, ownership and concurrent updates still need control.

### 7.1. Mutable Entities and Immutable Values Are Not Mutually Exclusive

A **Booking** can be mutable through **reschedule(newInterval)** while **TimeInterval** is an immutable value object. The entity owns state transitions; the value object ensures every time range is valid.

This is often the right balance: **keep mutation at meaningful boundaries**, and use immutable values for parts that need safe passing/sharing.

### 7.2. Copying Has a Cost, and Not Every Object Clones Simply

- Cloning large data on every update can consume CPU/memory.
- **{...object}** and **[...array]** are only shallow copies.
- **Object.freeze** by default does not deeply freeze nested objects.
- Structures containing **Date, Map, Set, class instances, file handles, functions**, or complex reference graphs need appropriate copy/serialization strategies; do not assume **JSON.parse(JSON.stringify(...))** preserves all types and semantics.
- A finalized snapshot may need to persist **data version/identifiers** and re-read policies, not just clone objects in RAM.

**KISS** does not mean cloning everything; the solution must fit sharing level, invariants, and actual load.

## 8. Asynchronous Updates: Multiple Write Paths Can Lose Data Without Multiple Threads

JavaScript generally runs one event loop's code in synchronous chunks, yet **async** tasks can interleave before and after **await**.

~~~typescript
const state = { count: 0 };

async function incrementWithPause(): Promise<void> {
  const current = state.count;
  await Promise.resolve();
  state.count = current + 1;
}

await Promise.all([
  incrementWithPause(),
  incrementWithPause()
]);

// Here, both calls read 0 before await.
// Both write 1, so state.count ends up 1 rather than 2.
~~~

This is a **lost update**: two operations read the same stale value and overwrite each other's results. Multiple threads are not required to observe this phenomenon; a single **yield point** between read and write suffices.

### 8.1. Operation Order Is Part of Behavior

Consider an operation structured like:

~~~text
read available
if enough -> await external check
write available - quantity
~~~

Two requests can both see "enough stock" before the **await** completes. Without mechanisms ensuring atomicity, quantities can be deducted incorrectly or state overwritten.

**This cannot be fixed just by putting the write inside a nicely named method** if multiple requests still concurrently read–modify–write. It must be handled at the actual sharing scope: in-process synchronization if appropriate, per-key queues/actors, atomic storage operations, or transactions/versioning.

### 8.2. In the Database: Use Transactions or Version Checks When Needed

Suppose two services load the same cart record **version = 5**, each edits a different line, and saves the whole record. If both write the record without checking version, the second write can overwrite the first.

A conceptual **optimistic concurrency** pattern:

~~~text
READ cart WHERE id = X
  -> get state, version = 5

SAVE cart WHERE id = X AND version = 5
  -> update state, version = 6
  -> succeeds when exactly 1 row is updated

If 0 rows updated:
  -> data changed or record gone;
  -> reload, handle conflict or retry under controlled policy
~~~

This pattern must be implemented using real conditional operations at the storage layer, along with database transactions/atomicity guarantees. It does not become correct merely because an in-memory object has a **version** field.

### 8.3. Retries, Events, and Idempotency Also Create Multiple Write Paths

- **Retries** can repeat an operation after the first request succeeded but the response was lost.
- **Event handlers** may receive the same event again; doing **counter += 1** on every receipt can increment state twice.
- **Out-of-order events** can cause older data to overwrite newer data.
- **Cache invalidation** can cause readers to pick up a stale snapshot right after storage changed.

If business constraints require once-only or ordered processing, you must design appropriate idempotency, version/ordering, transaction, or reconciliation mechanisms. Do not assume "using immutable data" solves distributed bugs.

## 9. Related Refactoring Techniques

| Evidenced Symptom | Candidate Technique | Expected Benefit | Risks to Check |
| --- | --- | --- | --- |
| Multiple places directly assign the same public field. | **Encapsulate Variable / Encapsulate Field**. | Centralize write authority and invariants. | Overly broad getters/setters still permit invalid states; public API has legacy consumers. |
| Callers receive a mutable array and edit it directly. | **Encapsulate Collection**. | Allow edits only via named operations; readers get snapshots/readonly views. | Shallow copies, nested aliases, clone cost, live-view requirements. |
| A temporary variable changes roles and is assigned in multiple branches. | **Split Temporary Variable**, name phases clearly. | Clarifies data flow and def–use chains. | Breaking evaluation order or changing edge-case behavior. |
| A function both queries and secretly mutates state. | **Separate Query from Modifier**. | Callers know clearly when an operation has side effects. | Transaction boundaries, data changing between query and update. |
| Multiple fields share a joint invariant. | **Introduce Value Object**, **Change Reference to Value** when semantics fit. | Pass immutable data, protect invariants. | Not every entity should have value semantics; copy cost and identity matter. |
| Multiple components coordinate one entity's state. | **Move Method/Extract Class** around the domain owner or aggregate. | Centralize policy and write authority. | Placing I/O and transactions in the wrong layer or creating a God Class. |
| Multiple places compute the same derived value. | **Replace Derived Variable with Query / Compute on Read**, when suitable. | Avoid derived caches drifting out of sync with source. | Recomputation cost, snapshot requirements, rounding, or consistency. |
| Shared object updated concurrently by many requests. | Transactions, **optimistic locking**, atomic operations, per-key queues. | Reduce lost updates and inconsistent states. | Faulty retries, deadlocks, performance, lack of storage guarantees. |

Do not pick a technique solely from the smell's name. A change may need **two layers of defense**: in code, the entity encapsulates state; in the database, updates use versioning or transactions.

### 9.1. `Separate Query from Modifier` Does Not Replace Transactions

A method that both calls **getTotal()** and silently "tweaks" a discount or writes back to cache can surprise callers. Separating **calculateTotal()** (pure query) from **applyDiscount()** (modifier) clarifies intent.

However, if a business flow requires **checking stock and reserving it** as one consistent operation, do not split it into two independent calls from the caller without a transaction. Method names should clarify **the atomic boundary of the use case**, not merely make methods shorter.

### 9.2. Do Not Turn All Write Rights into Unconditional Setters

~~~typescript
class Enrollment {
  status: "ACTIVE" | "COMPLETED" = "ACTIVE";
  completedCount = 0;
}
~~~

Replacing these with **setStatus** and **setCompletedCount** that any caller can invoke does not truly protect invariants. A domain API like **completeLesson(lessonId)** may be better suited if it checks valid lessons, prevents duplicates, and updates state consistently.

**Good encapsulation encapsulates responsibilities and rules, not merely turning public fields into public setters.**

## 10. Derived Data, Caches, and Snapshots: Three Cases to Distinguish

### 10.1. Derived Data Written in Multiple Places

~~~typescript
type OrderTotals = {
  lines: CartLine[];
  subtotalVnd: number;
};

function addLine(order: OrderTotals, line: CartLine): void {
  order.lines.push(line);
  order.subtotalVnd += line.unitPriceVnd * line.quantity;
}
~~~

If another place only mutates **line.quantity** and forgets to update **subtotalVnd**, data goes out of sync. You can:

- Compute subtotal from **lines** whenever needed, if the cost is reasonable.
- Keep a cache, but allow only **one owner** to update it with proper invalidation.
- Persist **transactionally finalized data** if the total of a paid order must never change with current prices.

No single approach is always right: finalized invoice totals **should not** be arbitrarily recomputed from current catalog prices, whereas an unfinalized cart subtotal can be safely recomputed from normalized lines.

### 10.2. Cache Returning Mutable References to Callers

~~~typescript
const cache = new Map<string, CartLine[]>();

function readCachedLines(cartId: string): CartLine[] | undefined {
  return cache.get(cartId);
}
~~~

Callers can mutate **cache.get(cartId)?.[0].quantity** without going through cache loaders or updaters. If the cache is read-only, return snapshots, immutable views, or a query API with clear boundaries.

If the cache is designed to support updates, document **write permissions, synchronization, and invalidation policies** explicitly rather than assuming every caller will self-discipline.

### 10.3. Finalized Snapshots Are Not Live State

A quote valid at checkout time may need to store:

- the accepted **amountVnd**;
- the list of products, quantities, and unit prices at finalization;
- discount/fee policy codes or versions if auditability is needed;
- timestamp and transaction identifier.

Changing products in the cart later must not alter historical quotes/invoices, even if they share a pricing object or library. Therefore **copying data upon finalization** can be a business requirement, not just a technique to avoid aliasing.

## 11. Relating Mutable Data to Other Code Smells

| Code Smell | Relationship to Multiple Writers | Key Distinction |
| --- | --- | --- |
| **Long Method** | Temp variables assigned across branches make values at read sites hard to determine. | A long method can be completely pure with no shared data. |
| **Large Class** | A class aggregates many change sources and exposes mutable public state. | A large class guarding one set of invariants behind a controlled API can be reasonable. |
| **Feature Envy** | External modules deeply mutate another object's fields instead of calling owner behavior. | Reading data for display does not by itself prove Feature Envy. |
| **Shotgun Surgery** | One update rule change requires editing many writers to avoid divergence. | Multiple places consuming results is not always Shotgun Surgery. |
| **Duplicate Code** | State checks or update calculations are copied across multiple functions. | Similar-looking functions may belong to independent policies. |
| **Data Clumps** | Related field groups are mutated piecemeal, breaking cross-field invariants. | They might only be read; Data Clumps do not require mutation. |
| **Primitive Obsession** | Codes/statuses/units stored as raw strings/numbers and written incorrectly from many places. | A single primitive can lack semantics even without multiple writers. |

For example, if every controller independently updates **enrollment.completedCount**, **enrollment.status**, and **enrollment.completedLessons** using three different rules, the core risk is **loss of invariant ownership**, possibly accompanied by Feature Envy and Shotgun Surgery. Putting three unconditional setters into the same class makes the code look tidier without solving the root problem.

## 12. Using Evidence and Metrics to Prioritize Investigation

| Evidence/Metric | How It Helps | What It Does Not Prove Alone |
| --- | --- | --- |
| **Write/mutation count per field** | Finds values with many write paths. | That multiple writers are invalid; they may be operations through a controlled owner. |
| **Alias/call graph/data flow** | Shows objects crossing modules and potential indirect mutation sites. | Static analysis always catches all reflection, plugins, and runtime writers. |
| **Variable and object lifetime scope** | Finds data living longer than needed or crossing too many boundaries. | That long scope is always wrong; business entities naturally have long lifecycles. |
| **Bug and incident history** | Uncovers lost updates, inconsistent states, unexpected mutations. | That a single incident always reflects a mutable data flaw. |
| **Git churn/co-change** | Shows update rules frequently requiring edits in multiple places. | That multiple files changing together is always Shotgun Surgery. |
| **Tests and coverage** | Verifies invariants, edge-case errors, write paths, and interactions. | High coverage guarantees concurrency and I/O correctness. |
| **Concurrency/version conflicts** | Finds sources overwriting data, retries, or per-key contention. | Every conflict needs a lock; optimistic concurrency may fit better. |
| **Debug time and trace steps** | Measures the cost of understanding change flows before/after refactoring. | A single measurement eliminates team experience or system load factors. |

Do not set rigid thresholds like **"more than three writers is a smell"**. An aggregate with ten valid operations through the same API can be safer than an object mutated directly by two services without version checks.

### 12.1. Strong Evidence for Prioritization

Prioritize investigation highly when:

- There is a reproducible bug: amounts changing after finalization, states overwritten, re-read data mismatched.
- A change required updating multiple write paths and one was missed.
- Callers can mutate an object without passing through permission/invariant checks.
- Caches or ORMs return mutable references to multiple unrelated consumers.
- A transaction lacks atomicity, retries, or version checks.

Conversely, if an area of code has readable, well-tested local mutation with no external consumers, converting it into complex immutable structures may yield no benefit.

## 13. Process for Diagnosing a Value Modified in Multiple Places

### Step 1 — Pick a Specific Value and Incident/Scenario

For example: **cart.lines[0].quantity** changed from 1 to 10 when the user only added one product. Record read times, logged objects, active requests, and expected behavior.

### Step 2 — Identify Identity and Storage Scope

Ask whether this is an in-RAM object, API snapshot, UI store, cache, ORM entity, or DB row. A **CartState** cloned per request is not the same object even with the same **cartId**, whereas two requests might still write to the same **DB row**.

### Step 3 — List **Every Write Path**

Find assignments, nested assignments, mutating methods like **push/splice/sort/reverse**, setters, callbacks, actions/reducers, ORM flushes, and update APIs. Check helpers taking mutable objects, aliases returned via getters, and where references originate.

For dynamic code, combine logs/traces/debuggers if available; **Find Usages** or grep is not enough to prove there are no hidden writers via plugins, DI, and generated code.

### Step 4 — Tabulate Conditions and Ordering

For each writer, record:

- Allowed inputs and whether validation ran?
- Which invariants must hold before/after?
- Does it await I/O or invoke callbacks between read and write?
- Does it mutate the same object or database row as another writer?
- On failure or retry, can data be left partially modified?

### Step 5 — State Hypotheses with Falsifiers

| Hypothesis | Evidence to Look For | Reasonable Falsifier |
| --- | --- | --- |
| Callers mutate accidentally via alias. | Shared array/object, changes bypassing owner API. | Data is deeply cloned at the boundary and no shared aliases remain. |
| Multiple writers use different rules. | Write paths skip the same invariant or format. | All writers pass through a single API protecting the invariant. |
| Subtotal cache drifts out of sync. | Lines change without subtotal cache invalidation. | Subtotal is recomputed from source on read or cache updates atomically. |
| Lost update due to async. | Two operations read before await and both write stale values. | Conditional/atomic or queued updates tested with concurrency tests. |
| Refactoring adds new copies causing stale views. | A snapshot was treated as a live view. | Contract intends a snapshot and UI uses a separate subscription. |

### Step 6 — Write Tests at Invariant Boundaries, Not Just Per Method

Test operation sequences from multiple sources like **add → sync quantity → import → quote**, error ordering, snapshots, and boundary inputs. If concurrent storage updates exist, use integration/concurrency tests designed to force conflicts; do not rely on random races occurring in unit tests.

### Step 7 — Pick the Smallest Change Addressing Root Cause

You may only need to change a getter to return a copy, narrow variable scope, name a method **update** instead of **get**, or move rules into the entity. If the risk is concurrency, you must add atomic/versioning update strategies, not just create a new class.

### Step 8 — Re-Verify Using the Same Scenario

After refactoring, can readers identify who owns the state? How many write paths are permitted? Do all write paths enforce the same invariants? Do snapshots and live state match contracts? Do multi-source and concurrency tests pass? Were unnecessary copies or circular dependencies introduced?

## 14. Practice Scenarios Distinguishing Root Causes

### Scenario A — Temporary Variable in a Long Method

~~~typescript
let feeVnd = 0;
if (isExpress) feeVnd = 50_000;
if (isRemote) feeVnd += 20_000;
~~~

**Diagnosis:** There are multiple writes, but they live in an easily identified local scope. The issue may be policy ordering or variable naming, **not necessarily** shared Mutable Data. If a long method makes ordering hard to follow, you can name **baseFeeVnd**, **remoteSurchargeVnd** and sum them; preserve behavior and test when both conditions hold.

### Scenario B — Array Returned Directly from Repository/Cache

An in-memory repository has **getItems() { return this.items; }**. A controller calls **getItems().push(...)** without going through **addItem**.

**Diagnosis:** Internal collection is exposed; a query API accidentally became a write path. Consider returning a snapshot or true readonly view, providing named update methods with validation, and testing that callers cannot mutate the source. If the cache needs a live view, define an explicit contract instead of overloading one method for two purposes.

### Scenario C — Two Requests Save the Same Record

Two devices open the same cart, each edits a different item and sends the full cart payload. The later save overwrites the earlier payload.

**Diagnosis:** Not merely an in-RAM alias, but a **lost update in storage**. You need versioning/ETag, optimistic locking, conditional patch operations, or domain merges along with user conflict handling. Cloning local objects will not solve it.

### Scenario D — Shallow Copy Instead of Mutation

A developer changes **const next = state** to **const next = {...state}**, yet state contains **items: CartLine[]** and the code still runs **next.items[0].quantity++**.

**Diagnosis:** Nested objects are still shared. Clone along the modified path, perform structurally sound immutable updates, or use supportive state-management APIs, testing both old and new state.

### Scenario E — Do Not Clone Everything Every Time

An analytics task sums a million numbers in an unshared local array. Someone suggests creating a new array on every loop iteration just to avoid **sum += number**.

**Diagnosis:** The local accumulator has one writer and no aliases; mutation here is clear and usually efficient. Creating large immutable structures can add overhead without addressing any real risk.

### Scenario F — Entity Has Invariants but Many Public Setters

An **Enrollment** exposes **setCompletedCount**, **setRequiredCount**, **setStatus**, and each controller decides when to call them.

**Diagnosis:** Multiple places can mutate the same **domain state** and create invalid combinations. A **completeLesson** API or an invariant-preserving operation may fit better than loose setters. Address retries and concurrency if multiple requests update the same enrollment.

### Scenario G — Invoice Snapshot Shares Objects with Cart

Checkout saves the reference **invoice.lines = cart.lines**. After changing quantities in the cart, the finalized invoice re-renders with the new total.

**Diagnosis:** Aliasing crossed the boundary between **historical data** and **editable data**. Upon finalizing an invoice, persist an immutable snapshot per contract, including unit price, quantity, and applied policy if needed. Do not just patch the invoice total calculation method.

### Scenario H — Event Handler Writes the Same Counter

A system receives a payment webhook twice for the same transaction; the handler executes **paidOrdersCount += 1** both times.

**Diagnosis:** The bug may come from **at-least-once delivery** and missing idempotency, not just a mutable counter. Identify events/transactions, record processed occurrences, and use transactions/unique constraints or an appropriate mechanism. Do not assume events are processed once just because there is only one handler in code.

### Scenario I — UI Store Has Many Actions

A state store has multiple actions **addItem**, **removeItem**, **setQuantity**, yet every action runs through a pure reducer, produces new state, and is thoroughly tested.

**Diagnosis:** There are multiple **change-request paths**, not necessarily multiple places mutating a shared object directly. If the reducer has clear ownership and invariants, the design may be sound. Counting action names is not a sufficient criterion for the Mutable Data smell.

## 15. Self-Check Exercises

### Exercise 1 — Does `const` Prevent Mutation?

~~~typescript
const profile = { preferences: { theme: "light" } };
const alias = profile.preferences;
alias.theme = "dark";
~~~

**Question:** What is **profile.preferences.theme**? Why?

**Hint:** The value is **"dark"**. **const** does not prevent object mutation; **alias** and **profile.preferences** point to the same nested object.

### Exercise 2 — Does Spread Create a Safe Snapshot?

~~~typescript
const original = { items: [{ sku: "A", quantity: 1 }] };
const copy = { ...original };
copy.items[0].quantity = 5;
~~~

**Question:** What is **original.items[0].quantity**? How do you fix it to preserve original?

**Hint:** It is **5** because shallow copy shares the array and items. With the current structure, create a new array and copy items along the modified path, or use a proper immutable update API; do not misuse JSON stringify for all types.

### Exercise 3 — Multiple Writers or One Owner?

A **ShoppingCart** entity has five public business methods; the lines field is private, all methods share **ensureOpen**, and invariants are tested.

**Question:** Should five separate services be created just because five methods mutate state?

**Hint:** There is no basis for that. There are multiple valid operations under **one owner** and one set of invariants. Splitting into multiple services can scatter ownership; check change history and evidence before using Extract Class.

### Exercise 4 — Is `Readonly` Enough to Protect a Nested Array?

~~~typescript
type Snapshot = Readonly<{ lines: CartLine[] }>;
~~~

**Question:** Can a caller call **snapshot.lines.push(...)** in TypeScript? What needs to be done?

**Hint:** Yes, because **Readonly** only prevents reassigning the **lines** field, not mutating the nested array. You can use **readonly Readonly<CartLine>[]** for the type and return copies at boundaries if runtime protection is needed; deeper structures require deeper strategies.

### Exercise 5 — Lost Update in Async

Two calls to **incrementWithPause()** in Section 8 both read **state.count = 0**, then both write **1**.

**Question:** Why is the result not 2, even though the app has only one event loop?

**Hint:** Both calls read the same value before the **await** point, then sequentially write results computed from the stale value. Interleaving loses one increment. You need update operations with an appropriate atomic scope or write coordination.

### Exercise 6 — Mutating Cart Through Getter

**getCartLines()** returns the internal mutable array directly. A component only wants to render a preview and accidentally runs **sort()** on the array.

**Question:** What can happen?

**Hint:** **sort()** mutates the array in place, changing the order in the owner and other aliases. You can sort a copy in the UI, return a snapshot, or expose a readonly interface with clear boundaries. If original ordering matters, add a regression test.

### Exercise 7 — Cache Subtotal or Recompute?

A cart has **lines** and **subtotalVnd**; two write paths can modify lines, yet only one updates subtotal.

**Question:** What are the two main approaches and what guides the choice?

**Hint:** Compute subtotal from lines on read, or keep a cache updated solely through a controlled owner/invalidation mechanism. Evaluate recomputation cost, performance, consistency, finalized snapshots, and tests when changing quantity or importing.

### Exercise 8 — Mutable Entity Does Not Mean Concurrent-Safe

**Cart.setQuantity** protects invariants properly in RAM; two requests load the same cart version and overwrite each other in the database.

**Question:** Why wasn't encapsulation enough?

**Hint:** Each instance may be valid, yet requests update **the same record** based on a stale version. You need version checks, transactions/atomic updates, or a domain-appropriate merge mechanism.

### Exercise 9 — Two Places Can Mutate the Same Amount

**Invoice.totalVnd** is updated by a repricing job and a line-editing controller, even though the invoice is already ISSUED.

**Question:** What is likely the core problem?

**Hint:** Loss of invariants on finalized data and state ownership. Define post-issuance modification rules, adjustment documents/snapshots, and valid update paths; do not merely make the field **private** and provide unconditional setters.

### Exercise 10 — Switching from Mutation to Returning a New Object

A PR changes **updateCart(cart)** (in-place mutation) to **updateCart(cart): Cart** (returns new instance), yet old callers ignore the return value and keep reading **cart**.

**Question:** Is this a behavior-preserving refactoring?

**Hint:** Not when caller contracts depended on mutation. Audit every caller and test changes in identity and snapshot/live-view behavior. You can migrate in batches and use naming/types that discourage ignoring the result where design permits.

## 16. Diagnostic Note Template When Reviewing Mutable Data

| Field | What to Record |
| --- | --- |
| **Value under investigation** | Which specific field, object, collection, cache key, or DB record? |
| **Symptom** | Unexpected value change, drift, stale read, lost update, or post-finalization edit? |
| **Identity and lifecycle** | Which references share the same object? Does data live per request, process, DB, cache, or across services? |
| **Origin** | What input created the value, has validation run, is there historical data? |
| **Write paths** | Which assignments, nested mutations, setters, helpers, callbacks, ORMs, events, and requests can write? |
| **Read paths** | Which pricing, UI, serializers, notifications, or jobs are affected? |
| **Invariants** | What states/cross-field relationships, units, ordering, bounds, and write permissions must hold? |
| **Ordering and concurrency** | Are there **await**s, retries, transactions, versions, locks, or out-of-order events? |
| **Counter-evidence** | Is local mutation already owned and well-tested? Are snapshots/live views intentionally designed? |
| **Smallest fix** | Better naming/narrowed scope, Encapsulate Collection, owner API, snapshot, immutable value, or atomic update? |
| **Protective tests** | Operation sequences, boundary inputs, aliases, snapshots, finalized states, and concurrent updates. |
| **Success criteria** | Uncontrolled write paths reduced; invariants explicit; mismatch sources traceable; tests and contracts hold. |

## Key Takeaways

- **Mutable data is not inherently wrong.** The smell appears when the same value has multiple uncontrolled write paths, making change sources and validity hard to reason about.
- **Track references, not just variable names.** Objects and arrays can be mutated through aliases; shallow spread, **const**, or **Readonly** do not solve shared nested state.
- **Define the owner of write authority.** Domain-meaningful APIs and encapsulation usually beat public setters or scattered helpers mutating state together.
- **Separate derived data, live views, and snapshots.** A cart subtotal can be recomputed; a finalized invoice typically needs historical results stored per contract.
- **Behavior-preserving refactoring requires tests**, covering mutation order, callers holding aliases, and contract-violating inputs. Adding validation or switching from mutate to return-new can be a separate behavioral change.
- **An owner in code does not solve concurrency by itself.** When multiple requests/processes write the same storage, address transactions, optimistic locking, idempotency, and retries at the proper boundary.
- **Choose techniques from evidence**, rather than banning every **let**, **push**, or forcing immutable objects everywhere purely for stylistic metrics.

When suspecting Mutable Data, answer in turn: **"Is this really the same value or just the same name?", "Which paths can write it directly or via alias?", "Who is responsible for keeping invariants true when multiple operations occur?"** Those three questions turn a hard-to-trace symptom into a testable design hypothesis and controlled refactoring.

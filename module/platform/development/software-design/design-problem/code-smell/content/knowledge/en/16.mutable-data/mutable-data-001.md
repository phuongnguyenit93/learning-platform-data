# Identifying Uncontrolled Mutable State (Mutable Data)

In an application, updating inventory quantities, changing an order status, or appending an item to a shopping cart is completely normal. The problem is not that **data changes**; the problem arises when **it is unclear who is allowed to change it, when it changes, which objects share the same data, and which invariants must always hold**. That is the core of the **Mutable Data** code smell — uncontrolled mutable state.

For example, a service returns its internal orders array directly. The caller thinks it is sorting a copy for display, but the **sort()** call actually changes the order stored by the service. Or two requests share a single **currentDiscount** variable, causing one request to accidentally calculate using the other request's policy. These kinds of bugs often depend on the order of operations and are hard to reproduce with a single isolated test.

This lesson belongs to the **Mutable Data** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will identify the symptoms through context, reference paths, tests, and metrics; then examine when to use state encapsulation, immutable updates, snapshots, or transaction coordination. This diagnostic mindset connects to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**: do not convert all code to immutable structures just because you see a particular keyword or a large metric.

## 1. What Is Mutable Data, and When Does It Become a Code Smell?

**Mutable data** is data whose state can be updated after creation. In JavaScript/TypeScript, an object can change properties, an array can call **push()**, **splice()**, **sort()**, and a **Map** can call **set()** or **delete()**.

~~~ts
const cart = { items: ["SKU-1"], totalVnd: 100_000 };

cart.totalVnd = 120_000;       // Mutates property.
cart.items.push("SKU-2");      // Mutates inner array.
~~~

**const** only prevents reassigning the **cart** binding; it does **not** make the object or nested array immutable.

Not every update is a code smell. A loop counter in a small loop, a controlled internal builder within a function, or an aggregate with update methods that protect invariants can all be clear and safe.

| Case | Typical Risk Level | Verification Question |
| --- | --- | --- |
| Local variable that does not escape the function | Usually low if scope and order are clear | Are any callbacks, closures, or references leaked outside? |
| Mutable object with one owner and a clear update API | Can be well controlled | Do all write paths protect the same invariants? |
| Object/array passed and mutated across multiple layers | Prone to **aliasing** | Which caller thinks it owns the data? |
| Global state, singleton, or cache shared by multiple requests | Higher if each request can mutate it | Does the data belong to a single request or the whole system? |
| State checked and then mutated across an async boundary | Risk of operation **interleaving** | Can two operations both pass the check before writing? |
| Data copy created before updating | Can clarify ownership | Was it copied deeply enough and does it preserve identity contracts? |

Therefore, the diagnostic question is not **"Is there an equals sign or a push call?"**, but rather **"Could a change cause unpredictable effects elsewhere?"**.

## 2. Three Mechanisms That Make State Hard to Control

### 2.1. Aliasing — Multiple References to the Same Object

Two variables can point to **the same array**, not two separate copies of the data:

~~~ts
const savedItems = ["A", "B"];
const itemsForDisplay = savedItems;

itemsForDisplay.reverse();

console.log(savedItems); // ["B", "A"] — the original data changed too.
~~~

A caller looking at **itemsForDisplay** assumes it is data just for display; in reality, **reverse()** mutates the shared object. Variable names do not create copies. To create a separate array for reversing:

~~~ts
const savedItems = ["A", "B"];
const itemsForDisplay = [...savedItems].reverse();

console.log(savedItems);      // ["A", "B"]
console.log(itemsForDisplay); // ["B", "A"]
~~~

Array spread (**...**) only copies **the outermost array**. If the elements are objects, both arrays still hold references to the same element objects:

~~~ts
const original = [{ sku: "A", quantity: 1 }];
const copy = [...original];

copy[0].quantity = 9;
console.log(original[0].quantity); // 9
~~~

Do not infer from two variables having different names or two arrays having different references that all nested data inside is independent.

### 2.2. Unclear Ownership of Update Authority

A repository returns **this.orders** directly, a service lets a controller change **status** on the returned object, and a background job also updates the same object. In that case, there is no single place clearly responsible for invariants or recording changes.

Signs to look for:

- Getters returning internal mutable **Map**, **Set**, array, or object instances.
- Setters allowing individual fields to be changed even when fields must change together.
- An object passed through multiple layers where some layer calls **delete**, **sort**, **splice**, **push**, or assigns properties.
- The same state copied into two places and then manually synchronized.
- Tests for feature A having to reset state modified by feature B.

Ownership must be expressed through APIs and responsibility boundaries, not merely a comment saying **"do not mutate this object"**. Comments can help explain contracts, but they do not replace mechanisms that restrict update authority.

### 2.3. Dependency on Order of Operations

For instance, a function works when **setDiscount()** is called before **calculateTotal()**, but produces the wrong result when the order is reversed. This is a sign of **temporal coupling**: behavior depends on update history not made explicit by the signature.

~~~ts
class PriceCalculator {
  private discountPercent = 0;

  setDiscount(percent: number): void {
    this.discountPercent = percent;
  }

  total(priceVnd: number): number {
    return Math.round(
      priceVnd * (100 - this.discountPercent) / 100
    );
  }
}
~~~

If a single **PriceCalculator** is shared across two requests, request A setting the discount rate can affect request B. A purer method like **total(priceVnd, discountPercent)** can make the dependency explicit at the call site. However, changing a public signature or calculation session management is a contract change that must be evaluated separately; not every such change should be labeled pure refactoring.

## 3. Practical Signs When Reading Code and Investigating Bugs

| Symptom | Hypothesis | How to Gather Evidence |
| --- | --- | --- |
| Bug only occurs when running multiple tests together | Shared state or lack of test isolation | Compare object lifecycles, setup/teardown, isolated vs. interleaved test runs |
| Adding one getter call changes a value elsewhere | Getter returns a mutable reference | Check return types and call sites of **push/sort/set** |
| Multiple setters update related fields | Invariants are fragmented | Map valid states, write paths, and transaction boundaries |
| A "read data" function modifies its input array | Method has hidden side effects | Freeze inputs in tests, compare before/after snapshots |
| Cache or singleton holds per-request data | State leaks between users | Check dependency injection scope, cache keys, and request flows |
| Bug cannot be reproduced with a single request | Possible interleaving or ordering effects | Use tests controlling Promise ordering, traces, and reproduce with two operations |
| Changing one field breaks multiple layers | Responsibilities or invariants are scattered | Inspect callers, change history, and ownership boundaries |
| Each place clones data differently | Inconsistent copying/identity policy | Check shallow/deep copy, prototypes, and serialization |

**Signals are not sufficient proof:** seeing many **push()** calls does not necessarily mean there is risk if every array is private; an application using immutable data can still have database race conditions. Form a hypothesis and try to find cases that **falsify** it.

## 4. Invariants and Write Paths: Two Things to Map

Suppose an inventory system has three values:

~~~text
onHand    = actual physical quantity available
reserved  = quantity reserved for orders
available = onHand - reserved

Invariant: 0 <= reserved <= onHand
~~~

If **onHand** and **reserved** can be updated arbitrarily from many places, the invariant can be broken. A setter allowing **reserved** to increase without checking **onHand** is not safe merely because both fields have type **number**.

To diagnose, map out a read/write table:

| Operation | What Does It Read? | What Does It Write? | Invariant to Protect |
| --- | --- | --- | --- |
| **reserve(quantity)** | onHand, reserved | reserved | Cannot reserve more than available |
| **release(quantity)** | reserved | reserved | Cannot release more than reserved |
| **restock(quantity)** | onHand | onHand | New quantity valid, no numeric overflow |
| **snapshot()** | onHand, reserved | Nothing written | Do not expose references that mutate internal state |

Then ask: **who is allowed to call these operations, in which transaction, on which instance, and can multiple flows act concurrently?** A single API centralizing all update operations may be more appropriate than letting callers mutate fields directly.

## 5. Main Example: From In-Place State Mutation to Creating New State

The example below models an in-memory **Inventory** within a single process. It assumes each operation is called sequentially; it does **not yet** handle distributed transactions, multiple processes, or interleaving across **await**. The goal is to show an **API-preserving** refactoring by changing how private state is updated, rather than simultaneously changing business rules.

### 5.1. Assumed Contract Before Refactoring

1. **new Inventory(onHand)** accepts a non-negative safe integer; otherwise throws **RangeError("INVALID_ON_HAND")**.
2. **reserve(quantity)** accepts a positive safe integer. Otherwise throws **RangeError("INVALID_QUANTITY")**; if exceeding available stock, throws **Error("INSUFFICIENT_STOCK")**.
3. **release(quantity)** follows the same quantity rules; if releasing more than reserved, throws **Error("RELEASE_EXCEEDS_RESERVED")**.
4. **restock(quantity)** uses the same quantity rules; if the new total exceeds the safe integer range, throws **RangeError("STOCK_OVERFLOW")**.
5. Each successful operation returns a **new snapshot** containing exactly **onHand**, **reserved**, and **available**; callers may mutate the snapshot without changing internal data.
6. When an operation fails, state remains unchanged. Operations perform no I/O, events, or callbacks.
7. Private properties are not part of the public contract; no reflection/plugin depends on the name or identity of the private state.

**This is an illustrative contract enabling comparison.** In a real system, preconditions, error codes, write timing, and concurrency handling must be taken from existing requirements. Do not silently alter them in a PR meant solely to reduce mutability.

### 5.2. Shared Types and Validation Helper

~~~ts
export type StockSnapshot = Readonly<{
  onHand: number;
  reserved: number;
  available: number;
}>;

type InternalState = {
  onHand: number;
  reserved: number;
};

function assertQuantity(quantity: number): void {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }
}
~~~

These definitions are used for **both alternative versions** below; do not place both **Inventory** classes in the same module when testing the code.

### 5.3. Before: One Private Object Mutated in Place

~~~ts
export class Inventory {
  private readonly state: InternalState;

  constructor(onHand: number) {
    if (!Number.isSafeInteger(onHand) || onHand < 0) {
      throw new RangeError("INVALID_ON_HAND");
    }
    this.state = { onHand, reserved: 0 };
  }

  snapshot(): StockSnapshot {
    return {
      onHand: this.state.onHand,
      reserved: this.state.reserved,
      available: this.state.onHand - this.state.reserved,
    };
  }

  reserve(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const available = this.state.onHand - this.state.reserved;
    if (quantity > available) {
      throw new Error("INSUFFICIENT_STOCK");
    }
    this.state.reserved += quantity;
    return this.snapshot();
  }

  release(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    if (quantity > this.state.reserved) {
      throw new Error("RELEASE_EXCEEDS_RESERVED");
    }
    this.state.reserved -= quantity;
    return this.snapshot();
  }

  restock(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const nextOnHand = this.state.onHand + quantity;
    if (!Number.isSafeInteger(nextOnHand)) {
      throw new RangeError("STOCK_OVERFLOW");
    }
    this.state.onHand = nextOnHand;
    return this.snapshot();
  }
}
~~~

This version **is not necessarily buggy**: state is kept private and only mutated through methods that check invariants. However, each method directly mutates properties of the same object, so as the class grows, a new method can easily forget an invariant check or cause another piece of code to observe an intermediate state. That is a reason to **consider** restricting how updates happen, if maintenance evidence supports it.

Note: **private readonly state** in TypeScript only forbids reassigning the class's **state** property; **state.onHand** and **state.reserved** themselves can still be mutated.

### 5.4. After: Copy-on-Write for Private State

We keep **Inventory**, its constructor, methods, and return values unchanged; only the private state update mechanism changes. Each successful operation creates **a new state object** and swaps the internal reference:

~~~ts
export class Inventory {
  private state: Readonly<InternalState>;

  constructor(onHand: number) {
    if (!Number.isSafeInteger(onHand) || onHand < 0) {
      throw new RangeError("INVALID_ON_HAND");
    }
    this.state = Object.freeze({ onHand, reserved: 0 });
  }

  snapshot(): StockSnapshot {
    return {
      onHand: this.state.onHand,
      reserved: this.state.reserved,
      available: this.state.onHand - this.state.reserved,
    };
  }

  reserve(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    const available = previous.onHand - previous.reserved;
    if (quantity > available) {
      throw new Error("INSUFFICIENT_STOCK");
    }
    this.state = Object.freeze({
      onHand: previous.onHand,
      reserved: previous.reserved + quantity,
    });
    return this.snapshot();
  }

  release(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    if (quantity > previous.reserved) {
      throw new Error("RELEASE_EXCEEDS_RESERVED");
    }
    this.state = Object.freeze({
      onHand: previous.onHand,
      reserved: previous.reserved - quantity,
    });
    return this.snapshot();
  }

  restock(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    const nextOnHand = previous.onHand + quantity;
    if (!Number.isSafeInteger(nextOnHand)) {
      throw new RangeError("STOCK_OVERFLOW");
    }
    this.state = Object.freeze({
      onHand: nextOnHand,
      reserved: previous.reserved,
    });
    return this.snapshot();
  }
}
~~~

**What changed internally?** Previously a single object was mutated via **+=**, **-=**, and property assignments. Now each update creates a new state value, leaving previous versions unmutated in place. **Readonly** restricts mutation during type-checking; **Object.freeze()** directly protects the two numeric fields at runtime in this example.

**What remained unchanged at the boundary?** Constructor, methods, error-checking order, formulas, new snapshots, and return values. Because no caller can access private state under the contract, internal object identity is not a value that must be preserved. **Snapshots are still fresh, unfrozen objects**, just like in the previous version; callers can mutate their own copy without affecting inventory.

This is not a claim that creating new objects is always better. If state is very large, updated continuously, or requires stable object identity in another component, copy-on-write can increase overhead or break contracts. Before applying in practice, verify the usage model and measure if there are performance constraints.

### 5.5. Contract Tests Before and After Refactoring

A Vitest suite is written against the **public behavior** and run on each **Inventory** version:

~~~ts
import { describe, expect, it } from "vitest";
import { Inventory } from "./inventory";

describe("Inventory public contract", () => {
  it("preserves results for reserve/restock/release sequence", () => {
    const inventory = new Inventory(10);

    expect(inventory.snapshot()).toStrictEqual({
      onHand: 10, reserved: 0, available: 10,
    });
    expect(inventory.reserve(4)).toStrictEqual({
      onHand: 10, reserved: 4, available: 6,
    });
    expect(inventory.restock(3)).toStrictEqual({
      onHand: 13, reserved: 4, available: 9,
    });
    expect(inventory.release(2)).toStrictEqual({
      onHand: 13, reserved: 2, available: 11,
    });
  });

  it("returns independent snapshots and preserves old snapshots", () => {
    const inventory = new Inventory(5);
    const before = inventory.snapshot();
    const after = inventory.reserve(2);

    expect(before).toStrictEqual({
      onHand: 5, reserved: 0, available: 5,
    });
    expect(after).toStrictEqual({
      onHand: 5, reserved: 2, available: 3,
    });
    expect(before).not.toBe(after);

    const callerCopy = inventory.snapshot() as {
      onHand: number;
      reserved: number;
      available: number;
    };
    callerCopy.onHand = 0; // Only mutates caller's copy.
    expect(inventory.snapshot().onHand).toBe(5);
  });

  it("does not change state when reserve exceeds available", () => {
    const inventory = new Inventory(3);
    const before = inventory.snapshot();

    expect(() => inventory.reserve(4))
      .toThrow("INSUFFICIENT_STOCK");
    expect(inventory.snapshot()).toStrictEqual(before);
  });

  it("does not change state when release exceeds reserved", () => {
    const inventory = new Inventory(3);

    expect(() => inventory.release(1))
      .toThrow("RELEASE_EXCEEDS_RESERVED");
    expect(inventory.snapshot()).toStrictEqual({
      onHand: 3, reserved: 0, available: 3,
    });
  });

  it("preserves validation and error reporting", () => {
    expect(() => new Inventory(-1))
      .toThrow(new RangeError("INVALID_ON_HAND"));

    const inventory = new Inventory(3);
    expect(() => inventory.reserve(0))
      .toThrow(new RangeError("INVALID_QUANTITY"));
    expect(() => inventory.restock(Number.NaN))
      .toThrow(new RangeError("INVALID_QUANTITY"));
    expect(inventory.snapshot().available).toBe(3);
  });

  it("prevents restock from overflowing safe integer range", () => {
    const inventory = new Inventory(Number.MAX_SAFE_INTEGER);

    expect(() => inventory.restock(1))
      .toThrow(new RangeError("STOCK_OVERFLOW"));
    expect(inventory.snapshot().onHand)
      .toBe(Number.MAX_SAFE_INTEGER);
  });
});
~~~

**Why not just check the final value?** If a refactoring accidentally corrupts an intermediate state while the final total happens to match, tests checking only the end result can miss it. Therefore, it is necessary to test each operation, error branch, snapshot identity, and the fact that callers cannot mutate internal state.

**Limitations of the example:** these contract tests do not prove concurrency safety, since the methods are currently synchronous and run in a single process. Adding asynchronous I/O, database access, or multiple instances requires separate design to protect atomicity. This article does not claim to have executed these tests.

## 6. Readonly, Object.freeze, and Copying: Understanding Protection Levels

These techniques differ and should not be used interchangeably:

| Technique | What Does It Protect? | What Does It Not Guarantee Automatically? |
| --- | --- | --- |
| **const** | Prevents reassigning the variable binding | Does not prevent mutating inner properties/arrays |
| TypeScript **Readonly<T>** | Prevents reassigning properties marked readonly during type-check | Provides no runtime protection; nesting is not automatically deep readonly |
| **readonly T[]** | Restricts array mutation operations via the type system | Does not freeze object elements or runtime aliases |
| **Object.freeze(object)** | Prevents directly mutating the object's own properties at runtime per JavaScript semantics | Does not deeply freeze the entire object graph; Map/Set and many built-ins have special behavior |
| **[...array]**, **{...object}** | Copies the outermost layer | Does not automatically clone child objects |
| **structuredClone(value)** | Can deep-clone many supported data forms | Does not support all values like functions; has differences with prototypes/classes and resources; does not solve transactions |
| **API hiding state + controlled updates** | Centralizes write sites and invariants | Does not automatically guarantee concurrency across multiple processes |

Example of **shallow freeze**:

~~~ts
const order = Object.freeze({
  id: "ORD-1",
  lines: [{ sku: "A", quantity: 1 }],
});

// Cannot reassign order.id normally,
// but the nested array and element objects are not frozen.
order.lines[0].quantity = 10;
~~~

In JavaScript strict mode, certain writes to a frozen object can throw a **TypeError**; in other contexts they may fail silently. Do not rely on that error behavior instead of an explicit domain contract with clear error codes.

Instead of trying to deep-freeze everything, sometimes the simplest solution is **not letting mutable references escape the class**; only return read views, copies, or specific query methods. Choose based on copy cost, nested data, and true ownership.

## 7. Shared State and Asynchronous Operations

**In-memory immutability does not mean updates across multiple actors are atomic.** In JavaScript, synchronous code blocks do not run in parallel on a standard single event loop, yet two **async** functions can still interleave at **await** points.

~~~ts
type InventoryRepository = {
  getAvailable(sku: string): Promise<number>;
  setAvailable(sku: string, available: number): Promise<void>;
};

async function reserveOneUnsafe(
  repository: InventoryRepository,
  sku: string
): Promise<boolean> {
  const available = await repository.getAvailable(sku);
  if (available < 1) return false;

  // Another operation could read the same value before this line runs.
  await repository.setAvailable(sku, available - 1);
  return true;
}
~~~

If two requests both see **available = 1**, both can return **true** even though only one item exists. Wrapping the result of **getAvailable()** in an immutable object **does not solve the race condition**: the issue lies in the read–check–write boundary and atomicity guarantees.

A repository supporting conditional updates can provide an API:

~~~ts
interface ReservationStore {
  /**
   * Attempts to decrement one unit if available quantity is at least 1.
   * The contract requires checking and updating as a single atomic operation
   * within the scope of the actual data store.
   */
  tryReserveOne(sku: string): Promise<boolean>;
}

async function reserveOne(
  store: ReservationStore,
  sku: string
): Promise<boolean> {
  return store.tryReserveOne(sku);
}
~~~

The hard part lies in **implementing the atomicity guarantee of tryReserveOne**, such as a conditional database update, a transaction with appropriate isolation, or compare-and-swap with retries. An interface alone does not create atomicity.

This is a **concurrency bug fix/design change**, which can change behavior under contention. It must be specified and tested separately; do not lump it together with refactoring private mutable state like in Section 5.

### Per-Request State Should Not Live in a Singleton

~~~ts
class CheckoutCalculator {
  private currentCoupon = "NONE";

  setCoupon(code: string): void {
    this.currentCoupon = code;
  }

  calculate(priceVnd: number): number {
    return this.currentCoupon === "SAVE10"
      ? Math.round(priceVnd * 0.9)
      : priceVnd;
  }
}
~~~

If this instance is a singleton, request A sets **SAVE10**, while request B sets nothing and calls **calculate**, request B may receive the discounted price despite being ineligible. A design that does not share coupons across requests can pass the coupon directly into the calculation or create an object with an appropriate lifecycle. Before changing it, verify existing callers and supported contracts.

## 8. How Does Mutable Data Relate to Other Code Smells?

| Code Smell | Mutation-Related Symptom | Hypothesis and Option to Verify |
| --- | --- | --- |
| **Long Method** | A long method updates many temporary variables or objects across distant steps | Can use **Split Variable**, Extract Function, and return explicit intermediate results; preserve side-effect order |
| **Large Class** | A class owns numerous mutable fields and multiple reasons to change | Inspect invariant groups and ownership; Extract Class if there are independent responsibilities, without splitting atomic state in half |
| **Duplicate Code** | The same update or validation logic is duplicated in multiple places | Centralize rules into one API if truly the same contract; avoid merging two independent policies |
| **Feature Envy** | A service directly mutates fields of another entity | Move behavior to where the invariant is owned using **Move Method** if appropriate |
| **Shotgun Surgery** | A state structure change requires editing setters, mappers, and callbacks across many layers | Use encapsulation or a stable API when many callers access directly |

There is no one-to-one mapping. For instance, a **Large Class** does not automatically have a mutable state bug; a large class may hold an aggregate with shared invariants, and splitting it mechanically can be even more dangerous.

## 9. Choosing Refactoring by Root Cause

| Technique | Suitable When | What Must Be Protected |
| --- | --- | --- |
| **Encapsulate Variable/Collection** | Callers directly mutate fields, arrays, or Maps of another component | Getters do not accidentally break identity, performance, or data contracts |
| **Change Reference to Value** | Need to pass independent values rather than shared mutable objects | Equality, identity, serialization semantics, and synchronization |
| **Replace Mutable Data with Immutable Data** | Many write paths to the same state; creating new state versions helps control changes | Outputs, errors, ordering, observable identity, and allocation costs |
| **Split Variable** | One variable is reused for multiple purposes in a Long Method | Calculation order and value ranges |
| **Extract Function** | A data transformation step has clear inputs/outputs and can be made pure | Side effects and exception ordering |
| **Move Method** | An operation mutates fields in another class and violates invariants | Responsibility boundaries, public callers, and transactions |
| **Extract Class** | Groups of state have independent lifecycles, responsibilities, and invariants | Do not split an invariant that must be updated together |
| **Transaction / atomic update / lock** | Multiple requests/processes can concurrently read–check–write | Atomicity, isolation, deadlocks, retries, idempotency |

**Do not replace concurrency protection with readonly.** Conversely, you do not need transactions for every change to a purely local variable inside a function. The protection layer must match where the data is shared.

## 10. Diagnostic and Risk-Reduction Process Before Fixing

### Step 1 — Describe the Specific Incident or Difficulty

For example: "Whenever the display list is sorted, the order in the cache also changes" or "when two requests create orders concurrently, reserved sometimes exceeds onHand". A conclusion like "the code uses too much let" does not adequately describe the problem.

### Step 2 — Find the Owner and All Read/Write Paths

Trace from where the object is created to callers receiving references, places mutating properties/arrays, and where state is stored. Mark which objects are shared via dependency injection, caches, events, or across requests.

### Step 3 — Document Invariants and Observable Contracts

Identify valid inputs, return values, errors, identity/snapshots, side-effect ordering, lifecycles, and which operations must be atomic. Do not assume every prior behavior is a bug; check specs, consumers, and historical data.

### Step 4 — Form a Falsifiable Hypothesis

For example: "The array is shared between two layers, so the UI layer's sort mutates the cache." Counter-evidence would be that each layer already receives an independent clone. Use tests that deliberately create aliases and mutate one side to establish the truth.

### Step 5 — Establish a Baseline from Tests and Observations

Test sequences of operations, intermediate states, errors leaving state unchanged, old snapshots staying intact, and consistency under interleaving if applicable. For distributed systems, integration tests at storage or event boundaries are crucial evidence.

### Step 6 — Restrict Write Access with Small Changes

Prefer fixing one reference leak or one cluster of related updates; create update APIs that preserve invariants and return appropriate read views. If using copy-on-write, do not accidentally change public APIs or business rules at the same time.

### Step 7 — Measure and Review Impact

Run type-checks, appropriate unit/contract/integration tests, and check aliasing and performance when budgets exist. Search for callers outside the repository or code relying on identity/serialization if changing object types.

### Step 8 — Monitor After Deployment

Observe invariant errors, write contention, retry/rollback counts, memory allocation, and latency of critical operations. Do not draw absolute conclusions from a single green run or a short error-free window.

Short diagram:

~~~text
Suspected problematic mutation spotted
             |
             v
  Who owns it? Who shares aliases?
             |
             v
  Which invariants and contracts are threatened?
             |
      +------+------+
      |             |
  Insufficient     Evidence
   evidence         found
      |               |
      v               v
  Observe/test    Choose minimal protection
                      |
                      v
               Refactor one step
                      |
                      v
              Test + review + measure
~~~

## 11. Tests and Metrics: Avoiding Gut-Feeling Conclusions

### 11.1. Useful Types of Tests

- **Contract tests:** verify return values, errors, snapshots, and APIs remain unchanged after refactoring.
- **Mutation/aliasing tests:** retain old references, mutate a copy, check the source object; use **Object.freeze** in tests where appropriate to catch accidental input writes.
- **Sequence tests:** run **reserve → restock → release** in various sequences, checking invariants at every step.
- **Property-based tests:** for valid inputs, check **0 ≤ reserved ≤ onHand** after operation sequences. Requires domain-accurate generators and oracles.
- **Interleaving tests:** control **await** points to probe interleaving orders leading to contention; a sequential test is insufficient.
- **Integration tests:** test transactions, version columns, caches, or event consumers when shared state exists outside the process.

### 11.2. Metrics to View in Context

| Observation | Purpose | Limitation |
| --- | --- | --- |
| Number of write sites to an object | Check if ownership is scattered | Multiple internal updates may still be valid |
| Number of alias paths leaving a component | Assess risk of external mutation | An alias with a clear contract is not necessarily a bug |
| Invariant violation errors | Check real business risk | Absence of errors in logs does not prove safety |
| Number of order-dependent tests | Identify shared state or weak cleanup | May also stem from test environment issues |
| Contention/retry count | Measure contention cost during atomic updates | Retries are a valid mechanism if designed intentionally |
| Memory allocation and p95 latency | Evaluate copy-on-write cost | Changes in load and data also affect these |
| Modules touched when changing an invariant | Shotgun Surgery risk | A valid cross-layer change can still touch multiple places |

Reducing the count of **let**, **push**, or **setters** is not the end goal. Quality improves when **ownership is clearer, invariants are better protected, and changes cause fewer unexpected side effects**.

## 12. Common Mistakes

**Assuming const means immutable.** **const order = {...}** still allows mutating nested properties and arrays. TypeScript **Readonly** also provides no automatic runtime protection.

**Shallow cloning and assuming no aliases remain.** Nested objects may still be shared references; understand the data structure and cloning needs.

**Returning internal Map/Set directly via getters.** Callers can **set/delete/add**; if a read-only API is needed, TypeScript **ReadonlyMap** does not protect at runtime against JavaScript callers or type casts.

**Freezing to "solve concurrency".** Immutable objects help prevent one class of mutation bugs, but do not ensure atomic read–check–write operations in a DB or across multiple requests.

**Switching to immutable without checking identity.** Callers may rely on the same reference for caches, observers, frameworks, or equality checks; replacing the whole object can change behavior.

**Mixing bug fixes with refactoring.** When discovering cross-request state leaks or race conditions, fixing behavior may be necessary, but it must be described and tested as a separate bug fix; do not call it "just changing let to const".

**Splitting an aggregate needing shared invariants into independent services.** This can make the problem harder to control; determine transaction boundaries and state ownership first.

**Wrapping all state in a GodState.** Even if only one mutable object remains, many modules can still mutate it for different reasons. Good encapsulation requires clear APIs and responsibilities.

## 13. Practice Scenarios

### Scenario A — Sorting an Array Mutates the Cache

A repository stores **orders: Order[]** and **getOrders()** returns the array directly. The UI calls **getOrders().sort(byCreatedAt)**. Later, a report export job observes that the cache order changed.

**Question:** What mechanism caused the bug, and what are two suitable ways to reduce the risk?

**Hint:** This is aliasing: the view and repository share the same array. You can return a snapshot/copy at the boundary or provide a query/sort API that does not mutate internal state. Check whether existing callers depend on identity or direct array mutability; if so, the change is a contract change that must be managed separately.

### Scenario B — Two Setters Break an Invariant

An **Account** has **creditLimitVnd** and **outstandingVnd**. Two public setters can be called independently, allowing outstanding debt to exceed the credit limit under current policy.

**Question:** Is simply making all fields **readonly** enough?

**Hint:** Not yet. Business methods are needed to manage changes and protect invariants, specifying cases for increasing credit limits and recording charges, error behavior, and transactions. Readonly is only one assignment guard, not a substitute for business policy.

### Scenario C — Tests Fail Only When Run Together

Two tests for **CheckoutCalculator** pass individually. When run concurrently, test B sometimes picks up a discount set by test A on a singleton.

**Question:** What evidence confirms the cause, and what approach is appropriate?

**Hint:** Check instance scope, the mutable **currentCoupon** field, call order, and how state is reset between tests. Passing per-request data as function arguments or using per-request objects can reduce leaks. If changing public APIs, manage compatibility.

### Scenario D — Mutated Even After Freezing

A team uses **Object.freeze({ items: [{ quantity: 1 }] })** and claims the whole cart is immutable. A callback still increments **items[0].quantity**.

**Question:** Why can this happen?

**Hint:** **Object.freeze** is shallow on plain objects; the nested array and item objects are not frozen. Consider avoiding reference leaks, copying at the right scope, or designing immutable values. Deep freeze also does not handle I/O or concurrent updates automatically.

### Scenario E — Two Requests Both Reserve the Last Item

Stock has one item left. Two requests run **getAvailable()**, both receive 1, then both call **setAvailable(0)**, and both return success.

**Question:** Does changing quantity to an immutable Value Object solve the bug?

**Hint:** No. The two requests lack an atomic operation between check and write. You need backend transactions/conditional updates/compare-and-swap along with contention tests. Changing the concurrency design is a behavioral change that must be tested separately.

### Scenario F — Optimizing with Copy-on-Write

An aggregate contains tens of thousands of elements. After refactoring, every single-element update clones the entire array. Logic is correct, but p95 latency spikes.

**Question:** Is immutable always better?

**Hint:** No. Measure allocation costs, data size, and real load, choose appropriate data structures, or limit mutable regions with clear ownership. Optimizing for immutability must not violate committed performance budgets.

## 14. Checklist Before Handling Mutable Data

1. **Specific problem:** Is there an actual bug/risk from unpredictable state changes, or are you only seeing many assignment statements?
2. **Ownership:** Who creates, holds references to, and is allowed to mutate state?
3. **Aliasing:** Do getters, parameters, callbacks, caches, or events leak mutable objects/arrays?
4. **Invariants:** Which fields must always remain consistent? Which write paths protect or can break that rule?
5. **Lifecycle:** Does state live across multiple requests/tests/jobs, sit in a singleton, or get shared across processes?
6. **Concurrency:** Are there **await** boundaries, transactions, locks, or atomic updates that need verification?
7. **Contracts:** Are getters, identity, snapshots, errors, side-effect ordering, and data formats preserved?
8. **Approach:** Does Encapsulate Collection, value update, Split Variable, Move Method, or atomic update address the actual root cause?
9. **Tests:** Are there tests for operation sequences, intermediate states, error paths, aliasing, and interleaving where needed?
10. **Cost:** Do copy-on-write, cloning, or locks increase memory/latency on sensitive paths?
11. **Change boundary:** Are bug fixes, contract adjustments, and pure refactoring clearly separated?

## Key Takeaways

- **Mutable Data becomes a code smell when ownership and change impacts are hard to control**, not simply because mutable variables exist.
- **Aliasing, state leaks, fragmented invariants, and execution-order dependencies** are the risk sources to gather evidence for.
- **const, readonly, Object.freeze, and cloning protect at different levels**; none of them automatically solves all concurrency or API compatibility issues.
- **Preserve contracts when refactoring** using tests for outputs, errors, snapshots, identity, and operation sequences; fixing write-contention bugs requires separate specification and testing.
- **Choose techniques based on context, tests, and metrics**, prioritizing owned update authority, protected invariants, and appropriate simplicity over mechanically converting an entire system to an immutable style.

# Verifying Object Initialization, Reuse, and Concurrent Execution

A quoting object has fields `currentCart`, `workingSubtotal`, and `selectedPolicy`. They are assigned only when calling `prepare(...)`, yet another method can still read them at any time. Tests that instantiate a fresh object and run all steps pass. When an object is kept in a service and reused, a later quote can read stale data. When two requests interleave across `await`, customer A's quote can even pick up information from customer B.

This is an important manifestation of **Temporary Field**: **data meaningful only within a single operation or brief phase is kept as fields on an object with a longer lifetime**. This lesson, part of the **Temporary Field** chapter of module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, focuses on **verifying object initialization, reuse, and concurrent execution**. We move from symptoms to evidence, write order-controlling tests, and choose an appropriate refactoring.

The module's overarching aim is recognizing code smells like *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to reduce responsibility and maintainability risks. **Temporary Field is a signal to investigate, not a mandate to delete every field**: a field storing intentional lifecycle state or a well-governed cache can be completely reasonable.

**After this lesson, learners can** spot fields valid only during part of a lifecycle; build write–read tables; detect `initialize → use` dependencies and reuse data leaks; write tests reproducing async interleaving; and weigh options like local variables, value results, per-execution objects, or contracted state machines.

## 1. What Is a Temporary Field?

A field is **temporary** in the code-smell sense when placed on a relatively long-lived object yet meaningful only for a specific operation, such as:

- `workingSubtotalVnd` valid only while calculating **one** quote.
- `currentRecipientEmail` meaningful only while composing **one** email.
- `intermediateDiscount` created only while running **one** algorithm.
- `preparedAddress` set only after calling `prepareLabel`, leaving other methods to guess whether it is ready.

The problem is not a "short-lived" or "optional-typed" field in isolation. The problem is **valid state split across phases not expressed clearly in the API**, or **single-run data placed on an object serving multiple runs**.

```ts
class ExampleFormatter {
  private pendingText?: string;

  prepare(value: string): void {
    this.pendingText = value.trim();
  }

  render(): string {
    if (this.pendingText === undefined) {
      throw new Error("Call prepare first");
    }
    return "[" + this.pendingText + "]";
  }
}
```

In this example, `render()` works only after `prepare()`. Yet **the object's type remains `ExampleFormatter` at both times**; a caller can invoke them in the wrong order, or prepare a value and accidentally reuse stale data on the next turn.

### Concepts Easily Confused

| Concept | Nature | Necessarily a Code Smell? |
| --- | --- | --- |
| **Local variable** | Data bound to a single function call; each invocation has its own locals. | No. Usually ideal for intermediates used in one calculation. |
| **Temporary Field** | Field attached to an instance though needed only in a short phase or one invocation. | Signal to inspect ownership and lifetime. |
| **Mutable Data** | Data modified after creation and potentially readable via aliases. | Not automatically wrong; check who is allowed to mutate. |
| **Global Data** | State accessed across many program regions without explicit API passing. | Can worsen bugs if a service holding Temporary Fields is a singleton. |
| **Lazy field/cache** | Field initialized only when needed and intentionally reused. | Can be valid when cache keys, invalidation, and scope are defined. |
| **Domain lifecycle state** | Field reflecting business state persisting across operations, like `order.status`. | Usually valid if invariants and transitions are guarded. |

A local variable named `temp` is not a Temporary Field. Conversely, a nicely named field like `currentDiscount` can still be a smell if it **holds an intermediate from the previous call** unbeknownst to callers.

## 2. Three Verification Questions: Initialization, Reuse, Interleaving

Before choosing a refactoring technique, examine three scenarios a design with temporary fields must survive:

| Verification Angle | Question | Notable Symptoms |
| --- | --- | --- |
| **Initialization** | What happens if a method runs before setup, or only one setup branch runs? | `undefined`, fake defaults, late exceptions, reading prior-phase data. |
| **Reuse** | If the object is called a second time with different data or a method is re-invoked, is old state cleared/updated properly? | Second result contains first run's values; tests fail when run in a different order. |
| **Interleaving / Concurrency** | If two operations on the **same instance** overlap via `await` or callbacks, whose fields are they? | Turn A reads fields overwritten by turn B; wrong output though each run alone passes. |

These three cases differ: a design might check `undefined` thoroughly and still leak state when **two valid runs share fields**. Likewise, clearing fields afterward fixes sequential reuse yet **cannot protect an operation waiting asynchronously**.

### Identifying via a Lifecycle Map

```mermaid
flowchart LR
    A["new QuoteService"] --> B["prepare(A)"]
    B --> C["finish(A): await taxRate"]
    C --> D["read scratch fields"]
    B --> E["prepare(B) on same instance"]
    E --> D
    D --> F["A may receive B's data"]
```

The greatest danger lies along **`prepare(B) → read scratch fields`**: another invocation mutating fields that invocation A expects to use.

## 3. Running Example: Checkout Quote Using Scratch Fields

Suppose a store applies these hypothetical rules:

1. **Merchandise subtotal** equals the sum of `unitPriceVnd × quantity`, in integer VND.
2. If subtotal is at least `freeThresholdVnd`, **shipping fee is 0 VND**.
3. Below the threshold, `city` zone costs `cityFeeVnd`, `remote` costs `remoteFeeVnd`.
4. **Tax** is calculated on subtotal **plus shipping fee**, using a percentage from an async dependency and `Math.floor` rounding down to integer VND.
5. Total payable = subtotal + shipping fee + tax.
6. Cart, policy, and tax are already validated at boundaries: non-negative numbers, valid percentage range, and arithmetic stays within safe integer limits.

Values are chosen so exercises can be verified numerically. In real systems, tax bases, fee tiers, and rounding policies must follow product specifications; **never alter rules during a refactoring**.

### 3.1. Types Used in the Example

```ts
type DeliveryZone = "city" | "remote";

type CartLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  lines: readonly CartLine[];
  zone: DeliveryZone;
}>;

type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

type LoadTaxPercent = () => Promise<number>;
```

### 3.2. Design Before: One Instance Holding Request Intermediate Data

```ts
class CheckoutQuoteService {
  private scratchSubtotalVnd: number | undefined;
  private scratchZone: DeliveryZone | undefined;
  private scratchPolicy: ShippingPolicy | undefined;

  prepare(cart: Cart, policy: ShippingPolicy): void {
    this.scratchSubtotalVnd = cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    this.scratchZone = cart.zone;
    this.scratchPolicy = policy;
  }

  async finish(loadTaxPercent: LoadTaxPercent): Promise<CheckoutQuote> {
    if (this.scratchSubtotalVnd === undefined
      || this.scratchZone === undefined
      || this.scratchPolicy === undefined) {
      throw new Error("Call prepare before finish");
    }

    const taxPercent = await loadTaxPercent();

    // Reading fields AFTER await: another turn may have called prepare.
    const subtotalVnd = this.scratchSubtotalVnd;
    const zone = this.scratchZone;
    const policy = this.scratchPolicy;

    if (subtotalVnd === undefined
      || zone === undefined || policy === undefined) {
      throw new Error("Prepared state no longer available");
    }

    const shippingFeeVnd = subtotalVnd >= policy.freeThresholdVnd
      ? 0
      : zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
    const taxableVnd = subtotalVnd + shippingFeeVnd;
    const taxVnd = Math.floor(taxableVnd * taxPercent / 100);

    return {
      subtotalVnd,
      shippingFeeVnd,
      taxVnd,
      totalVnd: taxableVnd + taxVnd,
    };
  }

  quote(
    cart: Cart,
    policy: ShippingPolicy,
    loadTaxPercent: LoadTaxPercent
  ): Promise<CheckoutQuote> {
    this.prepare(cart, policy);
    return this.finish(loadTaxPercent);
  }
}
```

Step by step, `prepare` assigns all three fields, and `finish` checks they exist before calculating. Yet **validity at check time does not guarantee the fields still belong to the same call when `await` resolves**. The fields are instance state, not invocation state.

A service can be shared via singleton DI registration, created once at bootstrap, or simply retained by a component to quote repeatedly. **It does not need to be called a global variable** for risk to appear: two calls simply sharing **one object** is enough.

### 3.3. Three Ways This Design Can Fail

**Before initialization:**

```ts
const service = new CheckoutQuoteService();
await service.finish(async () => 10);
// Rejected: "Call prepare before finish".
```

Throwing a controlled error beats computing with `undefined`, yet the API still permits callers **to construct an unready object and invoke methods out of order**. If `finish` is part of the public contract, preconditions must be stated clearly or expressed via a different design.

**Sequential reuse:**

```ts
const service = new CheckoutQuoteService();
const policy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

const cartA: Cart = {
  lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
  zone: "city",
};

service.prepare(cartA, policy);
const first = await service.finish(async () => 10);
const repeated = await service.finish(async () => 10);
```

Both `first` and `repeated` return the same quote. That is **not automatically a bug**: an API intentionally allowing `finish` to be idempotent might accept it. Yet if the contract requires "each prepare may finish only once" or subsequent calls must use a fresh cart, the second output is **reusing old state without preparation**. That is why **confirming the expected lifecycle** before editing is vital.

**Two interleaved turns:**

```ts
const cartB: Cart = {
  lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
  zone: "remote",
};

// Assume both calls share the same service and policy above.
const slowA = service.quote(cartA, policy, loadTaxForA);
const fastB = service.quote(cartB, policy, loadTaxForB);
```

`loadTaxForA` and `loadTaxForB` in the sketch are caller-supplied async dependencies. While A waits, B can overwrite all three fields. B calculates properly, yet A upon waking can read **B's subtotal, zone, and policy** alongside A's tax. We will write a test deterministically proving this exact interleaving.

## 4. Numeric Verification: Where Does the Discrepancy Come From?

With the policy from section 3, examine two requests:

| | Request A | Request B |
| --- | --- | --- |
| Cart | One item 400,000 VND, `city` | One item 600,000 VND, `remote` |
| Free threshold | 500,000 VND | 500,000 VND |
| Tax from loader | 10% | 0% |
| Correct subtotal | 400,000 VND | 600,000 VND |
| Correct shipping fee | 25,000 VND | 0 VND |
| Correct tax | `floor(425,000 × 10%) = 42,500 VND` | 0 VND |
| **Correct total** | **467,500 VND** | **600,000 VND** |

Suppose execution proceeds as:

1. A calls `prepare(cartA, policy)`, fields hold **400,000 VND, city, policy**.
2. A enters `finish` and awaits the Promise returning 10% tax.
3. B calls `prepare(cartB, policy)` on the **same instance**; fields become **600,000 VND, remote, policy**.
4. B gets 0% tax, finishes, and returns **600,000 VND**.
5. A's Promise resolves; A uses **10% tax** yet reads **B's fields**.
6. A returns **660,000 VND** instead of **467,500 VND**.

This is a **context-mixing bug**, not a rounding error. Even though JavaScript runs on a single thread in a typical event loop, continuations across `await` can **interleave**. Two CPU threads writing a variable simultaneously are not needed for corruption.

### 4.1. Tests That Force Execution Order Instead of Random Timing

To reproduce deterministically, create a Promise that settles only when the test explicitly calls `resolve`:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(settle => {
    resolve = settle;
  });
  return { promise, resolve };
}
```

The test for the **correct contract** below will **fail on the old `CheckoutQuoteService`**:

```ts
import { expect, it } from "vitest";
import { CheckoutQuoteService } from "./checkout-quote";

it("does not mix A and B data when two turns share one instance", async () => {
  const service = new CheckoutQuoteService();
  const slowTaxA = deferred<number>();

  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cartA: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };
  const cartB: Cart = {
    lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
    zone: "remote",
  };

  const pendingA = service.quote(
    cartA, policy, () => slowTaxA.promise
  );
  const resultB = await service.quote(
    cartB, policy, async () => 0
  );

  slowTaxA.resolve(10);
  const resultA = await pendingA;

  expect(resultB).toEqual({
    subtotalVnd: 600_000,
    shippingFeeVnd: 0,
    taxVnd: 0,
    totalVnd: 600_000,
  });
  expect(resultA).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});
```

On the prior version, A's actual output can be `{subtotalVnd:600000, shippingFeeVnd:0, taxVnd:60000, totalVnd:660000}` under the locked test schedule. **A failing test is reproduction evidence**, not a sign to alter assertions to match a buggy implementation.

The test assumes types and classes are exported when placed in `checkout-quote.ts`; snippets in this lesson are comparative variants—**do not copy duplicate-named definitions into one file**.

### 4.2. Why Sequential Tests Easily Miss This

If tests always `await service.quote(A)` **before** calling `service.quote(B)`, fields are overwritten only after A has finished reading them, so both return right results. Tests creating **a new service per case** also miss shared-instance risks.

Therefore, distinguish:

- **Single-invocation tests**: verify business formulas.
- **Reuse tests**: verify subsequent calls do not inherit unintended input.
- **Overlap tests**: verify overlapping operations on one instance do not mix contexts.
- **Before-init/partial-init tests**: verify error contracts or designs preventing unready states.

Do not declare "concurrency-safe" just because formula tests pass on single calls.

## 5. Proper Refactoring: Intermediate Data Bound to One Invocation

If `subtotal`, `zone`, and `policy` serve solely to compute **one** quote, there is no business reason for them to reside on a long-lived instance. Make them local data per invocation.

### 5.1. Version After: Snapshot Inputs Then Compute Result

```ts
type QuoteContext = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

function calculateQuote(
  ctx: QuoteContext,
  taxPercent: number
): CheckoutQuote {
  const shippingFeeVnd = ctx.subtotalVnd >= ctx.freeThresholdVnd
    ? 0
    : ctx.zone === "city" ? ctx.cityFeeVnd : ctx.remoteFeeVnd;

  const taxableVnd = ctx.subtotalVnd + shippingFeeVnd;
  const taxVnd = Math.floor(taxableVnd * taxPercent / 100);

  return {
    subtotalVnd: ctx.subtotalVnd,
    shippingFeeVnd,
    taxVnd,
    totalVnd: taxableVnd + taxVnd,
  };
}

export async function quoteCheckout(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
): Promise<CheckoutQuote> {
  // Capture data needed for this turn before the await point.
  const ctx: QuoteContext = {
    subtotalVnd: cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    ),
    zone: cart.zone,
    freeThresholdVnd: policy.freeThresholdVnd,
    cityFeeVnd: policy.cityFeeVnd,
    remoteFeeVnd: policy.remoteFeeVnd,
  };

  const taxPercent = await loadTaxPercent();
  return calculateQuote(ctx, taxPercent);
}
```

Key differences:

- Each invocation of `quoteCheckout` gets its **own `ctx` variable**; B cannot reassign A's `ctx` through a shared service.
- The snapshot holds **captured primitives**. If callers mutate policy or cart properties while A awaits, A's output still uses the initial snapshot, matching the lesson's assumed contract.
- `calculateQuote` is a **pure function** of its inputs, easy to unit-test without setting up a service or controlling lifecycles.
- The `prepare`/`finish` API causing hidden order dependencies is gone.

**Note on read-timing contracts:** snapshotting **before `await`** is an explicit choice. If real business logic requires reading the **latest policy after fetching tax**, that change needs its own specification/test. Behavior-preserving refactoring does not automatically mean snapshotting "as early as possible".

### 5.2. Do Not Confuse "Local Variable" with "All Data Is Immutable"

In JavaScript, a local variable can still hold a **reference to a mutable object** owned by the caller:

```ts
async function unsafeQuote(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
) {
  const heldCart = cart; // Local variable, yet still an alias.
  await loadTaxPercent();
  return heldCart.lines[0].quantity;
}
```

If the object `heldCart` points to is modified by the caller while awaiting, the result still changes. Hence the right choice depends on **data types, ownership, and required snapshot timing**. In the pricing example, we sum subtotal and copy numeric values before `await`; for nested objects or Maps/Sets, design snapshots deep enough for actually needed fields.

### 5.3. Testing the After Version with the Same Interleaving Schedule

```ts
import { expect, it } from "vitest";
import { quoteCheckout } from "./checkout-quote";

it("each invocation keeps its own context across await", async () => {
  const slowTaxA = deferred<number>();
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cartA: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };
  const cartB: Cart = {
    lines: [{ unitPriceVnd: 600_000, quantity: 1 }],
    zone: "remote",
  };

  const pendingA = quoteCheckout(
    cartA, policy, () => slowTaxA.promise
  );
  const resultB = await quoteCheckout(
    cartB, policy, async () => 0
  );

  slowTaxA.resolve(10);
  const resultA = await pendingA;

  expect(resultB.totalVnd).toBe(600_000);
  expect(resultA).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});

it("preserves fees on both sides of the free-shipping threshold", async () => {
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };

  const justBelow = await quoteCheckout({
    lines: [{ unitPriceVnd: 499_999, quantity: 1 }],
    zone: "city",
  }, policy, async () => 0);
  expect(justBelow.totalVnd).toBe(524_999);

  const atThreshold = await quoteCheckout({
    lines: [{ unitPriceVnd: 500_000, quantity: 1 }],
    zone: "remote",
  }, policy, async () => 0);
  expect(atThreshold.totalVnd).toBe(500_000);
});
```

The `deferred` helper here was defined in section 4.1; in real use, place it in the same test file or a team-managed test utility. Types and functions are assumed properly exported.

The overlap test passes in this version because each turn gets its **own input context**. Boundary tests protect `>=` comparisons and fee tiers so removing temporary fields never accidentally alters business logic.

## 6. When Algorithms Have Many Steps: Per-Run Method Object

Sometimes an algorithm genuinely has many steps and intermediate variables; stuffing everything into one giant function creates *Long Method*. One can use **Replace Method with Method Object** or a **per-run object** instead of putting temporary fields on a long-lived service.

Example if grouping the algorithm into an object is still preferred:

```ts
class QuoteRun {
  private readonly ctx: QuoteContext;

  constructor(cart: Cart, policy: ShippingPolicy) {
    this.ctx = {
      subtotalVnd: cart.lines.reduce(
        (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
      ),
      zone: cart.zone,
      freeThresholdVnd: policy.freeThresholdVnd,
      cityFeeVnd: policy.cityFeeVnd,
      remoteFeeVnd: policy.remoteFeeVnd,
    };
  }

  async execute(loadTaxPercent: LoadTaxPercent): Promise<CheckoutQuote> {
    const taxPercent = await loadTaxPercent();
    return calculateQuote(this.ctx, taxPercent);
  }
}

async function quoteUsingRunObject(
  cart: Cart,
  policy: ShippingPolicy,
  loadTaxPercent: LoadTaxPercent
): Promise<CheckoutQuote> {
  const run = new QuoteRun(cart, policy); // Fresh for each turn.
  return run.execute(loadTaxPercent);
}
```

`QuoteRun` exists solely for **one turn**, holding the captured context and avoiding overwrites when another request arrives. These snippets reuse `QuoteContext` and `calculateQuote` from section 5 rather than defining two separate algorithms.

Yet **Method Object is not mandatory**: if the algorithm is short and local variables suffice, adding a class only adds indirection. If using a Method Object, ensure instances **are never put into a singleton or cache and reused improperly**; doing so brings Temporary Field risks right back.

### A Note on Objects Whose Method Can Be Called Repeatedly

`QuoteRun.execute` above can currently be called repeatedly, querying `loadTaxPercent` each time. If the real contract demands **executing only once** (e.g., creating a transaction or issuing an invoice with side effects), represent and enforce that constraint or keep the instance internal to the run function so callers cannot invoke it arbitrarily. Never assume "one object per request" automatically grants one-shot or idempotent behavior.

## 7. Distinguishing Temporary Fields from Valid Lifecycle State

Some fields are assigned at a particular moment **because the object genuinely has a lifecycle**. For instance, a connection starts `disconnected` then transitions to `connected`; an order moves from `draft` to `submitted`. You cannot simply turn all such fields into locals.

### 7.1. With a State Machine, Make Valid States Explicit

```ts
type DraftInvoice = Readonly<{
  kind: "draft";
  lineItems: readonly string[];
}>;

type IssuedInvoice = Readonly<{
  kind: "issued";
  lineItems: readonly string[];
  issuedAt: Date;
  invoiceNumber: string;
}>;

type InvoiceState = DraftInvoice | IssuedInvoice;
```

In this model, `invoiceNumber` exists only in the `issued` state and is **expressed via a discriminated union**. It is no longer an `invoiceNumber?: string` field where multiple methods silently assume it was set.

Still, the state model above only expresses **data shape**. Rules for issuing invoices, generating numbers, transactions, and edit permissions still belong on the proper owner; changing TypeScript types alone does not enforce all runtime invariants.

### 7.2. Caches / Lazy Initialization Are Not Automatically Wrong

```ts
class Catalog {
  private cachedCount: number | undefined;

  constructor(private readonly items: readonly string[]) {}

  count(): number {
    if (this.cachedCount === undefined) {
      this.cachedCount = this.items.length;
    }
    return this.cachedCount;
  }
}
```

`cachedCount` can be valid because it is a **cache of immutable state across the catalog's lifetime**. Yet if `items` can mutate via an alias or another method, the cache goes stale; if async cache computation has side effects, add concurrency and error boundaries.

To evaluate a lazily initialized field, ask: **"Does it represent a lasting truth of the instance, or merely working data of the most recent call?"** That distinction matters more than whether the field starts `undefined`.

### 7.3. Asynchronously Initialized Resources

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

async function createInventoryService(
  connect: () => Promise<InventoryGateway>
) {
  const gateway = await connect();
  return {
    reserveStock(sku: string, quantity: number) {
      return gateway.reserve(sku, quantity);
    },
  };
}
```

Here the dependency finishes initializing **before the service can even be returned**. That removes the "create service then remember to call `initialize` before `reserveStock`" API from normal usage. Still, if the gateway can disconnect or needs closing on shutdown, resource lifecycles must still be managed; that is a **real responsibility**, not every post-init field being a smell.

## 8. Why Resetting Fields After Each Run Is Not Enough

A common attempted fix is:

```ts
class QuoteServiceWithReset {
  private currentContext: QuoteContext | undefined;

  async quote(
    cart: Cart,
    policy: ShippingPolicy,
    loadTaxPercent: LoadTaxPercent
  ): Promise<CheckoutQuote> {
    this.currentContext = {
      subtotalVnd: cart.lines.reduce(
        (sum, line) => sum + line.unitPriceVnd * line.quantity, 0
      ),
      zone: cart.zone,
      freeThresholdVnd: policy.freeThresholdVnd,
      cityFeeVnd: policy.cityFeeVnd,
      remoteFeeVnd: policy.remoteFeeVnd,
    };

    try {
      const taxPercent = await loadTaxPercent();
      if (!this.currentContext) {
        throw new Error("Prepared context was cleared");
      }
      return calculateQuote(this.currentContext, taxPercent);
    } finally {
      this.currentContext = undefined;
    }
  }
}
```

This example reuses `QuoteContext` and `calculateQuote` from section 5. It illustrates a commonly suggested fix: "put context on a field, then clear it in `finally`". The code is syntactically valid yet **unsafe when one instance serves two overlapping turns**.

The bug remains when two turns interleave:

1. A writes `currentContext = A` then awaits `loadTaxPercent`.
2. B writes `currentContext = B` and receives tax early; B finishes, runs `finally`, and **clears the field**.
3. A resumes, sees `currentContext` was cleared, and throws. If A resumed right before B cleared it, A would read **B's context**.

For sequential tests, `finally` curbs stale state on subsequent runs. **For an instance shared across overlapping turns, clearing does not isolate invocations.**

Another variant places a **mutex** lock to serialize calls. That can be necessary if the object truly owns a resource permitting only one operation at a time. Yet serializing a pure calculation solely to protect temporary fields usually adds needless contention; local variables or per-run objects are clearer and easier to test.

### Do Not Accidentally Alter Error Contracts While "Fixing a Race"

If the old version had `Call prepare before finish`, a new version with no public `finish` removes that out-of-order error entirely. That API change may be reasonable for internal code, yet **public consumers** need a migration plan. Do not claim "100% compatible" simply because valid quote results match.

## 9. When Must "Concurrency" Be Verified?

Not every object with Temporary Fields is shared across requests. Find the **actual scope**:

| How Instance Is Created and Kept | Interleaving Possible? | What Must Be Confirmed |
| --- | --- | --- |
| `new Quoter()` inside one call, never escaping scope | Usually belongs to one turn. | Does the object get passed to other callbacks or reused? |
| Singleton created at bootstrap | Multiple callers can use the same instance. | Are there per-request fields or mutable state? |
| DI container `singleton` scope | Can be shared across requests. | Which fields are valid only for one request? |
| DI container `request` scope | Each request gets its own instance per framework contract. | Can one request run multiple overlapping operations on the same instance? |
| Worker pool / object pool | Instance reused after a task finishes. | Are resets thorough and concurrency prevented? |
| UI component holding long-lived instance | Events can invoke methods multiple times. | Can old callbacks or Promises resolve late? |
| Job scheduler with overlapping runs | Next run may start before prior run ends. | Are there locks, per-job instances, or idempotency? |

**Do not assert every singleton is wrong.** A shared HTTP client or connection pool can be designed for concurrency. The code smell lies in **putting single-operation intermediate data into unbounded shared fields**, not in the scope's name.

### Interleaving in JavaScript vs True Parallelism

In Node.js/JavaScript, two async operations on the same event loop commonly interleave at yield points like `await`; that alone suffices to corrupt shared fields. In environments with worker threads or multiple processes, plain JavaScript objects **are not automatically shared directly across processes**, yet external resources like databases/caches can still be shared across workers. Do not lump all concurrency bugs into one mechanism.

Where true concurrency exists over shared memory or databases, also inspect transactions, locking, and visibility; local variables solve only **per-invocation temporary data**, not external-resource synchronization strategies.

## 10. Gathering Evidence: Which Fields Are "Temporary"?

When noticing a class with many non-business fields, do not start deleting. Build a table:

| Candidate Field | Who Writes? | Who Reads? | Valid Starting When? | Must Live Until When? |
| --- | --- | --- | --- | --- |
| `scratchSubtotalVnd` | `prepare(cart)` | `finish()` | After `prepare` | Current quote turn only |
| `scratchZone` | `prepare(cart)` | `finish()` | After `prepare` | Current quote turn only |
| `scratchPolicy` | `prepare(cart, policy)` | `finish()` | After `prepare` | Current quote turn only |
| `orderStatus` | Business commands | Queries, workflow | Since order creation | Entire order lifecycle |
| `cachedCount` | First count calc | Subsequent reads | Once cache populated | Until source data changes |
| `connection` | Bootstrap | I/O methods | After successful connect | Until shutdown/reconnect |

The first three rows are strong candidates because the data belongs to **one quote turn**, yet sits on an object that can outlive many turns.

### Code Review Signs

- Field assigned only in `prepare`, `calculatePartOne`, or `initForRequest`.
- Multiple methods contain `if (this.field === undefined) throw ...`.
- Class has `reset`, `clear`, or `cleanup` to "keep the object clean" between uses.
- Method omits needed input parameters and relies on another method having run beforehand.
- Bug appears only when reusing an instance or calling two overlapping requests.
- Tests require `beforeEach` to invoke an initializer rather than each test constructing valid inputs.
- Splitting a *Long Method* promoted locals into instance fields just so helper methods could reach them.

**A single sign is not enough.** `reset` can be a valid part of a stateful parser or pool, and `undefined` checks can be intentional invariants. Read **why it exists, ownership, and actual usage patterns**.

### Distinguishing Code Smells from Metrics

An analyzer warning "field used in one method" or "field assigned only in constructor/one method" helps narrow candidates, yet cannot prove temporariness. **Classification lies in data validity duration relative to instance lifetime**, alongside bug evidence or maintenance cost. Metrics like optional field count, initializer caller count, `reset` frequency, or reuse-bug rate are merely signals.

## 11. Three-Dimensional Testing Matrix Strategy

Instead of testing only ideal-case outputs, specify **the contract of each state and call history**.

| Test Group | How to Execute | Outcome to Protect |
| --- | --- | --- |
| **Before-init** | Call method before `prepare` or before dependency is ready. | Clear error message or API preventing invalid state creation. |
| **Partial-init** | Run init branch setting only a subset of fields. | Disallow processing a patchwork context. |
| **Single invocation** | One cart, one policy, one tax rate. | Exact subtotal, shipping, tax, and total. |
| **Sequential reuse** | A → B → A on the same instance. | Final A result is uncontaminated by B's data. |
| **Repeated finish** | Call `finish` multiple times after one `prepare`. | Obeys confirmed one-shot or idempotency rule. |
| **Overlapping calls** | A awaits Promise; B completes; A resumes. | No data mixing between the two turns. |
| **Failure then retry** | Tax loader throws, then next request retries. | Retains no error state or swapped data. |
| **Different policies** | Two distinct requests with clear thresholds/units. | No policy/tenant leakage through the instance. |
| **Input mutation** | Caller modifies cart/policy while A is at `await`. | Matches defined snapshot timing or update semantics. |

For concurrency tests, prefer **deferred Promises, fake dependencies, and controllable barriers** over `setTimeout` hoping a race happens. A test that "randomly fails once" is hard to use as proof of a fix.

### 11.1. Before-Init Error Test

```ts
import { expect, it } from "vitest";

it("finish throws clear error if not prepared", async () => {
  const service = new CheckoutQuoteService();
  await expect(service.finish(async () => 10))
    .rejects.toThrow("Call prepare before finish");
});
```

This test checks the **old version's contract**. In the new `quoteCheckout` version, no public `finish` method exists to call before init. Hence when changing APIs, **migrate or remove tests per design decision**—do not keep a test checking removed behavior as if it were a bug.

### 11.2. Loader Error and Retry Test

```ts
import { expect, it } from "vitest";
import { quoteCheckout } from "./checkout-quote";

it("tax load error does not taint a subsequent quote", async () => {
  const policy: ShippingPolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cart: Cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city",
  };

  await expect(quoteCheckout(cart, policy, async () => {
    throw new Error("Tax service unavailable");
  })).rejects.toThrow("Tax service unavailable");

  const next = await quoteCheckout(cart, policy, async () => 10);
  expect(next.totalVnd).toBe(467_500);
});
```

The test guards **loader error propagation** and subsequent call independence in the example. It does not cover timeouts, cancellation, or where tax is actually computed in production systems.

### 11.3. Verifying Input Snapshot Across `await`

```ts
it("defines price snapshot from start of quote", async () => {
  const pendingTax = deferred<number>();
  const mutablePolicy = {
    freeThresholdVnd: 500_000,
    cityFeeVnd: 25_000,
    remoteFeeVnd: 45_000,
  };
  const cart = {
    lines: [{ unitPriceVnd: 400_000, quantity: 1 }],
    zone: "city" as const,
  };

  const pendingQuote = quoteCheckout(
    cart, mutablePolicy, () => pendingTax.promise
  );

  // Caller mutates old objects after quote has read inputs.
  mutablePolicy.freeThresholdVnd = 300_000;
  cart.lines[0].unitPriceVnd = 600_000;

  pendingTax.resolve(10);
  const result = await pendingQuote;

  expect(result).toEqual({
    subtotalVnd: 400_000,
    shippingFeeVnd: 25_000,
    taxVnd: 42_500,
    totalVnd: 467_500,
  });
});
```

The example intentionally uses mutable objects on the caller side to prove `quoteCheckout` **captures primitives** before `await`. If the current contract demands pricing against data versions at commit time, replace this test with business-accurate consistency rules. **Avoid claiming local snapshots automatically prevent all database races or uncopied nested-object mutations.**

## 12. Common Mistakes When Fixing Temporary Fields

**Assigning defaults just to eliminate `undefined`.** Setting `scratchSubtotal` to `0` lets methods run before init without throwing, yet produces semantically wrong outputs. Defaults must come from contracts, not mask missing lifecycles.

**Resetting only in `finally`.** Reduces stale state under sequential runs, yet turn B can clear fields A is still waiting on. Resets do not create invocation isolation.

**Wrapping every calculation in a mutex.** Locking can fit when an object owns a truly non-concurrent resource; for pure functions, it replaces a design flaw with needless serialization.

**Using a singleton to hold intermediate variables.** Singletons turn per-request fields into app-wide shared slots. Moving from locals to singleton fields to "split methods" introduces *Global Data* and *Mutable Data*.

**Treating `Readonly` as a runtime lock.** `Readonly<T>` applies only during typechecking; mutable aliases or JavaScript can still modify objects. When snapshots are required, define depth and timing explicitly.

**Thinking "single-threaded async has no races".** Within one event loop, `await` lets another request mutate fields before continuation resumes.

**Moving fields onto a per-turn object then storing it long-term.** A Method Object helps only when **instance scope matches operation scope**. Caching/holding it in a singleton brings Temporary Fields right back.

**Changing data-fetch timing without checking business rules.** Snapshotting before `await` vs reading latest data after `await` can yield different results; align with contracts and consistency requirements.

**Dropping error cases across compatibility boundaries.** For a two-phase public API, replacing with a single-phase function can improve design yet requires migration, deprecation, or adapters instead of sudden signature breaks.

**Ignoring errors around side effects.** A workflow sending email or writing orders may have completed an external step before throwing. Moving temporary variables to locals does not solve transactions, retries, or idempotency.

**Testing only final amounts.** A calculation can pass in isolation yet fail under overlap or mid-flight input mutation; explicitly test state hazards.

## 13. Hands-On Exercise: Report Exporter Holding Prior-Turn Fields

A CSV export service has two phases:

```ts
type ReportRow = Readonly<{
  orderId: string;
  totalVnd: number;
}>;

class ReportExporter {
  private currentRows: readonly ReportRow[] | undefined;

  prepare(rows: readonly ReportRow[]): void {
    this.currentRows = rows;
  }

  async render(
    loadHeader: () => Promise<string>
  ): Promise<string> {
    if (!this.currentRows) throw new Error("Not prepared");
    const header = await loadHeader();

    // Reading this.currentRows after await.
    const rows = this.currentRows;
    if (!rows) throw new Error("State unavailable");

    return [
      header,
      ...rows.map(row => row.orderId + "," + row.totalVnd),
    ].join("\n");
  }
}
```

Product assumptions: each export takes its **own row list**, headers are loaded asynchronously by a dependency, and two exports can overlap on the shared service. Example IDs contain no commas, quotes, or newlines; **this is solely a lifecycle exercise**, not a production CSV implementation safe for arbitrary input.

### Questions

1. Which field is a Temporary Field candidate? Why does it not belong to the exporter's long-term lifecycle?
2. What happens if `render` is called before `prepare`? What can happen if `render` is called again after one report?
3. If A prepares row `A-01` and awaits its header, while B prepares `B-02` and finishes first, which data will A export?
4. Propose the smallest API free of `prepare → render` ordering that handles two interleaved turns.
5. If row data is mutated by the caller via an alias during `await`, is converting `currentRows` to a local variable enough?
6. Write an overlap test without sleeps or random timing.
7. When would keeping a `ReportRun` object still make sense instead of just a function?

### Suggested Solution

`currentRows` is meaningful only for **one** export. The current API allows calling `render` out of order, and retains the prior list after exporting finishes. If A awaits `loadHeader`, B can overwrite `currentRows`; when A resumes, it exports **B's rows under A's header**.

A simple version:

```ts
async function renderReport(
  rows: readonly ReportRow[],
  loadHeader: () => Promise<string>
): Promise<string> {
  // Snapshot primitives needed to build the report.
  const rowData = rows.map(row => ({
    orderId: row.orderId,
    totalVnd: row.totalVnd,
  }));

  const header = await loadHeader();
  return [
    header,
    ...rowData.map(row => row.orderId + "," + row.totalVnd),
  ].join("\n");
}
```

This function holds no fields from prior turns. Copying each record into two primitive values before `await` also defines the **data snapshot** used for the report. If ReportRow contained nested objects or needed fresh data upon export, revisit the snapshot design.

### Test Verifying Two Overlapping Turns

```ts
import { expect, it } from "vitest";

it("each renderReport call preserves its own rows", async () => {
  const headerForA = deferred<string>();

  const pendingA = renderReport(
    [{ orderId: "A-01", totalVnd: 100_000 }],
    () => headerForA.promise
  );
  const resultB = await renderReport(
    [{ orderId: "B-02", totalVnd: 200_000 }],
    async () => "header-B"
  );

  headerForA.resolve("header-A");
  const resultA = await pendingA;

  expect(resultB).toBe("header-B\nB-02,200000");
  expect(resultA).toBe("header-A\nA-01,100000");
});
```

The `deferred` helper was introduced in section 4. In a real project, tests must declare or import the helper, and add CSV escaping/encoding tests per their contract. If report building involves multi-step invariants, resources, or complex config, a **per-turn `ReportRun`** can make sense; what to avoid is a long-lived exporter holding `currentRows` across turns.

## 14. Review Checklist: Initialization, Reuse, and Concurrency

Before keeping a field used only across a few methods, answer:

1. **Is the field meaningful for the object's whole lifecycle or only for one processing turn?** Can you name a single turn/operation that owns it?
2. **Who writes and who reads the field?** Is there a writer–reader table and mandatory method ordering?
3. **Can methods be called before initialization?** Is that condition expressed in the API, factory, or state machine?
4. **Can any branch initialize only part of the fields?** Could an exception or early return leave the object in a patchwork state?
5. **After completion, is the data intentionally reused?** Or could the next turn inherit stale values?
6. **If called A → B → A on the same instance, are outputs right?** Have differing inputs and policies been tested?
7. **Are there `await` points, callbacks, or events permitting overlapping operations?** Could turn A read fields B just wrote?
8. **What is the instance's true scope?** Fresh per invocation, request-scoped, singleton, UI component, or object pool?
9. **Does resetting in `finally` introduce new problems?** Could another turn still be using the field when cleared?
10. **Can variables become locals or explicit results?** If the algorithm is complex, would a **per-turn** Method Object fit better?
11. **Do local variables still reference caller-owned mutable objects?** How deep must the snapshot be?
12. **Is snapshot timing contracted?** Does reading before vs after I/O affect business logic and transactions?
13. **Is the field a real cache/lifecycle state?** If yes, who manages invalidation, errors, initialization, and resource closing?
14. **Do tests reproduce historical bugs?** Are before-init, reuse, overlap, error/retry, and boundary cases covered?
15. **Are public APIs and side effects protected?** Are signatures, error ordering, or idempotency being altered during refactoring?
16. **Do you know when to stop?** The goal is isolating each operation's state, not deleting every field in the design.

**Conclusion:** A *Temporary Field* is suspect when **single-turn data is stored on an object reusable across multiple turns**. Checking initialization is necessary yet insufficient: ask how the object is **reused** and whether two turns can **interleave** across `await` or callbacks. Verify with lifecycle maps, writer–reader tables, and order-controlled tests; then favor local variables, explicit snapshots, or objects whose lifetime equals one operation. Retain real state fields when invariants and owners are clear—the goal is **eliminating timing dependencies and unintended data leaks**, not banning state.

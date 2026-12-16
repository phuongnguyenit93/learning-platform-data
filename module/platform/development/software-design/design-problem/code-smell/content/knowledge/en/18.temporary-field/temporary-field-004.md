# Replacing Temporary Fields with Local Variables When Scope Permits

A `QuoteService` has fields `subtotalVnd`, `discountedSubtotalVnd`, and `deliveryFeeVnd`. They are assigned whenever calculating a quote, used only during the calculation of that single quote, and overwritten on the next call. The fields appear harmless, yet a maintainer must ask: *Is this genuine state of the service, or merely intermediate results of a single calculation?* If two calls share one instance, one call might even read an intermediate value just written by the other.

That is a sign of **Temporary Field**: an object property meaningful only during a brief phase or execution branch, while the object's lifetime outlasts that phase. An effective refactoring direction is **moving temporary fields into local variables of the operation that needs them**, when data is not required to persist across calls.

This lesson belongs to the **Temporary Field** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module builds skills in identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, spotting responsibility and maintainability risks, and verifying via **context, tests, and metrics** before choosing a refactoring. The lesson centers on **determining the true lifetime scope of data**, rather than mechanically deleting every infrequently used field.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize fields holding only intermediate data of a single calculation or invocation.
2. Distinguish **temporary fields** from **domain state, intentional caches, multi-step processes, and long-lived dependencies**.
3. Verify read/write scopes, instance lifetimes, potentially interleaving `await` points, and uninitialized states.
4. Apply **Replace Field with Local Variable**, **Extract Function**, explicit parameters, or per-operation context objects at the right time.
5. Write unit tests, repeated-call tests, and **deterministic concurrency tests** to prove absence of cross-call interference.
6. Preserve formulas, rounding, errors, side effects, APIs, and persistence contracts when changing designs.

## 1. What Is a Temporary Field?

A **field** is data belonging to an object. It normally exists at least as long as the object lives and can be accessed by multiple methods of the object. A **local variable** belongs to a single function/method execution, has its name scoped to a block/function, and gives each invocation its own storage.

The difference stands out when a field stores only an intermediate result:

~~~typescript
class DiscountCalculator {
  private subtotalVnd = 0;

  calculate(lines: readonly OrderLine[]): number {
    this.subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(this.subtotalVnd * 0.9);
  }
}
~~~

If `subtotalVnd` is used solely inside `calculate()`, and is not state needing observation after the call, the field creates an unnecessary **binding to the instance**. It can become a local:

~~~typescript
class DiscountCalculator {
  calculate(lines: readonly OrderLine[]): number {
    const subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    return Math.round(subtotalVnd * 0.9);
  }
}
~~~

With this illustrative snippet, both versions return the same value on valid data, yet the latter **does not retain the previous calculation's subtotal** on the object. Readers no longer need to check whether other methods modify the field mid-way.

**Note:** `private` in TypeScript does not turn a field into local data; every method on the instance can still read or write it. Nor can `readonly` substitute for determining **lifetime** when data is actually computed per invocation.

### 1.1. Common Signals

| Observed Sign | Why Worth Investigating? | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Field assigned and read only within one method | Could be a local promoted onto the instance | May be needed for debug/observability per contract |
| Field usually `null`, `undefined`, or `0` except when running one operation | Object has state valid only in certain phases | Could be a valid state machine |
| A `prepare()` method writes the field, and `execute()` reads it right after | Implicit call-order dependency exists | Could be an intentional multi-phase workflow |
| Every call resets a batch of fields before calculating | Data may belong solely to a single invocation | Genuine state between steps might be needed |
| Field named `temp`, `current`, `working`, `result` | Name hints at in-flight processing data | A name alone does not prove a smell |
| Tests must create a fresh instance per case to avoid stale data | Potential state bleed or order coupling | Could be test setup not matching lifecycle |
| Service registered as singleton while field varies per request | Risk of cross-caller interference | Need to verify framework and concurrent usage |
| Field used in one branch while another branch keeps old value | Easy to read stale state | Might intentionally store previous run's result |

**Conclusions must rest on data semantics**, not a rule like "fields used in fewer than two methods are a smell". A domain object whose `issuedAt` becomes non-`null` only after invoicing can still be completely valid domain state.

## 2. Why Temporary Fields Make Maintenance Harder

A local variable appears near where it is used and is created fresh when the method runs. A field forces readers to inspect **the entire class and all write sites** before being sure what value it holds.

### 2.1. Comprehension Cost

- **Must trace state:** to know where `discountedSubtotalVnd` came from, readers search every method that might assign the field.
- **Call order becomes a hidden contract:** `render()` may work properly only after `calculate()`, yet the type system does not enforce that order.
- **Object holds invalid states:** a field initialized to `0` to appease the compiler before any calculation makes `0` mean both "no result yet" and a valid result.
- **Hard to evaluate reentrancy:** nested calls or calls across `await` on the same instance can overwrite active data.
- **Improper responsibility growth:** another method sees the field already exists and starts using it for an unrelated business task.

### 2.2. Maintenance Cost

| Common Change | With Temporary Instance Fields | With Properly Scoped Locals |
| --- | --- | --- |
| Add a new quote case | Must check whether fields are reset in all branches | Values are created strictly within that run |
| Allow two requests concurrently | Must inspect read/write conflicts on instance | Primitive locals belong to each invocation |
| Extract a step into a helper function | Tempting to let helper read `this.temp` implicitly | Pass explicit inputs or return explicit outputs |
| Test multiple cases on the same object | Risk of depending on previous run's results | Tests isolate more easily if no other state exists |
| Add retry on error | Field may retain values from prior failed attempt | Each call gets a fresh set of values |
| Serialize or persist object | Intermediate fields may leak/save unintentionally | Locals are not properties of the object |

This **does not mean local variables are always faster or always safe**. If data contains mutable objects shared by reference, invocations can still affect each other. If a method performs I/O or updates shared resources, locals do not solve database or cache races on their own.

## 3. Determining Data Lifetime Scope Before Fixing

When spotting a suspect field, check four aspects:

1. **When is the field created/assigned?** In the constructor, on every call, or inside a `prepare` method?
2. **Who reads it?** One block, multiple methods within one operation, a subsequent request, UI, serializer, or ORM?
3. **How long must the value survive?** Only during calculation, across an `await`, across methods, across a transaction, or after persistence?
4. **Who can mutate it?** Only the current call, another method, callbacks, subscribers, or external code via reference?

### 3.1. Lifecycle Classification Table

| Data | Desired Scope | Usually Best Placed In |
| --- | --- | --- |
| Subtotal for computing current quote | Single `quote()` invocation | Local variable |
| Discount tier selected for that exact quote | Per-call snapshot | Local or operation input/context |
| Finalized order total | Lives with order domain entity | Field with clear invariant, or immutable record |
| Transaction ID for retry/commit | Single transaction | Transaction-scoped Context/Unit of Work |
| Rate table cache per tenant/version | Across calls per cache policy | Cache with explicit key, lifetime, and invalidation |
| Counter allocating system-wide sequences | Across calls/processes per contract | Appropriate atomic/sequence store, not local |
| Multi-chunk upload progress across requests | Across multiple steps or session | Durable/isolated workflow state |
| Formatter holding no request data | Service lifetime | Stateless singleton may be valid |

A **local variable inside an `async` function** survives within that function's invocation across `await` points. Therefore, "needs to be used after `await`" is **not** an automatic reason to promote data to an instance field.

### 3.2. When Can a Field Not Be Replaced with a Simple Local?

If a field is read **after the method returns, in another method/call**, a local inside the first method is no longer suitable storage. For instance, `beginUpload()` records a session and `appendChunk()` reads it in a later request; this requires a **workflow object, repository, or session state** with clear identity and lifecycle. Simply replacing it with `const session = ...` inside `beginUpload()` will fail to preserve behavior.

Likewise, a field intentionally exposed by a public API or ORM is **part of a contract** and cannot be deleted just for looking like an intermediate value. Even when discovering data is actually temporary, verify contracts before relocating it.

## 4. Running Example: Quoting with Three Calculation-Only Fields

Suppose a quoting service has illustrative rules:

- Merchandise subtotal is the sum of `unitPriceVnd × quantity` across lines.
- `GOLD` customers receive **10% off merchandise**; `STANDARD` receives no discount.
- `REMOTE` delivery fee is **50,000 VND**; `LOCAL` is 0.
- Discount is applied to **subtotal before adding delivery fee** and rounded to an integer VND.
- A `DiscountRatePort` fetches the discount rate from system-accepted configuration; the operation may be asynchronous.

This is a **hypothetical policy for studying refactoring**, not a real system's tariff. Inputs are assumed valid at the boundary; production code must verify unit-price sources, tenant, and caller permissions separately.

### 4.1. Type and Dependency Definitions

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";
type DeliveryZone = "LOCAL" | "REMOTE";

type OrderLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type QuoteInput = Readonly<{
  customerTier: CustomerTier;
  deliveryZone: DeliveryZone;
  lines: readonly OrderLine[];
}>;

interface DiscountRatePort {
  rateFor(tier: CustomerTier): Promise<number>;
}
~~~

`rateFor` in the example returns `0.1` for `GOLD` and `0` for `STANDARD`. A real system might look up policy by tenant, effective timestamp, and version; those factors must be explicit in the contract if they determine outcomes.

### 4.2. Before Refactoring: Fields Used as Working Variables

~~~typescript
class UnsafeQuoteService {
  private subtotalVnd = 0;
  private discountedSubtotalVnd = 0;
  private deliveryFeeVnd = 0;

  constructor(private readonly rates: DiscountRatePort) {}

  async quote(input: QuoteInput): Promise<number> {
    this.subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );

    const discountRate = await this.rates.rateFor(
      input.customerTier
    );

    this.discountedSubtotalVnd = Math.round(
      this.subtotalVnd * (1 - discountRate)
    );
    this.deliveryFeeVnd =
      input.deliveryZone === "REMOTE" ? 50_000 : 0;

    return this.discountedSubtotalVnd + this.deliveryFeeVnd;
  }
}
~~~

All three fields describe **one ongoing calculation**. No contract says callers need to read subtotal or delivery fee *after* `quote()` returns. The class can be reused across many quotes, so one call's fields can be overwritten by another call.

**Do not misdiagnose:** one might think "every `quote` call reassigns all three fields, so no stale value survives". That holds only if calls **do not interleave and have no error/early-exit branches**. `await rates.rateFor()` pauses a call after writing `subtotalVnd` but before consuming it. That is the window where another call can alter the field.

### 4.3. Tracing Two Calls A and B

Suppose:

- **A:** cart 2 × 100,000 VND, tier `GOLD`, delivery `REMOTE` → should be **230,000 VND**.
- **B:** cart 1 × 100,000 VND, tier `STANDARD`, delivery `LOCAL` → should be **100,000 VND**.
- Fetching the rate for A blocks temporarily; B completes while A waits.

~~~text
Time           Request A                        Shared fields                 Request B
----           ---------                        -------------                 ---------
t1             calc subtotal A = 200000         subtotalVnd = 200000
t2             await rateFor("GOLD")  ──┐
t3                                      │       subtotalVnd = 100000          calc subtotal B
t4                                      │       discounted = 100000           rateFor("STANDARD")
t5                                      │       delivery = 0                  B returns 100000
t6             resume, rate = 0.1     <─┘
t7             read subtotalVnd = 100000        discounted = 90000
t8             add REMOTE fee 50000             delivery = 50000
t9             A returns 140000                 wrong: should be 230000
~~~

Multiple CPU threads are not needed for this bug in JavaScript: async callbacks interleave across `await`. If the service is configured as `singleton`, the risk is obvious. If each request constructs its own instance, cross-request corruption may not happen under that setup, **yet the fields still carry no long-term state meaning** and the class remains harder to understand than necessary.

### 4.4. Why Changing `private` to `protected` or `readonly` Doesn't Fix It

`private` in TypeScript prevents external code from accessing fields via the type system, **not concurrent invocations of the same method** from writing them. `protected` even widens access to subclasses. `readonly` does not fit fields repeatedly recomputed by methods. A safer path is **narrowing storage down to each invocation**.

## 5. After Refactoring: Locals Hold Per-Call Results

This is the most direct version of **Replace Field with Local Variable**:

~~~typescript
class QuoteService {
  constructor(private readonly rates: DiscountRatePort) {}

  async quote(input: QuoteInput): Promise<number> {
    const subtotalVnd = input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );

    const discountRate = await this.rates.rateFor(
      input.customerTier
    );

    const discountedSubtotalVnd = Math.round(
      subtotalVnd * (1 - discountRate)
    );
    const deliveryFeeVnd =
      input.deliveryZone === "REMOTE" ? 50_000 : 0;

    return discountedSubtotalVnd + deliveryFeeVnd;
  }
}
~~~

`subtotalVnd`, `discountedSubtotalVnd`, and `deliveryFeeVnd` exist solely inside the **current invocation**. After `await`, call A resumes with its own `subtotalVnd`, rather than reading a `this.subtotalVnd` slot B could overwrite.

Points preserved on valid inputs in the example:

| Contract | Before Refactor (Single Call) | After Refactor |
| --- | --- | --- |
| Subtotal formula | Sum of unit price × quantity | Preserved |
| GOLD perk | 10% off, rounded before delivery fee | Preserved |
| REMOTE fee | Add 50,000 VND | Preserved |
| Rate lookup order | Compute subtotal then `await rateFor` | Preserved |
| Return type | `Promise<number>` | Preserved |
| `rateFor` side effect | Invokes dependency once | Preserved once |
| Scope of intermediates | Instance fields | Per-call locals |

This is not a claim that the entire system is guaranteed free of other concurrency bugs. `DiscountRatePort` could still read an unsafe cache or global state; input `lines` could be a mutable array modified by another caller. **This refactoring resolves the three temporary fields specifically**, without replacing evaluation of dependencies and other shared data.

### 5.1. Why Do Local Variables Survive Across `await`?

When an `async function` pauses at `await`, the runtime retains the continuation context needed for **that specific invocation**. Call B has an independent context from A. Hence A's `const subtotalVnd` remains 200,000 after B finishes computing subtotal 100,000.

However, if a local holds a **reference to the same mutable object**, two calls can still mutate that object simultaneously. Local variables isolate **bindings/values**, not automatically creating deep copies or transaction isolation.

## 6. Testing to Deterministically Reproduce Cross-Call Interference

Concurrency tests should not rely on `setTimeout(5)` or hope the scheduler triggers a race. Use a **deferred promise** to intentionally pause A at `rateFor("GOLD")`, let B complete, and then resume A.

### 6.1. Deferred Helper Used in Tests

~~~typescript
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}
~~~

This is a **test** utility, not global state to add to production. When a test finishes, release gates even if early assertions fail so the test suite does not hang.

### 6.2. Diagnostic Test for Field-Based Version — Expected to FAIL

Example using Vitest; types and classes from section 4 are assumed imported or placed in the same test module:

~~~typescript
import { expect, it } from "vitest";

it("two quotes must not read each other's subtotal", async () => {
  const goldGate = deferred<void>();
  const rates: DiscountRatePort = {
    rateFor: async tier => {
      if (tier === "GOLD") {
        await goldGate.promise;
      }
      return tier === "GOLD" ? 0.1 : 0;
    }
  };
  const service = new UnsafeQuoteService(rates);

  const pendingGold = service.quote({
    customerTier: "GOLD",
    deliveryZone: "REMOTE",
    lines: [
      { sku: "A", unitPriceVnd: 100_000, quantity: 2 }
    ]
  });

  const standard = await service.quote({
    customerTier: "STANDARD",
    deliveryZone: "LOCAL",
    lines: [
      { sku: "B", unitPriceVnd: 100_000, quantity: 1 }
    ]
  });

  goldGate.resolve(undefined);
  const gold = await pendingGold;

  expect(standard).toBe(100_000);
  expect(gold).toBe(230_000);
});
~~~

With `UnsafeQuoteService`, A's actual result is typically **140,000 VND**, so the `230_000` assertion is **expected to fail**. This is intentional: the test expresses the **correct behavior to protect**, rather than legitimizing buggy behavior. The interleaving schedule is controlled by promises and does not depend on machine speed.

If a test needs protection against hanging when setup fails, wrap execution in `try/finally` so the gate always `resolve`s before cleanup. In a real test suite, also set appropriate timeouts and avoid sharing the exact service object across tests if tests run in parallel.

### 6.3. Corresponding Test for Local-Variable Version — Expected to PASS

Simply construct `new QuoteService(rates)` instead of `new UnsafeQuoteService(rates)`, keeping the same data and pause schedule. Expectations now:

~~~typescript
expect(standard).toBe(100_000);
expect(gold).toBe(230_000);
~~~

Because A holds `subtotalVnd = 200_000` in its own local, B cannot overwrite it. Once B finishes first and A resumes, A's price is still computed from the proper cart. This tests **data scope**, not the rate policy; add boundary value and dependency-error tests if the real system requires them.

### 6.4. Minimum Behavioral Test Table

With a cart subtotal of 200,000 VND:

| Customer Tier | Delivery Zone | Rate | Expected Total |
| --- | --- | ---: | ---: |
| STANDARD | LOCAL | 0% | **200,000 VND** |
| GOLD | LOCAL | 10% | **180,000 VND** |
| GOLD | REMOTE | 10% | **230,000 VND** |
| STANDARD | REMOTE | 0% | **250,000 VND** |

To verify rounding, test values producing fractional parts on multiplication, boundary values, and dependency errors. A refactoring preserving the **original arithmetic expression** reduces the risk of changing outputs due to operation order.

## 7. Refactoring Temporary Fields When Multiple Methods Share an Operation

The simplest case is a field used within one method. Harder is **multiple methods in the same class using temporary fields** to split phases of one operation:

~~~typescript
class LegacyInvoicePrinter {
  private currentTotalVnd = 0;

  print(invoice: InvoiceInput): string {
    this.calculateTotal(invoice);
    return this.render(invoice);
  }

  private calculateTotal(invoice: InvoiceInput): void {
    this.currentTotalVnd = invoice.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  private render(invoice: InvoiceInput): string {
    return (
      "Invoice " + invoice.id +
      ": " + this.currentTotalVnd + " VND"
    );
  }
}
~~~

`currentTotalVnd` needs to exist only **during `print()`**. Yet the sub-methods communicate via **implicit state**. To switch to locals, change the interface between them: the total-calculating function **returns** the value, and the render function **receives** the value.

### 7.1. After Refactoring: Data via Parameters and Return Values

~~~typescript
class InvoicePrinter {
  print(invoice: InvoiceInput): string {
    const totalVnd = this.calculateTotalVnd(invoice.lines);
    return this.render(invoice.id, totalVnd);
  }

  private calculateTotalVnd(
    lines: readonly OrderLine[]
  ): number {
    return lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  private render(invoiceId: string, totalVnd: number): string {
    return "Invoice " + invoiceId + ": " + totalVnd + " VND";
  }
}
~~~

In this example, `InvoiceInput` is an illustrative type:

~~~typescript
type InvoiceInput = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;
~~~

Now `calculateTotalVnd` is a function **with no side effects on the instance**; `render` does not read `this.currentTotalVnd`. Both can be tested independently if complexity warrants, without needing to export every helper as public API.

### 7.2. Identifying "Data Routed Through Fields"

If method A computes `x`, assigns `this.x`, and method B consumes `this.x` with no other reason for `x` to exist, you are using a field as a **data channel between methods of the same operation**. A fitting refactoring is:

1. Have method A return `x`.
2. Hold `x` in a local inside the orchestrating method.
3. Pass `x` explicitly into method B.
4. Remove the field after verifying no valid readers remain.

Increasing parameter counts slightly is not inherently bad. A few named values belonging to a single operation are usually safer than implicit state. If data passes through many functions and forms **a genuine business concept**, a small `QuoteContext` or value object can be used, rather than an `EverythingContext` bag holding every dependency and request state.

## 8. When Multiple Intermediate Values Belong Together in One Execution

Sometimes a set of computed values flows through multiple steps:

~~~typescript
type QuoteBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  deliveryFeeVnd: number;
  totalVnd: number;
}>;

function buildQuoteBreakdown(
  subtotalVnd: number,
  discountVnd: number,
  deliveryFeeVnd: number
): QuoteBreakdown {
  return {
    subtotalVnd,
    discountVnd,
    deliveryFeeVnd,
    totalVnd: subtotalVnd - discountVnd + deliveryFeeVnd
  };
}
~~~

`QuoteBreakdown` can be **a useful business result** if callers need to display price components. In that case, it is not just stuffing fields into an object. However, if callers only need `totalVnd`, avoid inventing heavy structures just to shrink field counts on a service; a few simple locals suffice.

### 8.1. When to Use Extract Class / Method Object?

If a long algorithm has many steps sharing dozens of intermediate values, passing all of them through every helper can hurt readability. A **method object** instantiated **fresh for each operation** can be an option, with clear lifetime and access boundaries:

~~~typescript
class QuoteCalculation {
  constructor(private readonly input: QuoteInput) {}

  calculate(rate: number): number {
    const subtotalVnd = this.input.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    const discountedVnd = Math.round(
      subtotalVnd * (1 - rate)
    );
    return discountedVnd +
      (this.input.deliveryZone === "REMOTE" ? 50_000 : 0);
  }
}

// Fresh per invocation; do not store calculation on a singleton.
async function quoteWithCalculationObject(
  input: QuoteInput,
  rates: DiscountRatePort
): Promise<number> {
  const rate = await rates.rateFor(input.customerTier);
  return new QuoteCalculation(input).calculate(rate);
}
~~~

This object is created fresh per call, yet the example remains simple enough that a **pure function is likely better**. Use Method Object/Extract Class only when steps and internal invariants are complex enough to justify a separate object. Avoid curing Temporary Field by creating another singleton holding the exact same old fields.

### 8.2. Is a Scope Object Global Data in Disguise?

If `QuoteCalculation` is allocated separately yet stored in `GlobalQuoteContext.currentCalculation`, the shared-state bug returns. **Class names and patterns do not determine isolation**; inspect actual lifetimes, where references are kept, and whether callers can reuse them improperly.

## 9. When Must Fields Be Kept as Real State?

Do not replace every field holding `null` or used only in certain phases with locals. Some fields represent **state persisting across independent actions**.

### 9.1. Domain State: Invoice Issue Date

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

class Invoice {
  private status: InvoiceStatus = "DRAFT";
  private issuedAt: Date | null = null;

  issue(at: Date): void {
    if (this.status !== "DRAFT") {
      throw new Error("Invoice was already issued");
    }
    if (!Number.isFinite(at.getTime())) {
      throw new Error("Invalid issue time");
    }
    this.status = "ISSUED";
    this.issuedAt = new Date(at.getTime());
  }

  getIssuedAt(): Date | null {
    return this.issuedAt === null
      ? null
      : new Date(this.issuedAt.getTime());
  }
}
~~~

`issuedAt` holds a value only after `issue()`, yet it is a **long-lived event of the domain entity**, not a temporary variable. Moving `issuedAt` to a local inside `issue()` would prevent subsequent calls from reading when it was issued. Inspect invariants and mutation rights rather than deleting fields based on infrequent assignment.

### 9.2. Multi-Call Workflow: Upload Session

A multi-chunk upload process may go through `startUpload()`, `appendChunk()`, and `finishUpload()` across separate requests. Received byte counts or upload IDs may need persistence **per session or transaction**. A local variable inside `startUpload()` cannot survive as valid shared state for the next request. A state object keyed by upload ID, persistence, or a clearly scoped session mechanism is required.

**Checkpoints:** how long must state live, must it survive restarts, do multiple workers access it, and how is concurrency managed? Where persistence is required, merely moving fields to locals **breaks functionality**.

### 9.3. Caches and Memoization

~~~typescript
class ConfigCatalog {
  private cachedConfig: Readonly<PriceConfig> | null = null;

  async load(): Promise<Readonly<PriceConfig>> {
    if (this.cachedConfig !== null) {
      return this.cachedConfig;
    }
    this.cachedConfig = await fetchPriceConfig();
    return this.cachedConfig;
  }
}
~~~

The `PriceConfig` type and `fetchPriceConfig()` function in the example are hypothetical dependencies. The `cachedConfig` field has an **intent to persist across calls**: reusing the result. Do not convert it to a local without evaluating reload costs.

Still, caches require contracts for **keys, tenant/version scoping, TTL, invalidation, error handling, and concurrency**. If prices depend on tenant while the cache does not separate tenants, that may be a Global Data bug; keeping or dropping a cache is an independent decision from a field "only sometimes having a value".

### 9.4. UI State and Component Lifecycles

A `draftFormValue` field in UI code may intentionally persist across renders or events. An event handler's local cannot replace that state. Conversely, a variable `const formattedLabel = format(value)` computed solely for a single render can live as a local or pure selector. Determine the **render lifecycle and where data must reside**.

## 10. When Refactoring Can Alter Behavior

Converting `this.temp` to a local is usually syntactically simple, yet several contract-changing cases require caution.

| Risk | Before Refactor | Must Verify When Converting to Local |
| --- | --- | --- |
| **Read after method ends** | Caller calls `service.getLastResult()` | Is that valid public API? If yes, design another return path or snapshot |
| **Multiple methods at different times** | `prepare()` and `finish()` share state | Can it merge into one operation or does it need real workflow state? |
| **Exceptions/early returns** | Field retains old or partially updated values | Was old error behavior a contract or a bug? Do not silently shift semantics |
| **Side-effect order** | Assign field first then do I/O | Do not change invocation counts or I/O order when extracting |
| **Lazy computation** | Field computed only in a branch that needs it | Could a local accidentally evaluate eagerly on all branches? |
| **Recomputation cost** | Field memoized across calls | Will locals trigger repeated DB loads or heavy algorithms? |
| **Serialization/persistence** | ORM or JSON serializer reads property | Does deleting the field alter external schemas/contracts? |
| **Mutable aliasing** | Field and caller share one object | Does the local still share that reference? |
| **Instance/DI lifecycle** | Per-request instance vs singleton | Do interleaved calls actually share the instance? |
| **Reentrancy** | Callback inside method calls back into service | Are locals needed against overwrites, and are dependencies safe? |

**Proper assessment requires understanding both intended and existing behavior.** Broken behavior caused by stale fields should be recorded as a bug with evidence; do not treat fixing it as a refactoring preserving every buggy output of the old version.

### 10.1. Avoid Changing Formulas While Changing Variable Scope

In the quote example, move only the assignments:

~~~typescript
// Keep original expression while shifting scope.
const discountedSubtotalVnd = Math.round(
  subtotalVnd * (1 - discountRate)
);
~~~

If the same PR switches to per-line rounding, reorders fees, and alters rate sources, test failures will be hard to attribute. Separate **state-scope refactoring** from **pricing-policy changes** whenever possible.

### 10.2. Async Does Not Mean Every Field Must Be Local

`await` is merely a potential interleaving point, not automatic proof that a temporary field is wrong. Examine which methods read/write the same field, whether the instance can be used concurrently, and whether data belongs to one invocation. A per-request service may not suffer cross-request interference, yet still need protection against callbacks or repeated calls on the same instance.

### 10.3. Local Variables Do Not Guarantee Immutable Results

~~~typescript
const workingLines = input.lines;
// If input.lines is a mutable array, the reference can still be mutated.
~~~

Two calls can receive the same `lines` object and one caller mutates it. Converting a field to a local **does not clone arrays**. If business rules require a fixed snapshot, choose an appropriate copy/immutable data mechanism, checking nested values and data ownership at boundaries.

## 11. Method for Investigating Fields in a Codebase

To decide whether to replace a temporary field with a local, build a **write – read – lifecycle** table. You can review source code, call sites, DI scopes, and PR history without writing refactoring code immediately.

### 11.1. Seven Diagnostic Steps

1. **Identify the field:** name, type, initial value, visibility, owning class.
2. **List write sites:** constructors, setters, calculation methods, callbacks, parsers, ORMs, events.
3. **List read sites:** which methods, which branches, before/after `await`, any public getters.
4. **Determine true lifetime:** one block, one invocation, multiple methods in a use case, one request, one workflow, or a long-lived entity.
5. **Check error paths:** exceptions, early returns, retries, cancellations, reentrancy, parallel tests.
6. **Verify external contracts:** JSON serialization, ORM, public API, plugins, legitimate logging/metrics.
7. **Select a small transformation and test:** local, value-returning function, explicit parameters, per-operation context, or keep the field with justification.

### 11.2. Short Evidence Template

~~~text
Field: QuoteService.subtotalVnd
Init: 0 in constructor
Write: each quote(input) before await rateFor()
Read: quote(input) after await
Callers: web/mobile requests sharing service instance

Meaning:
- Subtotal of exactly one quote calculation
- No valid API reads subtotal after quote()

Risk:
- A computes subtotal 200000 then awaits rate;
  B writes subtotal 100000; A resumes using B's subtotal

Verification:
- Deferred test fixing A-start / B-finish / A-resume
- Test prices and rateFor() call order

Refactor plan:
- const subtotalVnd inside quote()
- Do not change formula, fees, or dependency calls
- Test same instance with two interleaved requests
~~~

This template yields **causal reasoning**, rather than merely saying "field is named temp so delete it".

### 11.3. Metrics Useful Only for Finding Candidates

| Metric / Signal | Useful For What? | Limitation |
| --- | --- | --- |
| How many methods read/write the field | Finding fields belonging to one operation | One method can still maintain long-lived state |
| Number of field resets in code | Finding reused intermediate variables | Resets can belong to a valid state machine |
| Ratio of `null`/default values | Detecting state valid only on one branch | Optional domain state can be valid |
| Number of `await` points between write and read | Prioritizing invocation-race inspection | Stale data can occur even without async |
| Service fan-in / callers | Estimating blast radius | Stateless singleton with many callers can be safe |
| Order-dependent or instance-resetting tests | Detecting state bleed | Test fixtures can also be poorly designed |
| Code churn around the field | Changes repeatedly forcing state updates | High churn alone does not prove a smell |
| Public uses / serialization of the field | Estimating removal cost | Internal search can miss external consumers |

There is no threshold like "used in one method means automatically convert to local". Inspect **actual semantics and contracts**.

## 12. Combining with Extract Function and Other Refactorings

Moving a field to a local is a **lifetime-scope change**, yet doing so safely sometimes requires adjusting how methods are split:

| Situation | Technique to Consider | Why? |
| --- | --- | --- |
| Field used only in one method | **Replace Field with Local Variable** | Narrow scope and remove instance state |
| Method A assigns field, B reads it immediately in one operation | **Extract Function**, return data, pass explicit parameters | Do not use fields as hidden channels |
| Multiple locals together describe one business result | Appropriate **Introduce Parameter Object / Value Object** | Create a meaningful concept, not just hide arguments |
| Complex algorithm needs multiple steps sharing internal state | Per-operation **Replace Method with Method Object / Extract Class** | Isolates calculation per invocation |
| Field actually belongs to another domain entity | **Move Method/Field** after verifying ownership | Place data/behavior near invariants |
| Field is a valid cache with wrong scope | Separate cache by tenant/key or change lifecycle | Keep cache benefits without cross-data leaks |
| Field must survive across multiple requests | Workflow state/repository with ID and lifecycle | Locals cannot replace persistence |
| Field is an unneeded derived result | **Replace Field with Query** when computation is safe | Avoid syncing duplicates, weighing recomputation cost |

### 12.1. Replace Field with Query Is Not the Default

If `totalVnd` can always be computed from immutable `subtotalVnd`, `discountVnd`, and `deliveryFeeVnd`, computing it on demand can avoid storing redundant totals. Yet if the value was **locked at a point in time**, policies change, or computation involves I/O/heavy cost, recomputing can alter outcomes and lose reproducibility. Determine **snapshot semantics** before dropping a field.

### 12.2. Splitting Methods While Preserving Side-Effect Order

A long method performing `reserve → save → notify` might hold intermediate variables. If extracting price calculation into pure functions and passing data via parameters, preserve transaction, error, and ordering constraints. Do not let clients call `notify` before `save` just to drop `this.currentOrderId`.

### 12.3. Do Not Push State to Module Variables

~~~typescript
// Wrong refactor: temporary field turned into temporary global.
let workingSubtotalVnd = 0;

function calculateQuote(lines: readonly OrderLine[]) {
  workingSubtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  return workingSubtotalVnd;
}
~~~

This merely moves state from a class to **Global Data**, usually widening visibility and making control harder. The right variable is local to the calculation, not a global under a different name.

## 13. Relationships with Other Code Smells in the Module

| Code Smell | How It Relates to Temporary Field | Question to Verify |
| --- | --- | --- |
| **Long Method** | Long function promotes variables to fields to split steps, though values belong to one invocation | Can steps extract into value-returning functions preserving order? |
| **Large Class** | Class holds many `currentX` fields from unrelated operations | Are there multiple reasons to change and independent field groups? |
| **Duplicate Code** | Multiple flows repeat `temp = 0` resets and compute the same rule | Is one policy duplicated or do values match coincidentally? |
| **Feature Envy** | Method accesses many temporary fields of another object to calculate | Should behavior live on the data owner or a separate policy? |
| **Shotgun Surgery** | Changing a calculation step forces editing `prepare`, `compute`, `render` due to implicit state | Does change history show edits forced across multiple places? |
| **Global Data** | Temporary field sits inside a singleton shared across requests | Is there cross-call interference during interleaving? |
| **Data Class** | Object only holds fields assigned sequentially by callers | Is the field domain state or intermediate operation data? |
| **Long Parameter List** | Converting fields to parameters lengthens signatures | Is there a real business data group suitable for a small context? |

These smells can co-occur, yet each needs **its own evidence**. A service with three temporary fields is not automatically a Large Class; a large class with many valid long-lived fields does not automatically have Temporary Fields. Likewise, fixing one temporary field does not mean the system's entire concurrency story is handled.

## 14. Common Mistakes When Replacing Fields with Locals

### Mistake A — Treating `null` as Proof Removal Is Needed

An unissued invoice's issue date can be `null` per domain invariants. It does not become a temporary field simply because it is not always assigned.

### Mistake B — Using Locals When Data Must Span Multiple Calls

`UploadSession.receivedBytes` can be used across independent requests. A local inside `startUpload()` will not preserve progress; workflow state with clear identity and lifecycle is needed.

### Mistake C — Moving Field to Local While Helpers Still Read `this.temp`

Refactoring must cover **every read/write path**. If method B still reads the field, other calls can still see stale values; update helper APIs to accept inputs or return outputs within operation scope.

### Mistake D — Replacing Fields with Global Variables

Moving `this.temp` to a module `let temp` usually worsens the issue. Scope must narrow down to an invocation or properly scoped operation object, not widen.

### Mistake E — Using a Giant Context Object

`AllContext` holding tenant, database, rate policy, currentCart, locale, user, cache, and every dependency can just be **a global passed under another name**. Create a context only when values share **meaning and lifetime**, exposing only what methods need.

### Mistake F — Assuming `const` Is Enough

`const obj = sharedObj` does not copy the object; nested arrays/maps remain mutable. If multiple calls share a reference, clearer ownership/snapshot modeling is needed.

### Mistake G — Rewriting Formulas While Cleaning Up Fields

Changing rounding, fee addition order, numeric types, or discount conditions is a business change. Keep existing expressions during scope changes and test boundary values before optimizing separately.

### Mistake H — Deleting a Field Because Only One Usage Appears in the Repo

A field might be hydrated by an ORM, read by serializers, plugins, or external clients via public APIs. Verify contracts and dynamic access before removing.

### Mistake I — Relying on Single-Call Tests

A single-invocation test does not catch cross-call interference. Write repeated tests, reordered tests, and for async code, controlled interleaving schedules.

## 15. Diagnostic Practice: Temporary Field or Valid State?

For each scenario, answer: **which lifecycle does the field belong to, who reads/writes it, can it become local, and what tests are needed?**

### Scenario A — Intermediate Value in One Method

`TaxCalculator` has `private taxableAmount = 0`. Method `calculate(order)` assigns the field from a sum, uses it two lines later, and returns tax. No other method reads the field.

**Hint:** Clear **Temporary Field** candidate. Convert to `const taxableAmount` inside `calculate()`, preserve formula and rounding, test typical and boundary orders. No new class needed.

### Scenario B — Value Across `await` on a Singleton

Singleton `QuoteService` sets `this.subtotalVnd`, waits on `await rates.rateFor()`, then computes total from the field. Another request can call the same service while waiting.

**Hint:** Intermediate field has broader scope than the operation; cross-request risk is clear. Use a local in `quote()`, write a deferred test where A waits, B completes, and A resumes. If rates or inputs still hold mutable shared state, investigate further.

### Scenario C — Multi-Request Upload Progress

`UploadSession` keeps `receivedChunks` and `lastUpdatedAt`, read and written across multiple requests for the same upload ID.

**Hint:** This can be **valid workflow state**. Do not replace with a single-call local. Define persistence, idempotency, concurrency, and partitioning by upload ID.

### Scenario D — Cache Field Only Sometimes Holding a Value

`PriceCatalog` keeps `cachedRates` for reuse across requests, with TTL and tenant/version keys, already tested for isolation.

**Hint:** Valid cache-lifecycle reason to keep the field. Insufficient evidence of Temporary Field. Evaluate invalidation, memory bounds, and key correctness; do not drop just because it starts `null`.

### Scenario E — Two Methods Passing Data Through a Field

`InvoicePrinter.print()` calls `calculateTotal()` then `render()`, where `calculateTotal()` assigns `this.currentTotalVnd`, and `render()` reads that field. Nothing reads it after `print()`.

**Hint:** Have `calculateTotalVnd` return the value, hold it locally in `print()`, and pass it to `render()`. Test output, empty lines, and fractional or formatting cases per contract.

### Scenario F — Unsubmitted UI Form

A component keeps `draftEmail` across multiple keystrokes and renders, sending only when Submit is pressed.

**Hint:** This is **UI state outliving a single callback**, not a temporary variable of one event. Cannot be replaced with a local in `onChange`. Follow framework state lifecycles and sensitive-data constraints.

### Scenario G — Local Variable Sharing an Array

Two `quote()` calls receive the same `lines` array, and a collaborator sorts `lines` in place. The service no longer has temporary fields.

**Hint:** Field refactoring eliminated **one source** of cross-interference, yet shared references still cause bugs. Ownership, immutable inputs, or intentional copies plus mutation-detecting tests are needed; do not assume every local provides deep isolation.

### Scenario H — Snapshot of an Issued Invoice

`Order` retains `quotedTotalVnd` after checkout for later reconciliation, even though recalculating under new tariffs would differ.

**Hint:** This is a **business snapshot with long-term value**, not a temporary field. Replacing it with a query against current tariffs can corrupt transaction history. Guard with a test replaying the order after policy changes.

### Scenario I — Expensive Recomputed Value

`RecommendationService` keeps the output of a resource-heavy model computation to reuse for calls with the same version, yet lacks clear cache keys or invalidation.

**Hint:** Cannot prescribe "drop field, use local" yet. Verify whether it is an intentional cache and establish a proper contract for versions, user/tenant, TTL, and concurrency. A proper cache rather than a lone field may be needed; switching to local could spike costs.

## 16. Executing Refactoring Safely in a Project

A reviewable, rollback-safe process:

1. **Inspect call graph and instance scope.** Is the class per-request, singleton, or created fresh each time? Which readers access the field?
2. **Record the contract.** Formulas, inputs/outputs, exceptions, I/O sequences, public APIs, and persisted data.
3. **Determine field meaning.** Does it belong to an invocation, domain entity, workflow, cache, or transaction?
4. **Write protective tests.** Main cases, boundaries, multiple calls on the same instance, and interleaving if `await` exists.
5. **Convert simple fields first.** Replace `this.subtotalVnd = ...` with `const subtotalVnd = ...`, updating read sites inside the method.
6. **When a field links methods, change the data flow.** Have helpers return data or take parameters, keeping a local in the orchestrating method.
7. **If state must outlive an invocation, design explicit scope.** Operation context, domain entity, workflow repository, or contracted cache; do not force locals.
8. **Audit public/dynamic usages.** ORMs, serializers, reflection, plugins, and external consumers if present.
9. **Run relevant tests/typechecks/integrations** and inspect the diff to ensure no formula or I/O order changed.
10. **Evaluate real benefits.** Fewer implicit state read/write paths, no order-dependent tests, and callers no longer interfere with one another.

Do not measure success solely by "deleted three fields". If refactoring causes prices to recompute repeatedly, leaks technical dependencies, or turns the receiving class into a **Large Class**, revisit the design.

### 16.1. Concrete Completion Criteria for the Quote Example

~~~text
Behavior:
- STANDARD/LOCAL: 200000 VND for subtotal 200000
- GOLD/LOCAL: 180000 VND
- GOLD/REMOTE: 230000 VND
- STANDARD/REMOTE: 250000 VND

Scope:
- No more subtotalVnd/discountedSubtotalVnd/deliveryFeeVnd
  as mutable fields on QuoteService
- Each invocation holds its own intermediate values

Concurrency:
- Test A awaits rateFor("GOLD")
- Test B completes rateFor("STANDARD") on the same service
- A resumes and still yields 230000 VND, without reading B's subtotal

Compatibility:
- quote(input) still returns Promise<number>
- rateFor() is still called exactly once per invocation
- No changes to fee policy or discount rounding
~~~

## 17. End-of-Lesson Checklist

- [ ] Does this field represent **persistent state** or merely an **intermediate value of one run**?
- [ ] Have I listed **every write and read site**, including getters, callbacks, ORMs, and serializers?
- [ ] Does anything need to read the field **after the invocation finishes**?
- [ ] If `await` exists, can the same instance receive two interleaved calls?
- [ ] Does the local variable truly isolate the value, or still hold a reference to a shared mutable object?
- [ ] If multiple helpers need results, can **return values/explicit parameters** replace fields?
- [ ] If multiple locals form a business concept, is a small properly scoped context/value object needed?
- [ ] Did I accidentally delete a cache, workflow state, domain snapshot, or data meant to span multiple calls?
- [ ] Did changing scope preserve formulas, rounding, exceptions, and side-effect ordering?
- [ ] Are there tests for multiple calls on the same instance and deterministic interleaving if concurrency risk exists?
- [ ] Are APIs, serialization, persistence, and public getters affected?
- [ ] Does simplifying genuinely reduce **implicit state and maintenance cost**, instead of pushing it into a global or another large class?

**Remember:** Temporary Field signals that **data lifetime is wider than usage needs**. When a value serves only one calculation, moving it to an **invocation-local variable** reduces hidden state, simplifies code reading, and prevents cross-call interference on shared objects. Yet not every field that only sometimes has a value is a smell: **caches, workflows, and domain states** may need to live across calls. Verify ownership, scope, read/write timing, and existing contracts; refactor toward the true cause, protect with tests, and keep state only where it genuinely belongs.

# Aligning Terminology and Signatures When Usage Semantics Are Compatible

Within the same system, one module calls a customer lookup **loadCustomer(id)**, another uses **getByCustomerId(id)**, and a third uses **findById(id)**. One place returns **null** when not found; another throws an error. A developer tries to "standardize the interface" by renaming all of them to **getCustomer(id)**. Yet if you align names without checking **meaning, inputs, outputs, errors, and side effects**, the new API may look consistent on the surface while breaking contracts underneath.

**Inconsistent Interfaces** becomes a code smell when operations that are **genuinely semantically equivalent** force callers to remember different names, parameter types, orders, units, or usage rules for no good reason. This raises cognitive load, scatters ad-hoc adapters, and causes changes to ripple across modules. Conversely, two inherently different operations **must not be forced into the same name or signature** just for visual uniformity.

This lesson belongs to the **Inconsistent Interfaces** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is to learn to recognize code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them with context, tests, and metrics, and choose fitting refactorings rather than mechanical edits. This lesson focuses on **unifying terminology and signatures only after usage semantics are verified to be compatible**, while protecting existing callers of legacy APIs.

## 1. What Is an Inconsistent Interface?

An API is the **usage interface** seen by consumers: method names, parameters, return types, how missing data is represented, exceptions, state, async behavior, and pre/postconditions. In this lesson, interface **does not refer only to the TypeScript/Java `interface` keyword**.

Suppose two development teams wrote two functions:

~~~ts
lookupCustomer(customerId: string): Customer | null
getByCustomerId(id: string): Customer | null
~~~

If both look up the **customer identifier key**, return a customer object or **null**, validate inputs identically, enforce the same permissions, and have no differing side effects, they are candidates for **one unified concept**. However, if **lookupCustomer** calls an external API and may wait synchronously while **getByCustomerId** only reads an immutable cache, matching parameter types alone do not prove the two operations share a contract.

### Common Symptoms

- The same behavior is given multiple names: **load/find/get/lookup/fetch** with no convention and no real difference.
- The same parameter group appears in swapped orders across APIs: **(amountVnd, ratePercent)** vs. **(ratePercent, amountVnd)**.
- Some places pass **CustomerId**, while others pass **string** without expressing units or value domains, forcing callers to convert manually.
- For the same rule, one API takes three positional arguments while another takes an options object with different defaults.
- Two services with the same responsibility differ in that one returns **null**, while the other returns **undefined** or throws without a documented reason.
- A call named **save** sometimes inserts, sometimes updates only, and sometimes upserts, leaving callers uncertain about side effects.
- Adapters and controllers repeatedly "translate" between semantically identical APIs.
- Changing one business concept requires updating multiple similar wrappers or conversions.

**Not every difference is a code smell.** A system may intentionally support both **find** (returns null when absent) and **require** (throws when absent) because callers have different needs. In that case, using two distinct names **increases clarity** rather than representing inconsistency to erase.

## 2. "Compatible" Means More Than Matching Data Types

Two methods with identical TypeScript signatures can still have different contracts:

~~~ts
// Both accept string and return number.
function priceInVnd(productId: string): number;
function weightInGrams(productId: string): number;
~~~

They cannot be substituted for one another merely because both return **number**. Similarly, two functions returning **Customer | null** do not necessarily look up the same key, permission scope, or data freshness.

One way to verify compatibility is describing the observable contract:

| Aspect | Required Question |
| --- | --- |
| **Business intent** | Are callers asking for the exact same thing, or merely operating on the same data type? |
| **Inputs** | Do they share ID kind, units, value domain, default parameters, order, and validation? |
| **Outputs** | Do they share data type, meaning of **null/undefined**, ordering, mutability, object identity, and format? |
| **Errors** | Do they share exception types, messages, check ordering, and not-found conditions? |
| **Side effects** | Do they write DB, cache, events, audits, retries, or mutate state? Are call counts and order identical? |
| **Sync/async** | Does one return immediately while the other returns a Promise/Future or stream? Do cancellation/timeouts differ? |
| **Data scope** | Do they share tenant, access permissions, consistency level, cache freshness, and source of truth? |
| **Lifecycle** | Is the collaborator per-request or singleton, and are results cached with shared references? |
| **Substitutability** | Can a consumer of A use B and still receive everything promised? |
| **Version compatibility** | Is this API published, used via plugins, reflection, config, or SDKs? |

**Substitutability under the contract** matters more than name similarity. If a caller must add extra **if** checks, **try/catch** blocks, unit conversions, or special cases to use the new API, the two interfaces are **not truly synonymous at that boundary**.

### Three Levels of Standardization

1. **Terminology alignment:** use the same vocabulary for the same concept—e.g., **customerId** always denotes the internal customer identifier; never call it **code** if `code` means something else.
2. **Shape alignment:** structure and order parameters, result types, method names, units, and request/response shapes predictably.
3. **Behavioral alignment:** all implementations obey the same preconditions, postconditions, errors, side effects, and timing contracts.

Do not stop at levels 1–2 and conclude implementations are interchangeable. An interface with matching method names yet differing behavior can be riskier than keeping two accurately named separate APIs.

## 3. Map Terminology Before Renaming

A single word can carry different meanings across bounded contexts. For example:

| Term | Possible Meanings | Diagnostic Rule |
| --- | --- | --- |
| **customerId** | Internal customer primary key | Check whether it matches `customerCode`/phone/email |
| **customerCode** | Code assigned by sales or partners | Never rename to ID if mutable or non-unique |
| **load** | Fetches data with I/O or lazy loading | Never equate with an in-memory lookup |
| **find** | Lookup where absence can be normal | Naming convention does not replace the real contract |
| **get** | Retrieve data; some codebases assume it must exist | Never assume `get` always throws by default |
| **require** | Requires existence; missing is an error | Use only if throwing behavior is defined |
| **save** | Persist data | Must distinguish create/update/upsert/idempotent |
| **price/amount** | Could be pre-tax, post-tax, or discounted | Clarify currency, gross/net, and calculation point |
| **rate** | Percent `10` vs. ratio `0.1` | TypeScript `number` will not catch unit mismatches |
| **delete** | Physical deletion vs. hiding a record | Not synonymous with deactivate/archive |

Before picking a shared name, ask **who owns the vocabulary**: the domain team, published API contracts, integration specs, or internal data standards? If different contexts use different terms because meanings differ, keep distinct names and translate via an adapter at conversion boundaries when needed.

### Naming Rules Must Describe Reality

Changing **getCustomer** to **findCustomerById** can clarify not-found behavior, yet the new name itself **does not create** those semantics. Verify that the method actually looks up by **ID** and **can return null**, without inventing assumptions from the name.

## 4. When Should Interfaces Not Be Unified?

| API Pair | Why Are They Incompatible? | Better Choice |
| --- | --- | --- |
| **findById(id): Customer \| null** vs. **requireById(id): Customer** | One tolerates absence; the other throws | Keep both methods with names reflecting the difference; they may share an internal lookup |
| **deleteOrder(id)** vs. **archiveOrder(id)** | Deleting data vs. changing archival status differ | Do not rename them to look alike |
| **getCurrentPrice(id)** vs. **getHistoricalPrice(id, at)** | Different data timestamps | Make time explicit; do not drop parameters |
| **readCached(id)** vs. **fetchFresh(id)** | Different data freshness and I/O | Keep consistency/timeout contracts separate |
| **createPayment(input)** vs. **ensurePaymentExists(input)** | May differ in idempotency | Verify side effects and deduplication rules |
| **amountInVnd** vs. **amountInUsd** | Different currency units | Use currency-explicit names/types; convert at boundary |
| **listCustomers()** vs. **searchCustomers(criteria)** | Full list vs. filtering/sorting/pagination | Do not force the same method when semantics differ |
| **getForAdmin(id)** vs. **getForUser(id)** | Different data visibility permissions | Preserve authorization scope; do not merge just to reduce method count |

Keeping two names for **two distinct contracts** is principled consistency, not a failure of refactoring. The goal is for callers to predict which method meets their requirements.

## 5. Primary Example: Two Redundant Customer-Lookup APIs

Suppose an application has two long-lived services: **WebCustomerService** exposes **loadCustomer(customerId)** and **BatchCustomerService** exposes **getByCustomerId(id)**. Both receive the same **ReadonlyMap** in their constructor and only perform a lookup by internal key. After inspecting callers, the team verifies that these are **the same operation**, not a network load versus a cache lookup.

### 5.1. Verified Contract in the Example

1. **Customer.id** and parameters **customerId/id** are all **internal key strings**, not emails, phone numbers, or partner codes.
2. Both constructors receive an existing **ReadonlyMap<string, Customer>**. The map is the stable data source during each call; there is no I/O or hidden hook in the example.
3. For **customerId === ""**, both methods throw **RangeError("EMPTY_CUSTOMER_ID")** **before** calling **Map.get**.
4. For non-empty strings, execute **index.get(customerId)** **exactly once**. If missing, return **null**; if present, return **the exact Customer object** from the map without copying.
5. Never automatically **trim**, uppercase, transcode, or strip spaces. `"   "` is a valid key under this illustrative contract even if absent from the index.
6. If the caller updates the map between calls, the service uses **the same map reference** and observes the new data on subsequent calls.
7. Both methods are **synchronous**, write no state, emit no events, do not retry, and do not mutate the map.
8. Legacy classes, constructors, and methods are **public APIs**; existing consumers must continue working without signature changes.
9. **Customer** fields are typed read-only; no valid caller depends on private service property names via reflection.

The data and class names are **hypothetical examples**, not representative of a real project. What matters is that both APIs were confirmed to share **inputs, outputs, errors, object identity, access count, and lifecycle**. If real differences existed, they must not be merged merely because the code looks similar.

### 5.2. Before: Two Differently Named Interfaces Duplicating Validation

~~~ts
// customer.ts — before version
export type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

export class WebCustomerService {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  loadCustomer(customerId: string): Customer | null {
    if (customerId.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(customerId) ?? null;
  }
}

export class BatchCustomerService {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  getByCustomerId(id: string): Customer | null {
    if (id.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(id) ?? null;
  }
}
~~~

The two service implementations share **the same responsibility** and **the same reason to change**: validating the key and looking up the customer. If the contract later changes to allow another ID format, the two places could drift out of sync. This is a reasonable candidate for centralizing behavior.

However, **renaming both old methods to findById immediately** would break consumers calling **loadCustomer** or **getByCustomerId**. Therefore, distinguish **the canonical interface for new code** from **compatibility interfaces for legacy code**.

### 5.3. After: One Canonical Name, Two Adapters Preserving Legacy APIs

The after version is **a complete module replacing the before version**:

~~~ts
// customer.ts — after version
export type Customer = Readonly<{
  id: string;
  displayName: string;
}>;

/**
 * Canonical interface for looking up by customerId:
 *  - empty string: RangeError("EMPTY_CUSTOMER_ID")
 *  - key absent: null
 *  - key present: exact Customer object in index
 */
export class IndexedCustomerDirectory {
  constructor(
    private readonly index: ReadonlyMap<string, Customer>
  ) {}

  findById(customerId: string): Customer | null {
    if (customerId.length === 0) {
      throw new RangeError("EMPTY_CUSTOMER_ID");
    }
    return this.index.get(customerId) ?? null;
  }
}

export class WebCustomerService {
  private readonly directory: IndexedCustomerDirectory;

  constructor(index: ReadonlyMap<string, Customer>) {
    this.directory = new IndexedCustomerDirectory(index);
  }

  // Keep name and signature for existing web consumers.
  loadCustomer(customerId: string): Customer | null {
    return this.directory.findById(customerId);
  }
}

export class BatchCustomerService {
  private readonly directory: IndexedCustomerDirectory;

  constructor(index: ReadonlyMap<string, Customer>) {
    this.directory = new IndexedCustomerDirectory(index);
  }

  // Keep name and signature for existing batch consumers.
  getByCustomerId(id: string): Customer | null {
    return this.directory.findById(id);
  }
}
~~~

**What is unified:** one place owns the lookup rule and one name **findById(customerId)** serves new callers needing this operation. The two legacy wrappers no longer duplicate validation; bugs or future behavior changes have a single enforcement point.

**What is preserved at the boundary:** names and signatures of both legacy classes, constructors accepting the map, `Customer | null` return value, `EMPTY_CUSTOMER_ID` exception, unmodified whitespace strings, `Map.get` call count, and object identity. The wrapper does not snapshot the map; it preserves the same source reference through **IndexedCustomerDirectory**.

**Limitation:** **IndexedCustomerDirectory** is one organizational choice, not a requirement that every project create an extra class. For a small module with no standalone need for a directory, a **shared private function** accepting the map and `customerId` can be simpler. Choose the fewest-layers form matching the scope; avoid **Premature Generalization**.

### 5.4. Compatibility Diagram

~~~text
Legacy web caller               Legacy batch caller
     |                              |
     v                              v
loadCustomer(id)                getByCustomerId(id)
     |                              |
     +--------------+---------------+
                    |
                    v
          IndexedCustomerDirectory
                 findById(id)
                    |
                    v
            ReadonlyMap.get(id)

New callers can accept IndexedCustomerDirectory directly
or a small structural type requiring only findById(id).
~~~

You do not need to update every caller immediately to gain **less duplication and unified behavior**. To complete API standardization, the team can gradually move new callers to the canonical name, track remaining wrapper usage, and retire wrappers **only when contracts and versioning allow**.

## 6. Tests Proving Two Interfaces Are Semantically Equivalent

The following **Vitest** suite can run against **both the before and after versions** because it uses the existing public classes and methods. The tests do not assume **IndexedCustomerDirectory** exists in the before version.

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  BatchCustomerService,
  WebCustomerService,
  type Customer,
} from "./customer";

describe("customer lookup compatibility", () => {
  it("both APIs preserve the same result and object identity", () => {
    const alice: Customer = Object.freeze({
      id: "CUS-1",
      displayName: "An",
    });
    const index = new Map<string, Customer>([
      ["CUS-1", alice],
    ]);
    const web = new WebCustomerService(index);
    const batch = new BatchCustomerService(index);

    expect(web.loadCustomer("CUS-1")).toBe(alice);
    expect(batch.getByCustomerId("CUS-1")).toBe(alice);
  });

  it("returns null when key is missing instead of throwing", () => {
    const index = new Map<string, Customer>();

    expect(new WebCustomerService(index).loadCustomer("CUS-9"))
      .toBeNull();
    expect(new BatchCustomerService(index).getByCustomerId("CUS-9"))
      .toBeNull();
  });

  it("preserves RangeError when ID is an empty string", () => {
    const index = new Map<string, Customer>();
    const getSpy = vi.spyOn(index, "get");

    expect(() => new WebCustomerService(index).loadCustomer(""))
      .toThrow(new RangeError("EMPTY_CUSTOMER_ID"));
    expect(() => new BatchCustomerService(index).getByCustomerId(""))
      .toThrow(new RangeError("EMPTY_CUSTOMER_ID"));
    expect(getSpy).not.toHaveBeenCalled();
  });

  it("does not trim keys and performs exactly one lookup", () => {
    const alice: Customer = {
      id: "CUS-1",
      displayName: "An",
    };
    const index = new Map<string, Customer>([
      ["CUS-1", alice],
    ]);
    const spy = vi.spyOn(index, "get");
    const web = new WebCustomerService(index);

    expect(web.loadCustomer(" CUS-1 ")).toBeNull();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith(" CUS-1 ");
  });

  it("keeps the same map reference when data changes between calls", () => {
    const index = new Map<string, Customer>();
    const web = new WebCustomerService(index);
    const batch = new BatchCustomerService(index);
    const bob: Customer = {
      id: "CUS-2",
      displayName: "Bình",
    };

    expect(web.loadCustomer("CUS-2")).toBeNull();
    index.set("CUS-2", bob);
    expect(web.loadCustomer("CUS-2")).toBe(bob);
    expect(batch.getByCustomerId("CUS-2")).toBe(bob);
  });
});
~~~

**These tests verify both results and observable contract details:** `null` on absence, error before lookup, no key trimming, object identity, and live map reference across calls. If tests checked only one happy-path result, a refactor that added **trim()** or snapshotted the map would pass while breaking callers.

**No tests were executed in the context of writing this lesson.** For published libraries, add compile/contract tests from real consumers, verifying import paths, declaration files, reflection/DI, and supported versions. When changing an I/O-bound API, test errors, retries, and side effects at the corresponding boundary.

### 6.1. Tests for the New Canonical Name

Once **IndexedCustomerDirectory** is introduced, a real codebase should add direct tests for **findById**:

~~~ts
import { IndexedCustomerDirectory } from "./customer";

const index = new Map<string, Customer>([
  ["CUS-1", { id: "CUS-1", displayName: "An" }],
]);
const directory = new IndexedCustomerDirectory(index);

expect(directory.findById("CUS-1")).toBe(index.get("CUS-1"));
expect(directory.findById("UNKNOWN")).toBeNull();
~~~

These assertions illustrate what to verify and should be placed inside an appropriate **it/test** block in a suite. Even when the new API's tests are green, legacy adapters must remain tested throughout their support window.

## 7. Parameter Order: When Two Numbers of the Same Type Mean Different Things

A subtle class of bugs occurs when two functions implement the same policy yet **swap the order of parameters of the same type**.

~~~ts
// Web: amount first, percentage second.
webNetPrice(amountVnd: number, discountPercent: number): number;

// Batch: percentage first, amount second.
batchNetPrice(discountPercent: number, amountVnd: number): number;
~~~

TypeScript sees both as **(number, number) => number**, so swapped calls still compile. If both values fall within valid ranges, the program returns a number that is **type-valid yet business-wrong**.

### 7.1. Illustrative Calculation Contract

- **amountVnd** is a non-negative safe integer. If invalid, throw **RangeError("INVALID_AMOUNT")**.
- **discountPercent** is a finite number from **0** to **100**. If invalid, throw **RangeError("INVALID_RATE")**.
- Validate amount first, rate second; if both are invalid, the amount error surfaces first.
- Result is **Math.round(amountVnd * (100 - discountPercent) / 100)**, in VND.
- Both functions are synchronous, do not mutate inputs, perform no I/O, and have no fallbacks.
- Legacy function names and signatures are public and remain unchanged in this refactoring step.

### 7.2. Before: Same Formula, Reversed Signatures

~~~ts
export function webNetPrice(
  amountVnd: number,
  discountPercent: number
): number {
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}

export function batchNetPrice(
  discountPercent: number,
  amountVnd: number
): number {
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}
~~~

If a caller writes **batchNetPrice(80, 20)** remembering **webNetPrice(80, 20)**'s order, both pass validation yet:

- **webNetPrice(80, 20) = 64**: 80 VND minus 20%.
- **batchNetPrice(80, 20) = 4**: 20 VND minus 80%.

This uses small numbers to expose a bug **TypeScript cannot catch**. With real monetary amounts, the issue can be harder to spot due to larger figures, sparse logs, or multiple rounding steps.

### 7.3. After: Named Parameter Object, Adapters Preserving Legacy Calls

~~~ts
export type DiscountQuote = Readonly<{
  amountVnd: number;
  discountPercent: number;
}>;

export function discountedAmountVnd(
  quote: DiscountQuote
): number {
  const { amountVnd, discountPercent } = quote;
  if (!Number.isSafeInteger(amountVnd) || amountVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(discountPercent) ||
      discountPercent < 0 ||
      discountPercent > 100) {
    throw new RangeError("INVALID_RATE");
  }
  return Math.round(
    amountVnd * (100 - discountPercent) / 100
  );
}

export function webNetPrice(
  amountVnd: number,
  discountPercent: number
): number {
  return discountedAmountVnd({
    amountVnd,
    discountPercent,
  });
}

export function batchNetPrice(
  discountPercent: number,
  amountVnd: number
): number {
  return discountedAmountVnd({
    amountVnd,
    discountPercent,
  });
}
~~~

The new canonical function expresses **each parameter's exact name**; new callers can write:

~~~ts
const result = discountedAmountVnd({
  amountVnd: 80,
  discountPercent: 20,
}); // 64
~~~

The two legacy adapters keep their **differing parameter orders** so existing callers do not break, while delegating to one internal contract. A later migration step can deprecate them and transition consumers gradually.

**Parameter Object is not always better.** For an internal function taking one parameter or two clearly distinct types, adding an object may add overhead. Here there is a specific reason: two numbers of the same type in swapped order created semantic confusion risk.

### 7.4. Tests Guarding Against Swapped Parameters and Altered Rounding

~~~ts
import { describe, expect, it } from "vitest";
import {
  webNetPrice,
  batchNetPrice,
  discountedAmountVnd,
} from "./discount";

describe("discount interface compatibility", () => {
  it("preserves both legacy signatures with their own parameter orders", () => {
    expect(webNetPrice(80, 20)).toBe(64);
    expect(batchNetPrice(20, 80)).toBe(64);
    expect(batchNetPrice(80, 20)).toBe(4);
  });

  it("canonical function uses explicit parameter names", () => {
    expect(discountedAmountVnd({
      amountVnd: 80,
      discountPercent: 20,
    })).toBe(64);
    expect(discountedAmountVnd({
      amountVnd: 0,
      discountPercent: 100,
    })).toBe(0);
  });

  it("preserves Math.round rounding at boundary cases", () => {
    expect(webNetPrice(5, 50)).toBe(3);
    expect(batchNetPrice(50, 5)).toBe(3);
  });

  it("preserves validation order and error types", () => {
    expect(() => webNetPrice(-1, 120))
      .toThrow(new RangeError("INVALID_AMOUNT"));
    expect(() => batchNetPrice(120, -1))
      .toThrow(new RangeError("INVALID_AMOUNT"));
    expect(() => discountedAmountVnd({
      amountVnd: 100,
      discountPercent: 101,
    })).toThrow(new RangeError("INVALID_RATE"));
  });
});
~~~

Replacing **Math.round** with **Math.floor** changes **5 VND minus 50%** from **3** to **2**. "Standardizing the interface" does not permit silently changing rounding or swapping pre-tax vs. post-tax bases. Tests must match specific business requirements and units.

## 8. Aligning Signatures Without Aligning Behavior Is a Trap

Consider two nearly identical interfaces:

~~~ts
interface OptionalLookup {
  findById(id: string): Customer | null;
}

interface RequiredLookup {
  findById(id: string): Customer;
}
~~~

If **RequiredLookup** throws **CUSTOMER_NOT_FOUND** when absent while **OptionalLookup** returns `null`, unifying both under **findById(id): Customer | null** forces callers to tolerate `null` where existence was previously guaranteed. Conversely, unifying under **Customer** drops the normal not-found case.

**Identical shape and name do not automatically guarantee substitutability.** Under the Liskov Substitution Principle (*LSP*), an implementation must not strengthen preconditions or weaken postconditions relied upon by consumers of the abstraction.

### Distinguishing Similar-Looking Contracts

| Aspect | Example Difference | What Not to Do During Refactoring |
| --- | --- | --- |
| Absence | **null**, **undefined**, empty array, exception | Switch to one fallback merely because it is easier to write |
| Synchronicity | **Customer** vs. **Promise<Customer>** | Change signature without updating callers/handling |
| Stream/pagination | **listAll** vs. **page(criteria, cursor)** | Return a single page as if it were the entire dataset |
| Permissions | Current tenant only vs. system-wide data | Drop the tenant parameter to simplify |
| Updates | **save** insert-only vs. upsert | Merge into one operation when idempotency differs |
| Units/format | Price in VND vs. USD cents | Treat both **number** values as the same unit |
| Timing | Current cache vs. snapshot at report issuance | Merely rename **getData** |
| Collections | Mutable array vs. `ReadonlyArray` snapshot | Quietly change identity and mutability |
| Errors | **RangeError** vs. domain error code | Change error names or swallow exceptions in adapters |

### Async Differences Are Not Syntactic Details

~~~ts
// Returns an existing value immediately:
findCachedCustomer(id: string): Customer | null

// May perform I/O and reject:
fetchCustomer(id: string): Promise<Customer | null>
~~~

An async method brings **Promise rejection, timeouts, cancellation, retries**, or different cache behavior. Do not treat them as the same signature simply because **await fetchCustomer(id)** also yields a **Customer | null**.

## 9. Unify Interfaces at the Right Boundary

A layered system often has different contracts per role:

~~~text
             HTTP / SDK / Batch consumer
                /             \
     Web adapter v1       Batch adapter v1
                \             /
                 v           v
               Canonical domain API
                        |
                        v
                  Repository/DB
~~~

You do not need to rename every endpoint, wire field, or package the moment internals pick a canonical name. It is usually more effective to:

1. **Establish one canonical name/type at an owned boundary**, e.g., **findById(customerId)** in the domain/application query API.
2. **Use adapters to translate names, order, and representation** at the web, batch, or integration boundary.
3. **Preserve legacy public APIs** for still-supported consumers.
4. **Gradually migrate new code to the canonical API**, eliminating rule duplication.
5. **Remove adapters only after verifying** support obligations have ended; never rely on "Find References: 0" in a single repository as absolute proof.

### 9.1. Do Not Create a God Interface

~~~ts
interface EverythingCustomerApi {
  findById(id: string): Customer | null;
  fetchFromNetwork(id: string): Promise<Customer | null>;
  save(customer: Customer): Promise<void>;
  deleteById(id: string): Promise<void>;
  exportCsv(): Promise<string>;
  // ... dozens of unrelated capabilities
}
~~~

Every method mentioning **Customer** does not belong in one interface. If a consumer only needs ID lookup, a small type:

~~~ts
type CustomerLookup = {
  findById(customerId: string): Customer | null;
};
~~~

may suffice. In TypeScript, small structural types accept objects with additional methods without forcing callers to depend on the entire API. Do not cure **Inconsistent Interfaces** with **Large Class** or **Premature Generalization**.

### 9.2. Do Not Create Circular Dependencies Through Adapters

A legacy adapter should call the canonical API in one direction. If the canonical API calls back into a specific adapter for validation, dependencies invert and form cycles. Place shared rules at **the rightful owner**, and intentional differences at the boundary.

## 10. What Risks Do Rename Method and Change Function Declaration Carry?

Techniques like **Rename Method**, **Change Function Declaration** (changing parameter lists), **Introduce Parameter Object**, **Extract Function**, **Extract Interface**, and **Adapter** can be combined, yet carry different risks.

| Technique | Suitable When | Risks to Control |
| --- | --- | --- |
| **Rename Method** | Two methods share meaning but differ arbitrarily in name; canonical name is agreed | Public API, dynamic invocation, reflection, config, serialization |
| **Change Function Declaration** | Parameter order or composition is unclear | Positional callers, default args, overloads, null/undefined |
| **Introduce Parameter Object** | Multiple same-type parameters are easy to swap or form a meaningful group | Pointless wrapper objects, altered defaults, mutability |
| **Extract Function** | Validation or calculation duplicates policy | Hidden semantic differences, side effects, evaluation order |
| **Extract Interface / consumer-specific type** | Callers need a small shared set of capabilities | Overly broad interface, implementations with mismatched contracts |
| **Adapter / Facade** | Must keep legacy API while standardizing internally | New indirection layer, translation bugs, version drift |
| **Move Method** | Behavior genuinely belongs to another owner | I/O, transactions, ownership, circular dependencies |
| **Keep as-is** | Names/signatures differ because contracts genuinely differ | Do not impose misleading canonical names |

**No technique is guaranteed safe simply because an IDE supports automated refactoring.** Tools can update static references while missing dynamic consumers, JavaScript callers, plugins, configuration files, or published packages.

## 11. Subtle Details That Cause Bugs After Changing Signatures

### 11.1. Optional Parameters and Default Values

~~~ts
function listOrders(limit = 20): string[] {
  // ...
  return [];
}
~~~

In JavaScript, **listOrders()** and **listOrders(undefined)** use the default **20**, whereas **listOrders(null as any)** does not apply the default. When changing the API to **listOrders({ limit }: Options)**, handle missing `options` and missing `limit` **per the exact contract**. Never assume `null`, `0`, and `undefined` mean the same thing.

### 11.2. Validation Order

If the old function validates **amount** before **discountPercent**, refactoring to an object parser might validate rate first or aggregate errors. When an input has two invalid fields, callers can receive a different exception. Changing validation order is acceptable if intentional, but do not call it pure behavior-preserving refactoring.

### 11.3. Numeric Types and Units

~~~ts
type MoneyInput = Readonly<{
  amountVnd: number;
  discountPercent: number;
}>;
~~~

Property names clarify intent, yet **do not** prevent runtime callers from passing USD or a rate of `0.2` instead of `20`. Where risk is high, consider Value Objects or opaque types with boundary validation. Still, do not wrap every **number** in a class if there are no invariants or risks to guard.

### 11.4. Errors and Return Conventions

Two APIs both returning **boolean**—where one means "operation succeeded" and the other means "entity exists"—cannot be merged. Likewise, **null** may mean "not found" or "not yet processed" depending on context. Document names and states before changing.

### 11.5. Object Identity and Snapshots

Suppose a function previously returned **the exact Customer object** from cache. If a new interface returns **{...customer}** to "normalize DTOs", value comparisons still match, yet callers using **===**, `WeakMap`, or observers will see a difference. A spread clone is also a shallow copy and does not guarantee immutability.

### 11.6. Runtime and Public Surface

Renaming **loadCustomer** to **findById** and removing the old method can break JavaScript callers, imports/exports, reflection, dependency injection containers, templates, or published schemas. Type-checking a single repository does not prove all external consumers have migrated.

## 12. Distinguishing Code Smells from Bounded Context Differences

When the same word **Account**, **Customer**, or **Order** appears across modules, never assume they share the same model and contract.

| Context | Example | Approach |
| --- | --- | --- |
| **Sales** | `Customer` is the purchasing entity | Use sales terminology |
| **Billing** | `Bill-to party` receives invoices | Do not equate with `Customer` if rules differ |
| **Payments** | `Payer` may be a third party | Never blindly rename to `CustomerId` |
| **Shipping** | `Recipient` receives the parcel | May differ from the buyer |

When concepts differ, an **Anti-Corruption Layer/Adapter** translates between models under explicit rules. Never invent a **UniversalParty** stuffed with dozens of flags and nullable fields just to make every API look alike.

Consistency must be evaluated **within a shared semantic boundary**, not by imposing one corporate-wide name regardless of context.

## 13. Investigating and Measuring Inconsistency

Search tools can help build a candidate list. Illustrative commands for a TypeScript codebase, **not executed outputs**:

~~~bash
rg -n "loadCustomer|lookupCustomer|getByCustomerId|findById" src
rg -n "discountPercent|amountVnd|netPrice|discountedAmount" src
rg -n "Promise<|ReadonlyMap<|Customer" src
rg -n "EMPTY_CUSTOMER_ID|INVALID_AMOUNT|INVALID_RATE" src
~~~

Searching literals and signatures only yields candidates; it cannot prove two methods share the same **ID**, permissions, caching, and errors. You must inspect contracts, callers, commit history, tests, and operational data.

### API Comparison Matrix

| API | Concept | Parameters | Result | Missing Data | Errors | Side Effects |
| --- | --- | --- | --- | --- | --- | --- |
| Web **loadCustomer** | Lookup by `customerId` | **(customerId)** | Customer | `null` | `EMPTY_CUSTOMER_ID` | None |
| Batch **getByCustomerId** | Lookup by `customerId` | **(id)** | Customer | `null` | `EMPTY_CUSTOMER_ID` | None |
| **requireCustomer** | Customer must exist | **(id)** | Customer | Throws `NOT_FOUND` | `EMPTY_ID`/`NOT_FOUND` | Possibly none |
| **fetchCustomerRemote** | Lookup from remote API | **(id)** | Promise | Possibly `null` | Network/timeout | I/O |

**The first two rows** have grounds to unify at a shared layer under the example contract. **The last two rows** must remain distinct or go through adapters with explicit error/timing policies.

### Useful Metrics

| Evidence or Metric | What It Can Indicate | Limitation |
| --- | --- | --- |
| Number of API names for the same verified operation | Learning cost and risk of calling the wrong one | Different names sometimes reflect different responsibilities |
| Count of repeated parameter conversions | Possible need for a canonical signature | Adapters at external boundaries remain necessary |
| Bugs caused by swapped parameter order/units | Direct signature risk | Requires tests and root-cause classification |
| Edits to the same rule across multiple services | Sign of Duplicate Code/Shotgun Surgery | Independent policies can match coincidentally |
| Consumers still on legacy APIs | Basis for migration planning | Telemetry can miss rare batch jobs or offline apps |
| Difficulty building test fakes | Interface may be overly broad or inconsistent | May stem from legitimately complex I/O logic |
| Review time for equivalent changes | Maintenance efficiency | Influenced by reviewer, scope, and feature |
| Contract/integration bug rate post-deploy | Effectiveness of changes | Zero reported bugs does not prove every consumer is compatible |

**Do not optimize for the KPI "100% of methods share the same name."** The goal is for callers to predict behavior, depend on the right concepts, and need fewer pointless translations.

## 14. Step-by-Step Safe Refactoring Workflow

### Step 1 — Describe the Concrete Problem

For example: "Web and batch both look up Customer by ID yet use two different names and duplicate validation; when ID rules change, the two places easily drift." Avoid vague claims like "the interface is ugly."

### Step 2 — Choose Terminology Scope and Owner

Determine whether this is **the same bounded context** or two distinct concepts. Ask business owners, inspect API docs, tests, and live data. Never assume **code**, **id**, and **key** are always synonymous.

### Step 3 — Build a Contract Matrix for Each API

Record names, parameters, units, validation, results, null/errors, side effects, sync/async, object identity, tenant, and permissions. Compare boundary cases, not just the happy path.

### Step 4 — Form a Falsifiable Hypothesis

Hypothesis: **loadCustomer** and **getByCustomerId** are the same lookup and can share one implementation. Counter-evidence might be one fetching fresh network data while the other reads cache, or one filtering by tenant. If counter-evidence holds, do not merge blindly.

### Step 5 — Write Baseline/Contract Tests

Test present values, missing values, invalid inputs, validation order, identity, access counts, and public callers. For financial calculations, test same-type parameter order and rounding boundaries. For I/O, check retries, timeouts, side effects, and data freshness.

### Step 6 — Define the Smallest Canonical Interface

Pick a name expressing true meaning, parameter types with clear units, and the shared capability genuinely needed. It can be a function, class, small interface, or Parameter Object; a factory/plugin registry is not mandatory.

### Step 7 — Keep Compatibility Adapters at Old Boundaries

Preserve the legacy public API's name, signature, errors, and results; delegate execution to the canonical implementation. Do not force every consumer to change at once. If the old API had special defaults, overloads, or side effects, the adapter must reproduce that exact contract.

### Step 8 — Migrate Callers in Batches

Prioritize new or internal code, and track remaining usages of the old API. For published SDKs/endpoints/events, apply deprecation, versioning, and an evidence-backed migration plan. Run build/type-check tools for supported consumers where accessible.

### Step 9 — Review the Diff and Test After Every Step

Confirm no unintended changes to **name mapping**, **argument order**, **null/errors**, **rounding**, **identity**, **async behavior**, **authorization**, or side effects. Separate any business changes into a distinct item from pure refactoring.

### Step 10 — Evaluate Effectiveness

Is the rule genuinely defined in one place? Do new consumers have fewer exceptions to memorize? Are adapters confined to appropriate boundaries? Did you accidentally create a **Middle Man, Large Class, or Premature Generalization**?

~~~text
        Two APIs look inconsistent
                     |
                     v
       Same usage semantics?
              /          \
            No          Evidenced
             |               |
      Keep separate     Document shared contract
      / clear naming         |
                             v
                   Pick small canonical signature
                             |
                             v
                   Preserve old API via adapter
                             |
                             v
                  Tests + migration + risk check
~~~

## 15. Relationship to Code Smells in the Module

| Code Smell | Relationship to Inconsistent Interfaces | What to Avoid |
| --- | --- | --- |
| **Long Method** | A long function converts multiple ID formats, parameters, and results across APIs | Renaming methods without separating orchestration and validation |
| **Large Class** | A **UniversalService** absorbs many APIs to make everything look unified | Grouping independent responsibilities into a God Interface |
| **Duplicate Code** | Identical validation or calculation copied across differently named services | Merging two policies that only match coincidentally |
| **Feature Envy** | Consumers inspect and normalize many fields of another object themselves | Creating bulk accessors instead of picking the right owner |
| **Shotgun Surgery** | Changing one term/signature forces edits across controllers, adapters, and tests | Deleting public APIs before migrating |

**Inconsistent Interfaces** can also relate to **Inappropriate Intimacy** when callers know too many internal structures, and **Speculative Generality** when a team hastily builds a generic interface for operations that do not share meaning. Never treat a pattern as the goal; what you want to improve is **predictability and safe change**.

## 16. Common Mistakes

**Renaming every method to `get()`.** One name hides differences between **find/require**, **read/write**, and **cache/fresh**. Consistent language should clarify meaning.

**Equating `number` type with identical units.** VND, USD, cents, percentages, and 0–1 ratios can share the same TypeScript type without sharing meaning.

**Changing public API parameter order in the same PR.** Callers may continue passing arguments in the old order—especially when both parameters have the same type and the compiler catches nothing.

**Updating only static imports/call sites.** Plugins, JavaScript consumers, reflection, config files, JSON fields, or older SDKs may still invoke the old name.

**Swallowing errors to make contracts look alike.** Turning **NOT_FOUND** into **null** or turning network failures into empty lists can mask real incidents.

**Changing sync to async without checking consumers.** Promises, timeouts, cancellation, rejections, and side-effect ordering change the contract.

**Adding new defaults when switching to an options object.** **undefined**, **null**, **0**, and omitted properties do not necessarily carry the same meaning.

**Replacing object references with clones.** Results carry the same values yet lose object identity, mutability expectations, or caching contracts.

**Creating many intermediate layers just to unify names.** If two branches only need a private helper, a factory or registry can be needless complexity.

**Merging distinct bounded contexts.** **Recipient**, **Customer**, and **Payer** do not automatically share one role even when referring to the same person or business.

**Deleting adapters as soon as new unit tests pass.** Out-of-repo consumers and legacy versions require contract tests, usage metrics, and compatibility plans.

**Measuring consistency by the count of identical method names.** Cognitive load from remembering exception rules or mis-handling errors can rise even when names look uniform.

## 17. Practice Scenarios

### Scenario A — Two Names, Same Lookup

In an internal module, **resolveCustomerById(id)** and **findCustomer(id)** both query a map, return **Customer | null**, and throw **EMPTY_ID** on empty strings. There is no I/O or permission difference.

**Question:** Where can they be unified without breaking old callers?

**Hint:** Document the contract, consolidate validation/lookup into one canonically named function or small service, and keep legacy-signature wrappers during a compatibility period. Test both wrappers and the canonical API, especially `null`, errors, and object identity.

### Scenario B — Two Functions Sharing Only a Name

**findCustomer(id)** returns `null` when missing. **getCustomer(id)** throws **CUSTOMER_NOT_FOUND**. A reviewer asks to rename both to **findById** with the same return type.

**Question:** Why could forcing uniformity cause bugs?

**Hint:** The two contracts handle absence differently. Keep two distinct operations—possibly sharing a private lookup while keeping public APIs separate. Never silently turn `null` into an exception or vice versa.

### Scenario C — Swapped `number` Parameters

UI calls **quoteShipping(weightGrams, distanceKm)**; batch calls **shippingQuote(distanceKm, weightGrams)**. Both parameters are numbers, and some inputs still produce plausible results when swapped.

**Question:** How do you reduce risk for new code without breaking legacy callers?

**Hint:** Verify formulas and units; consider **ShippingQuoteInput { weightGrams, distanceKm }** for the canonical API, with legacy wrappers mapping arguments in the right order. Test with distinct values to catch swaps and verify units/bounds.

### Scenario D — Same ID, Different Tenant Contexts

The web API looks up customers by **(tenantId, customerId)**, while batch looks up by **customerId** from tenant-locked job data. The team wants to remove `tenantId` because both look up customers.

**Question:** What has not been proven yet?

**Hint:** Tenant scope and access permissions may differ. Verify context sources, isolation, and security contracts before standardizing. Keeping tenant explicit at the boundary may be necessary—never trade data isolation for fewer parameters.

### Scenario E — Sync vs. Async

An internal lookup returns **Customer | null** from cache; an integration API returns **Promise<Customer | null>** from a partner, with retries and timeouts.

**Question:** Should they share one interface?

**Hint:** Not enough justification. Timing, errors, I/O, and data consistency differ; if building a shared abstraction, define an explicit async contract or keep separate adapters rather than treating them as directly interchangeable.

### Scenario F — Aligning Names Loses Error Behavior

Two fee functions share the same formula, except one throws **RangeError** on negative amounts while the other silently treats negative amounts as `0` for legacy reasons.

**Question:** Can both functions be replaced with a single helper?

**Hint:** The formula itself may be shared once verified, yet public validation/fallback differs. Keep differences in adapters or make an explicit contract-change decision; do not call the two methods fully equivalent without business alignment.

### Scenario G — Published Public API

An SDK publishes **loadCustomer** and partners call it from JavaScript. Internal code has migrated to **findById**, and the IDE shows zero references to **loadCustomer**.

**Question:** Can the old method be deleted immediately?

**Hint:** No. Out-of-repo consumers do not appear in Find References. Check support windows, versions, docs, telemetry if available, deprecation, and SDK boundary contract tests.

### Scenario H — Standardization Bloating a Service

To give "every entity one interface", a team creates **GenericEntityManager** containing `find`, `create`, `pay`, `cancel`, `export`, and `retry` across domain objects.

**Question:** Has the design become more consistent?

**Hint:** Names look uniform while responsibilities are mashed together, creating **Large Class/Premature Generalization**. Design interfaces around real capabilities and contracts, per bounded context and concrete consumer, instead of forcing every domain into one mold.

## 18. Pre-Unification Checklist for Terminology and Signatures

1. **Real problem:** Are there bugs, cognitive load, or scattered edits caused by semantically identical APIs having different calling conventions?
2. **Concept:** Do both names represent the same entity/operation in the same bounded context, or do they merely share a word?
3. **Inputs:** Are IDs, units, preconditions, defaults, parameter order, and validation genuinely equivalent?
4. **Outputs:** Are return types, `null`/`undefined`, collection ordering, mutability, and identity preserved?
5. **Errors:** Are not-found behavior, exception types, messages, and check ordering identical?
6. **Side effects:** Do I/O, caching, events, audits, retries, transactions, and call counts differ?
7. **Synchronicity:** Do sync/async behavior and lifetimes/cancellation share the same contract?
8. **Permissions and scope:** Are tenant isolation, authorization, data freshness, and consistency levels preserved?
9. **Canonical name:** Does the name accurately describe true meaning, units, and absence behavior?
10. **Smallest technique:** Is Rename Method, a shared helper, Parameter Object, Extract Interface, or Adapter sufficient?
11. **Compatibility:** Which constructors, signatures, imports/exports, reflection, SDKs, plugins, JSON schemas, or configs still have legacy consumers?
12. **Tests:** Are there baseline tests, boundary cases, same-type parameter-order tests, error tests, identity tests, and integration tests where needed?
13. **Migration plan:** Are legacy APIs preserved via wrappers with clear deprecation/versioning and retirement criteria?
14. **Coupling:** Did this introduce a God Interface, unnecessary factory layers, or new circular dependencies?
15. **Evidence:** Is the decision backed by specs, tests, owners, and change history rather than merely matching data types?

## Key Takeaways

- **Inconsistent Interfaces is a problem when semantically identical APIs differ unnecessarily in naming, signatures, or usage**; not every differing API should be unified.
- **Compatibility must be verified against semantics and observable contracts**, including inputs, outputs, errors, side effects, synchronicity, identity, and permission scope.
- **Establish a small canonical interface, keep adapters for legacy callers**, and migrate incrementally; changing public names or parameter orders immediately can break compatibility even when type-checks pass.
- **Semantically explicit names and types reduce confusion**, especially with multiple same-type parameters, currency units, and rates; yet they do not replace runtime validation or bounded-context understanding.
- **Choose refactorings based on context, tests, and maintenance evidence**: avoid both needless inconsistency and forcing one abstraction onto inherently different behaviors.

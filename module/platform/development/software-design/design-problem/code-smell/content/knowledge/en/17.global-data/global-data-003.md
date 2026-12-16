# Detecting Singletons or Shared Areas Causing Cross-Caller Interference

A service works fine when handling requests one by one, yet when two requests arrive together, customer A's order gets recorded under customer B's `tenantId`. In tests, failures appear randomly: running one test passes, running the whole suite fails. The reader discovers a singleton `SessionContext.currentTenantId` mutated at the start of each request and read back after `await`. State that **belongs to no individual call** has become a source of cross-caller interference.

This is a key manifestation of **Global Data**: data whose access scope or lifetime exceeds the scope of the operation using it, allowing different parts of the codebase to read and write the same state without a clear isolation contract. Global data is not limited to `globalThis` variables; it can also reside in **module-level mutable variables, static fields, DI-container singletons, shared caches, objects passed by reference, or hidden library state**.

This lesson belongs to the **Global Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module focuses on identifying smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verifying them through context, tests, and metrics, and then refactoring on solid evidence. This lesson focuses on **detecting singletons or shared areas causing cross-caller interference**: tracing writers and readers, reproducing interference with controlled interleaving, determining data lifetimes, and choosing suitable isolation mechanisms.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **global data**, **shared mutable state**, and **potentially safe singletons**.
2. Locate state read/write sites in modules, static classes, DI singletons, caches, and shared-by-reference objects.
3. Explain why an `await` operation or another test can alter data while an invocation is in progress.
4. Design tests with **deterministic interleaving** to detect state leakage across requests, tenants, users, and test cases.
5. Choose among **explicit parameters, immutable snapshots, request-scoped services, lifecycle-bound contexts, properly keyed caches, and synchronization**.
6. Protect outputs, side effects, access permissions, compatibility, and concurrency safety when changing designs.

## 1. What Is Global Data? The Problem Lies in Scope and Write Access

**Global Data** is a smell when state can be accessed and mutated from many places while **its owner, mutation timing, and isolation boundaries** are unclear. In many projects, passing the exact same object across layers by reference can be just as dangerous as a named global variable.

Compare:

~~~typescript
// Fixed configuration, shared for reading.
const taxRoundingMode = "HALF_UP" as const;

// Per-request state, yet placed at module scope.
let currentTenantId: string | null = null;

function useTenant(tenantId: string): void {
  currentTenantId = tenantId;
}
~~~

`taxRoundingMode` is an immutable value carrying no request identity. Many calls can read it without write-induced cross-interference. Conversely, `currentTenantId` changes per request; placing it at module scope makes **every call in the same process/module instance share one memory slot**. When B writes `tenant-B`, A will also read the new value if A accesses that variable afterward.

### 1.1. Examine Two Independent Dimensions

| Dimension | Examples | Questions to Ask |
| --- | --- | --- |
| **Access scope** | Local variable, instance field, module global, process-wide singleton, distributed cache | Who can observe and mutate the value? |
| **Lifetime** | An expression, a request, a transaction, a session, process duration, across deployments | How long should the value live per business requirements? |
| **Mutability** | Immutable literal, copied object, mutable Map, mutable singleton | Are there any write operations after initialization? |
| **Data ownership** | A request, tenant, user, background job, entire application | Who does the value belong to, and who is allowed to change it? |
| **Isolation** | Per-request instance, immutable snapshot, tenant-keyed cache, synchronization lock | Is there a mechanism preventing one party from affecting another's data? |

A singleton created once is **not automatically** a code smell. A stateless `Logger`, immutable parser, or concurrency-safe connection pool can be shared reasonably. What is concerning is **per-call state kept in an application-lifetime holder**.

### 1.2. Common Places Hiding Global Data

~~~typescript
// Module-level mutable state.
let selectedLocale = "vi";

// Static field: shared without creating instances.
class RequestSettings {
  static currency = "VND";
}

// Exported object sharing the same reference everywhere the module is imported.
export const workingState = {
  currentUserId: "",
  basketIds: [] as string[]
};

// Singleton by application/DI wiring:
export const sharedCheckoutContext = new CheckoutContext();
~~~

These examples are **candidates to inspect**, not proof that every usage is wrong. A module-level `Map` acting as a cache may be necessary; a `static` holding a truly immutable constant can be fine. Look for **write sites and potentially affected readers**, rather than concluding from `static`, `export`, or `new` alone.

## 2. Observable Cross-Caller Interference

| Interference | Common Symptom | Consequence |
| --- | --- | --- |
| **Tenant/user leakage** | Request A reads `currentTenantId` overwritten by B after `await` | Reading/writing in wrong data scope; potential authorization breach |
| **Order-dependent behavior** | Calling A before B yields different results than B before A | Hard to reproduce; logic depends on call history |
| **Flaky tests** | Test passes alone, fails when run with the suite | Non-independent tests; unreliable CI results |
| **Stale global cache** | Cache returns results from an old policy/version | Wrong prices, statuses, or access permissions |
| **Cross-request configuration bleed** | Request A alters singleton's locale, currency, or timezone | B receives wrong language or currency units |
| **Lost update/race condition** | Two flows read then write a counter or resource concurrently | State overwritten; wrong quantities |
| **Shared mutable reference** | Function mutates shared array/object, altering later calls | Other callers observe unexpected data |
| **Hidden dependency** | Function takes no config yet reads external state | Hard to test, cache, and analyze impact |

The security impact of tenant/user leakage deserves high priority: do not treat it merely as a design smell. If user data could be accessed without authorization, investigate and remediate per the system's security process, while protecting permissions and isolation with tests.

### 2.1. Why Races Happen Even Without Multithreading

In JavaScript, one callback can run up to `await`, pause, and another callback runs and mutates the module variable. When the first callback resumes, it reads **the new value**. Node.js having an event loop does not mean every request runs sequentially from start to finish. Event loops, worker threads, and shared memory have different scopes, yet **interleaving across asynchronous tasks** is enough to produce this class of bug.

~~~text
Request A                         Shared state                     Request B
---------                         ------------                     ---------
setTenant("tenant-A")             currentTenant = "tenant-A"
await prepareOrder()   ─┐
                       │                                       setTenant("tenant-B")
                       │            currentTenant = "tenant-B" 
                       │                                       await saveOrder()
                       │
resume()  <────────────┘
saveOrder(currentTenant)          reads "tenant-B"  ← wrong scope for A
~~~

In multi-process or multi-instance server environments, module variables are typically shared only **within each process/module instance**, not automatically synchronized across the cluster. That does not make them safe: a single process can still interleave multiple requests, and storing globals per process can also produce **divergent behavior across instances**.

## 3. Before Refactoring Example: Checkout Singleton Holding Request Tenant

Suppose a multi-tenant platform has an order-placement use case. Each order must be prepared and saved in **the caller's true tenant**; pricing uses the discount rate selected by the backend from the valid policy for that call. Simplified for this lesson: the cart is already validated, discounts are only 0% or 10%, integer VND, and cross-store transactions are out of scope.

### 3.1. Contract and Shared State

~~~typescript
type OrderDraft = Readonly<{
  customerId: string;
  subtotalVnd: number;
}>;

interface OrdersPort {
  prepare(tenantId: string, draft: OrderDraft): Promise<void>;
  save(
    tenantId: string,
    draft: OrderDraft,
    totalVnd: number
  ): Promise<string>;
}

// Per-call data mistakenly stored module-wide.
let activeTenantId: string | null = null;
let activeDiscountPercent = 0;

function setCheckoutContext(
  tenantId: string,
  discountPercent: number
): void {
  activeTenantId = tenantId;
  activeDiscountPercent = discountPercent;
}
~~~

`setCheckoutContext` looks convenient: every controller simply configures it once and calls the service. Yet it creates **a global write point** for two pieces of request-lifetime data. Within the same process, nothing stops another call from overwriting them mid-flight.

### 3.2. Service Reads Globals Before and After `await`

~~~typescript
class UnsafeCheckoutService {
  constructor(private readonly orders: OrdersPort) {}

  async place(draft: OrderDraft): Promise<string> {
    if (activeTenantId === null) {
      throw new Error("Missing tenant context");
    }

    const totalVnd = Math.round(
      draft.subtotalVnd * (100 - activeDiscountPercent) / 100
    );

    await this.orders.prepare(activeTenantId, draft);

    // Globals may have been overwritten by another request while awaiting.
    return this.orders.save(activeTenantId, draft, totalVnd);
  }
}
~~~

A suspicious call sequence:

~~~typescript
const service = new UnsafeCheckoutService(orders);

setCheckoutContext("tenant-A", 10);
const pendingA = service.place({
  customerId: "customer-A",
  subtotalVnd: 200_000
});

// While A awaits prepare(), request B arrives.
setCheckoutContext("tenant-B", 0);
const pendingB = service.place({
  customerId: "customer-B",
  subtotalVnd: 200_000
});
~~~

**Scenario:** A computes `180_000 VND` using its 10% discount, then awaits `prepare`. B switches the singleton to `tenant-B` and 0%. When A resumes, `save()` may receive `tenant-B` paired with A's total. This is **mixing data from two contexts**.

`tenantId` is not the only risky property. Similarly, mutable `currentUser`, `accessToken`, `transactionId`, `discountPolicy`, `selectedLocale`, `requestHeaders`, or `unitOfWork` on a singleton can cause calls to interfere with one another.

### 3.3. Pinpointing Where Ownership Is Lost

| Location | Behavior | Proper Scope | Actual Scope Used |
| --- | --- | --- | --- |
| `activeTenantId` | Selects prepare/save scope | One checkout request | Entire module |
| `activeDiscountPercent` | Discount for the call's quote | One policy snapshot | Entire module |
| `setCheckoutContext` | Writes the two values above | Active call only | Affects all calls |
| `await orders.prepare` | Execution suspension point | Preserve A's state only | B can overwrite globals |
| `orders.save(activeTenantId,...)` | Uses data after `await` | Must be tenant A | May be tenant B |

This is an example of **Global Data with observable interference**, not merely a style preference. It gives us a hypothesis that can be **proven via an interleaving test**.

## 4. Reproducing the Bug with Controlled Interleaving

Concurrency bugs are hard to reproduce if tests rely on `setTimeout` or random delays. Instead, use a **deferred promise** as a pause gate at the exact spot, deliberately letting request B run while A waits.

### 4.1. Deferred Utility for Tests

~~~typescript
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}
~~~

The function creates a `promise` and exposes `resolve` so the test decides when a task continues. This is a **testing** tool, not a recommendation to build a global gate in production.

### 4.2. Diagnostic Test Designed to Fail on Buggy Code

Assuming Vitest and the types/functions from Section 3:

~~~typescript
import { expect, it } from "vitest";

it("A must be saved under tenant-A even if B runs in between", async () => {
  const gateA = deferred<void>();
  const saved: Array<{
    tenantId: string;
    customerId: string;
    totalVnd: number;
  }> = [];

  const orders: OrdersPort = {
    prepare: async (_tenantId, draft) => {
      if (draft.customerId === "customer-A") {
        await gateA.promise;
      }
    },
    save: async (tenantId, draft, totalVnd) => {
      saved.push({ tenantId, customerId: draft.customerId, totalVnd });
      return "order-" + draft.customerId;
    }
  };
  const service = new UnsafeCheckoutService(orders);

  setCheckoutContext("tenant-A", 10);
  const pendingA = service.place({
    customerId: "customer-A",
    subtotalVnd: 200_000
  });

  setCheckoutContext("tenant-B", 0);
  await service.place({
    customerId: "customer-B",
    subtotalVnd: 200_000
  });
  gateA.resolve(undefined);
  await pendingA;

  expect(saved).toEqual([
    { tenantId: "tenant-B", customerId: "customer-B",
      totalVnd: 200_000 },
    { tenantId: "tenant-A", customerId: "customer-A",
      totalVnd: 180_000 }
  ]);
});
~~~

**Expected outcome of this diagnostic test is FAIL on the buggy implementation.** Ordering is controlled: B finishes first, then A resumes. Actual `saved` will contain order A with `tenantId: "tenant-B"` as its second entry. The assertion describes **the right contract**, rather than legitimizing buggy output just to make the test green.

In a real system, you can also test that `prepare()` and `save()` receive the **same tenantId**, errors do not write out-of-scope data, and APIs enforce permissions at the query layer. Fixing Global Data **does not replace real authorization checks**.

### 4.3. Why This Test Is More Reliable Than Time-Based Waiting

| Interleaving Technique | Reliability | Risk |
| --- | --- | --- |
| Retrying repeatedly hoping to hit a race | Low | May never reproduce on a different CI/CPU |
| `setTimeout(10)` between two requests | Unstable | Depends on load, event loop, and environment |
| `deferred` gate at specific `await` point | High for tested schedule | Proves only the tested schedule; does not auto-cover all schedules |
| Real integration/load tests | Useful across layers | Hard to pinpoint root cause without traces or control |

A deterministic interleaving test is **causal proof**: you know where A paused, what B changed, and what A read. It does not prove no other races exist; combine it with code review of all state read/write sites.

## 5. After Refactoring: Moving Per-Call Data into an Explicit Command

If `tenantId` and discount rate belong to **each individual call**, the direct fix is **passing them as a request snapshot**. A service can still be shared if it **holds no mutable request state**.

~~~typescript
type CheckoutCommand = Readonly<{
  tenantId: string;
  discountPercent: number;
  draft: OrderDraft;
}>;

class CheckoutService {
  constructor(private readonly orders: OrdersPort) {}

  async place(command: CheckoutCommand): Promise<string> {
    const totalVnd = Math.round(
      command.draft.subtotalVnd *
      (100 - command.discountPercent) / 100
    );

    await this.orders.prepare(command.tenantId, command.draft);
    return this.orders.save(
      command.tenantId, command.draft, totalVnd
    );
  }
}
~~~

The new version preserves the calculation, `prepare → save` ordering, and ID return for **valid inputs**. The difference is that `command.tenantId` and `command.discountPercent` cannot be overwritten by another request via global variables.

In real production code, **never trust arbitrary `tenantId` or `discountPercent` sent by the client**. The application adapter must authenticate the caller, determine authorized tenants, and load discount policies from a trusted source before constructing `CheckoutCommand`. The snapshot should contain only data validated at the appropriate boundary. When adding new validation, cross-check the contract to distinguish **refactoring** from **behavior changes**.

### 5.1. Running the Same Interleaving Test on the New Design

~~~typescript
import { expect, it } from "vitest";

it("each checkout keeps its own tenant under interleaving", async () => {
  const gateA = deferred<void>();
  const saved: Array<{
    tenantId: string;
    customerId: string;
    totalVnd: number;
  }> = [];

  const orders: OrdersPort = {
    prepare: async (_tenantId, draft) => {
      if (draft.customerId === "customer-A") {
        await gateA.promise;
      }
    },
    save: async (tenantId, draft, totalVnd) => {
      saved.push({ tenantId, customerId: draft.customerId, totalVnd });
      return "order-" + draft.customerId;
    }
  };
  const service = new CheckoutService(orders);

  const pendingA = service.place({
    tenantId: "tenant-A",
    discountPercent: 10,
    draft: { customerId: "customer-A", subtotalVnd: 200_000 }
  });
  await service.place({
    tenantId: "tenant-B",
    discountPercent: 0,
    draft: { customerId: "customer-B", subtotalVnd: 200_000 }
  });
  gateA.resolve(undefined);
  await pendingA;

  expect(saved).toEqual([
    { tenantId: "tenant-B", customerId: "customer-B",
      totalVnd: 200_000 },
    { tenantId: "tenant-A", customerId: "customer-A",
      totalVnd: 180_000 }
  ]);
});
~~~

With the new code, the assertion **is expected to PASS** because tenant and discount information live in each call's command. This is an illustrative test **not executed inside a learner's project environment**. It requires importing the types and class defined earlier if split into a standalone test file.

### 5.2. Request-Specific Data Does Not Belong in Singleton Fields

If `CheckoutService` is a DI singleton, this **can be safe** when its only dependency `OrdersPort` is concurrency-safe and all request-specific inputs sit in method arguments. However, if `OrdersPort` is a transaction or entity manager **tied to a request**, injecting it into a singleton can capture the wrong scope. Verify **the lifetimes of inner dependencies**, not just the outer service's lifetime.

### 5.3. Snapshots and Mutation

TypeScript `Readonly<CheckoutCommand>` only blocks property assignment at compile time. Nested objects and `Date`, `Map`, or `Array` values can still be mutated via reference without proper copying or constraints. Here `OrderDraft` holds only primitives, leaving fewer mutation paths; if `lines: OrderLine[]` existed, check whether data is copied, frozen, normalized, or handed only to non-mutating functions.

The goal is not making all data immutable at any cost; the goal is **knowing who may mutate it and when values must stay stable**. For financial transactions, a quoted price may require storing a snapshot/version to reproduce results later.

## 6. Another Bug Class: Tenant-Blind Singleton Cache

Not all shared mutable state looks like `currentTenantId`. A global `Map` storing results can also cause cross-caller interference if **the cache key omits factors that determine the result**.

### 6.1. SKU-Keyed Cache in a Multi-Tenant System

~~~typescript
type PriceQuote = Readonly<{
  tenantId: string;
  sku: string;
  priceVnd: number;
  priceVersion: string;
}>;

const quoteCache = new Map<string, PriceQuote>();

async function getQuoteUnsafe(
  tenantId: string,
  sku: string,
  load: (tenantId: string, sku: string) => Promise<PriceQuote>
): Promise<PriceQuote> {
  const existing = quoteCache.get(sku); // Uses only sku as the key.
  if (existing) return existing;

  const quote = await load(tenantId, sku);
  quoteCache.set(sku, quote);
  return quote;
}
~~~

If `tenant-A` and `tenant-B` both have SKU `P-01` with different prices, the cache can return A's price to B. This is a **semantic cache key collision**, not necessarily a data race. Even running A then B **sequentially** fails.

### 6.2. Factors Required in Cache Scope

~~~typescript
function scopedQuoteKey(
  tenantId: string,
  sku: string,
  priceVersion: string
): string {
  return JSON.stringify([tenantId, sku, priceVersion]);
}
~~~

Keying on `tenantId`, `sku`, and `priceVersion` is a candidate **if those exact factors fully determine price in the real system**. If price also depends on currency, sales channel, customer tier, time, or permissions, that key is still incomplete. Inspect **which inputs determine the pure calculation's result** rather than assuming adding `tenantId` solves every case.

Keeping a cache correct also requires policies for **TTL, invalidation, memory bounds, single-flight loading per key, access rights, and data sensitivity**. For user-sensitive information, the simplest and safest option is sometimes **not sharing a cache**; cache only values verified to be shareable.

### 6.3. An Immutable Cache Can Still Return Wrong Data

A `Map` storing only `Readonly<PriceQuote>` does not solve **wrong keys or wrong validity windows**. Immutability of each entry prevents accidental mutation, not returning another tenant's entry. Verify **scope, access patterns, and invalidation timing**, not just "whether objects are mutated."

## 7. Another Bug Class: Objects Shared by Reference

Even without a global `let`, an exported object or one passed by reference across calls can act as global data.

~~~typescript
const defaultPreferences = {
  locale: "vi",
  options: { showDiscount: false }
};

function preferencesForCustomer(isGold: boolean) {
  const preferences = { ...defaultPreferences };
  if (isGold) {
    preferences.options.showDiscount = true;
  }
  return preferences;
}
~~~

Spreading `{ ...defaultPreferences }` only copies the **outer layer**. `preferences.options` still points to `defaultPreferences`'s nested object. Calling `preferencesForCustomer(true)` mutates `defaultPreferences.options.showDiscount`; another customer calling `preferencesForCustomer(false)` sees `true`.

### 7.1. Separating References for Mutable Data

~~~typescript
function preferencesForCustomerSafe(isGold: boolean) {
  return {
    locale: defaultPreferences.locale,
    options: {
      showDiscount: isGold
        ? true
        : defaultPreferences.options.showDiscount
    }
  };
}
~~~

This creates a fresh `options` object on every call. In simple cases, that suffices to isolate mutable properties. For larger structures, consider **structured clone, immutable data structures, snapshot-returning factories, or purposeful copying**—accounting for uncloneable types, circular references, and memory cost. Do not pick `JSON.parse(JSON.stringify(...))` as a universal copy solution because it drops `Date`, `Map`, `undefined`, types, and precision.

### 7.2. `const`, `readonly`, and `Object.freeze` Are Not Equivalent

| Technique | Main Guarantee | What It Does Not Guarantee |
| --- | --- | --- |
| `const x = object` | Binding `x` cannot be reassigned | Object properties can still change |
| `readonly` in TypeScript | Restricts writes during typechecking | Not deeply/runtime enforced; aliases or casts bypass it |
| `Object.freeze(object)` | Prevents direct property edits on that object at runtime | Does not deep-freeze nested objects |
| Immutable value/snapshot with clear ownership | Reduces cross-write risk when properly implemented | Does not fix cache keys or authorization |
| Per-request instance | Isolates instance by lifecycle if scope is configured properly | Does not protect shared dependencies underneath |

Therefore, when investigating Global Data, trace **actual references and write paths**. A seemingly local variable can still share nested objects; a singleton that never mutates state can be safe.

## 8. Dependency Injection: The Name "Singleton" Doesn't Tell the Full Risk

Many DI containers provide `singleton`, `scoped`, `transient`, or equivalent lifetimes. Bugs occur when **data's real lifetime must be shorter than the lifetime of the instance holding it**.

### 8.1. Lifetime Matrix

| Data or Dependency | Usually Appropriate Scope | Why |
| --- | --- | --- |
| Stateless parser, immutable policy code | Singleton can fit | Many callers read-only; no per-call state retained |
| Concurrency-safe connection pool | Usually application-shared | Pool manages borrowing/returning connections, not per-request state |
| `currentUserId`, `tenantId`, request locale | Request/operation or explicit parameter | Prevents other calls from overwriting |
| Transaction/Unit of Work | Per-transaction/request depending on design | Holds commit/rollback state and resource scope |
| Cart being edited | User/session/operation per contract | Must not be arbitrarily shared across users |
| Shared cache | Can be app/distributed scope if keys and invalidation are sound | Requires isolation, consistency, eviction mechanisms |
| Clock for testing | Can be injected per test/request or immutable instance | Avoids global mocks breaking other tests |
| Logger/tracer | Usually shared core with request metadata attached separately | Do not store mutable `currentTraceId` on a global logger |

There is no rule that every service must be request-scoped. Making the entire graph request-scoped increases overhead and still fails if a scoped service receives a mutable singleton holding `currentTenantId`. **Follow the actual scope of the state, not just class annotations.**

### 8.2. Example: Singleton Holding a Request-Scoped Transaction

~~~typescript
class BillingService {
  // If dbTransaction belongs to a single request but the service lives app-wide,
  // the transaction can be retained and used on the wrong call.
  constructor(private readonly dbTransaction: DbTransaction) {}

  async settle(orderId: string): Promise<void> {
    await this.dbTransaction.settleOrder(orderId);
  }
}
~~~

These types are illustrative contracts. Fixes include passing the transaction **per method**, instantiating the service per **transaction scope**, or having the application layer manage the Unit of Work. Which is right depends on the framework, transaction spec, retries, and connection lifecycle; do not just flip `Singleton` to `Scoped` without checking.

### 8.3. Async-Local Context Is Not Magic

Some runtimes offer `AsyncLocalStorage`, thread-local storage, or request context propagation. These tools help attach trace IDs, correlation IDs, and sometimes per-call context; yet you must understand context propagation across asynchronous tasks, worker boundaries, and background jobs. They still create **hidden dependencies** if business logic queries context instead of receiving explicit inputs.

For data determining **access rights, tenant, and pricing outcomes**, explicit passing or clear validation boundaries are usually easier to review and test. If async-local context must be used, test interleaving, workers/jobs, and missing-context behavior; never treat it as an excuse to skip authorization checks in repositories.

## 9. Investigating a Codebase: Find Write Sites First, Then Readers

Keywords worth searching within authorized code boundaries:

~~~text
globalThis, global, static, let (at module scope),
export const state = { ... }, Map, Set,
getInstance(), Singleton, @singleton(),
currentUser, currentTenant, currentRequest,
activeLocale, selectedCurrency, defaultConfig,
cache.set(), session.*, process.env (when written),
vi.stubGlobal(), jest.mock(), spyOn() (without cleanup)
~~~

These are **search hints**, not an automatic fix list. A `Map` can be local; `static` can hold constants; `process.env` can be read at startup into immutable config. Distinguish **runtime write paths** from **configuration declarations**.

### 9.1. Flowchart for Tracing a Variable

~~~mermaid
flowchart TD
  W["Who writes the state?"] --> S["What scope/lifetime does the state have?"]
  S --> R["Who reads after await, callbacks, or background tasks?"]
  R --> I{"Are readers guaranteed to belong to the same request/tenant?"}
  I -->|Yes, guaranteed| C["Verify invariants and contracts"]
  I -->|No or unclear| T["Write interleaving / leak test"]
  T --> F["Narrow scope or pass explicit data"]
  F --> V["Test and re-verify side effects"]
~~~

Going flow by flow:

1. **Creation source:** does the initial value come from a request, session, startup config, database, or cache?
2. **Write sites:** which functions mutate the value? Do they write per user/tenant/request?
3. **Read sites:** which functions read it; do any read **after `await`** or callbacks?
4. **Scope:** which instances share it—which processes, threads, or cluster nodes?
5. **Consequences:** does changing the data affect prices, permissions, DB writes, responses, logs, or events?
6. **Existing isolation:** snapshots, request scope, complete keys, locks, transactions, or versions?
7. **Evidence:** interleaving tests, logs with correlation IDs (free of sensitive data), bug history, or pull requests?

If no write sites appear in current code, check whether an external dependency holds state internally. In an isolated exercise, do not rush to label a library "not thread-safe" just from seeing a global instance; inspect docs and run appropriate tests when authorized.

### 9.2. Short Evidence Log

~~~text
Candidate: activeTenantId
Location: checkoutContext module
Scope: module singleton in one Node.js process

Writers:
- request adapter calls setCheckoutContext() before checkout

Readers:
- UnsafeCheckoutService.place() reads before and after await orders.prepare()

Hypothesis:
- B can alter activeTenantId while A awaits IO

Evidence:
- Deferred test creates schedule A-start -> B-finish -> A-resume
- Order A gets saved under tenant-B in diagnostic test

Fix direction:
- Command carries per-call tenantId
- OrdersPort.prepare/save both receive command's tenantId

Further checks needed:
- TenantId comes from trusted auth context, not directly from client
- Does repository enforce tenant boundaries on every query?
~~~

A note like this beats "singletons are bad, delete it" because it pinpoints **impact, interleaving schedule, and refactoring rationale**.

## 10. Metrics to Prioritize Investigation

There is no universal threshold like "more than three globals is wrong." Use data to locate high-risk areas, then inspect semantics:

| Signal | What It Helps Reveal | Limitation |
| --- | --- | --- |
| Count of mutable static/module variables | How many long-lived state locations need review? | Mutable state can be legitimately isolated |
| Write and read site counts for a variable | Can multiple components mutate it? | One write site in the wrong scope is still dangerous |
| Singleton fan-in | How many callers could be affected? | Broadly used stateless services can be great |
| Number of `await` paths between state write and read | Potential interleaving spots | Not all alias/cache bugs require `await` |
| Ratio of order-dependent tests | Is there state leakage between tests? | Must rule out mock cleanup and other resources |
| Cache keys missing tenant/version | Risk of data mixing in cache | Must know what actually determines the value |
| Stale-cache / wrong-tenant incidents | Signal of real-world impact | Absence of incidents does not prove safety |
| Code churn in shared-state modules | Are many PRs touching the same central point? | Actively developed modules legitimately have high churn |
| Test locations resetting singletons | Coupling to hidden state | A valid reset may be an integration test requirement |

When prioritizing, evaluate **data sensitivity**. Tenant/user leakage on order-saving paths matters more than an occasionally flaky locale-formatting test, though both can stem from Global Data.

## 11. Choose Remedies by Root Cause, Not Mechanical Singleton Removal

| Confirmed Finding | Potentially Suitable Solution | What to Protect |
| --- | --- | --- |
| Request-specific state sitting on module/singleton | **Pass Parameter**, `CheckoutCommand`, immutable snapshot | Auth/tenant trust, per-call data, I/O ordering |
| Instance holding transaction or request-scoped dependency | Proper DI scope, per-request factory, or explicit transaction parameter | Commit/rollback, lifecycle, connection management |
| Shared mutable object altered via alias | Copy/factory, immutable model, clear ownership | Identity, performance, and genuinely shared data |
| Cache mixing tenants/versions | Complete key factors, partitioning, TTL/invalidation, or drop cache | Access rights, data correctness, consistency |
| Fixed config mutated at runtime | Immutable config post-startup; per-request config if needed | Dynamic config/reload per contract |
| Shared counter/state needing true coordination | Atomic update, mutex, transaction, queue, or DB constraint per environment | Ordering, idempotency, and performance |
| Stateless service shared broadly | **Can remain a singleton** | Inner dependencies must honor concurrency contract |
| Context propagation for tracing | Request-scoped trace context with explicit cleanup | Do not misuse trace context for authorization |

**A synchronization lock (mutex) does not fix wrong scope.** If `currentTenantId` remains a single application-wide memory slot, making reads/writes atomic only prevents one class of corruption; it does not give A and B separate tenants. In the checkout example, the right fix is **each call owning a tenant snapshot**, not locking a singleton across all I/O.

### 11.1. When a Lock Actually Is the Solution

A counter allocating **application-wide** sequence numbers may be shared intentionally; the risk there is lost updates under concurrent writes. A lock/atomic operation or database sequence can be appropriate, backed by tests and required consistency. Yet an in-process ID counter does not inherently guarantee uniqueness across processes or restarts; design allocation scope for the whole system.

### 11.2. When a Singleton Remains Useful

~~~typescript
class VndMoneyFormatter {
  format(valueVnd: number): string {
    return valueVnd.toLocaleString("vi-VN") + " VND";
  }
}

const sharedFormatter = new VndMoneyFormatter();
~~~

This object stores no mutable per-request `currentAmount` or `currentLocale`. If formatting conforms to a fixed-locale contract and the implementation keeps no mutable state, sharing can make sense. However, complex formatters or external libraries with internal caches must be evaluated against actual **thread/concurrency safety contracts**, not just the class surface above.

## 12. Comprehensive Isolation Testing

A test calling the service once **cannot prove** calls do not interfere with each other. Verification suites should target boundaries prone to mixing:

| Test Type | Example | What It Must Prove |
| --- | --- | --- |
| **Sequential isolation** | Call A then call B | B does not read A's private state |
| **Deterministic concurrency** | A pauses, B runs, A resumes | A and B retain proper tenant/discount/response |
| **Test-order independence** | Run same tests in two orders | No reliance on state left by another test |
| **Shared-reference test** | A mutates preferences, B creates new preferences | Defaults and B's data remain unchanged |
| **Cache partition test** | Two tenants share SKU with different prices | Never returns wrong quote due to cache key collision |
| **Permission boundary test** | Another tenant reads/writes same ID | Rejected per authorization contract |
| **Failure-path test** | `prepare`/save throws | No leaked state or out-of-scope partial writes |
| **Integration/load test** | Multiple requests, multiple instances | Exposes real DI, DB, and cache issues |

### 12.1. Avoid "Resetting Globals Fixes the Smell"

~~~typescript
import { beforeEach } from "vitest";

beforeEach(() => {
  setCheckoutContext("", 0); // Only resets state before each test.
});
~~~

This can reduce noise between **sequential** tests, yet it does not stop two requests within the **same test or production** from overwriting the variable. Moreover, in the legacy example `""` is not `null`; resetting can create an invalid state rather than restoring an unconfigured state. Clear ownership design is needed, not just test-fixture resets.

When testing a module with genuinely valid shared state, create **a separate instance per test**, clean up resources in teardown, reset mocks at the right scope, and avoid parallel execution on shared mutable fixtures. That is test hygiene, not a substitute for fixing production scope bugs.

### 12.2. Cross-Tenant Tests Are Authorization Tests

In the A/B example, both `prepare` and `save` should validate or receive tenant under a consistent contract. A multi-tenant repository must resolve tenant **from an authenticated context** and apply appropriate query predicates, rather than blindly trusting a string passed by any caller.

An integration test should verify that tenant A **cannot retrieve or modify** records belonging solely to tenant B even with guessable IDs. This check goes beyond code-smell cleanup but is a safety requirement whenever Global Data risks data leakage.

## 13. Pitfalls in Diagnosing and Fixing Global Data

### Pitfall A — Treating Every `static` or Singleton as Wrong

Stateless services or immutable configs can be shared safely. Refactoring them into per-request objects can raise overhead without reducing risk. Look for **mutable state and actual cross-interference** first.

### Pitfall B — Moving a Module Global into a Singleton Instance Field

~~~typescript
class CheckoutContext {
  currentTenantId = "";
}

const checkoutContext = new CheckoutContext();
~~~

If every request still uses **one instance**, nothing changed. Moving storage from module `let` to a field does not make state request-scoped. You must change actual ownership or scope.

### Pitfall C — Passing a Giant `AppContext` Parameter

A single object holding logger, database, currentUser, tenantId, featureFlags, discountPolicy, and all services can become **globals passed under another name**. If every function can access every field, coupling and mutation rights stay murky. Pass only **data needed for a single behavior** or a semantically cohesive command.

### Pitfall D — Relying on `readonly` Alone to Claim Safety

TypeScript `readonly` does not prevent mutation via aliases, nested mutable objects, or external runtime edits. Ownership, copies/snapshots, APIs that do not expose mutable references, and tests are needed where appropriate.

### Pitfall E — Using a Lock to Guard Multi-User State

If each request is meant to have its own tenant, a lock does not create two independent tenants. It may merely turn a race into **serialized execution of all checkouts**, hurting throughput while still risking wrong context if data changes outside the critical section.

### Pitfall F — Caching Everything in `Map<string, unknown>`

Caches can return wrong-tenant or wrong-version data, leak unbounded memory, and expose sensitive info. Define **key semantics, scope, invalidation, TTL, and storage policy**; sometimes dropping a cache is appropriate.

### Pitfall G — Assuming Async-Local Storage Always Auto-Isolates

Context propagation depends on the runtime and task lifecycle; background jobs, unusual callbacks, or worker threads may behave unexpectedly. Furthermore, business logic relying on implicit context is harder to test and review. If used, establish clear contracts and matching tests.

### Pitfall H — Fixing Races with `setTimeout` or More Retries

Shifting execution timing does not fix **mis-scoped shared state**. Tests may fail less often while production still breaks under different load. Prove the root cause with deterministic interleaving and fix ownership.

## 14. Connection to Other Smells in This Module

| Smell | Relationship to Global Data | What to Verify Separately |
| --- | --- | --- |
| **Long Method** | Long function both alters global config and does I/O, obscuring state writes | Trace read/write flow and separate intents while preserving order |
| **Large Class** | God Class retains `currentSession`, caches, and many business rules | Are there multiple reasons to change and mixed scopes? |
| **Duplicate Code** | Every service sets/resets global context using the same recipe | Is there duplicated responsibility/context needing a unified boundary? |
| **Feature Envy** | Function manipulates many fields of another module's singleton | Which domain object/policy owns the rules, or are explicit inputs sufficient? |
| **Shotgun Surgery** | Changing global setting format forces updating many callers to reset/configure | Are small edits genuinely scattered across many places? |
| **Long Parameter List** | Passing per-request inputs lengthens signatures | Group into a meaningful command; do not revert to globals just to shorten signatures |
| **Data Class** | Shared mutable DTO modified by every caller via setters | Does it need immutability, ownership, or a pure read model? |
| **Primitive Obsession** | TenantId is just `string`, easily confused with UserId | Value objects can help, but do not fix shared state alone |

For instance, removing `currentTenantId` can make `place(tenantId,discountPercent,draft,...)` take more parameters. That **does not prove a bad refactoring**. You can introduce `CheckoutCommand` when those values describe one business request together. Do not fall back to a mutable singleton just to shorten signatures.

A location holding global data can simultaneously be a **Large Class**, yet a large class with many fields does not prove cross-caller interference. Conversely, a single `let currentTenantId` in a tiny module can cause severe bugs. Evaluate **architectural smells and concurrency impact with separate evidence**.

## 15. Diagnostic Practice: Locating Sources of Cross-Caller Interference

For each scenario, identify **(1) where state is shared, (2) who writes/reads, (3) what cross-interference can occur, and (4) suitable tests or refactorings**.

### Scenario A — Server Locale

A module exports `let activeLocale = "vi"`. Middleware sets `activeLocale` from each request's header; the invoice builder reads it after an `await` to format currency.

**Hint:** Locale belongs to the **request**, yet sits at module scope. Two requests with different languages can interfere with each other. Capture a validated locale snapshot and pass it to the formatter/command; test two interleaved requests, not just each locale separately.

### Scenario B — Stateless Singleton Parser

`const parser = new CustomerCsvParser()` is exported module-wide. `parse(text)` uses only local variables, retains no call data, and returns a new object.

**Hint:** Insufficient evidence for a Global Data smell. If the parser and its internal dependencies hold no mutable per-request state, a singleton can be safe and efficient. Check whether the parser uses internal buffers or caches before concluding.

### Scenario C — SKU Price Cache

`PriceCache` is a singleton `Map<sku, price>`. Two tenants use identical SKUs with different price lists.

**Hint:** Even sequential calls can return wrong-tenant prices. Identify all dimensions determining price; test A then B and B then A. Partition cache scope by tenant/policy version, or remove shared caching if permissions and invalidation cannot be guaranteed.

### Scenario D — Global Mock Clock in Tests

Test A sets `globalClock.now = fixedDate`. Test B expects current wall time, yet running the whole suite yields A's date.

**Hint:** This is a **test isolation leak**. Inject Clock as a test-scoped dependency, or perform proper teardown and avoid parallel runs over mutable objects. Check whether production depends on a global clock similarly; a test bug alone does not prove a production bug.

### Scenario E — Shopping Cart Management System

`CartService` is a singleton with `this.currentCart` assigned at the start of each request. After `await inventory.check()`, the method reads `this.currentCart.lines`.

**Hint:** This is a strong state-bleed candidate. Turn `currentCart` into a method input or create a properly scoped session. Use a deferred test to interleave two customers, ensuring each request uses only its own line items.

### Scenario F — Shared Connection Pool

An application uses one connection pool across requests; the library designs the pool to lease and return connections per operation.

**Hint:** Not a smell by default. A pool is an intentionally shared resource; check the **library's concurrency and lifecycle guarantees**. Risk arises if code stores an active transaction/connection in a singleton field and shares it across requests, not from having an app-wide pool.

### Scenario G — Shallow-Copied Default Object

`createSettings()` returns `{ ...defaults }` where `defaults.options` is a nested mutable object. One customer enables an option; another customer receives it enabled too.

**Hint:** Shared nested reference causes cross-interference. Check aliases, allocate fresh nested objects per call or use an immutable model, and test A mutating followed by B receiving clean defaults.

### Scenario H — Shared Counter for Audit Events

A service uses a `nextSequence` variable on a singleton instance to generate sequential IDs; multiple worker processes run concurrently.

**Hint:** Determine the required **uniqueness scope** of the ID. An in-process lock may not protect across processes or restarts; consider a DB sequence/atomic allocator as required. This is a case where state may need **controlled sharing**, unsolvable by request scope alone.

### Scenario I — Trace Context in Async-Local Storage

Middleware uses async-local context to attach trace IDs to logs; the app does not read user authorization from it, and context is tested to stay separate under interleaved requests.

**Hint:** Can be an appropriate way to support **tracing**. Verify propagation, cleanup, and background tasks, rather than calling it a smell solely because the API looks global. Avoid putting tenant/user access rights into implicit context without security boundaries.

## 16. Refactoring Decision Template for Code Review

~~~text
Topic: Checkout reads tenant from a mutable singleton

Current state:
- setCheckoutContext() writes activeTenantId, activeDiscountPercent.
- UnsafeCheckoutService.place() reads globals before and after await.
- Multiple checkouts interleave within the same process.

Risks:
- A may save an order under B's tenant.
- A's total and the tenant used during save may come from two different snapshots.

Evidence:
- Deferred test: A awaits prepare, B updates context and finishes,
  A resumes => A's saved tenant is wrong.

Plan:
- Introduce CheckoutCommand with tenantId, discountPercent, draft.
- Service holds no request state.
- Pass command's tenant to both prepare and save.

Conditions and verification:
- Tenant comes from an authenticated source.
- Calculation, errors, and prepare -> save order remain unchanged.
- Sequential and interleaved tests remain isolated.
- Verify repository still enforces tenant/permission boundaries.

Do not:
- Move globals into fields of another singleton.
- Add sleep/retries to mask the bug.
- Add a mutex holding a global tenant across the entire checkout.
~~~

This template is valuable because it ties every change to a **reproducible bug and contracts to preserve**. If investigation shows a singleton is completely stateless, the right conclusion may be **leave it unchanged**, rather than applying a refactoring just for a pattern name.

## 17. Cross-Caller Interference Detection Checklist

- [ ] Does this data belong to **one request, user, tenant, transaction, or the whole application**?
- [ ] Does the actual instance scope match the data's lifetime?
- [ ] Is there mutable state in modules, `static` fields, singletons, caches, exported objects, or inner dependencies?
- [ ] Who writes the state, who reads it, and are there reads **after `await`/callbacks**?
- [ ] Can two calls A and B interleave so **one call reads the other's value**?
- [ ] Have I checked **sequential, concurrent, and shared-reference** interference?
- [ ] Do cache keys include tenant/user/version/units and an invalidation policy?
- [ ] Does `const`/`readonly` hide a nested mutable object or alias?
- [ ] Have the DI scope and the scopes of **all inner dependencies** been confirmed?
- [ ] If using async-local context or locks, does it solve **ownership** rather than merely changing state access syntax?
- [ ] Do tests include **deterministic interleaving** proving A/B contracts do not mix?
- [ ] Are tenant and user IDs taken from authenticated sources, and does the repository enforce permissions?
- [ ] During fixes, are pricing formulas, exceptions, side effects, transactions, and public APIs preserved?
- [ ] Are **stateless/immutable singletons or valid caches** preserved instead of deleted mechanically?

**Remember:** The **Global Data** smell does not mean every shared variable is dangerous. Risk arises when **mutable state has a broader lifetime/scope than the data's owner**, causing calls to interfere with one another. To detect it, trace **who writes – who reads – when it is read – who owns the data**, then reproduce with controlled execution schedules and test critical boundaries. When refactoring, favor **per-call data, explicit snapshots, properly scoped dependencies, and isolation-contracted caches**, instead of just renaming singletons or adding locks. Good design makes **intentional sharing** and **forbidden sharing** explicit and verifiable.

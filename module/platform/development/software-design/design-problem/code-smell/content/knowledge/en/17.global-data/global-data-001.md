# Identifying Global Data and Hidden Dependencies

A function with the signature **calculateTotal(order)** looks like it depends only on the order. Yet inside its body, it might read a module-level **currentZone**, a configuration singleton, an environment variable, or a global registry. When two calls with the same **order** produce different results because another component just modified **currentZone**, the reader must inspect external state to predict behavior. This is a common symptom of the **Global Data** code smell and **hidden dependencies**.

Global Data does not mean "every variable declared outside a function is wrong." An immutable constant table, genuinely application-wide configuration, or a centrally managed metrics counter can be reasonable. Risk emerges when **sharing scope, write permissions, lifecycle, and dependency sources** are unclear, causing a change in one place to produce unexpected results in another distant place.

This lesson belongs to the **Global Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will learn how to detect global state and hidden dependencies, verify them using context, tests, and metrics, and then choose a proportional refactoring. This diagnostic approach also helps us understand **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, rather than mechanically turning every global variable into a dependency injection framework.

## 1. What Is Global Data?

**Global Data** is data whose access scope or blast radius is broader than what a single operation, component, or request needs. In practice, it can appear as a module-level variable, a **static** field, a singleton, an exported object, a registry, a cache, or a value accessible through a shared utility.

~~~ts
// settings.ts
export let currentDiscountPercent = 0;

export function changeDiscount(percent: number): void {
  currentDiscountPercent = percent;
}

// pricing.ts
import { currentDiscountPercent } from "./settings";

export function discountedPrice(priceVnd: number): number {
  return Math.round(
    priceVnd * (100 - currentDiscountPercent) / 100
  );
}
~~~

**discountedPrice** does not declare in its signature that it needs a discount policy. To understand the result, the reader must know the state of **currentDiscountPercent** at call time. If other code has called **changeDiscount(20)**, the function can return a different price even though the **priceVnd** input has not changed.

**Hidden dependencies** do not come only from variables named **global**. A function can read **process.env**, a singleton service, system time, or an implicit context. What they share is that **an input or collaborator affecting behavior is not explicitly visible at the boundary under inspection**.

### Global Data and Mutable Data Are Not Exactly the Same

| Concept | Core Question | Example |
| --- | --- | --- |
| **Global Data** | Who can access what state, and how wide is its blast radius? | A singleton holding the current tenant selection |
| **Mutable Data** | How is the data modified, who owns write access, and are invariants preserved? | A private array modified by multiple methods |
| **Hidden Dependency** | What does the function depend on that its signature or API does not show? | A function reading the clock, env, or a global registry |
| **Shared Mutable State** | Can multiple actors observe and mutate a single shared value? | Mutable config living across multiple requests |

These categories can overlap. A constant **const MAX_ITEMS = 100** has wide scope but no runtime write access; it does not carry the same risk as a **currentTenantId** variable that any request can overwrite. Conversely, a mutable object used only inside a small function is usually not Global Data.

## 2. Identifying Easily Overlooked Forms of Global Data

| Form | Example | Risk or Consideration |
| --- | --- | --- |
| Variable at **module scope** | **let activeZone = "CITY"** | A module imported in many places shares a single state |
| Mutable **static** field | **CheckoutConfig.currentCoupon** | Multiple instances share configuration instead of each having its own |
| **Singleton/service locator** | **Services.get("pricing")** | Real dependencies are hard to see when reading code; changing the singleton can affect many flows |
| Mutable **exported** object | **export const settings = { mode: "A" }** | **const** does not prevent **settings.mode = "B"** |
| Application-wide registry/cache | **handlers.set(name, fn)** | Need to clarify registration ownership, cache invalidation timing, and data scope |
| Environment variables | **process.env.PAYMENT_MODE** | Configuration is read implicitly; tests depend on the runtime environment |
| Mutable default held in a closure | A factory function closing over a shared **let state** | Causes unintended sharing without using a global keyword |
| Framework implicit scope | Request/thread-local context, dependency container | Can be suitable for tracing, but lifecycle and context propagation must be understood |
| System time/randomness | **Date.now()**, **Math.random()** | These are related **ambient dependencies**, not necessarily a global mutable store |

Several distinctions matter:

- **process.env** is typically process-level configuration, not data shared across every process in a deployment cluster. Different processes can hold different values.
- **Date.now()** and **Math.random()** are implicit input sources affecting results; they are not typical examples of a business state variable written to by multiple modules.
- **Module singletons** have scope governed by the module mechanism and runtime environment. Different processes, serverless instances, workers, or test runners may have separate module instances; do not assume it is a single variable across the entire distributed system.
- Outer **readonly** or **const** does not guarantee that nested objects inside cannot be mutated.

## 3. When Does Global Data Become a Code Smell?

Ask the question: **"What makes it possible for this change to affect someone who does not know about it?"**

### 3.1. Unknown Write Ownership

~~~ts
export const featureSettings = {
  enablePriority: false,
  shippingZone: "CITY",
};
~~~

Many modules can execute **featureSettings.enablePriority = true** without going through a protective API or logging mechanism. If these values are actually immutable startup configuration, a broadly exported mutable object grants permissions callers do not need.

### 3.2. Call-Order-Dependent Results

~~~ts
setCurrentTenant("TENANT-A");
const first = loadOffers(); // Uses tenant A.

setCurrentTenant("TENANT-B");
const second = loadOffers(); // Uses tenant B.
~~~

The function **loadOffers()** has the same signature yet returns results based on a prior call. When logic is split across callbacks or requests, this ordering easily slips out of control. If a caller forgets to call **setCurrentTenant**, the function may accidentally use the tenant from the previous call.

### 3.3. State Outlives the Task That Needs It

Information such as **tenant, user, coupon, and locale** usually belongs to a specific request or business session. When stored in a shared singleton, a subsequent request may read data from the previous request. This is not merely a maintainability issue—it can cause **wrong results or data leakage across consumers**.

### 3.4. Tests Must Reset Global Variables

Individual tests pass in isolation, yet running them together causes failures because one test changed a singleton value. This symptom must be verified by inspecting state, test execution order, and module lifecycle; not every flaky test is caused by global state.

### 3.5. A Single Change Ripples Across Unrelated Places

Modifying a global discount threshold can simultaneously alter checkout, reporting, and refund logic. If those workflows do not genuinely share the same policy, the global variable has hidden coupling and increased the risk of **Shotgun Surgery**.

### 3.6. Functions Cannot Be Understood or Tested Independently

To test **calculateTotal**, an author must set up singletons, tweak env vars, reset caches, and control system time. When desired collaborators cannot be passed in directly, tests easily depend on the environment and run unreliably.

**Do not conclude solely from the count of global variables.** Shared state with a single owner, clear lifecycle, controlled update methods, and a genuine sharing requirement can be an appropriate design.

## 4. Read Paths, Write Paths, and Sharing Scope

Before refactoring, map out the data flow:

~~~text
                 Global configuration
                   activeZone
                    /     \
                   v       v
              Preview   Checkout
                   \       /
                    v     v
             Quote for caller

        Who can write activeZone?
        Does this value belong to process,
        tenant, session, or request?
~~~

If a request calls a setter to change **activeZone**, both Preview and Checkout in the same process may be affected. If **zone** is actually a **per-order** selection, global scope does not match the domain concept.

An investigation table:

| Question | How to Find Evidence | What to Record |
| --- | --- | --- |
| Where is the value created? | Declaration site, imports, initialization, configuration | Source of truth, default, creation time |
| Who reads it? | Find References, call graph, appropriate logging | List of dependent modules/features |
| Who writes it? | Setters, direct assignments, **set/delete/push**, callbacks | Owner of mutation rights or lack thereof |
| What is its lifetime scope? | DI scope, module cache, process/worker, session | Process-wide, request-scoped, tenant-scoped, instance-scoped |
| Are there dynamic callers? | Plugins, reflection, config, framework hooks | Dependencies static analysis might miss |
| When does the value change? | Deployment time, user actions, cron, callbacks | State flow, triggers, and interleaving possibilities |
| Which contracts rely on it? | Tests, API docs, persisted data, external consumers | Inputs, outputs, errors, side effects to preserve |

For a variable with many readers, simply renaming or moving it only changes source location; **it does not automatically make the dependency explicit** if everyone still reads via **GlobalContext.get()**.

## 5. Running Example: Checkout Fee Depending on a Global Variable

This example uses TypeScript and a hypothetical shipping fee policy. The **zone** choice belongs to an order, yet legacy code stores it at module level. The initial goal is to make the dependency explicit in the calculation while **preserving the old API as long as consumers still depend on it**, before migrating new callers to the global-free call style.

### 5.1. Existing Contract to Document

Assume callers rely on the following points:

1. **Cart** has **subtotalVnd** as a non-negative safe integer; **zone** is **"CITY"** or **"REMOTE"**.
2. Upon module initialization, the default zone is **"CITY"**.
3. **setSelectedZone(zone)** stores the zone used for subsequent **checkoutTotal(cart)** calls within the **same module instance**.
4. For **CITY** with **subtotalVnd >= 500_000**, the shipping fee is **0**.
5. CITY below the threshold incurs a **30,000 VND** fee; REMOTE incurs a **55,000 VND** fee for any subtotal in the stated range.
6. **checkoutTotal** returns **subtotalVnd + shippingFeeVnd**, does not mutate **cart**, performs no I/O, and throws no error on valid inputs.
7. The setter, checkout function, and data types form the current public API. No consumers use reflection or internal private state names.

This is an **illustrative contract**, not a real pricing table. The key point is that using the setter as shared state is **observable by callers**. Removing the setter or altering semantics unilaterally constitutes a **contract change**, even when we recognize risks in the legacy design.

### 5.2. Before Refactoring — Module-Level Variable Read Implicitly

~~~ts
// checkout.ts — before version
export type ShippingZone = "CITY" | "REMOTE";

export type Cart = Readonly<{
  subtotalVnd: number;
}>;

let selectedZone: ShippingZone = "CITY";

export function setSelectedZone(zone: ShippingZone): void {
  selectedZone = zone;
}

export function checkoutTotal(cart: Cart): number {
  let shippingFeeVnd: number;

  if (selectedZone === "CITY" && cart.subtotalVnd >= 500_000) {
    shippingFeeVnd = 0;
  } else {
    shippingFeeVnd = selectedZone === "REMOTE" ? 55_000 : 30_000;
  }

  return cart.subtotalVnd + shippingFeeVnd;
}
~~~

From the signature **checkoutTotal(cart)**, there is no way to tell that the function needs **selectedZone**. The same cart can produce two different totals depending on prior **setSelectedZone** calls. If an HTTP handler uses the setter to store a request's zone, another request in the same process can overwrite the value.

### 5.3. A Wrong "Cleanup" Change: Deleting the Setter Immediately

~~~ts
// INCOMPATIBLE if legacy consumers still call setSelectedZone().
export function checkoutTotal(cart: Cart): number {
  return cart.subtotalVnd >= 500_000
    ? cart.subtotalVnd
    : cart.subtotalVnd + 30_000;
}
~~~

The code is shorter, yet it **dropped REMOTE**, dropped existing configurability, and deleted the setter API. This is not a refactoring that preserves the prior version's contract.

### 5.4. After Refactoring — Separating Pure Calculation, Maintaining the Legacy Adapter

The **ShippingZone** and **Cart** types remain unchanged. We introduce a new function taking the zone explicitly while keeping the old API at a transition boundary:

~~~ts
// checkout.ts — after version
export type ShippingZone = "CITY" | "REMOTE";

export type Cart = Readonly<{
  subtotalVnd: number;
}>;

/**
 * Explicit-dependency calculation: zone is chosen by the caller.
 * Does not read or write global state.
 */
export function checkoutTotalFor(
  cart: Cart,
  zone: ShippingZone
): number {
  let shippingFeeVnd: number;

  if (zone === "CITY" && cart.subtotalVnd >= 500_000) {
    shippingFeeVnd = 0;
  } else {
    shippingFeeVnd = zone === "REMOTE" ? 55_000 : 30_000;
  }

  return cart.subtotalVnd + shippingFeeVnd;
}

// Kept only at the compatibility boundary for callers still using the legacy API.
let selectedZone: ShippingZone = "CITY";

export function setSelectedZone(zone: ShippingZone): void {
  selectedZone = zone;
}

export function checkoutTotal(cart: Cart): number {
  return checkoutTotalFor(cart, selectedZone);
}
~~~

**What improved?**

- **checkoutTotalFor(cart, zone)** makes all business data determining the result explicit; new callers do not need to read or mutate a module variable.
- The fee calculation logic lives in one place, avoiding duplicating two expressions with the same policy.
- The existence scope of **selectedZone** is isolated to the compatibility adapter; the pure calculation knows nothing about it.

**What remains unresolved?** Callers continuing to use **setSelectedZone + checkoutTotal** can still interfere with each other. This refactoring **does not fully eliminate cross-request state leakage risk**; it creates a hidden-dependency-free path for new callers while preserving old behavior during transition. Dropping the setter and removing global state requires verifying consumers, planning API migration, and executing it separately.

### 5.5. New Usage Expresses Order Scope Accurately

~~~ts
const cart: Cart = { subtotalVnd: 500_000 };

const cityTotal = checkoutTotalFor(cart, "CITY");     // 500000
const remoteTotal = checkoutTotalFor(cart, "REMOTE"); // 555000
~~~

Each call carries its own **zone**. A prior call using REMOTE does not silently turn the next call into REMOTE. This is the benefit of explicit dependencies in a calculation that inherently needs no persistent state.

### 5.6. Before-and-After Contract Tests

In Vitest, keep the same tests for the legacy signature and test the new function separately:

~~~ts
import {
  beforeEach,
  describe,
  expect,
  it,
} from "vitest";
import {
  checkoutTotal,
  checkoutTotalFor,
  setSelectedZone,
  type Cart,
} from "./checkout";

describe("legacy checkout contract", () => {
  beforeEach(() => {
    // Reset shared state so every test starts in a known state.
    setSelectedZone("CITY");
  });

  it("preserves CITY default and inclusive threshold", () => {
    expect(checkoutTotal({ subtotalVnd: 499_999 })).toBe(529_999);
    expect(checkoutTotal({ subtotalVnd: 500_000 })).toBe(500_000);
  });

  it("preserves setter semantics for legacy callers", () => {
    setSelectedZone("REMOTE");
    expect(checkoutTotal({ subtotalVnd: 500_000 })).toBe(555_000);
    expect(checkoutTotal({ subtotalVnd: 100_000 })).toBe(155_000);
  });
});

describe("explicit checkout dependency", () => {
  it("is unaffected by the global setter", () => {
    const cart: Cart = Object.freeze({ subtotalVnd: 500_000 });
    const cityBefore = checkoutTotalFor(cart, "CITY");
    setSelectedZone("REMOTE");
    const cityAfter = checkoutTotalFor(cart, "CITY");

    expect(cityBefore).toBe(500_000);
    expect(cityAfter).toBe(500_000);
    expect(checkoutTotalFor(cart, "REMOTE")).toBe(555_000);
    expect(cart.subtotalVnd).toBe(500_000);
  });

  it("verifies fee below threshold and in REMOTE", () => {
    expect(checkoutTotalFor(
      { subtotalVnd: 499_999 },
      "CITY"
    )).toBe(529_999);
    expect(checkoutTotalFor(
      { subtotalVnd: 499_999 },
      "REMOTE"
    )).toBe(554_999);
  });
});
~~~

**Note on testing with global state:** **beforeEach** helps isolate sequential tests within one suite, yet it does not solve **concurrent** tests, separate test suites, or other processes mutating the same state simultaneously. In a real project, check test runner configuration, module isolation, and call paths sharing an instance; do not use passing tests on the pure function to claim the legacy adapter is multi-request safe.

### 5.7. Bug Fixes Differ from Refactoring

If the actual requirement is that **each user's zone must be independent**, the legacy code has a design bug. Migrating all HTTP handlers to **checkoutTotalFor(cart, request.zone)** is a necessary change, yet it may cause flows previously relying on the setter to return different results. User scope, contracts, and tests must be verified; removing the setter is an intentional **migration/bug fix** step, not something to hide inside a pure "structural cleanup" PR.

## 6. Singleton and Dependency Injection: Where Do They Differ?

**Dependency Injection (DI)** lets a component receive collaborators from outside instead of locating them itself. However, **DI does not automatically eliminate Global Data**: if the container always injects the same mutable object holding **currentTenant**, requests can still share improperly scoped state.

~~~ts
interface ShippingRules {
  feeVnd(subtotalVnd: number, zone: ShippingZone): number;
}

class CheckoutService {
  constructor(private readonly rules: ShippingRules) {}

  total(cart: Cart, zone: ShippingZone): number {
    return cart.subtotalVnd
      + this.rules.feeVnd(cart.subtotalVnd, zone);
  }
}
~~~

A **ShippingRules** contract can be useful when there are multiple real implementations or a boundary needs swapping. If there is only a simple pure calculation, passing a function or a **zone** parameter directly may suffice; creating an interface merely to increase pattern count is unnecessary.

| Dependency Scope | Appropriate Example | Risk If Misused |
| --- | --- | --- |
| **Application singleton** | Immutable config, connection client designed for safe sharing | Putting request/tenant-specific data into the same instance |
| **Request-scoped** | User identity and permissions specific to a request | Extending lifetime or storing references into another job |
| **Tenant-scoped** | Policy explicitly defined per tenant | Missing tenant key or caching with the wrong scope |
| **Transient/per-operation** | Calculator with per-calculation state | Allocating expensive objects unnecessarily |

A **service locator** such as **GlobalServices.get("pricing")** usually preserves hidden dependencies: the constructor signature does not reveal what the service needs. DI via constructor or parameters makes dependency relationships easier to read and swap in tests, provided the scope is chosen properly.

### Do Not Create a New GodContext

~~~ts
type EverythingContext = {
  tenantId: string;
  currentUserId: string;
  logger: unknown;
  database: unknown;
  shippingZone: ShippingZone;
  paymentGateway: unknown;
};

function calculateShipping(cart: Cart, context: EverythingContext) {
  // The function only needs context.shippingZone.
  return checkoutTotalFor(cart, context.shippingZone);
}
~~~

**calculateShipping** only needs **zone**, yet it depends on a type holding the database, payments, and user as well. Replacing **GlobalState** with an object named **Context** and passing it everywhere may simply convert hidden dependencies into an overly broad dependency. **Pass only the data the function actually needs.**

## 7. Environment, Time, and Randomness Dependencies

A function may use no mutable global variable yet still have implicit input sources.

~~~ts
function isPromotionActive(expiresAtMs: number): boolean {
  return Date.now() < expiresAtMs;
}
~~~

The result depends on **when the call happens**, so tests using real time can fail right at the boundary. We can separate the dependency:

~~~ts
function isPromotionActiveAt(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs < expiresAtMs;
}

function isPromotionActive(expiresAtMs: number): boolean {
  return isPromotionActiveAt(expiresAtMs, Date.now());
}
~~~

Just like the checkout example, the old API is preserved while the new function can be tested right at the **nowMs === expiresAtMs** boundary. If callers rely on reading the clock at the exact moment of invocation, the adapter preserves that semantic.

Similar dependencies:

- **Math.random()**: tests and allocation logic may need an injected random source for reproducibility; do not hardcode a fixed seed in production if security requirements apply.
- **process.env**: can be read and normalized at startup, then passed as immutable configuration to components. However, if the current contract expects runtime re-reading of env vars, switching to a startup snapshot can change behavior.
- **Global logger/metrics**: can have a legitimate application-wide scope. Verify whether the logger stores mutable request data and how context is safely attached.
- **Default locale/time zone**: may come from the runtime/OS. If logic requires environment-independent results, specify locale and time zone explicitly and verify serialization contracts.

**Separating dependencies does not always require creating an interface.** A **nowMs: number** parameter is clear enough for a pure function. When multiple operations need the same clock, a **Clock** can be a meaningful abstraction if the need is verified.

## 8. Global State in Asynchronous Processing: Dangerous Interleaving Order

Within a JavaScript event loop, synchronous code blocks execute in deterministic order. Across **await** points, however, multiple handlers can interleave. A module variable used to store the current tenant is risky:

~~~ts
let currentTenantId = "";

async function loadForTenantUnsafe(
  tenantId: string,
  pause: () => Promise<void>
): Promise<string> {
  currentTenantId = tenantId;
  await pause();
  return currentTenantId;
}
~~~

If operation A sets **TENANT-A**, pauses, and then operation B sets **TENANT-B** before A resumes, A may return **TENANT-B**. This is a form of **interleaving**; two CPUs do not need to write the same variable at the exact same instant.

Replace it with per-call data:

~~~ts
async function loadForTenant(
  tenantId: string,
  pause: () => Promise<void>
): Promise<string> {
  await pause();
  return tenantId;
}
~~~

The new snippet illustrates removing the state-leakage path. If the legacy public API allowed setting/getting currentTenant, replacing it is a **behavior/design change that requires a separate plan**; do not assume the two functions are equivalent for every caller.

### Is Async-Flow Context the Solution?

Runtimes offer *request-local* or *async-local context* mechanisms, such as **AsyncLocalStorage** in Node.js. They can be appropriate for propagating a **trace ID**, logging metadata, or request data across layers without adding a parameter to every function. Yet this remains an **ambient context**: readers must know where it is established, when its lifetime ends, which callbacks retain context, and how tests isolate it.

Do not assume request-local storage alone makes authorization or tenant isolation safe. For high-risk decisions, verify the identity source, trust boundaries, and ensure the context genuinely belongs to the active request.

### Global State and Atomicity

Even if a global variable is replaced with an immutable object, two requests can still read the same inventory count before writing. **In-memory immutability does not automatically create atomic transactions** over a database, distributed cache, or multiple processes. When the problem is concurrent read–modify–write, appropriate mechanisms like conditional updates, transactions, version checks, or locking are required; that is a separate problem from making dependencies explicit.

## 9. When Is Keeping Application-Wide Shared Data Reasonable?

Some data needs broad scope due to the nature of the requirement:

| Case | Acceptable When | What to Protect |
| --- | --- | --- |
| **Domain constants** | Value is genuinely shared and unchanged within a published release | Clear names/units; do not share one constant between two independent policies |
| **Startup configuration** | Single configuration source, clear load time and process scope | Validation, defaults, reload strategy, and secrets |
| **Connections/connection pools** | Client is designed for sharing, lifecycle is centrally managed | Thread safety, cleanup, no direct user data attached |
| **Shared caches** | Keys express full scope and invalidation rules exist | Stale data, tenant isolation, memory, concurrency |
| **Metrics registries** | Counters/aggregators are designed for concurrent component writes | Labels, accuracy, and avoiding sensitive information |
| **Read-only lookup tables** | Unchanged over the required lifecycle | True runtime immutability, versioning rules |
| **Feature flag services** | Clear owner, distribution/refresh mechanism, and fallback | Per-tenant/user flags must be evaluated against the right context |

A **shared** variable does not always have to be **publicly writable**. Many callers can be allowed to read an immutable snapshot, while updates are centralized under a clear owner.

Example:

~~~ts
const internalConfig = Object.freeze({
  maxCartItems: 100,
  defaultZone: "CITY" as ShippingZone,
});

export function getDefaultZone(): ShippingZone {
  return internalConfig.defaultZone;
}
~~~

Here, the code exposes only a query accessor for the module's immutable config. Yet **Object.freeze()** is shallow on plain objects; if the config contains nested objects or arrays, verify appropriate protection mechanisms. There is no need to wrap every constant in a class if primitives and naming are already clear.

## 10. Tools and Evidence for Detecting Hidden Dependencies

### 10.1. Finding Static References and Write Sites

In a TypeScript project, screening can include searching for **export let**, **static** fields, singletons, **process.env**, config module imports, setter calls, and service locators.

**Illustrative** commands, not actual output from a repository:

~~~bash
rg -n "export let|static .*=" src
rg -n "process\.env|globalThis|window\." src
rg -n "getInstance\(|GlobalServices|getService\(" src
rg -n "currentTenant|selectedZone|setSelectedZone" src
~~~

Combine **Find References**, call graphs, and config string searches if the runtime uses reflection/DI. Grep rules can miss factories, aliases, dynamic imports, or framework hooks; they only produce **candidates for investigation**.

### 10.2. Properly Scoped Runtime Observation

Add logs/metrics at critical write sites or inside owner-controlled update APIs, recording **non-sensitive** details such as change type, config version, and sanitized request context. Check whether two requests or two tests share the same instance.

Do not log secrets, tokens, user identifiers, or private data merely to investigate a singleton. Adding observability must also account for performance and data access boundaries.

### 10.3. Using Tests to Falsify Hypotheses

Hypothesis: **checkoutTotal** is affected by the zone stored in the module. Call it with the same cart before and after **setSelectedZone**. If the result changes per the legacy specification, you have evidence of a hidden dependency.

Counter-hypothesis: **checkoutTotalFor** does not depend on the setter. Mutate the setter between two calls with the same **cart** and **zone**; the result must remain identical within valid input domains.

### 10.4. Do Not Treat Green Tests as Sufficient Proof

Single-threaded tests may miss race conditions. Single-process tests do not prove multi-process behavior. Not all out-of-repo consumers can be found by code search alone. Combine API documentation, deployment configs, observability data, and domain owners.

## 11. Safe Refactoring Steps

1. **Describe the concrete risk.** For example, "request B's zone alters request A's fee" rather than "there is a global variable."
2. **Identify owner and scope.** Does the value belong to a request, tenant, session, process, or whole cluster? Who is allowed to change it?
3. **Map all read/write paths.** Include imports, getters, setters, callbacks, registries, jobs, historical data, and out-of-repo consumers.
4. **Document the current contract.** Default values, update timing, results, errors, side-effect ordering, public API, and lifecycle.
5. **Establish tests/observability.** Baseline tests for the legacy API, critical error paths, ordering tests, and scope checks where needed.
6. **Separate computation from state.** Extract Function receiving only necessary parameters; keep logic in one place. Do not create a massive **EverythingContext**.
7. **Keep compatibility adapters while legacy callers exist.** Isolate global access to a narrow boundary; expose an explicit-dependency API for new callers.
8. **Migrate callers according to plan.** Update handlers/workers to pass per-request data; verify published versions and deprecation conditions for the old API.
9. **Verify and monitor.** Run unit/contract/integration tests in realistic environments; measure state-leak errors, reset counts, and migration cost.
10. **Re-evaluate abstractions.** Add DI containers, request scopes, or policy interfaces only when they serve a verified boundary.

Decision diagram:

~~~text
Wide-scope data spotted
             |
             v
Who reads, who writes, what scope?
             |
             v
Hidden dependency / wrong-scope sharing?
         /                \
       No yet             Yes
        |                  |
Record evidence     Document contract + tests
/ observe more             |
                           v
                  Make dependency explicit
                           |
                           v
                 Keep adapter if needed
                           |
                           v
                   Tests and migration
~~~

**Key takeaway:** changing an API from implicit to explicit dependencies can be a design improvement, yet you still must separate **refactoring that preserves current behavior** from **behavior changes aimed at fixing state-sharing bugs**.

## 12. Connection to the Five Code Smells in This Module

| Code Smell | Symptom Related to Global Data | Technique to Consider After Verification |
| --- | --- | --- |
| **Long Method** | A long function reads config, mutates singletons, performs I/O, and computes results | Extract Function to separate pure calculation, make dependencies explicit, preserve side-effect order |
| **Large Class** | An **AppManager** holds app-wide state from coupons to tenants and loggers | Identify responsibility/scope groups; Extract Class when invariants are independent |
| **Duplicate Code** | Multiple modules read/duplicate the same rules from globals or recompute them | Place policy source on the right owner; do not merge two independent policies just because their names look similar |
| **Feature Envy** | A service repeatedly reads and mutates fields of **GlobalContext** | Move Method or encapsulate behavior where the invariant lives, if contracts allow |
| **Shotgun Surgery** | Changing global config structure forces edits across many modules and tests | Create stable read/write APIs, reduce coupling to internal structure, run verified migrations |

Global Data and Mutable Data often appear together but do not overlap completely. An immutable singleton may cause no state-mutation bugs; a mutable object private to one request is not global. Choose techniques based on the **verified root cause**, not the smell's name.

## 13. Common Mistakes When Handling Global Data

**Deleting a singleton without checking out-of-repo consumers.** Frameworks, plugins, or published libraries may rely on the instance's name and lifecycle. Find References is insufficient to prove non-use.

**Turning every global into a single Context object.** If a helper only needs zone yet must accept a container with database, logger, and user, coupling remains high and intent remains obscured.

**Adopting DI and assuming shared state is gone.** A mutable singleton injected via constructor is still shared mutable state; choose the right scope and protect write access.

**Reading env config once without checking the contract.** If legacy logic was designed to reflect runtime config changes, caching values at startup can alter behavior.

**Freezing config and assuming full protection.** **Object.freeze** is shallow; nested data or specialized objects need different mechanisms. Nor does it solve atomic database updates.

**Keeping per-user state in module variables.** Requests can share an instance and read out-of-scope data. Even if single-run tests pass, this is an urgent data-boundary risk to investigate.

**Mixing bug fixes with refactoring.** If removing a setter changes legacy consumer behavior, document it as a migration or contract change rather than just "cleaned up global."

**Trying to make every function pure.** Logging, metrics, caching, and I/O require managing side effects. What matters is **clear boundaries**; not everything must be stateless.

**Counting global variables as the sole KPI.** One dangerous global variable can cause more bugs than dozens of read-only constants. Measure write access, sharing scope, and practical change risk instead.

## 14. Practice Scenarios

### Scenario A — Request A Receives Request B's Coupon

An application uses a singleton **CheckoutContext.currentCoupon**. Request A calls **setCoupon("SAVE10")** and awaits cart loading; request B calls **setCoupon("NONE")**; A resumes fee calculation and gets no discount.

**Question:** Does the risk lie in pricing logic or state scope? What are the two priority diagnostic steps?

**Hint:** Start by determining whether **currentCoupon** is stored on a shared instance across the two requests and whether mutations can interleave across **await**. Confirm with an order-controlled test. If coupon belongs to a request, pass it explicitly to the calculation or use an appropriate request-scoped context. Manage legacy contract changes separately.

### Scenario B — Read-Only Global Configuration Variable

An application has an immutable constant table **TAX_CATEGORY_CODES** used across many services. A reviewer states all global data is bad and demands passing the table into every class constructor.

**Question:** Is there sufficient justification?

**Hint:** Not yet. Check whether the table is truly immutable, shares a single specification source, matches usage scope, and could vary by tenant. If it is a shared domain constant, passing it through many constructors may just add overhead. Broad scope alone is not enough to declare a code smell.

### Scenario C — Order-Dependent Test Failures

Test A changes **settings.mode = "EXPERIMENT"** without resetting. Test B checks default mode only; it passes alone but fails when run after A.

**Question:** How can this be detected and prevented?

**Hint:** Inspect module lifecycle, settings write sites, and reset/test isolation options. On the design side, avoid letting tests mutate shared config or inject config into the component under test. Changing test setup alone only treats symptoms if production also allows uncontrolled writes.

### Scenario D — Service Locator Hiding Dependencies

Function **createInvoice(order)** fetches **GlobalServices.get("exchangeRate")**, **GlobalServices.get("database")**, and **GlobalServices.get("mailer")**. Unit tests must spin up the whole container just to test currency conversion.

**Question:** How do you reduce hidden dependencies without creating a GodContext?

**Hint:** Separate the pure calculation taking exchange rate and amount from the I/O orchestrator receiving needed collaborators. Inject them via constructor or pass explicit parameters per task. Keep an adapter if the public API still requires the service locator during transition.

### Scenario E — Per-Tenant Cache

A singleton cache stores **productPricesBySku[sku]**. Two tenants share SKU **P-1** with different pricing policies; one tenant's price is occasionally returned to the other.

**Question:** Is the singleton cache the sole root cause?

**Hint:** The primary risk is that the **cache key does not represent the full data scope**; a shared cache can still be suitable if keys include tenant and required policy version, access permissions are enforced, and invalidation is clear. Switching the cache to request scope is an option but may increase load. Verify data contracts and security.

### Scenario F — Clocks and Reproducibility

Function **isExpired(expiryMs)** uses **Date.now()**, and tests occasionally fail right at expiration time. The team wants to pass the clock as a parameter.

**Question:** Is this a fully compatible change?

**Hint:** You can create **isExpiredAt(expiryMs, nowMs)** for pure testing and keep wrapper **isExpired** calling **Date.now()** while legacy consumers remain. If clock-read timing or **< / <=** boundary policy changes, verify the contract separately.

## 15. Pre-Refactoring Global Data Checklist

1. **Concept:** Does this value genuinely belong to application, process, tenant, request, or per-calculation scope?
2. **Source of truth:** Where is it initialized, what is its default, and does it need runtime refresh?
3. **Reads/writes:** Which modules and consumers read or mutate it? Are there dynamic call paths or external packages?
4. **Ownership:** Who is allowed to mutate it, and are update APIs and invariants protected?
5. **Hidden dependencies:** Do function/constructor signatures hide variables, env vars, clocks, or service locators?
6. **Shared state:** Is there risk of interleaving across **await**, processes, workers, or tenants?
7. **Contracts:** Are defaults, call order, outputs, errors, side effects, and legacy APIs preserved?
8. **Strategy:** Explicit parameters, constructor DI, request scope, compatibility facade, or properly scoped cache keys?
9. **Testing:** Are there legacy API tests, explicit API tests, scope/interleaving tests, and integration tests where needed?
10. **Effectiveness:** Does the refactoring reduce confusion, test-order dependence, and ripple-change risk?
11. **Cost:** Did we accidentally introduce a GodContext, premature generic framework, or significant memory/latency overhead?
12. **Migration:** If a contract change is required, do we have a consumer inventory, migration schedule, deprecation, and rollback plan?

## Key Takeaways

- **Global Data is a signal to investigate sharing scope and write permissions**, not a blanket condemnation of every constant or singleton.
- **Hidden dependencies cause a function's result to change due to state invisible in its signature.** Trace sources, callers, and update timing.
- **Moving dependencies to explicit parameters or collaborators** usually makes code easier to understand and test; however, DI containers or broad Context objects do not automatically guarantee safe state.
- **Behavior-preserving refactoring can keep legacy global adapters during transition.** Fully removing old APIs and fixing cross-request state leaks are contract-changing decisions that must be verified separately.
- **Use context, boundary tests, operational evidence, and maintainability metrics** to choose sound state boundaries instead of mechanically deleting or wrapping every global.

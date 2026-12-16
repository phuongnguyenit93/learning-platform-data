# Evaluating Initialization-Order and Test-Execution-Order Dependencies

A test passes when run alone, yet fails when run after another test. A service works when booted via entry point A, yet throws an error when modules are imported via entry point B. Customer A's order receives customer B's shipping threshold even though both requests passed the right amounts. These symptoms can all stem from **shared state with an uncontrolled lifecycle and setup order**.

In the **Global Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson focuses on **evaluating initialization-order and test-execution-order dependencies**. We learn how to detect *temporal coupling*, trace global data, reproduce failures, and replace them with verifiable initialization/configuration boundaries. The module's approach is to identify code smells—such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*—using **context, tests, and evidence**, then choose fitting refactorings rather than making mechanical edits.

**After this lesson**, learners can distinguish global mutable state from shared constants, pinpoint order dependencies, design tests that reveal state leakage, identify the limits of module/mock reset tools, and implement dependency injection or isolated contexts while preserving business behavior.

## 1. When Does Global Data Become a Code Smell?

**Global Data** is data accessible from many places without being passed through ordinary calls: module-scoped variables, singletons, registries, shared caches, properties on `globalThis`, static class state, or process configuration. Some such data is essential; problems arise when **many callers can read/write it while ownership and valid-state windows are unclear**.

```ts
// pricing-state.ts: illustrative situation to investigate
export let freeShippingThresholdVnd = 500_000;

export function configureThreshold(value: number): void {
  freeShippingThresholdVnd = value;
}

export function shippingFeeVnd(amountAfterDiscountVnd: number): number {
  return amountAfterDiscountVnd >= freeShippingThresholdVnd
    ? 0
    : 30_000;
}
```

The signature `shippingFeeVnd(amount)` shows only the amount, yet the result also depends on a **mutable module variable**. Two calls with the same `400_000` can return `30_000` or `0` depending on whether someone called `configureThreshold` beforehand. **Execution order becomes a hidden parameter.**

### Four Cases to Distinguish

| Case | Is It Global Data? | Risk to Examine |
| --- | --- | --- |
| `const VND_MINOR_UNITS = 1` or an immutable rule table with no per-request data | Module-shared data | Usually not a smell just because many places import it. |
| A `let currentPolicy` variable with a public setter used across requests | Mutable global state | One request can affect another; tests can leak state. |
| A singleton holding a connection pool with clear lifecycle, created at bootstrap | Shared resource | Needs init, shutdown, error, and concurrency management; not necessarily forbidden. |
| A shared cache keyed by tenant/user | Data persisted across calls | Needs proper cache keys, invalidation, ownership, and data bounds. |

**Do not use "global" as a sufficient label for guilt.** A read-only configuration object built once from a validated source before serving requests can be completely reasonable. Conversely, a variable inside a private module with a public setter can cause tight coupling even if it is not attached to `globalThis`.

## 2. Two Forms of Order Dependence to Investigate

### 2.1. Initialization-Order Dependence

A component works properly only if another configuration or initialization step ran beforehand:

```ts
let taxRatePercent: number | undefined;

export function initializeTax(rate: number): void {
  taxRatePercent = rate;
}

export function calculateTaxVnd(amountVnd: number): number {
  if (taxRatePercent === undefined) {
    throw new Error("Tax has not been initialized");
  }
  return Math.floor(amountVnd * taxRatePercent / 100);
}
```

`calculateTaxVnd(100_000)` appears to take one parameter, yet actually requires `initializeTax(...)` to run first. This precondition is **absent from the signature**. If a test imports the module and calls the function directly, or the app boots multiple entry points with differing sequences, errors appear.

A temporal dependency is not always wrong: **a server must connect to its database before accepting requests** is a valid requirement. The code smell lies in **initialization preconditions being hidden, hard to control, and hard to verify**, not in having a startup order.

### 2.2. Test-Execution-Order Dependence

One test leaves mutations in state shared with another test. Consequently, outcomes depend on ordering, parallel execution, module isolation level, or how the test runner reuses processes.

```ts
// pricing-state.spec.ts — example of flawed test design
import { expect, it } from "vitest";
import { configureThreshold, shippingFeeVnd } from "./pricing-state";

it("special promotion free from 300,000 VND", () => {
  configureThreshold(300_000);
  expect(shippingFeeVnd(400_000)).toBe(0);
});

it("default policy charges below 500,000 VND", () => {
  expect(shippingFeeVnd(400_000)).toBe(30_000);
});
```

If both tests share the same module instance and run in the order written, the first test **changes the global threshold to 300,000 VND**, and the second receives `0` and fails. Running the second test **alone** on fresh state may pass. Reversing the test order in an appropriate sequential environment may let both pass. This is **test-order dependence**, not proof that the fee function is wrong in all contexts.

**Note on test runners:** never assume all Vitest test files always share one module instance or always run in file order; runners may isolate workers, use different pools, and schedule differently. The example illustrates **when state is actually shared**. What must be proven in a real project is *the concrete sharing scope*.

## 3. Running Case: Shared Shipping Fee Policy

Suppose a store calculates standard shipping fees in integer **VND**:

1. Amounts after discount at or above the **free threshold** have fee **0 VND**.
2. Below the threshold, the flat fee is **30,000 VND**.
3. The default threshold is **500,000 VND**. A partner store has a **300,000 VND** policy.
4. Every request must use **that specific store's policy**; quoting must not alter another request's policy.
5. Inputs are validated at the boundary: amounts and thresholds are non-negative integers within `Number.isSafeInteger`.

### 3.1. Problematic Design: Mutating Policy Before Calculation

```ts
// shipping-global.ts
type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

let activePolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

export function configureShippingPolicy(policy: ShippingPolicy): void {
  activePolicy = policy;
}

export function quoteShippingFeeVnd(afterDiscountVnd: number): number {
  return afterDiscountVnd >= activePolicy.freeThresholdVnd
    ? 0
    : activePolicy.standardFeeVnd;
}
```

A caller might write:

```ts
async function quoteForPartner(amountVnd: number): Promise<number> {
  configureShippingPolicy({
    freeThresholdVnd: 300_000,
    standardFeeVnd: 30_000,
  });
  return quoteShippingFeeVnd(amountVnd);
}
```

This looks like "configure once then use," yet `activePolicy` is **shared module state**. Another request can swap the policy before the first request's call finishes, especially if real business flows include `await`, callbacks, or async steps. Even if the illustrative `quoteForPartner` has no `await` between the two calls, the policy **persists after the request ends** and affects later callers.

### 3.2. Reproducing the Leak Without Parallelism

```ts
configureShippingPolicy({
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
});

console.log(quoteShippingFeeVnd(400_000)); // 0 (partner)

// The next caller expects the default 500,000 VND policy
// but does not call configureShippingPolicy.
console.log(quoteShippingFeeVnd(400_000)); // 0, instead of 30_000
```

Even a purely sequential process can expose the bug: the later request **inherits** the earlier request's configuration. With concurrent requests, mutations can also interleave between steps.

### 3.3. Root Cause: Dependencies and Lifetimes Missing from Signatures

| Needed to Compute Fee | Visible in `quoteShippingFeeVnd(afterDiscountVnd)`? | Consequence |
| --- | --- | --- |
| Discounted amount | Yes | Caller can supply it properly. |
| Free threshold | **No** | Determined by whichever setter ran earlier. |
| Standard fee | **No** | Can be overwritten by other callers. |
| Which store owns the policy | **No** | Hard to prove request A doesn't use B's config. |
| Initialization timing/method | **No** | Tests and runtime can depend on call order. |

This is not just "a suspicious `let` variable." It is a **contract missing required inputs** and **unencapsulated write access to shared state**.

## 4. Verified Refactoring: Passing Policy Explicitly

For a pure calculation, the simple direction is passing `ShippingPolicy` into the function or creating a **dedicated calculator per context**. What matters is that requests do not mutate a module variable to select a policy.

### 4.1. A Pure Function with Explicit Dependencies

```ts
export type ShippingPolicy = Readonly<{
  freeThresholdVnd: number;
  standardFeeVnd: number;
}>;

export function quoteShippingFeeVnd(
  afterDiscountVnd: number,
  policy: ShippingPolicy
): number {
  return afterDiscountVnd >= policy.freeThresholdVnd
    ? 0
    : policy.standardFeeVnd;
}
```

Callers must select the policy:

```ts
const defaultPolicy: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

const partnerPolicy: ShippingPolicy = {
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
};

quoteShippingFeeVnd(400_000, defaultPolicy); // 30_000
quoteShippingFeeVnd(400_000, partnerPolicy); // 0
quoteShippingFeeVnd(400_000, defaultPolicy); // 30_000
```

Each request's policy is **visible at the caller**. Two calls with the same amount but different policies are expected to return different results; two calls with the **same input pair** return identical results because the function retains no external state.

### 4.2. Many Calls with One Policy: Dedicated Calculator

If a quoting flow makes repeated calls with the same policy, use a factory to **hold a stable dependency per instance** while still avoiding mutable module state:

```ts
export function createShippingCalculator(policy: ShippingPolicy) {
  const frozenPolicy: ShippingPolicy = {
    freeThresholdVnd: policy.freeThresholdVnd,
    standardFeeVnd: policy.standardFeeVnd,
  };

  return {
    quote(afterDiscountVnd: number): number {
      return quoteShippingFeeVnd(afterDiscountVnd, frozenPolicy);
    },
  };
}
```

The name `frozenPolicy` here means **a snapshot of two integers**, not that `Object.freeze` was called. Because both fields are primitives, copying them prevents the calculator from being affected if the original `policy` object is mutated via a mutable alias. If a policy contains nested objects or arrays, choose an appropriate snapshot/immutability level. TypeScript `Readonly` restricts writes only during typechecking, without runtime freezing.

```ts
const standard = createShippingCalculator(defaultPolicy);
const partner = createShippingCalculator(partnerPolicy);

standard.quote(400_000); // 30_000
partner.quote(400_000);  // 0
standard.quote(400_000); // 30_000, no leak from partner
```

Choose between the two forms based on callers; no complex dependency injection framework is needed for a pure function. If the app already uses a DI container, you can still register a **calculator in the proper scope**, provided request/tenant-dependent policies are not stored as a shared singleton across all tenants.

### 4.3. Order-Independent Tests

```ts
import { expect, it } from "vitest";
import {
  createShippingCalculator,
  quoteShippingFeeVnd,
} from "./shipping";

const standardPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
} as const;

const partnerPolicy = {
  freeThresholdVnd: 300_000,
  standardFeeVnd: 30_000,
} as const;

it("default policy charges below 500,000 VND", () => {
  expect(quoteShippingFeeVnd(400_000, standardPolicy)).toBe(30_000);
});

it("partner policy waives fee from 300,000 VND", () => {
  expect(quoteShippingFeeVnd(400_000, partnerPolicy)).toBe(0);
});

it("two calculators do not affect each other", () => {
  const standard = createShippingCalculator(standardPolicy);
  const partner = createShippingCalculator(partnerPolicy);

  expect(standard.quote(400_000)).toBe(30_000);
  expect(partner.quote(400_000)).toBe(0);
  expect(standard.quote(400_000)).toBe(30_000);
});

it("preserves exact threshold boundary rules", () => {
  expect(quoteShippingFeeVnd(499_999, standardPolicy)).toBe(30_000);
  expect(quoteShippingFeeVnd(500_000, standardPolicy)).toBe(0);
  expect(quoteShippingFeeVnd(500_001, standardPolicy)).toBe(0);
});
```

These tests use **self-contained fixtures**: no test relies on a prior test running to set a policy, and no test mutates shared config. When run in a different order or individually, outcomes stay the same.

**Do not claim all tests are independent just because these pass.** A layer calling a database, cache, or other singleton can still leak state. The goal of the example is isolating **fee policy** and making dependencies visible.

### 4.4. What If the Old API Is Already Public?

Changing `quoteShippingFeeVnd(amount)` to `quoteShippingFeeVnd(amount, policy)` is a **signature change** that can break consumers. For internal helpers, you can migrate callers together. For libraries or public APIs, plan compatibility, deprecation/versioning, or an owner-backed adapter while **avoiding recreating mutable global state** just to keep the old name.

If the default policy is **genuinely fixed for an application**, you can provide a read-only adapter:

```ts
const STANDARD_POLICY: ShippingPolicy = {
  freeThresholdVnd: 500_000,
  standardFeeVnd: 30_000,
};

export function quoteStandardShippingFeeVnd(amountVnd: number): number {
  return quoteShippingFeeVnd(amountVnd, STANDARD_POLICY);
}
```

The single-parameter call still yields deterministic results, yet **there is no longer a global setter for other requests to write into**. If the policy must vary at runtime or by tenant, a fixed adapter cannot fulfill that requirement; a clear policy-selection boundary is needed.

## 5. Initialization Order Can Also Fail at Module Import Time

Global state is not just setters. In Node.js applications, a module can **read environment variables when the module is evaluated**:

```ts
// config.ts — example prone to import-time coupling
export const freeThresholdVnd =
  Number(process.env.FREE_SHIPPING_THRESHOLD_VND ?? "500000");
```

If an entry point runs a **static import** of this module, and only invokes an env loader inside its module body **afterward**, the value is captured too early. In ESM, static imports are linked and evaluated as part of the module graph before executing the importing module's body; placing an init call below imports does not guarantee it runs before dependency evaluation.

The problem repeats in tests:

```ts
// Descriptive example, not a recommended test pattern.
import { freeThresholdVnd } from "./config";

process.env.FREE_SHIPPING_THRESHOLD_VND = "300000";
// freeThresholdVnd was already evaluated when config.ts ran earlier.
```

Assigning `process.env` after importing **does not automatically update** `const freeThresholdVnd`. If the initial value was `500_000`, the exported variable retains that value within the same module instance.

### 5.1. Explicit Initialization After Reading Configuration

Replace import-time env reads with a **parsing function taking explicit input**, initialized at bootstrap:

```ts
type EnvSnapshot = Readonly<{
  FREE_SHIPPING_THRESHOLD_VND?: string;
}>;

function parseShippingThresholdVnd(env: EnvSnapshot): number {
  const raw = env.FREE_SHIPPING_THRESHOLD_VND;
  const threshold = raw === undefined ? 500_000 : Number(raw);

  if (!Number.isSafeInteger(threshold) || threshold < 0) {
    throw new Error("Invalid shipping threshold");
  }
  return threshold;
}

function buildPolicy(env: EnvSnapshot): ShippingPolicy {
  return {
    freeThresholdVnd: parseShippingThresholdVnd(env),
    standardFeeVnd: 30_000,
  };
}
```

In the application, bootstrap loads configuration **before** calling `buildPolicy(...)`, creates the calculator, and only then serves requests. Consequently, tests can pass a fake environment into `buildPolicy({ FREE_SHIPPING_THRESHOLD_VND: "300000" })` without mutating process-wide `process.env`.

**Distinguish further:** if config is designed as an **immutable startup snapshot**, reading once is not wrong. The smell is **hidden read timing or uncontrolled required ordering**, causing tests and entry points to see differing values.

### 5.2. Do Not Confuse "Environment Variables" with "Request State"

Environment variables are **process-level** config, generally unsuitable for storing per-tenant thresholds or per-user data. To vary policies per request, read or resolve the policy from the request/store context and pass it into business functions. Do not turn `process.env` or a config singleton into a transport channel for request data.

## 6. Asynchronous Resource Initialization: Depending on `await`

A service may need a database connection or message gateway. That is a real dependency, yet initializing it into an unready global variable makes error paths unpredictable.

### 6.1. Error-Prone Design

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

let inventoryGateway: InventoryGateway | undefined;

export async function initializeInventory(
  connect: () => Promise<InventoryGateway>
): Promise<void> {
  inventoryGateway = await connect();
}

export async function reserveStock(
  sku: string,
  quantity: number
): Promise<void> {
  if (!inventoryGateway) {
    throw new Error("Inventory not ready");
  }
  await inventoryGateway.reserve(sku, quantity);
}
```

If bootstrap **calls `initializeInventory(connect)` without awaiting the Promise** and starts accepting requests, `reserveStock` can run before the gateway exists. A prior test that initialized successfully makes the next test pass, while running alone throws `Inventory not ready`.

A stopgap fix is ensuring startup `await initializeInventory(...)` completes before serving. This is necessary for the legacy design yet **still leaves lifecycle state hidden**. If multiple tests or apps in the same process need distinct gateways, the module variable can still leak.

### 6.2. Construct the Service After the Dependency Is Ready

```ts
type InventoryGateway = {
  reserve(sku: string, quantity: number): Promise<void>;
};

type InventoryService = {
  reserveStock(sku: string, quantity: number): Promise<void>;
};

function createInventoryService(
  gateway: InventoryGateway
): InventoryService {
  return {
    reserveStock(sku, quantity) {
      return gateway.reserve(sku, quantity);
    },
  };
}

async function bootstrapInventory(
  connect: () => Promise<InventoryGateway>
): Promise<InventoryService> {
  const gateway = await connect();
  return createInventoryService(gateway);
}
```

`bootstrapInventory` returns the service only after `connect` completes. Callers cannot obtain a valid `InventoryService` from this factory before the gateway is provided. Starting the server, managing shutdown/cleanup, and handling connection failures still belong to bootstrap; the example illustrates **initialization order encoded in object construction**.

### 6.3. Testing with Independent Fakes

```ts
import { expect, it, vi } from "vitest";

it("service uses its provided gateway", async () => {
  const reserve = vi.fn(async (_sku: string, _quantity: number) => {});
  const gateway: InventoryGateway = { reserve };
  const service = createInventoryService(gateway);

  await service.reserveStock("BOOK-01", 2);

  expect(reserve).toHaveBeenCalledOnce();
  expect(reserve).toHaveBeenCalledWith("BOOK-01", 2);
});

it("bootstrap awaits gateway creation before returning service", async () => {
  const reserve = vi.fn(async (_sku: string, _quantity: number) => {});
  const connect = vi.fn(async (): Promise<InventoryGateway> => ({
    reserve,
  }));

  const service = await bootstrapInventory(connect);
  await service.reserveStock("BOOK-02", 1);

  expect(connect).toHaveBeenCalledOnce();
  expect(reserve).toHaveBeenCalledWith("BOOK-02", 1);
});
```

The example assumes types/factories are exported when placed in a module file for tests to import. Both tests create **separate fakes**, needing neither a global initializer nor a previous test to connect first. With a real database, integration tests are still needed for connection lifecycle, transactions, retries, and shutdown per the application's contract.

## 7. Why Do Tests Pass Alone Yet Fail in the Suite?

There can be multiple causes beyond global data. Classify them to avoid fixing the wrong thing:

| Symptom | Hypothesis to Verify | Evidence to Gather |
| --- | --- | --- |
| Test B fails only after test A in the same worker | A writes module/global state without restoring it. | Observe before/after state; run group in different orders. |
| Fails only when multiple files run in parallel | External data is shared: database, cache, temp files, ports, test accounts. | Resource IDs, table/schema/cache keys, timestamps. |
| Fails on first run when importing module | Config or singleton read too early. | Module graph, bootstrap order, import-time side effects. |
| Passes in suite yet fails when run alone | Test relies on another initializer/fixture running beforehand by accident. | Run test standalone and check required setup/teardown. |
| Intermittent timing-related failures | Unawaited async init, timers, races, real system clock. | Deferred Promises, fake clocks, event-order traces. |
| Test B fails after a fake/mock is altered | Mocks/spies/timers not restored, or library caches mocked reference. | Mock restoration, stub scope, fixture setup. |
| Fails only under certain timezone/locale/env | Inconsistent env or locale reads at import/runtime. | Config snapshot, timezone, locale, random seed. |

An unstable test suite can stem from **shared global data**, or from external resources, concurrency, or clocks. **Do not immediately drop `vi.resetModules()` into every test** before pinpointing the dependency source.

### What Value Do Ordering Checks Have?

Where supported by the runner, you can try:

- Running the failing test **alone** and inside the **full suite**, recording pool/isolation/config settings.
- Changing execution order of suspect tests **within a confirmed state-sharing environment** to see which test pollutes state.
- Repeating the test in a fresh process vs. the same process.
- Capturing global state snapshots in `beforeEach`/`afterEach` (without logging sensitive data) to confirm writes.
- Using fake clocks or controllable Promises to force both async orders instead of relying on accidental timing.

**Note:** one reversed-order run succeeding only suggests a cause; you still need to locate **write sites, sharing scope, and contracts** before fixing.

## 8. Test Resets Are Cleanup, Not a Design Fix

In test environments, resetting configs, mocks, and resources may be necessary. Yet each technique has bounded scope.

| Technique | What It Can Help With | What Not to Misunderstand |
| --- | --- | --- |
| `beforeEach` builds fresh fixtures | Each test starts from expected data. | Does not clear all singletons or out-of-process resources. |
| `afterEach` restores modified config | Prevents later tests from inheriting setters. | Still problematic if a test aborts mid-way or a module already captured the old value. |
| `vi.restoreAllMocks()` | Restores spies/mocks managed by Vitest per supported mechanisms. | **Does not** reset application-authored module variables. |
| `vi.resetModules()` | Clears Vitest's module cache so subsequent dynamic imports re-evaluate. | **Does not** update existing static import bindings; does not clear `globalThis` or external resources. |
| `vi.stubEnv(...)` and `vi.unstubAllEnvs()` | Controls and restores stubbed environment variables in tests. | Does not alter `const` values already captured at module import time. |
| Per-test/worker DB/schema/cache | Isolates external data per test or worker. | Requires proper resource cleanup and handling under parallel runs. |

### Case Requiring Module Isolation When Testing Import-Time Behavior

If you genuinely need to test a **module meant to read config at import time**, use a dedicated test and dynamic import after setting up the environment:

```ts
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it("reads threshold at import time in test module", async () => {
  vi.stubEnv("FREE_SHIPPING_THRESHOLD_VND", "300000");
  vi.resetModules();

  // Dynamic import after stubbing; avoid static import at top of file.
  const config = await import("./config");
  expect(config.freeThresholdVnd).toBe(300_000);
});
```

This test exists to **prove import-time behavior**, not to recommend every module read config this way. Results depend on `config.ts` actually exporting `freeThresholdVnd` as shown in Section 5 and on how the runner executes the suite. If another module already holds a reference or wrapped the old value, resetting the module cache **does not update that object**.

For pure business logic, testing via **explicit config injection** remains simpler than juggling module caches and env vars on every test.

### Using `try/finally` or Teardown When Shared State Must Be Mutated

When dealing with legacy code that cannot be refactored immediately, manage lifetime temporarily:

```ts
const original = getCurrentPolicyForTest();
try {
  configureShippingPolicy(partnerPolicy);
  // Run relevant assertions.
} finally {
  configureShippingPolicy(original);
}
```

This is a **restoration sketch** using a hypothetical `getCurrentPolicyForTest` helper provided by controlled test utilities; it is not part of the Section 3 API. It prevents a test from leaving dirty state if assertions throw, yet **does not stop parallel tests from writing the same variable** or an async callback from running after restoration.

Therefore, **isolate shared state per test/worker** or redesign dependencies whenever practical; teardown does not replace sound ownership boundaries.

## 9. Import Cycles, Singletons, and Commonly Overlooked Cases

### 9.1. Module Dependency Cycles Can Cause Evaluation-Order Bugs

When modules A and B import each other, reading an export before a module finishes initializing can yield uninitialized values or access-timing errors (depending on module type, transpilation, and runtime). Do not "fix" this with a lucky import order in tests.

If errors appear only after changing import order, draw the **module dependency graph**, extract shared initialization to a clear owner, or pass dependencies at object construction time. **Do not assume an import cycle is definitely the culprit** without checking the stack trace and actual semantics.

### 9.2. Singletons Can Be Right-Scoped or Wrong-Scoped

A shared connection pool across requests is a common choice if its lifecycle is managed. A shared `currentUserId` or `activeTenantPolicy` inside a singleton serving different requests risks data leaks.

| State | Typical Appropriate Scope | What to Check |
| --- | --- | --- |
| Connection pool | Application/process | Create once, await ready, close properly. |
| Immutable configuration snapshot | Application/deployment version | Parse/validate before serving requests. |
| Current user ID | **Request/session** | Do not read/write via process-wide shared global. |
| Merchant pricing policy | Appropriate merchant/request/context | Do not let global setter change another request's policy. |
| Per-tenant result cache | Cache with proper keys and lifetime | Avoid tenantless keys; define invalidation. |
| Accumulated counter/metrics | Process or centralized, per spec | Concurrency, test resets, and observed labels. |

These are **scope guidelines**, not substitutes for concrete infrastructure design. Data with clear ownership and immutability can be shared safely; a mutable object spanning requests requires both security and concurrency review.

### 9.3. Global State in the Browser

An SPA can have a valid centralized store. Global Data becomes a smell when **component A mutates state without component B knowing**, when mount/unmount alters outcomes, or when tests expect a fresh store yet reuse the prior test's singleton.

Typical remedies are **explicit actions/commands**, per-test store factories, pure selectors, and one clear update owner—not necessarily "eliminating every global store."

## 10. Observing and Measuring Risk Before Refactoring

To verify whether init/test order is a real problem, gather scoped evidence:

| Observation | Hypothesis | How to Verify |
| --- | --- | --- |
| Function called before `initialize` step | Hidden temporal precondition | Trace startup, test uninitialized path, inspect actual error. |
| One config setter has many callers | Global state with multiple writers | Find write sites, scopes, request paths, and owners. |
| Test passes alone, fails after another | Test pollution | Compare before/after state, run in same worker under controlled order shifts. |
| Output changes when import order changes | Import-time side effect / cycle | Inspect module graph, env, and evaluation timing. |
| Tenant A's data appears in request B | State shared at wrong scope | Trace context and cache keys, review security; do not log sensitive data. |
| Intermittent `not initialized` errors | Async startup race | Use controllable Promises, check missing `await`. |
| Removing global state complicates callers | Dependency boundary misplaced | Consider factory/context at right owner instead of threading everything everywhere. |

Useful measurements include: number of write sites, number of callers depending on initializers, number of tests failing when order is reversed in a controlled environment, startup error counts, cross-test resource overlap, and number of sites needing edits when a policy changes.

**Do not apply mechanical thresholds.** A global variable with **only one writer that runs at the wrong time** is still a bug. Many readers of an immutable config can be completely fine.

## 11. Diagnostic and Incremental Change Workflow

```mermaid
flowchart TD
    A["Order-dependent test failures or unstable startup"] --> B["Identify state/resource causing divergence"]
    B --> C["Catalog owner, writers, readers, lifecycle"]
    C --> D["Map init / import / request / test order"]
    D --> E{"What scope does the dependency genuinely belong to?"}
    E -- "Application, immutable" --> F["Parse/validate at bootstrap, use explicit snapshot"]
    E -- "Request / tenant" --> G["Pass policy or create isolated context/instance"]
    E -- "Async resource" --> H["Await init before exposing service"]
    F --> I["Test inputs/outputs and key orderings"]
    G --> I
    H --> I
    I --> J{"Required behavior preserved and more independent?"}
    J -- "No" --> K["Revisit coupling, errors, compatibility"]
    K --> C
    J -- "Yes" --> L["Review diff, document contract, and stop"]
```

Concrete steps:

1. **State a reproducible failure.** "Default quote test fails after partner test" is clearer than "Global Data is bad."
2. **Isolate the stateful element.** Identify which object, module, singleton, environment variable, cache, or external resource holds state.
3. **List writers and readers.** Who initializes, who mutates, who reads? Are there import-time side effects?
4. **Define required ordering.** Bootstrap → parse config → connect resources → construct services → serve requests; test setup → test → teardown.
5. **Match lifetime to usage scope.** App config differs from tenant policy; request ID differs from process-wide metrics.
6. **Write characterization tests for existing results.** Cover initialization, failure paths, exact thresholds, two differing policies, standalone and suite runs where relevant.
7. **Apply the minimal change.** Pass dependencies, create separate calculators, split config parsing, or make bootstrap return ready objects.
8. **Check compatibility.** Public APIs, error order, connection timing, test resets, and deployment environments.
9. **Run tests, review the diff, and confirm no state pollution remains.** Do not simultaneously alter an unrelated pricing policy or business rule in the same step.
10. **Stop at the boundary that solved the problem.** Do not build a DI framework for a tiny helper; nor ignore a valid global store when its owner and scope are already clear.

## 12. Common Mistakes

**Just adding `beforeEach(resetAll)` and calling it fixed.** It may turn sequential tests green while the multi-tenant shared-state bug survives in production, or async callbacks continue writing after teardown.

**Believing `vi.restoreAllMocks()` clears all state.** Mocks differ from module variables, environment variables, databases, and caches. Each layer of state needs its own handling.

**Shuffling import order randomly until errors vanish.** If a dependency requires an init step, express that in bootstrap or factory signatures instead of relying on module-graph luck.

**Reading env at import while tests mutate env post-import.** Already-captured values do not update themselves; test at the right timing or switch to config parsing with explicit inputs.

**Stuffing all state into one giant `AppContext`.** Leaving globals behind still hides dependencies if every function receives an object packing database, user, policy, logger, and unrelated flags. Shape contexts around real responsibilities.

**Mechanically turning app singletons into request-scoped services.** Connection pools do not need recreating per request; keep proper scopes to avoid overhead and operational bugs.

**Keeping request policies in singletons just because the DI container makes it easy.** Singletons can serve many requests; if state belongs to a merchant/tenant, isolate it and control its lifecycle.

**Forgetting APIs/contracts when changing design.** Turning a one-arg function into two args, changing a synchronous return to a Promise, or shifting when errors throw can break external clients.

**Testing only the final money amount.** A request can get the right number by accident in isolation yet use the wrong policy under real load; also test the policy-selection boundary.

**Confusing lack of coverage with lack of initialization.** An untested rare job path may still rely on a required initializer. Verify supported entry points and environments.

**Treating in-process state isolation as enough for all races.** If multiple requests modify the same DB record, transactions/locking/idempotency remain separate problems; passing config does not resolve out-of-process data contention.

## 13. Practice Exercise: Locale and Flaky Tests

An application formats order-count labels by language:

```ts
// locale.ts
let activeLocale: "vi-VN" | "en-US" = "vi-VN";

export function setLocale(locale: "vi-VN" | "en-US"): void {
  activeLocale = locale;
}

export function formatOrderCount(count: number): string {
  return activeLocale === "vi-VN"
    ? "Số đơn: " + String(count)
    : "Orders: " + String(count);
}
```

Two hypothetical tests:

```ts
import { expect, it } from "vitest";
import { formatOrderCount, setLocale } from "./locale";

it("returns English label", () => {
  setLocale("en-US");
  expect(formatOrderCount(2)).toBe("Orders: 2");
});

it("returns default Vietnamese label", () => {
  expect(formatOrderCount(2)).toBe("Số đơn: 2");
});
```

**Assumptions:** both tests in the example share one module instance and may run in either order. The real application must support both locales **per request**.

### Questions

1. Why can the Vietnamese test pass alone yet fail after the English test?
2. Which variable is shared state? What dependency does the signature `formatOrderCount(count)` hide?
3. If `afterEach(() => setLocale("vi-VN"))` is added, what improves and what remains unsolved in production?
4. Rewrite the API to support per-request locales without a module setter.
5. If formatting needs the locale saved on an account, should the formatter read the account itself, or should the service/caller fetch it before formatting?
6. If there is a static immutable table of month names shared across files, must it be made request-scoped?

### Suggested Solution

`setLocale("en-US")` mutates the module variable `activeLocale`. The next test inherits that value if sharing the same instance, so `formatOrderCount(2)` returns `"Orders: 2"` instead of `"Số đơn: 2"`. Running the Vietnamese test alone from default state passes.

A simple fix:

```ts
type Locale = "vi-VN" | "en-US";

export function formatOrderCount(
  count: number,
  locale: Locale
): string {
  return locale === "vi-VN"
    ? "Số đơn: " + String(count)
    : "Orders: " + String(count);
}
```

Order-independent tests:

```ts
import { expect, it } from "vitest";
import { formatOrderCount } from "./locale";

it("formats English via explicit input", () => {
  expect(formatOrderCount(2, "en-US")).toBe("Orders: 2");
});

it("formats Vietnamese via explicit input", () => {
  expect(formatOrderCount(2, "vi-VN")).toBe("Số đơn: 2");
});

it("two locales do not affect each other", () => {
  expect(formatOrderCount(3, "vi-VN")).toBe("Số đơn: 3");
  expect(formatOrderCount(3, "en-US")).toBe("Orders: 3");
  expect(formatOrderCount(3, "vi-VN")).toBe("Số đơn: 3");
});
```

An `afterEach` reset can reduce state leakage between tests in a sequentially coordinated setup, yet **cannot prevent request A from changing the global locale while request B is formatting**. Since locale belongs to the request/account, the caller or service is responsible for loading/resolving the locale and passing a valid value to the formatter; a pure formatter should not access the database or module state itself.

A shared immutable lookup table can be declared once at module scope and read from many places; **there is no need to clone it per request** if it genuinely holds no per-user state and cannot be mutated accidentally.

### Post-Fix Checks

| Case | Expectation |
| --- | --- |
| Two tests run independently | Each test yields the result matching its passed locale. |
| Two tests run in reversed order in the same worker | Results do not change. |
| Two requests use two locales in the same process | Neither pollutes the other's locale. |
| Input locale outside the two supported values | Boundary validates and errors/defaults per spec, rather than relying on a hidden global fallback. |
| An immutable locale-mapping constant imported by many files | Not treated as a smell solely for residing at module scope. |

## 14. Checklist for Reviewing Global Data and Test-Order Dependence

1. **What data is shared?** Module variable, singleton, cache, environment, `globalThis`, or external resource?
2. **Is it mutable?** Who can write to it, and do writes happen during requests, bootstrap, or tests?
3. **Who owns it and what is its valid lifetime?** Application, request, tenant, session, test, or job?
4. **Are there hidden initialization-order preconditions?** Which initializer/await/import must run before use?
5. **Is configuration read at import time?** Do tests or entry points set environment values too late?
6. **Do standalone and full-suite runs differ?** Have you verified actual sharing scope in the runner instead of guessing?
7. **Are mocks, caches, and external resources properly scoped?** Are reset/teardown limits understood?
8. **Is there a test reproducing the leak?** Can two policies, requests, locales, or instances interfere?
9. **Can dependencies move into signatures or factories?** Is the API kept clear without creating a giant context?
10. **Is async resource init awaited before use?** Are lifecycle and startup errors explicit?
11. **Does the public contract change?** Are signatures, Promises, defaults, errors, and versioning reviewed?
12. **Have side effects and concurrency been checked?** In-memory state differs from external transaction/locking problems.
13. **Is the benefit proportional?** No need to delete immutable constants or right-scoped singletons just to lower global counts.
14. **Is there a stopping criterion?** Are dependencies explicit and hidden orderings removed in target use cases without expanding refactoring out of scope?

**Conclusion:** Global Data hurts maintainability when a call's outcome depends on **who initialized or mutated state beforehand**, while that condition is missing from the contract. Order-dependent test failures and import-order-specific startup crashes are important signals, yet exact sharing scope must be investigated. Clarify **owner, lifecycle, readers, writers, and readiness timing**; pass dependencies or create isolated contexts where appropriate; verify independence with tests; and retain valid singletons/constants when their responsibilities are clear. The goal is reducing **hidden order dependencies**, not eliminating every piece of shared data.

# Distinguishing Immutable Constants from Mutable Global State

## Lesson Objectives

In the **Global Data** chapter, a recurring design issue appears when multiple parts of a system can **read or mutate the same state** without that dependency showing up in function signatures. A change in one place can alter outcomes elsewhere depending on execution order, timing, or the request being processed.

However, **data declared at module or application scope is not automatically a code smell**. An immutable constant—such as a fixed technical limit or an event name defined once—is worlds apart from a global variable holding `currentTenantId`, `currentUser`, or `discountRate` that any execution flow can overwrite.

This lesson focuses on the requirement: **"Distinguishing immutable constants from mutable global state."** This is part of diagnosing code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery in order to reduce responsibility and maintainability risks. We will verify with context, tests, and meaningful metrics rather than automatically replacing every `global` variable with dependency injection.

After this lesson, you will be able to:

- Distinguish **access scope**, **variable reassignment**, **object mutability**, and **observable result variability**.
- Explain why `const`, `readonly`, and `as const` in TypeScript do not equal deep runtime immutability.
- Spot shared state written from multiple sites, causing **hidden dependencies, cross-request context leaks, order-dependent tests, or race bugs**.
- Distinguish **stable configuration**, **per-request context**, **owned state**, **controlled caches**, and **dangerous global state**.
- Choose conditional remedies: immutable constants, explicit parameters, pure functions, request context, responsible services, dependency injection, or a controlled singleton.
- Design tests that detect state leaks, execution-order dependence, and discrepancies across asynchronous calls.

## 1. "Global" Is About Scope; "Immutable" Is About Changeability

These two properties are **distinct**:

- **Global/shared scope:** a value or object can be accessed from multiple features, modules, requests, workers, or components within a defined scope.
- **Mutability:** a value or internal fields of an object can change after creation.
- **Visibility:** who has read access or holds a reference to the value?
- **Ownership:** who has authority to change the value and uphold its invariants?
- **Lifetime:** does the value live for one call, one request, one session, one process, or across deployments?

A module-scoped variable can be a **safe immutable constant**. A mutable object managed solely by one aggregate can be a sound design. A `const` variable pointing to an object mutated by every request can be **dangerous shared state**, even if nobody ever reassigns that variable.

### Starting Matrix

| Data Form | Broad Access? | Mutable? | Assessment |
| --- | --- | --- | --- |
| `const MAX_RETRY_ATTEMPTS = 3` | Potentially | Numeric value unchanged via this binding | Usually a reasonable constant if the contract is stable |
| `const FEATURE_FLAGS = { newCheckout: false }` | Potentially | Object properties editable at runtime | May be disguised shared state |
| `let currentLocale = "vi-VN"` | Potentially | Reassignable | Worth investigating if updated per request |
| `const cache = new Map()` | Potentially | Map contents are mutable | Shared state; can be legitimate if properly managed |
| `const now = Date.now()` | Potentially | Binding is immutable | Value captured once, **not a live clock** |
| `const clock = { now: () => Date.now() }` | Potentially | Call results change over time | Stable binding, but impure behavior |
| Mutable data inside a single request's entity | Not necessarily | Yes | Can be appropriate when ownership and lifetime are clear |

You cannot grade good/bad solely by keywords like `const`, `static`, or `global`. **Actual immutability and usage scope** are what require analysis.

## 2. TypeScript Example: `const` Does Not Make an Object Immutable

A common misconception is thinking `const` means the entire data structure cannot change:

```ts
const DEFAULT_FEE_RULE = {
  rateBasisPoints: 200,
  minimumFeeVnd: 500
};

// Valid in JavaScript/TypeScript:
DEFAULT_FEE_RULE.rateBasisPoints = 300;

// Invalid because it reassigns a const binding:
// DEFAULT_FEE_RULE = { rateBasisPoints: 400, minimumFeeVnd: 500 };
```

`const` only prevents **reassigning the binding**; it does not prevent **mutating the object's properties**. When that object is imported or passed elsewhere, different parties can observe those mutations.

### How Do `readonly` and `as const` Help?

```ts
type FeeRule = Readonly<{
  rateBasisPoints: number;
  minimumFeeVnd: number;
}>;

const RULE: FeeRule = {
  rateBasisPoints: 200,
  minimumFeeVnd: 500
};

// TypeScript reports a compile-time error:
// RULE.rateBasisPoints = 300;

const LEVELS = ["STANDARD", "PREMIUM"] as const;
// TypeScript also prevents LEVELS.push("GOLD") in well-typed code.
```

`Readonly<T>` and `as const` are primarily **compile-time type constraints**. Emitted JavaScript does not freeze objects automatically, and plain JavaScript callers, unsafe casts, or mutable aliases can still alter the data.

### `Object.freeze` Also Has Limits

```ts
const SETTINGS = Object.freeze({
  fee: {
    rateBasisPoints: 200
  }
});

// SETTINGS.fee cannot be reassigned on the frozen outer object.
// However, the nested object inside is not frozen:
SETTINGS.fee.rateBasisPoints = 300;
```

`Object.freeze` is **shallow**: it protects direct properties of the frozen object, but does not automatically freeze nested child objects. With nested structures or Map/Set, you need to know exactly which operations can still mutate state. **`Object.freeze(new Map())` does not block Map's `set` or `delete` methods.**

For constants needing strict protection, prefer **primitive values**, appropriately frozen objects, carefully designed immutable value objects, or **not sharing mutable references**. Applying deep freeze everywhere is unnecessary given cost, compatibility, and legitimate mutability needs.

## 3. When Module-Scoped Constants Are Appropriate Design

Example:

```ts
export const MAX_ENROLLMENT_RETRIES = 3;

export const ENROLLMENT_STATUS = Object.freeze({
  PENDING: "PENDING",
  CONFIRMED: "CONFIRMED",
  CANCELLED: "CANCELLED"
} as const);
```

These values can be legitimate shared constants if:

1. They are genuinely **part of a stable contract** or fixed algorithmic values.
2. Nowhere is permitted to mutate them while other requests run.
3. Names, units, and meanings are clearly expressed.
4. Every usage site needs the same **semantics**, not merely the same coincidental number.
5. When policy changes are needed, the change process and tests are defined.

Yet a constant named `PREMIUM_DISCOUNT = 0.1` may be insufficient if historical transactions must use the **policy version active at order placement time**. Runtime immutability of a value does not prove it should be **shared across all times and all markets**.

**Immutability does not equal contextual correctness.** You may need to pass a policy version or rule snapshot instead of applying one "latest" constant to every invoice.

## 4. Signature Traits of Mutable Global Data

A case worth investigating typically shares all three traits:

- **Shared state:** multiple flows read the same storage location.
- **Write paths:** one or more components can alter that state.
- **Behavioral dependency:** one flow's outcome depends on whether another component recently modified the state.

Example:

```ts
// module: preferences.ts
export let currentLocale = "vi-VN";

export function setCurrentLocale(locale: string): void {
  currentLocale = locale;
}
```

If `currentLocale` represents a **fixed config value of a single-user desktop app**, sharing may make sense. If it represents the **locale of an active server request**, it can cause bugs: request B changes the value that request A is about to read.

### Common Manifestations

| Symptom | Risk | What to Verify |
| --- | --- | --- |
| `currentUser` or `currentTenantId` at module scope | Request A's context overwritten by request B | Request model, async, workers, tenants |
| Mutable `DEFAULTS` modified from tests or handlers | Test order affects results | Mutators, reset sites, process lifecycle |
| Singleton with `setActivePolicy` | One request accidentally alters another request's policy | Update purpose, versioning, and blast radius |
| Shared `Map`/`Set` without clear owner | Wrong cache, missing invalidation, cross-tenant leaks | Keys, eviction, TTL, concurrency, authorization |
| Global `isMaintenanceMode` flag | Divergence across instances or timing | Control source, synchronization, and audit |
| Function takes no input yet reads external variables | Hidden dependency, hard to test | Dependency sources and side effects |
| Tests only pass when run as a suite in a specific order | Leftover state between tests | Reset, isolation, and setup/teardown |

A shared value can be both **mutable** and **good design** if it is state with a clear owner, consistent contract, and safe update mechanism. For example, counters, caches, or registries may need to live for the duration of the process. **Do not automatically conclude all singletons are bad.**

## 5. Running Example: Locale Leakage Between Two Requests

Suppose an API generates an enrollment receipt preview. Each request specifies a display language. A developer uses a module variable to avoid passing locale through functions:

```ts
type ReceiptRequest = Readonly<{
  enrollmentId: string;
  locale: "vi-VN" | "en-US";
}>;

type EnrollmentSummary = Readonly<{
  id: string;
  courseTitle: string;
}>;

type EnrollmentRepository = {
  load(id: string): Promise<EnrollmentSummary>;
};

let currentReceiptLocale: "vi-VN" | "en-US" = "vi-VN";

function formatReceipt(
  enrollment: EnrollmentSummary,
  locale: "vi-VN" | "en-US"
) {
  return {
    enrollmentId: enrollment.id,
    title: enrollment.courseTitle,
    locale
  };
}

async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  currentReceiptLocale = request.locale;
  const enrollment = await repo.load(request.enrollmentId);
  return formatReceipt(enrollment, currentReceiptLocale);
}
```

`formatReceipt` here merely returns an illustrative object so the **chosen locale** is easy to observe; in real production code, a formatter might also translate copy or format numbers by locale. The example assumes no specific payment systems.

### How Does the Bug Happen?

When `await repo.load(...)` suspends the function, another request can run and mutate the module variable:

| Time | Request A | Request B | `currentReceiptLocale` |
| --- | --- | --- | --- |
| t1 | Sets `vi-VN` | Not started | `vi-VN` |
| t2 | Awaiting repository | Sets `en-US` | `en-US` |
| t3 | Still waiting | Awaiting repository | `en-US` |
| t4 | Load finishes, builds receipt | Still waiting | `en-US` |
| t5 | Receipt A returns wrong locale | Finishes | `en-US` |

This is an **asynchronous completion-order race**. JavaScript on an event loop may execute only one synchronous block at a time, yet two async tasks still **interleave across `await`** and share state.

Diagram:

```mermaid
sequenceDiagram
    participant A as Request A (vi-VN)
    participant G as currentReceiptLocale
    participant B as Request B (en-US)
    A->>G: Write vi-VN
    A-->>A: await repo.load(A)
    B->>G: Write en-US
    B-->>B: await repo.load(B)
    A->>G: Read locale
    G-->>A: en-US (wrong context)
```

If the global variable were `currentTenantId` used for data filtering, the impact would be much more severe: wrong tenant retrieval or data-isolation violation. This is a **risk requiring protective design**, not a claim that every system with a global variable has already leaked data.

## 6. Small Refactoring: Passing Context Per Call

In this example, locale belongs to the **request**, not the **process**. The most direct fix is keeping locale in a local variable and passing it via an explicit parameter.

```ts
async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  const enrollment = await repo.load(request.enrollmentId);
  return formatReceipt(enrollment, request.locale);
}
```

`request.locale` belongs exclusively to the call; another request cannot alter it by assigning to a module variable `currentReceiptLocale`. If the request object could be mutated by its caller while awaiting, **copy or normalize inputs at the boundary** per contract, e.g., `const locale = request.locale` before `await`.

Version with explicit snapshot:

```ts
async function renderReceipt(
  request: ReceiptRequest,
  repo: EnrollmentRepository
) {
  const locale = request.locale;
  const enrollmentId = request.enrollmentId;

  const enrollment = await repo.load(enrollmentId);
  return formatReceipt(enrollment, locale);
}
```

Here, `locale` and `enrollmentId` are primitive string values captured at the start of the call. No global variable, mutex, request registry, or new config mechanism is needed.

### Passing Across Multiple Layers

You can use a **small, semantically immutable context**:

```ts
type ReceiptContext = Readonly<{
  locale: "vi-VN" | "en-US";
  tenantId: string;
}>;

function formatEnrollmentTitle(
  enrollment: EnrollmentSummary,
  context: Pick<ReceiptContext, "locale">
) {
  return formatReceipt(enrollment, context.locale);
}
```

Do not pass the entire HTTP request, user session, DB connection, or sensitive data into every function "for convenience." If a function only needs locale, prefer passing locale or a narrow projection. **Avoid turning global state removal into a new "God Context"** carrying every dependency and state.

## 7. Testing for State Leaks Caused by Async Interleaving

A test calling `renderReceipt` sequentially may always stay green: no other request intervenes while awaiting. To expose the bug, you must **control completion order** of two requests.

Jest/Vitest-style pseudocode example:

```ts
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(r => {
    resolve = r;
  });
  return { promise, resolve };
}

test("locales of two requests do not affect each other", async () => {
  const a = deferred<EnrollmentSummary>();
  const b = deferred<EnrollmentSummary>();

  const repo: EnrollmentRepository = {
    load(id) {
      return id === "A" ? a.promise : b.promise;
    }
  };

  const requestA = renderReceipt(
    { enrollmentId: "A", locale: "vi-VN" },
    repo
  );
  const requestB = renderReceipt(
    { enrollmentId: "B", locale: "en-US" },
    repo
  );

  // Request B has started and had a chance to write global before A finishes.
  a.resolve({ id: "A", courseTitle: "Algorithms" });
  b.resolve({ id: "B", courseTitle: "Databases" });

  const resultA = await requestA;
  const resultB = await requestB;

  expect(resultA.locale).toBe("vi-VN");
  expect(resultB.locale).toBe("en-US");
});
```

Against the **buggy version in Section 5**, this check may return `en-US` for request A and fail. With the explicit-context version in Section 6, both results are correct.

**Test conditions:** run against the actual implementation under evaluation, avoiding mocks that replace the very logic under test. This illustrative test proves one specific interleaving scenario; it does not replace tenant isolation testing, authorization checks, and other async flows in the real system.

### What Else Should Be Tested?

- **Reversed completion order:** B completes before A and vice versa.
- **Multiple locales or tenants:** ensure results match the requested context.
- **Repository errors:** failed requests leave no shared state changes affecting later requests.
- **Standalone execution:** tests must not rely on a prior test resetting module variables.
- **Multi-instance initialization:** in multi-process deployments, verify state-source assumptions per instance.
- **Contract/API tests:** response schema remains unchanged; only context leakage is fixed.

Do not check only "results are right when functions run alone": **Global Data bugs typically surface when flows interact**.

## 8. Is a Stateful Singleton Object Always a Bug?

No. A singleton or long-lived service can be appropriate when the state **genuinely belongs at application/process level**, has a clear owner, and all callers need that same state.

Legitimate examples can include:

- **Shared caches** with keys, TTL, eviction, invalidation, data protection, and synchronization policy.
- **Connection pools** managing resource connections without carrying a single request's user context.
- **Sequence generators or metrics counters** using appropriate primitives/thread safety.
- **Once-initialized registries** treated as read-only thereafter.
- **Validated configuration tables** published under a specific version.
- **Feature flag services** with update, observability, and rollback mechanisms owned by operations.

The issue is not the name `Singleton`, but **what state is shared, who has permission to change it, what changes mean, and whether readers can see the dependency**.

### A Sample Cache

```ts
type CourseSummary = Readonly<{
  id: string;
  title: string;
}>;

class CourseSummaryCache {
  private readonly entries = new Map<string, CourseSummary>();

  get(courseId: string): CourseSummary | undefined {
    return this.entries.get(courseId);
  }

  set(courseId: string, summary: CourseSummary): void {
    this.entries.set(courseId, { ...summary });
  }

  clear(): void {
    this.entries.clear();
  }
}
```

This class **manages mutable state with clear ownership**, not yet a full production cache. It lacks TTL, memory bounds, invalidation, tenant partitioning, concurrent update control, and stale-data handling rules. If the cache holds private data, keying solely by `courseId` may fail to isolate by access rights. The lesson is not "global caches are safe"; rather, **shared state requires specific contracts and ownership**.

## 9. Configuration: Immutable Per Session or Mutable at Runtime?

Configuration is often equated with constants. Yet there are at least three kinds:

| Category | Example | Management Approach |
| --- | --- | --- |
| **Algorithm/contract constants** | Valid status values, event names, confirmed technical limits | Declare clearly immutable, test semantics |
| **Startup-read configuration** | Base URL, timeout, an instance's policy version | Parse/validate once, pass or inject stable snapshot |
| **Runtime-mutable configuration** | Feature flags, per-tenant limits, policy rollouts | Clear owner, versioning, atomic update/consistency, and observability |

Example reading from environment:

```ts
const RETRY_LIMIT = Number(process.env.RETRY_LIMIT ?? "3");
```

`RETRY_LIMIT` is a **non-reassignable binding**, yet it reads an external source at **module initialization time**. A real application must validate `Number.isSafeInteger`, valid bounds, and config errors. Different processes may boot with different configs; this variable does not automatically become **an immutable value across the entire distributed system**.

For "configuration that changes post-deploy" requirements, you cannot simply swap a `const` binding for a global `let` and let any component modify it. You must decide:

- Who is permitted to update it and via what workflow?
- Does the value carry a version or effective timestamp?
- Will an in-flight request read **one consistent snapshot**, or may it see two versions within the same business flow?
- From which source and when does each instance receive updates?
- If an update fails or arrives partially, how is fallback defined?
- Do historical transactions need to retain the policy version or a result snapshot?

**Configuration can be valid global state**, yet it still requires analyzing consistency and mutation rights just like any other state.

## 10. Sharing Scope Is Not Uniform Across Systems

The phrase "global" easily misleads people into thinking every request, process, and server shares one variable. In reality:

- A variable at **Node.js module scope** is generally shared among imports of the same module instance **within the same runtime/module cache**.
- Separate **processes** do not automatically share a JavaScript heap. Thus, two processes can hold two distinct copies of `let globalState`.
- **Worker threads** have separate JavaScript heaps/isolates per runtime mechanism; using shared memory requires proper synchronization.
- On **serverless**, a reused instance can retain state across invocations, yet you cannot rely on every invocation hitting the same instance.
- On the **client**, module scope may live for the app/tab lifecycle and be shared across components depending on bundler and framework.
- In **test runners**, module caching, isolation, and parallel environments vary by configuration.

Consequence: a module-scoped mutable cache is not a **consistent distributed cache**. A global `currentTenant` is both unsafe within one process under concurrency and **unreliable as a source of truth** when running multiple instances.

Do not infer state scope merely from the word `global`. Determine the **actual runtime, process model, deployment, and lifecycle**.

## 11. Distinguishing Four Dependency Patterns During Diagnosis

### 11.1. Pure Function Reading a Stable Constant

```ts
const POINTS_PER_COMPLETED_LESSON = 10;

function earnedPoints(completedLessons: number): number {
  return completedLessons * POINTS_PER_COMPLETED_LESSON;
}
```

If `POINTS_PER_COMPLETED_LESSON` is truly fixed for the active policy, the function produces deterministic outputs from its input within that scope. You do not always need to thread the number 10 through every layer just to avoid "globals."

If multiple policies exist over time, an explicit **policy input or version** is needed. A convenient constant cannot resolve differences in business context.

### 11.2. Function Reading Mutable Global State

```ts
let activeRateBasisPoints = 200;

function calculateFeeVnd(subtotalVnd: number): number {
  return Math.round(
    subtotalVnd * activeRateBasisPoints / 10_000
  );
}
```

The same `subtotalVnd` can yield different results when someone updates `activeRateBasisPoints`. Dependency on **timing and whoever mutated the rate** is hidden inside the function body.

### 11.3. Function Accepting an Explicit Dependency

```ts
type FeePolicy = Readonly<{
  rateBasisPoints: number;
}>;

function calculateFeeVnd(
  subtotalVnd: number,
  policy: FeePolicy
): number {
  return Math.round(
    subtotalVnd * policy.rateBasisPoints / 10_000
  );
}
```

Now the caller must specify the policy and can choose the right version. This improves testability and traceability. It **does not automatically ensure runtime immutability of the policy object** if the caller retains and mutates the reference; primitive capture or immutable snapshots can be used as required.

### 11.4. Service Owning State with Controlled Operations

Shared state may need to persist long-term and be updated. In that case, a service with **well-defined APIs, permissions, versioning, and tests** can be preferable to an exported mutable variable:

```ts
interface FeePolicyProvider {
  getPolicyFor(
    orderCreatedAtUtcMs: number
  ): Promise<FeePolicy>;
}
```

The interface here illustrates a policy-ownership boundary, not a claim that every system needs an async provider. If a policy is always fixed, a parameter or verified constant may be simpler. **Avoid replacing a global variable with a pointless abstraction layer.**

## 12. When to Use Dependency Injection and When Not To

**Dependency injection (DI)** helps when a component genuinely depends on a behavior source or resource that needs swapping/testing: repositories, clocks, loggers, gateways, policy providers. However, turning every constant into an interface and factory can create **Premature Generalization**.

| Situation | Usually Reasonable Approach |
| --- | --- |
| An immutable primitive limit meaningful module-wide | Module constant or simple value object |
| Calculation function needing per-order rate | Pass rate or policy snapshot |
| Controller needing DB/SDK | Inject appropriate repository/port |
| Per-request locale | Pass parameter / request-scoped context |
| Shared cache with TTL and invalidation | Service/cache with clear ownership and lifetime |
| Runtime-updated feature flags per tenant | Provider and snapshot/consistency with contract |
| Unshared local variable | Keep local, no DI needed |

One trap is injecting a **singleton service** where the service still retains a `currentUser` field updated on every request. DI **does not erase mutable global risks**; state scope and mutation rights determine safety.

## 13. Common Bugs Caused by Mutable Global State

| Bug Class | Scenario | Appropriate Test or Evidence |
| --- | --- | --- |
| **Order-dependent tests** | Test A mutates config, test B uses new value | Run single test / reverse order, intentional reset |
| **Async interleaving** | Request A awaits I/O, B changes `currentLocale` | Two-request test controlling completion order |
| **Cross-tenant contamination** | Cache or global holding tenant A is read by tenant B | Tenant-isolation integration test, proper keys/scopes |
| **Cross-instance inconsistency** | Each process keeps its own `isMaintenanceMode` | Test/observe updates from shared source |
| **Untraceable mutations** | Any module can set `discountRate` | Find write sites, owner logging/audit if needed |
| **Rollback failures** | Global flag gets re-enabled in wrong state | Transition tests, config versioning, rollback policy |
| **Memory leaks** | Global Map retains entries indefinitely | Check eviction, bounds, and lifecycle |
| **Time variance** | Time, randomness, or config read implicitly | Inject clock/random appropriately when testing |

Not every bug is solved by "adding a lock." For example, `currentLocale` is **mis-scoped state**; the solution is per-request data, not forcing the entire system to process one request at a time.

## 14. Risk Assessment Before Refactoring

Do not look solely at the global declaration site. Map **readers – writers – lifecycle**.

| Question | Why It Matters |
| --- | --- |
| Who creates and initializes the value? | Identifies source of truth and availability timing |
| How many write sites exist? | Scattered writes make changes unpredictable |
| Do readers know the state can change? | Reveals hidden dependencies |
| What scope does the state live in? | Distinguishes per-call, request, process, cluster |
| Do requests/tenants/workers run concurrently? | Identifies context leakage and race risks |
| Is there a snapshot/version? | Maintains consistency for business decisions |
| Is the need to share genuine? | Avoids breaking valid caches with faulty local data |
| Do API/monitoring contracts rely on it? | Prevents breaking behavior or observability during migration |
| Which tests rely on setup/reset? | Evaluates test isolation and refactoring impact |

### Diagnostic Record Template

```text
Candidate: currentReceiptLocale (module scope)
Kind: let, string union, reassignable
Scope: single module instance in current Node.js process
Write sites: renderReceipt(request)
Read sites: format receipt after await
Sharing need: none; locale belongs to each request
Evidence: two interleaved requests produce wrong result
Consequence: receipt uses another request's locale
Plan: pass locale per call, drop module state
Tests: two deferred requests, reversed completion order, repository error
Unknowns: other callers/formatters; receipt API contract
```

In a real project, populate the fields with evidence from code, configuration, and related systems; the example above merely illustrates the method.

## 15. Metrics Support Detection, Not Context-Free Conclusions

| Metric/Signal | Helpful When | Limitation |
| --- | --- | --- |
| Number of mutable variables at module/global scope | Finding places to investigate | A well-managed cache still needs mutability |
| Number of write sites to same state | Finding dispersed ownership | Write sites might be properly synchronized |
| Number of components reading a global | Estimating change blast radius | Broad use of a stable constant is not necessarily bad |
| Number of tests needing module/global reset | Finding order dependence | Reset may be valid for a cache with clear lifecycle |
| Failures appearing only under parallel runs | Suggesting shared-state interference | Other I/O or timing causes may exist besides globals |
| Number of instances with differing configs | Finding inconsistency risks | Differences might be intentional per region/tenant |
| Module change coupling | Seeing if state changes force many edits | Large commits and bulk renames create noise |
| Memory/TTL/cache hit rate | Evaluating shared caches | High hit rate does not prove access control or consistency |

A function reading five immutable constants is not necessarily riskier than one reading **a single mutable `currentUser` variable**. Metrics must be interpreted alongside the meaning and consequences of each state.

## 16. Risks When Removing Global State

Moving state from global to local does not always preserve behavior. Some systems require a **single shared source**:

- If a global counter allocates IDs, making it per-request can cause **duplicate IDs**. Production often needs an ID generation mechanism suited for multiple processes, not just a single global variable.
- If a cache reduces DB reads, deleting it can alter **performance and load**; keep or replace it with a cache having ownership, TTL, and invalidation.
- If a feature flag must apply uniformly to a cohort, turning it into self-generated local values can **break rollouts**.
- If policies are selected by version, hardcoding one "immutable" rate can **corrupt historical transactions**.
- If a module export is **public API**, renaming or deleting bindings can break external consumers.

Safe refactoring should distinguish:

1. **State to remove due to wrong scope** — e.g., per-request locale or tenant.
2. **State to keep with changed management** — caches, runtime config, owner-backed registries.
3. **Constants to keep simple** — no need for providers and DI over basic invariants.
4. **Contracts requiring versions/snapshots** — point-in-time state cannot be replaced by "current value."

### Corresponding Tests

- **Unit/characterization:** identical inputs and policy produce identical prior results.
- **Async concurrency:** requests do not corrupt one another's context.
- **Integration:** repositories, config providers, and APIs remain correct.
- **Contract:** no unintended changes to schemas, error codes, or public exports.
- **State lifecycle:** reset, cache invalidation, cleanup, restarts, and multiple instances.
- **Security isolation:** tenants/users cannot read one another's data.
- **Historical regression:** finalized invoices/prices do not shift with current policy.

When a real bug requires fixing (such as locale leakage), a test may **intentionally fail on the old version and pass on the new version**. Document this as a bug-fixing behavior change, rather than calling the whole change pure refactoring.

## 17. Evidence-Based Global Data Review Workflow

```mermaid
flowchart TD
    A["Spot wide-scoped value"] --> B["Classify: primitive, object, Map, service, config"]
    B --> C["Verify runtime mutability and write sites"]
    C --> D["Identify owner, lifetime, tenant/request/process scope"]
    D --> E{"Genuine need to share and mutate?"}
    E -- "No" --> F["Immutable constant or pass input per call"]
    E -- "Yes" --> G["Service with contract, state scope, versioning, and controls"]
    E -- "Unclear" --> H["Inspect callers, config, traces, owners; record unknowns"]
    H --> D
    F --> I["Test behavior, concurrency, contract"]
    G --> I
    I --> J["Refactor incrementally, verify, and re-evaluate"]
```

A practical sequence:

1. **Identify suspicious values.** Note declaration site, type, access rights, and module/process scope.
2. **Find write sites.** Are there `let`, setters, `Map.set`, `Array.push`, nested object mutations, or updates via aliases?
3. **Find read sites.** Which functions depend on shared data, including via helpers and registries?
4. **Classify lifetime.** Constant, startup config, request context, session, cache, runtime policy, or domain state?
5. **Cross-check sharing requirements.** Which users genuinely must see the same value? Who has update rights?
6. **Inspect execution environment.** Async, concurrent requests, workers, processes, multi-tenant, and multiple instances.
7. **Pick the smallest boundary.** Keep reasonable constants; pass parameters for per-request data; manage necessary shared state via a service.
8. **Write discriminating tests.** Not just sequential tests; add interleaving, reset, context isolation, or snapshot/version tests where relevant.
9. **Make scoped changes.** Avoid changing API contracts, policies, and caches all at once unless required.
10. **Assess consequences and document unknowns.** If external configs, consumers, or operational mechanics are unverified, do not claim full safety.

## 18. Practice Exercise: Classification and Proposed Handling

Suppose we have a TypeScript module:

```ts
export const MAX_RETRY_ATTEMPTS = 3;

export const DISPLAY_SETTINGS = {
  defaultLocale: "vi-VN",
  decimalPlaces: 0
};

export let activeTenantId = "default";

export const courseCache = new Map<string, {
  title: string;
  visibility: "PUBLIC" | "PRIVATE";
}>();

export const TIME_SOURCE = {
  now: () => Date.now()
};

export const SUPPORTED_STATUSES = [
  "PENDING",
  "CONFIRMED",
  "CANCELLED"
] as const;
```

Usage sites:

```ts
async function loadCourseForRequest(
  courseId: string,
  tenantId: string
) {
  activeTenantId = tenantId;
  const course = courseCache.get(courseId);
  return {
    tenantId: activeTenantId,
    course
  };
}

function formatNumber(value: number) {
  return value.toFixed(DISPLAY_SETTINGS.decimalPlaces);
}
```

### Questions

1. **Classify the six declarations**: immutable binding, mutable object, reassignable global state, shared cache, time-dependent function.
2. Are `MAX_RETRY_ATTEMPTS` and `SUPPORTED_STATUSES` code smells just because they are exported? State the conditions.
3. Why is `DISPLAY_SETTINGS` not immutable just because it is declared with `const`? Give two ways to protect it when rules require stability.
4. Why is `activeTenantId` dangerous with two requests? Construct an interleaving schedule similar to the locale example.
5. What bug can `courseCache` keyed by `courseId` cause in a multi-tenant application? Propose a solution if the cache genuinely needs to exist.
6. Since `TIME_SOURCE` is not reassigned, why does `TIME_SOURCE.now()` still return different results?
7. Propose a version of `loadCourseForRequest` that **does not depend on activeTenantId** and accesses the cache according to authorization contracts.
8. Design three tests: interleaved requests, cache isolation by tenant, and test-order independence.
9. When should you keep a shared cache service instead of giving every request its own separate cache?
10. Should you create a separate interface and factory for `MAX_RETRY_ATTEMPTS`? Explain based on actual need.

### Reference Hints

- `MAX_RETRY_ATTEMPTS` is a fixed primitive value via its binding; it can be a reasonable constant if that limit is genuinely shared.
- `DISPLAY_SETTINGS` has a **`const` binding but mutable properties**. You can create an immutable snapshot / `Object.freeze` for a flat structure, and check whether consumers need runtime configuration.
- `activeTenantId` is **mutable shared state** unsuitable for request context. Pass `tenantId` per call.
- `courseCache` holds a mutable `Map`; `const` does not block `set`. If the same course ID can exist across tenants or visibility rules differ, keys and authorization logic must account for **tenant, principal, visibility, and cache contracts**. Do not merely concatenate strings into a key while ignoring permissions.
- `TIME_SOURCE` holds a function reading the **changing system clock**. When deterministic tests are needed, an appropriate clock can be injected; not every time call is a smell.
- `SUPPORTED_STATUSES as const` lets TypeScript preserve literal types and a readonly tuple at compile time, **without freezing the array at runtime**. If runtime immutability is needed, verify and freeze at the right scope.
- A cleaner `loadCourseForRequest` can accept `tenantId` and a repository/cache API that checks ownership before returning data, rather than reading tenant from a global variable.
- A shared cache can make sense to save I/O, provided it has an owner, invalidation, memory bounds, and data isolation.
- There is no need to create `RetryLimitProviderFactory` for a stable constant unless operational, testing, or contract requirements genuinely demand that variation.

## 19. Key Takeaways

**Immutable constants and mutable global state are not the same problem**, even though both can be declared outside functions:

- `const` prevents variable reassignment; it **does not** automatically make objects immutable.
- `readonly` and `as const` assist type checking; they **do not** replace runtime mutation control.
- A shared constant can be appropriate; a global value holding request context easily creates hidden dependencies.
- A mutable cache or runtime configuration can be necessary when backed by **an owner, scope, update rights, and consistency contract**.
- Handling globals safely requires examining **readers, writers, lifecycle, concurrency, historical data, and consumers**, not merely changing declaration keywords.

When encountering a global variable, ask: **"Should this value be identical for every call, who is allowed to change it, and what happens if one call reads after another call wrote?"**

The destination is not "zero global variables," but **truly stable constants used transparently, while mutable state sits at the proper scope under clear ownership**. Refactor only when evidence shows it improves correctness, isolation, and maintainability.

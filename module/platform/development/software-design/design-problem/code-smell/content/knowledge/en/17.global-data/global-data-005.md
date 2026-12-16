# Encapsulating Access Before Narrowing State Scope

> **Chapter:** Global Data  
> **Focus:** Shared state can be read or mutated from many sites, making behavior depend on call order and hard to test. When it cannot be eliminated right away, **encapsulate every access path to establish a control boundary**, then **narrow its lifetime and ownership scope** according to actual needs. Do not treat moving a global variable into a singleton as solving the code smell.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize **Global Data** in multiple forms: module variables, mutable singletons, static fields, shared caches, framework contexts, and persisted data updated by multiple components.
2. Distinguish **intentionally immutable** global data from **shared mutable state**, and distinguish encapsulating access from actually narrowing state scope.
3. Map **readers, writers, initialization points, lifetimes, and indirect access paths** before changing design.
4. Execute a safe refactoring sequence: **Encapsulate Variable → centralize read/write paths → make dependencies explicit → move state to the right scope → remove legacy bridges**.
5. Use tests, boundary conditions, interleaved request scenarios, and contract checks to evaluate whether hidden dependencies, data leakage, and concurrent update bugs truly decreased.

## 1. When Is Global Data a Code Smell?

**Global Data** is data accessible by many parts of a program without explicitly declaring the dependency at those parts' interfaces. In practice, "global" can mean process-wide, a widely imported module, a dependency-injection container, or a shared storage resource.

TypeScript example:

~~~typescript
// appState.ts
export let currentMarket = "VN";

export function setCurrentMarket(market: string): void {
  currentMarket = market;
}

// pricing.ts
import { currentMarket } from "./appState";

export function shippingFeeVnd(): number {
  return currentMarket === "VN" ? 25_000 : 150_000;
}
~~~

The function **shippingFeeVnd()** appears to have no inputs, yet its result depends on **currentMarket**, which was mutated earlier. To understand the result, a maintainer must trace **every call to setCurrentMarket**, when those calls occur, and the state's lifetime.

The concern is not merely the **global** syntax. It is an **implicit dependency on state that can mutate outside the function's boundary of responsibility**.

### 1.1. Not All Broadly Scoped Data Is Bad

~~~typescript
const MILLISECONDS_PER_SECOND = 1_000;
const PUBLIC_API_VERSION = "v2";
~~~

These two constants can be used across modules without mutation issues. If they are **fixed, well-defined values**, sharing them is usually simple and sensible.

By contrast:

~~~typescript
let currentLearnerId = "";
let requestRole = "LEARNER";
let lastPriceQuoteVnd = 0;
~~~

These variables appear to belong to **one user, one request, or one calculation**, not the entire process. Placing them at module scope can introduce call-order dependence and mix information across workflows.

**There is no rule that "global is always wrong."** Ask **who owns the data, where it can be modified, whether values differ across requests, and which invariants must be protected**.

### 1.2. Signs Worth Investigating

| Sign | Risk | What to Verify |
| --- | --- | --- |
| A function takes no parameters yet output changes based on a prior request. | Hidden dependency; order-dependent tests. | Which module variable, singleton, or storage does the function read? |
| A variable is set in a controller and read in another service. | Data leakage or wrong policy across requests. | Does the variable genuinely belong to request scope? |
| Tests pass alone yet fail when the full suite runs. | Global state left behind between tests. | Are setup/teardown and initial state explicit? |
| Multiple setters or direct writes to static fields exist. | Dispersed invariants; unclear last writer. | Who has write permission, and do they share the same validation? |
| Increasing number of singletons to "avoid globals." | Changing form without reducing hidden dependencies. | Do constructors/methods declare their dependencies? |
| A mutable cache lets callers grab objects and mutate them. | Cached values drift uncontrollably; aliases are hard to trace. | Do getters return copies, readonly views, or live references? |
| After refactoring, dozens of parameters are threaded through every function. | Scope or contract choice may be off. | Which use case, request, component, or domain entity owns the data? |

## 2. Distinguishing Forms of Shared State

"Global" has more than one implementation mechanism. Different forms create different **sharing scopes and remedies**.

| Form | Example | Who Shares It | Evaluation Direction |
| --- | --- | --- | --- |
| **Module-level mutable variable** | **let activeMarket = "VN"**. | Imports of the same module instance. | Reduce write paths and move to input/context if per-request. |
| **Static mutable field** | **AppContext.currentTenant**. | Everywhere accessing that type/class in the same runtime. | Can hide dependencies and cause test interference. |
| **Singleton service with mutable field** | **CurrentUserService.currentUser**. | Callers receiving the same instance. | Naming something **Service** does not create request isolation; check DI lifecycle. |
| **Global mutable collection/cache** | **Map<id, CartState>**. | Multiple callers or requests in the process. | Control write rights, copies, TTL, versions, and invalidation. |
| **Request-local context** | Auth/user/locale attached to a request. | Only steps belonging to the defined request. | Suitable when lifecycle is managed, not a process global. |
| **Database/shared store** | One inventory row updated by multiple workers. | Multiple processes or services. | Transactions, write rights, versioning, and idempotency matter more than module variables. |
| **Shared invariants** | Unit conversion constants, schema versions. | Many reading modules. | Usually acceptable if scope and authoritative source are clear. |
| **Immutable post-startup process config** | Connection endpoints, default timeouts. | Components of a single instance. | Can inject immutable config; do not confuse with per-tenant config. |

**Note on JavaScript/Node.js:** A module-scoped variable is typically shared among imports of **the same module instance within one runtime**. It is **not automatically** shared across separate processes, worker threads, server instances, or machines. That does not make it safe: concurrent async requests in one instance can still observe one another's state.

### 2.1. Intended Scope and Actual Scope Can Diverge

| Data | Potentially Reasonable Scope | Sign the Scope Is Too Wide |
| --- | --- | --- |
| Authenticated user identity | One request/session per contract. | Placed in process singleton and overwritten per request. |
| Market used for quoting | One quote or request, depending on requirements. | Every request must call **setActiveMarket** before calculating. |
| Retry count of a job | One execution/job. | Shared static counter across all jobs. |
| Public reference-data cache | Process or shared cache with clear invalidation. | Callers can deeply mutate cached objects anytime. |
| Finalized fee policy | One quote/historical transaction. | Always reads current global policy when re-exporting old quotes. |
| HTTP server configuration | Process when config does not vary per request. | Request A mutates timeout so request B uses the wrong one. |

When a variable is named **globalState** yet only has meaning within a single calculation, the problem is not renaming it. You must **transfer ownership to the right lifecycle**.

## 3. Why Encapsulate Before Narrowing Scope?

In existing codebases, global data is often read and mutated in many places. Deleting it or changing its scope immediately risks missing a consumer and unintentionally altering behavior.

A pragmatic workflow is:

1. **Map** read/write paths and the meaning of the data.
2. **Encapsulate the global variable** behind a clearly named access API, stopping new uncontrolled write paths.
3. **Migrate callers** to that API and verify behavior within the current scope.
4. **Determine the right scope** (request, operation, entity, component, process config, or persistent store).
5. **Make dependencies explicit**, using parameters, immutable contexts, constructor injection, or appropriate boundaries.
6. **Remove the legacy global access API** once all callers and runtime wiring have been handled.

### 3.1. Two Steps to Keep Distinct

| Step | What Actually Changes | What Is Not Automatically Solved |
| --- | --- | --- |
| **Encapsulate Variable** | Replaces free access with **get/set** or functions with centralized write control. | State **is still shared** across requests; races or order dependence may remain. |
| **Narrow Scope / Explicit Dependency** | Moves value to the owner or input of the right use case/request; business paths stop reading mutable globals. | If concurrent writers exist in DB/cache, consistency must be handled there. |

After completing step 1 alone, you can say **access locations are better controlled**, not that "the Global Data smell is eliminated."

### 3.2. Do Not Equate "Global" with "Singleton"

~~~typescript
class MarketContext {
  private currentMarket = "VN";

  setMarket(value: string): void {
    this.currentMarket = value;
  }

  getMarket(): string {
    return this.currentMarket;
  }
}

export const marketContext = new MarketContext();
~~~

The new class has a private field and named methods, yet **marketContext** remains a single shared instance. If controllers A and B both set its market, cross-request leakage remains possible.

This can be a valid **transitional step** to centralize access paths. It is **not** the final architecture if market must vary per request.

## 4. Running Example: Shipping-Quote Market Stored in a Global Variable

Suppose an e-commerce platform has two illustrative markets:

- **VN**: domestic standard shipping **25,000 VND**, free when subtotal is **500,000 VND or more**, express shipping **50,000 VND**.
- **SG**: for simplicity, flat shipping converted and quoted at **150,000 VND**, with no domestic free threshold applied.
- A request must receive fees for **that specific request's market**.
- Inputs are already validated; **subtotalVnd** is a non-negative integer VND and **mode** is **STANDARD/EXPRESS**.
- The function only calculates fees; it does not finalize transactions, write to a database, or emit notifications.

These numbers are **lesson assumptions only**, not real shipping policies. Expressing all fees in VND assumes a common quoting currency in the app, not that SG transactions occur in VND in reality.

### 4.1. Initial Design: Global Setter Called Before Calculation

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = Readonly<{
  subtotalVnd: number;
  mode: DeliveryMode;
}>;

let activeMarket: Market = "VN";

function selectMarket(nextMarket: Market): void {
  activeMarket = nextMarket;
}

function quoteShippingFeeVnd(input: ShippingInput): number {
  if (activeMarket === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  selectMarket(market);

  // Illustrates an async step such as loading other data before quoting.
  await Promise.resolve();

  return quoteShippingFeeVnd(input);
}
~~~

Here **quoteShippingFeeVnd** has clear inputs yet **omits market**. The outcome depends not only on **input**; it depends on **which request called selectMarket most recently**.

Under a sequential non-interleaved flow, the bug may stay hidden. When **two calls await Promises**, the picture changes.

### 4.2. Two Interleaved Requests Reveal the Bug

~~~typescript
const input: ShippingInput = {
  subtotalVnd: 600_000,
  mode: "STANDARD"
};

const [vnFee, sgFee] = await Promise.all([
  handleQuote("VN", input),
  handleQuote("SG", input)
]);

// Result under initial code:
// vnFee = 150_000; sgFee = 150_000.
// Whereas business expectation is:
// VN = 0; SG = 150_000.
~~~

Because both calls run synchronously up to **await Promise.resolve()**, call A writes **VN**, call B writes **SG**, and then continuations run. Both fee calculations read the final global value **SG**.

This occurs even though JavaScript in the example runs on a single event loop: **async interleaving** between execution segments is enough to create timing dependence.

**Key observation:** This is a behavioral bug against the contract "each request uses its own market." Fixing it to return **0** for VN is **fixing a confirmed bug**, not a refactoring preserving *all* current behavior. Separate **existing behavior** from **desired behavior** when writing tests.

### 4.3. Diagram of Old Data Paths

~~~mermaid
flowchart TD
    A["Request A: VN"] --> SA["selectMarket(VN)"]
    B["Request B: SG"] --> SB["selectMarket(SG)"]
    SA --> G["activeMarket: mutable global"]
    SB --> G
    G --> QA["A's quoteShippingFeeVnd"]
    G --> QB["B's quoteShippingFeeVnd"]
    QA --> R1["A may use SG"]
    QB --> R2["B uses SG"]
~~~

**The issue is not just two writers.** In a real system, jobs, test setups, message handlers, or callbacks might also mutate market. To understand correctness, inventory **all write paths and all read paths**.

## 5. Step 0: Inventory Access Rights and Determine Data Scope

Before writing new code, record information about the suspected global state.

### 5.1. Read/Write Map

| Component | Action | Read or Write? | Proper Scope | Risk |
| --- | --- | --- | --- | --- |
| **HTTP controller** | Extracts market from authenticated request. | Writes to current activeMarket. | Request. | Another request overwrites before fee calculation. |
| **Pricing module** | Chooses thresholds/fees by market. | Reads activeMarket. | Quote/request. | Depends on call history. |
| **Background job** | Generates periodic quotes across markets. | May write activeMarket. | Per job/quote. | Results depend on job processing order. |
| **Tests** | Sets market to run cases. | Writes then reads. | Per test. | Suite fails when run in parallel or reordered. |
| **Monitoring/logging** | Records which market was used for calculation. | Reads. | Same calculated quote. | Log records a market different from the result if global changed. |
| **Public API/adapter** | Accepts market or default value. | Passes or normalizes. | Input boundary. | Invalid values, wrong tenant fallback. |

This is an **illustrative table**, not proof these components definitely exist. In a real codebase, record concrete paths/callers and mark each as **checked**, **unchecked**, or **not applicable**.

### 5.2. Finding Direct and Indirect Access

One search for **activeMarket =** is not enough:

- Is a **setter** called indirectly from callbacks or event handlers?
- Is an object holding state passed to helpers that mutate its fields?
- Is a **DI singleton** created at the composition root and imported everywhere?
- Do test mocks/module resets alter initial values?
- Does a framework load state names or constructors via config, reflection, or plugins?
- Do flows save/restore market in caches or databases?
- Does code read market after **await** assuming it still belongs to the same request?

**Search scope matters:** Seeing no callers within one package is insufficient proof that public APIs or other plugins do not call the setter.

### 5.3. State Invariants and Ownership Explicitly

For this example, the invariant can be written as:

> Every quote call must use the **market passed with that call**, regardless of other requests currently calculating or recently completed.

Hence, mutable state at process scope **does not fit** per-request market data. A separate **PricingContext** per quote satisfies the requirement far more clearly.

If the actual requirement were **one fixed market for the entire deployment**, the conclusion might differ: market would be immutable **startup configuration**, not per-request mutable state. Therefore, **verify the use case before narrowing scope**.

## 6. Step 1: Encapsulate Access While Temporarily Preserving Old Scope

Instead of letting modules read/write an exported variable directly, wrap the state in a module with an explicit API. This is an **intermediate stage**, not the end state.

~~~typescript
// marketAccess.ts — transitional version.
type Market = "VN" | "SG";

const marketAccess = (() => {
  let currentMarket: Market = "VN";

  return {
    getMarket(): Market {
      return currentMarket;
    },
    setMarket(nextMarket: Market): void {
      currentMarket = nextMarket;
    }
  };
})();
~~~

Legacy callers replace **activeMarket** with:

~~~typescript
// pricing.ts — still uses global scope during transition.
function quoteShippingFeeVnd(input: ShippingInput): number {
  const market = marketAccess.getMarket();
  if (market === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

// controller.ts — transitional stage.
async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  marketAccess.setMarket(market);
  await Promise.resolve();
  return quoteShippingFeeVnd(input);
}
~~~

In practice, snippets in Sections 4 and 6 represent **alternative versions**; do not place two same-named function definitions in the same module. Once all authorized imports/callers are migrated, **stop exporting mutable variables directly**.

### 6.1. What Does This Step Improve?

1. All contract-level writes flow through **setMarket**; from there you can trace call sources or temporarily add verified validation.
2. Reviewers have one spot to search for **getMarket/setMarket** and inventory consumers.
3. The underlying implementation can evolve during migration without rewriting everything simultaneously.
4. The write API can be marked **legacy/transitional**, stopping new features from taking process-scope dependencies.

### 6.2. What Does This Step **Not** Improve Yet?

- **currentMarket** is still one variable shared across the module instance.
- Two requests can still interleave **setMarket → await → getMarket**.
- Getters do not explicitly declare market in the quote function's signature.
- Singletons can still leak state across tests or tenants.
- **Private** fields or closures only restrict access syntax; they grant neither atomicity nor request isolation.

**Do not report "Global Data fixed" after this step.** This establishes a **control point for safe transition**, while the goal remains reducing reliance on shared state.

### 6.3. Should Validation Be Added Immediately Upon Encapsulation?

If legacy code accepted any string and the new **setMarket** rejects unsupported codes, the accepted input domain has changed. That may match requirements, yet it is **no longer pure behavior-preserving refactoring**.

Define the HTTP/JSON input contract: runtime parsers/validators must decide which markets are accepted; TypeScript's **Market** union does not validate network strings automatically. Split contract changes into a separate step with dedicated tests if consumers are affected.

### 6.4. Avoid Treating Temporary Logging as a Long-Term Fix

Temporary logs/traces can be added on **setMarket** calls during investigation, without logging sensitive data, tokens, or user data beyond monitoring needs. Logging never makes multiple requests sharing one variable safe.

## 7. Step 2: Turn Market into an Explicit Dependency of the Calculation

Once market is confirmed to belong to **a single quote**, pass it via that call's input/context instead of consulting a global variable.

### 7.1. Small Context Type and Pure Calculation

~~~typescript
type Market = "VN" | "SG";
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = Readonly<{
  subtotalVnd: number;
  mode: DeliveryMode;
}>;

type PricingContext = Readonly<{
  market: Market;
}>;

function quoteShippingFeeVnd(
  input: ShippingInput,
  context: PricingContext
): number {
  if (context.market === "SG") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

async function handleQuote(
  market: Market,
  input: ShippingInput
): Promise<number> {
  const context: PricingContext = Object.freeze({ market });

  // Simulate an execution suspension point like the old code.
  await Promise.resolve();

  return quoteShippingFeeVnd(input, context);
}
~~~

In the final snippet, **market** is a primitive value placed into a per-call context; **Object.freeze** protects this simple object from property mutations at runtime. TypeScript's **Readonly** adds compile-time support, though it does not validate external inputs at runtime.

Even more important than freezing the object is that **no path calls marketAccess.getMarket()** inside the new fee calculation. For identical inputs and context, the outcome does not depend on any other request.

### 7.2. Re-testing Two Interleaved Requests

~~~typescript
const input: ShippingInput = {
  subtotalVnd: 600_000,
  mode: "STANDARD"
};

const [vnFee, sgFee] = await Promise.all([
  handleQuote("VN", input),
  handleQuote("SG", input)
]);

// vnFee = 0.
// sgFee = 150_000.
~~~

Each call retains its own **PricingContext** across **await**. Request B arriving later cannot alter request A's **context.market**.

### 7.3. Diagram After Narrowing Scope

~~~mermaid
flowchart LR
    A["Request A: VN"] --> CA["PricingContext A"]
    B["Request B: SG"] --> CB["PricingContext B"]
    CA --> QA["quoteShippingFeeVnd(input, context A)"]
    CB --> QB["quoteShippingFeeVnd(input, context B)"]
    QA --> RA["Fee A: 0 VND"]
    QB --> RB["Fee B: 150,000 VND"]
~~~

No arrow goes from request B into A's context. This independence is a **new boundary proven by API structure**, not merely a promise that callers will invoke setters in the right order.

### 7.4. When Is a Single Parameter Enough Without a Context Object?

If a function needs only **market** and no other shared data group, the signature:

~~~typescript
function quoteShippingFeeVnd(
  input: ShippingInput,
  market: Market
): number {
  // Same calculation as above.
  return market === "SG" ? 150_000
    : input.mode === "EXPRESS" ? 50_000
    : input.subtotalVnd >= 500_000 ? 0
    : 25_000;
}
~~~

is equally reasonable. **PricingContext** helps when it represents a quote contract, passes through multiple steps, or carries other values genuinely belonging to **the same evaluation** (such as a verified policyVersion).

Do not invent a **RequestContextEverything** with dozens of unrelated fields just to replace one global. An oversized context can create artificial **Data Clumps**, hide dependencies, and complicate tests.

## 8. Migrating Callers Without Creating Two Decision Sources

Once the new API exists, the hard part is **migrating all call paths accurately**.

### 8.1. Group-Based Migration Strategy

1. Keep legacy code via **marketAccess** solely for **unmigrated callers**.
2. Migrate fee-calculation request callers to **quoteShippingFeeVnd(input, context)**.
3. Migrate background jobs to use one context per job or quote, rather than setting market on a singleton before running.
4. Migrate tests to construct their own contexts and stop assuming prior tests set the market.
5. Verify logging/tracing reads market from **the exact context used for fee calculation**, rather than reading a global a second time.
6. Check runtime configs, DI wiring, and out-of-repo consumers if the legacy API was public.
7. Once no supported legacy callers remain, remove **marketAccess** per migration and compatibility plans.

During transition, avoid writing **two independent versions of the fee logic** (one in the old facade, one in the new function). While both coexist, **keep decisions in one source** and let the old path delegate to the new one within contract limits. Still, a bridge using global market retains interleaving risks for legacy callers until they are fully migrated.

### 8.2. Do Not Use a Global Fallback in the New API

~~~typescript
function quoteShippingFeeVnd(
  input: ShippingInput,
  context?: PricingContext
): number {
  const market = context?.market ?? marketAccess.getMarket();
  // ...
  return market === "SG" ? 150_000 : 25_000;
}
~~~

**The snippet above illustrates a risky choice, not recommended code.** An optional context lets new callers forget to pass market and silently depend on global state again. Moreover, the fee body here omits EXPRESS/free-threshold rules, so it must not replace the full function.

If compatibility is needed, it is usually clearer to separate **legacyQuoteShippingFeeVnd(input)** at the old boundary and **quoteShippingFeeVnd(input, context)** with a **required** context. That catches unmigrated callers instead of silently falling back.

### 8.3. A Temporary Bridge Must Have Removal Criteria

| Item | What to Record |
| --- | --- |
| **Callers still on legacy** | Explicitly list supported modules, jobs, and public consumers. |
| **Remaining risk** | May read another request's market while still using process scope. |
| **Tests or safeguards** | Regression tests, restricted legacy usage paths, and call monitoring where appropriate. |
| **Removal criteria** | All supported callers migrated or API properly deprecated by version. |
| **Owner** | Team owning the endpoint/package and realistic migration timeline. |

Do not leave a legacy singleton around indefinitely just because "it is only used in a couple of places"; that becomes where bugs return as features grow.

## 9. Dependency Injection: Proper Scope Matters More Than Interface Names

Many teams replace global variables with a **Service** and inject it via constructors:

~~~typescript
class PricingService {
  constructor(private readonly marketProvider: MarketProvider) {}

  quote(input: ShippingInput): number {
    return quoteShippingFeeVnd(input, {
      market: this.marketProvider.market
    });
  }
}
~~~

This snippet assumes **MarketProvider** already has a contract. If **MarketProvider** is a **mutable singleton** storing market per request, injecting it only makes the dependency visible; cross-request leakage remains possible.

Conversely, if the DI container creates **MarketProvider per request scope** with a properly configured lifecycle, it can fit. Verify:

- Is the binding **singleton**, **transient**, or **request-scoped**?
- Where is the provider initialized from authenticated request data?
- Does anything capture a request-scoped provider inside a singleton longer than the request?
- How do background jobs, websockets, and message handlers without HTTP requests handle context?
- Do integration tests run concurrent requests with two interleaved markets?

**Changing a constructor does not automatically change lifetime.** An object named **RequestContext** initialized once at startup is still shared mutable state if mutated internally.

### 9.1. Process Configuration Differs from Request Data

~~~typescript
type AppConfig = Readonly<{
  defaultTimeoutMs: number;
  baseCurrency: "VND";
}>;

function createPricingService(config: AppConfig): PricingService {
  // Initialize stable startup dependencies per app design.
  // ...
  throw new Error("Implementation omitted");
}
~~~

This is an **illustrative shape**, not a complete factory. **defaultTimeoutMs** or **baseCurrency** can belong to deployment scope if invariant per request. Do not force every process-scoped value into a per-request context.

**The point is determining the right scope for each value**, not "everything via constructor" or "everything via parameters."

### 9.2. Contexts Propagating Too Far Also Signal a Design Check

If every utility, serializer, and math helper accepts a **RequestContext** packing user, token, market, locale, tenant, DB connection, and feature flags, dependencies have sprawled.

Pass the **minimum values** a function actually needs:

- Fee calculation needs **market** and order data.
- Number formatting needs **locale**.
- Resource access needs **authorization context** at the appropriate boundary.
- Monetary addition needs neither user nor session.

This balances **explicit dependencies** with **avoiding bloated APIs**.

## 10. Two-Phase Testing: Preserving Old Behavior and Intentionally Fixing Bugs

When simplifying Global Data, separate two kinds of tests:

1. **Characterization/regression tests**: lock down existing behavior along confirmed valid paths, such as sequential market fee formulas.
2. **Acceptance tests for confirmed bugs**: express the new/required contract, such as interleaved requests never mixing markets.

Do not treat a test where two requests return the same global fee as **a contract to preserve**. That reproduces the bug, useful to prove root cause before fixing.

### 10.1. Deterministic Test Illustrating the Legacy Bug

The following uses definitions from the **initial version in Section 4**:

~~~typescript
describe("legacy global market", () => {
  const input: ShippingInput = {
    subtotalVnd: 600_000,
    mode: "STANDARD"
  };

  it("works when each request finishes before the next starts", async () => {
    expect(await handleQuote("VN", input)).toBe(0);
    expect(await handleQuote("SG", input)).toBe(150_000);
  });

  it("reproduces leakage when requests overlap", async () => {
    const [vnFee, sgFee] = await Promise.all([
      handleQuote("VN", input),
      handleQuote("SG", input)
    ]);

    // Bug characteristic of legacy implementation,
    // not correct behavior that production should preserve.
    expect(vnFee).toBe(150_000);
    expect(sgFee).toBe(150_000);
  });
});
~~~

With **await Promise.resolve()** in the illustrated spot, both calls write the global before continuations execute, so this test deterministically reproduces the bug in that code model. In real code with complex I/O or scheduling, use timing-control tools to avoid flaky race tests.

### 10.2. Policy and Request Isolation Tests After the Change

The following uses **quoteShippingFeeVnd(input, context)** and **handleQuote(market, input)** from Section 7:

~~~typescript
describe("request-scoped pricing context", () => {
  const input: ShippingInput = {
    subtotalVnd: 600_000,
    mode: "STANDARD"
  };

  it("uses the market of each overlapping request", async () => {
    const [vnFee, sgFee] = await Promise.all([
      handleQuote("VN", input),
      handleQuote("SG", input)
    ]);

    expect(vnFee).toBe(0);
    expect(sgFee).toBe(150_000);
  });

  it.each([
    [499_999, 25_000],
    [500_000, 0],
    [500_001, 0]
  ])("keeps VN standard shipping threshold %i", (subtotal, fee) => {
    expect(quoteShippingFeeVnd(
      { subtotalVnd: subtotal, mode: "STANDARD" },
      { market: "VN" }
    )).toBe(fee);
  });

  it("does not waive VN express shipping", () => {
    expect(quoteShippingFeeVnd(
      { subtotalVnd: 700_000, mode: "EXPRESS" },
      { market: "VN" }
    )).toBe(50_000);
  });

  it("does not leak the previous request into a later request", async () => {
    await handleQuote("SG", input);
    expect(await handleQuote("VN", input)).toBe(0);
  });
});
~~~

These tests prove the calculation and market isolation within the **pure model of the example**. They do not prove globals were removed everywhere in the system, nor do they verify DI wiring, tenant authorization, historical data, or multi-instance server behavior.

### 10.3. Input-Boundary and Integration Tests

When market comes from HTTP headers, JWTs, hostnames, or tenant info:

- **Never trust** a raw **market** string from the client if access rights depend on market/tenant; map from authenticated data and enforce authorization per contract.
- Parse/validate runtime values: TypeScript union **"VN" | "SG"** does not validate JSON at runtime.
- Test two requests with distinct credentials/tenants at the real API layer, not just pure function calls.
- Test background jobs or workers with isolated contexts, especially when the runtime reuses instances.
- Test setup/teardown without relying on globals mutated by an earlier test.

**Do not use context isolation as a substitute for authorization.** Context merely supplies data to logic; validity and data ownership must still be enforced at appropriate boundaries.

## 11. Encapsulating State Does Not Equal Concurrent-Update Protection

The example above is **request-context leakage**. Another form of Global Data involves **multiple requests updating genuinely shared business state**, such as inventory or voucher redemptions.

~~~typescript
const sharedStock = { available: 2 };

async function reserveOne(): Promise<boolean> {
  const current = sharedStock.available;
  if (current <= 0) return false;

  await Promise.resolve();
  sharedStock.available = current - 1;
  return true;
}
~~~

Two calls can both read **2**, both write **1**, and both report successfully reserving an item. Wrapping **sharedStock.available** in **stockRepository.get()/set()** does not solve **lost updates** if both still read–write from the same stale version.

### 11.1. Two Different Problems Need Two Different Solutions

| Problem | Example | Core Solution |
| --- | --- | --- |
| **Per-request state placed globally** | Request A's market overwritten by B. | Move market into each request's context/input. |
| **Genuinely shared state written concurrently** | Two requests decrementing inventory together. | Use atomic operations, transactions, or appropriate locking/optimistic concurrency. |

A single codebase can have **both**. A per-request object does not keep shared DB inventory safe; a global lock does not fix one request reading another request's market.

### 11.2. Versioning and Out-of-Process Shared Data

With a database, an optimistic concurrency pattern might look like:

~~~text
READ inventory WHERE sku = X
  -> available = 2, version = 7

UPDATE inventory
SET available = 1, version = 8
WHERE sku = X AND version = 7
  -> 1 row updated: success
  -> 0 rows updated: conflict or changed, handle per policy
~~~

This is a conceptual model: real systems must also guarantee database transactions/atomicity, stock preconditions, network errors, retries, and possibly conditional decrement statements instead of load-then-save.

**Wrapping a database in a singleton repository only clarifies access paths; it does not replace version-checked writes.**

## 12. Choosing the Right Boundary Based on the Data

No single technique fits all global state. Common cases:

| Current Data | Possible Target Design | Why |
| --- | --- | --- |
| **currentMarket** varying per request | **market** parameter or per-quote **PricingContext**. | Every request must remain independent. |
| Global **currentUser** | Authenticated auth context, request-scoped. | Prevents mixing user/tenant data. |
| **currentLocale** set in controller | Locale value passed to formatter or appropriate request context. | Rendering does not depend on prior requests. |
| **featureFlags** changing only on deploy | Immutable app config injected at startup. | Process scope can fit if invariant across tenants. |
| **tenantFeatureFlags** | Per-tenant/versioned config and properly scoped/keyed cache. | Do not treat tenants A and B as sharing one config. |
| Mutable **sharedPriceQuote** | Immutable quote result per calculation or finalized snapshot. | Historical values are not altered by new quotes. |
| Job **randomSeed** | RNG instance tied to job or injected random source. | Other tests and jobs do not interfere with random sequence. |
| Global **inMemoryCache** | Cache service with clear owner, keys, TTL, invalidation. | Cache genuinely needs sharing but requires read/write contracts. |
| **inventoryCounter** modified by services | Repository/domain operation with concurrency control. | Sharing is real; atomicity must be protected. |
| Mutable **testGlobalFixture** | Fresh fixture per test or reliable lifecycle reset. | Independent tests unaffected by execution order. |

### 12.1. What Should Not Be Mechanically "Narrowed"?

If a country-code catalog is loaded once, immutable for the process lifetime, and **read-only** across requests, cloning it per request adds overhead without improving correctness.

If a cache exists to reduce database queries, turning it into a local variable inside each function destroys its purpose and raises system load. Instead, **encapsulate the cache and control invalidation**, rather than forcing it into request scope.

## 13. Using Asynchronous Context Responsibly

Some runtimes, such as Node.js, support attaching data to asynchronous execution flows, e.g., **AsyncLocalStorage**. It can help propagate request metadata for logging/tracing across layers without adding the same parameter to every function.

However:

- It operates only within **an async context scope** properly initialized and maintained; not every callback, job, or integration stays inside the expected context automatically.
- Reading context remains **a form of implicit dependency**, even though it is no longer a simple process-global variable.
- Authorization data must be validated at the boundary, not trusted merely because it appears in context.
- Background jobs, message handlers, and separate workers must establish their own appropriate contexts.
- Request isolation and critical paths should be tested, especially with frameworks, task queues, or callback libraries managing async contexts differently.

In the quoting example, passing **market** directly is easy to verify because it is a **business input to the calculation**. Asynchronous context may suit cross-cutting metadata like trace IDs, rather than hiding all domain dependencies.

### 13.1. Why Not Treat Thread-Local Storage as Magic?

In multithreaded runtimes, thread-local storage can bind data per thread, yet **requests do not necessarily stay pinned to one thread**. Thread pools, coroutines, and async tasks can switch execution threads or reuse threads for other requests.

Solutions must match the **actual execution model of the runtime**, not just swap **static currentUser** for another "local" mechanism without checking lifetimes.

## 14. Related Refactoring Techniques

| Proven Problem | Technique to Consider | Expected Impact | Risks to Check |
| --- | --- | --- | --- |
| Many modules directly access a public mutable variable. | **Encapsulate Variable**. | Single point controlling read/write paths during migration. | Still global state; does not create request isolation by itself. |
| Setter writes values without enforcing invariants. | Replace setter with **domain-meaningful APIs**. | Write access tied to validity rules. | Do not just rename the setter while leaving unconditional writes open. |
| Function reads globals yet depends on request data. | **Explicit Parameter / Introduce Parameter Object**. | Exposes inputs in signature; independent tests. | Oversized parameter objects with unrelated fields. |
| Service holds mutable singleton per request. | **Change Scope / DI request scope**. | Each request gets its own instance/context. | Misconfigured DI or singleton holding a request reference. |
| Value used as a snapshot. | **Replace Mutable Reference with Immutable Value / Copy on Boundary**. | Consumers cannot mutate or skew finalized data. | Shallow copies, nested data, memory, live views vs. snapshots. |
| Function both reads and unexpectedly mutates globals. | **Separate Query from Modifier**. | Callers know which operations have side effects. | Separating check and mutation can break atomicity. |
| Many places apply the same rules to shared state. | **Move Method / Extract Class** toward owner. | Single source of decision, reducing Shotgun Surgery. | Creating a God Class or placing I/O in the wrong layer. |
| Shared DB/cache written concurrently. | **Atomic updates, transactions, version checks, idempotency**. | Protects consistent state across requests/processes. | Retries, deadlocks, conflicts, storage guarantee checks. |
| Global variable is merely immutable config. | **Immutable Config / Constructor Injection** if helpful for tests. | Clear config source invariant per request. | Do not turn every constant into a complex DI service. |

Do not choose techniques from a lookup table **"Global Data → singleton."** Mutable singletons often just **hide the exact same problem under an OOP shell**.

## 15. Connecting Global Data to Other Code Smells

| Smell | Overlap with Global Data | What to Distinguish |
| --- | --- | --- |
| **Mutable Data** | Global state with multiple writers, aliases, and side effects. | Mutable Data can stay confined inside one object; not all mutation is global. |
| **Large Class** | An oversized **AppContext** packing auth, pricing, UI, and job state. | A process config holding many immutable constants is not necessarily a God Object. |
| **Long Method** | Long function reads and alters globals across branches, making outcomes unpredictable. | Pure long functions have no global dependencies. |
| **Shotgun Surgery** | Changing global management forces edits across many callers; or write rules are scattered. | Many consumers reading a shared output is not necessarily a smell. |
| **Feature Envy** | External modules know and deeply mutate shared-state internals instead of calling the owner. | A simple DTO read is insufficient for a diagnosis. |
| **Primitive Obsession** | Global string **currentTenantId**, market, or status lacks type/domain validation. | Creating an enum does not fix wrong state scope. |
| **Data Clumps** | Several globals always travel together (tenantId, role, locale) with shared lifecycle. | Do not lump them into a mega-context if values have differing responsibilities. |
| **Speculative Generality** | Replacing one global with multi-layer factories/registries without a use case. | Real swap points for gateways/tests can still be worth keeping. |

For instance, replacing:

~~~typescript
let currentTenantId = "";
let currentRole = "";
let currentLocale = "";
~~~

with a **GlobalRequestContextSingleton** does not make requests independent. Conversely, creating three separate classes with heavy DI bindings is not automatically better than one small request context holding jointly authenticated fields. Design must follow **ownership, lifetime, and consumers**.

## 16. Using Evidence and Metrics to Evaluate

| Evidence/Metric | Useful For | Cannot Prove Alone |
| --- | --- | --- |
| **Global read/write site counts** | Prioritizing areas with many hidden dependencies. | That every global is dangerous; broad reads of immutable constants can be fine. |
| **Fan-in/fan-out and call graph** | Estimating caller migration scope. | Catching every callback, reflection call, or external consumer. |
| **Data flow/alias analysis** | Spotting state passed or mutated indirectly. | 100% precision in dynamic runtimes/frameworks. |
| **Bug and incident history** | Finding request leakage, test-order dependence, lost updates. | That one bug represents the entire design. |
| **Churn/co-change** | Seeing policy changes forcing edits across global consumers. | That all co-change indicates bad design. |
| **Test suite run in different orders** | Detecting tests skewed by leftover global state. | That runtime concurrency is safe just because tests pass. |
| **Request concurrency tests** | Checking if cross-request state mixes. | That one interleaving test covers every possible schedule. |
| **DB version conflicts** | Detecting concurrent overwrites on shared state. | That every conflict demands a global lock. |
| **Time to trace behavior** | Measuring reduced effort locating writers/readers before/after. | Without accounting for task type and team familiarity. |
| **Per-tenant/market error metrics** | Hinting at data leaks or wrong policy selection. | Correlation alone proving exact root cause. |

### 16.1. Success Criteria for the Market Example

After refactoring, verify:

1. **quoteShippingFeeVnd** receives market via input/context, reading no mutable globals.
2. Concurrent requests with different markets produce **independent, accurate results**.
3. No paths write market into a singleton from migrated controllers or background jobs.
4. Tests no longer require global setters in **beforeEach** to compute fees correctly.
5. Logs/traces record the market **actually used** to generate the quote.
6. If the old API was public, compatibility/deprecation is handled intentionally.
7. Unrelated context fields did not grow, nor was a registry built merely to hide passing a market.

**Measure success by behavior and actual change scope**, not just the count of globals deleted from one file.

## 17. Refactoring Process from Global Data to the Right Scope

### Step 1 — State Symptoms and Testable Scenarios

For example: "VN market quotes occasionally use SG fees when two requests interleave." Record inputs, expected output, observed output, environment, and impact. Do not start with "make every variable private" before knowing which bug you are solving.

### Step 2 — Identify Actual Scope vs. Needed Scope

Is the variable module-level, static field, singleton, or DB data? Does it genuinely vary per request, quote, user, session, or tenant? If it is immutable process config, do not turn it into request state.

### Step 3 — Inventory Readers, Writers, and Reference Holders

Search imports/exports, setters, getters, callbacks, DI bindings, framework hooks, caches, ORMs, jobs, plugins, and external consumers where applicable. Classify each site as **read**, **write**, **initialize**, or **hold alias**.

### Step 4 — Protect Valid Behavior and Reproduce Known Bugs

Write regression tests for each market's fee rules and boundary thresholds. Write an interleaved request test reproducing leakage; mark clearly that it demonstrates the **current bug**, not a contract to preserve post-fix.

### Step 5 — Encapsulate Variable

Route direct accesses through **marketAccess.get/set** as a bridge, migrate callers, and preserve sequential behavior. If changing validation/APIs, track that separately with tests.

### Step 6 — Make Dependencies Explicit and Migrate Scope Per Use Case

Introduce **PricingContext** or pass market directly; move data to the right owner and lifetime. Migrate controllers, jobs, services, and tests by group. Avoid silent fallbacks to globals in new APIs.

### Step 7 — Evaluate Side Effects, Concurrency, and Data History

If the new state becomes transactional snapshot data, confirm finalization timing and historical storage. With shared DB/caches, verify transactions/versions/invalidation. With DI, test real request scope and lifecycles.

### Step 8 — Remove Legacy Bridges Conditionally

Delete global accessors only once all supported consumers have migrated, or manage breaking changes via deprecation/versioning. Do not delete public APIs solely because internal repo searches return zero usages.

### Step 9 — Re-evaluate Against the Original Scenario

Run concurrency/integration tests, inspect read paths and dependency graphs, verify test-order independence, and compare edit scope when adding a new market. If a giant new context emerged, narrow the contract again.

## 18. Applied Scenarios and Counterexamples

### Scenario A — **currentUser** in a Singleton

A controller writes **CurrentUserHolder.userId** and another service reads it for authorization checks. Two requests from different users interleave.

**Diagnosis:** high data/authorization leakage risk. Authenticate identity at the request boundary, pass proper principal/authorization context, and test request isolation. Do not treat **private static userId** as safer in scope than a public global.

### Scenario B — Global Unit-Conversion Constant

An application uses **MILLISECONDS_PER_SECOND = 1000** in many places, with no runtime setter.

**Diagnosis:** a well-defined technical constant; no need for per-request instances. Revisit only if naming/units confuse readers or precision issues arise, not simply because it is widely shared.

### Scenario C — Singleton Caching Reference Data

An application loads a country list into a process cache and returns **Array<Country>** directly to callers; one screen calls **sort()** on the returned array.

**Diagnosis:** no need to drop the cache, yet **returning a mutable reference** allows callers to mutate shared data. Apply Encapsulate Collection, snapshots, or immutable representations, specify invalidation, and test that readers cannot mutate owner data.

### Scenario D — **TestSettings** Causing Order-Dependent Tests

One test sets **TestSettings.featureEnabled = true**; the next test doesn't reset it and fails under a different run order.

**Diagnosis:** supply isolated test fixtures/contexts or controlled resets; even better, inject the dependency into the subject. Passing individually does not prove suite independence.

### Scenario E — Tenant Config Left at Process Scope

An application has **tenantShippingLimit** updated upon receiving requests. Tenants A and B have different limits, yet share one variable.

**Diagnosis:** analogous to market in the running example; map the authenticated tenant, fetch policy by key/version, and pass context into decisions. If policies are cached, key by tenant and manage validity.

### Scenario F — Moving to DI While Keeping a Mutable Singleton

A team changes **GlobalSession.userId** into **SessionProvider.userId** injected into every service; the container registers the provider as a singleton.

**Diagnosis:** dependencies may look clearer, yet request leakage remains. Verify actual scope/lifecycle and callers retaining references too long. Do not mark done just because importing a global variable disappeared.

### Scenario G — Genuinely Shared Global Data: Inventory

Two warehouses process orders updating quantities in the database simultaneously. Someone proposes a per-request **InventoryContext** and dropping transactions.

**Diagnosis:** inventory is real shared business state; per-request context only holds a stale copy and can still overwrite updates. Atomic updates/transactions/versioning and conflict policies are required; encapsulate business logic in an appropriate repository/aggregate.

### Scenario H — Logging Using Global "currentRequestId"

Middleware sets **currentRequestId** at module level, and services read it for logging. Two async requests easily mix IDs in logs.

**Diagnosis:** pass trace context, use framework request scope, or properly configured/tested async context; never a process-global variable. If using ambient context for logging, avoid shifting all domain logic to read ambient context too.

### Scenario I — Finalized Quote Re-reading Global Policy

A historical quote stores subtotal without saving market or fee version. When re-exported, the system reads **currentMarket** and current policy to compute fees.

**Diagnosis:** this is a **snapshot and policy-versioning** issue beyond swapping global variables. If contracts require reproducing past fees, store finalized values or sufficient audit data. Per-request context only isolates new calculations from each other.

### Scenario J — Global Flag Controlling Tests

**disableAllAuthorization = true** is set for tests without resetting; the same process also runs other API tests.

**Diagnosis:** this can be a severe security risk. Never place mutable authorization-bypass flags at process scope where tests run concurrently. Isolate test dependencies/policies per instance, control environment configuration, and prevent unapproved bypass paths from existing in real deployments.

## 19. Self-Check Exercises

### Exercise 1 — Encapsulation Is Not Narrowing

A team replaces **let currentTenantId** with class **CurrentTenantStore** offering **getTenantId/setTenantId**, yet registers the store as a singleton.

**Question:** Has the code smell been resolved?

**Hint:** Only access has been centralized. If tenant varies by request, a singleton store can still be overwritten by another request. Request-scoped ownership/context or passing the authenticated tenant to decision points is needed.

### Exercise 2 — Which Scope Fits?

Three values: **millisecondsPerSecond**, **currentUserId**, **inventoryAvailable**.

**Question:** Which can be a process constant, which belongs to request scope, and which is shared business state?

**Hint:** Unit conversion constant can be shared; currentUserId belongs to request/auth context; inventoryAvailable is shared data requiring transactions and consistency. Do not apply one solution to all three.

### Exercise 3 — Two Interleaved Fee-Quote Requests

In Section 4, request A sets **VN**, request B sets **SG**, and both read **activeMarket** after **await**.

**Question:** Why do both return the SG fee? Does Encapsulate Variable fix it by itself?

**Hint:** Both read the same variable last overwritten with SG by B. Getters/setters only change the access path; each quote must carry its own market context.

### Exercise 4 — Tests Green Yet Production Broken

Quote unit tests always set market and call the function immediately without **await**. Production has I/O between set and quote.

**Question:** What test is missing?

**Hint:** Interleaved request tests or integration tests simulating suspension points, plus DI lifecycle checks. Never assume runtime safety just because sequential tests pass.

### Exercise 5 — Replacing Global with Optional Parameter

A new function accepts **context?: PricingContext**, falling back to **marketAccess.getMarket()** when omitted.

**Question:** What is the biggest risk?

**Hint:** Callers omitting context are silently accepted, bringing back hidden dependencies. Require context on the new API and isolate any legacy bridge with a removal plan.

### Exercise 6 — Is a Singleton Cache Always Wrong?

A process cache stores verified reference data, callers read snapshots only, and TTL plus invalidation are present.

**Question:** Must it be turned into a per-request cache?

**Hint:** Not without compelling evidence. If data is genuinely shared and update policies are clear, a process cache can be valid and efficient. Test that mutable objects are not leaked and tenants cannot mix if tenant-specific data is involved.

### Exercise 7 — Does Thread-Local or Async-Local Solve Everything?

A team puts market into async-local storage and lets all fee functions read it without parameters.

**Question:** What improved and what still needs verification?

**Hint:** It can reduce leaks across async contexts when configured right, yet business dependencies stay hidden, background jobs/callbacks need explicit contexts, and lifecycle/runtime behavior must be tested. Since market is a direct input to quoting, an explicit parameter is often easier to verify.

### Exercise 8 — Lost Update in Storage

Two requests both read stock quantity **2**, update it to **1**, and save. The team builds a singleton **InventoryRepository** to centralize saves.

**Question:** Why is that insufficient?

**Hint:** A repository does not automatically make read–modify–write atomic. Atomic updates or versioning/transactions and business conflict handling are required.

### Exercise 9 — Legacy Public API Still Has Consumers

A package exports **setActiveMarket** to partner apps. Internal code no longer calls it.

**Question:** Can it be deleted immediately once internal grep returns zero matches?

**Hint:** Not if compatibility contracts remain. Check external consumers, deprecation/semver, and migration plans; zero internal matches do not equal zero users.

### Exercise 10 — An Oversized Context

After removing globals, every function accepts **AppContext** with 30 fields; even a formatter needing only locale receives tokens, tenant, DB connection, and market.

**Question:** What new problem appeared?

**Hint:** Hidden coupling inside a parameter object; functions know about or can access far more data than needed. Narrow contracts per use case, pass minimal values, and keep authorization at proper boundaries.

### Exercise 11 — Historical Snapshot

An order finalized shipping at 25,000 VND. After a policy update, re-exporting the order re-evaluates using current market rules and outputs 30,000 VND.

**Question:** Is moving market into request context enough?

**Hint:** No. Define historical data contracts and persist finalized fees or policy versions as required. Request context only isolates new calculations' inputs.

### Exercise 12 — One Global Is Config, One Global Is User State

An app has immutable **DEFAULT_TIMEOUT_MS** and per-request **ACTIVE_USER_ID**. A PR proposes deleting both and creating separate factories.

**Question:** Which approach balances KISS/YAGNI?

**Hint:** Keep or inject the process constant when beneficial, while moving ACTIVE_USER_ID into request/auth context. Do not build a framework for a clear constant; do not keep shared mutable user state just to save a parameter.

## 20. Global Data Diagnostic Note Template for Code Reviews

| Item | What to Record |
| --- | --- |
| **Suspected global value** | Which variable, cache, singleton field, static member, or shared record? |
| **Actual scope** | Module, process, request, thread, job, cache, or database? Multiple instances? |
| **Needed business scope** | Per quote, request, tenant, session, historical transaction, or deployment config? |
| **Source and normalization** | Where does input come from; parsed, validated, authenticated/authorized yet? |
| **Read paths** | Which functions depend implicitly; reads before/after await, jobs, or callbacks? |
| **Write paths** | Direct mutation, setters, stores, events, ORMs, plugins, public APIs, out-of-process writers? |
| **Invariants and impact** | Data mixing, wrong fees, historical drift, lost updates, authorization violations? |
| **Evidence** | Repro test, PR/incident, dependency graph, DI config, logs, business owner. |
| **Alternative hypotheses** | Could the data be an immutable constant or valid shared cache? |
| **Transitional step** | How to Encapsulate Variable and migrate callers; does the bridge have removal criteria? |
| **Target design** | Explicit argument, request context, immutable config, owning entity, or storage operation? |
| **Tests to keep and add** | Sequential regressions, concurrency, test isolation, runtime validation, snapshots, integration. |
| **Compatibility and migration** | Public exports, DI tokens, jobs, plugins, versions, deprecation, unknown consumers? |
| **Success criteria** | Fewer hidden dependencies, right scope, no cross-request reads, owned writers, contracts met. |

## Key Takeaways

- **Global Data is concerning when mutable with many implicit read/write sites.** A widely used immutable constant is not automatically a code smell.
- **Encapsulating access is a useful intermediate step:** centralizing getters/setters and tracing callers. It **does not create request isolation** or ensure concurrency safety by itself.
- **Narrow state to its verified lifecycle:** quote market belongs to quote/request, deployment config can belong to process, inventory belongs to controlled shared storage.
- **Singletons and DI are not automatic cures.** Verify actual lifecycle, scope, and whether dependencies are properly declared.
- **Passing domain dependencies explicitly** improves testing and reasoning, without creating an enormous context carrying unrelated data.
- **Test with two goals:** preserve valid existing behavior and reproduce/fix buggy shared-state behavior, especially interleaved requests.
- **Truly shared data also needs consistency:** transactions, optimistic locking, atomic updates, and idempotency cannot be replaced by getters/setters.
- **Do not delete legacy paths before verifying consumers.** Public APIs, plugins, and runtime wiring can depend on classes or functions invisible to static search.

When encountering a global variable, ask in order: **"Who is reading and mutating it?", "Which lifecycle does this value truly belong to?", "How do we route access through a controlled boundary and move state there without missing callers?"** That is how to apply **Encapsulate Variable** as a verified transitional step rather than hiding globals inside a new singleton.

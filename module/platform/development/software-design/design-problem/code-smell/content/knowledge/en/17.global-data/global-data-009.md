# Avoiding Turning Global Data into a Single Central Object Shared Everywhere

A common fix upon spotting **Global Data** is grouping global variables into an `AppContext` or `GlobalState` class:

~~~typescript
// Before:
let activeTenantId = "";
let currentDiscountRateBps = 0;

// After:
const appContext = {
  activeTenantId: "",
  currentDiscountRateBps: 0
};
~~~

The code looks tidier, yet **read/write access remains global**. Any place accessing `appContext` can overwrite another request's info. Wrapping variables in an object neither creates responsibility boundaries, alters state lifetime, nor eliminates hidden dependencies.

This is the focus of **"Avoiding Turning Global Data into a Single Central Object Shared Everywhere,"** in the **Global Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will learn how to spot globals **disguised as contexts or service locators**, verify their harm via execution flows and tests, and distribute data or dependencies by **usage scope and reasons to change**. This approach also helps diagnose **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** using evidence instead of mechanical edits.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why moving global variables into a **singleton object** does not necessarily resolve the Global Data smell.
- Distinguish **visibility**, **write permissions**, **lifetime**, and **state ownership**.
- Recognize variants: module-level mutable state, static fields, singletons, service locators, mutable context bags, and dependency containers queried from every class.
- Distinguish **immutable configuration**, **shared stateless resources**, **request-scoped data**, and **business state needing persistence**.
- Spot the risk of request A reading tenant B's data due to async processing and process-wide state.
- Propose refactorings using **explicit parameters**, **narrow interfaces**, **dependency injection**, **value objects**, or a fitting **composition root**.
- Write tests proving requests never interfere, dependencies aren't hidden, and existing behavior holds across structural changes.
- Check refactoring impact on workers, jobs, caches, authentication, rollbacks, deployments, and out-of-module consumers.

## 2. Global Data Is More Than Variables Outside Functions

An obvious global variable:

~~~typescript
let currentCurrency = "VND";

export function setCurrency(value: string): void {
  currentCurrency = value;
}

export function formatPrice(amount: number): string {
  // Caller passes no currency, yet result depends on
  // a value another part of the program may alter.
  return amount + " " + currentCurrency;
}
~~~

`formatPrice` appears to need only `amount`, yet its output depends on **the call history of `setCurrency` anywhere else**. Unit tests pass alone yet fail after a test that changed currency.

What warrants diagnosis is not declaration syntax alone. Examine four questions:

| Question | Investigation Example | Design Meaning |
| --- | --- | --- |
| **Who can see it?** | Every module can import `appContext` | Broad dependency surface |
| **Who can write it?** | Any caller can invoke `setActiveTenant` | Invariants can be broken |
| **How long does it live?** | Process lives days; requests last seconds | Easy to hold state past its lifetime |
| **Who owns the rule?** | Pricing, checkout, and notifications all mutate `AppContext` | Unclear change responsibility |

A value read from many places **is not automatically bad**. Mathematical constants or process-immutable configs can be shared reasonably. A stronger smell appears when **mutable data or dependencies with mismatched lifetimes are pooled into one shared space** and callers cannot see their dependencies in contracts.

### 2.1. Three Kinds of Dependencies to Distinguish

- **Data dependencies:** a function needs `tenantId`, currency, timezone, or pricing inputs for the current call.
- **Capability dependencies:** a function needs a `DiscountPolicy` or `OrderRepository` to perform work.
- **Shared-state dependencies:** multiple components read/write the same `activeTenantId` or `currentOrder` variable.

Lumping all three into `AppContext` creates the illusion of "passing just one parameter" while erasing semantic boundaries. A service should not gain access to repositories, secrets, request identity, and whole-app settings when it only needs to read a discount policy.

## 3. Case Study: Multi-Tenant Quoting on One Server

Suppose an e-commerce platform serves multiple stores/tenants inside one Node.js process. Each tenant has its own discount rate in a hypothetical example:

| Tenant | Discount | Cart Subtotal | Correct Discount | Correct Payable |
| --- | ---: | ---: | ---: | ---: |
| `shop-A` | 5% | 100,000 VND | 5,000 VND | 95,000 VND |
| `shop-B` | 20% | 100,000 VND | 20,000 VND | 80,000 VND |

For precision, the example uses **basis points (bps)**: 10,000 bps = 100%; `500` bps = 5%, `2_000` bps = 20%. Totals are assumed to be safe integer VND; the example does not model full real-world pricing policies.

### 3.1. First Design: Global Variable

~~~typescript
let activeTenantId: string | null = null;

const discountRatesBps: Record<string, number> = {
  "shop-A": 500,
  "shop-B": 2_000
};

async function previewPriceVnd(
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  await loadCart();

  if (activeTenantId === null) {
    throw new Error("Missing active tenant");
  }

  const rateBps = discountRatesBps[activeTenantId] ?? 0;
  const discountVnd = Math.floor(
    (subtotalVnd * rateBps) / 10_000
  );

  return subtotalVnd - discountVnd;
}

async function handleRequest(
  tenantId: string,
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  activeTenantId = tenantId;
  return previewPriceVnd(subtotalVnd, loadCart);
}
~~~

Problem: `activeTenantId` has **process lifetime** yet represents **request identity**. Every incoming request overwrites it. After `await loadCart()`, a suspended request can resume after another tenant already overwrote the global.

### 3.2. Moving the Variable into `AppContext` Still Fails

A cosmetic refactoring:

~~~typescript
class AppContext {
  currentTenantId: string | null = null;

  readonly discountRatesBps: Readonly<Record<string, number>> = {
    "shop-A": 500,
    "shop-B": 2_000
  };

  rateForCurrentTenant(): number {
    if (this.currentTenantId === null) {
      throw new Error("Missing tenant");
    }
    return this.discountRatesBps[this.currentTenantId] ?? 0;
  }
}

export const appContext = new AppContext();

async function previewPriceVnd(
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  await loadCart();
  const rateBps = appContext.rateForCurrentTenant();

  return subtotalVnd
    - Math.floor((subtotalVnd * rateBps) / 10_000);
}
~~~

Even though `AppContext` has a class name and methods, it remains **a process-wide instance with a mutable `currentTenantId` field**. When requests A and B share it, the earlier bug never goes away. Worse, it is harder to spot because write access hides behind an "architectural-looking" object.

**Diagnostic conclusion:** grouping variables into a class only alters **syntactic organization**; it does not fix **scope, ownership, or state sharing rights**.

## 4. Proving the Bug with an Async Execution Schedule

JavaScript runs callbacks on an event loop, yet that **does not** keep two async requests from stepping on the same variable. After every `await`, code may resume after other requests ran and mutated state.

Illustrative schedule:

~~~text
T0  Request A: appContext.currentTenantId = "shop-A"
T1  Request A: await loadCartA()       → suspends
T2  Request B: appContext.currentTenantId = "shop-B"
T3  Request B: await loadCartB()       → suspends
T4  loadCartB finishes → B reads "shop-B" → returns 80,000 VND
T5  loadCartA finishes → A reads "shop-B" → returns 80,000 VND
                                  (should be 95,000 VND)
~~~

### 4.1. A Deterministic Test Reproducing the Bug

Use two controlled Promises to prove the bug without relying on timing luck:

~~~typescript
function makeGate() {
  let open!: () => void;
  const wait = new Promise<void>(resolve => {
    open = resolve;
  });
  return { wait, open };
}

it("reveals request state leaking through a singleton", async () => {
  const gateA = makeGate();
  const gateB = makeGate();

  appContext.currentTenantId = "shop-A";
  const pendingA = previewPriceVnd(
    100_000,
    () => gateA.wait
  );

  appContext.currentTenantId = "shop-B";
  const pendingB = previewPriceVnd(
    100_000,
    () => gateB.wait
  );

  gateB.open();
  expect(await pendingB).toBe(80_000);

  gateA.open();
  // This intentionally demonstrates the buggy behavior of the legacy code.
  expect(await pendingA).toBe(80_000);
  // Under the right contract for shop-A, the result must be 95_000.
});
~~~

This test intentionally asserts the **legacy design's bug** for illustration. When moving to the new design, expected tests must verify request A gets **95,000 VND** and B gets **80,000 VND**. Never preserve the wrong `80_000` assertion as business behavior after fixing the bug.

This is not a data race in the sense of two CPU threads writing concurrently; it is **interleaving of async requests** sharing state. In multi-threaded or multi-process setups, other shared-state sources can complicate things further.

### 4.2. Risks Go Beyond Wrong Math

If a global variable holds `currentUserId`, `tenantId`, `authorizationScope`, or `currentAccount`, state leakage can cause **reading or writing another tenant's data**, not just wrong discounts. Never use a mutable singleton as a request's source of identity or authorization.

Structural fixes alone do not prove security safety: authenticate request identity at the boundary, enforce access rights in queries/writes, and bind tenant constraints in persistence.

## 5. A Central Object Can Be "Globals in Disguise"

Mutable singletons aren't the only hazard. Passing one `AppContext` through every layer can also smell if it is a **bag of everything**:

~~~typescript
type EverythingContext = {
  tenantId: string;
  actorId: string;
  currentOrderId?: string;
  locale: string;
  featureFlags: Record<string, boolean>;
  db: DatabaseClient;
  mailer: Mailer;
  paymentGateway: PaymentGateway;
  discountPolicy: DiscountPolicy;
  logger: Logger;
  cache: Cache;
  clock: Clock;
};
~~~

Suppose a function needs only tenant and discount policy:

~~~typescript
async function quoteCheckout(
  ctx: EverythingContext,
  subtotalVnd: number
): Promise<number> {
  const rateBps = await ctx.discountPolicy.rateBpsFor(ctx.tenantId);
  return subtotalVnd
    - Math.floor((subtotalVnd * rateBps) / 10_000);
}
~~~

The function now takes **one object parameter**, yet gains access to many unneeded capabilities. Adding `ctx.db` or `ctx.mailer` inside the implementation lets it do far more without changing its signature. Tests must construct huge objects with many fakes or unwieldy fixtures.

Thus, there are two distinct issues:

1. **Shared mutable singleton:** risk of mixing state across requests, jobs, tests, or users.
2. **Broad context/service locator:** hidden dependencies and wide capability surface, even if the object is instantiated per request.

Moving from type 1 to type 2 may cut interleaving risk if the context is truly request-scoped, yet **falls short** of reducing coupling and clarifying responsibilities if everything receives the entire context.

### 5.1. A "Central Object" Is Not Always Wrong

A **composition root** assembling dependencies, an object holding explicit immutable app config, or a small request-scoped context serving a single use case can make sense. Avoid **an unbounded central data/capability source** imported or threaded through every layer without clarity on what each component needs.

### 5.2. Do Not Confuse Renaming with Redesigning

| Change | Does It Actually Reduce Risk? |
| --- | --- |
| `globalTenantId` → `appContext.tenantId` | **No**, if still process-wide mutable |
| `AppContext.get("db")` instead of `globalDb` | May just create a hard-to-trace service locator |
| Passing full `EverythingContext` to every function | Can spread dependencies even wider |
| Creating per-request `RequestContext` passing only relevant data | Can reduce state bleed, if not retained beyond the request |
| Injecting `DiscountPolicy` via narrow interface into use case | Makes dependencies explicitly declared |
| Authenticating tenant at boundary and passing `tenantId` parameter | Removes dependence on anonymous "active tenant" |
| Using immutable process-level config | Can fit when genuinely free of per-request data |

## 6. Fix at the Root: Which State Belongs to Which Lifetime?

Applications typically have several kinds of state. Do not dump everything into one object merely because everything needs access.

| Data or Capability | Common Fitting Lifetime | Key Rule |
| --- | --- | --- |
| Constant `MAX_CART_ITEMS` | Code/process | If policy varies per tenant, a shared constant is insufficient |
| Immutable startup config | Process/deployment | Never keep `currentUser` inside config |
| Database connection/pool | Process | Pool manages concurrent connections; never stores current tenant inside |
| Stateless pricing policy | Component/process | Takes per-call data from invocation arguments |
| Authenticated identity | Request | Never write to a process-wide singleton |
| Tenant and access permissions | Request / operation | Authenticated source; persistence enforces tenant bounds |
| Cart being edited | Session/persistence per design | Has identity, version, and concurrency control |
| Transaction / unit of work | One business flow or transaction | Never shared across requests |
| Tenant-keyed cache | Process/distributed cache | Keys, TTL, and invalidation must include all dimensions |
| Counters/metrics | Process or monitoring backend | Never misuse as business state |
| Finalized quote snapshot | Per-order persistence | Never rely on global `lastQuote` variable |
| Display locale/timezone | Request / user / tenant per contract | Never use a process-wide `currentLocale` variable |

This classification is a guide, not a universal law. A single-user desktop app might hold mutable settings at app scope while still needing clear ownership and mutation controls. Even the word `session` can mean completely different things across browser, server, and database.

### 6.1. Wrong Lifetime Breeds Hard-to-Spot Bugs

An object instantiated **once at server boot** is unfit to hold `currentTenantId` or `currentCartId`. Even with `private` fields and getters/setters, state remains shared across users.

Conversely, creating a new database pool per request just to "avoid globals" wastes resources. **Per-request data and concurrency-safe shared resources must be distinguished.**

## 7. Alternative Design: Explicit Dependencies and Per-Request Data

Keep `DiscountPolicy` as an **injected capability** and pass `tenantId` plus subtotal as **per-call data**.

~~~typescript
type PricingFacts = Readonly<{
  tenantId: string;
  subtotalVnd: number;
}>;

type Quote = Readonly<{
  tenantId: string;
  subtotalVnd: number;
  discountVnd: number;
  payableVnd: number;
}>;

interface DiscountPolicy {
  rateBpsFor(tenantId: string): Promise<number>;
}

class QuoteUseCase {
  constructor(private readonly discounts: DiscountPolicy) {}

  async preview(facts: PricingFacts): Promise<Quote> {
    if (
      !Number.isSafeInteger(facts.subtotalVnd) ||
      facts.subtotalVnd < 0
    ) {
      throw new Error("Invalid subtotal");
    }

    const rateBps = await this.discounts.rateBpsFor(facts.tenantId);
    if (
      !Number.isInteger(rateBps) ||
      rateBps < 0 ||
      rateBps > 10_000
    ) {
      throw new Error("Invalid discount rate");
    }

    const scaled = facts.subtotalVnd * rateBps;
    if (!Number.isSafeInteger(scaled)) {
      throw new Error("Subtotal out of supported range");
    }

    const discountVnd = Math.floor(scaled / 10_000);
    return {
      tenantId: facts.tenantId,
      subtotalVnd: facts.subtotalVnd,
      discountVnd,
      payableVnd: facts.subtotalVnd - discountVnd
    };
  }
}
~~~

In this example:

- `QuoteUseCase` knows nothing of `AppContext`, `activeTenantId`, or unrelated services.
- `DiscountPolicy` is a **dependency declared in the constructor**.
- `tenantId` and `subtotalVnd` belong to **per-call input**, never written to a singleton.
- After `await`, request A's `facts.tenantId` remains on A's object; request B cannot overwrite a process-wide variable for A.
- `PricingFacts` is small and meaningful to the use case, never becoming a bag holding repositories, loggers, and private data.

Still validate `tenantId` at the authentication boundary: never take an arbitrary client string and assume the caller is authorized to quote for that tenant. Tenant security is not guaranteed merely because code uses dependency injection.

### 7.1. Adapter for Discount Policy

~~~typescript
class InMemoryDiscountPolicy implements DiscountPolicy {
  private readonly rates = new Map<string, number>([
    ["shop-A", 500],
    ["shop-B", 2_000]
  ]);

  async rateBpsFor(tenantId: string): Promise<number> {
    return this.rates.get(tenantId) ?? 0;
  }
}
~~~

This is a hypothetical adapter for testing/learning. In production, rates might come from a database or pricing service with versions and effective dates. What matters is **resolving policy from the passed `tenantId`**, not reading an "active tenant" from shared state.

### 7.2. Composition Root Assembling Dependencies

~~~typescript
function createQuoteUseCase(): QuoteUseCase {
  const discounts: DiscountPolicy = new InMemoryDiscountPolicy();
  return new QuoteUseCase(discounts);
}

// Illustrative wiring at app startup:
const quoteUseCase = createQuoteUseCase();
~~~

A `QuoteUseCase` **holding no request state** can be reused safely across calls provided its dependencies honor matching contracts. This differs from creating an `AppContext` holding `currentTenantId` mutated by every request.

The **composition root** is where the dependency graph is declared and wired, typically at the app entry point/startup. It may know concrete implementations, whereas domain/business classes should not import the container to pull dependencies on demand.

### 7.3. Flow After Redesign

~~~mermaid
flowchart TB
    A["HTTP request A"] --> AA["Auth + tenant boundary A"]
    B["HTTP request B"] --> BB["Auth + tenant boundary B"]
    AA --> FA["PricingFacts A<br/>tenantId = shop-A"]
    BB --> FB["PricingFacts B<br/>tenantId = shop-B"]
    FA --> Q["QuoteUseCase"]
    FB --> Q
    Q --> DP["DiscountPolicy<br/>rateBpsFor(tenantId)"]
    DP --> DR["Discount reader"]
    Q --> QA["Quote A: 95,000 VND"]
    Q --> QB["Quote B: 80,000 VND"]
~~~

Both outcomes illustrate a 100,000 VND subtotal under the two stated policies. They **do not depend on how the two requests are scheduled**. The diagram shows one use case serving concurrent calls with no "current tenant" field mutated on the use case.

## 8. Small, Clearly Scoped Contexts Can Still Make Sense

Do not interpret this lesson as "never name any object Context."

A well-designed context can look like:

~~~typescript
type AuthenticatedRequestContext = Readonly<{
  tenantId: string;
  actorId: string;
  correlationId: string;
}>;

async function previewCheckout(
  request: AuthenticatedRequestContext,
  subtotalVnd: number,
  quotes: QuoteUseCase
): Promise<Quote> {
  // Tenant permission must be confirmed at the auth boundary.
  return quotes.preview({
    tenantId: request.tenantId,
    subtotalVnd
  });
}
~~~

`actorId` and `correlationId` may be needed in other flows; that doesn't mean `QuoteUseCase` must receive them if unused. This context can be created per request post-auth, yet never stored in process-wide mutable variables or shared caches.

### 8.1. A Bounded Context

Small objects help when representing **one cohesive concept**:

- `AuthenticatedActor`: verified identity and permissions per contract.
- `PricingFacts`: data needed to compute one quote.
- `TransactionContext`: unit of transaction passed within an explicit scope, never outliving the transaction.
- `TraceContext`: technical correlation metadata, kept free of business write authority.

A **Context** turns suspicious when:

- It packs dozens of unrelated and mostly optional fields.
- It mixes request data with database clients, secrets, gateways, and mutable caches.
- It is imported as a singleton or queried dynamically from every module.
- Callers must populate a huge object just to supply one field.
- Changing one flow's responsibility forces unrelated components to modify the context.

### 8.2. Passing a Giant Context Is Not Necessarily Better Than Importing a Global

~~~typescript
// Cosmetic change; still grants access to the entire application.
function calculateShipping(ctx: EverythingContext): number {
  return ctx.featureFlags["freeShipping"]
    ? 0
    : 25_000;
}
~~~

This function doesn't touch every field when first written, yet **its signature places no limit on capabilities** the implementation might tap later. A narrow interface like `ShippingPolicy` or an input carrying only required facts helps reviewers spot new dependencies when added.

## 9. Service Locator: Different Name, Still Hidden Dependencies

A common "collect globals" pattern turns global imports into an everywhere-accessible container:

~~~typescript
class ServiceLocator {
  private static services = new Map<string, unknown>();

  static get<T>(name: string): T {
    const value = this.services.get(name);
    if (!value) {
      throw new Error("Missing service: " + name);
    }
    return value as T;
  }

  static register(name: string, value: unknown): void {
    this.services.set(name, value);
  }
}

class CheckoutService {
  async checkout(): Promise<void> {
    const payments = ServiceLocator.get<PaymentGateway>("payments");
    await payments.capture();
  }
}
~~~

`CheckoutService` declares no `PaymentGateway` in its constructor or parameters, yet depends on it. Missing-service errors may surface only when the call runs. Tests must know to register the global key `"payments"` before running.

**This is a Service Locator**, differing from **Dependency Injection** where dependencies are supplied explicitly from outside. A DI container can belong at the composition root to assemble objects; domain services querying the container inside every method recreate **hidden dependencies**.

### 9.1. Before-and-After Comparison

~~~typescript
class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(): Promise<void> {
    await this.payments.capture();
  }
}
~~~

This example focuses strictly on declaring dependencies; real `capture()` needs payment order details, permissions, idempotency, result contracts, and error handling. Switching Service Locator to constructor injection **does not solve** payment domain logic automatically, yet makes required capabilities visible in contracts.

### 9.2. Do Not Confuse an Adapter Factory with a Global Service Locator

A factory instantiating implementations at configuration time and passing them to services differs from every class calling `ServiceLocator.get(...)`. The key question is: **who knows the container name, and who can grab services outside its responsibility?**

## 10. Access Rights Matter Just as Much as Mutability

An `EverythingContext` often holds:

~~~typescript
type InsecureContext = {
  currentUserId: string;
  tenantId: string;
  db: DatabaseClient;
  adminToken: string;
  paymentGateway: PaymentGateway;
  emailSender: EmailSender;
};
~~~

A function only formatting a quote that receives this context can touch **adminToken** or trigger unintended emails. Even with `readonly` fields, access scope is far too broad.

Apply **least privilege** to interface design:

- Function needs to **read policies** → receive only `DiscountPolicy` with needed methods.
- Function needs to **persist orders** → receive a narrow port like `OrderWriter`.
- Function needs only pure math → pass numbers and normalized policy, never a database.
- Flow needs user permissions → receive contract-verified auth data and check authorization at boundaries.

Narrowing capability surfaces **does not by itself prove full security**. Validate inputs, enforce tenant isolation, check authorization policies, scope queries, and guard against leaks in caches or logs.

## 11. Caching Pitfalls When Shared Across Multiple Tenants

`currentTenantId` isn't the only trap. A process-wide cache can also mix data if cache keys omit dimensions affecting output.

### 11.1. Wrongly Keyed Cache

~~~typescript
const quoteCache = new Map<number, number>();

function cachedPayableVnd(
  subtotalVnd: number,
  calculate: () => number
): number {
  const cached = quoteCache.get(subtotalVnd);
  if (cached !== undefined) {
    return cached;
  }
  const payableVnd = calculate();
  quoteCache.set(subtotalVnd, payableVnd);
  return payableVnd;
}
~~~

If tenant A with subtotal 100,000 VND pays 95,000 VND, caching by subtotal alone returns **95,000 VND** to tenant B whose policy requires 80,000 VND. Moving the cache to `AppContext.cache` changes nothing: **the same broken key causes the same bug**.

### 11.2. Cache Keys Must Reflect Data Contracts

A more appropriate key might include:

- `tenantId`.
- Cart/input snapshot actually affecting price.
- Policy version or effective timestamp.
- Currency, market, and customer tier if they affect outcomes.
- TTL/invalidation tuned to data volatility.

No single key works for every use case. If quotes depend on user-specific promotions, a key with only tenant and subtotal is still wrong. Inspect exact calculation dependencies while avoiding raw sensitive data in cache keys or logs.

### 11.3. Shared Caches Can Be Valid

A process-shared cache is valid when **thread-safe**, properly tenant-isolated, never leaking mutable references, and backed by clear invalidation. The smell is not having a global cache, but letting the cache become an **ambiguous state source** making one request's result depend arbitrarily on prior requests' history.

## 12. Immutable Configuration and Stateless Singletons: Conditional Exceptions

Not every process-wide value must be passed through every function.

### 12.1. Constants and Unchanging Configuration

~~~typescript
const MAX_CART_LINES = 100;

const serverConfig: Readonly<{
  serviceName: string;
  defaultCurrency: "VND";
}> = Object.freeze({
  serviceName: "checkout",
  defaultCurrency: "VND"
});
~~~

If `MAX_CART_LINES` is truly a fixed app limit and `serverConfig` never changes post-startup, sharing them can fit. Still, never let `defaultCurrency` override actual per-request currencies in a multi-currency app.

**`Readonly` and `Object.freeze` offer shallow protection.** With nested objects, check whether child objects remain mutable. Also, configs can vary across deployments; tests still need ways to supply alternate values when required.

### 12.2. Stateless Singletons Can Be Shared

A `TaxRateFormatter` retaining no current user or per-call state can be reused. A database connection pool likewise lives at process scope while managing concurrent resources cleanly.

Never turn "avoid globals" into "create a new DB pool per request." Distinguish:

- **Shared service holding no request state**: can be reasonable.
- **One instance holding mutable per-request data**: prone to lifetime bugs.
- **Resource manager with managed internal state**: often necessary, must be thread-safe with clear contracts.

### 12.3. Mutable Configuration Needs a Clear Owner

Feature flags or exchange rates may update while the process runs. Define **data source, versioning, consistency, caching, and effective timing**. Do not solve this by letting every class mutate `appContext.featureFlags`. A `FeatureFlagReader` or contracted config service fits better.

## 13. `AsyncLocalStorage` and "Ambient Context": Convenience Does Not Mean Dependency-Free

In Node.js, mechanisms like `AsyncLocalStorage` retain data across async execution chains, commonly for tracing, correlation IDs, or logging. They avoid manually threading certain metadata through every call.

However:

- Code reading ambient context still has **dependencies invisible in signatures**.
- Exact request lifecycles and propagation across async boundaries must be verified.
- Never rely on unverified ambient data as the sole authority for authorization or tenant scoping.
- Jobs and events running outside HTTP requests may **have no** ambient context.
- Tests must explicitly establish scopes rather than assuming leftover state from prior tests.

Therefore, ambient context can suit **tracing/logging metadata** when needed, whereas core business facts like **tenant identity, amounts, and mutation permissions** usually belong in explicit contracts or verified boundaries.

A convenient API is no substitute for clear reasoning about responsibilities.

## 14. Request Scope Does Not Guarantee a Small or Safe Context

Suppose a framework allocates a fresh `RequestContext` per HTTP request. That prevents request A from overwriting request B's `tenantId` as in the process-wide example.

Yet if that object carries `db`, `mailer`, `paymentGateway`, and `adminToken` and travels into every function, two issues persist:

1. **Broad coupling:** callers depend on an over-privileged object.
2. **Lifetime leakage:** a callback, queue job, or timer can retain a reference to the context after the request finishes.

### 14.1. Never Carry Request Context into Async Jobs Without a Contract

Design-hazard example:

~~~typescript
function scheduleReceiptEmail(
  ctx: EverythingContext,
  orderId: string
): void {
  backgroundQueue.enqueue(async () => {
    // Callback may run after the request has already ended.
    await ctx.mailer.sendReceipt(
      ctx.actorId,
      orderId
    );
  });
}
~~~

This illustrates the risk; `backgroundQueue` and `mailer` are hypothetical dependencies. Actor data may be stale; request-scoped dependencies may be closed; the queue may fail to serialize the object.

Instead, jobs should receive **minimal, durable, authenticated payloads**, such as `orderId`, `tenantId`, message/event version, and an idempotency key. Workers create their own scope and load needed data under valid access policies. Never enqueue whole context objects holding secrets or database clients.

### 14.2. Authenticated Context Is Not a "Global User"

A small object holding verified identity for **one request** can make sense. Yet naming it `currentUser` isn't enough if another request can mutate it. Boundaries must authenticate actor/tenant properly, and repositories must enforce tenant filters per operation.

## 15. Split Data to True Owners Instead of "Centralizing"

A decision table:

| Data/Dependency | Sign It Is Misplaced | Potentially Fitting Approach |
| --- | --- | --- |
| `currentTenantId` on singleton | Written every request, read after `await` | Pass authenticated tenant in request facts |
| Process-wide `currentCart` | Request A's cart altered by B | Cart keyed by session/order ID with explicit persistence/versioning |
| App-wide mutable `discountRate` | Multiple tenants/campaigns alter independently | `DiscountPolicy.rateBpsFor(tenantId)` |
| `mailer` on context for all use cases | Pricing gains email-sending capability | Inject `EmailSender` only into notification use cases |
| `db` via `getService("db")` | Domain fetches database from global locator | Narrow repository ports wired at composition root |
| Global `currentLocale` | Multi-language requests interfere | Per-request/actor/tenant locale per contract |
| Constant `config` | Holds no request data, invariant at runtime | Can share or inject depending on test needs |
| Shared `logger` | Stateless adapter adding per-call correlation | Inject narrow logger, or controlled ambient trace |
| `taxRate` varying by country/date | Whole process holds a single number | Domain policy explicit on market/date/version |
| Process-wide `requestTransaction` | Two requests' transactions interleave | Unit-of-work bound to business scope |

**No single technique fits every row.** The guiding question is: which object owns the value, how many places may read/write it, how long does it live, and do changes in one use case affect others?

## 16. Step-by-Step Refactoring from Globals to Explicit Dependencies

Replacing all globals at once is risky, especially when old APIs are widely used. A sensible path:

### Step 1 — Pick One Real Bug or Change Flow

Example ticket:

> "When two stores quote concurrently, store A's discount policy must never apply to store B. Keep each store's fee formula unchanged."

This is a verifiable goal. You do not need to re-architect the entire app to fix one clear flow.

### Step 2 — Map All Global Read/Write Sites

Search `activeTenantId`, `appContext.currentTenantId`, `setTenant`, `getCurrentTenant`, and equivalents. Inspect:

- Controllers/API handlers and authentication.
- Application services, domain policies, and adapters.
- Workers, jobs, and scheduled tasks.
- Middleware, hooks, observers, and event listeners.
- Test setup/resets and singleton mocks.
- Cache keys, logs, and database queries.
- Code running via callbacks after `await` or queues.

Do not just count imports; read **actual execution paths** and verify write rights.

### Step 3 — Document Current Contracts and Fixes Needed

Separate two kinds of behavior:

- **Behavior to preserve:** formulas, rounding rules, valid outputs, and policy mapping.
- **Buggy behavior to fix:** request A reading tenant B or order-dependent tests.

If restructuring fixes a bug, explicitly document **the behavior fix changing results** in affected cases; do not call the whole effort pure refactoring.

### Step 4 — Add a New Read Path with Clear Semantics

Introduce `PricingFacts` and `DiscountPolicy`. Initially you can wrap legacy logic inside an adapter taking explicit `tenantId`. Do not build `EverythingContextV2`.

### Step 5 — Migrate Callers One by One, Starting with Tested Paths

Migrate checkout preview first, then neighboring use cases if they genuinely share the policy. Do not migrate controllers, background workers, and event handlers as one lump if contracts/lifetimes differ.

### Step 6 — Remove Global Write Access Once Dependencies Are Gone

After callers migrate, do not leave process-wide setters "just in case" where others can still abuse them. Plan removal of variables and legacy entry points per compatibility rules.

### Step 7 — Check Caches, Authorization, and Transactions

Passing tenant inputs while keeping subtotal-only cache keys still fails. Repositories omitting tenant filters still leak data. Fixing at the root requires verifying **the entire path affecting** outputs and access control.

### Step 8 — Run Tests and Audit the Change Scope

Cover happy paths, concurrent requests, missing tenants, invalid rates, stale caches, and retries. After each step, verify use-case dependencies appear in constructors/inputs rather than reading globals in a deep helper.

### Step 9 — Document Removal Criteria and Monitor Post-Release

When keeping a legacy API, attach owner, consumers, timeline, or removal conditions. An intentional compatibility shim is not inherently bad; a mutable singleton kept forever out of uncertainty is a lingering risk.

## 17. Tests Proving Request Independence

### 17.1. Unit Tests Requiring No Global Setup

~~~typescript
describe("QuoteUseCase", () => {
  const policy: DiscountPolicy = {
    async rateBpsFor(tenantId: string): Promise<number> {
      if (tenantId === "shop-A") return 500;
      if (tenantId === "shop-B") return 2_000;
      throw new Error("Unknown tenant");
    }
  };

  const useCase = new QuoteUseCase(policy);

  it("uses the tenant provided by this call", async () => {
    const a = await useCase.preview({
      tenantId: "shop-A",
      subtotalVnd: 100_000
    });
    const b = await useCase.preview({
      tenantId: "shop-B",
      subtotalVnd: 100_000
    });

    expect(a.payableVnd).toBe(95_000);
    expect(b.payableVnd).toBe(80_000);
    expect(a.tenantId).toBe("shop-A");
    expect(b.tenantId).toBe("shop-B");
  });

  it("rejects invalid subtotal", async () => {
    await expect(useCase.preview({
      tenantId: "shop-A",
      subtotalVnd: -1
    })).rejects.toThrow("Invalid subtotal");
  });
});
~~~

Tests need no `beforeEach` resetting a global variable. The `policy` dependency is supplied explicitly. In production systems, integration tests must still prove tenant originates from trusted auth and DB queries never read another tenant's data.

### 17.2. Controlled Concurrency Test

To prove the new use case never reads a mutable "current tenant," force calls to finish in reversed order:

~~~typescript
function deferredRate() {
  let resolve!: (rateBps: number) => void;
  const promise = new Promise<number>(done => {
    resolve = done;
  });
  return { promise, resolve };
}

it("does not mix tenants across interleaved calls", async () => {
  const rateA = deferredRate();
  const rateB = deferredRate();

  const policy: DiscountPolicy = {
    rateBpsFor(tenantId: string): Promise<number> {
      if (tenantId === "shop-A") return rateA.promise;
      if (tenantId === "shop-B") return rateB.promise;
      throw new Error("Unknown tenant");
    }
  };

  const useCase = new QuoteUseCase(policy);
  const pendingA = useCase.preview({
    tenantId: "shop-A",
    subtotalVnd: 100_000
  });
  const pendingB = useCase.preview({
    tenantId: "shop-B",
    subtotalVnd: 100_000
  });

  rateB.resolve(2_000);
  expect((await pendingB).payableVnd).toBe(80_000);

  rateA.resolve(500);
  expect((await pendingA).payableVnd).toBe(95_000);
});
~~~

This tests **how policy results are used per call**. It does not prove persistence or caching has complete tenant isolation; integration tests are needed at those boundaries.

### 17.3. Avoiding Cross-Test Pollution

With mutable singletons, tests often have to do:

~~~typescript
beforeEach(() => {
  appContext.currentTenantId = null;
});
~~~

Adding resets can reduce test flakiness yet **never fixes real request interleaving**. Treat this as evidence of overly broad state lifetime. In the new design, tests instantiate use cases with dedicated dependencies or safely isolated stateless ones, relying on nothing left behind by prior tests.

### 17.4. Test Matrix by Boundary

| Case | Outcome to Verify | Test Layer |
| --- | --- | --- |
| Tenants A/B quote different rates | Accurate outcome per tenant | Policy/use-case unit |
| Two requests finish in reversed order | No tenant mixing | Concurrency unit/integration |
| Unauthenticated request | Cannot arbitrarily claim client-sent tenant | API/auth integration |
| Cache hit on tenant B after tenant A | Never serves tenant A's price | Cache integration |
| Policy updated between versions | Finalized quotes keep contracted version/price | Domain/persistence |
| Worker running outside HTTP requests | Does not rely on process-wide `currentTenant` | Job integration |
| Interleaved A/B transactions | Never share a unit of work | Persistence integration |
| Logout/actor switch | No data leakage via state/caches | Security integration |
| Request retries | No duplicate side effects on commands | Workflow/idempotency |
| Retiring legacy API | Supported consumers do not break | Contract/version tests |

**A mocked `DiscountPolicy` does not prove multi-tenant security.** Unit tests and integration tests answer different questions.

## 18. A Concrete Change: Adding a Market or Currency

Suppose the next ticket adds a new market with a currency other than VND. If the current design has:

~~~typescript
appContext.currentCurrency = "USD";
appContext.activeTenantId = "shop-B";
~~~

other requests can be affected, especially when a service formats amounts using `currentCurrency` without passing the transaction's own currency.

A steadier direction:

~~~typescript
type Money = Readonly<{
  currency: "VND" | "USD";
  minorUnits: bigint;
}>;

function presentAmount(money: Money): string {
  return money.minorUnits.toString() + " " + money.currency;
}
~~~

This only renders **integer values of the smallest currency unit**, not user-friendly formatting. Production needs proper minor-unit rules, locales, and rounding; do not use this string on invoices. The design point is that currency is **part of monetary data**, not a server-wide "currently selected currency" variable.

### 18.1. When Can Changes Trigger Shotgun Surgery?

If adding a new currency requires editing dozens of sites reading `appContext.currentCurrency`, that signals global-state dependency has spread too far. However, not every multi-file edit is Shotgun Surgery: a genuine payment-contract expansion across services legitimately impacts multiple places. Distinguish **updates caused by misusing one global value** from **updates driven by new business requirements**.

## 19. Connection to Other Code Smells

| Code Smell | Relation When Moving Globals to a Central Object | Question to Verify |
| --- | --- | --- |
| **Long Method** | Large function reads many implicit global inputs, mixing steps | When dependencies are declared explicitly, do independent responsibilities emerge? |
| **Large Class** | `AppContext` or `ApplicationManager` becomes a class holding all state/services | Do fields and methods have independent reasons to change? |
| **Duplicate Code** | Modules read globals then apply identical mapping/validation rules | Is there a true shared contract to place at the boundary? |
| **Feature Envy** | A service reads chains of `ctx.customer...`, `ctx.pricing...` and decides on behalf of the owner | Does the rule belong to another policy or domain object? |
| **Shotgun Surgery** | Changing one global setting forces updating many callers, tests, and services | Are dependencies spreading due to ambient context? |
| **Global Data** | Shared state moved into a singleton object, service locator, or context bag | Does the data have proper scope, ownership, and write rights yet? |

### 19.1. "Fixing Globals" Does Not Mean Dumping into a Large Class

An `AppContext` with 50 fields and 30 getters may look neater than dozens of loose globals, yet becomes a magnet for every responsibility. If every ticket edits one class to add dependencies, that can be a **Large Class** or service-locator architecture, not a solution.

### 19.2. "Hiding Globals in Helpers" Can Create Feature Envy

For instance, `OrderService` reads `ctx.customer.profile.tier`, `ctx.shipping.policy.region`, and `ctx.discount.rate` just to compute one promotion. Identify who owns the discount policy and its minimal inputs. Passing the entire `ctx` into the policy fails to fix reaching into out-of-scope details.

### 19.3. Sharing Policy Meaningfully Differs from Sharing Mutable State

A stateless `DiscountPolicy` can be a **single shared source of rules** to prevent Duplicate Code. A global `currentDiscountRate` variable turns request A's policy into request B's policy. DRY addresses **knowledge needing consistency**, not storing every runtime value in one shared spot.

## 20. Metrics and Evidence to Prioritize Refactoring

No threshold like "more than three globals is bad" holds across all systems. Pick measurements tied to real harm:

| Signal | May Suggest | Limitation |
| --- | --- | --- |
| Number of `appContext` write sites | Many places can alter shared state | A controlled central owner can be valid |
| Number of reads absent from signatures | Hidden dependencies, hard testing | Some ambient telemetry/logging is intentional |
| Mega-context fields used per consumer | Overly broad context, excess permissions | Inspect roles rather than just counting fields |
| Tests requiring singleton resets | Test pollution / order dependence | Other environment causes may exist |
| Mixed tenant/currency incidents | Real-world impact of wrong scope | Root cause must be confirmed via logs/tests |
| `AppContext` fan-in | Too many consumers concentrated on one bag | A composition root also has high fan-in during assembly |
| Change coupling | One context edit touches many files | Distinguish right contract edits from unneeded coupling |
| Churn and config branches | State/rules shared across multiple responsibilities | High churn alone doesn't prove a smell |
| Capability scope granted to a service | Service has unneeded I/O powers | Narrow interfaces don't replace runtime authorization |
| Time debugging interleaved requests | Likely hidden dependencies and state leakage | Needs repro tests rather than guesswork |

A diagnostic record should capture **verifiable evidence**:

| Field | Example |
| --- | --- |
| Use case | Concurrent quoting for two tenants |
| Global data | `appContext.currentTenantId` |
| True lifetime | Request, not process |
| Read/write sites | API handler writes, `previewPriceVnd` reads after `await` |
| Harm | Shop A gets shop B's discount rate |
| Repro test | Promise gates pause A while B writes |
| Root cause | Shared mutable singleton holding request identity |
| Solution | `PricingFacts.tenantId` + injected `DiscountPolicy` |
| Contracts to preserve | Formula, per-tenant rates, currency, rounding |
| Post-fix checks | Concurrency tests, auth boundary, cache scoping |
| Remaining risks | Cache keys, DB tenant filters, out-of-request jobs |

## 21. Common Mistakes

### Mistake 1 — Renaming `GlobalState` to `AppContext` and Calling It Fixed

A single instance with mutable `currentTenantId` is still written by every request. Names and getters/setters do not solve wrong lifetimes.

### Mistake 2 — Turning Context into an All-Service Container

`EverythingContext` grants unneeded permissions, hides dependencies, and inflates test fixtures. Define narrow interfaces per responsibility.

### Mistake 3 — Passing Context Everywhere Without Controlling Lifetime

A request context captured by queue callbacks, singletons, or caches can outlive the request. Pass durable payloads and establish fresh scopes in workers.

### Mistake 4 — Assuming `readonly` Solves All Mutable Data

`readonly` aids typechecking; it does not make object graphs immutable at runtime. Child objects, Maps, Sets, or adapter-used values can still change.

### Mistake 5 — Creating a New Database Pool Per Request to "Remove Globals"

Shared resources can be the right choice when concurrency-safe. User identity data must be request-scoped, yet connection pools can stay process-scoped.

### Mistake 6 — Using a Service Locator as Dependency Injection

If every service calls `Container.get("db")` on demand, dependencies remain hidden and runtime relies on a registry. DI helps when dependencies arrive via constructors/inputs at a proper assembly point.

### Mistake 7 — Using `AsyncLocalStorage` as the Default Authorization Source

Ambient context helps tracing, yet verify lifetime, propagation, auth sources, and access control. Never treat implicit context as proof of tenant isolation.

### Mistake 8 — Forgetting Caches and Databases Can Still Mix Tenants

Passing tenant as a use-case parameter while caches key only by subtotal or SQL skips tenant filters still fails. Audit the full data path.

### Mistake 9 — Changing Pricing Policy While Refactoring State

Swapping 5% for 7% while extracting context muddies whether test failures stem from logic or boundaries. Separate refactoring from rule changes with independent acceptance criteria.

### Mistake 10 — Relying on Sequential Unit Tests to Prove Zero Races

Sequential requests rarely expose variables overwritten across `await`. Write controlled interleaving tests and integration tests against real caches/storage.

### Mistake 11 — Putting Sensitive Info into a "Convenience Context"

An object carrying `adminToken`, PII, and gateways into every function widens leak surfaces. Never log or serialize raw context; supply minimal data.

### Mistake 12 — Merging Rules with Different Change Reasons into "Shared Settings"

Tenant settings, feature flags, fee policies, permissions, and payment parameters can have distinct owners and lifetimes. Do not merge them just because all are "config."

### Mistake 13 — Deleting All Globals Immediately Without Checking Consumers

Some configs or APIs may serve plugins, jobs, or external clients. Check callers, contracts, deprecations, and historical data before removing old entry points.

### Mistake 14 — Extracting Interfaces Everywhere Without Risk

A pure function using a constant needs no DI framework. The goal is **reducing hidden dependencies and wrong lifetimes**, not creating an interface for every literal.

## 22. Self-Check Exercises

### Exercise A — Global Variable or Global Object?

~~~typescript
export const appContext = {
  currentTenantId: "",
  locale: "vi-VN"
};
~~~

Every HTTP request assigns `currentTenantId` and `locale` before processing.

**Question:** Does using `const` make the object safe?

**Hint:** No. `const` prevents reassigning `appContext`, not mutating its properties. The instance stays process-wide, so requests can overwrite each other. Move request data into per-call contracts.

### Exercise B — Fewer Parameters Yet Higher Coupling

A function previously accepted `tenantId` and `subtotalVnd`. After refactoring, it accepts `EverythingContext` containing database, payment gateway, mailer, actor token, and numerous settings.

**Hint:** Parameter count is an insufficient metric. The context expands granted capabilities and hides dependencies, potentially causing Large Class / Service Locator issues. Use a small `PricingFacts` type and narrow dependencies.

### Exercise C — `AppContext` Containing Only Immutable Startup Config

An app has an object holding `serviceName` and `maxBatchSize` unchanged during execution, read by functions under clear contracts.

**Hint:** Insufficient evidence to label it a code smell. Process-level immutable config can be shared reasonably. Verify whether any field actually varies by tenant, environment, or runtime feature flags.

### Exercise D — Two Interleaved Requests

Request A for `shop-A` pauses at `await`, B sets `appContext.currentTenantId = "shop-B"`, and A resumes to fetch the discount rate.

**Hint:** This is async-schedule state leakage. Reproduce with controlled Promises, pass tenant ID from the boundary via per-call input, and test A/B outputs independently.

### Exercise E — No Global Tenant Yet Cache Still Wrong

`QuoteUseCase.preview({ tenantId, subtotalVnd })` takes the right input. However, the cache keys solely by `subtotalVnd`.

**Hint:** Cross-tenant price mixing remains possible. Keys and invalidation must reflect the facts actually determining results, such as tenant, currency, policy version, and cart snapshot.

### Exercise F — `AsyncLocalStorage` for Every Service

A team wants to place actor, tenant, currency, database transaction, and secrets into ambient context to avoid passing parameters.

**Hint:** Do not treat ambient context as a cure-all for dependencies. Tracing metadata may have valid grounds; business/authorization data needs explicit contracts and scope checks so non-HTTP workers don't fail on missing implicit state.

### Exercise G — Stateless Singleton

`QuoteUseCase` holds only one `DiscountPolicy` dependency storing no request state; each invocation receives its own `PricingFacts`.

**Hint:** Reusing the instance can fit if dependencies honor contracts, never store current tenant, cache safely, and keep per-call data free of shared mutation.

### Exercise H — Worker Sending Email After Request Ends

A background callback captures the entire `RequestContext` containing actor, tenant, DB session, and mailer, then runs after the request ends.

**Hint:** This leaks context lifetime and grants broad capabilities. Send minimal payloads such as orderId, authenticated tenantId, event version, and idempotency key; let the worker construct its own dependency scope.

### Exercise I — No Bugs Seen in Unit Tests

All sequential `previewPriceVnd` unit tests pass, yet production reports random wrong-tenant quotes.

**Hint:** Sequential tests do not cover interleaving. Write controlled gate tests and integration tests running concurrent requests, verifying cache and DB tenant scoping as well.

### Exercise J — Global State and Shotgun Surgery

A currency-formatting change forces editing dozens of services because all of them read `appContext.currentCurrency`.

**Hint:** Investigate whether currency belongs on `Money`/quote/request instead of a global. Still separate ripple effects caused by mis-scoped globals from genuine currency-contract changes.

## 23. Diagnosis and Implementation Checklist

- [ ] I inspected **actual usage flows and change requirements**, rather than concluding merely from seeing an object named `Context`.
- [ ] I identified which data is **process-scoped, request-scoped, session-scoped, transaction-scoped**, or persisted.
- [ ] I know **who can read, who can write**, and who owns each value's invariants.
- [ ] No mutable `currentUser`/`currentTenant` variables live shared across requests.
- [ ] I did not replace globals with a mutable **singleton AppContext** accessed everywhere.
- [ ] Services receive only **needed dependencies**, without querying a global service locator.
- [ ] I use a **composition root** to wire dependencies instead of passing containers into domain logic.
- [ ] Contexts are small with clear names and lifetimes; I did not pack DB, tokens, mailer, and all settings into one object.
- [ ] Values from authentication boundaries are used properly to constrain tenant and access permissions.
- [ ] Caches, databases, jobs, and events are also checked for **scope and isolation**.
- [ ] When using shared caches/pools/configs, I understand their immutability, concurrency, and contracts.
- [ ] I do not confuse `const`, `readonly`, and shallow freezes with complete runtime immutability.
- [ ] I have tests reproducing **request interleaving**, not only sequential tests.
- [ ] I protect formulas, policy versions, error paths, and API contracts when migrating state.
- [ ] I separate **refactoring** from bug fixes or business-policy changes.
- [ ] I inspect impacts on DI, background workers, plugins, external clients, and supported versions.
- [ ] I measure improvement by **fewer hidden dependencies, narrower capability scope, and fewer cross-interference bugs**, not just global count reduction.
- [ ] Legacy APIs/entry points are removed per compatibility plans once consumers are gone.

## 24. Summary

**Global Data does not stop being risky just because it is packed into a central object.** If `AppContext` or `ServiceLocator` remains a shared pool where every flow reads/writes identity, configuration, state, and dependencies, the system continues risking mixed requests, hidden dependencies, tight coupling, and order-dependent tests.

The evidence-based fix is **placing data in the right lifetime, restricting read/write access, and exposing required dependencies**. A request's tenant ID belongs with the request; a `DiscountPolicy` can be injected into a use case; immutable config and stateless resources can be shared when safe; finalized business data needs clear persistence and versioning. Verify through execution paths, interleaving tests, cache/DB contracts, and change history, then pick the smallest refactoring that sharpens responsibility boundaries—rather than merely moving everything into a newly named object.

# Isolating State by Request, Session, or Appropriate Lifecycle

> **Chapter:** Global Data  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery; verify risks with context, tests, and metrics, then choose fitting refactorings rather than making mechanical edits.

A variable `currentUser`, `currentTenantId`, or `currentTraceId` declared at module level looks very convenient: any function can read it without passing parameters. Yet on a server handling **multiple asynchronous requests**, "current user" only makes sense **within one specific request or task**, not across the entire process. Request A may write `currentTenantId = "A"` while awaiting the database; request B writes `"B"`; when A resumes, it accidentally uses B's state.

This is a manifestation of **Global Data**: data whose **access scope and mutability exceed the lifetime to which its meaning actually belongs**. Not every global variable is a bug. Immutable constants, static configuration, concurrency-designed connection pools, or metrics clients that hold no "current user" can be shared safely. Distinguish **state specific to a request, session, transaction, or background job** from **resources shareable across a process**.

This lesson focuses on one concrete architectural decision: **placing state at the right lifecycle**, passing or accessing it across verifiable boundaries, preventing cross-flow data leaks, reducing hidden dependencies, and making tests deterministic. This also prevents Mutable Data, Feature Envy, Long Parameter List, and Shotgun Surgery from growing around a global variable.

After this lesson, you will be able to:

- Identify risky global data by **owner, lifetime, access scope, and write capability**.
- Distinguish **request scope**, **session scope**, **transaction scope**, **job scope**, and **application/process scope**.
- Move data such as tenant, trace, locale, and deadline into isolated per-request or per-job contexts.
- Decide when to use **explicit parameters, scoped dependency injection, AsyncLocalStorage**, or session stores.
- Write tests that reproduce two-request interleaving bugs **deterministically**, instead of relying on timing luck.
- Verify side effects, error paths, tenant data, cleanup behavior, and deployment contracts after refactoring.

## 1. What Is Global Data, and Why Is It Dangerous?

**Global Data** is data accessible from many places without passing through an explicit parameter contract, owning object, or well-defined scope. It is especially dangerous when **mutable** and meaningful only for a single request:

```ts
// Module-level variables: all requests in the same process see them.
let currentTenantId: string | undefined;
let currentTraceId: string | undefined;
```

Multiple modules can read these two variables directly. That creates **hidden dependencies**: the signature `generateReport()` does not show which tenant it depends on; unit tests may pass alone yet fail after another test; concurrent requests can read the wrong data.

### Access Scope Is Not Business Lifetime

| Property | Question |
| --- | --- |
| **Visibility scope** | Which modules, requests, and workers can read it? |
| **Write scope (mutability/ownership)** | Who can mutate it, and is synchronization needed? |
| **Lifetime** | Should the value live for one function, request, session, transaction, job, or process? |
| **Identity** | Does the value belong to a user, tenant, session, transaction, or the whole system? |
| **Concurrency boundary** | Can two flows read/write this value simultaneously? |
| **Authoritative source** | When two copies diverge, which source decides the truth? |
| **Cleanup** | When a request finishes, errors, or times out, is state released? |

If **visibility exceeds lifetime**, or multiple uncoordinated writers exist, that signals a need to refactor. A global variable does not inherently cause races if it is immutable or genuinely represents process-level config. Conversely, a singleton object with a `currentUser` field is still global state **even without a `global` keyword**.

### Smells That Commonly Accompany It

| Smell | Relationship to Global Data |
| --- | --- |
| **Mutable Data** | Multiple requests mutate state that does not belong to them |
| **Feature Envy** | Services reach deep into a global context instead of receiving clear data |
| **Long Parameter List** | Fear of passing context motivates turning parameters into globals |
| **Large Class** | An `AppContext`/`GodService` holds state across too many lifecycles |
| **Duplicate Code** | Every site sets up and restores global state in its own way |
| **Shotgun Surgery** | Changing how current tenant is stored forces edits across many implicitly dependent modules |
| **Long Method** | Long flows packed with manual setup and teardown of global state |

**Do not "fix" Long Parameter List with an unbounded global object.** An explicit context with clear meaning and lifetime is usually an improvement; a mutable process-level `EverythingContext` can be a bigger problem.

## 2. Choose Scope by Meaning and Lifetime

| Scope | Appropriate Data Examples | Starts / Ends | Common Mistakes |
| --- | --- | --- | --- |
| **Function / operation** | Temp variables, intermediate results, loop/algorithm counters | Within one invocation | Promoting to global just to save a parameter |
| **Request** | Trace ID, authenticated tenant, request locale, deadline | Request receipt until request work finishes | Storing `currentUser` on a singleton or retaining across requests |
| **Session** | Language preference, session draft cart if business rules choose so | Across requests of one session; until logout/expiry/revocation | Sharing one `currentSession` variable for everyone |
| **Transaction / unit of work** | Connection/transaction handle, isolation context, pending writes | Open transaction until commit/rollback | Sharing a transaction across independent requests |
| **Background job / message** | Correlation ID, tenant/job ID, attempt number, cancellation scope | Job start until completion/cancellation | Reading leftover context from a prior HTTP request |
| **Application/process** | Immutable config, thread-safe shared clients/pools, feature policy version | Startup until shutdown/contractual reload | Holding "current user" state here |
| **Distributed/shared store** | Identified session state, distributed caches, cross-instance coordination data | Per TTL, versioning, persistence, and system policy | Using an unbounded in-memory Map assuming all instances see it |

### Identical Names Do Not Guarantee Identical Scopes

- `request.traceId`: helps trace one request; **never** use it as the key of a long-lived login session.
- `session.locale`: user preference spanning requests; a single request may have a temporary **locale override**.
- `transactionId`: meaningful only inside one transaction; never retain to reuse on another transaction.
- `tenantId`: can belong to a request, job, or session, yet must be **established from an authenticated/authorized source**, never trusting an arbitrary header.
- `config.defaultCurrency`: if immutable during process lifetime, shareable; an order's `quotedCurrency` belongs to its own business snapshot.

The design question is: **how long should each value live, and who has permission to change it?** Pick the storage location before picking a framework tool.

## 3. Before Refactoring Example: Two Requests Overwriting Global State

Suppose a server exposes an API to read an order and write an audit entry. The system receives `tenantId` and `traceId` from an authenticated adapter (to keep the example simple); a repository loads orders by ID. To isolate the **state interleaving** problem in this lesson, the example only writes audits and **does not fully depict authorization checks or multi-tenant query filtering**. In a real system, order-read queries must also check tenant/access permissions.

### 3.1. Buggy Design

```ts
type OrderRequest = Readonly<{
  orderId: string;
  tenantId: string;
  traceId: string;
}>;

type LoadedOrder = Readonly<{ id: string }>;

type AuditEvent = Readonly<{
  orderId: string;
  tenantId: string;
  traceId: string;
}>;

type Dependencies = {
  repo: {
    load(orderId: string): Promise<LoadedOrder>;
  };
  audit: {
    write(event: AuditEvent): Promise<void>;
  };
};

// PROCESS-WIDE SHARED STATE, WRONG FOR REQUESTS.
let activeTenantId = "";
let activeTraceId = "";

async function handleOrderBefore(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  activeTenantId = request.tenantId;
  activeTraceId = request.traceId;

  const order = await deps.repo.load(request.orderId);

  await deps.audit.write({
    orderId: order.id,
    tenantId: activeTenantId,
    traceId: activeTraceId
  });

  return order.id;
}
```

The happy path **with only one request** looks fine. Yet when A is at `await deps.repo.load("A")` and B begins, B overwrites both global variables before A reaches the audit step. `handleOrderBefore` no longer uses the context A started with.

### 3.2. Interleaving Diagram: Failure Occurs After an `await`

```mermaid
sequenceDiagram
    participant A as Request A
    participant G as Global activeTenantId
    participant B as Request B
    participant DB as Repository
    participant AU as Audit
    A->>G: write TENANT_A
    A->>DB: load(A), awaiting Promise
    B->>G: write TENANT_B
    B->>DB: load(B)
    DB-->>B: finishes B
    B->>AU: audit B, TENANT_B
    DB-->>A: finishes A
    A->>G: reads activeTenantId = TENANT_B
    A->>AU: audit A, TENANT_B (WRONG)
```

Multithreading is not required for this bug: in Node.js, requests can **interleave across asynchronous points**. Running multiple worker processes adds another risk: each process holds **its own copy of globals**, so in-memory globals are also unreliable as a shared source across instances.

### Why `try/finally` Restoring Globals Still Does Not Solve It

Someone might propose:

```ts
const previous = activeTenantId;
activeTenantId = request.tenantId;
try {
  await doWork();
} finally {
  activeTenantId = previous;
}
```

This only works in strictly controlled **synchronous, non-interleaved** scopes. With asynchronous requests, A and B can set and restore across each other, causing one request to read the other's state. `finally` ensures cleanup upon exiting a block; **it does not create request isolation**. Eliminate the shared "currently active" state rather than merely promising to erase it later.

## 4. Fixing at the Right Boundary: Explicit `RequestContext`

A verifiable approach is creating a **dedicated `RequestContext` upon receiving a request**, then passing it to operations that need tenant or trace info. In this simplified example, the request is already verified at the entry layer.

```ts
type RequestContext = Readonly<{
  tenantId: string;
  traceId: string;
}>;

function contextFromAuthenticatedRequest(
  request: OrderRequest
): RequestContext {
  return {
    tenantId: request.tenantId,
    traceId: request.traceId
  };
}

async function handleOrder(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  const context = contextFromAuthenticatedRequest(request);
  return loadAndAuditOrder(request.orderId, context, deps);
}

async function loadAndAuditOrder(
  orderId: string,
  context: RequestContext,
  deps: Dependencies
): Promise<string> {
  const order = await deps.repo.load(orderId);

  await deps.audit.write({
    orderId: order.id,
    tenantId: context.tenantId,
    traceId: context.traceId
  });

  return order.id;
}
```

**This is an alternative implementation**, not a same-named declaration alongside `handleOrderBefore`. Here, the function takes context explicitly and never reads `activeTenantId` or `activeTraceId`.

Why is this safer against the bug in question?

1. Each call allocates its own `context`; A and B cannot alter the **reference** received by the other call.
2. `RequestContext` holds primitive `string` fields; no mutable nested objects are shared in this example.
3. Both before and after `await`, `loadAndAuditOrder` reads from **the same call's parameter**.
4. The signature shows the function depends on tenant/trace; unit tests can pass context directly.
5. Data travels along the business boundary: the request's tenant/trace, not shared config.

**Limitations:** `Readonly<T>` in TypeScript is a **shallow type** check, not runtime deep freezing. If context holds mutable objects or crosses into untrusted code, use immutable representations/snapshots and keep unnecessary tokens/secrets out of context. `contextFromAuthenticatedRequest` is sound only when `request` actually passed authentication/authorization; never take tenant from a client payload and assume it safe.

### Refactoring or Bug Fix?

On sequential runs, the old and new functions return the same `order.id` and write the same audit. Under **concurrent requests**, the old version had a bug and the new version fixes it: that is an **intentional behavior change to satisfy the right contract**. Do not call it "pure behavior-preserving refactoring" in an absolute sense. In PRs, document the concurrency bug, repro test, and context-passing change; split PRs if system scope is wide.

### Context Is Not a "Bag of Everything"

A good `RequestContext` holds information that is **stable within one request, needed across multiple steps, and shares the same lifetime**. Do not stuff mutable `User` entities, all DB records, active transactions, unbounded caches, payment tokens, or unrelated business flags into it. Data specific to one use case should still travel via named parameters.

## 5. Deterministic Testing of Interleaving Bugs and Fixes

Race conditions are hard to reproduce when tests rely on `setTimeout` or "try running 100 times." Here, we control **when repository Promises resolve** to force A/B interleaving in a deterministic sequence.

### 5.1. Deferred Promise to Control Order

```ts
import { describe, expect, it } from "vitest";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(next => { resolve = next; });
  return { promise, resolve };
}

function createFixture() {
  const pendingA = deferred<LoadedOrder>();
  const pendingB = deferred<LoadedOrder>();
  const auditEvents: AuditEvent[] = [];

  const deps: Dependencies = {
    repo: {
      load(orderId) {
        if (orderId === "A") return pendingA.promise;
        if (orderId === "B") return pendingB.promise;
        throw new Error("Unknown order");
      }
    },
    audit: {
      async write(event) {
        auditEvents.push(event);
      }
    }
  };

  return { pendingA, pendingB, auditEvents, deps };
}

const requestA: OrderRequest = {
  orderId: "A",
  tenantId: "TENANT_A",
  traceId: "TRACE_A"
};
const requestB: OrderRequest = {
  orderId: "B",
  tenantId: "TENANT_B",
  traceId: "TRACE_B"
};
```

### 5.2. Test Proving Global State Produces the Bug

```ts
describe("global request state: characterization", () => {
  it("legacy version assigns wrong tenant/trace to request A", async () => {
    const f = createFixture();

    const a = handleOrderBefore(requestA, f.deps);
    const b = handleOrderBefore(requestB, f.deps);

    f.pendingB.resolve({ id: "B" });
    await b;
    f.pendingA.resolve({ id: "A" });
    await a;

    expect(f.auditEvents).toEqual([
      { orderId: "B", tenantId: "TENANT_B", traceId: "TRACE_B" },
      // This is the footprint of the BUG, not behavior to preserve.
      { orderId: "A", tenantId: "TENANT_B", traceId: "TRACE_B" }
    ]);
  });
});
```

This test **reproduces** and proves the legacy bug. It is not an expectation to keep post-refactoring. When fixing the bug, replace the buggy-behavior assertion with tests requiring **proper isolation**.

### 5.3. Test Requiring Each Request to Keep Its Own Context

```ts
describe("request-scoped context", () => {
  it("two interleaved requests record accurate tenant and trace", async () => {
    const f = createFixture();

    const a = handleOrder(requestA, f.deps);
    const b = handleOrder(requestB, f.deps);

    f.pendingB.resolve({ id: "B" });
    await b;
    f.pendingA.resolve({ id: "A" });
    await a;

    expect(f.auditEvents).toEqual([
      { orderId: "B", tenantId: "TENANT_B", traceId: "TRACE_B" },
      { orderId: "A", tenantId: "TENANT_A", traceId: "TRACE_A" }
    ]);
  });

  it("reversed completion order still avoids mixing contexts", async () => {
    const f = createFixture();
    const a = handleOrder(requestA, f.deps);
    const b = handleOrder(requestB, f.deps);

    f.pendingA.resolve({ id: "A" });
    await a;
    f.pendingB.resolve({ id: "B" });
    await b;

    expect(f.auditEvents.map(e => e.tenantId))
      .toEqual(["TENANT_A", "TENANT_B"]);
  });
});
```

The second test demonstrates **reversed completion order**. In real suites, add failure tests using deferred `reject` to verify failed requests write no audit and leak no context to other requests.

**Two critical points:**

- No timers and no dependence on fast/slow scheduler timing: fixtures yield **deterministic** results.
- These tests only prove we did not **record wrong info to audit** under the example's dependencies. They do not test real authorization, tenant-filtered queries, or production distributed tracing. Add integration/security tests where those are system contracts.

### 5.4. Additional Boundary Cases

| Situation | Risk | Verification |
| --- | --- | --- |
| A request fails mid-way | Context leaks to next request | Reject/cleanup and error-response tests |
| Request cancelled/timed out | Child tasks retain context and resources too long | Cancellation, cleanup, timeout tests |
| Two tenants share an order ID | Repo queries wrong data scope | Authorization and tenant-scoped query tests |
| Event/job runs after response | Inherits expired context | Create separate job context carrying needed correlation |
| Async callbacks/timers/queues | Context propagation has runtime limits | Runtime/framework integration tests |
| Multi-process/multi-instance server | Singleton Maps aren't shared; inconsistent state | Deployment tests; shared store if needed |
| Parallel test execution | Global reset in test A breaks test B | Isolation tests without relying on mutable singletons |

## 6. How Does Session Scope Differ from Request Scope?

**Request scope** ends when work for that request finishes. **Session scope** can span **multiple requests** of one login session or draft cart. Hence not everything fits request scope: if business rules require language preferences or draft carts to persist across requests, state must live in a session store or identified storage.

### Illustrating a Global Session Bug

```ts
// Wrong: every user on the same process writes to the same object.
let currentSession = {
  preferredLocale: "vi",
  cartId: ""
};

function changeCart(cartId: string) {
  currentSession.cartId = cartId;
}
```

This is **not** a session store: no session key, access control, expiration, logout, or multi-instance consistency. If two users call `changeCart`, the first user's value is overwritten.

### Session Stores Must Use Verified Identity

```ts
type SessionData = Readonly<{
  preferredLocale: string;
  cartId?: string;
  version: number;
}>;

interface SessionStore {
  get(sessionId: string): Promise<SessionData | undefined>;

  // Illustrates version-checked update, returning false on conflict.
  compareAndSet(
    sessionId: string,
    expectedVersion: number,
    next: SessionData
  ): Promise<boolean>;
}

async function changePreferredLocale(
  verifiedSessionId: string,
  newLocale: string,
  sessions: SessionStore
): Promise<void> {
  const existing = await sessions.get(verifiedSessionId);
  if (!existing) throw new Error("Session expired");

  const changed = await sessions.compareAndSet(
    verifiedSessionId,
    existing.version,
    {
      ...existing,
      preferredLocale: newLocale,
      version: existing.version + 1
    }
  );
  if (!changed) throw new Error("Concurrent session update");
}
```

This example shows **lifecycle and update management**; `verifiedSessionId` assumes prior authentication middleware. Never take an arbitrary session ID from the client and trust it unverified. In production, sessions also need **TTL, revoke/logout, access locks, sensitive-data protection, rotation, and concurrency policies**.

### Frequently Overlooked Questions

- Does "one session" mean per device, per browser tab, or one account across devices?
- Is the data still valid after logout or permission changes?
- Is session state shared across server instances or worker processes?
- Two requests editing a cart concurrently: which update wins, and are versions/transactions used?
- Can one request override `locale` temporarily without overwriting the session's `preferredLocale`?
- Does cookie-stored data require signing/encryption per security procedures, size bounds, and expiration?

**Session scope does not mean "put it in a global Map keyed by user ID."** An in-memory Map still lacks TTL/cleanup and can be non-durable or inconsistent across instances. Storage must match deployment and security requirements.

## 7. Transaction, Job, and Singleton: Three Easily Confused Lifetimes

### 7.1. Transaction Context Lives Only Within One Unit of Work

```ts
interface Transaction {
  updateOrder(orderId: string): Promise<void>;
  writeAudit(orderId: string): Promise<void>;
}

interface UnitOfWork {
  withinTransaction<T>(
    work: (tx: Transaction) => Promise<T>
  ): Promise<T>;
}

async function finalizeOrder(
  orderId: string,
  unitOfWork: UnitOfWork
): Promise<void> {
  await unitOfWork.withinTransaction(async tx => {
    await tx.updateOrder(orderId);
    await tx.writeAudit(orderId);
  });
}
```

This is an **API contract example** for transactions, not a complete database implementation. If the implementation guarantees commit/rollback, all operations inside the callback share **the same tx**. Never store `let currentTransaction` at module scope where another request could share it; transactions own dedicated lifetimes and resources. If using nested transactions, retries, or propagation, follow the concrete framework/driver semantics.

### 7.2. Background Jobs Must Have Their Own Context

When an HTTP request enqueues an async job, the job may run **after the request has ended** and even on another machine. Never let jobs read `activeTenantId` or `requestStore.getStore()` from the prior HTTP request; put **trusted required fields** into the message/job payload and construct a fresh JobContext in the worker:

```ts
type JobContext = Readonly<{
  jobId: string;
  tenantId: string;
  correlationId: string;
  attempt: number;
}>;

async function processInvoiceJob(
  context: JobContext,
  invoiceId: string,
  invoiceService: {
    generate(invoiceId: string, tenantId: string): Promise<void>;
  }
): Promise<void> {
  await invoiceService.generate(invoiceId, context.tenantId);
}
```

**Security note:** job payloads must be authenticated/authorized per the system's threat model; do not blindly trust tenant from external messages. `correlationId` links traces yet does not replace `jobId` or access rights; `attempt` belongs to one retry, while business logic needs idempotency under a separate stable key.

### 7.3. What Can Be Shared Process-Wide Reasonably?

A concurrency-safe connection pool, a logger without mutable current-user state, metrics clients, immutable configuration snapshots, and immutable policy registries can be **process-scoped dependencies**. Distinguish:

```ts
const featureDefaults = Object.freeze({
  orderTimeoutMs: 5000,
  enableReceipt: true
});

// Immutable configuration can be shared.
// Do not put current userId, tenantId, or traceId here.
```

Even configuration can be **reloaded**: if a request must observe one policy version throughout its flow, capture a **snapshot/version** into the request or transaction. Sharing resources safely does not mean sharing uncontrolled mutable state.

## 8. Implementation Options for Request Scope: Choose by Clarity

| Technique | Pros | Trade-offs / What to Verify |
| --- | --- | --- |
| **Explicit parameter passing** | Dependency clear in signatures; simple tests; framework-free | Passed across layers; avoid oversized contexts |
| **Per-request service instantiation** | Bundles request data and related dependencies | Ensure it isn't accidentally registered as a singleton |
| **Scoped dependency injection** | Framework manages lifecycle and cleanup; callers avoid repetitive passing | Scope semantics vary by framework; check injection into singletons |
| **AsyncLocalStorage (Node.js)** | Accesses context across an async chain without threading everywhere | Dependency becomes implicit; verify async propagation, cleanup, and runtime integration |
| **Framework internal context** | Leverages standard middleware/request storage | Know its scope, concurrency, streaming, and background-task behavior |
| **Keyed session store** | Persists state across requests | Does not replace request context; needs auth, TTL, concurrency, persistence |

### 8.1. Explicit Passing Is Usually a Good Starting Point

In the business domain, a function like:

```ts
function calculateTenantPrice(
  order: Order,
  tenantPricing: TenantPricingPolicy
): number {
  // Rules based on the specific tenant's policy.
  return tenantPricing.quote(order);
}
```

has clearer dependencies than `calculateTenantPrice(order)` silently calling `getCurrentTenant()`. Readers see the signature, tests supply fake policies, and no global request environment is needed.

### 8.2. When `AsyncLocalStorage` Helps and Its Limits

In **Node.js**, `AsyncLocalStorage` is an option for propagating context across async execution flows when supported by frameworks/middleware. Minimal example:

```ts
import { AsyncLocalStorage } from "node:async_hooks";

const requestContextStore = new AsyncLocalStorage<RequestContext>();

function withinRequest<T>(
  context: RequestContext,
  work: () => Promise<T>
): Promise<T> {
  return requestContextStore.run(context, work);
}

function requireRequestContext(): RequestContext {
  const context = requestContextStore.getStore();
  if (!context) throw new Error("Missing request context");
  return context;
}
```

Usage in middleware/adapter **post-authentication**:

```ts
async function adapterHandler(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  const context = contextFromAuthenticatedRequest(request);
  return withinRequest(context, () => handleOrder(request, deps));
}
```

Notice `handleOrder` in the example still passes context **explicitly**; the AsyncLocalStorage wrapper illustrates scope without forcing implicit reads. In a real app, if logging/tracing helpers call `requireRequestContext()`, verify they run **inside the scope** and no non-request path hits `Missing request context`.

**Do not treat `AsyncLocalStorage` as a "silver bullet":**

- It is not a session store, lacks persistence, and does not automatically carry context across **processes, queues, or networks**.
- Integrations with callbacks, event emitters, native addons, or externally created tasks may need explicit propagation handling; test against the real runtime/framework.
- If spawning tasks that outlive the response, decide their lifetime and retained data; avoid pinning large request objects or secrets longer than needed.
- `getStore()` creates **hidden dependencies**. It can suit infrastructure logging/tracing, while domain functions still favor explicit dependencies.
- The store holds an object that **is not automatically immutable**; do not share mutable objects for every layer to mutate freely.

### 8.3. Scoped DI Must Not "Leak" into Singletons

If `CurrentTenantService` is registered as request-scoped yet a singleton `PricingService` captures an **instance resolved from the first request**, it may reuse that first request's tenant for every subsequent request. Depending on the framework, scope mismatches may fail at startup or only surface at runtime. Understand container lifecycles, factories, proxies, and cleanup; test concurrent requests within one process and across instances where relevant.

## 9. Step-by-Step Refactoring Plan from Globals to the Right Scope

```mermaid
flowchart TD
    A["Find mutable globals and stateful singletons"] --> B["Inventory reads/writes/callers"]
    B --> C["Assign meaning and lifetime to each field"]
    C --> D{"Request, session, tx, job, or process?"}
    D --> E["Pick owner and scope mechanism"]
    E --> F["Lock down behavior/tests; reproduce race"]
    F --> G["Create new context/contract"]
    G --> H["Migrate one call path to context"]
    H --> I["Test concurrency, errors, cleanup"]
    I --> J{"Any reads/writes of old globals left?"}
    J -- "Yes" --> K["Migrate callers and update adapters"]
    K --> H
    J -- "No" --> L["Delete old state, verify deployment"]
```

### Step 1 — List State and Read/Write Paths

Search module-level mutable variables, singletons with `current...` fields, global mutable Maps, static fields, `setCurrentTenant`/`getCurrentTenant` helpers, middleware attaching temporary context, and tests mutating singletons. Inspect call sites and dependency graphs; never assume a variable named `cache` is automatically safe.

Record a simple map:

| Field | Writer | Reader | Proper Lifetime | Risk |
| --- | --- | --- | --- | --- |
| `activeTenantId` | Every request's middleware | Audit, repository helpers | Request | Cross-tenant bleed |
| `traceId` | Request ingress | Logger | Request or separate job | Wrong trace / hard debugging |
| `preferredLocale` | Account/session update page | UI rendering | Session/account per contract | Cross-user overwrite |
| `txConnection` | Unit of work | Repositories inside tx | Transaction | Shared transaction mix-up |
| `defaultTimeoutMs` | Controlled startup/config reload | Service clients | Process/config version | Inconsistent reload |
| `pendingJobAttempt` | Worker receiving job | Retry policy | Job attempt | Mixing attempts across jobs |

### Step 2 — Identify Trusted Sources and Invariants

For `tenantId`, the source is typically auth/authorization; for trace, initialize or validate appropriate inputs; for sessions, enforce keys and expiry. Define whether values are **required** or **optional**, mutable within their lifetime, who may write them, and how missing context behaves. Never invent a default tenant so a function "always runs" when missing context is a critical error.

### Step 3 — Write Tests Reproducing Bad Cases

Use deferred Promises or fake dependencies to guarantee race-inducing schedules rather than random sleeps. Write tests for normal single requests, interleaved pairs, mid-flight failures, missing contexts, isolated jobs, and concurrent session updates as needed.

### Step 4 — Pick the Smallest Scope Satisfying the Contract

Use local values for one calculation; request context for tenant/trace; session stores for cross-request data; transaction handles for one unit of work; job contexts for individual messages; process singletons only for valid shared resources or configs.

### Step 5 — Migrate Callers Incrementally

Prioritize sensitive paths such as auth, tenant, audit, and payments. Introduce meaningful parameter objects or scoped providers; keep adapters when legacy APIs need compatibility, yet **do not let two different state-reading paths coexist indefinitely**. If a legacy API relied on undefined global defaults, decide compatibility and tests explicitly instead of silently defaulting everyone to the same value.

### Step 6 — Check Error Paths and Cleanup

On both success and error/cancellation paths, context must never leak. Sessions need TTL/revocation, transactions must commit/rollback and release connections, and finished workers must drop old request references. Async contexts only reduce parameter passing; **they do not automatically clean up all resources**.

### Step 7 — Remove Global Paths and Measure Results

Once all valid callers have migrated, delete `activeTenantId` and old setters/getters; update mocks, tests, and docs. With external consumers, apply deprecation/versioning. Evaluate test flakiness, count of process-scoped mutable variables, unauthenticated tenant entry points, coupling, and edit counts when adding a context field.

## 10. Common Mistakes When "Fixing" Global Data

### 10.1. Moving a Global into a Nicely Named Singleton

```ts
class RequestState {
  tenantId = "";
}
export const requestState = new RequestState();
```

Naming a class `RequestState` does not make a singleton instance request-scoped. Every importer still reads/writes **the exact same object**. Proper instantiation and release scopes are required, not just relocating declarations.

### 10.2. Creating a Mutable `EverythingContext` Passed Everywhere

An object packing `tenant`, `user`, database transaction, session, currency, gateway, logger, cache, feature flags, and dozens of mutable fields hides responsibilities and stretches lifetimes wrongly. Split **contexts along real boundaries**; pass use-case dependencies explicitly and restrict writes.

### 10.3. Using Session for Per-Request State

If `currentTraceId` or "currently at step 2" is stored in session and two browser tabs send concurrent requests, they overwrite each other. That data should be **per-request**; sessions hold only cross-request semantic state.

### 10.4. Using Request Scope for State That Must Outlive Requests

A draft cart meant to survive across requests will disappear after the response if kept only in request-handler memory. When session/account persistence is needed, use a store with identity, expiry, and concurrency semantics.

### 10.5. Using an Unbounded Global Map as a Session Store

`const sessions = new Map()` in one process lacks TTL, cleanup, multi-instance consistency, revocation, and memory-leak protection. If using local caches, define eviction, keys, isolation, and resilience strategies. Never store plaintext secrets in uncontrolled caches.

### 10.6. Defaulting Tenant or User When Context Is Missing

`getCurrentTenant() ?? "default"` can turn an isolation failure into unauthorized data access. For access-controlled values, **missing context must fail explicitly**, never silently fall back to another tenant.

### 10.7. Treating Tracing Context as Authorization

A `traceId` may arrive from a client or infrastructure propagation; it is observability metadata, **not proof of access rights**. Likewise, a `tenantId` string inside `RequestContext` does not prove the caller may query that tenant. Real systems enforce auth/authz at boundaries and constrain repositories/queries.

### 10.8. Retaining Request References After a Job Starts

A background task accidentally closing over `req`/`res` and running hours later can retain sensitive data and resources unnecessarily. Pass **small, validated payloads with minimal correlation values**, build a fresh job context, and re-verify permissions when needed.

### 10.9. Ignoring Side Effects and Config Read Timing

A singleton that previously loaded config once, if made request-scoped, might reload config on every request—changing read timing, I/O volume, and performance. Conversely, process-caching a per-tenant policy can serve stale/wrong rates. Pin snapshots/versions per contract and test read paths.

### 10.10. Assuming Single-Request Unit Tests Suffice

Global-state bugs often surface only when requests interleave. Write deterministic concurrency tests and, where critical, integration tests covering middleware, DB, queues, session stores, and multiple processes. Sequential unit tests do not prove tenant or transaction isolation.

## 11. Metrics Aid Detection and Evaluation, Not Conclusions

| Signal | Can Help Reveal | Does Not Prove |
| --- | --- | --- |
| Mutable variables at module/process level | Global-state candidates needing review | That every variable has the wrong lifetime |
| Singletons with `currentUser`/`tenant` | Places prone to context leaks | Actual leakage without testing |
| Test flakiness under parallel runs | Reliance on shared global state across tests | That all flakiness is Global Data |
| Functions reading implicit context | Degree of hidden dependencies | That implicit context is always wrong; infra tracing can be acceptable |
| Wrong-tenant/audit error counts | Practical risk and impact | That switching to request scope alone guarantees security |
| Instance/worker counts and concurrent traffic | Likelihood of split or racing global state | That zero concurrency means zero design issues |
| Edit sites when adding a context field | Shotgun Surgery or poorly shaped context | That adding a field must always touch only one place |
| Session/cached entry lifetimes | Leak, staleness, revocation risks | That long lifetimes are always bugs |

A sensible post-refactoring goal is **reducing mis-scoped mutable state sources, making dependencies explicit, cutting concurrency bugs, and keeping tenant/request data strictly isolated per contract**. Do not set a KPI like "zero singletons": a singleton holding concurrency-safe resources can be completely sound.

## 12. Practice Exercises

### Exercise A — Two Requests in One Process

Request A sets `activeTenantId = "A"` and awaits the database. Request B overwrites it with `"B"`; A proceeds to write audit. Why is this not just a multithreading bug? Write a test without `setTimeout` to reproduce it.

*Hint:* Asynchronous Promises interleave within a single event loop. Use two deferred Promises and deliberately resolve B before A; verify A's audit still records A under the fixed design.

### Exercise B — What Should Span Multiple Requests?

An app needs to keep preferred language, trace ID, and a user's draft cart. Assign each to request/session/account/job or another store, with reasons.

*Hint:* Trace ID belongs to request/job; preferred locale can belong to account or session per contract; draft cart needs appropriate persistence if surviving across requests. Do not create a global `currentSession`.

### Exercise C — Singleton Holding a Connection Pool

A service has a singleton database pool designed for concurrent use. A reviewer wants to make the pool request-scoped because "every global is a smell." Should you agree immediately?

*Hint:* No. A pool is typically a valid process-scoped resource; an active transaction handle/connection in use needs its own scope. Evaluate thread safety, resource limits, and lifecycles rather than deleting singletons mechanically.

### Exercise D — `AsyncLocalStorage` Replacing Every Parameter?

A team puts tenant into `AsyncLocalStorage` and removes `tenantId` from all domain APIs. Unit tests now have to spin up an async store for every calculation, and non-HTTP workers crash with `Missing request context`. How should the design change?

*Hint:* Use async context in middleware/logging where fitting, yet domain/business methods should take tenant or policy explicitly when it is a meaningful dependency. Background jobs construct their own contexts instead of relying on nonexistent HTTP contexts.

### Exercise E — Overwritten Session Updates

Two tabs both read `SessionData.version = 8`; one updates locale, the other updates the cart. Both write back the entire object without version checks, losing one edit. Does storing sessions in Redis fix this by itself?

*Hint:* No. Define granularity and concurrency semantics such as compare-and-set/transactions/versioning, controlled retries, or separate keys/bounded ownership for distinct parts of state. A shared store does not automatically make business updates atomic.

### Exercise F — Job Uses the Last Request's Tenant

A queue worker calls `getCurrentTenant()`; when no request is active, it falls back to `"public"`. Identify potential bugs and how to fix them.

*Hint:* Jobs can run under the wrong tenant or lack proper permissions. Messages/jobs need authenticated tenant per threat model, correlation ID, job ID, and an isolated context. Missing required context must error clearly, never blindly fall back.

### Exercise G — Transaction Stored on a Singleton

`UnitOfWork.currentTx` is assigned when starting a transaction; another request arrives mid-transaction and calls repositories via `currentTx`. Why is adding `finally { currentTx = undefined }` insufficient?

*Hint:* Two transactions can interleave, overwriting and clearing each other before `finally` runs. Pass the `tx` handle via callback, DI scope, or framework-guaranteed propagation; test rollback/commit and concurrent requests.

### Lifecycle-Based Global Data Review Sheet

```text
Candidate:                activeTenantId / activeTraceId
Meaning:                  Tenant and correlation of a single request
Current location:         Mutable module globals
Writers/readers:          Middleware, audit, helpers
Proper lifetime:          One request, never outliving the request
Risk:                     Cross-request/tenant context bleed
Evidence:                 Interleaved A/B deferred test
Plan:                     Explicit RequestContext (or properly scoped DI)
Auth source:              Authenticated ingress / policy
Contracts preserved:      Result, audit payload, errors, I/O ordering
Intentional bug fix:      Audit A never writes tenant B under interleaving
Further checks:           Repo tenant filter, exceptions, jobs, cleanup
Out of scope:             Session cart, transaction handle, process pool
Tests:                    Deterministic concurrency, errors, auth/DB integration
Definition of done:       No callers reading globals and test isolation passes
```

## Key Takeaways

**State must be placed at the lifecycle to which it genuinely belongs.** Per-request data must never become a process-wide mutable variable; session data needs identity, expiry, and concurrency strategies; transaction handles belong to one unit of work; background jobs need isolated contexts; meanwhile concurrency-safe shared resources and immutable configuration can remain at application scope. Use **context, call sites, deterministic race tests, auth/transaction contracts, and operational metrics** to distinguish problematic Global Data from legitimate resource sharing. A successful refactoring clarifies dependencies, protects **isolation between requests and tenants**, and never silently alters business behavior or stretches data across the wrong lifetime.

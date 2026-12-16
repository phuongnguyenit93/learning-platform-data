# Verifying Data and Behavior Isolation Across Callers After Changes

A test may succeed when run alone, yet fail when run after another test. Two requests from two customers may receive the same discount even though each customer has its own policy. A function that "only reads configuration" may return an unexpected result because another component modified the shared configuration object. These symptoms are signals worth investigating for **Global Data**—especially when global data can be mutated from multiple sites.

This lesson belongs to the **Global Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with context, tests, and metrics, and select fitting refactorings rather than making mechanical edits. This lesson focuses on the step **after structural changes**: how to prove callers are **isolated in both data and behavior**, instead of merely deleting a `global` variable or moving it into a singleton.

> **A Global Data refactoring is trustworthy only when we know who owns the data, who may mutate it, which version each caller sees, and that processing caller A never silently alters outcomes or state belonging to caller B.**

The goal is not "re-initializing everything on every call." A shared immutable constant, a controlled connection pool, or a properly partitioned cache with clear consistency policies can still fit. What must be eliminated is **uncontrolled shared state and hidden dependencies that make behavior unpredictable**.

## 1. Global Data: Access Scope and Mutation Rights

**Global data** is state accessible from multiple components without being passed explicitly through each call's contract. It can take many forms without necessarily being declared with a `global` keyword.

| Form | Example | Risk to Verify |
| --- | --- | --- |
| **Module-level variable** | `let activePolicy = ...` imported in many places | One module mutates it; all other modules see the new policy |
| **Mutable singleton** | `AppSettings.instance.currentTenant` | Mixes state across requests or users |
| **Exported object** | `export const settings = { discount: 0.1 }` | `const` does not stop callers from mutating properties |
| **Shared cache/registry** | `Map` storing customer data with under-partitioned keys | Data leakage or serving stale/wrong-context data |
| **Environment config read everywhere** | `process.env.X`, runtime env vars | Hidden dependency; tests must mutate env; hard to pin snapshots |
| **Framework state or request context** | "current user", "current locale" in a shared holder | Mixing user, locale, or tenant under async processing |
| **Shared resources** | Connection pools, loggers, event buses | Not automatically wrong; requires thread/request safety contracts and access control |

**Not all shared data is a smell.** An immutable `MAX_RETRIES = 3` constant that genuinely applies uniformly across a module is simple and safe. A shared connection pool for reusing connections is typically necessary; problems arise only if per-request session/transaction state or tenant info is retained in the wrong scope.

### 1.1. Four Scopes to Distinguish

1. **Process/module scope:** multiple requests and tests in the same process can observe shared state.
2. **Application or tenant scope:** a configuration may intentionally be shared for tenant A, yet must never bleed into tenant B.
3. **Request/transaction scope:** a request needs a consistent policy version and context data from start to finish.
4. **Call or calculation scope:** a pure function must depend solely on its received inputs and never mutate data owned by other callers.

A refactoring can isolate call scope yet still fail tenant isolation if **the same mutable object is injected into every request**. Always write down "isolated from whom, at what scope" before declaring success.

## 2. What Are Data Isolation and Behavior Isolation?

### 2.1. Data Isolation

Caller A must not accidentally read or mutate state owned by caller B, except for data explicitly specified as **intentionally shared** under a clear contract.

For a multi-tenant quoting feature:

- Tenant A's pricing policy is not altered by B's configuration operations.
- A's audit entries never appear in B's reads.
- A caller receiving outputs or snapshots cannot corrupt the service's internal state by mutating the returned object.
- When policies update, a call knows which policy version applied.

Data isolation **does not necessarily** mean cloning every object. You can share immutable objects, isolate via partitioned keys, or restrict writes to a single owning source. What matters is having no unexpected mutation paths.

### 2.2. Behavior Isolation

Caller A's outputs, errors, and side effects must not depend on **the order, timing, or temporary configuration of caller B** outside interactions permitted by contract.

Examples:

- Given the same `QuoteRequest` and `PricingPolicy`, A returns the exact same value even if B just generated a quote.
- An audit write failure in A does not erase B's pricing policy.
- While A awaits `await`, B cannot alter a `currentPolicy` variable causing A to use half old policy and half new policy.
- B's tests do not require A's tests to run first to initialize or reset a singleton.

A calculation returning the right number yet writing audit under the wrong tenant **still violates behavior isolation**. Verify **return values, side effects, errors, ordering, and recording scope** together.

### 2.3. Isolation Does Not Mean Never Interacting

Two requests ordering the same product may validly modify shared inventory together. That is **designed interaction**, requiring transactions, concurrency control, idempotency, or proper locking. Do not "isolate" by giving each request an unsynchronized private inventory copy.

In this lesson, we only isolate illustrative pricing policies and audits into separate scopes. Real persistence/authorization transactions still demand dedicated boundary design.

## 3. Verification Signals After Global Data Refactoring

| Symptom | Hypothesis | Fitting Verification Check |
| --- | --- | --- |
| Tests pass alone, fail in full suite | Tests depend on module/singleton state or incomplete resets | Reverse order, run in parallel, inspect fixtures and module cache |
| Tenant A occasionally gets B's discount | Shared `currentTenant`/`activeDiscount` config | Interleaved A → B → A runs and concurrent two-request tests |
| Changing config after creating service alters old service's results | Service holds a mutable reference instead of a policy snapshot | Mutate input object post-constructor, re-check old service |
| Mixed audit/telemetry data | Store or key lacks caller partitioning | Interleaved read/write, compare traces per scope |
| Outputs unchanged yet one caller fails oddly | Another caller's exception/cleanup altered shared state | Inject errors, re-run the other caller, inspect side effects |
| Tests must mutate `process.env` in many places | Core reads config implicitly | Inject policy, isolate environment reads at composition root |
| One policy edit forces modifying many modules | Config knowledge and formulas scattered | Inspect PR co-change; centralize authoritative source appropriately |

In the code-smell identification module, these pieces of evidence outweigh counting `static` lines or singletons. A singleton can be completely safe if it holds immutable values; a per-request object remains dangerous if it holds a pointer to external mutable state.

## 4. Before-Change Example: Process-Wide Shared Pricing Config and Audit

Assume a quoting system with these rules:

- `vip` customers receive a tenant-defined discount expressed in **basis points**: 1,000 bps = 10%, 2,000 bps = 20%.
- `standard` customers receive no discount.
- Money is integer cents; quantities are positive and unit prices non-negative; math stays within safe integers.
- Rounding rule in the example is `Math.round` after summing all lines, not line-by-line.

An initial implementation using module variables and a shared audit array:

~~~ts
// quote-before.ts
export type QuoteRequest = Readonly<{
  orderId: string;
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export type QuoteResult = {
  orderId: string;
  subtotalCents: number;
  payableCents: number;
  policyVersion: string;
};

let activeVipDiscountBps = 1_000;
let activePolicyVersion = "default-v1";
const sharedAudit: QuoteResult[] = [];

export function configurePricing(
  discountBps: number,
  policyVersion: string
): void {
  activeVipDiscountBps = discountBps;
  activePolicyVersion = policyVersion;
}

export function quotePayable(request: QuoteRequest): QuoteResult {
  const subtotalCents = request.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const discount = request.tier === "vip"
    ? activeVipDiscountBps
    : 0;
  const result = {
    orderId: request.orderId,
    subtotalCents,
    payableCents: Math.round(
      subtotalCents * (10_000 - discount) / 10_000
    ),
    policyVersion: activePolicyVersion,
  };

  sharedAudit.push(result);
  return result;
}

export function getRecentQuotes(): QuoteResult[] {
  return sharedAudit; // Returns raw reference to shared data.
}
~~~

There are at least three issues:

1. `configurePricing` mutates **a process-wide pair of variables**; tenant B configuring pricing changes tenant A's results.
2. `sharedAudit` pools results across calls without scope or access control; across tenants, this leaks data.
3. `getRecentQuotes` returns the internal array directly; callers can `pop`, `splice`, or mutate a `QuoteResult`, affecting other callers.

### 4.1. Reproducing Cross-Caller Interleaving Bugs

~~~ts
import {
  configurePricing,
  quotePayable,
  getRecentQuotes,
  type QuoteRequest,
} from "./quote-before";

const sameBasket: QuoteRequest = {
  orderId: "order-1",
  tier: "vip",
  lines: [{ unitPriceCents: 10_000, quantity: 1 }],
};

configurePricing(1_000, "tenant-A-v1");
const a1 = quotePayable(sameBasket); // 9_000 cents.

configurePricing(2_000, "tenant-B-v1");
const b1 = quotePayable(sameBasket); // 8_000 cents.

// A never reconfigured; its result now depends on B.
const a2 = quotePayable(sameBasket); // 8_000 cents, version tenant-B-v1.

const visibleAudit = getRecentQuotes();
visibleAudit.splice(0, 1); // Deletes a record from shared audit.
~~~

The hazard is not the arithmetic, but that **the function's real inputs are missing from its signature**. `quotePayable(request)` actually depends on two module variables; `getRecentQuotes()` exposes mutable internal state.

### 4.2. The Issue Worsens Under Asynchronous Processing

~~~ts
// Illustrates an anti-pattern, never use in production:
async function quoteAfterLookup(
  request: QuoteRequest,
  loadCustomer: () => Promise<void>
): Promise<QuoteResult> {
  await loadCustomer();
  return quotePayable(request);
}
~~~

Between receiving request A and `loadCustomer()` completing, request B can call `configurePricing`. A will use the policy **active in the module when execution resumes**, not necessarily A's policy when the request began.

Some runtimes execute only one JavaScript thread at a time, yet `await`, callbacks, and task scheduling still make calls **interleave**. You do not need two CPU threads hitting the same line simultaneously to suffer shared-state bugs.

## 5. Redesign: Moving Context and Dependencies to the Right Scope

A fitting design here is creating `QuoteService` with a **policy snapshot** and an **audit port** supplied at the application boundary. Each tenant or request receives an appropriate instance and dependencies; the core never touches a global `currentTenant` or `activePolicy`.

### 5.1. Explicit Contracts

~~~ts
// quote-service.ts
export type PricingPolicy = Readonly<{
  vipDiscountBps: number;
  version: string;
}>;

export type QuoteRequest = Readonly<{
  orderId: string;
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export type QuoteResult = Readonly<{
  orderId: string;
  subtotalCents: number;
  payableCents: number;
  policyVersion: string;
}>;

export interface QuoteAuditPort {
  record(entry: QuoteResult): Promise<void>;
}
~~~

`PricingPolicy` describes a **value**, requiring no singleton. `QuoteAuditPort` describes the recording behavior without dictating storage, tenancy, or transactions. Those belong to implementations/boundaries. The `version` field makes quote outputs declare which policy applied—useful for comparison and auditing.

### 5.2. Implementation with Clear Data Ownership

Place in the same `quote-service.ts` file after the types above:

~~~ts
export class QuoteService {
  private readonly policy: PricingPolicy;

  constructor(
    policy: PricingPolicy,
    private readonly audit: QuoteAuditPort
  ) {
    if (
      !Number.isInteger(policy.vipDiscountBps) ||
      policy.vipDiscountBps < 0 ||
      policy.vipDiscountBps > 10_000 ||
      typeof policy.version !== "string" ||
      !policy.version.trim()
    ) {
      throw new Error("Invalid pricing policy");
    }

    // Keep a defensive copy: callers cannot alter the service's policy
    // by mutating the object passed into the constructor.
    this.policy = Object.freeze({
      vipDiscountBps: policy.vipDiscountBps,
      version: policy.version,
    });
  }

  async quote(request: QuoteRequest): Promise<QuoteResult> {
    if (
      typeof request.orderId !== "string" ||
      !request.orderId.trim()
    ) {
      throw new Error("Order id is required");
    }
    if (request.tier !== "standard" && request.tier !== "vip") {
      throw new Error("Unsupported customer tier");
    }
    if (!Array.isArray(request.lines)) {
      throw new Error("Order lines must be an array");
    }

    let subtotalCents = 0;
    for (const line of request.lines) {
      if (
        !line ||
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid quote line");
      }
      const amount = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(amount)) {
        throw new Error("Line amount exceeds safe integer range");
      }
      subtotalCents += amount;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Subtotal exceeds safe integer range");
      }
    }

    const discountBps = request.tier === "vip"
      ? this.policy.vipDiscountBps
      : 0;
    const scaled = subtotalCents * (10_000 - discountBps);
    if (!Number.isSafeInteger(scaled)) {
      throw new Error("Scaled subtotal exceeds safe integer range");
    }

    const result: QuoteResult = Object.freeze({
      orderId: request.orderId,
      subtotalCents,
      payableCents: Math.round(scaled / 10_000),
      policyVersion: this.policy.version,
    });

    // Audit receives an independent value record, sharing no
    // mutable alias with the object returned to the caller.
    await this.audit.record(Object.freeze({ ...result }));
    return result;
  }
}
~~~

Within this example's scope:

- Each instance retains a copy of an **immutable policy for the instance's lifetime**.
- Calculations read no mutable module variables, so **calling B cannot alter instance A's policy** merely by configuring instance B.
- `QuoteResult` holds primitive fields only; shallow `Object.freeze` suffices for direct properties here. For results containing nested objects/arrays, design matching copying/immutability.
- Audit is injected. **Only when the service-creation layer supplies properly scoped audit ports** can callers separate records by tenant/request; an unpartitioned shared port can still mix data.
- `quote` returns only **after audit succeeds**, matching the illustrative contract. If audit fails, the promise rejects; altering error-handling policy must be treated as a separate functional change.

Multiplication here is bounded by `Number.isSafeInteger(scaled)` to prevent precision loss. Production systems may require specific currencies, rounding rules, or arbitrary-precision numeric types. Never turn a Global Data refactoring into an unintended change to monetary formulas.

### 5.3. Where Services Are Instantiated Determines Isolation Scope

~~~ts
import {
  QuoteService,
  type PricingPolicy,
  type QuoteAuditPort,
} from "./quote-service";

function createQuoteScope(
  policy: PricingPolicy,
  audit: QuoteAuditPort
): QuoteService {
  return new QuoteService(policy, audit);
}

const auditA: QuoteAuditPort = {
  async record(entry) {
    // Writes to scope A's audit channel (illustrative example).
    void entry;
  },
};

const auditB: QuoteAuditPort = {
  async record(entry) {
    // Writes to scope B's audit channel (illustrative example).
    void entry;
  },
};

const scopeA = createQuoteScope(
  { vipDiscountBps: 1_000, version: "A-v1" },
  auditA
);
const scopeB = createQuoteScope(
  { vipDiscountBps: 2_000, version: "B-v1" },
  auditB
);
~~~

`scopeA` and `scopeB` have distinct data and dependencies. In real systems, the **composition root** must fetch policies from a trusted source **by authenticated tenant**, never trusting an arbitrary client-supplied tenant string. Pricing services do not automatically solve authorization or database partitioning.

Nor is a new `QuoteService` required for *every* request: if all requests for tenant A share the same immutable policy and a concurrency-safe audit port, reusing the service at tenant scope works well. When policy changes, instantiate a new snapshot/instance or versioning mechanism. **Ownership scope is what matters, not `new` call count.**

## 6. Verifying Data: A Is Unchanged by B's Operations

We must test what the new structure **promises**. Simply seeing two distinct instances is insufficient; run interleaved operations and inspect results, audits, policies, and mutated input objects.

### 6.1. Scope and Call-Order Independence Tests

Vitest example importing `QuoteService` and exported types from `quote-service.ts`:

~~~ts
// quote-service.test.ts
import { describe, expect, it } from "vitest";
import {
  QuoteService,
  type QuoteAuditPort,
  type QuoteResult,
  type QuoteRequest,
} from "./quote-service";

const basket: QuoteRequest = {
  orderId: "q-1",
  tier: "vip",
  lines: [{ unitPriceCents: 10_000, quantity: 1 }],
};

describe("QuoteService: data isolation", () => {
  it("A -> B -> A preserves each scope's policy", async () => {
    const auditEntriesA: QuoteResult[] = [];
    const auditEntriesB: QuoteResult[] = [];

    const auditA: QuoteAuditPort = {
      async record(entry) {
        auditEntriesA.push(entry);
      },
    };
    const auditB: QuoteAuditPort = {
      async record(entry) {
        auditEntriesB.push(entry);
      },
    };

    const a = new QuoteService(
      { vipDiscountBps: 1_000, version: "A-v1" },
      auditA
    );
    const b = new QuoteService(
      { vipDiscountBps: 2_000, version: "B-v1" },
      auditB
    );

    const a1 = await a.quote(basket);
    const b1 = await b.quote(basket);
    const a2 = await a.quote(basket);

    expect(a1.payableCents).toBe(9_000);
    expect(b1.payableCents).toBe(8_000);
    expect(a2.payableCents).toBe(9_000);
    expect(a1.policyVersion).toBe("A-v1");
    expect(b1.policyVersion).toBe("B-v1");
    expect(a2.policyVersion).toBe("A-v1");
    expect(auditEntriesA).toHaveLength(2);
    expect(auditEntriesB).toHaveLength(1);
    expect(auditEntriesA.every(
      (entry) => entry.policyVersion === "A-v1"
    )).toBe(true);
    expect(auditEntriesB[0].policyVersion).toBe("B-v1");
  });

  it("mutating input policy object does not alter created instance", async () => {
    const mutablePolicy = {
      vipDiscountBps: 1_000,
      version: "A-v1",
    };
    const audit: QuoteAuditPort = {
      async record() {},
    };
    const a = new QuoteService(mutablePolicy, audit);

    mutablePolicy.vipDiscountBps = 2_500;
    mutablePolicy.version = "A-v2";

    const existing = await a.quote(basket);
    expect(existing.payableCents).toBe(9_000);
    expect(existing.policyVersion).toBe("A-v1");

    const updated = new QuoteService(mutablePolicy, audit);
    expect((await updated.quote(basket)).payableCents).toBe(7_500);
  });

  it("invalid input never writes audit", async () => {
    const entries: QuoteResult[] = [];
    const audit: QuoteAuditPort = {
      async record(entry) { entries.push(entry); },
    };
    const service = new QuoteService(
      { vipDiscountBps: 1_000, version: "A-v1" },
      audit
    );

    await expect(service.quote({
      orderId: "invalid",
      tier: "vip",
      lines: [{ unitPriceCents: 100, quantity: -1 }],
    })).rejects.toThrow("Invalid quote line");

    expect(entries).toHaveLength(0);
    expect((await service.quote(basket)).payableCents).toBe(9_000);
  });
});
~~~

Testing **A → B → A** is not mere ceremony. It directly targets a classic global-state failure: A returns right the first time, B mutates shared state, and A fails on the second call. Also run **B → A → B** so a single test order cannot mask bugs.

### 6.2. Anti-Aliasing Test Between Output and Audit

With primitive-field results using `Object.freeze`, a test can verify:

~~~ts
const records: QuoteResult[] = [];
const audit: QuoteAuditPort = {
  async record(entry) { records.push(entry); },
};
const service = new QuoteService(
  { vipDiscountBps: 1_000, version: "A-v1" },
  audit
);

const result = await service.quote(basket);
expect(result).toEqual({
  orderId: "q-1",
  subtotalCents: 10_000,
  payableCents: 9_000,
  policyVersion: "A-v1",
});
expect(records[0]).toEqual(result);
expect(records[0]).not.toBe(result);
expect(Object.isFrozen(result)).toBe(true);
~~~

`not.toBe` checks **distinct object references**, not universal deep isolation for all data types. For outputs with nested arrays or mutable objects, test those parts directly. Also, copying here protects the audit–caller boundary; it does not mean audit is persisted in a database or meets compliance rules.

## 7. Verifying Behavior Under Asynchronously Interleaved Requests

One of the hardest Global Data bugs to spot is timing dependence. Sequential tests miss cases where request A awaits I/O, B mutates state, and A resumes.

### 7.1. Test with a Deferred Audit Port

This snippet belongs in the same test file, using `basket`, `QuoteService`, and imports from Section 6:

~~~ts
it("A awaiting audit is unaffected by B's call", async () => {
  let signalAStarted!: () => void;
  let resumeA!: () => void;
  const aStarted = new Promise<void>((resolve) => {
    signalAStarted = resolve;
  });
  const gateA = new Promise<void>((resolve) => {
    resumeA = resolve;
  });

  const eventsA: string[] = [];
  const eventsB: string[] = [];

  const auditA: QuoteAuditPort = {
    async record(entry) {
      eventsA.push(entry.policyVersion);
      signalAStarted();
      await gateA; // Simulates A's pending I/O.
    },
  };
  const auditB: QuoteAuditPort = {
    async record(entry) {
      eventsB.push(entry.policyVersion);
    },
  };
  const a = new QuoteService(
    { vipDiscountBps: 1_000, version: "A-v1" },
    auditA
  );
  const b = new QuoteService(
    { vipDiscountBps: 2_000, version: "B-v1" },
    auditB
  );

  const pendingA = a.quote(basket);
  await aStarted;
  const resultB = await b.quote(basket);
  resumeA();
  const resultA = await pendingA;

  expect(resultA.payableCents).toBe(9_000);
  expect(resultB.payableCents).toBe(8_000);
  expect(eventsA).toEqual(["A-v1"]);
  expect(eventsB).toEqual(["B-v1"]);
});
~~~

This test uses a deliberate sync point (`aStarted`) and pause gate (`gateA`), reproducing A starts → B finishes → A resumes **without relying on `setTimeout` or machine speed**. Concurrency tests written with random sleeps pass or fail erratically and make weak evidence.

Still, this test **does not prove safety across all possible interleavings**. For systems with multiple awaits, caches, transactions, or threads, pick sensitive interleaving points, test races/transactions at their proper layers, and add stress tests or model checking where warranted.

### 7.2. Test That Failure in A Does Not Corrupt B

~~~ts
it("A's audit failure does not alter B", async () => {
  const auditA: QuoteAuditPort = {
    async record() { throw new Error("audit-A unavailable"); },
  };
  const eventsB: string[] = [];
  const auditB: QuoteAuditPort = {
    async record(entry) {
      eventsB.push(entry.policyVersion);
    },
  };

  const a = new QuoteService(
    { vipDiscountBps: 1_000, version: "A-v1" },
    auditA
  );
  const b = new QuoteService(
    { vipDiscountBps: 2_000, version: "B-v1" },
    auditB
  );

  await expect(a.quote(basket))
    .rejects.toThrow("audit-A unavailable");

  const resultB = await b.quote(basket);
  expect(resultB.payableCents).toBe(8_000);
  expect(eventsB).toEqual(["B-v1"]);
});
~~~

Here we test **failure isolation at the instance and fake-port level**. It does not prove a shared production database or event bus always isolates outages. If A and B share backing storage, widespread infrastructure failures can still affect both; that is a separate failure boundary to design and monitor.

## 8. Verification Matrix: Data, Behavior, Timing, and Scope

When handing off a Global Data refactoring, build a clear verification matrix:

| Check | Caller A Action | Caller B Action | What Must Remain Invariant |
| --- | --- | --- | --- |
| **Config independence** | Quotes with policy A | Quotes with policy B | A continues using version A |
| **Defensive copy** | Creates service from policy object | Mutates original policy object | Service A retains snapshot received |
| **Output write-back protection** | Receives quote result | Caller attempts to mutate result | State used for subsequent quotes unchanged |
| **Scoped audit** | Logs event A | Logs event B | A's logs never contain B's data |
| **Interleaved order** | Starts then awaits `await` | Completes while A awaits | A still returns result under policy A |
| **Isolated failures** | Port A throws exception | Port B stays operational | A's failure alters neither B's data nor dependencies |
| **Repeated invocations** | A → B → A | B → A → B | No singleton resets needed between calls |
| **Policy versioning** | Uses old policy snapshot | Publishes new policy | Quote records exact policyVersion applied |
| **Invalid inputs** | Sends negative line quantity | B sends valid request | A's error produces no audit or broken state in B |
| **Consumer compatibility** | Caller uses legacy public API | Core switched config mechanism | Promised outputs, errors, and side effects unchanged unexpectedly |

Not every task requires every row. For **immutable shared reads**, mutation/tenant tests can be simpler. For sensitive or multi-tenant data, combine permission and storage-partition tests; service tests alone are insufficient.

### 8.1. Acceptance Criteria Written Before Refactoring

A team can agree on statements like:

1. **Identical data and policy version** must produce identical quote results.
2. No request may alter the policy used by another request through out-of-contract mutable state.
3. Audit receives entries under an **authenticated scope**; A's data cannot be read via B's API.
4. Execution order of A/B and failure of one party do not alter valid behavior of the other.
5. Public APIs and consumer-promised behavior remain compatible, or follow an explicit versioning/migration plan.

When tests encode these criteria, refactoring success is verified by **observable behavior**, not merely cleaner dependency graphs.

## 9. Avoid Accidentally Just Relocating Global Variables

### 9.1. Injected Singletons Can Still Be Global Data

~~~ts
class MutablePricingConfig {
  vipDiscountBps = 1_000;
}

const sharedConfig = new MutablePricingConfig();

class PriceCalculator {
  constructor(private readonly config: MutablePricingConfig) {}

  payableCents(subtotalCents: number): number {
    return Math.round(
      subtotalCents * (10_000 - this.config.vipDiscountBps) / 10_000
    );
  }
}

const a = new PriceCalculator(sharedConfig);
const b = new PriceCalculator(sharedConfig);
sharedConfig.vipDiscountBps = 2_000;
// Both a and b now read the new rate.
~~~

The constructor signature lists the dependency, yet both instances hold **the same mutable object**. Dependency injection solves **hidden dependencies**; it does not automatically solve **ownership and lifetime scope**. If a stable snapshot is needed, services must accept an immutable value or defensively copy needed fields as in Section 5.

### 9.2. `const` and `readonly` Are Insufficient

~~~ts
export const sharedSettings = {
  policy: { vipDiscountBps: 1_000 },
};

// In another file:
sharedSettings.policy.vipDiscountBps = 2_000;
~~~

`const` prevents reassigning `sharedSettings`, not mutating nested objects inside. TypeScript `readonly` checks primarily at compile time and can be bypassed via mutable aliases, casts, or plain JavaScript. Shallow `Object.freeze` also leaves nested objects unfrozen.

For truly safe sharing, choose **appropriate value types, write permissions, and ownership structures**. For objects holding `Date`, `Map`, `Set`, or stateful classes, never rely on surface freezing for immutability.

### 9.3. Moving Globals to `AsyncLocalStorage` Does Not Remove All Risk

Request-context mechanisms like `AsyncLocalStorage` in Node.js can help attach data across async chains when used properly. However, they **do not automatically enforce authorization**, do not fix tenantless cache keys, and do not make mutable objects inside the context immutable. Each scope still needs right-sized data, clear lifetimes, and tests across real async boundaries.

When implicit context isn't genuinely needed, **passing policy/context explicitly into use cases** is often simpler and easier to test.

## 10. Boundaries to Preserve Even After Removing Global State

### 10.1. Configuration Changing Over Time

A policy may update between two requests. Demanding **every request forever use the same version** is wrong. What must be defined is **when snapshots are taken and consistency within a single use case**.

For example:

- Request A begins with `policyVersion = v1`, so every step in A uses v1.
- A new policy v2 is published.
- Request B starting afterward can use v2.
- A finishes under v1 and records v1 in its result and audit.

If regulations require switching policies mid-transaction, that is a separate requirement needing explicit contracts—not something inferred from dependency injection mechanics.

### 10.2. Shared Caches Must Be Partitioned

A process-wide cache can be reasonable to cut read costs, provided keys contain **proper isolation and validity dimensions**:

~~~ts
type CacheKey = Readonly<{
  tenantId: string;
  policyVersion: string;
  currency: string;
}>;

function cacheKey(key: CacheKey): string {
  // JSON.stringify produces structured encoding
  // preserving the exact field order of this array literal.
  return JSON.stringify([
    key.tenantId,
    key.policyVersion,
    key.currency,
  ]);
}
~~~

This is merely a policy-cache key example; it is **insufficient** for caching full quotes that depend on order lines, quantities, customer tiers, and other factors. Cache keys must capture every relevant input or cache only valid shareable intermediates. Include expiration/invalidation, access protection, and never return mutable references that could corrupt cached entries.

### 10.3. Do Not Arbitrarily Duplicate Shared Databases or Connection Pools

Database pools are typically shared to manage connection counts. However, **transaction/session state, tenant permissions, and request data** must bind properly to each transaction and clean up cleanly. If a pool reuses connections carrying session variables, confirm they reset per contract before reuse.

Never spin up a separate database per call just to "eliminate globals." **Isolating business state** and **reusing infrastructure resources** are two separate concerns.

## 11. Preserving Caller Contracts When Switching to Explicit Dependencies

Migrating an API from:

~~~ts
configurePricing(1_000, "A-v1");
const quote = quotePayable(request);
~~~

to:

~~~ts
const scoped = new QuoteService(policyA, auditA);
const quote = await scoped.quote(request);
~~~

can **change signatures, sync vs. async return types, error shapes, and audit timing**. That is no longer purely internal refactoring if external consumers expect compatibility.

### 11.1. Distinguish Two Kinds of Change

| Kind | Example | Verification Approach |
| --- | --- | --- |
| **Internal refactor keeping public contract** | Keep legacy endpoint, change how use case obtains policy; adapter still returns per old contract | Contract tests and regression tests at the exact entry point |
| **Intentional interface change** | Have callers supply tenant context/policy instead of mutating globals; sync becomes async | Versioning, migration, docs, and tests per consumer group |

Do not silently turn a synchronous function async and claim "just cleaned up global state." If the goal is preserving a sync API, core logic should expose sync calculation on a policy snapshot, while audit I/O is orchestrated separately **when contracts and error policies permit**.

### 11.2. Compatibility Facades Have Value but Require Defined Limits

During migration, the legacy API can be retained temporarily:

~~~ts
// Illustrative compatibility signature, not a full implementation.
function quoteWithLegacyApi(request: QuoteRequest): number {
  // Obtain policy resolved from the caller's proper scope,
  // or use an official default for the legacy API.
  return legacyCalculator(request);
}
~~~

`legacyCalculator` here is a placeholder; real implementations require an authoritative policy source and contract tests. If the old API carries no tenant identity or context, **you cannot infer the right multi-tenant policy** merely by renaming variables; you need an authenticated context from the boundary or a version-upgrade plan.

Keeping a facade does not mean keeping a mutable global `currentTenant` "for convenience." If the legacy approach failed to isolate tenants, the team must **fix the bug and handle the public contract change**, rather than claiming unchanged behavior after intentionally fixing discrepancies.

### 11.3. Test Everything That Must Not Change

During migration, tests should assert more than monetary totals:

- Response/API shapes and versions;
- Error values, throw conditions, or promise rejections;
- Ordering between audit writes and returning results;
- Policy snapshot capture timing;
- Tenant data partitioning and protection;
- Handling of historical/finalized snapshots;
- Latency, allocations, or connection counts if SLOs apply.

Formatting or policy adjustments may need tracking as **separate functional changes**, even within the same Global Data cleanup initiative.

## 12. End-to-End Refactoring and Verification Workflow

~~~mermaid
flowchart TD
    A["Spot mutable Global Data"] --> B["List reads, writes, alias holders, and lifetime scope"]
    B --> C["Identify callers, contracts, and intentionally shared data"]
    C --> D["Write A-B-A, interleaving, and error tests"]
    D --> E{"Does state genuinely need sharing?"}
    E -- "Yes, per contract" --> F["Design owner, partitioning, sync, and invalidation"]
    E -- "No" --> G["Pass explicit dependencies / right-scoped snapshots"]
    F --> H["Preserve contracts and isolate sensitive data"]
    G --> H
    H --> I["Migrate callers incrementally; keep adapters if needed"]
    I --> J["Unit + integration + contract tests"]
    J --> K{"No data/behavior mixing and no out-of-scope contract drift?"}
    K -- "Yes" --> L["Monitor operations, accept change"]
    K -- "No" --> M["Adjust boundaries or revert"]
~~~

**Step 1 — Name the shared state.** Find module variables, singletons, caches, static fields, env vars, request holders, exported objects, and long-lived closures. Record **who reads, who writes, when created, when invalidated**. Even variables exported with `const` must be checked for mutable properties.

**Step 2 — Pick isolation boundaries.** Distinguish app-wide policies, per-tenant policies, per-request versions, and per-call local state. Identify authenticated data sources; never trust freeform tenant IDs from untrusted inputs.

**Step 3 — Record existing behavior and right requirements.** Run A → B → A, B → A → B, interleaving, alias mutation, and error injection. Where current behavior is a data-leak bug, **characterization tests can document the bug**, while acceptance tests enforce the verified safe contract.

**Step 4 — Move state to its owner.** Choose explicit arguments, policy snapshots, scoped dependency injection, or a controlled state-managing service. Never just swap `globalSettings` for `SingletonSettings.instance`.

**Step 5 — Preserve boundary APIs where needed.** Migrate internal callers and keep compatibility facades for out-of-scope consumers. When changing sync/async or adding tenant context, plan versioning instead of hiding contract changes.

**Step 6 — Check error paths and concurrency.** Test failed calls, timeouts, retries, and interleaving at await points. For DBs/caches, run integration tests with real partitioning; fake-port tests verify only part of the picture.

**Step 7 — Evaluate post-change.** Check whether order-dependent test failures, singleton resets, and ripple edits decreased, and whether finding the right policy got easier. Also measure scope-creation cost, memory, and latency if paths have tight budgets.

## 13. Evidence and Metrics to Track

| Evidence/Metric | What It Reveals | Limitation |
| --- | --- | --- |
| **Write sites targeting same state** | Can multiple actors alter one source of truth? | Even one write site can fail without access/version control |
| **Object lifetime scope** | How many requests/tenants/tests does the object span? | Long-lived objects aren't risky when immutable with clear sharing contracts |
| **Test order dependence** | Do tests depend on global resets or run order? | A small suite doesn't cover all interleavings |
| **Singleton reset counts in tests** | Does core hold hidden state hard to configure? | Fixture resets are sometimes legitimate in integration tests |
| **Co-change and code churn** | Does adding a policy/tenant force editing many files? | Inspect root cause rather than just counting commits |
| **Cross-tenant access in audits/logs** | Signs of wrong-scope reads/writes? | Never log sensitive data for debugging; protect privacy |
| **Error propagation** | Does one scope's failure break other scopes? | Shared infra still has valid blast-radius boundaries to manage |
| **Latency, CPU, memory, allocations** | Do snapshots/instances carry material overhead? | Isolation correctness cannot be inferred from benchmarks |
| **Contract/integration tests** | Do public APIs and boundaries honor contracts? | Does not prove all consumers and environments were tested |

Use metrics to **prioritize investigation** and evaluate post-refactoring results. Dropping global count from 10 to 2 proves nothing about isolation if the remaining two are mutable registries editable by any request.

## 14. When Is Global Sharing Still a Good Choice?

### 14.1. Truly Immutable Constants

~~~ts
export const BASIS_POINTS_PER_WHOLE = 10_000;
~~~

A shared definition for units or fixed formulas reduces Duplicate Code. However, two policies that happen to share 10% for unrelated business reasons **must not share one policy constant** solely to remove duplication.

### 14.2. Read-Mostly, Owned Registries

A registry populated with handlers/plugins at startup and locked thereafter can fit. Check whether plugins can register post-startup, update concurrency, and versioning. Exporting a mutable `Map` for any module to `set` is not ownership control.

### 14.3. Connection Pools, Loggers, and Monitoring

These are resources intentionally shared across requests. Inject them for testability and swapping, without instantiating one per request. Ensure sensitive context like tenant, trace, or transaction info is **attached at the right scope**, not stored as a mutable "current user" field on a shared logger/pool.

### 14.4. Shared Caches with Consistency Policies

Caches can be global to reuse shared data. Key requirements are valid keys, access control, validity windows, invalidation, and outputs protected from accidental mutation. Isolating via **keys and access contracts** can outperform duplicating entire caches per request.

## 15. Misconceptions to Avoid

**"Turning globals into private static fields finishes the job."** Wrong if many callers can still invoke setters and mutate the same instance's state.

**"Every service receives constructor parameters, so everything is isolated."** Not if every service receives the same mutable object. Check aliases, lifetimes, and update mechanisms.

**"Sequential tests all pass, so no bugs remain."** Bugs may appear under reversed order or when two requests interleave while awaiting I/O.

**"Node.js is single-threaded, so races cannot happen."** A single program interleaves async tasks across the event loop; shared state still causes timing-dependent behavior. Some setups also use workers/processes, complicating state scopes further.

**"Cloning all data makes everything safe."** Deep cloning can be expensive, break class semantics, lose identity, or create snapshots out of sync with the database. Clone at right boundaries and still enforce permissions.

**"Giving every request its own cache is always best."** Not always. For large shared datasets, per-request caches waste resources; partitioned caches with TTL and access contracts often fit better.

**"Unit tests separating A/B audits prove zero real data leakage."** No. They prove injection wiring and logic within fake boundaries. Multi-tenant systems must verify real database/cache queries, permissions, and partitioning.

**"Zero Global Data means zero Shotgun Surgery."** Not necessarily; policies can still be duplicated across layers. Track how many decision sites a business change touches, not just where variables sit.

## 16. Practice Scenarios

### Scenario A — Shared Locale Configuration

An API sets `AppSettings.currentLocale = "vi-VN"` before rendering an invoice. Request B sets `"en-US"` while A awaits data, causing A to occasionally render English invoices.

**Question:** how do you verify data and behavior isolation?

**Hint:** move authenticated locale into per-request context or a render parameter, capturing a snapshot before async steps. Test A(vi) → B(en) → A alongside interleaving at `await`. Verify both invoice body copy and locale metadata, not merely that two context objects exist.

### Scenario B — Singleton Config Injected Everywhere

`PriceCalculator` takes `Config` via constructor, yet both A and B receive `sharedConfig`. B sets `sharedConfig.vipDiscount = 0.2`, and A starts returning 20% off.

**Question:** what failed?

**Hint:** dependency injection made the dependency explicit without isolating state. Capture an immutable `PricingPolicy` snapshot per scope, test mutating input objects post-constructor, and check A → B → A. Define when new policies take effect for new requests.

### Scenario C — Shared Audit Where API Returns "Recent" Items

`getRecentQuotes()` reads 50 records from a shared array with no tenant filter. Tenant A's consumer sees B's `orderId`.

**Question:** how should this be addressed and verified?

**Hint:** this is a data-isolation and authorization risk. Design storage/queries scoped by authenticated tenant, enforce authorization, and write integration tests with two tenants and non-sensitive canary data. Returning a copy of the array is insufficient because the copy still **contains B's data**.

### Scenario D — Removing Globals Turns a Sync API Async

Previously `quote(request): number` read rates from globals; after refactoring, a developer changed it to `async quote(request): Promise<number>` to load per-request rates from the DB.

**Question:** what risk did this introduce?

**Hint:** this changes the public contract, beyond cleaning up globals. Consider fetching policy snapshots at the composition root before calling sync core logic, or versioning/migrating callers systematically. Write contract tests for old and new APIs and verify error handling.

### Scenario E — Tests Pass Alone Yet Fail Randomly Together

One test mutates `process.env.DISCOUNT_RATE`; another assumes the default. Both share a cached module in the same test worker.

**Question:** how do you fix the root cause?

**Hint:** core logic should not read environment vars implicitly on every calculation. Parse and validate config at setup/composition root and inject policy; tests manipulate private dependencies only. When testing env-reading code directly, restore values in cleanup, manage module caches, and avoid running process-mutating tests in parallel.

### Scenario F — Tenant-Keyed Cache Still Returns Stale Rates

Cache keys include `tenantId` yet omit `policyVersion`. Tenant A updates its rate, and the API continues returning quotes under the old rate.

**Question:** why did adding `tenantId` fail to isolate completely?

**Hint:** tenant separation solved **one isolation dimension**, not **freshness and versioning**. Identify all inputs determining outputs, add version/invalidation, and test A-v1 → A-v2. Never add keys without expiration/invalidation policies.

### Scenario G — Sharing a Connection Pool

A team wants a fresh database pool per request to "avoid Global Data." Meanwhile, the existing pool manages per-request transactions and guarantees cleanup.

**Question:** should they duplicate pools?

**Hint:** keep the controlled shared resource if tests prove transaction scope, tenant permissions, and session resets work properly. Duplicating pools drives up connections, cost, and operational failures. Identify **which mutable state needs isolating** instead of isolating every resource.

## 17. Pre-Acceptance Checklist for Global Data Refactoring

- [ ] Identified **all shared state sources** tied to the use case: modules, singletons, caches, environment, callback contexts, or resources.
- [ ] Recorded who **reads, writes, holds references**, and the state's lifetime.
- [ ] Stated required isolation boundaries: process, tenant, request, transaction, instance, or call.
- [ ] Distinguished **intentionally shared** data from data needing isolated protection.
- [ ] Verified policy/config **snapshots are taken at the right time** and versioned.
- [ ] Tested **A → B → A**, **B → A → B**, interleaving, and error paths.
- [ ] Verified mutating input policy objects or returned results cannot corrupt out-of-contract state.
- [ ] Inspected **outputs, exceptions, audits, I/O, ordering, and side effects**, not just computed totals.
- [ ] Tested tenant permissions, cache keys, and queries at integration level when handling multi-tenant data.
- [ ] Verified public API compatibility or documented migration plans for signature or sync-async changes.
- [ ] Avoided moving mutable globals into shared injected singletons or adding unnecessary expensive clones.
- [ ] Evaluated CPU, memory, latency, connection counts, and realistic tests before finalizing scopes.
- [ ] Cross-checked bug history, test-order dependence, and post-refactoring ripple edits.

### Key Takeaways

**Data isolation** controls who can read, mutate, and retain each piece of state; **behavior isolation** ensures caller A's outputs, errors, and side effects never depend unexpectedly on caller B. With Global Data, never stop at deleting a global variable name: identify **sources of truth, lifetimes, ownership, versions, and contracts**. Verify with interleaved multi-caller tests, mutation tests, error paths, integration tests, and contract tests. Keep shared data/resources when governed by clear controls; eliminate mutable sharing when it breeds subtle bugs and high maintenance cost.

# Verifying Dependency Boundaries After Removing an Intermediary Layer

**Middle Man** (redundant intermediary) is a code smell that appears when an object spends most of its work **forwarding calls** to another object without owning a clear responsibility. Readers must traverse extra constructors, interfaces, files, or dependency injection (DI) registrations just to find where rules are actually handled. When the API changes, the intermediary class may have to change along with it even though it makes no decisions itself.

However, **removing a call layer does not automatically mean the design improved**. A small layer may isolate an external SDK, convert data units, keep a legacy API working, enforce access permissions, provide transactions, or control retries. Deleting it and letting business logic call infrastructure directly can save one file while **losing a far more important dependency boundary**.

In the **Middle Man** chapter of the Code Smell module, this lesson focuses on the step often skipped after Inline Class/Remove Middle Man: **verifying who depends on whom, which contracts remain protected, and whether removing the intermediary layer alters behavior**. Evaluation must rely on context, tests, dependencies, and maintenance cost; do not apply a rule of thumb like “see a forwarding method, delete it.”

After the lesson, you can:

- Distinguish a **useless forwarding-only class** from an adapter, port, facade, decorator, or proxy holding real responsibility.
- Redraw the **compile-time dependency graph** and **runtime call path** before and after removing a layer.
- Remove a relay while keeping application code dependent on **an appropriate abstract contract**, without accidentally coupling to a concrete SDK.
- Verify behavior with characterization tests, wiring/DI tests, and architectural boundary checks.
- Identify cases requiring retention or transfer of security, compatibility, telemetry, and error-handling responsibilities before deletion.

## 1. What Is a Redundant Intermediary and Why Is One Forwarding Call Insufficient to Conclude?

Consider a minimal example:

```ts
interface RatePolicy {
  feeVnd(subtotalVnd: number): number;
}

class RateRelay implements RatePolicy {
  constructor(private readonly target: RatePolicy) {}

  feeVnd(subtotalVnd: number): number {
    return this.target.feeVnd(subtotalVnd);
  }
}
```

`RateRelay` merely receives a call and passes the exact parameters, result, and errors to `target`. If it is an internal class with no callers needing a separate contract, no cross-cutting concerns, and is not used to swap implementations, it is a **Middle Man candidate**.

Yet a similar method body can hold real value in another context:

| Small component | Why it may be kept | What must be verified |
| --- | --- | --- |
| **Compatibility facade** | Keeps legacy API signatures working for external clients | Who uses it, support window, versioning, and deprecation |
| **Adapter/anti-corruption layer** | Translates domain model to SDK/legacy model | Mapping rules, units, errors, security, dependency scope |
| **Proxy** | May apply caching, lazy loading, permissions, transactions, or retries | Where that mechanism runs and whether it is genuinely needed |
| **Decorator** | Adds metrics, auditing, tracing, or policies around calls | Side effects, ordering, and observability requirements |
| **Port interface** | Defines a stable contract for the core | Who owns the interface; can implementations be swapped |
| **Pure internal forwarder** | May simply be a design vestige | Are compatibility duties over, with no remaining behavior or dedicated config |

**Do not conflate interfaces and forwarding classes.** An interface only declares a contract; it does not add a runtime call hop by itself. A class implementing an interface may be a redundant intermediary, yet deleting that class **does not require deleting the interface**. In many architectures, keeping the port and removing the relay is the lowest-risk option.

## 2. Two Types of Boundaries to Verify

To evaluate the impact of removing an intermediary class, look at **two different diagrams**.

**Runtime call path:** how many objects the call passes through, who runs checks, who produces side effects, and where errors travel.

**Source dependency graph:** which module imports or knows types from which module; whether the application layer depends on domain ports or SDKs, and whether core modules accidentally import adapters/infrastructure.

Example:

```text
Before — runtime call path:
CheckoutQuoteService
    -> ShippingFeeRelay
        -> DomesticShippingFeePolicy

After — runtime call path:
CheckoutQuoteService
    -> DomesticShippingFeePolicy

Yet desired source dependency graph both before and after:
CheckoutQuoteService ---> ShippingFeePolicy <--- DomesticShippingFeePolicy
          (uses port)                    (implements port)

The composition root (bootstrap) knows concrete implementations to wire them.
```

Therefore, a direct runtime call from `CheckoutQuoteService` to an instance of `DomesticShippingFeePolicy` **does not necessarily** mean the service's source code imports or instantiates that class itself. It can continue accepting a dependency typed as `ShippingFeePolicy`, while bootstrap decides the concrete instance. This is the key to **preserving boundaries when removing a middle man**.

### Which Boundary Is Being Protected?

Before deleting, answer:

1. **Contract:** does the intermediary preserve a public interface, JSON format, errors, or a stable calling convention?
2. **Translation:** does it map DTOs, currencies, timestamps, locales, region codes, or provider versions?
3. **Control:** does it add authorization, transactions, idempotency, timeouts, retries, auditing, or rate limiting?
4. **Dependency direction:** if removed, will domain/application code import SDKs, persistence, or external modules directly?
5. **Lifecycle:** does it manage per-request scope, caching, connections, lazy initialization, or stateful objects?
6. **Substitutability:** are any mocks/fakes, second implementations, plugin contracts, or DI tokens still in use?

A deletion safe in one system can be dangerous in another even though both methods contain only a single `return target.call(...)` line.

## 3. Example Contract: Checkout Quote and Shipping Fee Policy

Consider checkout in a retail application. A service needs to produce a quote containing goods subtotal, shipping fee, and payable total. The system uses a pure fee policy without external carrier integration yet.

Rules **specific to this example**:

1. `subtotalVnd` is a non-negative JavaScript safe integer, in **VND**.
2. Delivery zone is `"local"` or `"remote"`. Other strings are rejected at the input boundary.
3. `local` costs 20,000 VND, waived when `subtotalVnd >= 300_000`.
4. `remote` has a flat fee of 50,000 VND, with no free-shipping waiver in the example.
5. Total `payableVnd = subtotalVnd + shippingVnd` must be a safe integer; overflow is rejected.
6. If the fee policy returns something other than a non-negative safe integer, checkout rejects instead of producing an invalid quote.
7. The refactoring **only** removes the pure internal forwarding class. Outcomes, validation order, errors, policy selection, and checkout return values must not change.

This is not complete shipping pricing: it omits weight, taxes, promotions, routing, delivery windows, payments, and dynamic rate updates. Keeping the scope small lets us separate **changing dependency structure** from **changing business policy**.

Type declarations and checks:

```ts
type DeliveryZone = "local" | "remote";

type QuoteInput = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  shippingVnd: number;
  payableVnd: number;
}>;

interface ShippingFeePolicy {
  feeVnd(input: QuoteInput): number;
}

function validateQuoteInput(input: QuoteInput): void {
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (input.zone !== "local" && input.zone !== "remote") {
    throw new Error("UNSUPPORTED_ZONE");
  }
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (typeof raw !== "object" || raw === null) {
    throw new Error("INVALID_REQUEST");
  }
  const record = raw as Record<string, unknown>;
  if (
    typeof record.subtotalVnd !== "number" ||
    !Number.isSafeInteger(record.subtotalVnd) ||
    record.subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (record.zone !== "local" && record.zone !== "remote") {
    throw new Error("UNSUPPORTED_ZONE");
  }
  return Object.freeze({
    subtotalVnd: record.subtotalVnd,
    zone: record.zone,
  });
}
```

`QuoteInput` is the post-parse internal type. `parseQuoteInput` guards data arriving from HTTP/JSON, while `validateQuoteInput` enforces preconditions if an internal caller passes untrusted types or casts. TypeScript does not protect runtime execution if `as QuoteInput` is used with invalid data.

## 4. Before Refactoring: A Relay Adding No Contract

The fee policy holds the real rules:

```ts
class DomesticShippingFeePolicy implements ShippingFeePolicy {
  feeVnd(input: QuoteInput): number {
    validateQuoteInput(input);

    if (input.zone === "local") {
      return input.subtotalVnd >= 300_000 ? 0 : 20_000;
    }
    return 50_000; // "remote" already validated.
  }
}
```

Checkout receives **the `ShippingFeePolicy` port**, without knowing any concrete policy itself. It validates the result and guards addition:

```ts
class CheckoutQuoteService {
  constructor(
    private readonly shippingPolicy: ShippingFeePolicy
  ) {}

  quote(input: QuoteInput): CheckoutQuote {
    validateQuoteInput(input);

    const shippingVnd = this.shippingPolicy.feeVnd(input);
    if (!Number.isSafeInteger(shippingVnd) || shippingVnd < 0) {
      throw new Error("INVALID_SHIPPING_FEE");
    }

    const payableVnd = input.subtotalVnd + shippingVnd;
    if (!Number.isSafeInteger(payableVnd)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    return Object.freeze({
      subtotalVnd: input.subtotalVnd,
      zone: input.zone,
      shippingVnd,
      payableVnd,
    });
  }
}
```

At bootstrap, an intermediary class already existed:

```ts
class ShippingFeeRelay implements ShippingFeePolicy {
  constructor(
    private readonly delegate: ShippingFeePolicy
  ) {}

  feeVnd(input: QuoteInput): number {
    return this.delegate.feeVnd(input);
  }
}

function buildCheckoutQuoteBefore(): CheckoutQuoteService {
  const policy: ShippingFeePolicy = new DomesticShippingFeePolicy();
  const relay: ShippingFeePolicy = new ShippingFeeRelay(policy);
  return new CheckoutQuoteService(relay);
}

const before = buildCheckoutQuoteBefore();
console.log(before.quote({ subtotalVnd: 100_000, zone: "local" }));
// {
//   subtotalVnd: 100000,
//   zone: "local",
//   shippingVnd: 20000,
//   payableVnd: 120000
// }
```

**Assessment under verified assumptions:** `ShippingFeeRelay` does not validate, transform, log, record metrics, cache, authorize, translate errors, or uphold a distinct public API. It merely passes the exact same arguments and returns the exact same result. It owns no policy or resource lifecycle. Within the example's scope, it can be identified as a **redundant Middle Man**.

Before applying that conclusion to a real system, inspect instantiation code, DI configs, public exports, annotations/decorators, reflection, and external consumers. A class that looks like pure forwarding in TypeScript may be used by a framework as a token, interceptor, scope, or stable protocol. The lesson assumes the relay is **purely internal** to focus on boundary verification.

### Analyzing Dependency Edges Before Editing

| Component | Knows which types? | Holds what responsibility? |
| --- | --- | --- |
| `CheckoutQuoteService` | `ShippingFeePolicy` | Orchestrates quote calculation, checks total |
| `ShippingFeeRelay` | `ShippingFeePolicy` | Only forwards calls, no independent duty |
| `DomesticShippingFeePolicy` | `QuoteInput`, `ShippingFeePolicy` | Selects fee rate based on zone and threshold |
| Bootstrap/composition root | Policy, relay, and checkout service | Selects and instantiates concrete objects |
| HTTP/parser boundary | `parseQuoteInput`, untrusted data | Converts JSON into validated input |

In this model, **the abstraction worth keeping is `ShippingFeePolicy`**, because it expresses a contract checkout relies on and allows fakes in tests. `ShippingFeeRelay` is merely another object implementing the same contract without adding responsibility.

## 5. After Refactoring: Remove the Relay Without Coupling Application to Implementation

The minimal change is **editing only the composition root** to pass the implementation directly through the `ShippingFeePolicy` port:

```ts
function buildCheckoutQuoteAfter(): CheckoutQuoteService {
  const policy: ShippingFeePolicy = new DomesticShippingFeePolicy();
  return new CheckoutQuoteService(policy);
}

const after = buildCheckoutQuoteAfter();
console.log(after.quote({ subtotalVnd: 100_000, zone: "local" }));
// {
//   subtotalVnd: 100000,
//   zone: "local",
//   shippingVnd: 20000,
//   payableVnd: 120000
// }
```

In production code, once all callers and registrations are updated, delete **the `ShippingFeeRelay` definition**, its constructor, and bindings dedicated to it. In this lesson we keep `buildCheckoutQuoteBefore` so learners can compare and run characterization tests; that is **not** a recommendation to maintain both flows indefinitely in production.

Notably, `CheckoutQuoteService` did not need edits to its `quote` body or constructor signature. It still takes `ShippingFeePolicy`. Removing the middle man drops **one runtime/wiring hop** without forcing core to know `DomesticShippingFeePolicy`.

**Do not do this if you want to preserve boundaries:**

```ts
// Counterexample: pushes implementation selection into the application service.
class HardwiredCheckoutQuoteService {
  private readonly policy = new DomesticShippingFeePolicy();

  quote(input: QuoteInput): number {
    return this.policy.feeVnd(input);
  }
}
```

In a tiny example, this code may still return the right fee. Yet now the service **instantiates the implementation itself**, making it hard to swap with a fake or another policy via dependency injection. It also returns only a fee number instead of `CheckoutQuote`, which **changes the output contract**—not an equivalent refactoring. More importantly, if the implementation were an adapter to an external SDK, hardwiring like this could break the boundary between application and infrastructure.

### Before/After Two Graphs

```mermaid
flowchart TB
  subgraph Before["Before: runtime call path"]
    B1["CheckoutQuoteService"] --> B2["ShippingFeeRelay"]
    B2 --> B3["DomesticShippingFeePolicy"]
  end
  subgraph After["After: runtime call path"]
    A1["CheckoutQuoteService"] --> A3["DomesticShippingFeePolicy"]
  end
  subgraph Compile["Desired source dependencies (both before and after)"]
    C1["CheckoutQuoteService"] --> C2["ShippingFeePolicy (core port)"]
    C3["DomesticShippingFeePolicy"] --> C2
    C4["Composition root"] --> C1
    C4 --> C3
  end
```

Arrows in the runtime groups depict **objects receiving calls**; arrows in the source-dependency group depict **types/modules known at development/compile time**. Confusing these two diagrams easily leads refactorers to claim “the service calls the policy directly so it must import the policy class”—which is **unnecessary** when using ports and DI.

### Comparing One Change

| Criterion | Before | After |
| --- | --- | --- |
| Execution path | Checkout → Relay → Policy | Checkout → Policy |
| Type service depends on | `ShippingFeePolicy` | **Still** `ShippingFeePolicy` |
| Who picks implementation? | Bootstrap | **Still** bootstrap |
| Fee policy | `DomesticShippingFeePolicy` | Unchanged |
| Validation and total checks | `CheckoutQuoteService` | Unchanged |
| Relay registration | Yes | Removable |
| Testability with fake policy | Yes | Still yes |
| Files edited when renaming port method | Service, relay, policy | Service, policy |

Reducing layer count is a benefit, yet the bigger benefit is **eliminating an extra place requiring API synchronization**, while the dependency port remains a meaningful contract.

## 6. Once a Layer Is Removed, How Do You Verify Specific Dependencies?

**Looking only at a diff of deleted lines is not enough.** After removing an intermediary class, separate checks across four levels:

### 6.1. Import Graph: Who Is Permitted to Know Which Module?

Example role-based folder layout (illustrative, not mandatory for every project):

```text
src/
  core/
    quote/QuoteInput.ts
    ports/ShippingFeePolicy.ts
    shipping/DomesticShippingFeePolicy.ts
  application/
    CheckoutQuoteService.ts
  adapters/
    carrier/CarrierRateAdapter.ts
  bootstrap/
    buildCheckoutQuote.ts
```

Example rules:

- `application/CheckoutQuoteService.ts` may import **ports** and domain types in `core`, not carrier SDKs or adapter files.
- `core` must not import `bootstrap` or `adapters`.
- `adapters` may depend on core ports and vendor APIs to fulfill contracts.
- `bootstrap` is **intentionally permitted to know** application, core policies, and concrete implementations to wire them.

Deleting the relay yet letting the service start doing `import { VendorCarrierClient } from "...";` is a sign of **shortening the execution path by reversing dependencies wrongly**, even if fee tests still pass.

### 6.2. Wiring/DI: Which Instance Is Actually Injected?

In a real DI container, a relay class may be registered under multiple names:

```text
Before (conceptual):
ShippingFeePolicy token
    -> ShippingFeeRelay
        -> DomesticShippingFeePolicy

After (conceptual):
ShippingFeePolicy token
    -> DomesticShippingFeePolicy
```

Check every registration across environments, request scopes, feature flags, tenant overrides, and test setups. Never leave a token pointing to a deleted class or let the container resolve the wrong implementation. With the example's manual wiring, `buildCheckoutQuoteAfter` is the wiring to verify.

### 6.3. Behavior at the Boundary

Compare identical inputs and identical implementations before/after: values, errors, call counts, side effects, output formats, and validation order. In the example, the relay forwards synchronously, so both results and errors from the policy must pass through unaltered.

### 6.4. Substitutability

Create a fake policy or second policy through **the same port**. If `CheckoutQuoteService` still works when injected with a fake, the contract boundary has not been hardwired to a concrete class. This is useful runtime evidence, yet **does not replace import-graph checks**, since a service might still import an unnecessary SDK undetected by fake tests.

## 7. Characterization Tests: Before and After Produce Identical Outcomes

A proper test suite must verify **the checkout contract**, not just confirm the relay disappeared from a diagram. The Vitest tests below use the declarations from earlier sections and run identical scenarios on both wiring variants:

```ts
import { describe, expect, it } from "vitest";

type QuoteVariant = Readonly<{
  name: string;
  create(policy?: ShippingFeePolicy): CheckoutQuoteService;
}>;

const variants: QuoteVariant[] = [
  {
    name: "before: policy via relay",
    create(policy = new DomesticShippingFeePolicy()) {
      return new CheckoutQuoteService(new ShippingFeeRelay(policy));
    },
  },
  {
    name: "after: policy injected directly",
    create(policy = new DomesticShippingFeePolicy()) {
      return new CheckoutQuoteService(policy);
    },
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("keeps local fee below threshold", () => {
      expect(
        variant.create().quote({ subtotalVnd: 100_000, zone: "local" })
      ).toEqual({
        subtotalVnd: 100_000,
        zone: "local",
        shippingVnd: 20_000,
        payableVnd: 120_000,
      });
    });

    it("waives fee at exact 300000 threshold", () => {
      expect(
        variant.create().quote({ subtotalVnd: 299_999, zone: "local" })
          .shippingVnd
      ).toBe(20_000);
      expect(
        variant.create().quote({ subtotalVnd: 300_000, zone: "local" })
      ).toMatchObject({ shippingVnd: 0, payableVnd: 300_000 });
    });

    it("remote zone is not waived on large orders", () => {
      expect(
        variant.create().quote({ subtotalVnd: 500_000, zone: "remote" })
      ).toMatchObject({
        shippingVnd: 50_000,
        payableVnd: 550_000,
      });
    });

    it("can still quote when subtotal is 0", () => {
      expect(
        variant.create().quote({ subtotalVnd: 0, zone: "local" })
      ).toMatchObject({ shippingVnd: 20_000, payableVnd: 20_000 });
    });

    it("rejects invalid subtotal before fee calculation", () => {
      for (const subtotalVnd of [-1, 1.5, NaN, Infinity]) {
        expect(() =>
          variant.create().quote({ subtotalVnd, zone: "local" })
        ).toThrow("INVALID_SUBTOTAL");
      }
    });

    it("rejects unsupported zone", () => {
      expect(() =>
        variant.create().quote({
          subtotalVnd: 100_000,
          zone: "island" as DeliveryZone,
        })
      ).toThrow("UNSUPPORTED_ZONE");
    });

    it("rejects total exceeding safe integer", () => {
      expect(() =>
        variant.create().quote({
          subtotalVnd: Number.MAX_SAFE_INTEGER,
          zone: "remote",
        })
      ).toThrow("AMOUNT_OVERFLOW");
    });
  });
}
```

These cases verify values **against the contract**, not merely `expect(before).toEqual(after)`. If both implementations share the wrong fee or threshold, direct before/after comparison is insufficient. Explicit expected values help distinguish **preserving current behavior** from **correct behavior per rules**.

In this lesson, there is no I/O or global state: quoting is a synchronous calculation. In a real system, tests also need to check timeouts, events, transactions, and contracts at points the intermediary layer previously might have handled.

## 8. Boundary Tests: Can an Alternative Policy Still Be Injected?

The test suite in section 7 uses the same real fee implementation. To verify **port substitutability**, use a fake `ShippingFeePolicy` that records calls and controls return values. This is one way to detect if checkout was hardwired to `DomesticShippingFeePolicy` while removing the relay.

```ts
import { describe, expect, it } from "vitest";

describe("ShippingFeePolicy boundary before and after", () => {
  const input: QuoteInput = {
    subtotalVnd: 100_000,
    zone: "remote",
  };

  for (const variant of variants) {
    it(variant.name + ": calls policy exactly once", () => {
      const seen: QuoteInput[] = [];
      const fake: ShippingFeePolicy = {
        feeVnd(actual) {
          seen.push(actual);
          return 7_000;
        },
      };

      const quote = variant.create(fake).quote(input);
      expect(seen).toHaveLength(1);
      expect(seen[0]).toBe(input);
      expect(quote).toEqual({
        subtotalVnd: 100_000,
        zone: "remote",
        shippingVnd: 7_000,
        payableVnd: 107_000,
      });
    });

    it(variant.name + ": preserves policy error intact", () => {
      const original = new Error("POLICY_UNAVAILABLE");
      const failing: ShippingFeePolicy = {
        feeVnd() {
          throw original;
        },
      };
      let caught: unknown;
      try {
        variant.create(failing).quote(input);
      } catch (error) {
        caught = error;
      }
      expect(caught).toBe(original);
    });

    it(variant.name + ": rejects invalid fee returned by policy", () => {
      for (const invalid of [-1, 0.5, NaN, Infinity]) {
        const fake: ShippingFeePolicy = {
          feeVnd: () => invalid,
        };
        expect(() => variant.create(fake).quote(input))
          .toThrow("INVALID_SHIPPING_FEE");
      }
    });

    it(variant.name + ": does not call policy when input is invalid", () => {
      let calls = 0;
      const fake: ShippingFeePolicy = {
        feeVnd() {
          calls += 1;
          return 0;
        },
      };
      expect(() =>
        variant.create(fake).quote({
          subtotalVnd: -1,
          zone: "remote",
        })
      ).toThrow("INVALID_SUBTOTAL");
      expect(calls).toBe(0);
    });
  }
});

describe("parse input at boundary", () => {
  it("accepts valid input", () => {
    expect(parseQuoteInput({
      subtotalVnd: 300_000,
      zone: "local",
    })).toEqual({
      subtotalVnd: 300_000,
      zone: "local",
    });
  });

  it("rejects invalid shapes and values", () => {
    expect(() => parseQuoteInput(null)).toThrow("INVALID_REQUEST");
    expect(() => parseQuoteInput("not-an-object"))
      .toThrow("INVALID_REQUEST");
    expect(() => parseQuoteInput({
      subtotalVnd: "100000",
      zone: "local",
    })).toThrow("INVALID_SUBTOTAL");
    expect(() => parseQuoteInput({
      subtotalVnd: 100_000,
      zone: "island",
    })).toThrow("UNSUPPORTED_ZONE");
  });
});
```

In this snippet, `variants` is the array declared in section 7. You can put both `describe` blocks in the same test file, or import the definitions and helpers from the appropriate module. The test cases **do not run automatically inside this document**; they are examples of checks to implement in a project.

**Why do fake tests matter?**

- A fake receiving calls proves the service can use a different implementation via `ShippingFeePolicy`.
- `seen[0] === input` verifies the relay did not allocate or mutate a new input in this simple contract.
- Policy errors pass through intact (**exact same Error object**), neither translated nor swallowed.
- Checkout rejects invalid outputs and skips calling the policy on invalid inputs; validation ownership stays in the right place.

Yet these tests **cannot prove source-code dependency direction on their own**. A module can still import an SDK even if tests pass fakes. Therefore, a separate import-graph check is required.

### Test Real Wiring, Not Just Direct Constructors

If production uses a DI container, write an integration test building **a container with production-like configuration**, resolving `CheckoutQuoteService`, calling `quote` with a representative input, and verifying the result. Confirm every relevant module/tenant/environment updated bindings from `ShippingFeeRelay` to `DomesticShippingFeePolicy`.

In the example without a DI framework, a simple wiring check is:

```ts
import { expect, it } from "vitest";

it("new bootstrap supplies the expected policy", () => {
  expect(buildCheckoutQuoteAfter().quote({
    subtotalVnd: 300_000,
    zone: "local",
  })).toEqual({
    subtotalVnd: 300_000,
    zone: "local",
    shippingVnd: 0,
    payableVnd: 300_000,
  });
});
```

It confirms the new bootstrap path works, though it does not prove every other DI registration was cleaned up. When string tokens, decorators, reflection, or dynamic imports exist, check those references with the actual project tools/framework.

## 9. Architectural Enforcement: Do Not Verify Only Runtime Outputs

A codebase can **return the right amount** yet have its dependency design shift from good to bad. Example:

```text
Intended dependency:
application/CheckoutQuoteService
          -> core/ports/ShippingFeePolicy

Unintended dependency:
application/CheckoutQuoteService
          -> adapters/carrier/VendorSdkClient
          -> provider format
```

To prevent that, have architectural rules verifiable automatically using the project's tooling:

- **core** modules do not import **adapters**, **bootstrap**, or vendor packages.
- **application** modules do not import concrete SDKs/vendors/adapters when a port protects the boundary.
- **adapters** implement core ports and are allowed to import required SDKs.
- **bootstrap** is allowed to know implementations for wiring, without containing fee calculation rules.

A condensed example of `no-restricted-imports` using ESLint flat config:

```js
// Partial illustrative eslint.config.js.
// Alias/path names must be adjusted to match actual project layout.
export default [
  {
    files: ["src/core/**/*.ts", "src/application/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "@vendor/**",
              "@app/adapters/**",
              "@app/bootstrap/**",
            ],
            message: "Core/application must use ports, not import adapters/SDKs.",
          },
        ],
      }],
    },
  },
];
```

**This is an illustrative configuration snippet, not a complete rule set copyable into every repo.** It catches only imports matching the listed patterns; relative imports (`../../adapters/...`), other aliases, `require`/dynamic imports, string-named DI configs, or hidden runtime dependencies must be guarded by additional rules or appropriate dependency-graph analysis tools. Do not report “architecture verified” just from running a rule that fails to cover real import paths.

### Verifying Along Two Axes

| Verification type | Which question does it answer? | What might it miss? |
| --- | --- | --- |
| **Outcome tests** | Do quotes before/after preserve fees, totals, errors? | Import directions and DI in other environments |
| **Port/fake tests** | Can checkout swap implementations and propagate errors? | Which adapter is wired in production |
| **DI/integration tests** | Which implementation does bootstrap/container choose? | Unused imports violating architecture |
| **Static import/dependency rules** | Does source code create forbidden dependency edges? | Runtime behavior, dynamic config, business bugs |
| **Adapter contract tests** | Does the adapter still translate and map errors per contract? | Full production lifecycles or rare network failures |
| **Post-deploy observation** | Did traffic, errors, or response times shift noticeably? | Paths not exercised during the observation window |

A trustworthy refactoring **combines** behavioral and architectural verification. No single metric proves an intermediary class is definitely valueless.

## 10. Important Counterexample: Small Adapter That Should Not Be Deleted

Suppose the system adds a **real-time** quoting flow from a carrier SDK. This is a different use case from the synchronous `DomesticShippingFeePolicy` above; it receives data over the network and must translate vendor contracts into domain data.

We define a dedicated port for the async flow:

```ts
interface CarrierRatePort {
  quoteShippingVnd(input: QuoteInput): Promise<number>;
}

interface CarrierSdk {
  requestRate(payload: {
    service_zone: "CITY" | "RURAL";
    goods_total_vnd: number;
  }): Promise<unknown>;
}

class CarrierRateAdapter implements CarrierRatePort {
  constructor(private readonly sdk: CarrierSdk) {}

  async quoteShippingVnd(input: QuoteInput): Promise<number> {
    validateQuoteInput(input);

    const payload = {
      service_zone:
        input.zone === "local" ? "CITY" as const : "RURAL" as const,
      goods_total_vnd: input.subtotalVnd,
    };

    let response: unknown;
    try {
      response = await this.sdk.requestRate(payload);
    } catch {
      throw new Error("CARRIER_UNAVAILABLE");
    }

    if (response === null || typeof response !== "object") {
      throw new Error("INVALID_CARRIER_RATE");
    }
    const record = response as Record<string, unknown>;
    const fee = record.fee_vnd;
    if (
      record.currency !== "VND" ||
      typeof fee !== "number" ||
      !Number.isSafeInteger(fee) ||
      fee < 0
    ) {
      throw new Error("INVALID_CARRIER_RATE");
    }
    return fee;
  }
}
```

Even though `CarrierRateAdapter` has one main public method, it handles **multiple concrete boundary responsibilities**:

1. Translates internal `DeliveryZone` to vendor `service_zone`.
2. Translates field `subtotalVnd` to `goods_total_vnd` and returns fees in VND.
3. Does not blindly trust SDK runtime responses; verifies currency, type, and safe integer.
4. Maps network or provider failures to the integration error `CARRIER_UNAVAILABLE` at the boundary.
5. Prevents inner services from depending directly on vendor payloads and response shapes.

**Do not delete this adapter just because it sits between a service and an SDK.** If removed, application code would have to know `service_zone`, `goods_total_vnd`, `fee_vnd`, and `currency` validation rules. When the vendor changes its SDK, many callers might need edits. Keeping the adapter costs one class while **reducing vendor coupling**.

The contract of `CarrierRatePort` is `Promise<number>`, so it **cannot directly drop into** the synchronous `ShippingFeePolicy` while keeping the same signature. If a real product moves to asynchronous pricing, the application service and tests must update under a separate design change. This is an example of **keeping a boundary**, not a proposal to use a network adapter inside the pure refactoring of section 5.

### An Adapter Can Be Just One Line and Still Hold Value

Even if an adapter currently only does `return sdk.quote(input)` with no transformations yet, it **can** be an intentional contract boundary (for example, core cannot import vendor types, tests need fake adapters, and a provider switch is planned). Conversely, if it protects no contract, isolates no dependencies, and no consumer needs it, it may be a redundant intermediary. **Method length is not a yardstick.**

### Test Adapter Contracts Instead of Class Counts

For a real adapter, test **mapping to the SDK** and **errors mapped back to the internal contract**. Illustrative Vitest cases:

```ts
import { describe, expect, it } from "vitest";

describe("CarrierRateAdapter: protects vendor boundary", () => {
  it("maps zone, parameters, and result to VND contract", async () => {
    const requests: unknown[] = [];
    const sdk: CarrierSdk = {
      async requestRate(payload) {
        requests.push(payload);
        return { currency: "VND", fee_vnd: 36_000 };
      },
    };

    const adapter = new CarrierRateAdapter(sdk);
    await expect(adapter.quoteShippingVnd({
      subtotalVnd: 100_000,
      zone: "local",
    })).resolves.toBe(36_000);

    expect(requests).toEqual([{
      service_zone: "CITY",
      goods_total_vnd: 100_000,
    }]);
  });

  it("rejects other currencies", async () => {
    const sdk: CarrierSdk = {
      async requestRate() {
        return { currency: "USD", fee_vnd: 36_000 };
      },
    };
    await expect(
      new CarrierRateAdapter(sdk).quoteShippingVnd({
        subtotalVnd: 100_000,
        zone: "remote",
      })
    ).rejects.toThrow("INVALID_CARRIER_RATE");
  });

  it("rejects response missing fee or negative fee", async () => {
    const badResponses: unknown[] = [
      null,
      { currency: "VND" },
      { currency: "VND", fee_vnd: -1 },
      { currency: "VND", fee_vnd: 12.5 },
    ];
    for (const response of badResponses) {
      const sdk: CarrierSdk = {
        async requestRate() { return response; },
      };
      await expect(
        new CarrierRateAdapter(sdk).quoteShippingVnd({
          subtotalVnd: 100_000,
          zone: "remote",
        })
      ).rejects.toThrow("INVALID_CARRIER_RATE");
    }
  });

  it("translates connection errors into meaningful integration error", async () => {
    const sdk: CarrierSdk = {
      async requestRate() {
        throw new Error("vendor connection failed");
      },
    };
    await expect(
      new CarrierRateAdapter(sdk).quoteShippingVnd({
        subtotalVnd: 100_000,
        zone: "remote",
      })
    ).rejects.toThrow("CARRIER_UNAVAILABLE");
  });
});
```

If you delete `CarrierRateAdapter` and move `sdk.requestRate` into application code, these tests **should not simply be deleted alongside it**. First determine **who will own** zone conversion, currency units, response validation, and error policies. Without a clear protective owner, deleting drops responsibilities.

In a real system, sandbox/vendor integration tests or contract tests against a fake server may be necessary since external SDKs and responses can drift. Fake tests here only prove adapter conversion logic under assumed conditions.

## 11. Boundaries That Can Vanish When Deleting an Intermediary Class

### 11.1. Authorization Boundaries

A small facade may check permissions before invoking business logic:

```ts
type QuoteAuthorization = Readonly<{
  ensureCanQuote(actorId: string): void;
}>;

class AuthorizedQuoteBoundary {
  constructor(
    private readonly quoteService: CheckoutQuoteService,
    private readonly authorization: QuoteAuthorization
  ) {}

  quoteFor(actorId: string, input: QuoteInput): CheckoutQuote {
    this.authorization.ensureCanQuote(actorId);
    return this.quoteService.quote(input);
  }
}
```

`AuthorizedQuoteBoundary` has only one method, yet it **does not** merely forward: it enforces permission before calculating. Deleting it without transferring access-control responsibility to an appropriate API/application boundary lets callers invoke `CheckoutQuoteService.quote` directly and bypass checks.

Which boundary owns permission checks depends on architecture and threat model. In the example, pure quote calculation holds no sensitive info; in a real product, a tenant- or customer-specific price table may need authorization. **Test denied paths too**, not just permitted calls.

### 11.2. API Compatibility Boundaries

A wrapper can preserve an old signature even after new calculation logic changed:

```ts
class LegacyQuoteV1Api {
  constructor(
    private readonly service: CheckoutQuoteService
  ) {}

  // V1 contract returns only the fee, not the entire CheckoutQuote.
  getShippingFeeV1(input: QuoteInput): number {
    return this.service.quote(input).shippingVnd;
  }
}
```

This class may be small yet **owns the v1 contract**. For legacy clients calling `getShippingFeeV1`, deleting the class or changing the return value from `number` to `CheckoutQuote` is an **API change**, not a safe Inline Class. Confirm support duration, consumer count, deprecation/migration plan, and contract tests.

Do not equate the purely internal `ShippingFeeRelay` with `LegacyQuoteV1Api` preserving a public output format. Both have one main method, yet **their reasons for existing differ**.

### 11.3. Transaction and Consistency Boundaries

A wrapper may carry a framework transaction annotation/decorator, or open a transaction when calling a repository. The method body looks like a single forwarding line, yet transaction lifecycle is driven by **metadata/runtime**. Deleting the wrapper can change commit boundaries, isolation levels, event emission ordering, or rollbacks.

When databases are involved, inspect annotations, interceptors, container config, and transaction integration tests. In particular, never assume deleting a class preserves side-effect ordering just because the returned calculation matches.

### 11.4. Audit, Metrics, and Tracing Boundaries

A decorator may record audit logs, correlation IDs, or latency metrics. Deleting it without transferring responsibility leaves business results right while the system loses traces needed for monitoring and incident debugging.

On the other hand, do not keep an empty `MetricsForwarder` if metrics are already captured at another boundary and nobody uses it anymore. Prove the new location handles **the exact events, labels, timing, and required fields**, while avoiding logging unnecessary personal data.

### 11.5. Timeout, Retry, and Idempotency Boundaries

An intermediary layer may configure timeouts, error-specific retries, or circuit breakers. Deleting it and calling the provider directly may cause the application to hang indefinitely or lose designed resilience.

Yet **retries are not always automatically right**: for side-effecting commands like charging payment or creating orders, retries can execute actions twice without idempotency keys or reconciliation. When moving retries, protect semantics, attempt counts, and ordering with contract/integration tests. Do not apply a pure rate-read retry strategy to a payment charge command.

### 11.6. Cache, Scope, and State Boundaries

A proxy may hold a cache keyed by tenant, parameters, policy version, or request scope. Deleting it and replacing it with a singleton implementation can leak data between customers; removing caching can change latency or provider call counts.

Before deleting, document:

- Which factors belong in the cache key (input, tenant, locale, policy version);
- How cache entries expire or get invalidated;
- Instance scope (per request, worker, singleton);
- Whether sharing one object across concurrent requests is safe.

If the wrapper truly holds no state and adds no cache, these questions confirm **not applicable**; do not invent new caching just to justify keeping the class.

### 11.7. Vendor-Isolation Boundaries

An adapter translating vendor errors and payloads to a domain port lets providers change independently. This is an **anti-corruption layer** with a clear job. Removing this layer and importing SDKs from domain/application can increase coupling, increase edit sites when vendor APIs change, and make tests require external environments.

**Pragmatic rule:** remove only call layers **lacking independent responsibility**; do not remove a needed boundary just because it sits on the call path.

## 12. Ways Refactoring Middle Man Easily Causes Regressions

### 12.1. Deleting Relay and `new`-ing Implementation Inside the Service

`new DomesticShippingFeePolicy()` inside `CheckoutQuoteService` forces application code to know the concrete implementation. If the policy later becomes a network adapter, the service may have to learn SDKs and infrastructure config. Let the **composition root** instantiate implementations and inject via ports while that contract remains useful.

Not every small pure function needs DI/interfaces: if an operation has no swappable implementation, no boundary, and no special testing needs, a module function may suffice. Yet do not **delete a port doing real work** just because you deleted a relay class.

### 12.2. Simply Renaming Middle Man to Facade/Manager

A `ShippingFeeManager` doing only `return policy.feeVnd(input)` without owning a separate policy, translation, validation, or contract can still be a Middle Man. An architectural class name does not prove responsibility.

### 12.3. Merging Port and Implementation and Causing Circular Imports

If `ShippingFeePolicy` is moved into the application module while adapters must import application, and application imports adapters to instantiate them, circular dependencies can appear. When a port is a core/use-case contract, place the port on **the side requiring the contract**, and let bootstrap wire concrete implementations.

### 12.4. Deleting Wrapper While Keeping Two Fee Formulas

Some callers might switch to `DomesticShippingFeePolicy` directly while another caller computes `subtotal >= 300_000 ? ...` inline inside a service. Then **two sources of truth** exist even though the relay is gone. Cleanup should ensure all fee-calculation paths use a properly contracted policy.

### 12.5. Cleaning Up Registrations While Forgetting Dynamic Call Paths

DI containers, plugin registries, reflection, queue consumers, cron jobs, or environment overrides may still mention the relay name. Deleting the class can break a worker that only runs at month-end, even while daily pricing tests stay green. Search for instantiation paths **at runtime and in configs**, not only static TypeScript references.

### 12.6. Deleting Public Facade Without Handling Legacy Consumers

A facade preserving v1 API formats/fields is a **compatibility contract**, even if its body is one line. Without a verified end-of-support plan, do not delete it just to reduce class count.

### 12.7. Shifting Check Order and Unintentionally Altering Error Types

Suppose an old wrapper checked permissions or data before calling the delegate; after inlining, code checks after the call. Invalid input could trigger I/O, a different error, or side effects before being rejected. Tests must cover **validation ordering** and failure cases, not just successful outcomes.

### 12.8. Treating Green Unit Tests as Proof Architecture Was Preserved

Unit tests might mock `ShippingFeePolicy` and fail to notice the service directly importing a vendor SDK in another method. Conversely, clean architecture lint does not prove the adapter returns right VND amounts or handles provider errors. **Both behavioral and dependency axes must be tested separately.**

### 12.9. Creating an Unneeded New Abstraction to Replace the Old Relay

Deleting `ShippingFeeRelay` only to add `IFeeMediator`, `DefaultFeeMediator`, and `FeeMediatorFactory` because “we might swap multiple implementations later” can increase **Speculative Generality**. For a stable computation, use the smallest needed abstraction and justify it with real use cases.

### 12.10. Deleting All Wrapper-Related Tests Too Early

When a relay is deleted, tests asserting solely “relay forwards” may retire. Yet tests for **checkout contracts**, **ports**, **adapters**, or **compatibility APIs** must stay. Clean up tests by **retired responsibility**, not by the deleted class's name.

## 13. Building a Responsibility Table and Before/After Boundary Comparison

A good verification note does not just say “deleted class A.” It must answer **where A's responsibilities went, and which dependencies changed**.

Code review template:

| Item to verify | Before change | After change | Acceptance evidence |
| --- | --- | --- | --- |
| Who owns fee rules? | `DomesticShippingFeePolicy` | Unchanged | Fee/threshold/boundary tests |
| Which contract does core call? | `ShippingFeePolicy` | Unchanged | Import graph, types/contracts |
| Intermediary object | `ShippingFeeRelay` | Gone in production | Call sites + DI bindings |
| Who creates implementation? | Bootstrap | Bootstrap | Environment wiring tests |
| Input parser | `parseQuoteInput` | Unchanged | Negative input tests |
| Fee and total validation | `CheckoutQuoteService` | Unchanged | Invalid fee/overflow tests |
| Policy errors | Relay returns error verbatim | Service receives error verbatim | Identity or contract-mapping tests |
| Vendor data | Absent from pure use case | Still absent | Forbid SDK imports in core/application |
| External compatibility | No clients use relay | Still none | Check public exports, DI, dynamic consumers |
| Operational metrics | Relay has no dedicated metrics | No metrics lost | Check config/traces when applied for real |

If a row cannot be answered, do not default to “not applicable.” That may be **a gap needing investigation** before deleting production code.

### Defining Observable Acceptance Criteria

For the example, you can write:

```text
Scope:
  Remove ShippingFeeRelay from the internal quoting flow.

Behavior to preserve:
  local < 300000: 20000 VND
  local >= 300000: 0 VND
  remote: 50000 VND
  invalid input: INVALID_SUBTOTAL or UNSUPPORTED_ZONE
  invalid returned fee: INVALID_SHIPPING_FEE
  total overflow: AMOUNT_OVERFLOW

Boundaries to preserve:
  CheckoutQuoteService depends on ShippingFeePolicy.
  Policy is selected in bootstrap.
  Do not pull concrete SDKs/adapters into core or application.
  Do not drop validation at the input boundary.

Config to update:
  Remove ShippingFeeRelay registrations and imports.
  Inject DomesticShippingFeePolicy into ShippingFeePolicy.

Out of scope:
  Changing fee prices, swapping carriers, adding caching, or changing public APIs.
```

The “out of scope” section prevents opportunistically changing multiple things and obscuring regression causes. If during inspection you discover the relay actually holds other behavior, **revisit the plan** instead of forcing results to fit the initial assumption.

### Reading Metrics Correctly

| Signal/metric | May reflect | Insufficient to prove |
| --- | --- | --- |
| One fewer class and one fewer DI binding | Fewer forwarding hops | No loss of security or compatibility |
| Shorter runtime call chain depth | Easier tracing, fewer files to open | That the import graph improved |
| Service still imports only one port | May preserve inversion of control | That actual runtime wiring/adapters are right |
| Fewer files edited when policy changes | Less Shotgun Surgery | That policy is business-correct |
| Count of fake tests through port | Substitutability partially protected | That production uses the desired implementation |
| SDK call counts or latency | May shift from removing proxy/cache | That all side effects and errors stayed equivalent |
| Wrapper churn in commit history | May be a layer chasing another API | A forwarding layer can still hold a critical contract |
| Post-release error rate | Actual regression indicator | Does not replace pre-release contract tests |

Metrics such as fan-in/fan-out, dependency graph depth, LOC, class count, or build time are **clues**. An adapter with high fan-in and little code may still be worth keeping because it centralizes a vendor boundary; a class with one caller may be a vital security gateway. Do not set automatic thresholds like “delete methods under 3 lines.”

## 14. Verified Process for Removing a Middle Man

A sequence ordered to minimize risk:

1. **Lock scope and owner.** Confirm the suspect class, callers, historical reason for existence, and which system owns it. Write “this class is responsible for...” without just repeating method names it calls. If there is no answer, investigate further.
2. **Find all dependency paths.** Read constructors, public exports, DI registrations, reflection, plugins, per-environment configs, and out-of-repo callers (if any). Also check where tests/mocks bind through the intermediary.
3. **Classify the class's behavior.** Pure forwarding, or does it have mapping, permissions, transactions, auditing, retries, caching, error translation, timeouts, scoping, or public compatibility? For each responsibility, decide where it must stay.
4. **Draw two diagrams.** One for the runtime call chain; one for the source import graph. Mark allowed boundaries: core ports, application orchestration, adapters, and bootstrap.
5. **Document current contract and tests.** Cover success values, errors, side effects, validation order, call counts, boundary inputs, and rejected cases. Protect public APIs and dynamic consumers if present.
6. **Pick the smallest change.** For pure relays, update bootstrap to inject the existing implementation through the port, migrate all callers, and delete the relay. For responsible adapters/facades, never delete before a verified replacement exists.
7. **Check static boundaries.** Ensure application/core do not import adapters or vendors against design; create no dependency cycles; keep ports with proper owners. Use lint/dependency-graph rules configured for the real repo.
8. **Check wiring and contracts.** Run unit/characterization tests, fake-policy tests, DI integration, adapter/compatibility API contracts, and required failure flows in the real project.
9. **Clean up retired traces.** Delete unused classes/constructors, imports, DI tokens, registrations, mocks, docs, and tests that **only** protected the deleted layer. Keep tests protecting living contracts.
10. **Observe post-deployment.** Monitor errors by call path, latency, telemetry, tenant/region variants, and recoverability. If unintended behavior changes occur, use rollback or fix-forward appropriate for the environment.

### Distinguishing Pure Refactoring from Architectural/Behavioral Changes

Removing pure `ShippingFeeRelay` and injecting the same policy can be a **behavior-preserving refactoring** under a verified contract. The following are no longer in the same scope:

- Switching `DomesticShippingFeePolicy` to a dynamic-pricing carrier.
- Changing synchronous `ShippingFeePolicy.feeVnd` to asynchronous `CarrierRatePort.quoteShippingVnd`.
- Dropping `Number.isSafeInteger` checks assuming providers always return valid numbers.
- Changing remote fees or free-shipping thresholds.
- Removing a wrapper providing permissions, transactions, or API compatibility.

Those may be needed changes in a project, yet must be tracked **separately** with acceptance criteria, approvers, and tests for the new responsibilities.

### When Rollback Is Needed

If production errors appear after removing a relay, recovery may be redeploying the previous version or restoring the right binding. However, if you removed an adapter holding state, caching, or compatibility behavior, rollback may require restoring config, data, or clients simultaneously. Therefore, rollback plans must rest on **deployment reality**, not merely saying “git revert is enough.”

## 15. Case-Study Exercises and Solution Hints

### Scenario A — A One-Line Class

`ShippingFeeRelay` implements `ShippingFeePolicy`, calls `delegate.feeVnd(input)`, and returns the result, with no side effects or dedicated consumers. Checkout service already accepts `ShippingFeePolicy` via its constructor.

**Question:** What is the smallest change?

Hint: switch bootstrap/DI from the relay to `DomesticShippingFeePolicy`, keep `ShippingFeePolicy` and the service contract unchanged, check all callers, and delete the relay. Test before/after fees, errors, and wiring; do not move `new DomesticShippingFeePolicy()` into the service.

### Scenario B — Small Adapter That Translates Error Codes

A `PaymentAdapter` class has one method, calls an SDK to charge money, maps timeout errors to `PAYMENT_UNKNOWN`, and passes an idempotency key. A reviewer wants to delete it for “just calling one method.”

**Question:** Can it be removed immediately?

Hint: no. The class owns **the payment provider boundary** and transaction semantics. If moved, something else must preserve the exact error contract, idempotency, and reconcilability. For charges, naive retries can cause double payment.

### Scenario C — DI Token Still Points to Old Class

Code removed `ShippingFeeRelay` and updated unit tests, yet production worker config still resolves the `shipping-fee` token to the relay name via reflection.

**Question:** Which test/check is missing?

Hint: missing verification of **wiring/runtime configuration** per environment. Service unit tests do not spin up the production container, so they miss the error. Check dynamic registrations, worker startup, and relevant deployment configs.

### Scenario D — Green Tests Yet Worse Imports

After refactoring, `CheckoutQuoteService` directly imports the carrier SDK; unit tests using SDK mocks still pass with exact prices.

**Question:** Why shouldn't this be considered a success?

Hint: dependency direction risks being inverted: application code couples to vendor formats and lifecycles. Keep ports owned by core/use cases and adapters implementing ports, with bootstrap choosing implementations. Combine behavioral and architectural testing.

### Scenario E — V1 Facade with One Method

`LegacyQuoteV1Api.getShippingFeeV1` returns `number`, whereas the new API returns a multi-field object. Several external clients still use v1.

**Question:** Is the v1 class a Middle Man to delete?

Hint: it owns **public compatibility** responsibility and cannot be judged by line count. You can mark deprecation and schedule migration, but do not delete the contract before support obligations are handled.

### Scenario F — Wrapper with Transaction via Annotation

A Java/Kotlin service method is simply `return delegate.save(order)`, yet carries `@Transactional`. The team deletes the wrapper to call the repository directly.

**Question:** What needs further verification?

Hint: transactions may open via proxy/interceptor despite a one-line method body. Identify transaction boundaries, isolation, rollbacks, event ordering, and integration tests. Do not assume an annotation has no effect because no code appears inside the method.

### Scenario G — Per-Tenant Caching Wrapper

A quoting proxy caches by `(tenantId, zone, subtotal, policyVersion)` with an explicit TTL. Removing it increases provider calls.

**Question:** Can removal be called behavior-preserving?

Hint: not sufficient. Return values may match in pure tests, yet latency, I/O cost, rate limits, and fallbacks can change. Determine whether the cache serves a real role, stale conditions, tenant data isolation, and where responsibility moves if removing the proxy.

### Scenario H — Removing Wrapper While Keeping the Interface

After deleting the relay, someone proposes deleting `ShippingFeePolicy` too because “only one implementation remains.”

**Question:** By which criteria should this be evaluated?

Hint: check whether the port shields core from external implementations, enables mocks/fakes, supports per-tenant policies, or enforces organizational boundaries. If it is solely a speculative interface for an internal function never needing substitution, consider simplifying further—**but that is a separate decision** from removing the relay.

### Scenario I — Wrapper Attaching Auditing and Permissions

`QuoteAccessFacade.quoteFor(actorId, input)` checks roles, writes audit records, and calls the service. After deleting the facade, the new endpoint calls the service directly and returns accurate prices.

**Question:** Which tests and cross-checks are needed?

Hint: test **unauthorized** callers, audit events, and check ordering before I/O—not just prices for authorized users. Audit permissions across every endpoint/worker and wherever responsibility moved; accurate pricing alone is never enough.

### Scenario J — Adapter Converting Currency Units

The vendor returns `amount_cents` in USD, while core needs `feeVnd`. A forwarding class converts using the exchange rate at order placement and stores the finalized amount. Can it be deleted to call the vendor directly?

Hint: you cannot simply drop the forwarding path. Exchange rates, currency units, lock-in timing, and rounding are **policies with financial consequences**. Identify owners, historical data snapshots, boundary testing, and conversion contracts before redesigning boundaries.

## 16. Final Checklist: Removed the Redundant Layer Without Breaking Boundaries?

### Proving the Layer Was Truly Redundant

- Have all method bodies, constructors, annotations, decorators, and relevant configs been read?
- Could dynamic callers, public APIs, DI tokens, plugins, or external clients still need this class?
- Does the class handle any mapping, errors, permissions, transactions, caching, auditing, tracing, retries, timeouts, or lifecycles?
- Have you distinguished **needed interfaces/ports** from **removable forwarding implementations**?

### Preserving Dependency Direction

- After removal, does application/core still depend on **appropriate contracts**, rather than concrete vendor/infrastructure classes?
- Does the composition root continue owning implementation selection and scope?
- Have you checked import graphs, dynamic registrations, DI configuration, aliases/module exports, and circular dependency risks?
- Have adapters/anti-corruption layers been kept where they translate external data semantics and error conventions?

### Preserving Behavior and Safety

- Have tests cross-checked inputs, outputs, boundary values, errors, and validation timing?
- Are there fake tests ensuring the port can still swap implementations, and integration tests ensuring production wiring is right?
- Have v1 API contracts, required side effects, and failure/unauthorized paths been protected?
- If I/O exists, have timeouts, idempotency, retries, transactions, and recoverability been reviewed?
- Have registrations, imports, and tests dedicated solely to the retired relay been removed, while keeping tests for living contracts?

### Proving Benefit

- Do readers open fewer forwarding layers while still clearly recognizing where rules live?
- Does changing a port signature or policy require editing fewer places?
- Have you avoided introducing new Lazy Class, Speculative Generality, or coupling paths?
- Is the final decision grounded in responsibilities, tests, and dependencies—**not solely LOC or forwarding method count**?

**Point to remember:** When eliminating a **Middle Man**, success is not just deleting a class and shortening the call chain. You must prove **behavior is preserved, living contracts remain intact, dependency direction is not inverted, and safety boundaries still have clear owners**. You can remove a pure `ShippingFeeRelay` while keeping `ShippingFeePolicy`; yet you should not remove an adapter, compatibility facade, or decorator protecting the system simply because it also sits between two calls.

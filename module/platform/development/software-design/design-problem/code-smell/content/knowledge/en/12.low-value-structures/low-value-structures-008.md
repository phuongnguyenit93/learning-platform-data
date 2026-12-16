# Verifying Extension Points and Callers Before Removing a Class

> **Chapter:** Low-Value Structures  
> **Focus:** Never conclude a class is "redundant" solely because it is short, has a single implementation, or merely forwards a call in the snippet under review. Identify responsibilities, extension points, all callers, and contracts to protect before deciding to keep, merge, inline, or delete a class.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **low-value structure candidates** such as *Lazy Class*, *Middle Man*, forwarding-only wrapper layers, and *Speculative Generality*, while distinguishing them from small classes with real responsibilities.
2. Verify whether a class provides an **extension point**, substitution boundary, stable contract, lifecycle, invariant, or integration responsibility that must be preserved.
3. Map **callers/consumers**, including direct callers, dependency injection, reflection, configs, plugins, generated code, tests, and external APIs.
4. Compare options such as **Remove Middle Man**, **Inline Class**, **Inline Function**, switching dependencies directly, or **keeping an intentional adapter/facade**, rather than deleting classes mechanically.
5. Execute step-by-step refactoring with tests, checking compatibility, side effects, and rollback capability; measure outcomes by real change cost, not merely reduced class or line counts.

## 1. "Low-Value Structure" Is a Diagnostic Hypothesis, Not a Verdict

In an object-oriented system, a class can be only a few lines long:

~~~typescript
class PriceCalculator {
  calculate(priceVnd: number, quantity: number): number {
    return priceVnd * quantity;
  }
}
~~~

The class above may add no significant value **if** it has no separate contract, no state, isolates no dependency, has no callers needing this class, and the calculation is used in only one place. A well-named pure function may be easier to follow.

However, another small class can hold a vital boundary:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
~~~

**SystemClock** has only one method. Even so, the **Clock** contract keeps use cases decoupled from the system clock and lets tests inject a fake clock for expiration cases. A meaningful swap point **does not need many lines** to be worth keeping.

Therefore, the first questions must be:

- What **decisions, data, or invariants** does this class own?
- Does it **isolate changes** of an external dependency?
- Which components **actually call, instantiate, subclass, or register** this class?
- If the class is removed, **who absorbs the responsibility and new dependency costs**?
- Is there a concrete change or testing scenario proving that keeping or removing the class helps more?

**Key point:** the goal of refactoring is making the system easier to understand and change **while preserving behavior**, not minimizing class count.

### 1.1. Related Smells That Are Not Synonymous

| Signal | What to Observe | What Must Not Be Inferred Automatically |
| --- | --- | --- |
| **Lazy Class** | Class has minimal behavior, responsibility, or data; mostly delegates or wraps a value. | Few LOC means useless. A small value object can guard vital invariants. |
| **Middle Man** | A class forwards most calls to another object without adding clear meaning. | All delegation is redundant. Facades/adapters can serve as APIs and isolation points. |
| **Speculative Generality** | Interfaces, factories, registries, or hooks created for nonexistent variants. | One implementation means a useless interface; test seams or plugin contracts may need it. |
| **Data Class** | A class holds only data and accessors while other places implement related rules. | Data-only DTOs/records are wrong; data exchange boundaries may intentionally hold no business logic. |
| **Large Class after refactoring** | A large class was split into many tiny interdependent classes just to lower LOC. | Many small classes are always better; or all small classes should be merged back. |
| **Shotgun Surgery after deleting a class** | One change forces edits across many consumers because a shared isolation point was removed. | Any multi-file change is a smell; sometimes multiple outputs legitimately need updates. |

Names from a code smell catalog only guide investigation. Final diagnosis must rest on **business context, tests, dependencies, and change data**.

## 2. How Can a Class Create Value?

Do not look only for computations inside the class. Check at what **contract and architectural** level it creates value:

| Class Value | Manifestation | Useful Evidence |
| --- | --- | --- |
| **Owns domain rules** | Enforces invariants, decides policies, constrains valid actions. | Invariant tests; requirements; bug history when logic was scattered. |
| **Isolates external dependencies** | HTTP/DB/SDK adapter, converts vendor data models or errors to domain. | Contract tests; callers stay unaware of vendor APIs. |
| **Preserves a stable interface** | Facade shields client layers from internal structure. | Callers outside package/service; version and compatibility commitments. |
| **Provides a swap point** | Strategy, clock, random source, gateway, policy with multiple implementations or test doubles. | Implementation selector; tests using fakes; environment configs. |
| **Manages lifecycle / side effects** | Meaningful caching, retries, locks, transactions, resource cleanup, telemetry. | Runtime observation, error tests, and cost assessment if moving responsibility. |
| **Represents a typed/invariant concept** | Money, OrderId, EmailAddress, TimeInterval. | Type prevents value mix-ups; factory/validator protects data. |
| **Contract-based routing** | Plugin boundary, event handler, scheduler job, controller entry point. | Manifests, annotations/decorators, registries, runtime wiring. |
| **Creates no clear value** | Calls one same-signature function, with no policy, contract, or separate consumers. | All call sites and wiring checked; equivalent tests; no real extensions. |

**Note:** a class providing real value can still be redesigned. For example, a public facade can be replaced by a better new API, yet that requires a migration and compatibility plan rather than **direct deletion**.

### 2.1. A Small Class Carrying an Invariant

~~~typescript
class Percentage {
  private constructor(readonly fraction: number) {}

  static fromFraction(value: number): Percentage {
    if (!Number.isFinite(value) || value < 0 || value > 1) {
      throw new Error("Percentage out of range");
    }
    return new Percentage(value);
  }
}
~~~

This class has little code yet prevents creating negative percentages or values over 100% through its public factory. If replaced with an unconstrained **number**, callers must validate in multiple places. This is a **semantic protection boundary**, not merely a low-LOC class.

However, using **Percentage** for every multiplication in a system is not automatically right: check units, input types, serialization needs, and whether operations truly share one concept.

### 2.2. An Intermediate Class Looking Empty Yet Carrying an Integration Contract

~~~typescript
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

class VendorPaymentAdapter implements PaymentGateway {
  constructor(private readonly sdk: VendorSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    const response = await this.sdk.pay({
      reference: request.orderId,
      amountMinorUnit: request.amountMinorUnit
    });

    return {
      accepted: response.statusCode === "OK",
      providerReference: response.reference
    };
  }
}
~~~

Assume **ChargeRequest**, **ChargeResult**, and **VendorSdk** are contracts defined in the application. The adapter may have only one method, yet it **translates** data, hides the vendor API, and provides a testing boundary. Deleting the adapter and letting every use case call **sdk.pay** directly spreads the dependency.

This illustrates why **"a single-method class" is not sufficient grounds for deletion**.

## 3. What Is an Extension Point and Why Verify It?

An **extension point** is a spot designed so another behavior, implementation, or component can plug in or swap without **modifying every caller directly**.

An extension point does not have to appear as an **interface**; it can be:

- An interface/abstract class with multiple implementations.
- A **dependency injection token** or binding in a composition root.
- A strategy passed via constructor or parameter.
- A plugin registry, factory, class name in config, or module loader.
- An event handler/command handler discovered by a framework via annotations/decorators.
- A callback/hook implemented by a library or external user.
- An API contract across packages, services, or partner-written extensions.
- An injected function instead of a separate class, when language and architecture fit.

### 3.1. Distinguishing Active vs. Speculative Extension Points

| Question | Evidence of a Valuable Extension Point | Insufficient Grounds |
| --- | --- | --- |
| **Are there real variants?** | Two policies running in production; two adapters for two providers; tests purposefully using fakes. | "Maybe we'll need three more providers someday." |
| **Who picks the implementation?** | DI bindings, config-driven factory, plugin manifest, per-market selection. | Interface has one implementation with no swap point visible. |
| **Does the contract have independent clients?** | Public package, another team implementing plugins, out-of-repo consumers. | Imported internally from one spot with no stability commitment. |
| **What is the risk of deletion?** | Loss of test seam, broken runtime config, vendor coupling leaking to callers, broken API. | Only removes one indirection layer adding no meaning. |
| **Change frequency / rationale?** | Providers change often without forcing use-case edits; past incidents from direct coupling. | One unconfirmed guess about future change. |

Even having **two implementations** does not force keeping an interface at all costs: sometimes two classes differ only in name and can merge cleanly. Conversely, **one implementation** can still serve external callers outside the repository, or tests using fakes at an I/O boundary.

### 3.2. An Extension Point Is Not Identical to an Interface

Suppose a calculation depends on the current time. You can choose:

~~~typescript
type Now = () => Date;

function hasExpired(expiryAt: Date, now: Now): boolean {
  return now().getTime() >= expiryAt.getTime();
}
~~~

In a small system, passing a **Now** function can be simpler than a **Clock** interface and **SystemClock** class. In a large system standardized around DI/lifecycles, a Clock interface can be easier to manage.

That is **changing how the extension point is represented**, not proving the extension point is unneeded. When deleting a class, you may still need to **preserve the swap contract** in another form.

### 3.3. Do Not Infer From the Number of Implementations Found

A search inside a source repository returning one class implementing an interface does not prove no others exist:

- Plugins may be packaged in artifacts outside the repository.
- Tests may create fakes via object literals without writing **implements**.
- A DI container may bind implementations using string tokens.
- A framework may discover classes via decorators/metadata or reflection.
- Consumers of an already-released package version may exist.
- The class may appear by name in configs, manifests, migrations, or serialization.

To assert "no remaining users," specify the **proof scope**: single module, whole repo, whole workspace, all deployed artifacts, or external consumers as well. **Not finding it in the repo does not mean it does not exist in the system.**

## 4. Who Are the Callers? Not Just Method-Call Lines

A class is "used" in many ways. Deleting it requires checking **callers**, **instantiators**, **subclasses**, **registrations**, and **name/contract dependents**.

### 4.1. Caller Map to Build

| User Type | Example | Risk When Deleted |
| --- | --- | --- |
| **Direct callers** | **service.calculate()**, **new Facade()**. | Compile failures or behavior shifts after switching dependencies. |
| **Imports / public types** | **import { FeeFacade } from "package"**. | Breaks source-level API or package exports, even without constructor calls. |
| **Inheritance / overrides** | **class CustomFee extends FeeFacade**. | Breaks extension points and substitution contracts. |
| **Dependency injection** | **container.bind(TOKEN).to(FeeFacade)**. | Runtime fails to resolve token or dependency lifecycle changes. |
| **Reflection / annotations** | Framework scans classes bearing decorators. | Endpoints/jobs/handlers vanish despite having no static callers. |
| **Registry / manifest / config** | Class name, factory name, module path in JSON/YAML. | Runtime loading fails or plugins are skipped. |
| **Events / queues / schedulers** | Handler class invoked on messages or cron ticks. | Processing path disappears because caller is the framework/event bus. |
| **Tests / mocks / fixtures** | Mocking the class or relying on export names. | Tests must move to the proper boundary, potentially exposing contract shifts. |
| **Generated code / build tools** | Generators, schema compilers, auto-wiring. | Files get regenerated, or other build targets still need the class. |
| **Out-of-repo consumers** | Client apps, SDK plugins, ops scripts. | Breaking changes missed by internal grep. |
| **Observability / ops contracts** | Metrics, tracing, AOP, or proxies anchored to the class. | Lost metrics, retry/permission policies, or trace boundaries. |

Not every project has all of these. Yet the closer a class sits to **public boundaries or dynamic runtimes**, the harder it is to prove lack of users via static search.

### 4.2. Dependency Inspection Must Go Both Ways

A review should ask two questions:

1. **Who does this class depend on?** Which policies, SDKs, or repositories does it call? Does it add logic, state, caching, transactions, or metrics?
2. **Who depends on this class?** Which callers rely on its class name, signatures, types, tokens, lifecycle, error mapping, or unchanged contract?

Example:

~~~text
CheckoutService ------\
                       > ShippingFeeFacade ---> ShippingFeePolicy
ShippingPreviewService-/
                       \
                        test / DI wiring / package exports?
~~~

Looking from **ShippingFeeFacade**, the right side shows whether the class adds value or just delegates; the left side shows **the blast radius if removed**. The bottom line lists groups to verify, not evidence that they definitely exist.

### 4.3. Absence of Evidence Must Be Stated Accurately

| Finding | Permitted Conclusion | Not Permitted to Claim |
| --- | --- | --- |
| Repo search finds no **new Foo()**. | No direct instantiation found within searched scope. | Foo has no users. |
| No other class **extends Foo**. | No static subclass found in searched code. | No external plugins or subclasses exist outside the package. |
| Unit tests pass after editing class. | Behaviors covered by that test suite still pass. | All consumers or runtime configs are compatible. |
| Internal build succeeds. | Built targets have no compile errors. | Binary APIs, reflection, or published consumers are unbroken. |
| Dashboards show no calls for a few days. | No calls observed in that telemetry window and scope. | No traffic, monthly batches, or offline clients exist. |

When lacking access to external systems, record **evidence limits** and ask contract owners or integration teams to confirm before deleting public exports.

## 5. Running Example: A ShippingFeeFacade That Only Forwards Calls

Suppose an application calculates shipping fees using an **illustrative** policy:

1. International shipping: **150,000 VND**.
2. Domestic shipping via **EXPRESS**: **50,000 VND**.
3. Domestic shipping via **STANDARD**, subtotal **500,000 VND** or more: free.
4. Other domestic STANDARD orders: **25,000 VND**.

These are hypothetical rules for this lesson; they do not represent any real company's policy. Inputs are assumed valid, amounts are in VND dong, and calculating the fee has no side effects.

### 5.1. Initial Code

~~~typescript
type DeliveryMode = "STANDARD" | "EXPRESS";

type ShippingInput = {
  countryCode: string;
  mode: DeliveryMode;
  subtotalVnd: number;
};

interface ShippingFeePolicy {
  quoteVnd(input: ShippingInput): number;
}

class DefaultShippingFeePolicy implements ShippingFeePolicy {
  quoteVnd(input: ShippingInput): number {
    if (input.countryCode !== "VN") return 150_000;
    if (input.mode === "EXPRESS") return 50_000;
    if (input.subtotalVnd >= 500_000) return 0;
    return 25_000;
  }
}

class ShippingFeeFacade {
  constructor(private readonly policy: ShippingFeePolicy) {}

  getFeeVnd(input: ShippingInput): number {
    return this.policy.quoteVnd(input);
  }
}

class CheckoutService {
  constructor(private readonly shipping: ShippingFeeFacade) {}

  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + this.shipping.getFeeVnd(input);
  }
}

class ShippingPreviewService {
  constructor(private readonly shipping: ShippingFeeFacade) {}

  previewFeeVnd(input: ShippingInput): number {
    return this.shipping.getFeeVnd(input);
  }
}
~~~

**Initial observations:**

- **ShippingFeeFacade.getFeeVnd** only calls **ShippingFeePolicy.quoteVnd** and returns its result, without transforming data, enforcing invariants, logging, caching, or handling errors.
- Both callers **CheckoutService** and **ShippingPreviewService** only need the fee calculation result.
- **ShippingFeePolicy** provides a substitution contract, yet whether it is worth keeping depends on DI, tests, and **active** variation needs.
- The name **Facade** does not automatically give the class architectural value; equally, a short intermediate class **is not sufficient proof** to delete it.

### 5.2. Hypothesis to Verify Before Editing

Hypothesis: **ShippingFeeFacade** is a delegation layer adding no value; both callers can depend directly on **ShippingFeePolicy** while preserving behavior, while the policy interface is kept if it serves as a useful substitution boundary.

Counter-evidence possibilities to check:

| To Verify | If True, What Then? |
| --- | --- |
| **Facade** is an API exported to other packages/apps. | Cannot delete immediately; needs migration, deprecation, and compatibility policy. |
| DI container binds **ShippingFeeFacade** by token. | Must update wiring/config and startup tests. |
| Facade has decorators attaching metrics, retries, authorization, or transactions. | No longer pointless forwarding; deletion could drop operational behavior. |
| Another provider is loaded dynamically via plugin. | Must not remove the provider-selection contract or needed registry. |
| Tests fake **ShippingFeePolicy** or two providers are confirmed near-term. | Good reason to keep the interface even if deleting the facade. |
| Consumers subclass the facade. | Changing the class modifies an extension/API point and may break consumers. |
| Both facade and interface are internal only, with no special behavior. | Reasonable basis to consider removing the facade, then evaluating the interface separately. |

**Separating the two decisions:** removing **ShippingFeeFacade** **does not require** removing **ShippingFeePolicy**. Removing the entire abstraction layer requires additional evidence.

### 5.3. Option A — Remove Just the Middle Man Class, Keep the Extension Point

Once confirmed the facade has no hidden users or public constraints, point callers directly to the policy:

~~~typescript
// Keep ShippingInput, ShippingFeePolicy, DefaultShippingFeePolicy
// as in the previous example.

class CheckoutService {
  constructor(private readonly shipping: ShippingFeePolicy) {}

  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + this.shipping.quoteVnd(input);
  }
}

class ShippingPreviewService {
  constructor(private readonly shipping: ShippingFeePolicy) {}

  previewFeeVnd(input: ShippingInput): number {
    return this.shipping.quoteVnd(input);
  }
}

const shippingPolicy: ShippingFeePolicy =
  new DefaultShippingFeePolicy();

const checkoutService = new CheckoutService(shippingPolicy);
const previewService = new ShippingPreviewService(shippingPolicy);
~~~

In Option A's final state, **ShippingFeeFacade** is no longer used by these two callers and can be removed **once checks across all other users pass**. Benefits:

- One low-value call layer removed, shortening fee-tracing paths.
- **ShippingFeePolicy** remains a swap point for policies/fakes where evidenced.
- Callers know only the **quoting contract**, not the concrete implementation class.
- Fee rules remain in one place rather than duplicated into CheckoutService and ShippingPreviewService.

**Important:** this code snippet is a *post-refactoring snapshot*, not run alongside the identically named **CheckoutService** definitions in section 5.1. In a real repository, update existing definitions and callers step by step, then verify compile/tests.

### 5.4. Option B — If the Interface Adds No Value Either, Use a Pure Function

If you have verified the policy currently has only one formula, no substitution contract, no I/O dependencies, and no needed test seam, a pure function can be a simple choice:

~~~typescript
function quoteShippingVnd(input: ShippingInput): number {
  if (input.countryCode !== "VN") return 150_000;
  if (input.mode === "EXPRESS") return 50_000;
  if (input.subtotalVnd >= 500_000) return 0;
  return 25_000;
}

class CheckoutService {
  totalVnd(input: ShippingInput): number {
    return input.subtotalVnd + quoteShippingVnd(input);
  }
}

class ShippingPreviewService {
  previewFeeVnd(input: ShippingInput): number {
    return quoteShippingVnd(input);
  }
}
~~~

This option is **more minimal** and goes further than Option A: removing the facade, interface, and implementation class. Consequently, its preconditions are **stricter**. It fits when fee calculation is pure logic, no variants are currently needed, DI plays no key role, and the old API has no unmigrated consumers.

If real requirements include two market-based policies or runtime provider swapping, a pure function with an **if** might still fit a small variant set, yet verify scope; never remove a swap boundary purely on the guess that "it will never change."

### 5.5. An Often-Overlooked Option: Keep the Facade for External APIs

If **ShippingFeeFacade** is already a public export, you can migrate internal callers to the policy while **keeping the compatibility class**:

~~~typescript
/** @deprecated Internal callers should use ShippingFeePolicy. */
class ShippingFeeFacade {
  constructor(private readonly policy: ShippingFeePolicy) {}

  getFeeVnd(input: ShippingInput): number {
    return this.policy.quoteVnd(input);
  }
}
~~~

This class now holds little logic, yet acts as a **compatibility shim**. Deleting it is a **contract change**, not a pure refactoring for external consumers. Deprecation notices and removal schedules must follow the package's versioning policy, API guarantees, and actual consumer base.

Do not maintain a compatibility shim forever without reason; equally, never delete it before knowing its users. Set concrete removal conditions: confirm zero consumers on supported versions, end of migration window, passing contract tests, and an appropriate version release.

## 6. Verifying With Tests: Matching Outputs Alone Is Not Enough—Preserve the Contract

With a side-effect-free **ShippingFeeFacade**, behavior-preserving tests can compare before/after outputs:

~~~typescript
// Snapshot for the migration phase, while the old class still exists.
const cases: Array<{ input: ShippingInput; expectedFeeVnd: number }> = [
  {
    input: { countryCode: "VN", mode: "STANDARD", subtotalVnd: 499_999 },
    expectedFeeVnd: 25_000
  },
  {
    input: { countryCode: "VN", mode: "STANDARD", subtotalVnd: 500_000 },
    expectedFeeVnd: 0
  },
  {
    input: { countryCode: "VN", mode: "EXPRESS", subtotalVnd: 700_000 },
    expectedFeeVnd: 50_000
  },
  {
    input: { countryCode: "SG", mode: "STANDARD", subtotalVnd: 700_000 },
    expectedFeeVnd: 150_000
  }
];

describe("shipping facade migration", () => {
  const policy = new DefaultShippingFeePolicy();
  const legacyFacade = new ShippingFeeFacade(policy);

  it.each(cases)("preserves fee for $input", ({ input, expectedFeeVnd }) => {
    expect(legacyFacade.getFeeVnd(input)).toBe(expectedFeeVnd);
    expect(policy.quoteVnd(input)).toBe(expectedFeeVnd);
  });
});
~~~

The test above shows **fee calculation results** across four valid-input cases. Including **expectedFeeVnd** avoids proving only that both versions get the same rule wrong. In production, also test contract cases such as empty/invalid inputs, calculation timing, quote persistence, and percentages/currencies if applicable.

### 6.1. Test Caller Behavior, Not Only the Policy

For instance, **CheckoutService.totalVnd** must include the fee, whereas **ShippingPreviewService.previewFeeVnd** returns only the fee:

~~~typescript
const shippingPolicy = new DefaultShippingFeePolicy();

const checkout = new CheckoutService(shippingPolicy);
const preview = new ShippingPreviewService(shippingPolicy);

const input: ShippingInput = {
  countryCode: "VN",
  mode: "STANDARD",
  subtotalVnd: 400_000
};

expect(checkout.totalVnd(input)).toBe(425_000);
expect(preview.previewFeeVnd(input)).toBe(25_000);
~~~

This snippet is based on the **Option A versions of the classes**. After changing constructors and DI wiring, integration tests must verify that services instantiate properly, not only test the policy directly.

### 6.2. Testing Checklist by Boundary Type

| Affected Boundary | Recommended Tests / Verifications |
| --- | --- |
| **Pure function** | Normal cases, boundary cases, supported inputs, before/after results, business rule tests. |
| **DI/container** | Startup smoke tests, token resolution, singleton/request/transient scopes, lifecycle and disposal. |
| **External adapter** | Contract tests for data mapping, error codes, timeouts, retries, idempotency, and mock servers if suitable. |
| **Transactions/I/O** | Write/emit ordering, partial failures, rollback, concurrency, retries, and committed state observation. |
| **Plugins/extensions** | Loading from manifest/config, real hook invocation, version compatibility, sandboxes/permissions if any. |
| **Public library API** | Compiling sample consumers on supported versions, export paths, signatures, semver, and compatibility tests. |
| **Serialization/ORM** | Stored type/field names, mappers, migrations, and reading historical data. |
| **Operational observability** | Metrics, traces, logs, circuit breakers, and related behaviors affected when removing a wrapper. |

**Do not run an unrelated test suite to falsely mark completion.** Verification must connect directly to the boundary hypotheses established during investigation.

## 7. Finding Hidden Callers and Active Extension Points

In practice, developers can use IDE search or dependency analysis tools. However, diagnosis must go beyond searching for **class names**.

### 7.1. Questions When Auditing Call Sites

1. **Direct imports/callers:** which modules import the class, where is it instantiated with `new`, which methods are called, where is the constructor passed?
2. **Types and inheritance:** does code reference the class as a type, implement its interface, extend the class, or override methods?
3. **DI:** which classes or tokens are bound at the composition root? Are scopes, decorators, interceptors, or proxies attached?
4. **Framework discovery:** which routes, jobs, handlers, or plugins are registered via decorators, annotations, naming conventions, or reflection?
5. **Configuration:** are class names, string tokens, module paths, or keys referenced in manifests, environment/config files, or build descriptors?
6. **Runtime dispatch:** can event buses, schedulers, CLIs, deployment scripts, or queue consumers invoke it indirectly?
7. **Out-of-repo consumers:** does the class sit in a public package, SDK, plugin API, or integration contract used by other teams?
8. **Tests and tooling:** do fixtures, mocks, snapshots, generated code, migrations, or telemetry rely on the class name, exports, or lifecycle?

You do not need to keep a class merely because someone *might* theoretically use it. Assess **substantiated risk** and verification scope; if external consumers cannot be audited, do not claim deletion is non-breaking.

### 7.2. Why "Find Usages" Can Miss Callers

Suppose runtime configuration specifies:

~~~text
shipping.provider = "DefaultShippingFeePolicy"
~~~

Nowhere in business code is **new DefaultShippingFeePolicy()** called directly, because the framework loads it by name. Deleting or renaming the class can prevent the application from starting.

Another example:

~~~typescript
// Runtime may invoke the handler via metadata/registry,
// with no business function directly calling handle().
@MessageHandler("shipment.created")
class ShipmentCreatedHandler {
  handle(event: ShipmentCreated): Promise<void> {
    // ...
  }
}
~~~

This decorator snippet is **illustrative code**, not tied to a specific framework. If the system scans and registers this class at runtime, treating it as "having no callers" based on static search is wrong.

### 7.3. Checking API Exposure Level

Classify the class by blast radius before deleting:

| Scope | Verifiable Through | Caution Level |
| --- | --- | --- |
| **Private/internal to one module** | Same-module callers, unit tests, wiring. | Relatively easy to migrate since all callers are under your control. |
| **Internal within a monorepo** | Cross-package imports, build graph, integration tests. | Check independent releases, runtime configs, and deployed dependencies. |
| **Public package/API** | Changelog, semver, consumer matrix, deprecation policy. | Do not delete immediately if compatibility commitments or un-upgraded consumers exist. |
| **Plugin SPI / framework hook** | Manifests, extension implementations, runtime loading, plugin authors. | One internal implementation does not reflect all external implementers. |
| **Cross-service/event contract** | Event schemas, consumer registries, versioned contracts. | Removing an adapter class can alter wire names, shapes, or timing. |

If a class lives inside an internal module yet a public package **re-exports** it, its real scope is public. Do not look solely at **private/public** modifiers in the definition file.

## 8. When an Intermediate Class Is Worth Keeping Even When Forwarding One Call

A class can have value **from its position in the dependency graph**, not just from its method bodies.

### 8.1. Vendor Isolation Point

**EmailGatewayAdapter** may only call **vendor.sendEmail** after adapting the model. It prevents application services from depending directly on how the SDK models errors, auth, and payloads. When the vendor changes its API, one centralized adapter reduces Shotgun Surgery.

### 8.2. Public API Facade

**OrderClient** may forward many calls to an internal HTTP client. Yet to consumers, it is a **stable contract** decoupled from the SDK's internal layout. Deleting it so users call **HttpClient** directly increases coupling and breaking changes.

### 8.3. Decorator/Proxy With Out-of-Body Behavior

A method that looks like pass-through may have **transactions, authentication, retries, caching, or tracing** attached by a framework via decorators/interceptors. If deleted, those behaviors do not automatically move along.

Do not rely blindly on decorator names: inspect **runtime configuration and tests** to confirm they are actually active.

### 8.4. Test Seam for Impure Dependencies

Clocks, random generators, payment gateways, and storage ports may have one production implementation while tests need fakes or simulators to control time, failures, or data. Consider an appropriate contract rather than deleting the seam and forcing tests onto real clocks or real networks.

### 8.5. Boundary Protecting Invariants or Policies

A single-method **OrderStatusTransition** class can centralize state-transition rules from DRAFT → PAID → FULFILLED. If removed so multiple callers mutate status directly, the same decision gets duplicated, leading to **Duplicate Code** and **Shotgun Surgery**.

Of course, state-transition rules might fit even better **inside the Order entity**; the point is choosing the **right invariant owner**, not necessarily keeping the current class name.

## 9. When Deleting a Class Is the Right Decision

A strong deletion candidate typically shows several converging pieces of evidence:

- Adds no validation, mapping, access control, error handling, caching, or policy.
- Owns no invariants, data, lifecycle, or transaction boundary.
- Has no active or confirmed needed swap point.
- Callers and instantiation sites sit within controllable scope.
- Is not a public API, plugin SPI, config-loaded class, or active runtime contract.
- Switching callers directly to the dependency/function **reduces indirection** without introducing unwanted coupling.
- Before/after tests preserve behavior; a rollback path exists if integration behaves unexpectedly.

Some typical situations:

| Situation | Possible Action | Condition |
| --- | --- | --- |
| **PassThroughFeeService** only calls **FeePolicy.quote**. | **Remove Middle Man**; callers use policy. | Policy is a suitable contract and the service has no hidden users. |
| **MultiplyByTwoCalculator** wraps an operation used in one spot. | Replace with pure function or inline the expression. | No contract/invariant, and meaning is not obscured. |
| deprecated **LegacyFacade**; all supported consumers migrated. | Delete once support window ends. | Release/migration policy permits; contract tests pass. |
| **Factory** returns one implementation with no config, lifecycle, or extension. | Instantiate directly at composition root. | No plugins/configs or tests depend on the factory. |
| Thin **Adapter** hiding a vendor SDK. | Usually **keep**; may refine API. | Adapter genuinely isolates external integration and errors from domain. |
| **Value object** enforcing valid format/bounds. | Usually **keep** when invariants matter. | Switching to primitives would open the door to invalid values. |

Even when all conditions hold, still pick the **right timing**. For instance, deleting a public class is only valid in an appropriate major release, even if no internal callers remain.

## 10. Verified Refactoring Workflow

### Step 1 — State the Hypothesis Using a Real Change

For example: "When adjusting domestic shipping fees, developers must pass through CheckoutService → ShippingFeeFacade → ShippingFeePolicy, even though the facade makes no decisions. We can remove the facade to eliminate one layer while keeping the policy."

Never start from "this class is only four lines, let's delete it."

### Step 2 — Record Responsibilities and Actual Behavior

Check methods, fields, constructors, inheritance, decorators, static initialization, side effects, error mapping, and cache/lifecycle. Distinguish an important-sounding name from **executed functionality**.

If the class only forwards, ask a counterfactual question: could it be a **public API facade/adapter** or a **runtime hook**?

### Step 3 — Map Callers Across Both Static and Dynamic Paths

List direct consumers, imports/exports, subclasses, DI bindings, configs, plugins, events, tests, generated code, and external clients. For each group, mark **verified**, **not applicable**, or **unknown**.

Record **the scope audited**, not just a single line reading "find usages = 0." If external consumers cannot be verified and the class is publicly exported, deletion cannot be called guaranteed safe.

### Step 4 — Put Tests in Place Protecting Current Behavior

Record expected outputs from requirements, test boundary cases and error cases. For classes with I/O, test reliability and side-effect ordering; for DI/frameworks, run wiring smoke/integration tests. Do not mix business policy changes into the class-removal step.

### Step 5 — Try Switching One Caller First

Migrate **CheckoutService** from the facade to the policy, then check typecheck/build/tests. Next migrate **ShippingPreviewService**. During migration, you can keep the facade so unmigrated callers keep working.

If migrating introduces inappropriate dependencies (e.g., the use case now knows a vendor SDK directly), stop and reconsider: the facade may be an essential boundary, or the adapter needs improvement rather than deletion.

### Step 6 — Update Wiring and Public Contracts Intentionally

Update DI tokens, factories, runtime configs, provider lifecycles, and corresponding tests. If external package users exist, use deprecation/compatibility shims and a release plan. **Delete the class only when every scope is handled per support commitments.**

### Step 7 — Re-Verify With the Initial Scenario

After refactoring, where must a domestic fee change be made? Do readers trace fewer intermediate classes? Do fakes/test seams still work? Do callers depend more directly on SDKs or internal data than before? Are error mapping, logs, and metrics preserved?

### Step 8 — Record the Decision and Revisit Conditions

Keep a short note: which class was merged/deleted; why it was considered non-value-adding; which caller groups were checked; which tests protect it; which APIs remain deprecated; and risks/conditions to revisit. Long docs are unnecessary for deleting a simple private wrapper; fuller notes are needed when touching APIs or extensions.

## 11. Avoiding Three Common Mistakes

### 11.1. "Only One Implementation—Delete the Interface"

~~~typescript
interface PaymentGateway {
  charge(orderId: string, amountVnd: number): Promise<void>;
}
~~~

Suppose only **RealPaymentGateway** exists in production. The interface can still act as the use case's boundary with the payment gateway and let tests simulate network failures. Removing it can force the use case to know the SDK, couple tests to live connections, or break plugin contracts.

**How to check:** are there test fakes? DI? An integration contract or realistic expectation of swapping providers? If not, the interface may be a simplification candidate—yet never base that solely on having one implementation.

### 11.2. "No `new` Calls Found—Definitely Unused"

A handler instantiated by a framework via annotations or class name in a manifest will have no explicit `new` site. Deleting it can silently drop event processing. **Find Usages** does not replace framework loading tests, config audits, and understanding runtime registration tools.

### 11.3. "Merge All Classes to Reduce Complexity"

If several classes isolate policies, repositories, notification adapters, and use-case orchestration, merging them can create **Large Class** or **Feature Envy**. Removing a low-value structure then turns into **destroying valuable responsibility boundaries**.

**KISS** aims for ease of reasoning, not fewest classes. **YAGNI** argues against unneeded extensions, not against existing validation, tests, transactions, or integrations. **DRY** encourages one source per decision, not cramming steps with different responsibilities into a single class.

## 12. Metrics That Help Monitor Without Replacing Judgment

| Evidence / Metric | Hint | Limitation |
| --- | --- | --- |
| **Class count, indirection layers, call-chain depth** | Spots code passing through multiple decision-free layers. | An adapter layer may be needed for a clear contract. |
| **LOC, method/field counts** | Finds Lazy Class or forwarding-only candidates. | A one-method class can still be a vital extension point. |
| **Fan-in / fan-out** | Gauges how many callers and dependencies may be impacted. | Misses reflection, plugins, and out-of-repo clients. |
| **Change history / co-change** | Spots wrappers and wrapped classes changing together solely for signatures. | Co-change from releases or formatting does not prove redundancy. |
| **Coverage and contract tests** | Records which behaviors are verified. | Green tests do not prove out-of-repo APIs are unbroken. |
| **Mock / DI binding count** | Reveals excessive useless abstractions or purposeful seams. | Many mocks can result from a sound I/O-separated architecture. |
| **Time to implement a requirement** | Compares comprehension, edit, and testing cost before/after. | Influenced by team experience and requirement complexity. |
| **Production telemetry** | Shows API/extension usage within a measurement window. | Misses offline clients, rare batch jobs, and other environments. |

Example **expected** evaluation table for Option A in section 5:

| Criterion | Before | Expected After |
| --- | --- | --- |
| Classes traversed when quoting fee | Checkout → Facade → Policy. | Checkout → Policy. |
| Where fee policy is decided | One policy implementation. | Still one policy implementation. |
| Swap point | Policy interface and facade. | Policy interface, without internal facade. |
| Edit sites when formula changes | Policy; possibly wrapper on signature changes. | Policy; callers less affected if contract stays stable. |
| New risk | Callers may depend on facade. | Must prove all required callers/wiring migrated. |
| Monetary / order behavior | Per illustrative rules. | Must stay identical via tests. |

These are **criteria to verify**, not measurements from a specific codebase. Never declare a refactoring successful just because call depth dropped by one layer if instrumentation disappeared or public APIs broke.

## 13. Easily Misdiagnosed Situations in Code Review

### Scenario A — A One-Method Adapter

**Observation:** **ErpCustomerAdapter** has one method converting internal request types to an ERP schema; only one production ERP exists.

**Diagnosis:** few methods yet a valuable integration boundary. Removing the adapter forces multiple callers to know ERP error codes and schemas; vendor changes could cause Shotgun Surgery. Verify contract tests, dependency graph, and API change history before merging.

### Scenario B — Internal Facade Only Forwarding

**Observation:** **CartTotalFacade.getTotal** only calls **CartTotalPolicy.calculate**; all internal callers can access the policy, with no separate DI token or side effects.

**Diagnosis:** reasonable **Remove Middle Man** candidate. Check all callers, migrate incrementally, test discount/tax cases, and remove the facade once no contract remains to protect. Do not move pricing logic into callers.

### Scenario C — Interface With One Implementation Yet Faked in Tests

**Observation:** **Clock** has only **SystemClock** in production; refund-window tests use **FakeClock** to verify the 24-hour cutoff.

**Diagnosis:** the swap boundary still creates value. You can keep the interface or switch to an injectable function if appropriate, yet losing time control makes tests harder and flakier.

### Scenario D — Factory Invoked via Configuration

**Observation:** no direct callers of **PaymentPluginFactory** exist, yet runtime config selects plugins by key. A PR proposes deleting it because the IDE reports "unused."

**Diagnosis:** inspect composition root, registries, manifests, and environment smoke tests. If the factory is truly a hook, deleting it breaks plugin loading. IDE evidence alone is insufficient.

### Scenario E — Compatibility Shim Past Its Lifecycle?

**Observation:** an SDK still has **OldBillingClient** merely calling **NewBillingClient**. Unused internally; partners may still have old versions installed.

**Diagnosis:** low-logic class with compatibility value. Remove only per semver policy, deprecation period, and evidence about supported consumers; do not delete via an internal PR lacking a release plan.

### Scenario F — Thin Class Carrying a Transaction Boundary

**Observation:** **CompleteEnrollmentHandler** calls just a few services, yet the framework manages transactions and authorization on it.

**Diagnosis:** deleting the handler could drop transactions/authorization even though methods look like pass-through. Inspect decorators/configs, failure tests, and use-case boundaries. If simplifying, transfer those duties explicitly rather than merely moving code.

### Scenario G — Auto-Generated Wrappers

**Observation:** hundreds of tiny classes generated from an RPC schema. They hold little logic and repeat syntax.

**Diagnosis:** update or replace the generator/schema if needed; do not delete generated files manually. Callers may depend on regenerated code, type names, or serialization structure. Use contract tests and inspect the code-generation workflow.

### Scenario H — Deleting a Facade Exposes DB Details to Controllers

**Observation:** an **OrderRepositoryFacade** looked like pass-through yet was the only place hiding the ORM. After removal, controllers call **orm.entityManager.find** directly in many places.

**Diagnosis:** rename and clarify the repository boundary rather than eliminating persistence isolation just to drop one class. When the ORM changes or a unified query policy is needed, coupling rises. This serves as counter-evidence to the "redundant facade" hypothesis.

## 14. Self-Check Exercises

### Exercise 1 — Is One Line of Code Worth a Class?

~~~typescript
class AddService {
  add(a: number, b: number): number {
    return a + b;
  }
}
~~~

The class is used in one place, with no contract, state, DI, mocks, or external callers.

**Question:** How would you decide?

**Hint:** This is a candidate to remove the class or use a pure function, since no independent responsibility appears. Before deleting, still check imports/callers, tests, and the domain meaning of the addition; if it is actually unit-aware monetary addition, the solution may call for a value object or policy rather than casual inlining.

### Exercise 2 — One Interface, Two Fakes in Tests

An application has **NotificationSender** with one production SMTP implementation. Unit tests use a success fake and a failure fake to test retries.

**Question:** Is having one production implementation enough grounds to delete the interface?

**Hint:** No. The interface maintains a test seam and isolates I/O. You can refine the contract if overly broad, while keeping the ability to simulate errors and preventing SMTP dependencies from leaking into business logic.

### Exercise 3 — No Callers Found, Yet the Class Has a Decorator

**NightlyReconciliationJob** is never called from business source code. It is registered via a scheduler decorator.

**Question:** What does "Find Usages = 0" tell you?

**Hint:** Only that no static caller was found in the searched scope. Check scheduler registration, job name/config, runtime smoke tests, and run schedules; deleting wrongly can silently drop reconciliation processing.

### Exercise 4 — Deleting a Class Increased Coupling

A 30-line wrapper was removed, causing 12 callers to import **VendorPaymentSdk** directly and map error codes themselves.

**Question:** Did the refactoring truly reduce change cost?

**Hint:** Unlikely; the wrapper may have been an anti-leak adapter for the vendor. When the SDK changes error codes, multiple places need edits. Keep or improve a centralized port/adapter, measuring change risk rather than class count.

### Exercise 5 — A Forwarding Public Facade

A package exports **LegacyOrdersFacade**, which partners use. Internally, code has migrated to a new interface.

**Question:** Can the class be deleted immediately in a patch release?

**Hint:** Not while compatibility commitments and supported consumers remain. Check versioning policy, deprecation notices, consumer contracts, migration status, and retirement timing. Zero internal use does not mean zero public API use.

### Exercise 6 — Extension Point or Imaginary Architecture?

A project has a single fixed tax calculation with no multi-country needs, yet has **TaxPolicyRegistry**, **TaxPolicyFactory**, **TaxPolicyResolver**, and **DefaultTaxPolicyStrategy**. Every layer only forwards.

**Question:** What evidence might make you keep part of this structure?

**Hint:** Look for real policy variants, partner contracts, DI, lifecycles, test seams, or compatibility requirements. Otherwise, consider removing intermediate layers and keeping a single easily testable function/policy. Do not stuff tax logic into controllers just to cut class count.

### Exercise 7 — Transactions and Annotations

A 15-line **TransferHandler** calls **debit** then **credit**; the framework attaches transactions at the handler level.

**Question:** Should it be inlined into the controller and the handler deleted?

**Hint:** Not before proving the transaction boundary remains intact. If both operations must be atomic, inlining can break invariants on failure. Inspect runtime wiring, transaction tests, and access control before deciding.

### Exercise 8 — Two Differently Named Classes With One Responsibility?

**DomesticShippingFee** and **InternationalShippingFee** both implement **ShippingFeePolicy**, each with distinct rules operating in two markets.

**Question:** Should you delete the interface and merge everything because "there are only two implementations"?

**Hint:** The two policies are real variants with distinct conditions. You can keep the interface/strategy or use one policy with clear branching if simpler, yet evaluate coupling, tests, and change history. Implementation count alone cannot decide.

### Exercise 9 — Metrics Disappear After Refactoring

A **ShippingFeeFacade** proxy looked like pass-through, yet a **shipping.quote.latency** metric interceptor was attached to this class. After deletion, metrics stopped appearing.

**Question:** What was missing from the initial investigation hypothesis?

**Hint:** It missed checking out-of-body behavior and runtime instrumentation. Move metrics to the right boundary or keep the proxy, write tests/verify dashboards, and review operational observability requirements.

### Exercise 10 — Proving "No Consumers Remain"

The IDE finds no imports of **OldReportApi**; however, the package is published to external customers whose repositories you cannot access.

**Question:** Can you assert the class is no longer used?

**Hint:** No. You can only state no consumers were found within internal scope. Check support contracts, telemetry if available, deprecation notices, and versioning plans; without sufficient evidence, keep a compatibility shim or follow breaking-change procedures.

## 15. Template for Recording Keep-or-Remove Class Decisions

To ground code reviews in evidence, record these items briefly:

| Item | Question and Required Evidence |
| --- | --- |
| **Candidate** | Which class? Why suspected low-value: forwarding-only, little state, unused factory, or speculative extension? |
| **Current value** | What invariants, APIs, adapters, DI seams, lifecycles, transactions, caches, telemetry, or compatibility does it hold? |
| **Direct callers** | Are imports, `new` sites, method calls, subclasses, and calling modules verified? |
| **Dynamic users** | How were framework scans, DI tokens, registries, manifests, configs, jobs/events/CLIs, and generated code checked? |
| **Out-of-repo users** | Are there public exports, SDKs, plugin SPIs, other teams' consumers, or release contracts? Who confirmed? |
| **Confidence level** | Which scopes were checked; which scopes remain unknown or inaccessible? |
| **Extension points** | Are there active variants, test fakes, config-selected providers, or real vendor-swap risks? |
| **Design choice** | Keep, rename, Remove Middle Man, Inline Class, keep interface, convert to function, or compatibility shim? |
| **Dependency impact** | Who takes over old duties? Does it expose SDKs, private data, or introduce new coupling? |
| **Protective tests** | Which unit, contract, integration, DI startup, I/O failure, telemetry, API consumer, and regression tests must run? |
| **Success criteria** | Is a real change easier to understand/edit; are behavior and contracts preserved; is no new Shotgun Surgery introduced? |
| **Rollback/migration plan** | Can the shim be re-enabled, bindings reverted, or a compatible patch released if consumers are impacted? |

## Key Takeaways

- A short class, single method, or single implementation **does not prove it is low value**. Look for real **responsibilities, invariants, extension points, and contracts**.
- **Callers are more than direct call lines.** DI, plugins, frameworks, reflection, configs, generated code, public APIs, and out-of-repo clients can depend on a class missed by static search.
- **Removing a Middle Man** makes sense when it only forwards and carries no responsibility; yet **interfaces/adapters** may stay if they serve as valuable swap boundaries or I/O isolation.
- **Deleting a public class is a compatibility decision**, not merely an internal refactoring. Deprecation, versioning, and migration may be required instead of immediate removal.
- **Behavioral tests and contract tests complement one another.** Green unit tests do not prove runtime wiring, plugins, transactions, or out-of-repo APIs still work.
- **Evaluate with real change scenarios**, not only class counts, LOC, or call-chain depth. If removing a class spreads policies or vendor dependencies across many callers, deletion can create worse code smells.

Before removing a class, force the "this class is unnecessary" hypothesis past two questions: **"What boundary or extension point would be lost?"** and **"Who depends on this class, including callers invisible in source code?"** Only when answered with evidence and protected behavior does simplification truly reduce maintenance cost rather than merely making class diagrams look tidier.

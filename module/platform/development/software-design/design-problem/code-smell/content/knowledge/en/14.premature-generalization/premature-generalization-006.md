# Preserving Extensibility When Concrete Constraints and Evidence of Need Exist

A class with only one implementation that is surrounded by an interface, registry, factory, plugin loader, numerous configurations, and fallback branches for "what might happen later" is a candidate for **Premature Generalization**. Such designs often force readers to spend significant effort tracing a simple flow. However, fixing things under the slogan **"unused means delete everything"** can also be dangerous: an extension point with no callers in the repository may still be a contract with plugins, published libraries, or external partners.

This lesson belongs to the **Premature Generalization** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Its goal is to distinguish abstractions serving only future assumptions from **extensibility that must be maintained due to verified constraints or demand**, thereby selecting refactorings based on context, tests, and metrics. This mindset connects to code smells like **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**: neither adding classes nor deleting interfaces automatically yields better design.

## 1. What Is Premature Generalization a Sign Of?

**Premature Generalization**, also referred to in many contexts as **Speculative Generality**, appears when an architecture is made more flexible and generic than current requirements justify. Designers add indirection layers, optional parameters, interfaces, callbacks, registration mechanisms, and substitutability without showing who needs them, what concrete change will happen, or what constraint must be satisfied.

Common manifestations:

- An interface has one implementation and no caller needing substitution, yet is accompanied by multiple factories, registries, and adapters.
- A method accepts flags like **useLegacyMode**, **futureMode**, **enableStrategyB**, with no specifications for those branches.
- A *base class* defines many protected hooks with no supported subclasses or extension contract.
- A plugin mechanism is built before plugins, plugin formats, or deployment lifecycles are agreed upon.
- A "generic engine" replaces three simple calculations with a hard-to-test configuration interpreter.
- An entire inheritance tree is created in anticipation of multiple product types when requirements currently have only one variant.

The issue is not necessarily the number of classes. **Cognitive cost, coupling, unclear contracts, and change risk** are what must be measured. A small interface with a single implementation can still be completely reasonable if it is a published integration contract, a clearly required test seam, or an architecturally protected dependency boundary.

### YAGNI Does Not Mean Ignoring All Extensibility

**YAGNI — You Aren't Gonna Need It** advises against building features based on unproven demand. The right application is **deferring unnecessary decisions**, not rejecting committed constraints.

For example, if a system has already published a **ShippingPolicy** interface and a partner provides its own implementation, that is a **present** need, even if the main repository holds only one default implementation. Deleting the interface to "follow YAGNI" would break contracts or force the partner onto the default policy.

## 2. Distinguishing Grounded Extensibility from Imaginary Buffering

Before deciding to keep or remove an extension point, determine **who uses it, why it is needed, and what breaks if it is removed**.

| Signal | Explanation | Decision Tendency |
| --- | --- | --- |
| Real consumers/plugins actively use the extension API | The extension point is an active contract | **Keep** or establish a compatible migration plan |
| Interface is part of a public SDK with support commitments | External-repo dependencies exist despite no static callers visible | Do not delete just because the IDE reports unused |
| Two valid implementations must coexist per tenant, region, or environment | Substitution demand is confirmed | Keep minimal variation point, test both |
| Integration terms or operational needs require swapping implementations | Concrete constraint with an owner | Keep necessary part; record source and scope |
| Approved roadmap with clear acceptance criteria, timeline, and resources | Upcoming demand has basis, though cost must still be weighed | Can reserve a small seam; avoid building a full framework early |
| "We might add 10 providers later" without specification | Vague prediction | Prefer simple implementation, extend when demand arrives |
| Built factory + registry + reflection for one internal choice | Likely redundant indirection | Verify before simplifying |
| Tests mock an interface, yet production has one implementation | May be a testing convenience, insufficient to prove a business boundary | Check whether dependency can use a simple fake without frameworks |

**One implementation is not enough to prove an interface redundant**, just as **two implementations do not prove an abstraction right**. Two implementations may only differ temporarily, lack a shared contract, or belong on separate business boundaries rather than forced behind one interface.

### Three Levels of Evidence

1. **Already in use:** real consumers, released contracts, deployed plugins, config data, or runtime lookups point to the extension point.
2. **Already committed:** concrete approved requirements, signed integrations, or architectural/operational constraints the design must meet; verify owners and scope.
3. **Pure speculation:** a desire to "be easy to extend," scenario-less predictions, or a design-pattern exercise.

The third level rarely justifies complex mechanisms. The second does not automatically justify every layer of generalization; implement **the smallest piece sufficient to satisfy the constraint**. The first usually compels treating compatibility as something to protect while refactoring.

## 3. Extend What, Where, and Under Which Contract?

An **extension point** is a location where the system allows supplying or replacing part of a behavior without directly modifying the core. It can be:

- **Interface or dependency injection:** callers pass implementations of policies, repositories, or payment gateways.
- **Callback/hook:** a library invokes a consumer-registered function at a committed lifecycle point.
- **Plugin registry:** the system loads processors by identifier, metadata, or configuration.
- **Template method/subclass hook:** subclasses override a method during execution.
- **Strategy/policy:** selecting a rule that has multiple valid variants.
- **Versioned schema/adapter:** supporting legacy consumers or data during transitions.

When keeping an extension point, preserve not just **the interface name** but also the contract consumers rely on:

| Aspect | Verification Question |
| --- | --- |
| **Callability** | Are constructor, method names, parameters, types, visibility, and exports preserved? |
| **Invocation timing** | Before/after which step does the hook run, once or repeatedly, sync or async? |
| **Inputs** | Are the exact object, normalized data, units, and promised value ranges passed? |
| **Outputs** | Is the return value forwarded or transformed; does rounding/formatting change? |
| **Errors** | Are plugin exceptions/rejections propagated, mapped to error codes, or swallowed? |
| **Lifecycle** | Is the implementation shared, per-request, or recreated per call? |
| **Order/side effects** | Are hook call order, database writes, events, and retries preserved? |
| **Runtime compatibility** | Do plugins look up names via reflection/strings, metadata, ABI, or serializers? |

For example, keeping an interface while replacing **this.policy.quote(order)** with the default formula means **the extension point has been deleted behaviorally**, even though TypeScript still compiles.

## 4. TypeScript Example: Remove an Unnecessary Registry, Keep a Policy with Real Consumers

Suppose a shipping-fee module publishes **ShippingQuoteService**. Callers can use the default policy or **pass a custom ShippingPolicy** via the constructor. A partner customer already integrates an implementation sharing the same contract; the main repository does not contain the partner's source code.

Meanwhile, internally the module also includes **PolicyRegistry** storing a map under the string key **"active"** even though every instance holds exactly one policy and there is no public API to register more. The team wants to reduce premature generalization **without breaking the seam used by consumers**.

### 4.1. Confirmed Illustrative Contract

To focus on the architectural issue, assume:

1. **ShippingOrder** has **subtotalVnd** as a non-negative safe integer and **zone** in **"CITY" | "REMOTE"**. These are preconditions of the example; do not invent new validation during refactoring.
2. **new ShippingQuoteService()** uses the default policy.
3. **new ShippingQuoteService(customPolicy)** uses the caller-supplied policy; this is the public API used by real consumers.
4. **quote(order)** calls **quote** on the selected policy **exactly once**, passing **the same input object**, and returning its exact value.
5. If the custom policy throws an error, the error propagates to the caller; the service does not fall back to the default.
6. The default policy returns **0** for CITY orders totaling **500,000 VND or more**; otherwise the fee is **30,000 VND** in CITY and **55,000 VND** in REMOTE.
7. There is no public API to swap policies after construction, and the internal registry is not accessed via reflection or external systems.

**The numbers and policies are hypothetical examples.** What matters preserving is the policy contract, not the specific tariff. In a real system, evidence about plugins must come from SDK docs, integration tests, partners, and product owners.

### 4.2. Before: An Internal Registry Managing Only One Policy

~~~ts
export type ShippingOrder = Readonly<{
  subtotalVnd: number;
  zone: "CITY" | "REMOTE";
}>;

export interface ShippingPolicy {
  quote(order: ShippingOrder): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}

// Internal: only uses the "active" key, no external registration API.
class PolicyRegistry {
  private readonly policies = new Map<string, ShippingPolicy>();

  register(name: string, policy: ShippingPolicy): void {
    this.policies.set(name, policy);
  }

  resolve(name: string): ShippingPolicy {
    const policy = this.policies.get(name);
    if (!policy) throw new Error("UNKNOWN_SHIPPING_POLICY");
    return policy;
  }
}

export class ShippingQuoteService {
  private readonly registry = new PolicyRegistry();

  constructor(policy: ShippingPolicy = new StandardShippingPolicy()) {
    this.registry.register("active", policy);
  }

  quote(order: ShippingOrder): number {
    return this.registry.resolve("active").quote(order);
  }
}
~~~

**ShippingPolicy** is a public boundary with active users. Conversely, **PolicyRegistry** holds only one fixed key and no consumer needs name-based multi-policy lookup. If the assumptions in 4.1 hold, the registry class adds a map, two register/lookup operations, and an unreachable error type on valid paths without offering needed capability.

### 4.3. Wrong "Cleanup": Also Removing Policy Injection

~~~ts
// DO NOT apply if constructor accepting ShippingPolicy is a public contract.
export class ShippingQuoteService {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}
~~~

This version has fewer components, yet **removed constructor injection and ignored the partner's policy**. TypeScript consumers calling **new ShippingQuoteService(customPolicy)** will hit type errors; JavaScript callers may pass an extra argument silently ignored and receive wrong default fees. Removing the interface can break compiled packages/plugins or publicly exported types.

This is **not** behavior-preserving refactoring under the contract in section 4.1.

### 4.4. After: Keep the Right Seam, Drop the Valueless Layer

The code below is a complete version preserving public types and the default policy as before:

~~~ts
export type ShippingOrder = Readonly<{
  subtotalVnd: number;
  zone: "CITY" | "REMOTE";
}>;

export interface ShippingPolicy {
  quote(order: ShippingOrder): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(order: ShippingOrder): number {
    if (order.zone === "CITY" && order.subtotalVnd >= 500_000) {
      return 0;
    }
    return order.zone === "REMOTE" ? 55_000 : 30_000;
  }
}

export class ShippingQuoteService {
  constructor(
    private readonly policy: ShippingPolicy = new StandardShippingPolicy()
  ) {}

  quote(order: ShippingOrder): number {
    return this.policy.quote(order);
  }
}
~~~

**PolicyRegistry** and its name map were removed because the system has no scenario using multiple policies on the same instance. Yet **ShippingPolicy**, the constructor, and delegation are preserved.

| Before | After | Does Contract Change? |
| --- | --- | --- |
| No-arg constructor uses default policy | Preserved | No, within the stated input domain |
| Constructor accepts custom policy | Preserved | No |
| Registry stores one policy under **"active"** | Direct **policy** field | Private structural change only if registry has no dynamic consumers |
| **quote** looks up registry then calls policy | **quote** calls policy directly | Still calls once, preserves object identity and errors |
| **ShippingPolicy.quote** implementable by partners | Preserved | No |

Do not infer from this example that every registry is redundant. When you genuinely must load multiple implementations by name from config, manage plugin lifecycles, or swap policies at runtime, a registry can be essential—and then its load/selection contract must be kept and tested properly.

### 4.5. Tests Protecting Real Requirements, Not Just the Default Implementation

A **Vitest** example at the public boundary—the same suite can run against both pre- and post-refactoring versions:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingQuoteService,
  type ShippingOrder,
  type ShippingPolicy,
} from "./shipping";

describe("ShippingQuoteService contract", () => {
  it("preserves default fees at and near the threshold", () => {
    const service = new ShippingQuoteService();

    expect(service.quote({
      subtotalVnd: 499_999,
      zone: "CITY",
    })).toBe(30_000);
    expect(service.quote({
      subtotalVnd: 500_000,
      zone: "CITY",
    })).toBe(0);
    expect(service.quote({
      subtotalVnd: 500_001,
      zone: "CITY",
    })).toBe(0);
    expect(service.quote({
      subtotalVnd: 700_000,
      zone: "REMOTE",
    })).toBe(55_000);
  });

  it("continues invoking custom policy exactly once", () => {
    const seen: ShippingOrder[] = [];
    const partnerPolicy: ShippingPolicy = {
      quote(order) {
        seen.push(order);
        return order.zone === "REMOTE" ? 18_000 : 2_000;
      },
    };
    const input = Object.freeze({
      subtotalVnd: 700_000,
      zone: "REMOTE" as const,
    });
    const service = new ShippingQuoteService(partnerPolicy);

    expect(service.quote(input)).toBe(18_000);
    expect(seen).toHaveLength(1);
    expect(seen[0]).toBe(input);
  });

  it("does not swallow errors from custom policy", () => {
    const failure = new Error("PARTNER_POLICY_UNAVAILABLE");
    const policy: ShippingPolicy = {
      quote() {
        throw failure;
      },
    };
    const service = new ShippingQuoteService(policy);

    expect(() => service.quote({
      subtotalVnd: 100_000,
      zone: "CITY",
    })).toThrow(failure);
  });
});
~~~

The first test protects default behavior. **The next two tests prove the real value of the extension point**: the custom policy must be invoked, passed the exact reference once, and its errors propagated. Testing only the default allows the broken "cleanup" in 4.3 to appear green while breaking partner integrations.

This is an illustrative example; the lesson does not claim to have executed tests in a live project. For SDKs with external-repo consumers, add **contract/integration tests** for published packages, dynamically loaded plugins, and supported versions.

## 5. Diagnosing Extensibility: What Must Stay, What Can Be Simplified?

Analyze **layer by responsibility**, rather than judging the whole system as "over-generalized" or "lacking extensibility" by feel.

~~~text
      Real Consumer / Plugin
                |
                v
       Public ShippingPolicy
                |
                v
       ShippingQuoteService
                |
       +--------+--------+
       |                 |
  Default policy     Partner policy
       |
    (no name-based registry needed
     if each instance chooses one)
~~~

For each component, ask:

1. **Who calls or configures it?** Check consumers both inside and outside the repository, SDKs, config files, stored data, and runtime plugins.
2. **What is the extensibility need?** Swap an algorithm, select per tenant, add providers, configure at runtime, or just mock in tests?
3. **At what level is the variation point needed?** Constructor injection, a callback function, or a plugin registry with lifecycle? Choose the smallest level sufficient.
4. **Can a shared contract be defined?** Do implementations truly share preconditions, postconditions, and error expectations?
5. **When do parts change together?** If adding a new provider always forces editing dispatchers across modules, an abstraction may be needed; if no variants exist, it may not yet be needed.
6. **How does removing the component affect things?** Only private structure, or must consumers change how they call, pass data, or receive callbacks?

**Be cautious with dynamically used extension points:** a method may not appear in the call graph because it is loaded via string names, annotations, reflection, or dependency injection. Lacking static references is not definitive proof of redundancy.

## 6. When Evidence Is a Constraint, Document the Concrete Constraint

Saying "to make swapping providers easy later" is insufficient. A verifiable note should state:

| Information Field | Question | Hypothetical Example |
| --- | --- | --- |
| **Scope** | Which API/module/version applies? | Shipping SDK v1 has constructor accepting policy |
| **Consumers** | Who needs the extension point? | A partner integrating a custom policy |
| **Behavior** | Which contract must hold? | Invoke policy once, preserve input and result |
| **Source** | Who and which document confirms it? | SDK contract tests, approved integration spec |
| **Revisit condition** | When can it be removed or narrowed? | When no SDK version supports custom policy and migration completes |
| **Removal risk** | What specific failure occurs? | Partner fee calculated with default despite passing custom policy |

In real documentation, **never invent contract numbers, issue paths, versions, or consumer counts**. If only verbal accounts exist without hard evidence, mark as unverified and contact the integration owner.

### Keep Comments Explaining "Why," Not a Redundant Documentation System

~~~ts
/**
 * Preserves constructor accepting ShippingPolicy: SDK still supports
 * consumers supplying custom policies.
 * Link the actual spec and contract tests in real projects.
 * Change only when support scope is intentionally updated.
 */
export class ShippingQuoteService {
  // ...
}
~~~

The comment states **why the seam exists**; it does not justify surrounding factories, registries, or generic interfaces. When support scope changes, update docs and tests together.

## 7. Concrete Needs Do Not Automatically Demand Large Architectures

A requirement like "support two payment providers" may call for separating algorithms in the right place, yet does not automatically require hot-reloading plugins, scripting engines, rule-management dashboards, and ten factory layers. Choose **the minimum flexibility sufficient to meet known changes**.

| Verified Need | Small Option That May Suffice | When Is a Larger Mechanism Needed? |
| --- | --- | --- |
| A function needs calculation swapped in tests or between two implementations | Pass a callback or simple strategy | When implementations must be discovered/loaded independently at runtime |
| Service uses two fixed providers selected by startup config | Constructor injection or small factory | When providers are added/removed by external plugins without core releases |
| Supporting two API versions with different data shapes | Versioned adapter, explicit mapper | When many versions and complex negotiated capabilities exist |
| External consumers need to customize a committed step | Hook with documented signature and lifecycle | When plugins need isolation, security, dependency, and lifecycle management |
| Feature anticipated but no requirement yet | Clear design with separated responsibilities easy to edit later | When concrete contracts/events exist and deferral cost is measured |

No rule like "wait until the third implementation before creating an interface" holds in every case. If from day one a consumer has contractual permission to swap implementations, an interface can be necessary even when the core module has one implementation. Conversely, three similarly shaped functions representing three independent policies should not be forced under one base class.

### 7.1. OCP and YAGNI Are Not Absolute Opposites

The **Open/Closed Principle (OCP)** encourages components that can be extended without editing the core when **the right kind of change** occurs. It does not demand anticipating every future variant.

Proper application means: identify the **real axis of variation** (e.g., partner policies), place a seam right along that axis, and keep the rest simple. YAGNI prevents creating mechanisms for unjustified axes of variation; OCP guides how to design verified variation points.

### 7.2. Do Not Use "Enables Test Mocks" as the Sole Argument

Making dependencies easy to mock can be a benefit, especially for I/O or external boundaries. Yet if a pure calculation only needs input/output testing, adding an interface, fake factory, and registry just to increase mock counts usually overcomplicates the design.

Testing needs are **part of the evidence**; evaluate the isolation genuinely required, the bugs you want to catch, and the abstraction cost. Do not hide every method behind an interface merely to test a single implementation.

## 8. Spotting Signs of "Too Early" in Existing Code

Practical diagnostic questions:

- How many implementations **are actively used and supported**, including outside the repository?
- Which extension points merely carry names like **future**, **generic**, **base**, **default**, **strategy** with no concrete business decision?
- Must callers pass bulky objects/configs where practically only one option is valid?
- Are there enums/control flags for unrequested branches that still must be tested and maintained?
- Must a small change traverse many delegation classes, registries, and factories?
- Does generic machinery leak framework details into the domain, increase coupling, or obscure invariants?
- If one layer is removed, do public contracts or plugin lifecycles change?
- Is there evidence a concrete variant will appear within the current decision horizon, or is it just an assumption?

### Useful Measurements

| Metric / Observation | What It Can Indicate | Limitations |
| --- | --- | --- |
| Intermediate classes on one call path | Flow comprehension and debugging cost | A few adapter layers are needed at system boundaries |
| Real implementations actually used | Degree of variation currently present | Not seeing external-repo plugins does not mean none exist |
| Config flags/branches with no consumers | Experimentation and maintenance cost | Some flags exist for rollback or contractual compliance |
| Time to add a requested variant | Actual ease of extensibility | Must compare equivalent requirements, not guess by feel |
| Changes propagating across modules | Coupling and Shotgun Surgery risk | Valid cross-layer requirements still edit multiple files |
| Regression bugs and mock-heavy test setup | Operational cost of abstractions | High coverage does not prove generalization is useful |
| Usage frequency of hooks, plugins, adapters | Real runtime demand | Instrumentation must cover representative scope and duration |

Optimizing for "fewest interfaces" is just as error-prone as optimizing for "most patterns." The proper yardstick is **maintenance cost and change risk within supported contract boundaries**.

## 9. Safe Simplification Process

### Step 1 — State a Falsifiable Hypothesis

For example:

> **PolicyRegistry** only stores one immutable policy per instance and is never called/looked up externally; replacing it with a direct field reduces indirection while preserving the **ShippingPolicy** contract.

Counter-hypothesis: the registry is loaded by a framework via reflection, or a configuration path swaps policies at runtime. If true, deleting the registry would break a supported feature.

### Step 2 — Verify Consumers and Responsibilities

Check public APIs/SDKs, adapters, docs, constructors, runtime configs, plugin registries, owner feedback, and deployment data. In open systems, never deduce "no callers" from **Find References** in one repository.

### Step 3 — Document Contracts and Baseline Tests

For valuable seams, test **real custom implementations or representative fakes**, verifying call counts/order, data, and errors. Default tests only verify default behavior, not that the extensibility contract still holds.

### Step 4 — Trim the Smallest Indirection Layer

Prefer removing **functionless private classes**, unused flags, or valueless factories while keeping public interfaces and supported APIs. Do not simultaneously change business policies, calculation rules, JSON schemas, or error propagation.

### Step 5 — Review Before/After Behavior

Compare constructors, public methods, runtime reflection/metadata, call ordering, object lifecycles, errors, and side effects. Run appropriate unit/contract/integration tests in the real project; with staged rollouts, test coexisting versions too.

### Step 6 — Record Rationale for Keeping Seams and Revisit Conditions

Documentation should state **who needs the seam, what behavior is promised, and when it may be re-evaluated**. Avoid comments like "do not delete this interface for the future"; that remains too vague.

### Step 7 — Evaluate Practical Benefits

Did simplification help readers trace logic faster, reduce coupling, eliminate unnecessary config/mocking, and lower small-change risk? If removing the registry merely creates equivalent wrapper layers elsewhere, no real improvement occurred.

## 10. Risks of Over-Removing Extension Points

**Breaking public APIs:** turning a strategy-accepting constructor into a zero-arg constructor causes compile errors for consumers, or silently ignores arguments in JavaScript.

**Ignoring custom behavior:** consumers still pass plugins, yet the core implementation never calls them, miscalculating fees, permissions, or custom business rules.

**Changing lifecycles:** a policy previously scoped per instance is now recreated on every call, altering caches, state, or statistics.

**Changing error paths:** falling back to the default policy when a plugin throws can hide integration failures and violate consumer contracts.

**Breaking dynamic loading:** a class, method name, or plugin ID may be resolved via config/reflective lookup with no static callers.

**Dropping legacy version support:** seemingly redundant adapters or legacy hooks may still serve older SDKs, historical data, or migration paths.

**Keeping extensions while dropping invariant guards:** custom policies must be invoked in proper scope; plugins should not interfere directly with transactions or security state if the contract only permits quoting fees.

**Note:** keeping an extension point with users does not mean preserving every accidental behavior of an old implementation forever. Contracts must be clearly defined; intentional changes require compatibility plans, announcements, and tests.

## 11. Relation to Other Code Smells

| Code Smell | How Can Premature Generalization Contribute? | How to Investigate |
| --- | --- | --- |
| **Long Method** | A "generic dispatcher" holding many flags and branches for nonexistent variants | Check whether branches have consumers, rules, and dedicated tests; consider separating real responsibilities |
| **Large Class** | A "UniversalManager" managing every provider, mode, registry, and configuration | Group by reason to change and invariants; keep only contracted interfaces |
| **Duplicate Code** | Two similar-looking variants prompt prematurely creating a base class | Verify shared policy origin vs. coincidental similarity; sometimes small duplication is safer than coupling |
| **Feature Envy** | Generic service deeply accesses data from many domain objects to cover every scenario | Re-examine data/rule ownership; consider Move Method where appropriate |
| **Shotgun Surgery** | Adding one provider requires editing enum, factory, registry, switch, and multiple adapters | Measure edit sites; if provider growth is real, pick a seam reducing spread instead of pre-building a framework |

The problem is not "which pattern is bad." **Strategy, Factory, Template Method, and Plugin** are all useful when serving a needed boundary. They become design smells when adding cost without protecting semantics, contracts, or evidence-backed change.

## 12. Practice Scenarios

### Scenario A — Single-Implementation Interface with an External SDK

A library publishes **TaxRule** for partners to compute regional taxes. Core source contains only **DefaultTaxRule**; maintainers want to delete the interface because the IDE reports no other implementations.

**Question:** Is there enough evidence to delete? What must you check?

**Hint:** No. Check the public SDK, external-repo consumers, version contracts, and runtime rule loading. If partners implement the interface, that is a present need. Tests must verify custom implementations still work, not just DefaultTaxRule.

### Scenario B — Ten-Layer Registry for One Choice

A single internal app has **PaymentAdapterFactoryRegistry**, **AdapterResolver**, **AdapterContext**, and **AdapterProvider**, yet always uses one hardcoded provider. There is no external config or public consumer; the team proposes simplifying to a constructor taking one dependency.

**Question:** When is this a reasonable refactoring? Must the entire interface tree be kept?

**Hint:** If proven there is no dynamic loading, no public API depending on it, and behavior is preserved, indirection layers can be removed. A constructor accepting the real dependency may suffice. Still test error paths, initialization, and call timing; do not change transactions or payment rules in the same step.

### Scenario C — Contracted Future Requirement

Product approved integrating a second carrier next quarter, with an interface specification and assigned owner. Code currently has one provider; a developer wants to immediately build a plugin engine loading JARs, per-tenant config, and hot-reload.

**Question:** Does demand evidence justify building the entire plugin engine?

**Hint:** There is real demand for a second provider, yet **the required flexibility level** still needs confirmation. Start with an adapter and interface suitable for two providers, using startup config to pick one. Hot-reload, sandboxing, and dynamic registries are justified only if specs demand them and costs warrant them.

### Scenario D — Default Tests All Green After "Cleanup"

After removing constructor injection, all unit tests for the default policy pass. However, a partner using **new ShippingQuoteService(customPolicy)** receives wrong fees.

**Question:** Which guarantee were the tests missing?

**Hint:** Missing contract tests for the extension point. Tests must pass a custom policy into the constructor, verify it is called once with the same input, and verify values and errors propagate; run integration tests with supported consumers.

### Scenario E — Keeping the Hook While Dropping the Callback

An internal framework called **beforeCommit()** so plugins could write audit logs. During refactoring, the interface and method name remained, yet the new flow stopped invoking the hook.

**Question:** Why does keeping the signature fail to preserve the contract?

**Hint:** Contracts cover timing, ordering, execution count, and side effects—not just signatures. Test real commit paths, audit plugins, and error handling. If removing the hook is desired, that is an intentional API/behavior change needing migration.

## 13. Checklist Before Keeping or Removing an Extension Point

1. **Need:** Which consumer or verified constraint does this extension point serve?
2. **Source:** Is there an API contract, SDK, approved issue, plugin data, or owner confirmation?
3. **Scope:** One or multiple real implementations; any outside the repository, dynamic config, or legacy versions?
4. **Variation point:** Which exact behavior must vary, and does it change at build, startup, or runtime?
5. **Cost:** Are there factories, registries, generic flags, callbacks, or middle classes protecting no known need?
6. **Contract:** Do callers rely on constructors, method names, call order, object identity, errors, or lifecycles?
7. **Testing:** Are custom implementations and integration/plugin runtime tested, or only the default case?
8. **Minimal option:** Would a callback, constructor injection, or small adapter satisfy the constraint without a large engine?
9. **Compatibility:** If deleting an interface, adapter, or hook, is there a deprecation/versioning plan and proof no required consumers remain?
10. **Effectiveness:** After the change, are responsibilities clearer and maintenance risks lower, or did only line/interface counts drop?

## Takeaways

- **Premature Generalization signals complexity built on speculative demand**, not that every single-implementation interface is redundant.
- **Keep extension points when consumers, contracts, or concrete constraints exist**, even when repository search tools show no usages.
- **Removing valueless indirection while protecting necessary seams** beats keeping an entire speculative framework or wiping out extensibility.
- **YAGNI and extensibility can reinforce each other:** defer unverified axes of variation; design minimally for confirmed axes.
- **Use public-boundary tests, contract/integration tests, change history, and maintenance metrics** to decide. Safe refactoring must preserve behavior consumers are entitled to rely on, not merely shorten code.

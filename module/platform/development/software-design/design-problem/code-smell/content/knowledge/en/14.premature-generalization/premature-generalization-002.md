# Detecting Extension Points Without Current Consumers or Demand

A development team builds a shipping fee quoting feature for **a single provider**. Instead of a fee calculation function, the system has an interface, an abstract class, a plugin registry, a factory keyed by provider name, and three reserved configurations. Every request goes through the exact same implementation. There is no second partner, no documentation on installing plugins, and no product requirement using those fallback branches.

Such a structure can be a sign of **Premature Generalization**, also known as a form of **Speculative Generality**: a design that pays the cost for changes that *might happen* in the future before there is strong enough evidence that those capabilities need to exist. The suspicious part is not the number of interfaces or classes, but **an extension point that has no users and protects no actual boundary**.

However, an interface with exactly one implementation **is not automatically wrong**. It might protect a contract published to another team, isolate an external payment gateway, enforce a security boundary, or decouple independent change lifecycles. This lesson in the **Premature Generalization** chapter guides you on how to verify both possibilities using context, actual call sites, tests, change history, and maintenance costs—then decide whether to **keep, simplify, or remove the extension point** rather than refactoring mechanically.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **extension points**—such as interfaces, strategies, plugin registries, factories, callbacks, hooks, or variant configurations—that have no confirmed consumers.
2. Distinguish **designing for existing demand** from **designing ahead for unproven possibilities**, and distinguish **not seeing consumers** from **being certain there are no consumers**.
3. Gather evidence from call sites, dependency injection, runtime registration, external contracts, tests, change history, and product requirements.
4. Estimate the cost of a premature abstraction and choose an appropriate simplification such as **Collapse Hierarchy**, **Inline Class**, **Remove Middle Man**, or replacing a registry with a named function.
5. Preserve behavior, errors, side effects, and compatibility when removing an extension layer, while knowing when **not to delete yet**.

## 1. What Is an Extension Point?

An **extension point** is a design location that allows adding a behavioral variant or a new component without modifying much existing code. For example:

- Interface **ShippingFeeCalculator** for multiple fee calculation methods.
- Registry **registerProvider(code, implementation)** to load plugins.
- Factory **createExporter(format)** for multiple output types.
- An abstract base class with **override** methods intended for extension.
- A generic framework with many type parameters and configuration callbacks.
- Event hook **onBeforeApprove** for consumer customization.
- A feature flag for an alternative algorithm.
- A public adapter/port for multiple external providers.

An extension point **can be very valuable** when there are active variants, compatibility requirements, external customers, or confirmed swappability. It becomes a candidate for premature generalization when:

1. The structure is built for variants that do not exist or appear only in vague assumptions.
2. All real execution paths use the exact same behavior.
3. The extension point adds indirection steps, state, or configuration without reducing actual change costs.
4. The team must maintain APIs and tests for cases that have no users.

**Key question:** "If we delete this extension point tomorrow, which existing requirement, consumer, or contract would break?" The answer must rest on evidence, not merely looking at a directory tree.

### 1.1. Commonly Suspected Forms

| Sign in Code | Hypothesis | What Must Be Verified? |
| --- | --- | --- |
| An interface has one implementation. | May just be a reserved intermediate layer. | Does the interface protect a port, module boundary, or external contract? |
| An abstract class has no concrete subclasses. | May be an unused abstraction. | Are plugins loaded dynamically or subclassed in another package? |
| A factory has one branch that is always called. | Could be replaced by a direct function. | Does the factory manage lifecycle, dependencies, or real configuration? |
| A registry takes plugin names but registers only one name. | May be simulating a nonexistent plugin system. | Is runtime registration happening elsewhere, including outside the repository? |
| Multiple hooks exist without handlers. | May be extension points without consumers. | Do the hooks belong to an SDK, public API, or stable protocol? |
| A feature flag always enables one branch. | May be an expired experimental flag. | Is there an ongoing rollout, rollback plan, special customer, or flag removal schedule? |
| A generic type has many parameters with only one concrete type used. | May be complicating the API for future possibilities. | Is there a public library commitment or type-level invariant to protect? |

**Having one implementation** or **no overrides in the viewed source** is only a *signal*, not final proof. Plugins may live outside the codebase, be loaded via configuration, or be used by partners invisible to static reference search.

## 2. Why Does Premature Generalization Increase Maintenance Cost?

Suppose a reader simply wants to know "how is the shipping fee calculated?" When the system has multiple reserved layers, they have to trace through:

~~~text
Controller
    ↓
ShippingFeeService
    ↓
ShippingFeeProviderFactory
    ↓
ShippingFeeRegistry
    ↓
ShippingFeeCalculator interface
    ↓
StandardShippingFeeCalculator
    ↓
Actual formula
~~~

Even though production always has only one calculator, the reader still has to look up implementations, registration rules, fallback possibilities, and configuration combinations. Adding one level of indirection can be reasonable; **multiple steps serving no confirmed need** increase comprehension overhead.

Common costs include:

- **Cognitive cost:** many concepts to understand before reaching the actual behavior.
- **Change cost:** modifying a small calculation requires updating interfaces, adapters, factories, or configs if they are coupled.
- **Testing cost:** adding configuration branches, mocks, registrations, and error cases for nonexistent variants.
- **Contract cost:** if an abstraction is exposed publicly too early, renaming or narrowing it later becomes difficult because consumers now exist.
- **Design cost:** guessing future axes of variation freezes the system around a model that does not match real needs.

However, **abstraction cost cannot be measured merely by class count**. A small adapter isolating a payment service can reduce coupling significantly. The issue is not "having many classes," but **whether unproven benefits justify the maintenance burden**.

## 3. Running Example: A Delivery Fee System with Only One Provider

Assume the confirmed problem statement:

- The product currently supports **one standard delivery fee calculation**.
- Users enter **distanceKm** as a finite number in the range **0–10,000 km**.
- Base fee **20,000 VND**, plus **2,500 VND per km rounded up**.
- Within the current scope, there is no partner request for fee plugins and no second fee channel.
- Legacy callers pass provider code **STANDARD**; other codes must be rejected.

This is an **illustrative context**, not a real product tariff. Money is represented in integer VND; the input domain is bounded so calculations in the example stay within the safe integer range.

### 3.1. The Prematurely Generalized Version

~~~typescript
type ShippingInput = Readonly<{
  distanceKm: number;
}>;

function assertValidShippingInput(input: ShippingInput): void {
  if (
    !Number.isFinite(input.distanceKm) ||
    input.distanceKm < 0 ||
    input.distanceKm > 10_000
  ) {
    throw new RangeError("INVALID_DISTANCE_KM");
  }
}

interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

class StandardShippingFeeCalculator
  implements ShippingFeeCalculator {
  calculate(input: ShippingInput): number {
    assertValidShippingInput(input);
    return 20_000 + Math.ceil(input.distanceKm) * 2_500;
  }
}

class ShippingFeeRegistry {
  private readonly calculators =
    new Map<string, ShippingFeeCalculator>();

  register(
    providerCode: string,
    calculator: ShippingFeeCalculator
  ): void {
    this.calculators.set(providerCode, calculator);
  }

  quote(
    providerCode: string,
    input: ShippingInput
  ): number {
    const calculator = this.calculators.get(providerCode);

    if (calculator === undefined) {
      throw new Error(
        "UNSUPPORTED_SHIPPING_PROVIDER: " + providerCode
      );
    }

    return calculator.calculate(input);
  }
}

const shippingFeeRegistry = new ShippingFeeRegistry();
shippingFeeRegistry.register(
  "STANDARD",
  new StandardShippingFeeCalculator()
);

function quoteShippingBefore(
  providerCode: string,
  input: ShippingInput
): number {
  return shippingFeeRegistry.quote(providerCode, input);
}
~~~

In the example, **ShippingFeeCalculator** has only one implementation, the registry has only **STANDARD** registered, and there is no valid execution path for another provider. Callers still have to go through the registry and interface to reach a single formula.

**Tentative conclusion:** the registry and interface *appear* to provide no extensibility currently in use. Yet before deleting them, sufficient evidence must be gathered about registration sites and external consumers. If a partner is allowed to call **register** at runtime, this is no longer a "single-provider" problem as assumed.

### 3.2. Concrete Costs in the Example

| Component | What Does It Currently Serve? | Questions to Ask Before Removing |
| --- | --- | --- |
| **ShippingFeeCalculator** | Standardizes the signature for implementations that might be added. | Is there a contract requiring calculator replacement or another module depending on the interface? |
| **StandardShippingFeeCalculator** | Holds the active fee calculation. | Does the class need to be kept to integrate with the existing dependency injection mechanism? |
| **ShippingFeeRegistry** | Looks up a calculator by code. | Does any consumer have permission to register additional codes at runtime? |
| **quoteShippingBefore** | Wraps the registry for callers. | Is this a public API whose signature must be preserved, or just an internal helper? |
| **assertValidShippingInput** | Protects the input invariant. | This is an actively used rule; it should not be removed just because the registry is deleted. |

Do not remove **assertValidShippingInput** merely because it is a separate function. It serves an **existing input contract**, unlike the registry serving an unproven extensibility capability.

## 4. Finding Evidence: What Does "No Consumer" Mean?

Having no consumer means **no confirmed valid path is found** using the designed extensibility capability, after examining source code, configuration, runtime, and external contracts within the scope of verification.

This is **different** from "the IDE found zero references." A registry can be invoked via reflection, module loaders, dependency injection, configuration, customer plugins, or API calls from another system.

### 4.1. Where to Look?

1. **Creation and registration sites:** how many implementations are actually instantiated and registered? Is there a registration path from configuration or externally?
2. **Call sites and dependency paths:** do direct callers use custom behavior, or always one fixed instance?
3. **Configuration branches and feature flags:** is a variant enabled in any environment, tenant, deployment region, or legacy version?
4. **Public contracts and SDKs:** are the interface, hook, event, or register method published to users outside the repository?
5. **Tests and examples:** do consumers only appear in tests, and do those tests protect a public contract or merely simulate a nonexistent variant?
6. **Requirement and change history:** has an approved requirement, delivery schedule, or incident ever forced adding a variant?
7. **Runtime observation:** can provider codes, plugin names, or hook invocation counts be collected in an appropriate scope?

**Finding no usage path** after a single search only proves the initial investigation was limited. For public libraries or plugin systems, always check **consumers outside the repository** before deleting.

### 4.2. Evidence Matrix

| Evidence | Suggests Extension Point Is Not Yet Needed | Suggests Keeping or Investigating Further |
| --- | --- | --- |
| Implementations | One internal class, no variant plans. | Multiple variants running across different environments. |
| Registry | Only registers STANDARD in all known initialization points. | External modules can register or load plugins via config. |
| Call sites | Every caller passes the constant STANDARD. | Callers pass provider by tenant or contracted request. |
| Contracts | API is only an internal helper, unpublished. | SDK, plugin contract, serialization, or external clients exist. |
| Requirements | Only remarks like "might add more later." | Clear acceptance criteria, owner, and target milestone exist. |
| Change history | Registry has never been used for another variant. | Multiple providers existed previously or a rollback plan is active. |
| Runtime | No provider other than STANDARD seen in an appropriate observation window. | Observation misses rarely used tenants, periodic jobs, or legacy environments. |

**Observing zero traffic does not automatically prove it is safe to delete.** For example, a quarterly plugin might not run within a 30-day window. You must understand usage cycles and the scope of observed data.

### 4.3. Asking the Right People the Right Questions

Instead of asking vaguely "is anyone using this?", ask specifically:

- Which customers or teams are **permitted** to install calculators outside the release?
- Which providers are **registered** in production, staging, and on-premise environments?
- Is there an API commitment for **register** or the **ShippingFeeCalculator** interface?
- Is there an **accepted** product requirement for a second provider, or is it still an idea?
- If we switch to a direct function, **who has to change how they integrate**?

The answers and related documentation form the basis for avoiding accidentally deleting a genuinely used extension point.

## 5. Simplifying the Design When Evidence Permits

Suppose it has been confirmed that every valid path only calculates the STANDARD fee, there are no external plugins, the registry is not part of a public contract, and there are no committed variants. Then, the **current behavior** can be kept in a clearly named function:

~~~typescript
function calculateStandardShippingFee(
  input: ShippingInput
): number {
  assertValidShippingInput(input);
  return 20_000 + Math.ceil(input.distanceKm) * 2_500;
}
~~~

The fee calculation is easy to find without tracing through an interface, registry, or factory. **Easy to change** does not necessarily mean **having a plugin structure ready**; often a small, pure, well-tested function allows safer changes.

### 5.1. If Callers Still Use the Old Signature, Keep a Compatibility Wrapper

A forwarding path can preserve error codes and signatures:

~~~typescript
function quoteShippingAfter(
  providerCode: string,
  input: ShippingInput
): number {
  if (providerCode !== "STANDARD") {
    throw new Error(
      "UNSUPPORTED_SHIPPING_PROVIDER: " + providerCode
    );
  }

  return calculateStandardShippingFee(input);
}
~~~

This is a function-level compatibility layer: invalid provider codes are still rejected **before** checking inputs, just like in the original example, and the STANDARD provider still goes through the same formula and validation.

After migrating internal callers to **calculateStandardShippingFee**, you can decide whether to keep the wrapper based on public contracts. Do not delete **quoteShippingAfter** merely to chase "fewest files" if external callers still rely on that signature.

### 5.2. Before–After Diagram

~~~mermaid
flowchart LR
  subgraph Before["Before: unused extensibility"]
    A["Caller"] --> B["Registry"]
    B --> C["ShippingFeeCalculator"]
    C --> D["Standard calculator"]
  end
  subgraph After["After: only confirmed needs remain"]
    E["Internal caller"] --> F["calculateStandardShippingFee"]
    G["Legacy API caller if needed"] --> H["Compatibility wrapper"]
    H --> F
  end
~~~

The main difference is that **where the rule lives has become more direct**, while valid inputs and business outputs remain preserved. The wrapper exists only if there is a compatibility reason, not as a new mandatory intermediate layer.

### 5.3. Appropriate Refactoring Techniques

Depending on the actual structure, you can use:

- **Inline Class / Inline Function:** remove classes that only forward and place behavior at callers or the module with the right responsibility.
- **Collapse Hierarchy:** when a parent/abstract class and subclass no longer provide a useful separation of responsibilities.
- **Remove Middle Man:** when an intermediate class only delegates without protecting a real boundary.
- **Remove Parameter:** when every caller passes the same parameter that no longer carries a choice, after verifying compatibility.
- **Remove Dead Code:** when a branch or hook truly cannot be used within the contract scope.
- **Replace Conditional with a direct call:** when a factory/registry no longer has valid variants.

These are **options**, not a list you must execute completely. If an abstraction still protects a contract, extensibility, access control, or lifecycle, removing it can worsen the design.

## 6. Before–After Testing to Preserve Behavior

If the goal is **behavior-preserving refactoring**, tests must protect both outputs and error cases, not just the happy path.

### 6.1. Decision Table for the Shipping Fee Example

| ID | Provider | distanceKm | Expected Result | What It Protects |
| --- | --- | ---: | --- | --- |
| A | STANDARD | 0 | 20,000 VND | Base fee, no distance surcharge. |
| B | STANDARD | 0.2 | 22,500 VND | Rounded up to the 1 km tier. |
| C | STANDARD | 1 | 22,500 VND | Exact integer tier adds no extra charge. |
| D | STANDARD | 2.1 | 27,500 VND | Rounded up to the 3 km tier. |
| E | STANDARD | -1 | RangeError: INVALID_DISTANCE_KM | Negative input is rejected. |
| F | STANDARD | NaN | RangeError: INVALID_DISTANCE_KM | Non-finite values are not accepted. |
| G | EXPRESS | 1 | Error: UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS | Does not invent new variants. |
| H | EXPRESS | -1 | Unsupported provider error | Preserves provider error priority before distance error. |

These expected results are derived from the **illustrative rules**, not taken from the new function as expected output. In a real system, the table must originate from confirmed specifications.

### 6.2. Specification-Based Tests and Version Comparison Tests

~~~typescript
type ShippingFixture = Readonly<{
  distanceKm: number;
  expectedVnd: number;
}>;

const fixtures: ShippingFixture[] = [
  { distanceKm: 0, expectedVnd: 20_000 },
  { distanceKm: 0.2, expectedVnd: 22_500 },
  { distanceKm: 1, expectedVnd: 22_500 },
  { distanceKm: 2.1, expectedVnd: 27_500 }
];

for (const testCase of fixtures) {
  it("keeps STANDARD fee at " + testCase.distanceKm + " km", () => {
    const input = { distanceKm: testCase.distanceKm };

    expect(quoteShippingBefore("STANDARD", input))
      .toBe(testCase.expectedVnd);
    expect(quoteShippingAfter("STANDARD", input))
      .toBe(testCase.expectedVnd);
    expect(calculateStandardShippingFee(input))
      .toBe(testCase.expectedVnd);
  });
}
~~~

This is a Jest/Vitest-style test; the example assumes the functions in the lesson are declared or imported validly. Both **before** and **after** are checked against expected values **independently**, so if the legacy code already violated the contract, the tests reveal the discrepancy rather than legitimizing it.

### 6.3. Tests for Error Cases and Validation Order

~~~typescript
it("rejects an unknown provider before inspecting the distance", () => {
  expect(() =>
    quoteShippingBefore("EXPRESS", { distanceKm: -1 })
  ).toThrow("UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS");

  expect(() =>
    quoteShippingAfter("EXPRESS", { distanceKm: -1 })
  ).toThrow("UNSUPPORTED_SHIPPING_PROVIDER: EXPRESS");
});

it("rejects a bad distance for STANDARD", () => {
  expect(() =>
    calculateStandardShippingFee({ distanceKm: Number.NaN })
  ).toThrow(RangeError);

  expect(() =>
    quoteShippingAfter("STANDARD", { distanceKm: -1 })
  ).toThrow("INVALID_DISTANCE_KM");
});
~~~

Preserving **error order** is important if error codes and messages are part of a public contract. A refactoring that validates distance before checking the provider would cause case H to return a different error and alter behavior.

If the registry has side effects such as logging registrations, caching, or dependency lifecycle management, you must also check whether those side effects actually belong to the contract or are removable details.

### 6.4. Differential Testing Does Not Replace Specifications

You can run hundreds of valid distance values through both versions and compare them. This test is helpful for detecting regressions after refactoring, yet **if both versions share the same rounding bug, they can still produce identical results**. Therefore, boundary tests with expected values from specifications are essential—especially around 0, 1, just past integers, and limit values.

For functions with I/O, comparisons must examine **stored state, important call ordering, event emission counts, and exceptions**, not just return values.

## 7. No Consumer in Code Does Not Guarantee No Consumer Outside Code

A simplification step may be safe for an internal helper yet dangerous for **a library, SDK, plugin host, or public API**.

### 7.1. Reflection and Dynamic Loading

A plugin may be loaded from a class-name string or configuration metadata. In that case, an IDE reference search may show no direct calls. An interface with one implementation in the repository can still have dozens of customer-provided implementations.

**Action:** check integration documentation, startup wiring diagrams, lists of permitted plugins, distribution packages, and configurations in relevant environments. If information is insufficient, do not claim it is safe to delete.

### 7.2. Dependency Injection and Test Doubles

An interface might have only one production implementation, yet be used to swap in a fake during tests. **Having a fake does not automatically prove the abstraction should exist**; in many languages you can inject a function or a simple object. However, if the interface is a **true port** between the domain and an external system, it protects dependency direction and testability.

For example, **PaymentGateway** may currently have only one payment provider. The domain should not be forced to import the external SDK directly if it needs a stable contract for commands, errors, retries, or confirmation timing. An interface here can be completely reasonable despite having only one production implementation.

### 7.3. Rollout and Rollback

A feature flag that always activates the new branch for most requests may still be needed for **unmigrated customers**, **operational rollback**, or **multi-region deployment**. Only treat it as dead code when the flag's lifecycle has ended, no supported consumers remain, and there is confirmation from the operations team.

### 7.4. Versioned Contracts

V1 and V2 adapters may coexist even though recent telemetry shows only V2. If the API promises V1 support until a specific date or some tenants use it periodically, removing V1 early is a breaking change. You need a deprecation path and notifications aligned with the contract.

**Takeaway:** an extension point may have no *observed traffic* yet still have an *obligation to exist*. These two aspects must be checked separately.

## 8. How Should "No Current Demand" Be Understood Precisely?

Current demand is not just call counts this week. It can include:

- **In-progress requirements:** with clear acceptance tests, an owner, and scope.
- **Signed or published contracts:** the extension point is a right of external consumers even if rarely used.
- **Operational obligations:** fallback/rollback, data migration capability, or mandatory integrations.
- **Intentional architectural boundaries:** isolating dependencies on SDKs, infrastructure, or systems with independent lifecycles.
- **Real but infrequent variants:** a quarterly job, a special tenant, or an offline deployment.

Conversely, statements like **"we might add more providers later,"** **"what if we need AI/ML someday,"** or **"the framework should be generic for reuse in unknown projects"** are not yet concrete enough requirements to automatically justify a registry and plugin system with maintenance costs.

A useful criterion: **can you write a meaningful acceptance test for that consumer/demand right now?** If you can only write tests simulating arbitrary assumptions, the risk of premature generalization is higher. Still, you must consider valid architectural boundaries even before a second variant appears.

## 9. Deferring Abstraction Does Not Mean Rejecting All Changeability

There is an important balance: **YAGNI** (You Aren't Gonna Need It) advises against implementing unneeded features, yet it does not ask you to deliberately write rigid code or duplicate knowledge. A simple design can still leave a growth path open:

- Use **intention-revealing names**, such as calculateStandardShippingFee, instead of a vague **process** function.
- Keep **pure calculations** separated from I/O for easier testing.
- Enforce **input invariants** at appropriate boundaries.
- Reduce coupling between policies and infrastructure; avoid passing external SDKs through the domain.
- Do not publish plugin APIs prematurely when requirements are unclear.
- When a second variant appears, compare the two real variants before extracting a shared mechanism.

You can picture the evolution path:

~~~mermaid
flowchart TD
  A["One confirmed need"] --> B["Concrete function, well tested"]
  B --> C{"Second variant accepted?"}
  C -->|Not yet| D["Keep design simple"]
  C -->|Yes| E["Compare real behavior of both variants"]
  E --> F["Identify commonalities and differences"]
  F --> G["Choose interface/strategy/registry if beneficial"]
~~~

When the second variant arrives, the right solution is not necessarily a plugin registry. Two clearly named functions or an enum-based policy might suffice. The decision depends on variation scope, ownership, runtime replacement needs, and compatibility impact.

## 10. Distinguishing Premature Generalization from Related Code Smells

| Code Smell | Possible Connection | Point of Distinction |
| --- | --- | --- |
| **Lazy Class** | A reserved class existing only to hold space for future expansion. | A small class that protects a contract or invariant still has value. |
| **Middle Man** | Forwarding classes between a caller and a single implementation. | A delegate can be a valid adapter/port, not just an unnecessary hop. |
| **Speculative Generality** | Interfaces, subclasses, or parameters with no consumers. | Must verify external consumers and committed requirements. |
| **Long Parameter List** | A framework taking many options to anticipate every variant. | A parameter object only improves readability; it does not fix the wrong extension axis. |
| **Large Class** | A shared registry/framework containing too many unused strategies. | Removing some strategies does not replace examining the framework's responsibilities. |
| **Duplicate Code** | The team creates an abstraction prematurely to avoid two coincidentally similar blocks. | Share only knowledge that truly has the same reason to change. |
| **Feature Envy** | A plugin mechanism must read and control too many domain details. | An adapter reading data for translation may still belong to its responsibility. |
| **Shotgun Surgery** | Changing one requirement forces updates across interface, factory, registry, config, and multiple adapters. | Updating multiple layers for a real contract is not necessarily a smell. |

The core focus of this lesson is **unused extension points**. Do not pivot into refactoring every issue around inheritance, dependency injection, or class count without evidence linking them to concrete maintenance risks.

## 11. When Is an Interface with One Implementation Still Worth Keeping?

### 11.1. Isolating External Systems

An **EmailSender** or **PaymentGateway** has one production implementation, yet the domain needs to issue send or charge commands without directly depending on a third-party SDK. The interface can be an **architectural port**, not a promise of multiple providers.

Here the current consumer is the **domain/application service**, and the benefit is protecting the contract and dependency direction—not necessarily runtime polymorphism.

### 11.2. Protecting a Published API

A library that lets users implement a **CustomFormatter** via an interface, even if the repository contains only a default formatter, may already have external consumers. You must not conclude it is unused based on the number of implementations in the repository.

### 11.3. Safety or Lifecycle Constraints

A small object controlling **open/close**, **begin/commit/rollback**, or state transitions can prevent callers from misusing a lifecycle. It is not "premature generalization" merely because it has little code and one implementation.

### 11.4. Replacement Already Has Clear Criteria

If the backlog has confirmed support for an additional carrier in the active release—with an owner, data contract, and test criteria—preparing a small port can be reasonable. Even then, there is no need to immediately build a **discovery service**, **dynamic registry**, and generic plugin config when the real variants are not yet known.

**Interim conclusion:** simplicity and extensibility are not opposites. You can keep **necessary boundaries** and remove **unused speculative mechanisms**.

## 12. Negative Evidence Is Harder Than Positive Evidence

To prove "someone uses it," finding a single valid consumer suffices. To prove "nobody uses it," you must define the **scope of observation**.

A diagnostic report should read:

> Within the scope of the internal application and inspected deployment environments, only the STANDARD provider is registered. The register API is not part of the public contract according to current version documentation. The product team confirmed there is no second provider in the committed scope. No external consumers were detected, and tests protect STANDARD behavior prior to simplifying the registry.

Avoid absolute claims like "this interface is useless because Find Usages = 0." That ignores dynamic loading, external plugins, metadata, and unobserved environments.

### 12.1. Priority Order for Gathering Evidence

1. **Identify responsibility/owner:** who introduced the extension point, and which contract does it serve?
2. **Verify current usage paths:** find instantiation, registration, configuration, and variant-passing sites.
3. **Check scope outside the repository:** SDKs, other consumers, on-premise deployments, and plugins.
4. **Check source of change:** history, accepted tickets, incidents, version requirements.
5. **Quantify cost:** how many layers exist only to forward, how many unused configurations, how many mock-heavy tests?
6. **Try a smaller design:** describe how to preserve the exact contract with less indirection; estimate migration cost.

If step 3 remains unclear while the structure could be a public contract, **mark it as insufficient evidence** rather than rushing to delete.

## 13. Metrics Support Decisions, Not Mandatory Thresholds

| Signal | Possible Meaning | Limitations |
| --- | --- | --- |
| **Actual implementation count** | One implementation may suggest unused polymorphism. | Implementations outside the repository or in plugins may not be counted. |
| **Runtime registration count** | Shows variants currently being loaded. | Observation missing environments or usage cycles can mislead. |
| **Override/callback handler count** | No overrides is a sign to review hooks. | Public hooks may be implemented by external users. |
| **Indirection steps to behavior** | Can reflect code-reading overhead. | Each step may protect a real contract boundary. |
| **Unchanged config/feature flags** | Suggests fallback mechanisms are no longer needed. | Could be rollout or rollback obligations. |
| **Churn when editing one policy** | If many places must change just to route to the same function, it may be overcomplicated. | Valid cross-layer edits are not automatically Shotgun Surgery. |
| **Tests for hypothetical variants** | Helps weigh maintenance costs for behavior with no consumers. | Placeholder tests may still protect a published contract. |
| **Time to understand and fix bugs** | Reflects the benefit of a more direct flow. | Needs concrete examples and review feedback, not isolated feelings. |

There are no rules like "an interface with one implementation must be deleted" or "a registry is only worth it with two providers." The right level of abstraction is decided by **evidence, risk, and ownership**.

## 14. Safe Refactoring Process to Remove Redundant Extension Points

### Step 1 — State a Very Specific Hypothesis

For example: **"ShippingFeeRegistry only serves STANDARD across supported environments; the plugin registration API is not part of any contract, so it can be replaced by a direct fee calculation function."**

A concrete hypothesis tells you what evidence to seek and avoids vague judgments that "the architecture is over-engineered."

### Step 2 — Verify Ownership and Consumers

Locate registration sites, call paths, and dynamic loading mechanisms; check contracts with integration teams. Determine whether external-repository consumers exist. If evidence is insufficient, stop deleting and report what remains unknown.

### Step 3 — Document the Current Behavioral Contract

Build an input/output/error matrix, validation order, and side effects. For the example, preserve the base fee, per-km ceiling rounding, valid input range, and unsupported provider error. Identify any behaviors violating the spec so they can be handled as separate business changes.

### Step 4 — Write Tests Protecting Specifications and Legacy Paths

Test boundary values, invalid inputs, and main consumers. If legacy code is hard to understand, characterization tests pin down current behavior; however, do not treat legacy bugs as the right spec. Add appropriate contract tests when public APIs exist.

### Step 5 — Create a Direct Execution Path

Extract the formula into **calculateStandardShippingFee**. Keep the old wrapper when needed. Migrate internal callers incrementally; do not change currency units, error codes, or logging mechanisms just to "clean up" code.

### Step 6 — Remove Registry/Interface When Obligations End

Remove related classes, configs, hooks, and tests only when no callers or contracts need them. Do not delete a factory managing resources if it still performs a genuine lifecycle responsibility.

### Step 7 — Re-verify

Run typechecking, unit tests, and relevant integration/contract tests; verify execution paths in appropriate environments and boundary tests. Check whether callers still depend on provider names and whether a wrapper needs a deprecation plan.

### Step 8 — Evaluate After the Change

Is the code-reading flow shorter? Does updating fees require touching only one responsible location? Are business tests still thorough? Did it leak SDKs, protocols, or infrastructure details into the domain? If any answer is unfavorable, consider keeping a small boundary instead of stripping away all abstraction.

## 15. Counterexamples to Avoid Mistaken Deletions

### 15.1. Payment Interface with Only One Gateway

An application currently integrates only one payment provider. **PaymentGateway** still helps application services depend on a business contract for **authorize**, **capture**, **refund**, errors, and idempotency rather than importing the vendor SDK.

**Analysis:** The interface has a current consumer and protects a real boundary; one implementation does not prove premature generalization. Keep the small port without building a registry for hundreds of hypothetical gateways.

### 15.2. Hook Without Internal Handlers Published in a Public SDK

The SDK allows plugins to declare **onOrderConfirmed**, yet the main repository contains no plugins.

**Analysis:** Find Usages may not reveal external consumers. Inspect SDK docs, version commitments, and deployed plugins. Removing the hook can be a breaking change, even with low telemetry.

### 15.3. Factory Returning One Type That Manages Lifecycle Properly

~~~typescript
class DatabaseConnectionFactory {
  create(): DatabaseConnection {
    // Hypothetical contract example: sets up config and lifecycle.
    throw new Error("Implementation omitted");
  }
}
~~~

If the factory actually manages security configs, connection pooling, or transaction scopes, it carries a different responsibility from "selecting among subclasses." Do not delete it just because there is currently one DatabaseConnection type.

### 15.4. Second Strategy Approved in a Concrete Requirement

The team has confirmed two variants that genuinely differ in rules and have clear acceptance tests, release timing, and owners. A simple strategy interface can help separate responsibilities. This is not purely imaginary extensibility.

**However:** still try two concrete functions before building a complex dynamic plugin system; extensibility should be proportional.

### 15.5. Registry Unused at Runtime That Has a Rollback Obligation

A new algorithm already serves 99.9% of traffic, and the flag selecting the old algorithm is almost never triggered. During the mandatory rollback window, the flag still holds operational value.

**Analysis:** Do not treat "rarely used" as "unneeded." Confirm the flag lifecycle and removal conditions with its owner.

## 16. Common Diagnostic Mistakes

### 16.1. Equating Few Implementations with Redundant Abstraction

A port with one implementation can still isolate infrastructure. **Solution:** examine *contract consumers and dependency direction*, not just subclass counts.

### 16.2. Deleting Based Solely on Static Search Results

Reflection, config, or external plugins may not appear in static references. **Solution:** define support scope and verify runtime/external consumers.

### 16.3. Keeping Every Extension Point "Just in Case Someday"

An assumption without an owner or acceptance tests is insufficient to maintain a complex framework. **Solution:** require a present reason and weighed real cost.

### 16.4. Removing Abstraction While Losing Validation

The registry may be unnecessary, yet input validation is an active invariant. **Solution:** separate speculative structure from responsibilities protecting the contract.

### 16.5. Simplifying While Simultaneously Changing Business Logic

Changing Math.ceil to Math.round or dropping provider checks alters results. **Solution:** separate refactoring from bug/policy fixes; preserve behavior tables and boundary tests.

### 16.6. Removing an Interface and Leaking Dependencies Across the System

The domain begins importing network or database SDKs. **Solution:** keep needed infrastructure ports and remove only unused variant registries.

### 16.7. Creating a New GenericService to Replace Multiple Middle Layers

An "all-purpose" class containing many flags, callbacks, and configs can still be premature generalization under another name. **Solution:** pick a specific API, intention-revealing names, and a single clear responsibility.

## 17. Self-Assessment Exercises

### Scenario A — A Strategy in an Internal Application

The system has an interface **PriceRule**, a class **DefaultPriceRule**, a registry, and configuration **PRICE_RULE_KIND=DEFAULT**. Every inspected environment uses only DEFAULT; there are no plugin docs or variant requirements.

**Question:** Can we recommend immediately deleting the interface and registry?

**Analysis:** This is a **strong candidate** for simplification, but before acting you must confirm external consumers, dynamic loading, contract ownership, and current requirements. If no such obligations exist, a direct policy function can be used while preserving tests and behavior. Do not treat having no consumers in one file as sufficient proof.

### Scenario B — Single Interface Protecting the Payment System

A service uses only one **PaymentGateway**. The interface describes errors and behaviors that the domain depends on; the implementation calls the provider SDK.

**Analysis:** Consider keeping the port because it has a current consumer and a real dependency boundary. You may not need a multi-gateway registry, yet you should not let the domain import the SDK just to eliminate one interface.

### Scenario C — Hook Without Callbacks in the Repository

The framework has **onBeforePublish** with no handlers in the main source. Public SDK docs allow customers to write custom plugins.

**Analysis:** Do not conclude the hook is useless. Check external consumers, compatibility commitments, version schedules, and deprecation paths. Deleting it could break contracts even if static reference search returns 0.

### Scenario D — Config Key Always Set to the Default Value

For three months, the feature flag **USE_NEW_RATE_ENGINE** has always been true in monitored environments. The team wants to remove the old branch.

**Analysis:** Ask about rollout, rollback capability, unmonitored environments, and legacy-version support obligations. If the flag's lifecycle is complete and no consumers remain, delete it in a controlled manner accompanied by tests for the new branch. Three months of observation is not automatically enough for every system.

### Scenario E — Before–After Tests Catch Unclear Error Handling

After deleting the registry, an unsupported provider is handled by defaulting to STANDARD instead of throwing an error. All STANDARD fee unit tests still pass.

**Analysis:** This is a contract change. You must test unknown providers and error priority, or put the rejection check into a compatibility wrapper. Simplifying does not mean allowing silent fallbacks.

### Scenario F — Second Provider Just Confirmed

The product is preparing to add PARTNER with a different fee formula, documented and with acceptance tests. The team proposes recreating the old full plugin framework with dynamic registry, reflection, and 12 config options.

**Analysis:** A real second need makes **variation a requirement**, yet it does not prove a dynamic plugin mechanism is needed. Compare the two policies; two functions or a simple strategy may suffice. Add a registry only if independent runtime registration/loading of variants is required.

### Scenario G — Multiple Forwarding Layers Where One Layer Matters

Controller calls facade, then adapter, then policy. The facade just calls the adapter; the adapter translates partner wire codes to the domain; the policy enforces invariants.

**Analysis:** The **facade** may be viewed as a Middle Man if it has no distinct contract, whereas the **adapter** and **policy** may be two legitimate responsibilities. Do not delete all three just because the call chain is long; evaluate the value of each boundary.

## 18. Decision Record Template for Code Review

A good proposal records both **what has been verified** and **what remains unclear**:

> **Hypothesis:** ShippingFeeRegistry is an extension point without consumers in the current product scope.  
> **Evidence:** Inspected instantiation, registration, and config across supported environments; only STANDARD exists. No second provider requirement has been accepted.  
> **Uncertain scope:** Need to confirm whether the register API is used outside the repository.  
> **Contract to preserve:** Base fee 20,000 VND, +2,500 VND per km rounded up, reject invalid distances and unknown providers.  
> **Plan:** Keep calculateStandardShippingFee and a compatibility wrapper if needed; remove registry/interface once consumers are verified.  
> **Verification:** Test valid inputs, ceil boundaries, errors, contracts, and before–after comparisons for key callers.  
> **Success criteria:** Behavior preserved, paths to read and modify fees more direct, no infrastructure dependency leaks.

If external consumer verification cannot be performed, report **insufficient evidence to remove**. Temporarily keeping it can be more correct than a change risking a broken contract.

## 19. Checklist for Identifying Extension Points Without Demand

- **Purpose:** which confirmed requirement does the extension point serve, or is it only anticipating future possibilities?
- **Consumers:** are there active callers, overrides, plugins, callbacks, or registrations?
- **Search scope:** have runtime, configuration, SDKs, libraries, and external-repository consumers been examined?
- **Contracts:** do public APIs, versioning obligations, rollback needs, or security require the structure to stay?
- **Value:** does the abstraction reduce coupling or protect dependency direction/lifecycle today?
- **Cost:** how many layers must a reader traverse? How many places must change to edit one rule?
- **Smaller option:** can a concrete function, module, or wrapper uphold the contract with less machinery?
- **Testing:** are values, boundary cases, error codes, processing order, and side effects protected?
- **Migration:** do external callers and old data/configs need a transition path?
- **Reversibility:** if a new variant appears, can an abstraction be added once the differences are clear?

The checklist does not turn every interface into a deletion candidate. It compels reviewers to state clearly **who benefits, what the cost is, and how far the evidence reaches**.

## Conclusion

Detecting extension points without consumers or current demand is an exercise in **verifying responsibilities**, not counting interfaces and classes. A registry, strategy, or hook without proven consumers may be premature generalization: it adds indirection, configuration, and testing overhead without delivering real benefit. Yet an extension point may be protecting **public contracts**, **infrastructure boundaries**, **lifecycles**, or **rollback capability**, even with a single implementation or low traffic.

Define the observation scope, check static and dynamic consumers, ask owners, cross-check requirements, and protect behavior with before–after tests. If there is no existing demand or contract, simplify to the most direct and minimal API possible; if there is, keep the truly necessary boundaries without adding speculative machinery. **An easily changeable design is not one that predicts every future, but one with clear current responsibilities that can evolve safely when a new need genuinely emerges.**

# Identifying Excessive Abstraction Layers, Parameters, and Configuration Mechanisms

## Lesson Objectives

**Premature Generalization / Speculative Generality** occurs when a system creates too many extension capabilities, variants, intermediate layers, or configuration points **before there is a clear enough real need to justify that cost**. The result can be that a small change must pass through multiple interfaces, factories, registries, options, and configuration files, even while the software currently has only one or two simple use cases.

In the **Premature Generalization** chapter, this lesson focuses on how to **identify excessive abstraction layers, parameters, and configuration mechanisms**. This is a code smell that can accompany Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery. Seeing an abstraction or configuration does not automatically mean poor design; we must examine **real change needs, contracts, tests, impact scope, and maintenance cost** before considering refactoring.

After this lesson, you will be able to:

- Detect signs of **redundant abstraction layers**, **parameters without use cases**, and **configurations with too many states**.
- Distinguish a design with **necessary extension points** from **speculative extension points**.
- Trace a business requirement through interfaces, adapters, factories, registries, and configurations to evaluate the value of each layer.
- Assess the risks of boolean flags, optional parameters, generic rule engines, plugin systems, and dynamically configured policies.
- Propose ways to **narrow contracts**, **remove forwarding layers**, **replace generic mechanisms with clear logic**, or keep abstractions when justified.
- Protect existing behavior with tests, API contracts, and historical data when simplifying code.

## 1. Why Does "Designing for Extensibility" Sometimes Become a Code Smell?

Extensibility is a valid goal. For example, an application that genuinely supports multiple payment providers should have a stable boundary so vendor-specific data types do not spread into business logic. However, an application with only **one fixed tuition calculation**, and no plans to support other algorithms, probably does not need a `PricingRuleRegistry`, a `RuleFactory`, three interfaces, a configuration expression language, and dozens of flags just to reach one calculation.

The issue lies not in the absolute number of files, but in **the mismatch between the complexity of the demand and the complexity of the mechanism**.

Some common signs:

- To change a single percentage rate, a developer must inspect **multiple delegation layers** that make no new decisions.
- An interface has only one implementation, yet the team has already set up 5 extension points without concrete requirements.
- Functions take many `enableX`, `useY`, `overrideZ` flags where almost every call site passes the same values.
- A configuration allows many syntactically valid combinations that **have no business meaning**.
- Type and method names are overly generic: `Rule`, `Processor`, `Context`, `Manager`, `execute`, `handle`, forcing readers to trace deep layers to discover what the system does.
- Tests must construct factories, registries, loaders, adapters, and mocks for an otherwise pure calculation.
- A simple change causes **Shotgun Surgery** because there are too many forwarding classes, configurations, and mappings.

**These are signals to investigate, not verdicts.** An interface with one implementation may still be necessary to isolate I/O, enforce dependency direction, or establish a contract between two teams. Feature flags may be needed for rollouts and rollbacks. The question is **which real requirement or risk each point of complexity serves**.

## 2. Three Dimensions to Identify Separately

| Dimension | Manifestation | Typical Pain Point | First Question |
| --- | --- | --- | --- |
| **Abstraction layers** | Interface → factory → adapter → facade → handler; many classes that merely forward | Hard to trace, extra files per feature, unclear contracts | Does this layer protect a boundary or merely forward a call? |
| **Parameters and variants** | Many optional options, boolean flags, generic contexts carrying excess data | Hard-to-read call sites, invalid state combinations | Does any real caller need each variant? |
| **Configuration mechanisms** | Rule engines, registries, plugin loaders, DSLs, JSON configs for small logic | Extra config validation, priority ordering, versioning, runtime debugging | Who changes the config, how often, and why? |

The three dimensions often pull each other in: a generic interface needs a factory; the factory needs a registry; the registry needs rule-type configuration; configuration in turn spawns extra parameters so all implementations remain "compatible." To find the root cause, look at **where real need starts** and where future speculation begins.

### Related Concepts

- **YAGNI (You Aren't Gonna Need It):** do not implement features or variation mechanisms before there is clear enough demand.
- **KISS (Keep It Simple):** prefer mechanisms that are easy to understand, without implying skipping safety, contracts, or necessary architecture.
- **OCP (Open/Closed Principle):** extension points are useful when there is a **known axis of variation and a stable contract**, not a mandate to create interfaces for every function.
- **DIP (Dependency Inversion Principle):** business logic depending on contracts can be essential for isolating infrastructure details; do not delete a port merely because you see one adapter.

These principles help frame questions; they do not supply a formula for "how many interfaces are too many."

## 3. Example: An Over-Generalized Tuition Calculation

Suppose a course enrollment system has the following **confirmed** policy:

1. Courses of type `COMMUNITY` have a payable tuition of **0 VND**.
2. For `REGULAR` courses, `PREMIUM` learners receive a **10%** discount off the base fee.
3. For `REGULAR` courses and `STANDARD` learners, pay the base fee.
4. Money is an integer in VND, non-negative, and within the contract's safe value range.
5. The `COMMUNITY` rule takes precedence over membership-tier discounts.

The application currently **has only these cases**. A development team wants to "prepare for every future promotion" and designs:

```ts
type PricingOptions = {
  enableMembershipRules?: boolean;
  allowCommunityFree?: boolean;
  useAlternativeRounding?: boolean;
  customDiscountPercent?: number;
  fallbackPolicyId?: string;
  allowMultipleRules?: boolean;
  overrideFinalFeeVnd?: number;
};

interface RuleContext {
  [key: string]: unknown;
}

interface PricingRule {
  name(): string;
  supports(context: RuleContext): boolean;
  calculate(context: RuleContext, options: PricingOptions): number;
}

interface RuleProvider {
  load(ruleId: string): Promise<PricingRule>;
}

class ConfigurablePricingEngine {
  constructor(private readonly provider: RuleProvider) {}

  async calculate(
    ruleId: string,
    context: RuleContext,
    options: PricingOptions
  ): Promise<number> {
    const rule = await this.provider.load(ruleId);
    if (!rule.supports(context)) {
      throw new Error("RULE_NOT_SUPPORTED");
    }
    return rule.calculate(context, options);
  }
}
```

This is a **risk-illustration model**, not a complete implementation. There is no validation, rule-combination specification, or config-loading error handling; these very ambiguities increase the mechanism's cost.

### 3.1. Questions Worth Asking

- How many **`PricingRule` instances are actually used in production**, and in which environments and versions?
- Is there a real requirement for `allowMultipleRules`? If two promotions apply together, what are the ordering and rounding rules?
- What does `fallbackPolicyId` mean when the rule calculates **the amount charged to a user**? Could a fallback on error miscalculate money?
- Is `overrideFinalFeeVnd` permitted to bypass the free COMMUNITY rule? Who is authorized to configure it?
- What is `useAlternativeRounding`? Are there business contracts and tests for both rounding modes?
- `RuleContext` allows any `string` key and any `unknown` value: who validates required fields and currency units?
- Does `RuleProvider.load` truly need asynchronous I/O? If it only loads internal constants, is this mechanism adding failure modes and latency?

An abstraction is suspect when **its names and contracts fail to express business invariants**, yet create numerous capabilities the project does not yet know how to test or govern.

## 4. Comparison with an Approach Solving Only Current Needs

If it has been verified that the policy consists only of the cases above, a pure function may be enough:

```ts
type MembershipTier = "STANDARD" | "PREMIUM";
type CourseType = "REGULAR" | "COMMUNITY";

type EnrollmentPricingInput = Readonly<{
  baseFeeVnd: number;
  membershipTier: MembershipTier;
  courseType: CourseType;
}>;

function calculateEnrollmentFeeVnd(
  input: EnrollmentPricingInput
): number {
  if (
    !Number.isSafeInteger(input.baseFeeVnd)
    || input.baseFeeVnd < 0
    || input.baseFeeVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_BASE_FEE");
  }

  if (input.courseType === "COMMUNITY") {
    return 0;
  }

  if (input.membershipTier === "PREMIUM") {
    return Math.round(input.baseFeeVnd * 0.9);
  }

  return input.baseFeeVnd;
}
```

TypeScript union types express the intended value domain. If inputs arrive from JSON or external systems, **runtime** validation for `membershipTier` and `courseType` is needed at the boundary; TypeScript types do not automatically guard external data.

**This is a conditional alternative design, not by default a behavior-preserving refactoring of `ConfigurablePricingEngine`.** If the existing engine already has callers relying on override options, alternative rounding, or fallbacks, dropping those features changes the contract. You must identify what is a supported requirement, what has no callers, and what is merely an idea before simplifying.

### Verifiable Benefits

- Readers immediately see **all three business paths** without opening config files and registries.
- Inputs have concrete names and types, not `Record<string, unknown>`.
- There are no meaningless configuration states like "allow composing multiple rules" when no composition contract exists.
- Tests can cover valid and boundary cases with a few clear cases.
- Changing a confirmed rule happens in a place with clear ownership and traceable impact.

**A simple function does not mean the system can never be extended.** When a variant with evidence appears, we can extract a policy or add an extension point from an already-understood structure.

## 5. Identifying Excessive Abstraction Layers

One review technique is to trace **one concrete change** from the API to the business decision.

Example requirement: "COMMUNITY courses remain free, while PREMIUM learners in REGULAR courses get 15% off instead of 10%."

In the generalized design, the change path might be:

```mermaid
flowchart LR
    A["Checkout API"] --> B["PricingFacade"]
    B --> C["PricingEngine"]
    C --> D["RuleFactory"]
    D --> E["RuleRegistry"]
    E --> F["RuleProvider"]
    F --> G["PremiumRule"]
    G --> H["Formula + rounding"]
```

The diagram is only a hypothetical example. Inspect each node:

1. Does it **make a business decision, protect an invariant, translate a protocol, or isolate a dependency**?
2. Does it have multiple implementations/callers with **genuinely different needs**?
3. If removed, which parts would need to know extra details or acquire dependencies in the wrong direction?
4. Does the layer have an independent contract that is tested and versioned, or is it a single-line call to the next layer?
5. Where must the `10% → 15%` edit occur? Does it spread across metadata, config, factory, and UI?

### Distinguishing Justified Layers from Forwarding-Only Layers

| Layer | Can Have Value When | May Be Redundant When |
| --- | --- | --- |
| **Application service** | Orchestrates use cases, controls transactions/side effects | Merely delegates a single call without creating a boundary |
| **Domain policy** | Owns rules that change independently and can be tested | Merely wraps a fixed calculation because "there might be many strategies later" |
| **Port / adapter** | Prevents business logic from depending on SDKs, DBs, or external systems | Interface mirrors an internal class identically without reducing dependencies |
| **Factory** | Complex initialization, justified implementation selection | Just `return new ConcreteRule()` at a single usage site |
| **Registry / plugin loader** | Enables loading external extensions or multiple independent modules | A fixed list of two classes where a `switch` would be clearer |
| **Facade** | Provides a stable API hiding multi-source integration | Merely forwards parameters unchanged to one corresponding method |
| **Generic rule engine** | Many data-driven rules operated without deployment | One percentage rate and two fixed branches |

A layer can be reasonable even with **one current implementation** if it is a contract actively used by another party or protects dependency direction. Do not use **"one interface, one class"** as an automatic deletion criterion.

## 6. Identifying Excessive Parameters and Invalid States

A function with many parameters is not necessarily premature generalization, yet **parameters added to prepare for nonexistent variants** are a major sign.

For example:

```ts
calculateFee(
  baseFeeVnd,
  membershipTier,
  courseType,
  useNewRule,
  enablePremium,
  allowCommunityFree,
  combinePromotions,
  useBankersRounding,
  overrideRate,
  forceFallback
);
```

Flags make call sites hard to understand and generate many combinations.

With **5 independent booleans**, combinatorially there are up to **2⁵ = 32 states** before even considering other values. However, that number **does not mean 32 behaviors are supported or 32 tests are always required**; many combinations may be invalid, impossible, or out of product scope. The real problem is that **valid states and precedence rules are not clearly defined**.

### Example State Matrix

| `allowCommunityFree` | `overrideRate` | `forceFallback` | Question |
| --- | --- | --- | --- |
| true | absent | false | Active supported business path? |
| false | absent | false | Is there a requirement to charge for COMMUNITY? |
| true | 0.2 | false | Does override supersede "COMMUNITY free"? |
| true | absent | true | Which policy does fallback calculate with? |
| false | 0.2 | true | What is the precedence of override, fallback, and free? |

Without **owners, contracts, and tests** for these combinations, the parameters create a larger failure surface than the known demand.

### Distinguishing Three Types of Parameters

- **Required business inputs:** `baseFeeVnd`, `courseType`, `membershipTier` — values actually needed to calculate the fee.
- **Confirmed business variants:** e.g., `pricingPolicyVersion` if pricing must reflect the effective date.
- **Speculative options:** `supportAnyFutureRule`, `forceFallback`, `allowMultipleRules` when no callers or contracts exist.

Do not delete parameters just because they always receive the same value in unit tests. Check **real callers, deployment configs, and public contracts**.

### Naming That Reveals Risk

Names like `options`, `settings`, or `context` are not inherently bad. Yet if one object holds **business data, infrastructure, and deployment flags together**, check whether boundaries are missing.

```ts
type PricingContext = {
  course: Course;
  student: Student;
  db: Database;
  logger: Logger;
  featureFlags: Record<string, boolean>;
  extra?: Record<string, unknown>;
};
```

A pure fee calculator typically **does not need** a repository, logger, or whole aggregate. Passing a "God Context" can shrink parameter counts while **increasing data scope and dependencies**, connecting to Long Parameter List, Data Clumps, and Feature Envy.

## 7. Identifying Excessive Configuration Mechanisms

Configuration is a useful boundary when operators or product owners need to change behavior **under proper permissions and workflows** without modifying code. However, "putting everything into config" can turn a small calculation into a second programming language complete with runtime errors, rule priority, and poor traceability.

For example:

```json
{
  "engine": "generic",
  "rules": [
    {
      "id": "premium",
      "when": "student.tier == 'PREMIUM' && course.type != 'COMMUNITY'",
      "action": "multiply",
      "value": 0.9,
      "priority": 100
    },
    {
      "id": "community",
      "when": "course.type == 'COMMUNITY'",
      "action": "override",
      "value": 0,
      "priority": 200
    }
  ],
  "onEvaluationError": "fallback_to_base",
  "allowRuleComposition": true
}
```

This is an example of **expression-based configuration**, not config meant to run as-is. An engine evaluating `when` strings needs a parser, type checking, operation limits, security, error handling, and version management. Evaluating expressions from untrusted sources also introduces severe **unintended code execution** issues. Never use `eval` or equivalents to "quickly ship" a generic engine.

### Ask Six Questions Before Adding Configuration

1. **Who will edit it?** Developers through code review, or operators via a dedicated UI?
2. **Frequency and speed?** Must it update daily without deploys, or does one rule change once a year?
3. **Degree of variation?** Changing a number, changing a data table, or changing entire logic/operations?
4. **Validity?** Can misconfiguration charge wrong amounts, lose data, or leak information?
5. **Traceability?** Can you tell which version applied to a historical transaction?
6. **Testability?** Can you validate before enabling, check conflicts, roll back, and observe the active version?

If the only change needed is **a 10% rate**, a named constant and tests may suffice. If operators must manage hundreds of campaigns with effective dates, customer segments, and controlled rules, **configuration with schema, validation, and versioning** may be the right architecture.

### Signs Config Is Becoming a Programming Language

| Sign | Consequence |
| --- | --- |
| `when` and `expression` strings contain nested conditional syntax | Must build a parser, type checking, and error reporting |
| Rules have arbitrary priority ordering and composition mechanisms | Easy to create conflicts or order-dependent results |
| Multiple fallback modes exist without business definitions | Config mistakes can silently produce wrong results |
| Runtime allows changing rules without recording versions | Hard to reproduce transactions and debug issues |
| Tests check only whether JSON is syntactically valid | Fails to verify business behavior of combinations |
| Config uses generic `Record<string, unknown>` | Vague data contract, shifting errors from compile time to runtime |

A configuration mechanism is valuable when it **solves a confirmed and well-controlled operational need**, not because the code "looks flexible."

## 8. Reading Evidence: Which Abstractions Are Truly Used?

To avoid guessing "this part looks unnecessary," build a **requirement–mechanism map**.

| Mechanism | Known Callers / Real Demand | Evidence to Seek | Current Conclusion |
| --- | --- | --- | --- |
| `PricingRule` interface | One PREMIUM implementation | Find implementations and consumers; module contracts | **Needs verification** |
| Async `RuleProvider` | Loads policies from repository? | Deployment config, real I/O, failure-load tests | **Needs verification** |
| `allowMultipleRules` | No callers seen enabling it | Call sites, tenant configs, decision history | **Suspected redundant**, not deleted yet |
| `useAlternativeRounding` | No second rounding rule exists | Financial contract, finalized transactions | **Suspected redundant**, high risk if wrong |
| `fallbackPolicyId` | Rollback currently supported? | Runbook/owner, errors occurring on fallback | **Do not guess** |
| `overrideFinalFeeVnd` | Do operators need manual price overrides? | Permissions, audit, use cases, and tests | **Needs verification** |
| Generic `RuleContext` | Contains class and learner data | Fields actually read; data limits | **Narrowing candidate** |

In a real project, a "suspected redundant" status must be recorded alongside **the scope inspected**. A flag disabled in the repository may still be passed by a feature-flag service or an external tenant; a port without a second implementation may still be required for tests or layered contracts.

### How to Gather Evidence

- **Find References / call graph:** find actual callers, forwarding-only layers, and branches with no static callers.
- **Commit and ticket history:** did the mechanism solve a real problem, or was it added "in case needed later"?
- **Business docs / ADRs:** does the extension point serve a committed variant?
- **Tests and fixtures:** are there tests for variants, config errors, versioning, and permissions?
- **Runtime / config:** do any tenants, environments, jobs, plugins, or rollouts use rarely seen options?
- **Recent change patterns:** how many places and layers had to change to add a recent policy?
- **Operational metrics:** bug investigation time, rollback frequency, configuration errors, or fallback usage frequency.

**Finding no need in one source does not prove no need exists.** The goal is sufficient evidence for a concrete decision, not proving a rule that "every abstraction must have two implementations."

## 9. Evaluating Generalization Cost Through One Concrete Change

Suppose product requests changing the PREMIUM discount from **10% → 15%**. Record the practical impact of both approaches.

| Question | Clear Business Function Design | Multi-Layer Engine Design |
| --- | --- | --- |
| Place to edit | PREMIUM branch or named constant | Config/rule, registry, possibly metadata |
| How to verify output | Unit tests input → output | Test rule, engine, precedence, config, and contract |
| New errors that can arise | Formula bug, wrong threshold, rounding | Additional load, parse, fallback, ordering, and version bugs |
| Files a reader opens | Fee function and tests | Multiple files/layers depending on implementation |
| Adding future variants | Requires refactoring when demand is clear | Can add via existing mechanism **if contract fits** |
| Cost over time | Can grow as variants proliferate | Carries mechanism maintenance cost from day one |

The table **does not** assert that the function approach is always better. If operations teams change policies daily across many independently approved programs with versioned rollback requirements, the engine's cost may pay off. Verify against **real change patterns**, not just a feeling of being "more flexible."

### Diagnostic Metrics

- **Change amplification:** how many files, modules, configs, or schemas must change for a small request?
- **Indirection depth:** how many layers must be traversed before reaching the business decision?
- **Abstraction usage:** how many implementations/callers/variants are actually used and supported?
- **Option fan-out:** how many classes must pass along a flag or field even though most do not use it?
- **Valid configuration space:** how many combinations are meaningful, how many are forbidden, and can they be validated automatically?
- **Test setup cost:** how many components must be instantiated to test a pure calculation?
- **Maintenance history:** do rules change often? Did past bugs stem from missing abstraction or from generic machinery?

There are no universal thresholds like "more than 3 layers is wrong" or "an interface with 1 implementation must be deleted." Each metric only **points to where to read more closely**.

## 10. Keeping Useful Abstractions: When Is Generalization Justified?

Some contexts require proactively designing extension points **before** all implementations exist in the current code.

### Boundary with Infrastructure

`PaymentPort` may have only one active adapter, yet it keeps domain services from depending directly on vendor request/error types. Tests can use a fake adhering to the same contract; swapping vendors is prepared for a **real integration risk**.

### Platform Public Contract

A system providing an SDK, plugin API, or extension points for multiple teams may need to design stable interfaces before plugins are written. Here the reason is **contracts and ownership between parties**, not arbitrary speculation.

### Multiple Committed Variants

If the roadmap commits to shipping three distinct pricing policies in the same release, a `PricingPolicy` abstraction can make sense even while implementing the first variant. Document **the concrete variants** and **the shared contract** to protect.

### Multi-Market, Multi-Tenant, or Versioned Operation

A mechanism selecting policies by market, effective date, or signed contract may be mandatory. Still, test **substitutability, effective dates, historical data, and fallbacks** instead of assuming a generic engine handles them automatically.

### Safety and Compliance

In systems requiring audits, access control, and reproducible results, versioned configuration with schemas and approval workflows can be worthwhile even for just a few policies. This is a **verifiable quality requirement**, not a license for unbounded configuration.

**The goal is not to eliminate abstraction, but to retain abstractions with clear justification, tight contracts, and proportional costs.**

## 11. Choosing Simplification Techniques by Root Cause

| Confirmed Sign | Potentially Appropriate Action | Risks to Verify |
| --- | --- | --- |
| Interface only forwards and has no independent boundary | **Inline Class/Method**, remove wrapper when needed | Callers, public API, DI metadata, tests |
| Factory always builds one fixed class without runtime selection | **Inline Factory** or instantiate directly | Lifecycle, scope, configuration, and dependency injection |
| Generic parameter with no valid callers | **Remove Parameter** / narrow type | Dynamic callers, serializers, compatibility |
| Multiple booleans with meaningless combinations | **Replace Flag Argument**, split operations, or use discriminated union | Keep supported cases explicit |
| "God Context" flowing across many layers | **Introduce Purpose-Specific Input / Parameter Object** | Ownership, mutation, exposed data |
| Rule engine expressing only a few stable policies | **Replace Framework with Explicit Logic** | Versioning, precedence, fallback, historical data |
| Feature flag past its lifecycle | **Remove Flag and Dead Branch** | Tenants, rollout, rollback, external configs |
| Two policies share a contract and variants genuinely grow | **Keep Strategy/Policy Abstraction** | Contract tests, compatibility, per-policy obligations |
| Configuration must change outside deployments | **Keep schema/versioned configuration** | Validation, permissions, audit, rollback, observability |

Techniques like `Collapse Hierarchy`, `Inline Function`, `Remove Middle Man`, or `Replace Inheritance with Delegation` can help depending on structure. Technique names matter less than proving **reduced burden without losing behavioral commitments**.

## 12. Risks When Removing Abstractions or Configurations

A common mistake is spotting an "overly flexible" design and deleting classes and options en masse without verifying who depends on them.

### Risks to List

| Risk | Example | Verification Check |
| --- | --- | --- |
| **Contract change** | Removing an overload or default parameter still used by external-repo clients | Contract/API tests, consumer verification, and deprecation |
| **Business rule change** | Dropping an override that supported a special customer group | Cross-check use cases, permitted production data, and owners |
| **Corrupting historical data** | Recalculating old orders under the new policy | Version tests and finalized snapshots |
| **Changing side-effect order** | Inlining a wrapper shifts transactions or logging | Integration/failure-path tests |
| **Losing dependency boundaries** | Removing a port causes the domain to import a specific SDK | Dependency-direction review and adapter tests |
| **Losing rollback capability** | Deleting a flag before full rollout | Confirm rollout state, tenants, and runbooks |
| **Turning config into hard-to-manage hardcoding** | A policy operators need to update now requires deploys | Verify operational permissions, change workflow, and SLAs |
| **Changing error reporting** | Removing a factory or loader causes errors to lose normalization | Contract tests for errors and fallbacks |

**Structural simplification can be a behavioral change.** Delete an abstraction only after verifying all its responsibilities—including those not visible on the happy path.

### Unused Configurations Must Also Be Verified

An option defaulting to `false` does not automatically become dead code if one tenant enables it in another environment. Distinguish:

- **Not configured in the inspected environment.**
- **Not used across all supported configurations.**
- **No product, operational, or rollback requirement relies on the option anymore.**

Mark it eligible for removal only after appropriate evidence is gathered.

## 13. Tests to Decide Whether to Keep or Remove a Generic Mechanism

Tests both protect refactoring and **expose real usage cases**.

### 13.1. Case Table for the Simple Policy

For `calculateEnrollmentFeeVnd` in the example:

| `courseType` | `membershipTier` | `baseFeeVnd` | Result |
| --- | --- | ---: | ---: |
| REGULAR | STANDARD | 100,000 | 100,000 |
| REGULAR | PREMIUM | 100,000 | 90,000 |
| COMMUNITY | STANDARD | 100,000 | 0 |
| COMMUNITY | PREMIUM | 100,000 | 0 |
| REGULAR | PREMIUM | 0 | 0 |
| REGULAR | STANDARD | -1 | Error `INVALID_BASE_FEE` if validation belongs to contract |

The COMMUNITY cases protect the **precedence** of the free rule over discounts. Note that adding validation in new code can be a **behavioral change compared to the old engine**; if performing behavior-preserving refactoring, pin down current behavior and separate any decision to fix validation.

### 13.2. Simple Unit Tests

```ts
// Illustrative Jest/Vitest-style code.
expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "STANDARD",
  courseType: "REGULAR"
})).toBe(100_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "PREMIUM",
  courseType: "REGULAR"
})).toBe(90_000);

expect(calculateEnrollmentFeeVnd({
  baseFeeVnd: 100_000,
  membershipTier: "PREMIUM",
  courseType: "COMMUNITY"
})).toBe(0);
```

### 13.3. Characterization Before Removing the Engine

If the current engine is called in production, before replacing it with a pure function you must test a set of inputs **representing supported cases**, then compare results against the contract. Do not treat "both pieces of code compile" as proof of equivalence.

```ts
// Pseudocode: run only with configurations verified as supported.
// legacyEngine requires fakes/test environment; do not call real billing systems.
for (const input of supportedPricingCases) {
  const oldFee = await legacyEngine.calculateForTest(input);
  const newFee = calculateEnrollmentFeeVnd(input);

  expect(newFee).toEqual(oldFee);
}
```

If discrepancies appear, classify them: is it an **existing bug**, a **legacy contracted case**, or a **desired new business change**? Never silently "accept" differences just to delete an engine.

### 13.4. When the Generic Mechanism Is a Real Requirement

If the policy engine must stay, tests should cover:

- Valid config schemas, required fields, data types, and boundary values.
- Precedence when two rules can match simultaneously.
- Error paths when a policy is missing, config loading fails, or permissions are lacking.
- Contract equivalence across valid implementations.
- Policy versions recorded and applied accurately at transaction time for historical data.
- Config operation permissions, auditing, and rollback per actual workflows.

Do not force a complex rule engine into an application merely to "have full test coverage"; **the test suite should reflect the confirmed requirements**.

## 14. Using Evidence Instead of Line-Count Verdicts

Some review remarks sound plausible yet are insufficient:

> "Too many files, so definitely overengineering."

> "This interface has only one implementation, so delete it."

> "The feature flag is false, so the old branch is dead."

> "Putting everything in JSON will make it easier to extend."

To turn them into verifiable observations, write:

```text
Observation: a discount policy currently goes through PricingFacade -> RuleFactory
             -> RuleRegistry -> RuleProvider -> ConcreteRule.
Supported requirements: COMMUNITY fee = 0; PREMIUM 10% discount.
Evidence: call sites, implementations, configs, change history, contracts.
Hypothesis: Registry and fallback serve no current real variant.
Unknowns: tenants/configs outside the repo, rollback process, historical data.
Removal risks: altered errors, changed rules, broken clients, lost rollback capability.
Options: narrow inputs / remove one layer, or keep if justified.
Verification: output tests, contract, integration, config status.
```

**A good note states the verified scope explicitly.** If consumers or environments could not be checked, record "insufficient evidence to remove" instead of stating a definitive verdict.

## 15. Diagnostic Process When Reviewing Premature Generalization

```mermaid
flowchart TD
    A["Observe interfaces, parameters, config, and middle layers"] --> B["State concrete change or pain point"]
    B --> C["Trace callers, contracts, variants, versions, runtime"]
    C --> D{"Real demand for each extension point?"}
    D -- "Unclear" --> E["Record unknowns, verify with owner/tests/config"]
    E --> C
    D -- "Yes" --> F["Keep abstraction; clarify contract and tests"]
    D -- "No, with justification" --> G["Pick smallest simplification point"]
    G --> H["Lock behavior and contract with tests"]
    H --> I["Inline/remove/narrow incrementally"]
    I --> J["Evaluate change impact, dependencies, and maintenance cost"]
```

A practical checklist:

1. **Pose a concrete task:** change a tuition discount, add a course type, swap a vendor, or fix a config-loading bug?
2. **Trace the path from entry point to decision.** Mark which layers only forward, which hold rules, and which protect I/O or contracts.
3. **Count real variants, not imagined ones.** Check tenants, environments, plugins, and external-repo consumers where relevant.
4. **List options and valid combinations.** Does each flag have an owner, data source, precedence rule, and tests?
5. **Check change history.** Did previous rule additions need the abstraction, or did the abstraction itself create complexity?
6. **Evaluate maintenance pain:** files edited, time to understand flow, test setup, config errors, and reproducibility.
7. **Pick the smallest step:** narrow inputs, drop a valueless wrapper, simplify branches, or keep boundaries when needed.
8. **Lock the contract:** test results, error codes, side effects, data versions, and related APIs.
9. **Change and verify:** run appropriate tests, review diffs, confirm no loss of rollback or integration capabilities.
10. **Record the decision:** which mechanisms stay due to real demand, which were removed as unjustified, and what remains unverified.

### Evaluation Template per Abstraction

| Field | Question |
| --- | --- |
| Name | `PricingRuleRegistry`, `fallbackPolicyId`, ... |
| Purpose | Contract, I/O isolation, variant, or forwarding only? |
| Requirement source | Ticket, use case, ADR, contract, operations? |
| Real users | Callers, implementations, tenants, plugins, configs? |
| Supported variants | How many, and how do they differ in behavior? |
| Cost | Layer count, runtime errors, tests, configs, versioning? |
| Removal risk | API, side effects, rollback, historical data? |
| Action | Keep, narrow, migrate incrementally, defer? |

## 16. Case Exercise: Course Promotion Engine

A project has **confirmed** product requirements:

- There are only two course types: `REGULAR` and `COMMUNITY`.
- `COMMUNITY` is free.
- `REGULAR` gives **10%** off for `PREMIUM` learners.
- No discount stacking exists yet.
- Issued invoices must never be recalculated automatically.

The development team creates the following API:

```ts
type DiscountConfig = Readonly<{
  courseType: "REGULAR" | "COMMUNITY";
  membershipTier: "STANDARD" | "PREMIUM";
  baseFeeVnd: number;
  allowStacking?: boolean;
  preferredPolicyId?: string;
  secondaryPolicyId?: string;
  enableExpressionEngine?: boolean;
  customRate?: number;
  useAlternateRounding?: boolean;
}>;

interface DiscountPlugin {
  key: string;
  apply(context: DiscountConfig): number;
}

interface DiscountPluginFactory {
  create(name: string): DiscountPlugin;
}

function priceCourse(
  config: DiscountConfig,
  factory: DiscountPluginFactory
): number {
  const plugin = factory.create(config.preferredPolicyId ?? "default");
  return plugin.apply(config);
}
```

Solve the following questions:

1. **Spot signs:** which options have no confirmed use cases? Which interface/factory layers require verification rather than being immediately declared redundant?
2. **Count states:** with `allowStacking`, `enableExpressionEngine`, and `useAlternateRounding`, how many theoretical boolean combinations exist if each takes two values? Why should we not assume every combination is valid?
3. **Define minimal contract:** which values are actually needed for the current rules?
4. **Write a pure alternative:** return the right amount for the three basic cases; keep COMMUNITY free with priority.
5. **Explain when plugins should be kept:** e.g., multiple independent teams implementing policies, externally loaded plugins with stable contracts.
6. **Name three risks when removing the factory:** which APIs, runtime configs, versions, or rollbacks could break?
7. **Design tests:** include COMMUNITY + PREMIUM, STANDARD + REGULAR, PREMIUM + REGULAR, boundary inputs, and historical invoices.
8. **Write a conclusion note:** pick one component to keep, one removable after verification, and one unknown to investigate.

### Reference Hints

- Fields `allowStacking`, `secondaryPolicyId`, `enableExpressionEngine`, `customRate`, and `useAlternateRounding` are **candidates for premature generalization**, if no callers or contracts exist for them. Check external configuration sources before removing.
- Three booleans have **2³ = 8 theoretical combinations**. The product only confirms a small set of behaviors; do not treat 8 combinations as 8 valid requirements.
- A simple calculator needs `baseFeeVnd`, `courseType`, and `membershipTier`; it does not need a multi-option `DiscountConfig`.
- If the `DiscountPlugin` class or interface is a **public extension contract** for external parties, keeping it can be right even with one internal implementation.
- If removal causes historical invoices to be **recalculated at current rates**, that is a critical contract failure, even if unit tests for the new pricing pass.
- One option is to use `calculateEnrollmentFeeVnd` from earlier, only after verifying existing option variants are no longer used or supported.
- Tests should protect the free COMMUNITY logic, rounding, amount bounds, and versions/snapshots of old transactions.
- **Do not score architecture by the number of deleted interfaces**; explain why the remaining layers serve concrete responsibilities.

## 17. Key Takeaways

**Premature Generalization is the gap between the capabilities a design prepares for and the capabilities the product actually needs.** That gap often surfaces as hard-to-trace intermediate abstraction layers, parameters creating meaningless combinations, or configuration engines far more powerful than business requirements.

When evaluating an abstraction, ask three questions:

1. **What real need, variant, or risk justifies it?**
2. **What change, testing, and operational costs arise because of that mechanism?**
3. **Will keeping, narrowing, or removing it preserve contracts and make the next change easier to understand?**

A maintainable design is neither a design **with zero abstractions** nor a design that makes everything configurable. It is a design **abstract enough to solve understood needs, clear enough to verify, and flexible enough to change when new evidence arrives**.

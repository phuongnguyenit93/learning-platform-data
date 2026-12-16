# Verifying Re-Extensibility After Removing Unneeded Generalization

## Learning Objectives

After this lesson, you will be able to:

- Explain **Premature Generalization / Speculative Generality** and distinguish structures backed by usage evidence from abstractions built solely for a future possibility.
- Accurately describe **re-extensibility**: meeting a new requirement with acceptable change scope, risk, and cost—rather than maintaining every possible interface or plug-in slot upfront.
- Design a **before – after – when a real variant arrives** verification test to confirm simplification did not turn code into a rigid structure.
- Use **specifications, callers, regression tests, change history, and metrics** to decide whether to keep, remove, or reintroduce an extension point.
- Choose refactoring techniques by context: **Inline Class, Collapse Hierarchy, Inline Method, Remove Parameter, Extract Method/Policy, Introduce Strategy**, or keep the existing structure when it holds real value.

## 1. What Problem Is Premature Generalization?

A design usually needs to balance two goals: solving **current needs** clearly and enabling responses to **new needs** later.

**Premature generalization** appears when a system introduces layers, parameters, interfaces, configurations, registries, or plugin mechanisms to serve **unconfirmed** variants, making active parts harder to read and maintain.

For instance, an application that **has only one standard shipping fee** already builds:

- An interface for many future fee algorithms.
- A registry selecting algorithms by name or enum.
- A context object carrying unused fields for holidays, membership tiers, markets, and campaigns.
- Multiple configuration points, factories, and adapters for nonexistent choices.
- A test suite mostly verifying that forwarding layers wire together.

Those techniques are not inherently wrong. They can be very helpful in systems with **genuinely existing** variants, integration interfaces that must stay stable, or committed plugin requirements. The smell lies in **paying generalization costs immediately while value remains speculative**.

You can picture two symmetrical hazards:

| Extreme | Possible Consequence |
| --- | --- |
| **Overly premature generalization** | Readers must trace many unused layers and capabilities; tests, configs, and dependencies grow heavy |
| **Unverified simplification** | Deletes valuable boundaries and ties policies into many callers; a later real variant forces widespread edits |
| **Just-enough, evolvable design** | Keeps only justified concepts and contracts; when a new requirement is confirmed, extends at the right owner with protective tests |

The goal of this lesson is verifying **the third pole**, not merely "deleting as many classes as possible."

### YAGNI and Changeability Do Not Conflict

**YAGNI** (*You Aren't Gonna Need It*) reminds us not to pre-implement unneeded features. That does not mean neglecting good structure: clear domain names, sound responsibilities, meaningful tests, and proper dependency direction **already make change easier today**.

A codebase without a `ShippingFeePolicy` interface can still be easy to extend if fee logic is concentrated in one clearly named class. Conversely, a system with dozens of interfaces can still be hard to extend if every variant forces editing multiple enums, factories, configs, and callers.

## 2. What Does "Re-Extensibility" Mean?

Here **re-extensibility** means the ability to add a confirmed requirement **after removing redundant generality**, without forcing the team to rewrite the core or alter unrelated behavior.

Assess it using verifiable questions:

1. **Locating the right place:** can developers identify which component owns the rule needing change?
2. **Scope of edits:** does a new variant require editing many unrelated places or only a few justified locations?
3. **Preserving old behavior:** do tests for existing features keep passing without changing expected values outside scope?
4. **Preserving contracts:** are APIs, historical data, configurations, and consumers protected from unexpected changes?
5. **Local restructuring:** if an interface/strategy becomes genuinely needed, can it be introduced around the rule owner without gathering scattered logic from many callers?
6. **Acceptable cost:** does any new abstraction have fewer layers, types, and conditionals relative to its proven benefit?

**You cannot prove a design will satisfy every future requirement.** You can only verify against **credible scenarios**, and then document the limits of your conclusion.

### "Easy to Extend" Does Not Mean "Never Editing Old Code"

The Open–Closed Principle is often understood as avoiding unnecessary edits to stable logic when adding variants. Yet not every edit to an existing method is bad. A clear two-branch `switch` can be easier to understand and safer than a dynamic registry for a small system.

A better question is: **is the change path centralized, contract-clear, and well tested?**

## 3. Running Example: Shipping Fee Calculation with One Policy

Suppose a retail app currently supports only **standard delivery** with illustrative rules:

- Eligible subtotal of **500,000 VND or more** receives free shipping.
- Valid orders below the threshold incur a flat fee of **30,000 VND**.
- Input subtotal is a non-negative integer in VND.
- There is no express delivery, zone-based pricing, or membership-tier policy yet.

These are **assumptions serving the lesson**, not universal policies for commercial systems. A real project must confirm pre-/post-discount totals, calculation timing, finalized fees, and financial limits.

### 3.1. Generalized Design Before Variants Exist

Abbreviated Java example:

```java
record FeeContext(
    long eligibleSubtotalVnd,
    String regionCode,
    String membershipTier,
    boolean holiday
) {}

interface FeeRule {
    long calculate(FeeContext context);
}

final class StandardFeeRule implements FeeRule {
    @Override
    public long calculate(FeeContext context) {
        long total = context.eligibleSubtotalVnd();

        if (total < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return total >= 500_000L ? 0L : 30_000L;
    }
}

enum FeeMode {
    STANDARD
}

final class FeeRuleEngine {
    private final java.util.Map<FeeMode, FeeRule> rules;

    FeeRuleEngine(java.util.Map<FeeMode, FeeRule> rules) {
        this.rules = java.util.Map.copyOf(rules);
    }

    long feeVnd(FeeMode mode, FeeContext context) {
        FeeRule rule = rules.get(mode);
        if (rule == null) {
            throw new IllegalArgumentException("Unsupported fee mode");
        }
        return rule.calculate(context);
    }
}
```

Calling this code also requires building the registry and unused data:

```java
FeeRuleEngine engine = new FeeRuleEngine(
    java.util.Map.of(FeeMode.STANDARD, new StandardFeeRule())
);

long fee = engine.feeVnd(
    FeeMode.STANDARD,
    new FeeContext(450_000L, "P1", "BASIC", false)
);
// fee == 30_000L
```

`regionCode`, `membershipTier`, and `holiday` **do not participate in the calculation**. The registry has only one mode, and `FeeRuleEngine` mainly selects one implementation and forwards the call.

**Code smell hypothesis:** the system pays costs for multiple unrequested variants, whereas a single simple policy could be expressed directly.

Do not delete them immediately if those parts protect **published APIs, plugin contracts, dependency direction, or configurations used by external systems**. This hypothetical example describes an internal module without such constraints; real decisions require evidence.

### 3.2. Seeing the Cost at Callers and Tests

In the example, to compute one fee, callers must know:

- Selecting `FeeMode.STANDARD`, even though no second choice exists.
- The `FeeContext` structure with three irrelevant fields.
- How the registry maps modes to rules.
- How unregistered modes are handled.

These components do not automatically make it easier to change the threshold from 500,000 VND to 700,000 VND; in the example, the real decision still sits on a single line inside `StandardFeeRule`.

If tests focus on verifying the registry returns the right instance rather than business cases **below/at/above the threshold**, testing costs increase without proportional behavioral protection.

## 4. After Removing Redundant Generality: Minimal Design with Clear Responsibility

For the exact current requirement, a concrete policy suffices:

```java
final class StandardShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Caller:

```java
StandardShippingFeePolicy policy = new StandardShippingFeePolicy();

long fee = policy.feeVnd(450_000L);
// fee == 30_000L
```

What was **removed**?

- Mode enum when only one option exists.
- Registry and forwarding layer providing no distinct contract.
- Context carrying unused information.
- Interface dedicated solely to hypothetical strategies.

What was **kept**?

- **A single place owning** the fee rule.
- Clear method name and currency unit.
- Valid input checking.
- Boundary between **fee calculation** and other side effects like payment, saving orders, or sending emails.

Precisely what was kept ensures future extension will not require **hunting down and gathering logic from many places**.

### Two Structure Diagrams

```mermaid
flowchart TB
    subgraph Before["Before: generalized for nonexistent variants"]
        A["Checkout / caller"] --> B["FeeMode + FeeContext"]
        B --> C["FeeRuleEngine / registry"]
        C --> D["FeeRule interface"]
        D --> E["StandardFeeRule"]
    end
    subgraph After["After: only the current policy"]
        F["Checkout / caller"] --> G["StandardShippingFeePolicy"]
    end
```

**Note:** a simpler diagram does not by itself prove the system is better. You must verify that contracts and tests are preserved and that changes remain feasible when real variants appear.

## 5. Protecting Behavior Before Simplifying

Before removing an extension point, define **the external behavior to preserve**. For the example policy, the table below serves as a simple contract:

| Eligible Subtotal | Expected Fee | Why Test This? |
| ---: | ---: | --- |
| -1 VND | Throws `IllegalArgumentException` | Invalid input |
| 0 VND | 30,000 VND | Smallest valid case |
| 499,999 VND | 30,000 VND | Just below threshold |
| 500,000 VND | 0 VND | **Exactly at threshold** |
| 500,001 VND | 0 VND | Just above threshold |
| 900,000 VND | 0 VND | Above threshold |

Some JUnit 5 tests for the simplified design:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StandardShippingFeePolicyTest {
    private final StandardShippingFeePolicy policy =
        new StandardShippingFeePolicy();

    @Test
    void chargesBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void waivesFeeAboveThreshold() {
        assertEquals(0L, policy.feeVnd(500_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(-1L)
        );
    }
}
```

**Evidence we can draw:** the tested cases remain correct after refactoring. **What we cannot yet conclude:** all integrations and consumers are unaffected; verifying that requires inspecting callers, configs, public APIs, and running corresponding tests.

A real refactoring must compare **before and after**, not just write new tests matching the new implementation. If legacy behavior violated requirements, separate **bug fixes** from **structural changes** so root causes stay easy to verify.

## 6. A Real New Requirement Arrives: What Must Be Verified Now?

Sometime later, business confirms launching **express delivery (EXPRESS)**.

New business assumptions:

- **STANDARD** keeps the old rule: 30,000 VND fee, or free from 500,000 VND.
- **EXPRESS** has a flat fee of **60,000 VND**, with no free shipping at the standard threshold.
- Both methods share the same `eligibleSubtotalVnd` definition and require non-negative input.
- Each method is chosen **before generating a quote**.
- Once an order is finalized, the system saves the selected fee and method; historical invoices **are never recalculated** under new policies.

The core question of the lesson:

> **After deleting the earlier registry and context, can we add EXPRESS cleanly, keep STANDARD correct, and avoid widespread edits?**

If the answer is yes with reasonable effort, removing redundant generality **did not mean "locking down" the design**.

### 6.1. Pick Meaningful Verification Scenarios

Do not verify using vague requests like "can add any arbitrary fee type." Write a concrete requirement:

| Attribute | Existing STANDARD | New EXPRESS |
| --- | --- | --- |
| Fee below 500,000 VND | 30,000 VND | 60,000 VND |
| Fee at 500,000 VND | 0 VND | 60,000 VND |
| Fee above 500,000 VND | 0 VND | 60,000 VND |
| Input type | Non-negative integer VND | Non-negative integer VND |
| Side effects | Pure fee function | Pure fee function |
| Consumers | Quote flow | Quote flow and persisting delivery choice |

The table shows the EXPRESS requirement **is confirmed**, no longer an anonymous assumption.

### 6.2. Minimal Extension: Enum and One Named Dispatch Point

When there are only two stable options, keeping two clear formulas and selecting via a coordinating method works well:

```java
enum DeliveryOption {
    STANDARD,
    EXPRESS
}

final class ExpressShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return 60_000L;
    }
}

final class ShippingFeeService {
    private final StandardShippingFeePolicy standard =
        new StandardShippingFeePolicy();
    private final ExpressShippingFeePolicy express =
        new ExpressShippingFeePolicy();

    long feeVnd(DeliveryOption option, long eligibleSubtotalVnd) {
        if (option == null) {
            throw new IllegalArgumentException("Missing delivery option");
        }

        return switch (option) {
            case STANDARD -> standard.feeVnd(eligibleSubtotalVnd);
            case EXPRESS -> express.feeVnd(eligibleSubtotalVnd);
        };
    }
}
```

At this stage:

- The existing STANDARD policy continues to be used, **not duplicated**.
- EXPRESS owns its own responsibility and can be tested independently.
- One coordination layer selects delivery option **according to real demand**.
- No dynamic registry, classloader, or reserved config fields are needed if the system has no such requirement.

A two-branch `switch` located right where the choice belongs can be a **good-enough** design. Having a second choice arrive does not automatically mandate creating a Strategy.

### 6.3. Testing the Extension and Regression

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    private final ShippingFeeService service =
        new ShippingFeeService();

    @Test
    void standardRemainsUnchangedBelowThreshold() {
        assertEquals(
            30_000L,
            service.feeVnd(DeliveryOption.STANDARD, 499_999L)
        );
    }

    @Test
    void standardRemainsFreeAtThreshold() {
        assertEquals(
            0L,
            service.feeVnd(DeliveryOption.STANDARD, 500_000L)
        );
    }

    @Test
    void expressHasFixedFeeOnBothSidesOfThreshold() {
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 499_999L)
        );
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 500_000L)
        );
        assertEquals(
            60_000L,
            service.feeVnd(DeliveryOption.EXPRESS, 800_000L)
        );
    }

    @Test
    void invalidInputsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.feeVnd(DeliveryOption.EXPRESS, -1L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> service.feeVnd(null, 100_000L)
        );
    }
}
```

These tests state two independent facts: **STANDARD behavior did not change** and **EXPRESS satisfies the new spec**. This is evidence that the new design can absorb a variant within the example scope, not proof that every future feature will be effortless to add.

### 6.4. Checking the Path of Finalized Data

A real application does more than compute fees. Delivery method and fee amounts typically flow into orders, invoices, notifications, and reports.

Confirm that:

1. Selected delivery option and calculated fee share the same **effective timestamp**.
2. Finalized values are stored completely; viewing old orders never recalculates under new policies.
3. APIs and historical data handle past orders that only had STANDARD.
4. Delivery or payment integration failures do not cause mischarged fees, duplicate retries, or unintended state changes.

If the team must update API, storage, UI, and test layers to add a new delivery choice, that may be **legitimate cross-layer work**, not automatically **Shotgun Surgery**. The smell is corroborated when **the exact same fee decision** is duplicated across multiple places.

## 7. When Is Re-Introducing an Interface or Strategy Reasonable?

If later more delivery methods arrive:

- With distinct partners and rating sources.
- With independently changing algorithms.
- With differing regional policies and effective schedules.
- With a committed need to swap implementations via DI or plugins.

Then creating a shared contract **is no longer unfounded generalization**.

One option:

```java
interface ShippingFeePolicy {
    long feeVnd(long eligibleSubtotalVnd);
}

final class StandardPolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}

final class ExpressPolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return 60_000L;
    }
}
```

This is a **later evolutionary step**, not a layer to add simultaneously with the design in section 6. In real transitions, use **Extract Interface / Introduce Strategy** and have **existing** implementations conform to the interface, rather than creating two competing sets of differently named policy classes.

### Using the New Extension Point According to Real Demand

A policy-selecting component can hold a mapping for confirmed choices:

```java
final class ShippingFeeService {
    private final java.util.Map<DeliveryOption, ShippingFeePolicy> policies;

    ShippingFeeService(
        java.util.Map<DeliveryOption, ShippingFeePolicy> policies
    ) {
        this.policies = java.util.Map.copyOf(policies);
    }

    long feeVnd(DeliveryOption option, long subtotalVnd) {
        ShippingFeePolicy policy = policies.get(option);
        if (policy == null) {
            throw new IllegalArgumentException("Unsupported delivery option");
        }
        return policy.feeVnd(subtotalVnd);
    }
}
```

Configuration can be initialized explicitly with supported implementations:

```java
ShippingFeeService service = new ShippingFeeService(
    java.util.Map.of(
        DeliveryOption.STANDARD, new StandardPolicy(),
        DeliveryOption.EXPRESS, new ExpressPolicy()
    )
);
```

**Difference from the initial design:** the interface and mapping appear **after multiple real policies and a verified selection need exist**. They serve the present problem rather than a collection of "might happen" scenarios.

Even at this point, a registry is not automatically better than a clear `switch`. Consider **variant-addition frequency, deployment boundaries, ownership, and configuration cost**.

### Risk of Recreating the Exact Old Problem

When "re-extending," do not bring back the entire `FeeContext` containing membership, holiday, and campaign fields **if the new policies do not need them**.

If some delivery methods truly need `ShippingRegion` or `ShipmentWeight`, define **meaningful inputs** matching confirmed requirements. A context type loaded with nullable fields and reserved flags can still cause Primitive Obsession, Data Clumps, or disguised Long Parameter List.

## 8. Verification Method via Change Scenarios

A **change scenario / change probe** is a design test: take a concrete requirement and trace what the team would need to modify. Experimental code need not enter production; the goal is checking evolvability.

### 8.1. Three Scenarios to Test

| Scenario | What to Prove | Risks Exposed |
| --- | --- | --- |
| **A. Raise STANDARD threshold** from 500,000 VND to 700,000 VND | Single place owns the threshold, STANDARD tests adjust cleanly, EXPRESS stays unaffected | Duplicate Code, rule-level Shotgun Surgery |
| **B. Add EXPRESS** with a flat fee | Variant added cleanly, STANDARD unchanged | Overly rigid design or redundant abstraction |
| **C. Add a carrier partner needing region data** | Data and policy live at the right boundary without forcing every caller to depend on an adapter | Feature Envy, Large Class, bloated context |

This lesson focuses on **re-extensibility**, yet **never use infinite imagined scenarios** to justify keeping a complex framework from day one. Pick scenarios grounded in roadmaps, discussed requirements, change history, or real contractual risks.

### 8.2. Read Edit Scope, Do Not Just Count Files

In a design drill (or disposable prototype branch), record:

- Places that must be edited to add new behavior.
- Places edited **because the same decision was duplicated**.
- Legitimate cross-layer edits: API, DB, UI, tests, event schemas.
- Existing-behavior tests that must rerun.
- Any contracts or historical data that might change unintentionally.
- New layers/fields/flags needed to implement the change.

**There is no fixed threshold** like "adding a feature may touch at most two files." A change with genuine API, data, UI, and test requirements may touch many files; what matters is that **every file has a clear reason**.

### 8.3. Record Results in a Table

| Criterion | Initial Multi-Layer Design | After Simplification | When Real Variant Added |
| --- | --- | --- | --- |
| Where STANDARD fee is calculated | StandardFeeRule | StandardShippingFeePolicy | Keeps one STANDARD policy |
| Option selection | Registry with one mode | Not needed yet | `switch` or justified registry |
| Unused data fields | Present in `FeeContext` | None | Add only requested data |
| Boundary tests | Must test rule/contract directly | Direct policy tests | STANDARD regression + EXPRESS tests |
| Places to change a policy | One place (behind many layers) | One place | One place per policy |
| Flow comprehension cost | Many forwarding paths | Lower | Modest increase justified by real demand |

The table describes **the lesson's example**, not measurements from a real repository. In your own system, fill in real observations and test results.

## 9. Verifying Through Context, Tests, and Change History

### 9.1. From Source Code: Where Do Responsibilities Live?

Inspect **callers, policies, factories, and input data**:

1. How many implementations actually exist and are used?
2. Is the interface a domain–infrastructure boundary or a committed public API?
3. Are context fields actually used by active policies?
4. Does the registry add valid decisions, lifecycle, or genuine substitutability?
5. Can a new variant sit alongside the current policy, or must it pass through pointless middle classes?
6. Is a rule duplicated across controllers, invoices, emails, or reports?
7. Does dynamic loading, external-repo config, plugins, or reflection rely on the class name being deleted?

**Especially:** a short class with one implementation **is not automatically Speculative Generality**. If the interface is an integration port keeping the domain independent of a payment SDK, keeping it can be the right choice today.

### 9.2. From Tests: Preservation and Intentional Change

When removing generality, tests must distinguish:

- **Refactoring:** existing STANDARD behavior stays unchanged for valid inputs and error cases.
- **New feature:** EXPRESS has a new contract, tested separately.
- **Business change:** changing STANDARD's threshold is an approved expected-value update, not a side effect of deleting the registry.
- **Compatibility:** supported consumers, finalized data, and configuration methods continue working.

High test coverage alone does not prove extensibility; it only reflects executed lines. For a new requirement, both **regression tests** and **acceptance tests** for the new business rule are required.

### 9.3. From Change History

Read related commits/PRs and look for evidence:

- Why was the interface/registry originally added? Was an implemented requirement attached?
- Did any of the predicted future variants ever materialize?
- When adding a choice previously, how many registration points/enums/factories did the team edit?
- Were there bugs caused by a duplicated policy or a missed configuration?
- Did multiple edits for one rule require touching unrelated places?
- Does an abstraction deemed redundant currently hold any **external contract**?

Sparse history or squashed commits may leave questions unanswered. **Do not infer "there will never be variants" from "no variants seen yet."** A more accurate conclusion is: within current scope and evidence, that generality **has no clear enough benefit yet**.

### 9.4. Decision-Support Metrics

| Signal | May Suggest | Does Not Prove |
| --- | --- | --- |
| Interfaces and active implementations count | Possible lightly used speculative layers | One implementation does not mean a useless interface |
| Unused parameters/context fields | Cost from speculative data and options | A rarely used field may still be required by a contract |
| Forwarding layers per call | Hard navigation or Middle Man/Lazy Class | Adapters/ports sometimes forward intentionally |
| Co-edit frequency of policy and registry | Each change may force multi-site updates | Valid layers can co-change due to one contract |
| Places holding the same fee decision | Duplicate Code/Shotgun Surgery risk | Must confirm same policy and timing |
| LOC/cyclomatic/cognitive complexity | Signal to read and test more closely | Does not measure whether responsibility is rightly owned |
| Tests needing fake contexts | May reflect an overly broad API | Some use-case tests legitimately need full context |
| Time/cost to add a variant in drills | Empirical evidence on evolvability | Depends on team skill, data, and requirement difficulty |

Do not use metrics to mechanically decide "drop all interfaces" or "must use Strategy upon the second variant."

## 10. Which Boundaries Should Be Kept from the Start?

Removing redundant generality **does not mean deleting every abstraction**. Some boundaries hold **immediate value** even before variants exist.

### 10.1. Value Objects Protecting Semantics and Invariants

A `Money` type can enforce currency units, block mismatched currency additions, and validate constraints. Separating `OrderId` from `CustomerId` prevents argument mix-ups. Do not delete them because "there is no second variant": **their value lies in present type safety**, not the future.

### 10.2. Ports/Adapters Preventing Wrong-Way Dependencies

An interface like `PaymentGateway` keeps the domain unaware of a payment provider's SDK. One implementation suffices to prove its **current architectural role**.

Distinguish **an extension point built for hypothetical substitution** from **a boundary isolating a dependency needed right now**.

### 10.3. Public Contracts or Released Plugins

If the system already lets external consumers use an interface/registry, removing it can be a **contract change**, no longer a local refactoring.

Check APIs, library versions, reflection, DI, SPI/ServiceLoader, class names in config, and compatibility before removing.

### 10.4. Historical Data and Policy Versioning

A simple policy can change, yet issued invoices must keep **the finalized transaction outcome**. Do not "simplify" by having every screen recompute from the active policy. That is a **business invariant**, not redundant generality.

### 10.5. Tests Protecting Legacy Behavior

Dropping a framework does not mean dropping valuable tests. Tests describing fee thresholds, invalid inputs, and finalized outputs remain **assets for future extension**.

## 11. Appropriate Refactoring Techniques

| Investigation Shows | Technique to Consider | Post-Change Verification |
| --- | --- | --- |
| Class only forwards, has no distinct contract | **Inline Class / Remove Middle Man** | Callers clearer, no lost boundary/runtime behavior |
| Method wraps one call without adding intent | **Inline Method** | Does not break public APIs; clear tests and navigation |
| Inheritance layer for nonexistent variants | **Collapse Hierarchy** | No needed subtype contracts/annotations/serialization |
| Parameters or fields reserved only for unused features | **Remove Parameter / Remove Field** | Callers, data, and compatibility verified |
| Registry/map for a single internal implementation | **Simplify selection**, use implementation directly | Policy keeps single owner, config/DI unbroken |
| One policy's logic duplicated after removing shared layer | **Extract Method / Extract Class / named shared policy** | Reduces copies of **the same business rule** |
| Real variants have independent lifecycles and algorithms | **Extract Interface / Introduce Strategy** when demand suffices | Adding new variant does not break old ones |
| Generality truly protects contracts and dependencies | **Keep intact**, document rationale | Evidence of role recorded, matching contract tests |

**Do not mix multiple goals:** when removing a registry, keep the fee policy intact. When adding EXPRESS, write tests for the new behavioral change. When changing fee thresholds, update business specs and tests separately.

## 12. Avoiding Regressions on the Second Extension

A practical risk is that the newly simplified code leads developers to add features by **copying logic** into each caller. Removing excess generality would then cause **Duplicate Code** and potentially **Shotgun Surgery**.

For example, do not let checkout, email, and invoice re-implement the formula themselves:

```java
// Checkout:
long fee = total >= 500_000L ? 0L : 30_000L;

// Email:
long fee = total >= 500_000L ? 0L : 30_000L;

// Invoice:
long fee = total >= 500_000L ? 0L : 30_000L;
```

Even after removing the redundant registry, **the rule must retain one place of responsibility**. Components consuming a finalized order should use **the stored fee** when business rules require it, rather than recomputing under the current policy.

Once EXPRESS arrives, ask:

- At which layer is delivery service type chosen?
- Which layer owns **how** the fee is calculated?
- When is the fee **finalized**, and where do other components read it from?
- Which places genuinely need to know about EXPRESS due to real responsibility, rather than selection flags propagating through functions?
- Does adding one new method force editing multiple conditional tables and string literals across unrelated layers?

This verifies **architectural extensibility**, not just whether a single function passes.

## 13. When Is a Re-Extensibility Conclusion Trustworthy?

A sound conclusion states **evidence, limitations, and remaining costs**.

### Acceptable Criteria

- **Old behavior tested:** below/at/above threshold, invalid inputs, and key integration scenarios.
- **New behavior has clear contract:** EXPRESS uses a flat 60,000 VND fee per example.
- **Clear policy ownership:** formulas are not duplicated inside callers.
- **Justified edit scope:** fee logic is centralized; layers edited for valid API/data/test reasons are noted separately.
- **Compatibility risks checked:** consumers, configs, historical data, and serialization inspected where relevant.
- **New abstractions are purposeful:** interfaces/strategies added only when genuinely needed for variants, swapping, or boundaries.
- **No unreasonable obscurity added:** developers can trace a requirement from caller to decision point.

Not every criterion must be "measured by a single number." Decision quality rests on **rationale and verification**.

### Criteria Signaling the Design Needs Review

- Adding EXPRESS forces editing the same condition in checkout, invoice, and email.
- Adding one variant requires updating piles of factories, registries, mappings, and flags with no distinct value.
- Callers cannot tell which policy applies or unintentionally use mismatched configs.
- Business tests cannot run without spinning up a full database/HTTP stack for a pure calculation.
- Removing a boundary caused the domain to depend on SDKs or external data previously isolated properly.
- Adding a new fee version unexpectedly alters historical invoice amounts.

If these symptoms appear, diagnose **the root cause** rather than automatically reverting to the entire original generic framework.

## 14. Recording the Decision and Revisit Conditions

A short record helps prevent both extremes: "delete everything for YAGNI" and "keep every abstraction just in case."

```text
Candidate:
  FeeRuleEngine + FeeContext + FeeRule for a single STANDARD policy.

Suspect issue:
  Premature generalization; registry has only one mode,
  region/tier/holiday fields have no active behavior.

Context:
  STANDARD fee calculation is confirmed.
  No demand for plugins, dynamic config, or external API.

Evidence from code/callers:
  One active implementation.
  Actual rule concentrated in StandardFeeRule.
  Must check DI, reflection, config, and public contracts before deletion.

Evidence from tests:
  Guards negative input, below/at/above threshold.
  Verifies quote, fee persistence, and reading finalized transactions.

Planned refactoring:
  Create concrete StandardShippingFeePolicy.
  Remove valueless registry/context/enum.
  Keep thresholds and calculation unchanged.

Verification extension scenario:
  Add EXPRESS with flat 60,000 VND fee.
  Keep STANDARD tests and add EXPRESS tests.
  Confirm finalized order amounts stay unchanged.

Counter-evidence:
  If registry is a public SPI or has real consumers/plugins,
  need a compatibility plan instead of direct removal.

Conclusion:
  PROPOSE SIMPLIFY / KEEP / INSUFFICIENT EVIDENCE
  (fill in after actual investigation)

Revisit condition:
  Demand to add multiple independent policies, dynamic config,
  or plugin distribution contracts is confirmed.
```

These entries are **only an analysis template**, not evidence already tested in a repository. In a real pull request, state exact tests run, investigation scope, and unknowns.

## 15. Common Mistakes

1. **"YAGNI means deleting every interface."** An interface can be a necessary boundary even with one implementation.
2. **"Being extensible means having a registry from day one."** A small, well-tested policy with clear responsibility can also be easy to extend later.
3. **"The more classes deleted, the better."** If doing so couples the domain to infrastructure or duplicates policies, the design gets worse.
4. **"To prove extensibility, you must pre-build every hypothetical variant."** Building speculative branches is the very problem to avoid.
5. **"Adding EXPRESS must not touch any existing code."** A dispatch point or contract may legitimately need edits; what matters is scope and risk.
6. **"Green tests after changing code are enough."** You need regression tests for STANDARD, tests for the new feature, and appropriate data/integration boundary tests.
7. **"Two policies with the same formula today should be merged into one."** If they have different lifecycles and reasons to change, merging policies creates false coupling.
8. **"Using Map/Strategy for two choices is always easier to maintain than switch."** Weigh stability, variant count, and configuration overhead.
9. **"Deleting an internal interface cannot break anything."** Reflection, DI, SPI, plugins, serialization, or external consumers may remain; verify scope.
10. **"High coverage proves extensibility."** Coverage reflects test execution; changeability requires additional evidence from callers, design, and scenario probes.
11. **"Structural changes and policy changes should happen together."** Mixing refactoring with business changes obscures regression causes.
12. **"Few historical changes prove an abstraction is useless."** A stable boundary can itself be the design value worth keeping.

## 16. Applied Exercises

### Scenario A — Reporting System with Only PDF

A team created `ReportPlugin`, `ReportPluginRegistry`, and `ReportContext` with over ten fields, yet the app currently supports only PDF. Someone proposes deleting the registry and calling `PdfReportGenerator` directly.

**Questions:**

1. Which contracts must be verified before dropping the registry (DI, plugins, external consumers, config files)?
2. If CSV is later added per a confirmed requirement, how would you evaluate re-extensibility?
3. When is a single named dispatch point sufficient, and when should an interface/provider be used?
4. What evidence would make you decide to **keep** the registry right now?

**Hint:** "One implementation" is insufficient to conclude; distinguish a speculative registry from an actively supported plugin mechanism.

### Scenario B — Shipping Fee with a New Scenario

The system was simplified from `FeeRuleEngine` to `StandardShippingFeePolicy`. New requirement: express delivery costs 60,000 VND with no free shipping at the standard threshold.

**Questions:**

1. Write a test matrix preserving STANDARD behavior and adding EXPRESS.
2. Point out which class/method must change when using a `switch`; when does `Strategy` become worthwhile?
3. Why should checkout and invoice **not recompute the fee formula themselves**?
4. If adding EXPRESS changes fees on old STANDARD orders, what type of bug is that?
5. Which edit scope would you record as legitimate, and which would indicate Shotgun Surgery?

### Scenario C — Validation Policy with Only One Rule

An API has a `ValidationStrategy` interface with one implementation, yet the interface shields the domain from a third-party validation library.

**Questions:**

1. Is this definitely premature generalization?
2. What happens if every entity calls the external SDK directly?
3. If the library changes its API, how does edit scope compare before and after?
4. Which tests and contract documents demonstrate the boundary's present value?

**Hint:** **one implementation does not mean a redundant interface** if it protects an existing dependency.

### Scenario D — Adding a Variant Bloats the Context

A `PricingContext` originally had five reserved fields. After simplifying, the team adds a zone-pricing variant, and then proposes restoring the context with fifteen optional fields "for easy future expansion."

**Questions:**

1. Which data does the new variant actually need?
2. Can a value object like `ShippingRegion` and an appropriate policy replace the multi-purpose context?
3. Which fields belong to the contract of all policies, and which belong to one variant?
4. What tests would detect passing wrong configs or violating an invariant?
5. What is the stopping point for generalization once the current variant is satisfied?

### Capstone Exercise — Re-Extensibility Verification Record

Pick a structure that currently has multiple interfaces, registries, or optional parameters without multiple confirmed variants. Fill out the table:

| Question | Evidence to Gather |
| --- | --- |
| What is the current problem? | Callers, where rules are decided, navigation cost |
| Which parts hold real value? | Boundaries, public contracts, invariants, substitution needs |
| Which parts are merely speculative? | Unused options, modes, context fields, factories |
| What behavior must be protected? | Boundary input tests, errors, side effects, and historical data |
| A grounded extension scenario? | Concrete requirement, owner, acceptance criteria |
| Edit scope when extending? | Policy owner, and why API/DB/UI/tests change |
| Remaining risks? | Coupling, compatibility, missing tests, external consumers |
| When to re-introduce abstraction? | Multiple independent behaviors or proven boundaries exist |

Finally, state a conclusion **KEEP / SIMPLIFY / NEED MORE EVIDENCE** with reasons. Simplifying today and **creating a better abstraction later** when the problem becomes clearer is not admitting failure—it is controlled evolutionary design.

## Takeaways

**Removing premature generalization does not mean abandoning extensibility.** What must be kept are **a single owner of the rule, clear responsibilities, verified contracts, and behavior-protecting tests**. When a real variant appears, probe a concrete change scenario: is adding the new feature localized, is legacy behavior intact, is a new abstraction needed, and is its cost justified? Use context, tests, history, and metrics to choose **simplifying, re-extending, or keeping valuable boundaries**, rather than building speculative frameworks or deleting every interface mechanically.

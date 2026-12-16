# Evaluating an Abstraction by Purpose, Scope, and Usage Cost

When encountering **Duplicate Code**, **Long Method**, or **Large Class**, a common reflex is introducing a shared function, interface, base class, or configurable rule engine. Those techniques can improve design, yet adding abstraction alone does not guarantee clearer or more maintainable code. A good abstraction must help developers work with **the right concept**, hide unnecessary details, and allow changes in the right owner at reasonable cost.

This lesson belongs to the **Design Foundations** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module aims to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, then **cross-check context, tests, and metrics** to select refactorings rather than reacting mechanically to warnings. Here, we practice evaluating an abstraction along three questions:

1. **Purpose:** What concept or responsibility does the abstraction represent; what practical pain does it solve?
2. **Scope:** Who needs it, who owns it, which details must be hidden, and which variants truly share the same contract?
3. **Usage cost:** What extra costs do callers, readers, testers, and maintainers pay to use it?

## 1. What Is an Abstraction in Software Design?

An **abstraction** is a way of describing a capability, concept, or rule through the characteristics that matter to consumers, without forcing consumers to depend on every implementation detail. It can be:

- A **function** expressing a business rule: calculating payable total from an order.
- A **data type** expressing an invariant: monetary amounts in smallest currency units.
- A **module** grouping behaviors with the same reason to change: order pricing policy.
- An **interface** expressing a capability multiple implementations can fulfill: notification gateway.
- An **adapter** shielding the application from external SDK or protocol details.

Not every abstraction needs an interface, inheritance, or famous pattern. A well-named **pure function** with clear inputs and outputs is already a useful abstraction. Conversely, a system of factories, registries, generic handlers, and delegation layers may merely relocate complexity.

An important distinction:

| Concept | Description | Check Question |
| --- | --- | --- |
| **Abstraction** | Defines the contract or meaning needed by callers, hiding irrelevant details | Can the caller state *what* to do without knowing *how* it is carried out? |
| **Encapsulation** | Keeps data/state/implementation details inside a controlled boundary | Does changing internals force callers to change too? |
| **Reuse** | Multiple places share code or a capability | Do those places genuinely share a rule, or merely match syntactically? |
| **Generalization** | Creates a contract covering multiple cases/variants | Do the variants share sufficiently stable invariants and reasons to change? |

A design can have high reuse yet poor abstraction: every business flow squeezed through one function accepting an arbitrary config object. Another design uses almost no inheritance yet has strong abstraction: domain operations have clear names, data is controlled, and dependencies cross sensible boundaries.

## 2. First Axis: Evaluating **Purpose**

Before creating or changing an abstraction, state its purpose in one verifiable sentence:

> "This abstraction is responsible for **X**, so that when **Y** changes, developers only need to understand/edit **Z** while preserving **contract H**."

Example:

> "The pricing module owns current discount rules; when VIP rates change, checkout and quote preview share the same outcome without duplicating the formula."

This statement names the **rule**, **reason to change**, and **consumers**. By contrast, "create `BaseManager` to make code cleaner" says nothing about what actually improves.

### 2.1. A Real Reason to Change

One sign of a well-purposed abstraction is that the behaviors grouped inside share **the same reason to change**. When the team updates the discount rule, every consumer must get consistent results. Placing the calculation under one clear owner reduces risks of **Shotgun Surgery** and **Duplicate Code**.

Yet two similar-looking blocks do not automatically share a reason to change:

- Pricing new transactions and reading historical invoices might both apply a 10% discount today, yet historical invoices must preserve the policy in effect at purchase time.
- API v1 and v2 may share many fields yet must evolve independently for compatibility.
- Two reports with identical date formatting serving different countries or contracts may diverge later.

Merging behaviors with **different change cadences** just to delete repetition can force future edits to add conditionals, mode flags, and exception checks. The abstraction then binds parts that belonged apart.

### 2.2. Names and Contracts Reflect the Right Concept

Names should help readers predict **semantics**, rather than merely describing mechanics. For example:

| Vague Name | Better Name If Matching Business Domain | Rationale |
| --- | --- | --- |
| **DataHelper** | **OrderPriceCalculator** | Clarifies the data type and rule owned |
| **processItem** | **calculateShippingFee** | Callers understand the expected outcome |
| **GenericManager** | **InvoiceRepository** or **InvoiceService** per responsibility | Bounds the concept; avoids a place managing everything |
| **executeRule(type, flags, data)** | **calculatePayableCents(order)** if only one pricing rule exists | Removes type codes and flags from callers |

A good name **does not replace a contract**. Clarify preconditions, postconditions, units, possible errors, side effects, and unsupported cases. A function named `calculate...` that silently writes to a database surprises callers despite its neat name.

### 2.3. Testing Substitutability of Implementation Details

Imagine swapping the algorithm or provider behind the abstraction. If every caller must also change because it knows too much about internal types or call order, the abstraction may be **leaking details** (*leaky abstraction*).

You do not need to hide everything. A pricing API may legitimately expose "cents" and "discount rate" because those belong to the business contract. What needs hiding are unstable details irrelevant to callers.

## 3. Second Axis: Evaluating **Scope**

Scope answers: whom does this abstraction serve, at which layer does it live, and who may modify it? **The wider it is shared, the higher coordination and compatibility costs tend to be.**

### 3.1. Pick the Narrowest Scope Sufficient for the Responsibility

| Scope | Usually Fits When | Costs and Limits |
| --- | --- | --- |
| **Private function in one file** | Removing a complex step inside one function; only one flow needs it | Few new dependencies, easy to change; not meant for multiple consumers |
| **Function or module within a feature** | Multiple functions share an invariant or rule of that feature | Must define contracts and tests for consumers in the feature |
| **Component shared across features** | Rule has **shared meaning**, owner, and change cadence across features | API edits have broad blast radius; risk of bloated "utility library" |
| **Public library / cross-team API** | Contract is stable, real consumers exist, versioning is in place | Documentation, migration, compatibility, support, and release costs rise sharply |
| **Service boundary** | Clear need for independent deployment, scaling, or ownership | Adds network overhead, distributed failures, observability, and protocol coordination |

Splitting out a separate service **does not automatically make an abstraction better**. For a pure calculation within one codebase, a module is usually an easier boundary to use and test than a network RPC call.

### 3.2. Identify Who Owns Data, Behavior, and Invariants

Place an abstraction near the component **with sufficient information and responsibility** to enforce its contract. For example, if a method repeatedly reads another object's internal structure to decide that object's state, that may be **Feature Envy**. **Move Method** can make sense because it moves behavior to the owner of the data and invariants.

Still, accessing another object's data is not always wrong. An **adapter** translating an external DTO into an internal domain model has good reason to read many DTO fields; pushing that logic onto an auto-generated DTO would misplace ownership. Evaluate design duties and lifecycles of each component.

### 3.3. Set Clear Boundaries for the Abstraction

Before publishing an interface, confirm:

1. **Who are the consumers?** Are there concrete current needs, or only guesses about "needing it later"?
2. **What is stable?** Do inputs, outputs, errors, and invariants mean the same thing across consumers?
3. **What may vary?** Where do algorithms, data sources, protocols, or strategies genuinely change independently?
4. **What is intentionally out of scope?** For instance, the current-pricing module does not recalculate historical invoices.
5. **How far do changes propagate?** Does modifying one implementation force edits to all consumers, config files, tests, or deployments?

A sufficiently narrow abstraction can still grow when real needs appear. Designing an overly broad API upfront makes every change harder because unused capabilities must still be maintained.

## 4. Third Axis: Evaluating **Usage Cost**

Cost is not just lines of code. Developers pay when **discovering**, **understanding**, **calling**, **testing**, **editing**, and **maintaining** an abstraction. An intermediate layer might eliminate 20 repeated lines while forcing readers across five files to understand an output.

| Cost Category | Questions to Ask | Example Signals |
| --- | --- | --- |
| **Cognitive cost** | How many new concepts must readers learn? Can execution flow be traced easily? | Stacked factories, registries, strategies, and callbacks just to run one calculation |
| **API usage cost** | Must callers pass flags, configs, type tokens, dummy objects, or remember secret ordering? | Function with multiple boolean flags or config used by only one case |
| **Dependency cost** | Who must know whose types and details? Do circular dependencies arise? | Business domain module imports UI framework or external SDK |
| **Change cost** | How many places must change for one rule edit? | Editing an interface breaks unrelated callers |
| **Testing cost** | Can inputs be constructed and outputs verified directly? | Must spin up containers, network, and many mocks for a pure calculation |
| **Operational cost** | Does the abstraction add allocations, serialization, I/O, or network hops? | Moving in-process logic behind RPC without needing independent deployment |
| **Contract maintenance cost** | Who handles docs, versioning, migrations, and consumer support? | Shared library cannot change signatures because too many teams depend on it |

Costs may be **one-time** (initial design, migration, initial tests) or **recurring** (adding options on every business change, stepping through layers while debugging). Benefits can include fewer rule-drift bugs, better testability, and change isolation. Therefore, compare **expected total cost in context**, not just initial writing time.

### 4.1. Signs an Abstraction Is Too Expensive

- A simple change requires editing multiple adapters, interfaces, factories, and registries.
- Callers must read the implementation to know how the API may be called.
- Most configuration parameters have only one actual value and no real variants yet.
- A **base class** forces subclasses to implement methods meaningless to them.
- Variants are distinguished by multiple boolean flags, type-name strings, or casts.
- Behavior and side effects are hidden so deeply that debugging becomes harder.
- An interface has a single implementation and isolates no meaningful dependency or test boundary.

A single-implementation interface **is not inherently wrong**: it can make sense when defining an architectural boundary, swapping I/O dependencies, or aiding practical tests. What matters is the interface's **real value** relative to the cost of indirection.

### 4.2. Estimating Benefits Without Fake Precision

Suppose two places maintain the same rule, and recent edits repeatedly had to inspect/update both. A shared function can reduce sync effort and missed-edit risk. Yet building a full configurable rule engine with extension hooks for just those two sites can cost far more in comprehension and testing than it saves.

Ask a qualitative question: **Across the next three to five expected changes, which option makes correct edits faster and safer?** If PR data, review times, regressions, or co-change counts exist, use that evidence. Avoid assigning arbitrary numeric scores and treating totals as objective proof.

## 5. End-to-End Example: Abstracting a Discount Rule

Suppose checkout and quote preview in the same application calculate payable amounts under **current policy**: VIP customers get 10% off; regular customers get no discount. Money is represented in **smallest units** (cents), rounded to the nearest cent. In the example, inputs are pre-validated at the system boundary and lie within safe integer range.

### 5.1. Initial State: Two Places Duplicating the Rule

~~~ts
type Tier = "regular" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function checkoutPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}

function previewPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}
~~~

Both functions differ only by name and perform the exact same calculation. When VIP policy changes, the team edits two places, suggesting **Duplicate Code** and **Shotgun Surgery** risk. Still, before merging, verify that checkout and preview share the same rule, effective timing, rounding, currency, and edge-case handling.

### 5.2. Premature Abstraction: A Generic "Rule Engine"

The following illustrates **a questionable design**, not a recommended implementation:

~~~ts
type RuleContext = Record<string, unknown>;

interface GenericRule {
  ruleName: string;
  execute(
    context: RuleContext,
    options: Record<string, unknown>
  ): unknown;
}

class PricingRuleRegistry {
  private rules = new Map<string, GenericRule>();

  register(rule: GenericRule): void {
    this.rules.set(rule.ruleName, rule);
  }

  execute(name: string, context: RuleContext): unknown {
    const rule = this.rules.get(name);
    if (!rule) throw new Error("Unknown rule");
    return rule.execute(context, {});
  }
}
~~~

The goal "share the discount calculation" turned into a system for registering arbitrary rule types. Design risks include: lost type safety at the boundary, `unknown` results requiring casts, runtime-only errors on missing registration, extra layers to trace during debugging, and testing registry mechanics alongside math. Without dynamic configuration, plugins, or multiple independent strategies, this system's scope and cost dwarf the problem.

One cannot declare registries always an anti-pattern. A registry can make sense in a product genuinely supporting independent plugins or user-configured rules. Conclusions must rest on current demand, contracts, and usage evidence.

### 5.3. Just-Enough Abstraction: One Clearly Owned Calculation

Once confirmed that both flows use **the same current policy**, apply **Extract Function** and place the calculation near the pricing domain:

~~~ts
type Tier = "regular" | "vip";
type Order = { subtotalCents: number; tier: Tier };

// Single source of truth for active pricing policy.
function calculatePayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}

export function checkoutPayableCents(order: Order): number {
  return calculatePayableCents(order);
}

export function previewPayableCents(order: Order): number {
  return calculatePayableCents(order);
}
~~~

This is a small abstraction needing no base class or registry. Separate flow-specific APIs remain if needed; real behavior is centralized in one place. Evaluating along the three axes:

| Axis | Evaluation of the Pricing Function Approach |
| --- | --- |
| **Purpose** | Represents the active payable-amount rule; reduces drift risk between checkout and preview |
| **Scope** | Internal to the pricing feature; two callers share semantics, not prematurely exported company-wide |
| **Cost** | Adds one function call while eliminating duplication; easy to test; updates active policy in one spot |

This function does not yet need an interface. Consider **Strategy** or an explicit set of implementations only when real variants appear—such as distinct market pricing policies confirmed to vary independently under a stable contract.

### 5.4. Verifying with Tests and Observable Behavior

Vitest example assuming both functions are exported from **pricing.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  previewPayableCents,
} from "./pricing";

describe("current discount policy", () => {
  it("calculates identically in checkout and preview", () => {
    const vip = { subtotalCents: 10_000, tier: "vip" } as const;
    const regular = {
      subtotalCents: 10_000,
      tier: "regular",
    } as const;

    expect(checkoutPayableCents(vip)).toBe(9_000);
    expect(previewPayableCents(vip)).toBe(9_000);
    expect(checkoutPayableCents(regular)).toBe(10_000);
    expect(previewPayableCents(regular)).toBe(10_000);
  });

  it("preserves rounding rule on odd amounts", () => {
    const vip = { subtotalCents: 105, tier: "vip" } as const;
    expect(checkoutPayableCents(vip)).toBe(95);
    expect(previewPayableCents(vip)).toBe(95);
  });
});
~~~

Tests express **the business contract**, rather than checking which internal helper name the two APIs call. Add boundary tests and payment integration tests appropriate to the real app. When refactoring, preserve outputs and side effects; **changing VIP discount from 10% to 15% is a separate business change** requiring updated expectation tests.

A scope warning: if a feature for viewing **issued invoices** is added later, do not automatically reuse the current-policy calculation to reconstruct payable totals on old transactions. Historical invoices may require **amounts and policy versions locked at transaction time**. Similar math does not merge two distinct responsibilities into one.

## 6. Distinguishing Useful Abstractions from Wrong Abstractions

### 6.1. Duplication Can Be Cheaper Than Wrong Coupling

Suppose two rules exist:

- **Outbound shipping fee:** free if the order exceeds a threshold.
- **Return processing fee:** also free if returned value exceeds that exact threshold right now.

It sounds tempting to create one shared function **calculateFee(amount, mode, isReturn, policyVersion)**. Yet the two policies are managed by different teams and can evolve independently. One shared function will keep absorbing flags and branches, dragging along complex shared tests.

A reasonable path may be **keeping two separate business functions**, sharing only genuinely invariant pure math (if any) such as rounding or amount validation. Retaining a small amount of similar code lets both domains evolve independently. This principle is often phrased as **avoiding the wrong abstraction matters more than eliminating all repetition**.

### 6.2. A Shared Contract Must Be Clearer Than Any Implementation

An interface adds value when consumers need only know **stable behavior**, while details behind it can be swapped:

~~~ts
// Business domain needs event publication, not SDK details.
interface OrderEventPublisher {
  publishPaid(orderId: string): Promise<void>;
}

async function markOrderPaid(
  orderId: string,
  publisher: OrderEventPublisher
): Promise<void> {
  // In a real system, updating state and emitting events must use
  // an appropriate consistency mechanism, such as an outbox.
  await publisher.publishPaid(orderId);
}
~~~

This interface expresses a dependency on **event publishing capability**; implementations may use a broker, SDK, or test fake. Purpose and boundary are relatively clear, though the snippet **does not implement** real transactions or outbox guarantees. Never assume a single `publish` call guarantees database-and-broker consistency.

If an app simply calls a function in the same module with no I/O dependencies or need to swap implementations, adding a similar interface may bring little value.

### 6.3. Thought-Experiment Change Tests

To evaluate an abstraction before committing long-term, test three small hypothetical changes:

1. **A new requirement affects only one consumer.** Does the abstraction force other consumers to change too?
2. **Swap internal implementation details.** Must callers know about or adapt to internal structures?
3. **Add a real variant.** Can it be added without filling the contract with flags, arbitrary types, or special cases?

If isolated changes keep forcing all parties to edit, scope may be too wide. If adding a valid variant requires duplicating the entire abstraction, boundaries or contracts may be wrong. If all three changes feel clean, that is a good sign, though still verify with real changes and tests.

## 7. Connecting to Diagnosable Code Smells

| Observed Smell | Abstraction Hypothesis | Investigation Direction Before Refactoring |
| --- | --- | --- |
| **Long Method** | Function may mix multiple concepts or abstraction levels | Extract clearly named and owned steps; avoid turning every line into a tiny function requiring file-hopping |
| **Large Class** | Class may combine multiple reasons to change | Group methods by invariants and reasons to change; consider Extract Class when real boundaries exist |
| **Duplicate Code** | One rule may be implemented multiple times | Compare semantics, reasons to change, tests, and edit history; Extract Function if contracts genuinely match |
| **Feature Envy** | Behavior may sit away from the owner of data and invariants | Consider Move Method or an appropriate adapter; check dependency direction and data ownership |
| **Shotgun Surgery** | One concept may be scattered across many places | Trace co-changed files tied to the same request; consolidate ownership where it belongs |

**There is no one-to-one mapping between smells and patterns.** A Large Class does not automatically need a new service; Duplicate Code does not automatically need generics; Feature Envy does not automatically mean moving a method onto a data object. Good refactoring solves **what makes change painful**, not just static-analysis numbers.

## 8. Decision Workflow: Create, Narrow, Keep, or Remove?

~~~mermaid
flowchart TD
    A["Smell or maintenance pain"] --> B["Describe sample change and real cost"]
    B --> C{"Do blocks share meaning and reason to change?"}
    C -- "No or unsure" --> D["Keep separate boundaries, gather evidence"]
    C -- "Yes" --> E["State responsibility and contract to preserve"]
    E --> F["Identify consumers, owner, and minimal scope"]
    F --> G["Compare inline code, shared function, interface, or other options"]
    G --> H{"Do benefits outweigh usage and change cost?"}
    H -- "Unclear" --> I["Keep simple solution, observe and run small trial"]
    H -- "Yes" --> J["Refactor incrementally with behavioral tests"]
    J --> K["Measure edit scope, comprehension, tests, and regressions"]
    K --> L{"Better outcome in this context?"}
    L -- "Yes" --> M["Keep and document boundary"]
    L -- "No" --> N["Adjust or revert abstraction"]
~~~

Steps for code review:

**Step 1 — Tie the problem to a concrete change.** Cite a recent PR touching many places, a bug from drifted logic, or a hard-to-test operation. Saying "code is too long" is not enough.

**Step 2 — State purpose and contract.** Write "this abstraction owns X so Y does not have to know Z." If you cannot state it clearly, reconsider creating the abstraction.

**Step 3 — Draw responsibility boundaries.** List consumers, owned data, real variants, and what is **out of scope**. Verify dependency direction.

**Step 4 — Compare at least two options.** Usually well-organized inline code versus extracting a small function/module. Add interfaces/strategies only when there is a concrete reason to swap implementations or invert dependencies.

**Step 5 — Maintain the safety net.** Write/keep tests for outputs, side effects, and edge cases. Refactor in small steps, separating business changes from structural changes.

**Step 6 — Observe results.** Evaluate time to understand and edit, edit points per reason, dependency levels, testability, and regressions. Under performance constraints, use profilers and benchmarks under representative load.

### Abstraction Evaluation Sheet

| Criterion | Question to Answer Before Accepting |
| --- | --- |
| **Purpose** | Which concept is named? Which pain is solved? |
| **Unified semantics** | Do consumers share semantics, invariants, and reasons to change? |
| **Scope** | Is this a local function, feature module, shared library, or public API? Why does it need to be that wide? |
| **Boundaries** | Who owns data, behavior, and errors? Are internals leaking unintentionally? |
| **Caller cost** | How many new flags, registrations, casts, mocks, and indirection layers are added? |
| **Future cost** | When adding a variant or editing a rule, how many places must change? |
| **Evidence** | Which tests protect behavior? What PRs/bugs/measurements support the improvement hypothesis? |

This sheet is a discussion aid, not a rigid scorecard. An abstraction touching payments or data compatibility warrants stricter scrutiny than a low-risk internal helper.

## 9. Reasoning Exercises Along the Three Axes

### Scenario A — An Interface for a Simple Operation

A team creates **IStringFormatter**, **DefaultStringFormatter**, and **StringFormatterFactory** to convert lowercase text to uppercase in exactly one place. There is no strategy variation requirement, no I/O dependency, and tests only assert the output string.

- **Purpose:** one tiny pure transformation.
- **Scope:** single caller; no other independent consumers.
- **Cost:** adds multiple types, classes, and call hops to express an otherwise obvious operation.

**Assessment:** prefer a clearly named function or direct call when no abstraction is needed. Indirection layers can be removed after protecting behavior with tests. This does not mean every single-implementation interface is wrong; here **cost is disproportionate to purpose**.

### Scenario B — Two Modules Validating Phone Numbers

Checkout and the customer profile page maintain the same phone-number normalization rule, and bugs have happened when each edited its regex differently. Both belong to the same product with the same accepted number format.

- **Purpose:** unify input conversion and validation rules.
- **Scope:** can be a shared validation module within the app; no separate service needed yet.
- **Cost:** adds a shared contract and tests, in exchange for preventing two implementations from drifting.

**Assessment:** consider a shared module with a clear name, inputs, and outputs; clarify domestic/international numbers, storage format, and error messages. If the two flows' rules later diverge, share only the stable part and keep flow-specific rules separate.

### Scenario C — One BaseReport for Every Report Type

The development team creates **BaseReport** with over 20 virtual methods and many hooks. Financial reports and system reports must override empty methods or return dummy results for unused hooks.

- **Purpose:** reuse the report-generation flow, without having identified what behavior is genuinely shared.
- **Scope:** forces report types with different reasons to change into the same hierarchy.
- **Cost:** wide contract, unclear which hooks are mandatory, risk of breaking all subclasses on a base edit.

**Assessment:** consider extracting small capabilities by responsibility, using composition for genuinely shared parts, and keeping separate workflows per report type. This can indicate **Large Class** and over-broad abstraction, even when written with a base class.

## 10. Common Misconceptions

**"More abstraction always makes things easier to extend."** More layers often increase the number of decisions to understand. Extensibility comes from boundaries and contracts aligned with real variants.

**"DRY means code must never repeat."** DRY targets avoiding duplicated *knowledge and rules* that must stay synchronized, not deleting every similar sequence of statements. Two independent rules can look syntactically identical and still belong apart.

**"Creating an interface upfront always helps testing."** Interfaces help when isolating dependencies or defining meaningful boundaries. A pure function is usually already easy to test without mocks or interfaces.

**"A generic abstraction saves work for future requirements."** Only when dimensions of variation are accurately understood. Unused options can lock an API into wrong guesses and make real requirements harder to implement.

**"Fewer lines prove higher quality."** Evaluate understandability, edit points, correctness, dependency boundaries, and usage cost. An abstraction that trims lines while making debugging harder can be a step backward.

**"After refactoring, no further observation is needed."** Verify behavior stays intact and check whether subsequent edits actually become easier; if not, revisit the chosen purpose and scope.

## 11. Short Checklist Before Accepting a Refactoring

- [ ] A **concrete business or technical purpose** exists, not just a wish for "clean code."
- [ ] Pieces being merged share **semantics and reasons to change**.
- [ ] The new contract clearly specifies inputs, outputs, invariants, errors, and side effects.
- [ ] The **narrowest sufficient scope** was considered, with a clear owner.
- [ ] No factories, registries, base classes, flags, or configs were added without real demand.
- [ ] Expected changes can be made without pulling in unrelated consumers.
- [ ] Reading, API usage, testing, change, and operational costs were weighed.
- [ ] Tests protect prior behavior; boundary cases and real constraints are verified.
- [ ] Evidence or a testable hypothesis supports that the abstraction improves maintainability.

### Key Takeaways

**A good abstraction is judged by clear purpose, right scope, and acceptable usage cost.** When identifying code smells, ask which parts truly share responsibility and will change together, then pick the smallest abstraction expressing that accurately. Evaluate with tests, context, and real change data; never use class count, interface count, or deleted line count as the sole yardstick.

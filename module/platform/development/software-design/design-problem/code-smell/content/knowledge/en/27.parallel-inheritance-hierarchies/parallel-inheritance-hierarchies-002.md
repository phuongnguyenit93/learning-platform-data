# Tracking Changes That Force Corresponding Classes Across Multiple Branches

A subscription-management development team has three class trees: `SubscriptionPlan` to represent service plans, `PlanPriceCalculator` to compute fees, and `PlanPresenter` to build display labels. When adding the `STUDENT` plan, the team does not only add `StudentPlan`: they also have to create `StudentPriceCalculator`, `StudentPresenter`, and update the code that pairs the three classes accordingly. Someone forgets to update the display branch, causing invoices to calculate using the new plan while the screen reports "unsupported." Every new kind **demanding a parallel set of classes** has become a maintenance risk.

This phenomenon is a candidate for **Parallel Inheritance Hierarchies**: when extending one hierarchy, you almost always have to extend one or more other hierarchies with **one-to-one corresponding classes**. The design smell does not lie in "having multiple inheritance trees," but in the **coupling between axes of variation that ought to be modeled more clearly**. A business change that seemingly belongs to a single concept ripples across numerous branches, increasing the risk of omissions, mismatched pairs, and the cost of understanding the system.

However, not every pair of classes that appear together is a code smell. A `CreateOrderCommand` and `CreateOrderHandler` may exist under an intentional CQRS contract; an AST and set of Visitors have known extension trade-offs; a domain entity and repository have distinct responsibilities. We must **track change history, dependency relationships, and the reason classes are created**, rather than jumping to conclusions from matching class names.

This lesson belongs to the **Parallel Inheritance Hierarchies** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Following the module's goals, learners recognize code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them using **context, tests, and metrics**, and then pick an appropriate refactoring rather than making mechanical edits. This lesson dives into **how to detect requirements that force creating corresponding classes across multiple branches**, build a change map, and fix the root cause.

## Learning Objectives

After this lesson, you can:

1. Accurately explain **Parallel Inheritance Hierarchies** and distinguish them from multiple independently existing class trees.
2. Trace a requirement to add a variant from **domain class → calculator class → presenter class → factory/registry → tests** to see how classes are created in pairs.
3. Analyze a **change matrix**, one-to-one coupling, *co-change*, and per-extension cost to gather evidence instead of relying on gut feeling.
4. Distinguish **synchronized changes caused by a wrong abstraction** from intentional coordination across domain, persistence, API, and plugins.
5. Choose context-appropriate techniques: **Move Method, Replace Subclass with Fields, Extract Class/Policy, composition, typed configuration tables, capability-based registries**.
6. Refactor while preserving **computed values, public APIs, policy versions, error semantics, and tests**.
7. Know when **not to merge hierarchies** because branches are genuinely independent or have different extension contracts.

## 1. What Are Parallel Hierarchies?

Suppose we have two class families:

~~~text
SubscriptionPlan
├─ BasicPlan
├─ TeamPlan
└─ StudentPlan

PlanPriceCalculator
├─ BasicPriceCalculator
├─ TeamPriceCalculator
└─ StudentPriceCalculator
~~~

If **every time a subclass of `SubscriptionPlan` is added**, the developer **must** add a matching subclass to `PlanPriceCalculator`, that is a strong signal. Often there is even a third tree:

~~~text
PlanPresenter
├─ BasicPlanPresenter
├─ TeamPlanPresenter
└─ StudentPlanPresenter
~~~

A `Student` kind is represented **repeatedly across multiple classification trees**. The question to ask is: **Are these three axes of variation genuinely independent, or are they splitting a single plan specification into three hierarchies that must be updated in lockstep?**

### 1.1. Distinguishing Three Phenomena

| Phenomenon | Signal | When to worry? |
| --- | --- | --- |
| **Multiple independent hierarchies** | `PaymentMethod` tree and `NotificationChannel` tree evolve separately | Not a smell simply for coexisting |
| **Parallel hierarchies** | `XBasic` usually travels with `YBasic`, `ZBasic`; a new kind pulls in classes across every tree | When one axis cannot be extended without editing the others |
| **Multiple classes per use case** | Command, handler, serializer, and tests created together | Can be valid architecture; check responsibilities and contracts |

**Do not use class counts to conclude.** Two trees with two corresponding pairs that have a history of simultaneous edits and real bugs can be more worth investigating than five trees with many classes whose variations are independent.

### 1.2. Where the Design Smell Surfaces

The smell typically shows up when a small request:

- Forces opening multiple `switch` or `instanceof` branches to pair **the exact classes by name**.
- Requires creating the same suffix `Basic`, `Team`, `Student` across trees lacking clear independent responsibilities.
- Forces updating factories/DI registrations, schemas, or test suites in several places just to "let the system know the new variant exists."
- When changing one configuration property, requires editing multiple classes because the same information was duplicated.
- Causes bugs such as "picking the wrong plan's calculator" or "forgetting to register the matching presenter."

A request can reasonably touch multiple subsystems; what you are looking for is **the portion of changes forced solely by duplicated hierarchy structures**, not every file in a PR.

## 2. Change Pattern: One Axis of Variation Cloned

Imagine domain data has an **axis of variation** `PlanCode = BASIC | TEAM | STUDENT`. Pricing and display labels both depend on the plan, yet if each capability implements **a hierarchy along the same axis**, we get a class matrix:

| Plan variant | Domain class | Pricing class | Display class | Pairing step |
| --- | --- | --- | --- | --- |
| BASIC | `BasicPlan` | `BasicPriceCalculator` | `BasicPlanPresenter` | Pick BASIC set |
| TEAM | `TeamPlan` | `TeamPriceCalculator` | `TeamPlanPresenter` | Pick TEAM set |
| STUDENT | `StudentPlan` | `StudentPriceCalculator` | `StudentPlanPresenter` | Pick STUDENT set |

This is not conclusive proof on its own. Verify: Does `BasicPriceCalculator` have truly distinct rules? Does `BasicPlanPresenter` have an independent UI contract? Or do both merely hold a few constants of the same BASIC plan and could instead receive **a single `PlanDefinition`**?

### 2.1. Error-Prone Dependency Structure

~~~mermaid
flowchart LR
  REQ["Add STUDENT plan"] --> P["StudentPlan"]
  REQ --> C["StudentPriceCalculator"]
  REQ --> V["StudentPlanPresenter"]
  P --> R["Factory: pair the Student set"]
  C --> R
  V --> R
  R --> T["Caller: quote + presentation"]
~~~

A change to **the same plan kind** is being implemented across multiple corresponding classes. The `Factory` branch often exposes coupling: it needs to know **concrete class names from multiple hierarchies** at once. As plan types grow, the factory easily becomes a hotspot for **Shotgun Surgery**.

### 2.2. "Parallel" Refers to How They **Change Together**

`BasicPlan` and `BasicPriceCalculator` having similar names is not automatically a smell. More meaningful evidence:

1. PRs that add a plan consistently create a **matching set of classes**.
2. New classes have little new behavior, only holding a few values or forwarding.
3. Factories pair classes via `instanceof` or string conventions.
4. Production/test bugs often stem from **a missing branch or mismatched pair**.
5. Maintainers cannot articulate why each hierarchy must evolve along the plan-kind axis.

That is why this lesson asks you to **track changes that force creating corresponding classes**, rather than only looking at an inheritance diagram at a single point in time.

## 3. Running Example: Three Class Families Tightly Coupled to Plan Kind

Suppose a subscription system starts with two plans:

- `BASIC`: display name "Cơ bản", base fee **100,000 VND/month**, includes **1 seat**, each extra seat **40,000 VND**.
- `TEAM`: display name "Nhóm", base fee **300,000 VND/month**, includes **5 seats**, each extra seat **30,000 VND**.

These values and names are **illustrative specifications** for the lesson, not real product data. In the example, `seats` is a positive integer, prices are integer VND, and **taxes, discounts, prorating, policy versions, or mid-cycle changes are excluded**. If real business rules include those dimensions, separate models and contract-driven tests are required.

### 3.1. Tree 1: Plan Types

~~~typescript
abstract class SubscriptionPlan {
  abstract readonly code: "BASIC" | "TEAM";
}

class BasicPlan extends SubscriptionPlan {
  readonly code = "BASIC" as const;
}

class TeamPlan extends SubscriptionPlan {
  readonly code = "TEAM" as const;
}
~~~

This tree has almost no behavior; the two subclasses differ only in name. It may be a candidate for **Replace Subclass with Fields** if a plan's essence is just **configuration data**.

### 3.2. Tree 2: One Calculator Per Plan Kind

~~~typescript
abstract class PlanPriceCalculator {
  abstract monthlyFeeVnd(seats: number): number;
}

class BasicPriceCalculator extends PlanPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return 100_000 + Math.max(0, seats - 1) * 40_000;
  }
}

class TeamPriceCalculator extends PlanPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return 300_000 + Math.max(0, seats - 5) * 30_000;
  }
}
~~~

The two subclasses differ in **three parameters** (`baseFeeVnd`, `includedSeats`, `additionalSeatFeeVnd`) while using **the exact same formula**. Creating a class per parameter set may offer no real algorithmic extensibility.

### 3.3. Tree 3: One Presenter Per Plan

~~~typescript
abstract class PlanPresenter {
  abstract titleVi(): string;
}

class BasicPlanPresenter extends PlanPresenter {
  titleVi(): string {
    return "Cơ bản";
  }
}

class TeamPlanPresenter extends PlanPresenter {
  titleVi(): string {
    return "Nhóm";
  }
}
~~~

Both presenters just return constant strings; there is no distinct presentation algorithm, runtime localization, or separate UI contract yet. A new class solely to hold a name may be a **Lazy Element/Speculative Generality**, and it also feeds a third hierarchy.

### 3.4. Pairing Point Creating Rigid Coupling Across Trees

~~~typescript
type PlanParts = Readonly<{
  price: PlanPriceCalculator;
  presenter: PlanPresenter;
}>;

function resolvePlanParts(plan: SubscriptionPlan): PlanParts {
  if (plan instanceof BasicPlan) {
    return {
      price: new BasicPriceCalculator(),
      presenter: new BasicPlanPresenter()
    };
  }
  if (plan instanceof TeamPlan) {
    return {
      price: new TeamPriceCalculator(),
      presenter: new TeamPlanPresenter()
    };
  }
  throw new Error("Unsupported plan");
}

function assertSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
}

function monthlyOffer(
  plan: SubscriptionPlan,
  seats: number
): Readonly<{ titleVi: string; feeVnd: number }> {
  assertSeats(seats);
  const parts = resolvePlanParts(plan);
  const feeVnd = parts.price.monthlyFeeVnd(seats);
  if (!Number.isSafeInteger(feeVnd)) {
    throw new Error("Fee exceeds safe integer range");
  }
  return {
    titleVi: parts.presenter.titleVi(),
    feeVnd
  };
}

// monthlyOffer(new BasicPlan(), 2)
//   = { titleVi: "Cơ bản", feeVnd: 140000 }
// monthlyOffer(new TeamPlan(), 7)
//   = { titleVi: "Nhóm", feeVnd: 360000 }
~~~

To add `STUDENT`, the editor must know the **exact matching class in each tree** and update `resolvePlanParts`. Creating only `StudentPlan` without editing the resolver can still compile in some runtime factory setups, yet `monthlyOffer()` will throw `Unsupported plan`. Accidentally copy-pasting `TeamPriceCalculator` can make the program **return the wrong price without throwing**.

**Scope of the example:** The pre-refactoring snippets combine into one illustrative module/file. Production code may span multiple files; physical location does not alter the essence of "each variant requires companion classes."

## 4. Tracking a Concrete Change: Adding the STUDENT Plan

Suppose the product owner requests a new plan:

~~~text
PlanCode: STUDENT
Vietnamese label: Sinh viên
Base fee: 80,000 VND/month
Included: 1 seat
Per extra seat: 20,000 VND
~~~

In the three-hierarchy design, a PR typically has to:

1. Create `StudentPlan extends SubscriptionPlan`.
2. Update the `code` union if it enumerates plan types.
3. Create `StudentPriceCalculator extends PlanPriceCalculator`.
4. Create `StudentPlanPresenter extends PlanPresenter`.
5. Add the `StudentPlan` branch in `resolvePlanParts`.
6. Register the classes in DI/factory/serializer if required by the architecture.
7. Add pricing and title tests, and verify parsers/APIs accept the new value.
8. Verify that the **STUDENT class set** is selected properly at runtime.

Not all of these steps are waste. **Extending input types, updating API contracts, and writing tests** for a new product is legitimate work. The suspicious part is **three new classes merely repeating the same `PlanCode` axis**, plus an error-prone pairing step.

### 4.1. Cost Incurred Per Branch

| Work when adding STUDENT | Required by business requirement? | Required by current structure? |
| --- | --- | --- |
| Define fee rates and entitlements | Yes | No |
| Define display name | Yes | No |
| Validate plan code in API and DB | Possibly | No |
| Write boundary fixtures for seat counts | Yes | No |
| Create `StudentPlan` with no logic | Not necessarily | Yes |
| Create `StudentPriceCalculator` with the same formula | Not necessarily | Yes |
| Create `StudentPlanPresenter` just returning a string | Not necessarily | Yes |
| Wire the three matching classes in the factory | Not necessarily | Yes |

The matrix separates two kinds of cost: **genuinely adding a feature** and **maintaining parallel structure**. Only eliminate the second category when refactoring is proven safe.

### 4.2. Evidence of Coupling in History

Example of a *hypothetical* PR summary table (not data from a learner's project):

| Change | `Plan` subclass | `PriceCalculator` subclass | `PlanPresenter` subclass | Resolver |
| --- | --- | --- | --- | --- |
| Add BASIC | Created | Created | Created | Pair added |
| Add TEAM | Created | Created | Created | Pair added |
| Add STUDENT | Created | Created | Created | Pair added |
| Change TEAM fee from 30k to 32k/seat | No | Edited | No | No |
| Change TEAM label per content guidelines | No | No | Edited | No |

The first three rows show strong **co-change by plan type**; the last two show that pricing and presentation **can vary independently in detail**. The conclusion must be nuanced: a **shared plan specification** may make sense, while keeping **the pricing function and formatter** as two distinct responsibilities. Merging both pricing and UI rendering into `SubscriptionPlan` merely to reduce class count can create a **Large Class** or wrong-layer coupling.

## 5. Detection Workflow Using Change History and Dependency Maps

Do not inspect class structure at a single commit alone. Pick a **representative cluster of changes**:

1. Find a PR that adds a **new domain variant**, such as a `PlanCode`, product type, or payment method.
2. List the **new classes created with the same suffix or same variant ID**.
3. Tabulate which classes were added, edited, had registry updates, or only test edits.
4. Read each class's behavior: **distinct algorithm** or only values/config/delegation?
5. Identify where **classes are paired** (factory, resolver, switch, DI, naming convention).
6. Inspect subsequent PRs: when one branch changes, are other classes still forced to change alongside it?
7. Compare against business requirements and external contracts to separate **feature-driven** changes from **structure-driven** ones.
8. Record the conclusion and confidence level: have omission bugs already occurred, or is it currently a risk?

There is no need for a threshold like "three PRs changing together equals a smell." For software with few releases, **one missed edit causing wrong pricing or access rights** can already be significant evidence. With code-gen frameworks that intentionally generate same-named classes across layers, you must understand **framework conventions and boundaries** before attributing a smell.

### 5.1. How Should the Dependency Map Be Read?

~~~mermaid
flowchart TD
  API["PlanCode from API"] --> PLAN["SubscriptionPlan tree"]
  PLAN --> FACT["Resolver via instanceof/code"]
  FACT --> PRICING["PlanPriceCalculator tree"]
  FACT --> PRESENT["PlanPresenter tree"]
  PRICING --> PRICE["Monthly fee"]
  PRESENT --> LABEL["Display label"]
~~~

If the **Plan hierarchy** only denotes the code, and the other two trees merely repeat the code's information, the design may be **cloning the axis of variation**. Meanwhile, if `PlanPriceCalculator` is a complex algorithm subsystem released separately and `PlanPresenter` is an independent localization plugin, the separation may be justified. The difference lies in **behavior and boundaries**, not whether the diagram looks pretty or ugly.

### 5.2. Evidentiary Review Questions

| Question | Evidence leaning toward a smell | Evidence leaning toward keeping |
| --- | --- | --- |
| Can kind A be added without adding kind A in the other trees? | No, every companion class is required | Yes, each branch has its own extensions |
| Do companion classes have distinct logic? | Only return constants or same formula with different parameters | Distinct workflows, dependencies, and invariants |
| Is there a factory pairing by name/`instanceof`? | Yes, repeated in multiple places | Public registry with tested constraints |
| Have bugs occurred from missing pairs? | Incidents/regression tests exist | No bugs yet, though cost still needs review |
| Do external consumers depend on the subtypes? | No, internal only | Public SDK/extension point exists |
| Can policy changes be expressed with typed data? | Yes, without losing semantics | No, behaviors differ fundamentally |
| Who owns each axis of change? | Single owner, same release | Independent owners/release versions |

**"No bugs yet" does not prove a good design.** Likewise, "having three classes" does not prove a bad design. Evidence must cover the risk of forced synchronized edits, the actual benefit of the abstraction, and the contracts consumers rely on.

## 6. Fixing the Root Cause: Decoupling the Axis of Variation from Class Count

In the example, three trees run along the **same `PlanCode`**. Yet behavioral analysis shows:

- `SubscriptionPlan` subclasses **only tag the code**, with no distinct invariants.
- `PlanPriceCalculator` subclasses **use the same formula** with different parameters.
- `PlanPresenter` subclasses **only supply display names**.

Therefore, **three parallel hierarchies** can be replaced by **one typed specification** and **functions with separate responsibilities**.

Shift from asking "which three classes does each kind need?" to "**what facts does each kind have, and which shared algorithms consume those facts?**"

### 6.1. Data Model Instead of Subclasses

~~~typescript
type PlanCode = "BASIC" | "TEAM";

type PlanDefinition = Readonly<{
  code: PlanCode;
  titleVi: string;
  baseFeeVnd: number;
  includedSeats: number;
  additionalSeatFeeVnd: number;
}>;

const PLAN_DEFINITIONS: Readonly<
  Record<PlanCode, PlanDefinition>
> = {
  BASIC: {
    code: "BASIC",
    titleVi: "Cơ bản",
    baseFeeVnd: 100_000,
    includedSeats: 1,
    additionalSeatFeeVnd: 40_000
  },
  TEAM: {
    code: "TEAM",
    titleVi: "Nhóm",
    baseFeeVnd: 300_000,
    includedSeats: 5,
    additionalSeatFeeVnd: 30_000
  }
};
~~~

`Record<PlanCode, PlanDefinition>` lets the compiler verify that **every declared key** has a definition. However, the `PlanDefinition` type structurally allows a record whose `code` mismatches its key; if strict consistency must be locked down, a mapped type with `code: K` or appropriate validation can be used.

In real implementations, TypeScript's `Readonly` **does not automatically deep-freeze at runtime**. Do not export a mutable table that another request could mutate arbitrarily, especially for pricing policies. Keep the table private in the module and return controlled values/snapshots or load immutable policy versions.

### 6.2. Pricing Without a Subclass Per Parameter Set

~~~typescript
function assertSeats(seats: number): void {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
}

function monthlyFeeVnd(
  definition: PlanDefinition,
  seats: number
): number {
  assertSeats(seats);
  const extraSeats = Math.max(0, seats - definition.includedSeats);
  const amount =
    definition.baseFeeVnd +
    extraSeats * definition.additionalSeatFeeVnd;

  if (!Number.isSafeInteger(amount) || amount < 0) {
    throw new Error("Fee exceeds safe integer range");
  }
  return amount;
}

function offerForPlan(
  code: PlanCode,
  seats: number
): Readonly<{ titleVi: string; feeVnd: number }> {
  const definition = PLAN_DEFINITIONS[code];
  return {
    titleVi: definition.titleVi,
    feeVnd: monthlyFeeVnd(definition, seats)
  };
}

// offerForPlan("BASIC", 2)
//   -> { titleVi: "Cơ bản", feeVnd: 140000 }
// offerForPlan("TEAM", 7)
//   -> { titleVi: "Nhóm", feeVnd: 360000 }
~~~

`monthlyFeeVnd` owns the **calculation algorithm**; `PlanDefinition` owns the **plan coefficients**; `offerForPlan` **combines the data** for callers. Classes like `BasicPriceCalculator`, `TeamPriceCalculator`, and `BasicPlanPresenter` no longer exist merely to follow each variant.

**Note on example code structure:** The before/after snippets in this lesson are **two alternative design versions**; do not paste both verbatim into the same TypeScript module because names like `assertSeats` and `PlanCode` are redeclared. In real projects, use separate modules/exports/imports instead of duplicating definitions.

### 6.3. Runtime Inputs Still Must Be Validated

When data comes from an API/DB/event, a TypeScript union does not block unknown values at runtime:

~~~typescript
function parsePlanCode(raw: unknown): PlanCode {
  if (raw === "BASIC" || raw === "TEAM") {
    return raw;
  }
  throw new Error("Unsupported plan");
}

// Do not do this with untrusted input:
// const code = request.plan as PlanCode;
~~~

A `Record<PlanCode, ...>` only protects at compile time; it does not guarantee `PLAN_DEFINITIONS[raw]` exists if `raw` came from JSON and was cast. Validation at the **data boundary** is a separate responsibility and does not appear automatically when hierarchies are removed.

### 6.4. Extending with STUDENT After Refactoring

Once the owner approves the new plan, the changes consist of:

1. Adding `"STUDENT"` to `PlanCode`.
2. Adding a STUDENT `PlanDefinition` with verified fees and label.
3. Updating parsers/API schemas, visibility/authorization, and relevant consumers if the new plan is published.
4. Adding tests for STUDENT, boundaries, and business invariants.

Example new data entry:

~~~typescript
const studentDefinition = {
  code: "STUDENT",
  titleVi: "Sinh viên",
  baseFeeVnd: 80_000,
  includedSeats: 1,
  additionalSeatFeeVnd: 20_000
} as const;

// When extending PlanCode and PLAN_DEFINITIONS in the refactored design,
// use studentDefinition for the STUDENT key, then update parser/tests.
// No need to create StudentPlan + StudentPriceCalculator
// + StudentPlanPresenter just to repeat the same plan-kind axis.
~~~

Do not claim "each new plan only edits a single line." **Integration points with real contracts** still must change: APIs, entitlement to sell the plan, stored data, price versions, tests. What refactoring eliminates is **being forced to create matching subclasses that hold no independent responsibility**.

## 7. Technical Decision: Move Method, Replace Subclass with Fields, or Composition?

Do not apply one fixed refactoring to every pair of hierarchies. Choose based on **the nature of the classes and where rules belong**.

| Diagnosis | Technique to consider | Why? |
| --- | --- | --- |
| Subclasses differ only in name, label, or constants | **Replace Subclass with Fields** / typed record | Variation is **data**, not algorithm |
| Calculators share a formula, differ in coefficients | **Extract Function** with parameters/policy data | One real algorithm, multiple parameter sets |
| Part of behavior belongs to `Plan` invariants | **Move Method**, **Encapsulate Field** | Put the decision in the proper owner |
| Two hierarchies coexist only to "pair up" | **Collapse Hierarchy** when no needed contract remains | Reduce class trees and intermediate factories |
| Strategies genuinely differ in algorithm | **Composition/Strategy** by behavior | Swap algorithms independently, without one Strategy subclass per plan |
| Changing vendors/APIs with custom mappings | **Adapter/Anti-corruption Layer** | Keep external dialects out of domain, don't force shared code |
| A feature belongs only to a few types | **Capability interface** or separate policy | Avoid forcing every subclass to implement `NotSupported` |
| Two owners deploy/run different versions | **Keep independent hierarchies** with clear contracts | Don't merge just because class names look alike |

### 7.1. When Move Method Fits Better Than a Data Table

Suppose `StudentPlan` has its own invariants around verifying student eligibility, expiration dates, or suspension rights. When those rules **belong to the lifecycle of the plan enrollment itself**, a behavioral object can make plenty of sense. Do not turn everything into static records just out of dislike for subclasses.

Yet a plan having invariants **does not force** the system to also create `StudentPresenter` and `StudentPriceCalculator`. Some responsibilities can live on the domain object, while presentation/pricing can still use policies or shared versioned data. **Reduce parallelism**, without necessarily **erasing all OOP**.

### 7.2. Avoiding Fake Strategy

A wrong "fix" is replacing three hierarchies with:

~~~typescript
interface PlanStrategy {
  calculateFeeVnd(seats: number): number;
  titleVi(): string;
  validateEligibility(userId: string): Promise<boolean>;
  sendMarketingEmail(userId: string): Promise<void>;
}
~~~

This interface lumps pricing, presentation, eligibility checks, and sending emails into one contract merely because all take a plan parameter. It easily creates a **Large Class** and an **Interface Segregation violation**. Keep distinct responsibilities apart:

- Pricing policy calculates fees from clear inputs.
- Eligibility policy verifies conditions if applicable.
- Presenter/formatter handles display.
- Application service coordinates I/O and workflows.

Sharing a **PlanDefinition** does not mean layers must share a single object carrying every dependency.

## 8. What If Pricing Algorithms Genuinely Differ?

Some plans may charge by seat while others charge by usage. Forcing **one formula** onto all of them would be wrong, even if it removes three subclasses.

One option is modeling **the actual algorithm variants** rather than creating a class for **each plan code**:

~~~typescript
type PricingRule =
  | Readonly<{
      kind: "BUNDLED_SEATS";
      baseFeeVnd: number;
      includedSeats: number;
      additionalSeatFeeVnd: number;
    }>
  | Readonly<{
      kind: "PER_SEAT";
      feePerSeatVnd: number;
    }>;

function assertNever(value: never): never {
  throw new Error("Unsupported pricing rule: " + String(value));
}

function calculatePriceVnd(
  rule: PricingRule,
  seats: number
): number {
  if (!Number.isSafeInteger(seats) || seats <= 0) {
    throw new Error("Invalid seat count");
  }
  let amount: number;
  switch (rule.kind) {
    case "BUNDLED_SEATS":
      amount =
        rule.baseFeeVnd +
        Math.max(0, seats - rule.includedSeats) *
        rule.additionalSeatFeeVnd;
      break;
    case "PER_SEAT":
      amount = seats * rule.feePerSeatVnd;
      break;
    default:
      return assertNever(rule);
  }
  if (!Number.isSafeInteger(amount) || amount < 0) {
    throw new Error("Fee exceeds safe integer range");
  }
  return amount;
}
~~~

Now there are **two pricing-algorithm variants**, not one class per plan. Multiple `PlanDefinition`s can share `BUNDLED_SEATS`; a new plan using `PER_SEAT` does not force creating `StudentPriceCalculator` just for the plan's name.

If one day pricing depends on usage, time, tiers, or external providers, you can pick a Strategy/policy object with suitable dependencies. Do **not mix everything into one interface** and invent speculative flags before real requirements exist.

### 8.1. Do Not Keep the Same Data in Two Sources

If the system has both `PlanDefinition` and a `PriceCalculatorRegistry` storing **`baseFeeVnd` for BASIC**, duplication of the source of truth still exists even with hierarchies gone. Decide: **who owns pricing data** and which version is active? The registry should select **how to calculate**, while prices live in policies/snapshots with clear ownership.

### 8.2. Do Not Treat a Config Table as a Cure-All

Dynamic config can lose compile-time guarantees and requires validation, policy versioning, edit permissions, and auditing. A data table only fits when the variation **is genuinely data**. If each kind has its own infrastructure, transactions, or complex workflows, keeping independent implementations behind a meaningful port can be better.

## 9. Counterexamples: Class Pairs That May Need to Exist

**Evidence that "adding X requires adding Y" is not conclusive**, because some architectures intentionally synchronize two forms.

### 9.1. Command and Handler in CQRS

~~~typescript
type CreateAccountCommand = Readonly<{
  accountId: string;
  ownerId: string;
}>;

interface CommandHandler<C, R> {
  handle(command: C): Promise<R>;
}

class CreateAccountHandler
  implements CommandHandler<CreateAccountCommand, void> {
  async handle(_command: CreateAccountCommand): Promise<void> {
    // In a real project: check permissions, save aggregate, transaction...
  }
}
~~~

A new command usually has a new handler; that can be a **responsible routing convention**, not two class trees merely repeating data. The handler may own the use case, transaction, and authorization. Yet if a second handler only calls the first without adding meaning, a layer can still suffer from **Middle Man**—which requires separate inspection.

### 9.2. AST and Visitor: Intentional Extension Trade-Off

When using Visitor, adding a node type may require adding a corresponding method across visitors. That is a **design trade-off**: adding an operation over a stable set of nodes can be very easy, while adding a new node affects many visitors. If the system adds operations more often than nodes, Visitor can be appropriate.

If every sprint adds node kinds and touches dozens of visitors, re-evaluate the axis of variation. Do not blindly delete Visitor just because you noticed parallel methods: weigh **whether the variant set is stable or open, common change types, and exhaustive-handling needs**.

### 9.3. Domain Entity and Repository/Mapper

An `Order` entity may pair with `OrderRepository` and `OrderMapper`, yet the three classes have **distinct responsibilities**: domain invariants, persistence, and schema conversion. When adding a new aggregate, creating a repository can be a justified architectural requirement, not a subclass differing only by a constant.

In the subscription example, `BasicPlanPresenter` only returns a string; in a large system, a presenter might genuinely handle localization, accessibility policies, and a separate API contract. Verify the contents rather than inferring from names.

### 9.4. Drivers or Plugins Implemented Externally

A system supporting `SqlConnector`, `KafkaConnector`, and `S3Connector` may require each plugin to supply a credential adapter, health probe, and metrics adapter. If that is a **public extension contract**, corresponding classes may be required components that are versioned and tested independently. You cannot collapse them arbitrarily without breaking the plugin API.

**Key distinction:** Does the class pair have a **real capability contract** needed by external consumers, or does it merely repeat a kind/label with no distinct behavior?

## 10. Parallel Hierarchies Can Be Hidden Inside Factories and DI

Class names do not all have to bear BASIC/TEAM suffixes. You might see:

~~~typescript
const parts = {
  BASIC: {
    planType: BasicPlan,
    pricing: BasicPriceCalculator,
    view: BasicPlanPresenter
  },
  TEAM: {
    planType: TeamPlan,
    pricing: TeamPriceCalculator,
    view: TeamPlanPresenter
  }
};
~~~

This is an example of a **registry of constructors**. The syntax is better than `instanceof` in some respects, yet it **still represents the same three parallel hierarchies**, so it does not fix the root issue by itself. It can have **value** if the constructors are implementations with independent behavior and the registry is a published extension boundary. If the classes only wrap constants, the registry merely moves the symptom elsewhere.

### 10.1. Watch Out for "Naming Convention Magic"

A factory might automatically derive `BasicPriceCalculator` from `BasicPlan` via string concatenation or reflection. That reduces hand-written branches but increases risks with **renaming, tree-shaking, minification, dynamic imports, and missing classes**. Do not confuse **automated pairing** with **eliminated coupling**.

### 10.2. Dependency Injection Does Not Fix a Wrong Abstraction

A DI container wires dependencies together; it does not prove that those dependencies **need to exist or change together**. If `StudentPlan` forces `StudentCalculator` and `StudentView` even though both just return data, DI mapping remains a maintenance cost. Look at **where variation and responsibilities live**, not just how objects are instantiated.

## 11. Tests Before and After: Same Valid Behavior, Fewer Coupling Points

A refactoring must preserve **committed results** before changing business rules. In this example:

| Plan | Seats | Expected fee | Label |
| --- | ---: | ---: | --- |
| BASIC | 1 | 100,000 VND | Cơ bản |
| BASIC | 2 | 140,000 VND | Cơ bản |
| BASIC | 5 | 260,000 VND | Cơ bản |
| TEAM | 1 | 300,000 VND | Nhóm |
| TEAM | 5 | 300,000 VND | Nhóm |
| TEAM | 6 | 330,000 VND | Nhóm |
| TEAM | 7 | 360,000 VND | Nhóm |

Values are **expected values from the hypothetical specification**, not copied from the old implementation to prove the new one right. Comparing `oldResult === newResult` is also useful, yet **both versions can be identically wrong** if a mistaken formula was merely copied.

### 11.1. Contract Tests for the Refactored Plan Table

Vitest example; assumes `offerForPlan` and `PlanCode` are imported from the refactored module:

~~~typescript
import { describe, expect, it } from "vitest";

describe("offerForPlan", () => {
  it.each([
    ["BASIC", 1, "Cơ bản", 100_000],
    ["BASIC", 2, "Cơ bản", 140_000],
    ["BASIC", 5, "Cơ bản", 260_000],
    ["TEAM", 1, "Nhóm", 300_000],
    ["TEAM", 5, "Nhóm", 300_000],
    ["TEAM", 6, "Nhóm", 330_000],
    ["TEAM", 7, "Nhóm", 360_000]
  ] as const)(
    "%s with %i seats -> %s, %i VND",
    (code, seats, titleVi, feeVnd) => {
      expect(offerForPlan(code, seats))
        .toEqual({ titleVi, feeVnd });
    }
  );

  it("rejects invalid seat counts", () => {
    expect(() => offerForPlan("BASIC", 0))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("TEAM", -1))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("BASIC", 1.5))
      .toThrow("Invalid seat count");
    expect(() => offerForPlan("TEAM", Number.NaN))
      .toThrow("Invalid seat count");
  });

  it("blocks fees exceeding safe integer range", () => {
    expect(() => offerForPlan(
      "BASIC", Number.MAX_SAFE_INTEGER
    )).toThrow("Fee exceeds safe integer range");
  });
});
~~~

Note: The pricing example uses **integer VND and integer seat counts**. In real products, taxes, discounts, prorating, currency, and rounding must be confirmed before replacing pricing classes; do not treat integer simplification as valid for every contract.

### 11.2. Runtime Boundary Parser Tests

~~~typescript
describe("parsePlanCode", () => {
  it("accepts published plans", () => {
    expect(parsePlanCode("BASIC")).toBe("BASIC");
    expect(parsePlanCode("TEAM")).toBe("TEAM");
  });

  it("does not silently pick a default plan for unknown inputs", () => {
    expect(() => parsePlanCode("STUDNET"))
      .toThrow("Unsupported plan");
    expect(() => parsePlanCode(null)).toThrow();
    expect(() => parsePlanCode(123)).toThrow();
  });
});
~~~

Parser tests cover only part of the contract. If the legacy API intentionally supported defaults or aliases, changing the parser must account for **backward compatibility**; do not turn structural refactoring into a hidden business-logic change.

### 11.3. Tests When Adding STUDENT

Once `PlanCode` and `PLAN_DEFINITIONS` are officially extended with STUDENT, add fixtures:

~~~typescript
// Once STUDENT is a published member of PlanCode:
expect(offerForPlan("STUDENT", 1)).toEqual({
  titleVi: "Sinh viên",
  feeVnd: 80_000
});

expect(offerForPlan("STUDENT", 3)).toEqual({
  titleVi: "Sinh viên",
  feeVnd: 120_000
});
~~~

The two assertions above **only compile after extending the union and data**. Needing to update test fixtures is **legitimate work for the new requirement**, not proof that the design still has parallel hierarchies.

### 11.4. Testing Wiring When Some Classes Remain Independent

If the `ENTERPRISE` plan genuinely needs its own billing algorithm or gateway, a registry can hold those implementations. Tests should then verify:

- A valid plan code selects **the right policy/gateway per contract**.
- Unsupported codes are explicitly rejected without falling back to wrong pricing.
- The registry does not mix **tenants** or **policy versions** across requests.
- Provider errors are mapped per contract without losing critical information.
- A stateful class is not instantiated with the wrong scope (request/transaction/singleton).

This test suite protects **differences with real value**, rather than requiring every plan to have its own presenter.

## 12. Public Contracts and Historical Pricing: Two Traps When Collapsing Hierarchies

### 12.1. Public Constructors Can Be Part of the API

If an SDK exported `new BasicPlan()` or `BasicPriceCalculator` for plugins, deleting those classes immediately can cause a **breaking change** even if internals use the simpler `PlanDefinition`. You can keep an adapter:

~~~typescript
// Example compatibility adapter for the legacy contract,
// kept only if this constructor/method is used by consumers.
class LegacyBasicPriceCalculator {
  monthlyFeeVnd(seats: number): number {
    return offerForPlan("BASIC", seats).feeVnd;
  }
}
~~~

A forwarding adapter has **compatibility value** during migration. Do not immediately dismiss it as Middle Man; establish a deprecation/versioning path and SDK contract tests. For internal-only clients, you can migrate gradually and then remove the redundant classes.

### 12.2. Locked-In Prices Must Not Auto-Update with a New Catalog

Suppose a customer buys TEAM 7 seats at 360,000 VND under `catalog-2026-12`. A month later, the extra-seat fee increases. If old invoices are reconstructed via `offerForPlan("TEAM", 7)` against current config, history will change.

A quote/invoice snapshot may need:

~~~typescript
type PlanChargeSnapshot = Readonly<{
  planCode: string;
  planDefinitionVersion: string;
  seats: number;
  baseFeeVnd: number;
  extraSeatFeeVnd: number;
  chargedTotalVnd: number;
  pricedAtIso: string;
}>;
~~~

This shape only illustrates fields that might be needed. A real contract must verify **effective dates, promotions, rounding, taxes, currency, edit permissions, and reconciliation**. If policies are versioned, compute from **the exact verified definition version**, rather than pricing at current rates and slapping on a version string afterward.

**Centralizing one policy source** differs from **using one mutable price for all points in time**. This boundary must be protected when refactoring hierarchies in billing and contracts.

## 13. Pre-Refactor Evaluation Matrix

| Criterion | Favors simplifying hierarchies | Favors keeping separate branches |
| --- | --- | --- |
| **Axis of change** | Every hierarchy adds subtypes along the same PlanCode | Each hierarchy has independent variants/owners |
| **Subclass content** | Only constants, names, forwarding, or same formula | Different algorithms, dependencies, invariants, or workflows |
| **Pairing** | Factory pairs class names 1:1, error-prone | Registry is a verified plugin/extension contract |
| **Bug history** | Missing branches or mismatched pairs caused regressions | Tests/extension contracts and benefits are proven |
| **Public API** | Used only inside internal modules | Classes/subtypes used by external SDK/consumers |
| **Policy version** | Coefficients fit in typed snapshots/config | Each provider has its own lifecycle and releases |
| **Reading cost** | Must open many files just to see one parameter table | Each file describes one real responsibility |
| **Extension test** | Adding a subtype forces edits across every hierarchy | Adding a real variant has a reasonable edit scope |

There is no formal class-count ratio or threshold for Parallel Inheritance Hierarchies. An **evidence-backed change map** is usually more persuasive than "the architecture has too many classes."

### 13.1. Qualitative Cost Model

We can write:

\[
C_{\text{extension}} =
C_{\text{rule design}} +
C_{\text{classes to create}} +
C_{\text{pairing}} +
C_{\text{testing/compatibility}}
\]

Good refactoring usually reduces **the cost of creating companion classes and pairing**, while **rule design and contract testing costs** remain necessary. If reducing class count makes algorithms harder to read or breaks public APIs, total cost can **increase**, not decrease.

### 13.2. Using Co-Change Carefully

A PR table may show `BasicPlan` and `BasicPresenter` are always created together. Yet we must distinguish:

- **Accidental co-change:** a package rename or framework upgrade edits many files together.
- **Requirement-driven co-change:** every time a new kind is added, classes with the same suffix must be added.
- **Contract-driven co-change:** a new protocol requires both a parser and a serializer to function, though they hold distinct responsibilities.

Only the **second kind**, when classes lack clear independent responsibilities, is a direct signal of the design smell in this lesson.

## 14. When Disparate Types Are Forced into One

Do not fix two parallel hierarchies by stuffing every variant into a new interface:

~~~typescript
interface UniversalPlanBehavior {
  monthlyFeeVnd(seats: number): number;
  renderLabel(locale: string): string;
  verifyStudentProof?(userId: string): Promise<boolean>;
  provisionEnterpriseVpn?(): Promise<void>;
}
~~~

This is a **potentially inconsistent contract**: BASIC has no student verification, STUDENT needs no VPN provisioning. Optional methods force callers to probe capabilities and add per-type conditionals, easily creating **Repeated Conditionals**.

A safer direction is:

- `PlanDefinition` holds **genuinely shared data**.
- `PricePolicy` holds appropriate pricing rules.
- `StudentEligibilityPort` appears only in use cases that need student verification.
- `EnterpriseProvisioningPort` serves ENTERPRISE-specific behavior.
- Application services coordinate verified capabilities.

**Separating axes of variation by responsibility** does not mean forcing every kind into one broad interface. If a behavior exists only for a few kinds, model the **capability** properly instead of adding methods that `throw NotSupported`.

## 15. Traps When Detecting Parallel Hierarchies

### Trap A — Concluding from Matching Class Names

`CreateOrderCommand` and `CreateOrderHandler` share the Order suffix, yet the handler can protect transactions, authorization, and the use case. Matching names are a **search starting point**, not a verdict.

### Trap B — Automatically Collapsing Every Hierarchy

An adapter protects vendor schemas, a presenter protects public APIs, and a domain object protects invariants. Deleting them just to lower file count can create **Inappropriate Intimacy** and **Large Class**.

### Trap C — Turning All Subtypes into an Enum and One Giant Switch

Replacing 20 classes with a 500-line `switch (planCode)` mixing I/O, tax, pricing, and marketing can create a new **Long Method** and **Shotgun Surgery**. Use data-driven tables when variants are data; keep policies/strategies when algorithms genuinely differ.

### Trap D — Sharing Config While Copying Algorithms

If `PLAN_DEFINITIONS` is a shared price source while each module still computes `base + extraSeats × fee` in slightly different ways, **Duplicate Code** risk remains unsolved. Centralize the owner of shared algorithms when semantics match.

### Trap E — Putting UI Formatters into Domain Entities

Keeping `titleVi` as domain/label data may be acceptable in a small example, yet a locale-aware, HTML/ARIA, or API-schema presenter belongs in the presentation layer. Do not pull UI dependencies into entities merely to delete a presenter tree.

### Trap F — Ignoring Policy Versions and Historical Prices

Locked-in prices and current prices can differ. Switching from immutable subtypes to mutable config while forgetting snapshots/versions will corrupt historical invoices.

### Trap G — Assuming `Record` Protects Runtime

An API can send `"STUDNET"` and runtime will access `undefined` if cast unsafely. Use boundary parsers/schema validation and exhaustive tests.

### Trap H — Changing Business Rules While Refactoring

Changing pricing formulas, rounding, or defaults while collapsing hierarchies makes it hard to tell bugs from refactoring. Preserve expected values first, then implement new pricing requirements separately.

### Trap I — Using Class-Name Reflection Registries to Hide Coupling

A factory auto-pairing `StudentPlan` with `StudentPriceCalculator` via naming conventions still has a **parallel relationship**. It also introduces runtime risks when renaming or when bundlers mangle names.

### Trap J — Failing to Find External Consumers

Subclasses may be plugin APIs, JSON discriminators, ORM mappings, or DI registrations. Removing them is a breaking change if public contracts have not been migrated.

### Trap K — Calling Any Multi-File Change Shotgun Surgery

A new feature legitimately touches API, domain, storage, and tests. Shotgun Surgery occurs when **one decision forces edits in many places that should not own that decision**. Classify each change.

### Trap L — Forcing Different Behaviors into a Fake Shared Model

An ENTERPRISE plan has custom contract invoicing and approval workflows. Forcing it into three constants `baseFee/includedSeats/extraFee` loses business logic. Separate policies via composition can be used instead.

### Trap M — Splitting Classes for Every Config Field

Instead of `BasicPlan`, creating `BasicFeeProvider`, `BasicLabelProvider`, and `BasicIncludedSeatProvider` only multiplies companion classes. Assess **cohesion and change needs** before splitting.

### Trap N — Ignoring Concurrency and Config Update Permissions

If plan prices/definitions are loaded per request or tenant, a mutable singleton can mix data across requests. Use immutable snapshots, versioning, and validation—not global state to reduce wiring.

### Trap O — Tests Only Counting Classes or Registry Keys

A test asserting "STUDENT has all three classes" only protects the **current structure**, not correctness. Test **fees, labels, entitlements, and contracts** from the specification.

## 16. Relationship to Other Code Smells

| Code smell | Relationship to Parallel Inheritance Hierarchies | What to verify |
| --- | --- | --- |
| **Shotgun Surgery** | Adding a variant causes synchronized edits across branches/factories | Are multiple mandatory edit sites driven by the same single decision? |
| **Duplicate Code** | Multiple calculators copy the same formula, changing only coefficients | Do they share the exact same algorithm, policy, and version? |
| **Speculative Generality** | Building hierarchies in anticipation of nonexistent variants | Are there real consumers and alternative behaviors? |
| **Lazy Element** | Each presenter subclass only returns a string | Does it have a needed responsibility, contract, or boundary? |
| **Middle Man** | Resolver/facade only forwards through companion classes | Does it hide a contract or add real coordination value? |
| **Large Class** | Collapsing multiple trees into one giant manager | Is it mixing pricing, rendering, persistence, and authorization? |
| **Long Method** | One plan switch contains every algorithm | Should behaviors be split by responsibility? |
| **Feature Envy** | Calculator reads deep into Plan fields to decide | Does the policy belong on Plan or a properly owned domain service? |
| **Inappropriate Intimacy** | Paired branches access each other's internal details | Could a small input/policy contract be used? |
| **Repeated Conditionals** | Each tree independently runs `switch(planCode)` | Can the rule source be centralized and capabilities separated? |
| **Inconsistent Interfaces** | Plan kinds with different behaviors forced to implement the same methods | Are there `NotSupported` throws or fake defaults? |

A project can have **Parallel Inheritance Hierarchies + Shotgun Surgery** at the same time, yet they are not synonymous. A parallel hierarchy can validly exist with a plugin contract; Shotgun Surgery can occur when rules are copied across services **without inheritance**.

## 17. Change-Tracking Practice Exercises

For each scenario, answer **(1)** what business change triggers it, **(2)** which classes are forced to be created/edited, **(3)** whether each class has an independent responsibility, **(4)** how to refactor or why to keep, and **(5)** what tests are needed.

### Scenario A — BASIC/TEAM/STUDENT Plans

Every time a plan is added, you must create `XPlan`, `XPriceCalculator` (same formula), and `XPresenter` (just returns a name), then add a resolver branch.

**Hint:** Strong candidate for Parallel Inheritance Hierarchies. Use a typed `PlanDefinition` and a shared pricing function; keep presentation/pricing as clear responsibilities without per-code subclasses. Test fee tables, titles, unsupported types, and versions.

### Scenario B — Two Payment Providers with Genuinely Different Workflows

`CardPayment` requires PSP authorization/capture; `BankTransferPayment` requires asynchronous reconciliation. Each provider has its own adapter, workflow handler, and contract tests.

**Hint:** Do not merge into `UniversalPayment` when semantics differ. You can keep capability-based adapters/handlers distinguishing `PENDING` and `CAPTURED`. Class pairs alone do not make a smell.

### Scenario C — AST and Multiple Visitors

Adding a `NullCoalescingExpression` node forces updates to `EvaluationVisitor`, `TypeCheckerVisitor`, and `PrettyPrinterVisitor`; previously the system mostly added operations and rarely added node kinds.

**Hint:** This is a potentially justified Visitor trade-off. Use change history and future extension direction to evaluate: if node variants start changing frequently, revisit the model/visitor design, exhaustive handling, or pattern matching. Do not conclude from a single node addition alone.

### Scenario D — CRUD Entities and Corresponding Mappers

Each new domain aggregate has its own repository adapter and DB mapper, handling schema mapping, transactions, optimistic locking, and authorization at appropriate layers.

**Hint:** May be a legitimate division of responsibilities. Check whether mappers merely forward pointlessly or perform real schema conversion; do not erase persistence boundaries just to cut class count.

### Scenario E — Adding CSV Format

Each format `CSV`, `JSON`, `XML` produces `XExporter`, `XParser`, and `XValidator`. Parsers/validators have genuinely different semantics/protocols and are used by external plugins.

**Hint:** May be a valuable extension contract. If each validator merely checks `format === X` and forwards, revisit it; do not merge distinct protocols just because class suffixes match.

### Scenario F — Price/Presenter Pair Changing Together Due to Copied Formula

When raising a plan's fee, both `XPriceCalculator` and `XPresenter` must edit the amount because the presenter calculates an estimated price on its own.

**Hint:** Evidence of duplicated rule sources. The presenter should receive the **computed price result** or use the same policy snapshot rather than keeping its own price copy. Test consistency and snapshot versions.

### Scenario G — Two Independent Classes Created in the Same PR by a Code Generator

When creating a new endpoint, a tool generates `EndpointRequestDto` and `EndpointResponseDto`. They differ in data direction, validation, and versioning; code generation has a clear contract.

**Hint:** Not automatically a smell. Check whether the DTOs have independent contracts and need migration/versioning. You can trim boilerplate via tooling without merging two semantically distinct schemas.

### Scenario H — Resolver Pairing by Name

Every `XPlan` goes with `XPricing` and `XView`; the factory pairs using `X` extracted from the runtime class name. Renaming `Enterprise` to `Business` once caused a wrong fallback selection.

**Hint:** Clearly exposes hidden coupling and reflection risk. If behavior is mainly data, use a typed definition; if implementations are genuinely independent, use a declarative registry with validation and mapping tests rather than naming conventions.

### Scenario I — Using an Enum to Remove All Classes

The team moved three hierarchies into a 400-line `switch(planCode)` containing DB calls, tax, pricing, and email. When adding a new plan, many branches in the switch must be edited.

**Hint:** Parallel Inheritance Hierarchies may have been traded for Long Method/Repeated Conditionals. Separate pricing/eligibility/presentation by responsibility, keeping `PlanDefinition` or composition; do not pile every activity into one switch.

### Scenario J — Two Teams Own Independent Axes

Pricing is managed by contract/tenant/time version; UI themes are managed by locale and experiments. Although existing classes share plan names, they have different update lifecycles.

**Hint:** Keep boundaries and avoid forcing one super-config that couples marketing and finance releases. Share `PlanCode` and a published mapping if that is the contract, without forcing both modules into per-plan hierarchies.

### Scenario K — One Plan Kind Has Its Own Eligibility

The STUDENT plan requires student proof, while TEAM does not. The team wants to add `verifyStudentStatus()` to all plan subclasses and throw for TEAM.

**Hint:** Do not force every class to share capabilities; use an eligibility policy/port at the use case that needs it, or state-based outcomes. Test permissions, expiry, and personal data; avoid Inconsistent Interfaces.

### Scenario L — One PR Edits Many Classes Across Different Contracts

The team renames `userId` to `accountId` across API, domain, and DB mappers with a planned migration. No new subtypes are added.

**Hint:** Likely a cross-layer contract change, not Parallel Inheritance Hierarchies. Evidence requires **a new variant pulling matching classes along the same axis**, not merely editing many files together.

## 18. Applicable Code Review Note Template

~~~text
Suspected items:
- SubscriptionPlan hierarchy
- PlanPriceCalculator hierarchy
- PlanPresenter hierarchy

Shared variants:
- BASIC, TEAM; proposed STUDENT

Observations:
- Each kind creates 3 corresponding subclasses.
- Calculators use the same formula, differing only in coefficients.
- Presenters only return titleVi by code.
- resolvePlanParts pairs via instanceof.

Evidence to verify:
- Did previous plan-addition PRs always edit all 3 branches?
- Have there been bugs choosing the wrong calculator/presenter?
- Do any plugins/SDKs use subclasses directly?
- Are there independent pricing/locale policies or historical versions?

Hypothesis:
- A single PlanCode axis is represented repeatedly across three hierarchies.
- The cost of creating classes and pairing adds no separate value.

Direction for change:
- Typed PlanDefinition: code, titleVi, price coefficients.
- Shared pricing function, separate meaningful display/quote functions.
- Keep adapters for public APIs if needed.
- If algorithms truly differ: extract behavior-based PricingRule/Strategy.

Tests / stopping criteria:
- BASIC/TEAM fixtures and boundary values must remain identical.
- Parsers, API/schemas, and legacy quote versions have tests.
- STUDENT adds one definition instead of 3 mandatory subclasses.
- Do not introduce Long Method, God Class, or global mutable config.
~~~

Clearly separate **what was observed** from **hypotheses to verify**. If you do not yet know whether external plugins rely on the subtypes, do not treat deleting them as a completely safe internal refactoring.

## 19. Safe Refactoring Workflow

1. **Pick a representative change**: adding a variant or editing one rule of a variant.
2. **List corresponding classes** in each hierarchy along with resolvers, registries, DI, and callers.
3. **Identify real responsibilities**: do subclasses hold algorithms, invariants, public contracts, or just data/delegation?
4. **Record the reason for co-change**: same `PlanCode` or merely an engineering PR bundling tasks?
5. **Read specs and ownership**: do pricing, presentation, eligibility, and persistence share the same owner and versioning?
6. **Capture behavior before changing**: price fixtures, labels, errors, rounding, APIs, quote snapshots, and side effects.
7. **Pick the smallest technique**: replace data-only subclasses with definitions, Move Method for invariants, Strategy for independent algorithms.
8. **Create a clear shared source**: establish owners for PlanCode/definitions and validation; avoid global mutable config.
9. **Migrate a pilot caller**: check whether output formats, performance, and dependency direction hold.
10. **Migrate remaining callers** and handle public compatibility/DI/serialization per plan.
11. **Run tests and integration checks per scope**: typecheck, contract, integration, snapshot, and failure scenarios.
12. **Re-evaluate with a simulated change**: does adding a new plan now still force creating companion classes? Must unrelated rules be edited?

**Do not alter business rules inside a refactoring step if they can be separated.** When legacy data has wrong prices, triage the bug with the business owner, write expected tests, and plan data fixes separately. "Removing parallelism" is no excuse for silently changing customer charges or entitlements.

## 20. End-of-Lesson Checklist

- [ ] Have I found **a single axis of variation** appearing repeatedly across multiple hierarchies?
- [ ] Does every addition of subtype X **force** creating `X...Class` in the other branches?
- [ ] Is there evidence of **requirement-driven co-change**, not just rename/formatting PRs?
- [ ] Do the corresponding classes have **distinct behaviors and invariants**, or are they mostly constants/forwarding?
- [ ] Do factories/DI/registries use `instanceof`, suffix names, or string magic to **pair** them?
- [ ] Are there bugs or risks of **omitting a branch or picking the wrong implementation**?
- [ ] Are the owners and **reasons to change** for pricing, presentation, and eligibility actually the same?
- [ ] Do any public SDKs/plugins/ORMs/serializers depend on the subtypes I plan to delete?
- [ ] Can the variants be expressed as **one typed definition** while preserving exact semantics?
- [ ] If algorithms truly differ, can **Strategy by behavior** be selected rather than one-to-one per kind?
- [ ] If a method belongs to an entity's invariants, should I **Move Method** rather than creating a shared policy?
- [ ] Have I avoided turning multiple hierarchies into a new **Long Method, Large Class, or Repeated Conditionals**?
- [ ] Are runtime inputs, exhaustive handling, and registration protected when adding new kinds?
- [ ] Do **fees, labels, boundaries, error contracts, and APIs** have independent before/after fixtures?
- [ ] For versioned data, are **locked-in prices** separated from active policies?
- [ ] Does the new configuration enforce edit permissions, validation, immutability, and tenant isolation?
- [ ] Have I distinguished **legitimate feature additions** from **creating companion classes due to structure**?
- [ ] Does the final decision reduce **extension cost and pairing bugs** based on evidence, not just file count?

**Takeaway:** **Parallel Inheritance Hierarchies** warrant investigation when **a change creating a variant in one hierarchy continually forces creating corresponding classes in multiple other hierarchies**. Track real requirements and PRs, draw a companion-class matrix, find pairing sites, and ask **whether each branch holds any independent responsibility**. If one business axis was merely cloned as classes, data differences can move into **one typed definition** while behaviors stay where they belong. If the classes have genuinely separate algorithms, contracts, or lifecycles, keep or separate them by capability. Good refactoring makes future changes **require editing fewer unrelated places**, while protecting correctness, compatibility, and business context.

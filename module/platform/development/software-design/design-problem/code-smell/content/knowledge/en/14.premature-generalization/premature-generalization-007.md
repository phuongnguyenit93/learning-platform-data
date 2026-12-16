# Distinguishing Flexible Design from Predicting Every Future Change

"Later we might support five more carriers, multiple promotion types, international orders, and even drone delivery. So right now we should build `ShippingStrategyFactory`, `PluginRegistry`, `RuleResolver`, and dozens of configuration options." That mindset sounds like thorough preparation for the future, yet it can also force **today's simple requirement** through many layers that deliver no value.

On the other hand, deliberately hardcoding everything and ignoring changes that **already have evidence** is not good design either. Systems need changeability, yet useful changeability differs from trying to guess every scenario that has not occurred.

In the **Premature Generalization** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we distinguish **flexible design grounded in understood needs** from **Premature Generalization / Speculative Generality**: introducing abstractions, extension points, or configurations purely out of future speculation. The module's overarching approach is detecting responsibility and maintainability risks such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* through context, tests, and evidence, then refactoring purposefully rather than applying mechanical formulas.

**After this lesson**, learners can recognize signs of premature generalization, explain when an abstraction genuinely reduces change cost, compare design options in a concrete TypeScript case, assess risks of deleting redundant layers, and pick small verifiable improvements.

## 1. Two Easily Confused Concepts: Flexibility and Premature Generalization

**Flexible design** is organizing code so that **reasonable, known, or clearly evidenced changes** can be made in the right place of ownership with controlled impact.

**Premature generalization** is building mechanisms to support types of changes **without demand or understood constraints**, resulting in indirection layers, parameters, interfaces, or conventions that maintainers must carry starting today.

Both approaches may use interfaces, strategies, composition, or configuration. **Pattern names do not decide right or wrong.** The difference lies in **the real problem the abstraction solves**, how well variants are understood, operational cost, and verifiability.

| Question | Grounded Flexible Design | Premature Generalization |
| --- | --- | --- |
| **Which change is being prepared for?** | Confirmed requirement, consumer, contract, or risk exists. | "Just in case later..." with unclear behavior and owner. |
| **Where are boundaries placed?** | Where rules or dependencies actually change. | Everywhere "for flexibility," even around unchanging logic. |
| **What does the abstraction describe?** | A clearly named responsibility or capability. | Vague names like `GenericProcessor`, `BaseManager`, `CommonContext`. |
| **Complexity today?** | Carries cost traded for verifiable benefit. | Many types, branches, configs, and debug hops despite one execution path. |
| **How are variants tested?** | Important cases are covered by tests/contracts. | Many hooks/options lack consumers or anyone knowing how they should behave. |
| **When requirements change?** | Clear owner and edit site; valid differences stay independent. | Requires adding flags/hooks into a shared framework or editing multiple middle layers. |

The **YAGNI** (*You Aren't Gonna Need It*) principle reminds us not to implement features **merely because they might be needed someday**. It does **not** mean forbidding modules, forbidding interfaces, skipping tests, skipping security checks, or waiting until a system turns into a *Large Class* before designing.

### Do Not Confuse "Designing for Change" with "Guessing the Name of Every Change"

A design can stay flexible by having:

- **One place owning a rule**, avoiding duplicating policies across callers.
- Functions with **clear inputs/outputs**, few hidden dependencies, and behavioral tests.
- Data and responsibilities grouped around **existing concepts**.
- Managed boundaries for API calls, databases, or external services, since these are real dependencies.
- Uncertain decisions kept **easy to change or reverse**, rather than making the entire system depend on a guess.

This usually provides better flexibility than pre-creating classes for five unapproved features.

## 2. Signs of Premature Generalization Worth Investigating

Common signals:

| Sign | Diagnostic Question | Risk |
| --- | --- | --- |
| Interface with one implementation and **no notable dependency boundary** | What does the interface protect, or does it just forward one call? | Extra files, extra hops to find code. |
| Multiple abstract/base classes with empty default methods | Do any consumers use these hooks yet? | Encourages uncontrolled overrides, unclear contracts. |
| `PluginRegistry` or `FactoryFactory` holding one choice | Who is allowed to register plugins? Where are versioning and security rules? | Extensibility cost paid with no demand. |
| Fields named `futureOption`, `reserved`, `extraConfig` | Does any current requirement define their values and effects? | Broad API, confusing state combinations. |
| Many flags `isLegacy`, `useNewFlow`, `enableSpecialMode` | Are these real rollouts or imagined scenarios? | Combinatorial test burden, easy behavioral drift. |
| Deep generics despite handling only one data type | Is there type variation actually needing representation? | Harder to read, debug, and understand type errors. |
| Two similar use cases forced into one generic abstraction | Do they share **the same reason to change**? | Coupling between independent policies. |
| Consumers traversing many adapters to do one simple thing | Which abstraction actually holds a rule? | Harder to trace root causes of bugs. |

**These are signals, not automatic verdicts.** An interface with one implementation can remain completely justified when defining a **port for an external service**, needing contract-bound mocks/fakes, supporting multiple environment deployments, or serving as an extension API required by a plugin host.

Conversely, having **two implementations** does not prove an abstraction is right if they coincidentally share a name yet belong to independent policies likely to evolve in different directions.

### Evidence Stronger Than "Seeing Many Layers"

Look for concrete facts:

1. **Current demand:** which use case, contract, consumer, or formal constraint actively uses the extension point?
2. **Change history:** have real variants ever been added; do multiple callers often change together for the same rule?
3. **Executing code:** are there paths running those hooks and options, or do all stay at default values?
4. **Tests:** are expectations and error cases defined for each variant?
5. **Ownership:** who is allowed to change the abstraction, and who owns compatibility and migration?
6. **Cognitive cost:** to edit a small rule, how many files must be opened, flags understood, and classes traversed?

There is no rigid threshold like "one implementation is a smell" or "five parameters is too many." Weighing **benefit against cost in the real context** is what matters.

## 3. Running Case: Calculating Shipping Fees

Suppose a store **currently offers only standard delivery** to two zones: `city` and `remote`. Confirmed policy:

- If the **post-discount order amount** is **500,000 VND or more**, the standard shipping fee is **0 VND**.
- Below the threshold, `city` costs **25,000 VND**, and `remote` costs **45,000 VND**.
- Amounts are in **integer Vietnamese dong**, and input amounts are already validated as non-negative integers within JavaScript's safe integer range.
- No express delivery, in-store pickup, or carrier plugins are approved at this stage.

This is a relatively small contract. Let us compare two implementations.

### 3.1. Premature Approach: A Framework for Every Imagined Delivery Mode

A developer anticipates future delivery, pickup, express, locker, drone, international markets, and per-partner variants. They create the API:

```ts
type HypotheticalShippingContext = Readonly<{
  amountAfterDiscountVnd: number;
  zone: string;
  provider?: string;
  express?: boolean;
  pickupStoreId?: string;
  droneRouteId?: string;
  fallbackPolicy?: string;
  experimentalOptions?: Record<string, unknown>;
}>;

interface ShippingStrategy {
  readonly key: string;
  supports(input: HypotheticalShippingContext): boolean;
  calculate(input: HypotheticalShippingContext): Promise<number>;
}

class StandardShippingStrategy implements ShippingStrategy {
  readonly key = "standard";

  supports(input: HypotheticalShippingContext): boolean {
    return input.provider === undefined || input.provider === this.key;
  }

  async calculate(input: HypotheticalShippingContext): Promise<number> {
    if (input.amountAfterDiscountVnd >= 500_000) return 0;
    return input.zone === "city" ? 25_000 : 45_000;
  }
}

class ShippingStrategyRegistry {
  constructor(private readonly strategies: readonly ShippingStrategy[]) {}

  async calculate(input: HypotheticalShippingContext): Promise<number> {
    const strategy = this.strategies.find(item => item.supports(input));
    if (!strategy) throw new Error("No matching shipping strategy");
    return strategy.calculate(input);
  }
}

const shippingRegistry = new ShippingStrategyRegistry([
  new StandardShippingStrategy(),
]);
```

**This is a diagnostic example, not a recommended design in the assumed context.** The system has only one real strategy. Fields like `droneRouteId`, `fallbackPolicy`, and `experimentalOptions` have no contracts, no tests, and no usage.

Observable issues:

- **Implicit assumption:** `zone` is a generic `string`; if a caller passes an unrecognized value, the implementation defaults to treating it like `remote`. Narrower types protect callers better.
- **Call complexity:** a pure calculation became `async`, requiring `await` and adding a `No matching shipping strategy` error path even though the product needs no lookup.
- **Vague extension point:** it is unclear how far plugins may alter taxes, free thresholds, rounding, or side effects.
- **Test cost:** every future option multiplies combinations, yet there are no requirements to define expected outputs.
- **Navigation cost:** to change the threshold, a developer must trace through registry, interface, strategy, and configuration to reach the formula.

Notably, this **does not prove the Strategy pattern is always bad**. It simply does not fit **current information and demand**. If multiple carriers genuinely must be selected at runtime with a clear plugin contract, a Registry could be the right solution.

### 3.2. Just-Enough Approach: A Function with a Clear Contract

```ts
export type DeliveryZone = "city" | "remote";

export type DeliveryQuoteInput = Readonly<{
  amountAfterDiscountVnd: number;
  zone: DeliveryZone;
}>;

export function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  if (input.amountAfterDiscountVnd >= 500_000) {
    return 0;
  }

  return input.zone === "city" ? 25_000 : 45_000;
}
```

This approach:

- Has **one place responsible** for the standard delivery fee policy.
- Uses `DeliveryZone` to represent **the two actually supported values** instead of accepting arbitrary strings.
- Is **pure and synchronous**: same inputs yield same outputs, with no unnecessary state or I/O.
- Can be tested per condition and evolved when real requirements appear.
- Does not force callers to know nonexistent concepts like providers, drones, or fallbacks.

Lacking `ShippingStrategy` does not mean the system is inflexible. Every caller needing this single policy calls `deliveryFeeVnd`; when that policy changes, there is one place to edit and test. **Focused responsibility** is a valuable form of flexibility today.

### 3.3. Preserving the Contract with Tests, Not Speculation

```ts
import { expect, it } from "vitest";
import { deliveryFeeVnd } from "./shipping";

it("calculates fees for both zones below threshold", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "city",
  })).toBe(25_000);

  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 499_999, zone: "remote",
  })).toBe(45_000);
});

it("is free at and above the threshold", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 500_000, zone: "city",
  })).toBe(0);

  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 500_001, zone: "remote",
  })).toBe(0);
});

it("preserves behavior for zero post-discount order", () => {
  expect(deliveryFeeVnd({
    amountAfterDiscountVnd: 0, zone: "city",
  })).toBe(25_000);
});
```

These tests reflect the **hypothetical contract in section 3**. A value of 0 VND still incurs a fee under the current expression; if the business wants empty orders to be free, that is a separate requirement/bug fix to confirm, not something to slip in while removing redundant abstractions.

TypeScript unions only protect type-checked call sites. If `zone` arrives from HTTP/JSON, runtime validation at the boundary is needed rather than assuming external data naturally conforms to `DeliveryZone`. Real validation demand **is not premature generalization**.

## 4. When Future Change Becomes a Real Requirement

Three months later, the store confirms a new requirement: **customers can pick up orders in-store (pickup) for a 0 VND shipping fee**. Customers choosing standard delivery keep the old policy. This is no longer "maybe someday": there is now a **second business variant**, a contract, and expected outcomes.

We can add that exact variant without building a plugin system:

```ts
import { deliveryFeeVnd, type DeliveryZone } from "./shipping";

type FulfillmentChoice =
  | Readonly<{ kind: "delivery"; zone: DeliveryZone }>
  | Readonly<{ kind: "pickup"; storeId: string }>;

function fulfillmentFeeVnd(
  amountAfterDiscountVnd: number,
  choice: FulfillmentChoice
): number {
  if (choice.kind === "pickup") {
    return 0;
  }

  return deliveryFeeVnd({
    amountAfterDiscountVnd,
    zone: choice.zone,
  });
}
```

This is a **discriminated union**: a `delivery` choice carries `zone`, while a `pickup` choice carries `storeId`. The type checker enforces valid cases instead of allowing every combination of `isPickup`, `zone`, and `pickupStoreId`.

In the fee example, `storeId` is not yet used in pricing, yet it is real data for the pickup option needed by order creation and store selection. If a helper only needs to know **whether it is pickup**, a narrower input type for that calculation alone can also be sensible; there is no need to pass large business objects across every layer.

### 4.1. Tests for the Confirmed Variant

```ts
import { expect, it } from "vitest";
import { fulfillmentFeeVnd } from "./fulfillment";

it("pickup is free even below standard delivery threshold", () => {
  expect(fulfillmentFeeVnd(100_000, {
    kind: "pickup", storeId: "STORE-01",
  })).toBe(0);
});

it("delivery preserves both fees and old threshold", () => {
  expect(fulfillmentFeeVnd(100_000, {
    kind: "delivery", zone: "remote",
  })).toBe(45_000);

  expect(fulfillmentFeeVnd(500_000, {
    kind: "delivery", zone: "city",
  })).toBe(0);
});
```

The example assumes `fulfillmentFeeVnd` is exported from the `fulfillment` module so the test file can import it; the earlier snippet needs `export` added when split into a real module. Beyond fee tests, the actual pickup workflow must check store existence, pickup availability, operating hours, and customer permissions. Those belong in the appropriate workflow/domain service, not stuffed into a pure fee function.

### 4.2. Is This Step Purely Refactoring?

Not entirely. **Adding the pickup option is a feature change** with a new contract that requires acceptance tests. If simultaneously reorganizing code to reuse `deliveryFeeVnd`, separate two goals:

1. **Preserve** outcomes for existing delivery choices.
2. **Add** new behavior for pickup per the approved specification.

If `deliveryFeeVnd` is a public API, do not delete it or break its signature just to add a new fulfillment choice. A wrapper like `fulfillmentFeeVnd` above can preserve the old API during transition; retiring the old API must consider consumers and versioning.

### 4.3. When Does a Strategy or Registry Become Worthwhile?

For instance, later the system **genuinely integrates** two or more shipping carriers with independent contracts:

- One carrier requires calling a quoting API and handling timeouts.
- Another uses synced rate tables with a different retry policy.
- Merchants can select providers at runtime; providers may be released or governed independently.
- Shared contract tests are needed for currency units, error outputs, and quote responsibilities.

At that point, an interface like `ShippingRateProvider` with multiple real implementations, dependency injection, and provider-selection strategies **can create value**. That boundary is built because **variation and dependencies are already present**, not out of a wish to support "every future shipping method."

You do not need to wait for a specific implementation count: an adapter for an external API already provides value for controlling side effects and testing even before a second provider exists. **Why an interface exists** matters more than class count.

## 5. Flexibility Through the Right Boundaries, Not Pattern Count

Techniques that provide value right away:

### 5.1. Naming After Current Responsibility

```ts
function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  // A delivery policy with clear name and limits.
  return input.amountAfterDiscountVnd >= 500_000
    ? 0
    : input.zone === "city" ? 25_000 : 45_000;
}
```

The name `deliveryFeeVnd` conveys what the code does. Conversely, `calculateAnyPriceForAnyFulfillmentInAnyMarket` sounds generic yet supplies no precise contract. A narrowly scoped name does not hinder renaming or splitting concepts when real demand emerges.

### 5.2. Isolating Rules Likely to Change

If multiple callers need the fee, do not duplicate the free threshold in five places. Share a fee function belonging to the active policy. This is grounded *Duplicate Code* remediation: **a single business rule** needs a single source of truth, not an engine for hundreds of hypothetical rules.

### 5.3. Separating Calculation from Actual I/O

An order-creation flow may require a repository, payment gateway, and event publisher. Those are **real dependencies** needing testability and error management regardless of whether there is one or many implementations. You can separate:

```ts
type OrderRepository = {
  save(order: Order): Promise<void>;
};

async function persistQuotedOrder(
  order: Order,
  repository: OrderRepository
): Promise<void> {
  await repository.save(order);
}
```

This snippet assumes `Order` is an existing application type and only illustrates **the I/O boundary**. Passing a contracted repository enables testing and infrastructure swaps without tying pricing rules to a database. Yet adding five classes like `RepositoryAdapterFactory`, `RepositoryAdapterProvider`, and `RepositoryAdapterResolver` without operational justification is again an abstraction layer to scrutinize.

### 5.4. Keeping Uncertain Decisions Reversible

Place validation at boundaries, use clear types, avoid hiding request state in singletons, and write behavioral tests for public APIs. These practices **reduce the cost of real changes**, even without predicting which changes will arrive.

Flexible design does not mean "never having to edit callers." It means when a requirement arrives, **the scope and cause of change are understandable and controllable**.

## 6. When Is Upfront Investment Reasonable?

Do not turn YAGNI into an excuse to ignore known risks. There are cases where building a boundary or extensibility **before having multiple implementations** is justified:

| Situation | Why Is It Justified? | What Must Be Proven? |
| --- | --- | --- |
| **Public APIs hard to change later** | External consumers face high upgrade costs. | Real contracts and compatibility, rather than guessing every optional field. |
| **Plugin system is a product requirement** | Third parties truly need to supply custom implementations. | Registration, permissions, versioning, errors, and contract tests. |
| **Infrastructure boundaries with I/O** | Must manage retries, timeouts, test fakes, per-environment provider swaps. | Minimal contract and necessary dependencies. |
| **Hard-to-reverse data/schemas** | Migrations affect historical data and clients. | Compatibility rules, transition plans, and rollback conditions. |
| **Safety and compliance** | Irreversible decisions or errors carry severe consequences. | Concrete control requirements, owners, and matching tests/audits. |
| **Variants already in an approved plan** | Clear acceptance criteria and integration schedule exist, not rumors. | Real boundaries between variants without expanding past understood scope. |

Even in these cases, design **narrow, clear contracts** rather than turning "hard to change" into an excuse for unrequested configuration points.

### One-Way and Two-Way Decisions

- **Relatively reversible** decisions (turning an internal function into a Strategy when variants arrive) can usually wait for evidence.
- **Hard-to-reverse** decisions (publishing a wire format, altering persisted data models, committing API versions to partners) need earlier scrutiny and compatibility checks.

This distinction depends on real architecture: an internal refactoring inside a monorepo may be cheap, whereas the same change in a published library is costly. **Do not apply one blanket rule to every boundary.**

## 7. The Cost of Premature Abstraction Is Not Just Line Count

Evaluating cost requires looking at what a team must maintain:

| Cost Type | Real-World Manifestation | How to Gather Evidence |
| --- | --- | --- |
| **Cognitive** | A small fee edit requires tracing multiple interfaces/registries. | Trace a request path, check reviews and root-cause investigation time. |
| **Compatibility** | A shared interface forces retaining unused parameters. | Inspect callers, public contracts, affected deployments. |
| **Testing** | Unrequested options/hooks multiply combinatorial states. | Test matrices, rare-branch bugs, coverage of real paths. |
| **Operational** | Plugins/configs add failure modes and ambiguous provider selection. | Logs, traces, incidents, configuration procedures. |
| **Coupling** | Changing one policy forces editing multiple independent consumers. | PR history, module dependencies, co-changing file counts. |
| **Performance** | Extra registry lookups, serialization, or unneeded async calls. | Benchmark/profile sensitive paths; do not guess from looks. |

These indicators are **directional signals**. There is no rule like "three layers is too many" or "two co-edits require Extract Class." A framework can be worth it if solving a real multi-consumer problem despite internal complexity.

**The value equation:** the error-prevention and change-cost savings in credible scenarios must outweigh today's API, testing, deployment, and maintenance costs.

## 8. Relation to Other Code Smells

Premature generalization can **cause or mask** other code smells:

| Related Code Smell | Connection | How to Examine |
| --- | --- | --- |
| **Large Class** | `UniversalManager` created to handle every future business type. | Identify real existing responsibilities; split by owner and justified changes. |
| **Long Method** | A generic engine with many `mode`, `strategy`, `fallback` branches. | Find branches with real consumers; do not Extract Method everywhere just to hide length. |
| **Duplicate Code** | Fear of duplication forces two independent policies to share an abstraction. | Share only when meaning, contract, and reason to change match. |
| **Feature Envy** | Generic helper must read many fields from other objects. | Reassess data and behavior ownership; reduce excess dependencies. |
| **Shotgun Surgery** | Adding one option to the engine forces editing many strategies, configs, and adapters. | Review extension-point design and variation scope. |
| **Long Parameter List** | A function takes `futureOption`, `reserved`, and boolean mode parameters. | Remove inputs serving no current behavior before considering parameter objects. |
| **Dead Code** | Abstract hooks, plugin placeholders, and future branches with no execution paths. | Check registrations, public APIs, and feature flags before verified removal. |

For instance, a `GenericRuleEngine` might eliminate a few lines of syntactic *Duplicate Code* while locking the entire product onto a confusing rule model. **Lowering one isolated metric does not prove design quality improved.**

## 9. Process for Choosing Just-Enough Flexibility

```mermaid
flowchart TD
    A["Idea to add abstraction/extension point"] --> B["State concrete change and owner"]
    B --> C{"Need, constraint, or variant confirmed?"}
    C -- "Not yet" --> D["Keep code clear, narrow responsibilities, and test"]
    D --> E["Record hypothesis, do not build framework"]
    C -- "Yes" --> F["Compare variants, contracts, and boundaries"]
    F --> G["Pick smallest abstraction solving the need"]
    G --> H["Add tests for old and new"]
    H --> I["Make small change, read diff"]
    I --> J{"Benefit exceeds new coupling/cost?"}
    J -- "Not yet" --> K["Reduce scope or adjust boundary"]
    K --> F
    J -- "Yes" --> L["Stop at known needs"]
```

A practical sequence:

1. **Write requirements in the present tense.** "Two carriers need fees calculated under two approved contracts" is more concrete than "later we will probably have many carriers."
2. **Note real similarities and differences.** Inputs, outputs, errors, read timing, policy owners, and side effects.
3. **Find stable ownership boundaries.** A pure helper, infrastructure adapter, or domain module may suffice; do not start from a flashy pattern name.
4. **Assess deferral.** If an internal change is cheap, keep it simple today. If it is a hard-to-change public contract, design and test that specific contract early.
5. **Write behavioral tests before refactoring.** Cover current variants, edge cases, and meaningful errors.
6. **Trim unused abstractions, or add exactly one real extension point.** Do not widen APIs for unrequested scenarios.
7. **Run typecheck/tests and read diffs.** Compare outputs, side effects, errors, and callers. For public APIs, check versioning and consumers.
8. **Evaluate navigation cost.** Is changing a rule easier? Must new flags be added when new requirements arrive? If not, the abstraction may still be wrong.
9. **Stop once the real change is solved.** Do not try to finish a "system supporting every possibility" in the same PR.

## 10. Refactoring Back: Removing Unused Generalization Layers

An existing overly generalized design does not require a rewrite from scratch. You can **narrow abstractions gradually** after checking scope and contracts.

### 10.1. Identify Current Execution Paths

In the `ShippingStrategyRegistry` example:

- The registry holds only one `StandardShippingStrategy`.
- No valid consumer registers additional strategies.
- Fields `droneRouteId` and `experimentalOptions` have no used contracts.
- The current calculation is pure, needing neither `Promise` nor external dependencies.

These are **hypotheses to confirm in a real codebase**. Before deleting the registry, check public exports, runtime registrations, configurations, dependency injection, and supported releases. "IDE sees only one class" does not prove no external plugins exist.

### 10.2. Protect Behavior

Add characterization tests at the **caller layer** for all currently supported values: `city`, `remote`, below/at/above threshold, valid input bounds, and committed error behavior. If callers use `await registry.calculate(...)`, replacing it with a synchronous function may still require an adapter to preserve **the return-type contract and error handling** at the boundary.

Do not silently turn an async API synchronous if public consumers rely on a `Promise`, even when the numeric fee matches.

### 10.3. Extract Calculation Core, Keep Adapter If Needed

One transition path can be:

```ts
// Core: synchronous calculation matching the real policy.
function deliveryFeeVnd(input: DeliveryQuoteInput): number {
  if (input.amountAfterDiscountVnd >= 500_000) return 0;
  return input.zone === "city" ? 25_000 : 45_000;
}

// Adapter only when needed to preserve an async API with consumers:
async function calculateShippingLegacy(
  input: DeliveryQuoteInput
): Promise<number> {
  return deliveryFeeVnd(input);
}
```

Here the adapter has a **practical compatibility** reason if an old contract expects a Promise, not "to stay flexible for every future." When no consumer needs the adapter, keeping it merely recreates a redundant layer.

If the old interface accepted `zone: string` and treated unknown values as `remote`, tightening to a union is a **type-contract change**. Confirm supported data domains and validation before deciding to drop the legacy behavior.

### 10.4. Remove Unused Parts Then Verify

Once callers use the new core and the old path is confirmed to have no consumers, remove unused plugin placeholders, flags, and registry. Review diffs to ensure you did not drop module startup side effects, dynamic registrations, or valid rollback paths.

This follows **Remove Middle Man / Collapse Hierarchy / Inline Function** or call-flow simplification depending on actual structure. There is no need to apply all techniques at once. The goal is **reducing useless indirection** while preserving necessary contracts.

## 11. Common Misconceptions and Traps

**"YAGNI means no architecture is needed."** False. Assigning clear responsibilities, testing behavior, managing data, and controlling side effects are current work. YAGNI opposes building unneeded capabilities, not good design.

**"One interface, one implementation is definitely a smell."** False. Interfaces for I/O ports, committed plugin APIs, or test fakes can hold real value. Ask for rationale and evidence rather than counting.

**"More extension points mean more flexibility."** Not necessarily. Every hook adds contracts, states, and compatibility duties. A hard-to-understand, hard-to-test system can be **less flexible** despite having many interfaces.

**"Never create an abstraction until the third copy."** The "rule of three" is a heuristic, not a law. A domain concept with clear invariants can be worth extracting the first time; conversely, three syntactically similar blocks belonging to three independent policies still should not be forced together.

**"Predicting more reduces future edits."** When predictions miss, the team must maintain redundant classes and revise imaginary APIs. Designing cleanly to change as new information arrives is usually more economical.

**"Making every choice a config avoids editing code."** Config is also an API needing schemas, validation, defaults, security, tests, and operations. A config parameter without a use case can cause more bugs than it saves code edits.

**"One shared engine is always better than duplicated code."** Share when **responsibilities and reasons to change match**; if two policies have separate owners, a little syntactic duplication lets them evolve independently.

**"Removing a registry cannot change behavior."** It can alter Promises, errors, selection precedence, registrations, logs, or side effects. Analyze callers and contracts rather than comparing only final numbers.

**"Green tests prove the abstraction makes sense."** Tests protect checked behavior; they do not automatically prove overall maintenance cost or future change direction. Clarity and coupling still need evaluation.

**"Upfront investment is always wrong."** For hard-to-migrate data, public APIs, safety requirements, or committed plugin platforms, preparing boundaries early can be right. What to avoid is **committing to ununderstood variants**.

## 12. Practice Exercise: Should We Build a Report Export Engine?

An application currently only needs to export CSV reports. The team already has:

```ts
type ReportRow = Readonly<{
  orderId: string;
  totalVnd: number;
}>;

function escapeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportCsv(rows: readonly ReportRow[]): string {
  const header = "orderId,totalVnd";
  const body = rows.map(row =>
    escapeCsvCell(row.orderId) + "," + String(row.totalVnd)
  );
  return [header, ...body].join("\n");
}
```

Assumed policy: inputs already have valid IDs and amounts, CSV is built as a string, every ID field is wrapped in double quotes with internal double quotes escaped, and the first line is the header. This snippet is a **minimal example**, not covering all encoding variants, formula injection, or CSV dialects in real products.

Someone proposes building immediately:

```ts
interface ReportExporter {
  supports(format: string): boolean;
  export(rows: readonly ReportRow[]): Promise<Uint8Array>;
}

interface ReportExporterFactory {
  create(format: string, version: string): ReportExporter;
}
```

The rationale given: "Later we'll definitely have PDF, XLSX, XML, cloud storage, streaming, and 10 more options." Yet **no requirements or consumers** exist for any of those formats.

### Questions

1. What **currently existing** problem do the interface/factory solve? Or are they mainly built on speculation?
2. Which parts of `exportCsv` are **real responsibilities** that should stay easy to understand and test?
3. If next week product confirms adding **JSON download**, what is the smallest change? Are a factory and registry immediately needed?
4. If PDF later must call an external service and return binary data asynchronously, should we force `exportCsv` today to return `Promise<Uint8Array>` just so all formats look uniform?
5. Suppose a public API already promised a `string` return type for CSV; is changing it to `Uint8Array` merely to generalize a contract-preserving refactoring?
6. What tests are necessary before editing `exportCsv` to avoid losing data, altering order, or escaping wrongly?

### Guidance and a Grounded Extension Step

**Questions 1–2:** With only CSV, `exportCsv` has clear inputs/outputs; an interface with `supports`, a factory taking `version`, and an async binary API solve no confirmed need. Current issues still need doing right: escaping, column order, newline conventions, and security constraints when exporting CSV.

**Question 3:** When JSON download is approved, a simple function can be added:

```ts
function exportJson(rows: readonly ReportRow[]): string {
  return JSON.stringify(rows);
}

type ReportFormat = "csv" | "json";

function exportReportText(
  rows: readonly ReportRow[],
  format: ReportFormat
): string {
  return format === "csv" ? exportCsv(rows) : exportJson(rows);
}
```

This is a **feature change** with new tests, not a structural-only "refactoring." Both real formats return text in the example, so a small, readable branch fits well. If later many independent implementations, streaming, binary formats, or plugins appear, the contract can be re-evaluated then.

**Questions 4–5:** Do not force CSV into an async/binary API merely for an imagined future PDF path, unless the system has a **genuinely necessary contract covering both**. Changing a public return type can break consumers even though bytes can represent the same information; versioning and migration must be considered.

**Question 6:** At minimum, test header and row ordering, comma characters in IDs, double quotes, empty strings, newlines inside quoted fields, empty lists, and output conventions. For CSV opened in spreadsheets, assess **formula injection** per your threat model and approved escaping/neutralization mechanisms; do not assume adding quotes is always enough.

Example tests for the current contract:

```ts
import { expect, it } from "vitest";
import { exportCsv } from "./report";

it("preserves header and row ordering", () => {
  expect(exportCsv([
    { orderId: "A-1", totalVnd: 100_000 },
    { orderId: "B-2", totalVnd: 200_000 },
  ])).toBe(
    'orderId,totalVnd\n"A-1",100000\n"B-2",200000'
  );
});

it("escapes double quotes in order ID", () => {
  expect(exportCsv([
    { orderId: 'A"2', totalVnd: 10 },
  ])).toBe('orderId,totalVnd\n"A""2",10');
});

it("outputs only header when list is empty", () => {
  expect(exportCsv([])).toBe("orderId,totalVnd");
});
```

The test example assumes `exportCsv` is exported from `report.ts`; the earlier illustrative code needs `export` added when used as a separate module. These test cases do not automatically prove safety for all data opened in spreadsheet software.

### Self-Assessing Cost

| Option | Benefit | Cost / Risk |
| --- | --- | --- |
| Keep `exportCsv` with clear tests | Few parts to understand, simple contract. | When a second format arrives, an appropriate API must be added. |
| Add `exportJson` when real demand arrives | Each format has clear responsibility, easy to test separately. | One format selection point; must manage input and response types. |
| Build factory/plugin for all formats from day one | Looks extensible on paper. | Unclear contracts, unused hooks, return-type changes may break clients. |
| Extract export service when PDF/streaming/real providers arrive | Can control I/O, errors, and deployment lifecycles. | Network, operational, and compatibility costs must be justified by real demand. |

## 13. Checklist Before Adding or Removing an Abstraction

1. **What real change needs support?** Is there a user story, API contract, bug, or existing dependency?
2. **Are variants understood?** Are differences in inputs, outputs, errors, side effects, ownership, and versioning clear?
3. **Does the abstraction have one expressible responsibility?** Or does a vague name hide an unknown bundle of features?
4. **Is there a real consumer for the extension point?** If only one implementation, does it protect a significant boundary like I/O or a plugin contract?
5. **Are unused flags/options being created?** Who guarantees valid combinations and tests them?
6. **Can a simpler design keep the rule centralized?** Do pure functions, clear modules, or union types suffice?
7. **Is this decision easy or hard to reverse?** Do public APIs, schemas, and historical data need earlier protection?
8. **Is the total cost of the abstraction justified?** Code navigation, tests, coupling, deployment, versioning, debugging?
9. **If removing redundant layers, are usages and contracts verified?** Public exports, DI, dynamic registries, Promises, side effects?
10. **Do tests protect existing behavior and new changes?** Are characterization tests separated from acceptance tests?
11. **Does refactoring clarify boundaries?** Or merely shrink file counts / raise class counts out of preference?
12. **Is there a stopping condition?** Stop at known variants without trying to finish unspecified scenarios.

**Conclusion:** Flexible design is not a contest to create the most interfaces, strategies, or configurations. It is the ability to **change the right responsibility with controllable scope and risk**. *Premature Generalization* happens when we pay costs for ununderstood variants, making today's code harder to read and maintain. Favor clear contracts, explicit dependencies, tests, and a single source of truth for real rules; add extension points **when evidence of variation or hard-to-reverse constraints exists**, and keep the freedom to adjust the design when new information emerges.

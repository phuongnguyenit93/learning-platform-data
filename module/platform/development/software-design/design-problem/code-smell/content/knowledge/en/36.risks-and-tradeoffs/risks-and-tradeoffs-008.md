# Detecting Over-Refactoring and Abstractions That Make Code Harder to Read

A team notices some repeated conditionals in a shipping fee calculation function and decides to "clean up the architecture." After refactoring, a tiny change to the free-shipping threshold must pass through ShippingEligibilityPolicy, ZoneFeeResolver, ShippingCalculationService, ShippingQuoteFactory, ShippingFacade, and a configuration object wired via dependency injection. Every class is short, names look professional, and individual unit tests are green. Yet readers must open multiple files just to see where a number comes from; adding a new zone forces editing multiple interfaces and mocks together.

These are signs of **over-refactoring** and **over-abstraction**. The new structure adds layers of indirection without creating valuable responsibility boundaries, real variation, or substitutability. The cost of understanding code rises while the effort of making changes does not shrink.

The lesson **"Detecting Over-Refactoring and Abstractions That Make Code Harder to Read"** belongs to the **Risks and Trade-offs** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to uncover responsibility and maintainability risks; verify them with context, tests, and metrics; and choose suitable refactorings.

**After this lesson**, learners can spot abstractions that merely add indirection; distinguish acceptable duplication from duplicated knowledge; assess costs of reading, editing, testing, and debugging; determine when interfaces, factories, strategies, or generic frameworks are genuinely warranted; and adjust or remove abstractions when evidence shows they make changes harder.

## 1. What Is Over-Refactoring?

Refactoring alters internal structure while preserving observable behavior to make code easier to understand, change, or keep safe. Yet every abstraction carries a cost: new concept names, files, dependencies, navigation hops, and rules to remember.

**Over-refactoring** happens when structural steps multiply without commensurate benefits. **Over-abstraction** happens when introducing a generalized concept or intermediary layer that does not reflect actual domain or consumer needs.

A design can contain many classes and remain sound if they represent independent policies, lifecycles, or boundaries. Conversely, a module with only a few functions can still be over-abstracted if callers must pass numerous flags or learn an opaque DSL.

Therefore, over-refactoring cannot be detected by counting classes. Ask: **which decision does this abstraction protect, which consumers does it serve, and which change cost does it reduce?**

## 2. Good Abstractions Solve a Real Problem

An abstraction worth keeping usually delivers at least one of these values:

- **Hides real variation:** multiple existing implementations need to be swapped behind a shared contract.
- **Protects invariants:** an object/module owns keeping a rule or state consistent.
- **Names a domain concept:** the abstraction name helps readers grasp a business decision.
- **Isolates boundaries:** shields protocols, SDKs, databases, or external systems.
- **Reduces coupling:** callers depend on a stable contract rather than implementation details.
- **Localizes change:** a rule is owned in one place with clear responsibility.
- **Creates a test seam:** allows swapping an external dependency to test critical behavior.

An abstraction need not meet all of these. Yet if no concrete value can be named, examine whether it exists merely because "we might need it later."

### Example: A Meaningful Interface

If the application genuinely supports two map providers, a contract protects the boundary:

~~~ts
type Coordinates = Readonly<{
  latitude: number;
  longitude: number;
}>;

type Route = Readonly<{
  distanceMeters: number;
  durationSeconds: number;
}>;

interface RoutingProvider {
  calculateRoute(
    origin: Coordinates,
    destination: Coordinates
  ): Promise<Route>;
}
~~~

Two adapters can implement this contract because they substitute for each other at an integration boundary. The interface clarifies the capability the application needs without exposing vendor-specific SDKs.

### Example: An Interface Without Value

If there is only one pure fee-calculation function and no consumer needs to swap implementations:

~~~ts
interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

class DefaultShippingFeeCalculator implements ShippingFeeCalculator {
  calculate(input: ShippingInput): number {
    return input.subtotalVnd >= 600_000
      ? 0
      : input.zone === "city" ? 25_000 : 45_000;
  }
}
~~~

The interface and class may merely forward one expression. Without a boundary or real variation, a well-named function is easier to read and test.

## 3. Signals That Abstractions Increase Reading Cost

| Signal | Question to Verify |
| --- | --- |
| Multiple forwarding layers | Does this class add a decision or just delegate to another method? |
| Single-implementation interface | Is there a real need to swap or just speculation about the future? |
| Factory creating one fixed object | Is there runtime selection or lifecycle logic needing a factory? |
| Generic framework for one use case | Do multiple use cases share semantics needing a framework? |
| Many wrappers around one value | Does the wrapper protect an invariant or merely rename a primitive? |
| Tiny helper named identically to its line of code | Does it name a concept or merely obscure an expression? |
| Callers passing multiple booleans/modes | Does the API merge distinct workflows or make behavior hard to predict? |
| Tests mocking many internal classes | Are dependencies real boundaries or self-inflicted indirection? |
| Small changes touching many files | Did the abstraction gather responsibility or scatter wiring? |
| Readers tracing long call graphs | Can related data and behavior be brought closer together? |

A single signal is inconclusive. For example, a factory may be needed for complex lifecycle objects; a wrapper may protect currency units or valid states. Examine multiple signals alongside a concrete change task.

## 4. Initial Example: A Small, Clear Policy

Suppose shipping rules are simple:

- Orders from 600,000 VND ship free.
- Below threshold, city zone costs 25,000 VND.
- Remote zone costs 45,000 VND.

~~~ts
type DeliveryZone = "city" | "remote";

type ShippingInput = Readonly<{
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

function calculateShippingFeeVnd(input: ShippingInput): number {
  if (input.subtotalVnd >= 600_000) {
    return 0;
  }

  return input.zone === "city" ? 25_000 : 45_000;
}
~~~

This is a short function whose name states the outcome, with strongly typed inputs and no side effects. It can be tested directly.

There is no reason to create a separate class for each branch simply because it can be named. If rules grow, extract helpers or policies as real needs emerge.

## 5. The Same Example Over-Abstracted

A design can gradually turn into:

~~~ts
interface FreeShippingEligibilityPolicy {
  isEligible(input: ShippingInput): boolean;
}

class ThresholdFreeShippingPolicy
  implements FreeShippingEligibilityPolicy {
  isEligible(input: ShippingInput): boolean {
    return input.subtotalVnd >= 600_000;
  }
}

interface ZoneFeeResolver {
  resolve(zone: DeliveryZone): number;
}

class DefaultZoneFeeResolver implements ZoneFeeResolver {
  resolve(zone: DeliveryZone): number {
    return zone === "city" ? 25_000 : 45_000;
  }
}

interface ShippingCalculationService {
  calculate(input: ShippingInput): number;
}

class DefaultShippingCalculationService
  implements ShippingCalculationService {
  constructor(
    private readonly eligibility: FreeShippingEligibilityPolicy,
    private readonly zoneFees: ZoneFeeResolver
  ) {}

  calculate(input: ShippingInput): number {
    if (this.eligibility.isEligible(input)) {
      return 0;
    }

    return this.zoneFees.resolve(input.zone);
  }
}

class ShippingQuoteFactory {
  constructor(
    private readonly calculator: ShippingCalculationService
  ) {}

  create(input: ShippingInput): { feeVnd: number } {
    return { feeVnd: this.calculator.calculate(input) };
  }
}
~~~

Each class reads cleanly on its own, yet understanding a single calculation requires tracing several definitions. With only one threshold, two zones, and one consumer, this abstraction shows no commensurate payoff.

### Incurred Costs

- Understanding the result requires opening interfaces, implementations, services, and factories.
- Testing the overall function requires constructing an object graph.
- Changing the threshold may require editing config or implementations indirectly.
- Adding a zone creates no new policy, yet can multiply test fixtures.
- Reviewers must learn multiple abstraction names even though the business decision is one simple calculation.
- When debugging, stack traces contain forwarding frames adding no context.

This is the **abstraction tax**: the cost in reading, navigation, testing, and maintenance paid to use an abstract structure.

## 6. Indirection: Walking Through Many Layers to See a Decision

Indirection helps when hiding a complex boundary. It hurts when it merely delays seeing the decision.

A call chain like this warrants scrutiny:

~~~mermaid
flowchart TD
    A["CheckoutController"] --> B["ShippingFacade"]
    B --> C["ShippingQuoteFactory"]
    C --> D["ShippingCalculationService"]
    D --> E["FreeShippingEligibilityPolicy"]
    D --> F["ZoneFeeResolver"]
    F --> G["DefaultZoneFeeResolver"]
    E --> H["ThresholdFreeShippingPolicy"]
~~~

If each node simply forwards a call, readers traverse multiple hops to understand one calculation. If nodes represent genuine boundaries—such as controller, application use case, policy, and provider adapter—layering can be justified.

### Counting Navigation Steps as a Signal

For a specific change, record:
- Files opened to locate the decision.
- Jumps from interface to implementation.
- Wrappers adding neither logic nor contracts.
- Dependencies constructed just to run a test.
- Places edited when changing one rule.

Do not set a goal that "every call chain has only two hops." Look for hops that contribute zero value.

## 7. Forms of Abstraction Tax

### 7.1. Cognitive Cost

Readers must learn extra abstraction names and relationships. Good names lower this cost; near-synonymous names like Calculator, Resolver, Provider, Factory, and Manager obscure who owns a decision.

### 7.2. Navigation Cost

Spreading one concept across many files increases context switches—especially painful when related functions, types, and configs live in distant packages.

### 7.3. Testing Cost

A pure function tests via inputs and outputs. A web of interdependent objects can force mocking multiple interfaces even with zero side effects.

### 7.4. Debugging Cost

Errors passing through layers of wrappers lengthen stack traces without enriching diagnostics. Debuggers step through forwarding methods before reaching actual logic.

### 7.5. Change Cost

A simple rule change may require updating interfaces, implementations, factories, registrations, mocks, and fixtures. When those classes always change together, the abstraction failed to isolate an independent reason to change.

### 7.6. Runtime and Operational Cost

Abstractions rarely cause major overhead in typical apps, though dynamic dispatch, reflection, serialization, or plugin discovery can add real cost. Measure performance when relevant; do not cite runtime cost without evidence.

## 8. Distinguishing Useful Abstractions from Pure Forwarding

A wrapper is not automatically useless. It may:
- Convert units or formats.
- Enforce invariants.
- Add context.
- Manage transactions/lifecycles.
- Hide SDKs or protocols.
- Enforce authorization.
- Select implementations based on runtime configuration.

Example of a valuable adapter:

~~~ts
interface PaymentPort {
  charge(
    amountVnd: number,
    idempotencyKey: string
  ): Promise<PaymentReceipt>;
}

class AcmePaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: AcmeSdk) {}

  async charge(
    amountVnd: number,
    idempotencyKey: string
  ): Promise<PaymentReceipt> {
    const response = await this.sdk.createCharge({
      amount: amountVnd,
      currency: "VND",
      idempotency_key: idempotencyKey,
    });

    return {
      providerReference: response.charge_id,
    };
  }
}
~~~

This adapter translates an internal contract to an external SDK. It has a clear reason to exist even with a single provider today because it shields the application from vendor types and protocols.

Conversely, a class whose body is just `this.delegate.execute(input)` without altering contracts, guarding boundaries, or adding behavior should be considered for removal.

## 9. Premature Generalization: Generalizing Before Understanding Variants

A common form of over-abstraction is building a framework from two examples that look alike.

For instance, two notification flows both "format then send." The team builds a generic pipeline featuring:
- Pre/post hooks.
- Plugin registry.
- Strategy selector.
- Configurable retry policy.
- Template resolver.
- Event middleware.
- Custom callback chains.

Yet OTP delivery needs strict deadlines and tight retry caps, whereas newsletter delivery batches and retries slowly. The two flows share only a few lines of syntax while having distinct semantics.

**Syntactic reuse does not prove a shared domain abstraction.**

### Signals of Premature Generalization

- Only one real consumer exists, yet the API supports multiple unused modes.
- Generic types or configs carry speculative parameters.
- Hooks/plugins exist with zero implementations.
- The framework is harder to understand than two concrete implementations.
- Callers must pass default options or empty values.
- Adding a real variant requires exceptions and special cases inside the abstraction.

### When to Wait?

Until two or more real cases exist with stable semantics, keep concrete implementations and observe. When real variants emerge, compare them to extract the genuinely shared contract.

There is no rigid rule requiring waiting for exactly three repetitions. The principle is **do not generalize for an imagined future when present costs are already concrete**.

## 10. DRY Does Not Mean Every Similar Snippet Must Be Shared

Two identical-looking snippets can represent different policies. Merging them into one abstraction causes changes in one domain to unexpectedly affect the other.

Examples:
- Domestic delivery fees and international freight both multiply kilometers by a rate, yet taxes, rounding, and surcharges differ.
- OTP retries and marketing email retries both loop, yet deadlines and risks differ.
- Read-access checks and approval checks both share `if` structures, yet policy owners differ.

Distinguish:

- **Duplicate knowledge:** the same business rule stored in multiple places; changes must update together.
- **Similar implementation:** similar syntax with different reasons to change.
- **Shared mechanism:** shared execution mechanics where passed-in policies have explicit contracts.
- **Coincidental duplication:** code currently resembling other code without evidence it will evolve together.

### Example

When two policies have distinct semantics, keeping them separate can be safer:

~~~ts
function calculateDomesticShippingFee(
  distanceKm: number,
  zone: DomesticZone
): number {
  // Domestic rules.
  return Math.round(distanceKm * domesticRate(zone));
}

function calculateInternationalShippingFee(
  weightKg: number,
  destination: CountryCode
): number {
  // International rules.
  return Math.ceil(weightKg * internationalRate(destination));
}
~~~

Do not force both functions into a generic ShippingCalculator just because both return numbers. If a genuine shared contract later emerges, build the abstraction from well-understood semantics.

## 11. Locality: Keeping Decisions Near Data and Call Sites

Code is readable when readers can see inputs, decisions, and outputs within a coherent region. Locality does not mean cramming everything into one file; it means concepts that change together are easy to find and understand together.

For example, if DiscountPolicy has eligibility, caps, and reason codes, they can live together in the discount module. There is no need to place every helper in a separate package. If the policy calls a payment provider, that signals mixed boundaries.

### Assessing Locality

- When reading a function, can you follow the main steps without opening many files?
- Are policy types/configs close to their implementation?
- Can callers understand the contract without reading internal details?
- Does a small edit force updating multiple registries or factories?
- Can the policy be tested without bootstrapping the entire application?

A module spanning multiple files can still have high locality if organized inside one package with a clear contract. Conversely, one large file has poor locality if it mixes unrelated domains and workflows.

## 12. Over-Abstraction and Other Code Smells

Over-abstraction frequently masks or breeds other smells:

| Smell | How Over-Abstraction Makes It Worse |
| --- | --- |
| **Long Method** | Splitting into excessive one-line helpers obscures the main flow. |
| **Large Class** | Splitting into classes while keeping one facade knowing every domain. |
| **Duplicate Code** | Building premature generic frameworks, or copying framework configs across places. |
| **Feature Envy** | Building wrappers that repeatedly call another object's getters instead of moving behavior to the owner. |
| **Shotgun Surgery** | A small change edits interfaces, factories, registries, adapters, and mocks across packages. |
| **Middle Man** | A chain of delegates forwarding requests without adding contracts or behavior. |
| **Speculative Generality** | Supporting plugins, strategies, hooks, or modes without real demand. |

Never substitute smell names for investigation. A facade may be sound as a stable use-case API; a one-line helper may name a tricky algorithm; a strategy may be needed when runtime truly selects among policies.

## 13. Measuring Reading and Change Cost Instead of Counting Classes

Pick a real change request and record:

| Observation | What to Record |
| --- | --- |
| Navigation hops | Times opening interfaces/implementations/wrappers to locate a decision. |
| Forwarding layers | Layers forwarding without changing semantics. |
| Setup burden | Dependencies/mocks needed to test one policy. |
| Change surface | Modules actually requiring edits. |
| Verification surface | Consumers/boundaries needing tests. |
| Active effort | Time spent understanding, editing, testing, and reviewing. |
| Rework | Re-edits caused by abstractions hiding assumptions or owners. |
| Co-change | Do the new abstractions always get edited together? |
| Review clarity | Can reviewers understand the change from the diff and contract? |

### Do Not Rely on a Single Metric

- Many files can reflect clean separation.
- Many mocks may be warranted in integration testing.
- High fan-out can be valid in an application orchestrator.
- A wrapper may protect compatibility.
- Longer change time might stem from scope or other complexity.

Use metrics as signals prompting questions. Combine them with issues, PRs, tests, reviews, and developer feedback.

## 14. Decision Matrix: Keep, Simplify, or Split?

| Evidence | Potentially Suitable Decision |
| --- | --- |
| Abstraction represents a stable policy with multiple consumers | Keep contract and implementation boundary. |
| Class only forwards a method without protecting a contract | Inline or Remove Middle Man. |
| Single-implementation interface shielding an external SDK | Consider keeping as an integration port. |
| Single-implementation internal interface with no real seam | Consider replacing with a function/module. |
| Generic framework with many unused modes | Narrow to current use cases. |
| Two syntactically similar blocks with different owners | Keep separate; avoid artificial unification. |
| Long method representing one continuous business flow | Keep orchestration readable; extract only meaningful concepts. |
| Class with multiple independent reasons to change | Split by owner/policy, not per method. |
| Small change edits many wrappers/registries | Inspect abstraction graph and trim forwarding. |
| Insufficient data on variants | Keep concrete design; wait for real demand. |

### Decision Questions

1. Does this abstraction carry a clear domain name?
2. Does it own behavior/invariants or just rename a call?
3. Are there genuinely independent consumers or implementations?
4. Do variants share semantics and lifecycles?
5. If removed, would callers have to know details they should not know?
6. If kept, must readers learn more concepts than the benefit warrants?
7. Will the next change become simpler?

## 15. Safe Simplification Workflow

Do not delete interfaces en masse merely because you see many files. Proceed in one small step:

1. Pick a use case with observed high reading or change cost.
2. Trace the call flow from entry point to the final decision.
3. Mark pure forwarding steps vs. abstractions holding real behavior.
4. Check consumers, lifecycles, side effects, and dependency boundaries.
5. Lock down behavior to preserve via characterization/contract tests.
6. Inline or merge one zero-value wrapper.
7. Re-run tests and compare call graph, dependency setup, and change surface.
8. Review names and APIs after simplification.
9. Track several comparable changes to verify whether effort/rework drops.
10. Stop once structure is clear enough; do not chase file or class counts.

### Preserve Necessary Seams

When simplifying, keep:
- Adapters shielding SDKs or databases.
- Authorization boundaries.
- Transaction boundaries.
- Domain policies owning invariants.
- API contracts shared by multiple consumers.
- Test seams needed to simulate external system failures.

Good simplification removes needless indirection while preserving protective system boundaries.

## 16. Balanced Refactoring Example

Suppose shipping policy only needs one threshold and a zone fee table. Instead of class-per-rule, use one function with named data:

~~~ts
type ShippingTariff = Readonly<{
  version: string;
  freeThresholdVnd: number;
  feeByZone: Readonly<Record<DeliveryZone, number>>;
}>;

const currentShippingTariff: ShippingTariff = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  feeByZone: {
    city: 25_000,
    remote: 45_000,
  },
};

type ShippingQuote = Readonly<{
  feeVnd: number;
  tariffVersion: string;
}>;

function quoteShipping(
  input: ShippingInput,
  tariff: ShippingTariff
): ShippingQuote {
  const feeVnd = input.subtotalVnd >= tariff.freeThresholdVnd
    ? 0
    : tariff.feeByZone[input.zone];

  return {
    feeVnd,
    tariffVersion: tariff.version,
  };
}
~~~

Here config is named, versioned data; the function owns the calculation decision. If tariffs later vary by merchant or date, callers can pass the tariff selected at the policy/application boundary. There is no need yet for Factories, Resolvers, and Strategies merely to select one fixed object.

### When Real Variation Emerges

If tariffs differ by merchant and effective date, the abstraction can evolve:

~~~ts
type MerchantId = string;

interface ShippingTariffRepository {
  findFor(
    merchantId: MerchantId,
    effectiveAt: Date
  ): Promise<ShippingTariff>;
}
~~~

The repository earns its place because selecting a tariff depends on data and time; that is a capability with a contract. quoteShipping remains pure and unaware of how data is loaded.

## 17. Tests Reveal Low-Value Abstractions

### Testing Pure Policies

~~~ts
import { expect, it } from "vitest";

it("applies free-shipping threshold and zone fees", () => {
  expect(quoteShipping({
    zone: "city",
    subtotalVnd: 600_000,
  }, currentShippingTariff)).toEqual({
    feeVnd: 0,
    tariffVersion: "shipping-v1",
  });

  expect(quoteShipping({
    zone: "remote",
    subtotalVnd: 599_999,
  }, currentShippingTariff)).toEqual({
    feeVnd: 45_000,
    tariffVersion: "shipping-v1",
  });
});
~~~

The test needs only inputs and outputs; no mocking resolvers, calculators, factories, and facades.

### Testing Integrations When Real Boundaries Exist

If tariffs load from a repository, test the repository adapter separately and test the use case combining repository and policy. Avoid mocking databases inside unit tests of fee calculations.

### Signs Tests Are Coupled Too Tightly to Implementation

- Testing every forwarding method merely to assert it invokes a collaborator.
- Mocking pure helpers that have no side effects.
- Renaming a class breaks many tests even though behavior did not change.
- Test fixtures construct an entire object graph to test one small calculation.
- Tests verify wiring without verifying the user-facing contract.

Do not delete a test simply because it is painful. Identify whether it protects behavior, an integration boundary, or a mutable implementation detail.

## 18. Exercise: Evaluating a NotificationPipeline

A team has two notification types: OTP and invoice emails. They build a framework:

~~~ts
interface PipelineStep<T> {
  execute(input: T): Promise<T>;
}

class NotificationPipeline<T> {
  constructor(
    private readonly steps: readonly PipelineStep<T>[]
  ) {}

  async execute(input: T): Promise<T> {
    let current = input;

    for (const step of this.steps) {
      current = await step.execute(current);
    }

    return current;
  }
}
~~~

They then add steps: Normalize, Enrich, Validate, Retry, Format, Audit, Dispatch, and Report. OTP only needs normalize, validate, and dispatch; invoice emails need format, audit, and dispatch. Some steps are no-ops depending on notification type. OTP and email retry policies differ.

### Questions

1. Is this framework hiding real variation or generalizing from a few similar steps?
2. Which steps are domain policies, and which are adapters/infrastructure?
3. Why shouldn't retry be a generic step when semantics and deadlines differ?
4. Can a shared pure helper be kept without creating a pipeline framework?
5. If Pipeline is removed, which tests must still protect behavior?
6. When is a workflow engine genuinely worth investing in?
7. Propose a smaller design with clear owners for OTP and invoice notifications.

### Analysis Hints

One direction is keeping two explicit use cases, sharing a normalize function if semantics genuinely match, and using two sender adapters behind suitable ports. Retries belong to each workflow's or job processor's lifecycle. If many notification types later emerge with stable step contracts and consumers truly configure pipelines, a framework can be designed from observed use cases.

You do not need to eliminate all reuse. Keep reuse at the right level: **share knowledge and behavior with matching semantics, not a framework merely because steps share names.**

## 19. Pitfalls When Simplifying

**Turning multiple classes into one God Class.** Shrinks file count while dumping unrelated reasons to change into one place. Evaluate ownership, not just size.

**Inlining an adapter protecting a vendor boundary.** Lets SDK types leak into the application and makes switching providers harder.

**Deleting an interface just because it has one implementation.** A single implementation can still be a necessary port for external systems or independent modules.

**Keeping abstractions because writing them was expensive.** Sunk cost is no reason to keep paying abstraction tax.

**Creating a new abstraction to fix an old one.** If every simplification spawns another manager/factory, stop and redraw the flow.

**Optimizing line or file counts.** The goal is understandability and modifiability, not vanity metrics.

**Removing intentional duplication.** Two policies sharing code syntax yet having different owners may need to evolve independently.

**Treating metrics as rigid rules.** Mock counts, fan-out, LCOM, or navigation hops are signals; context decides.

## 20. Checklist: Does the Abstraction Truly Aid Readability?

1. **Is the original problem evidenced?** Do tickets, bugs, change history, or reviews demonstrate real cost?
2. **Does the abstraction have a clear concept name?** Can readers tell what it owns?
3. **Does it hold distinct behavior or invariants?** Or does it merely forward calls?
4. **Are there genuinely independent consumers or implementations?** Or only a speculative future?
5. **Do variants share semantics and lifecycles?** Syntactic similarity is insufficient for merging.
6. **Are there multiple wrappers/interfaces/factories for one small decision?**
7. **How many files must readers open to locate a rule?** Are any navigation hops adding zero value?
8. **Do tests require excessive mocks?** Could pure contracts be tested directly?
9. **Does a small change force multiple abstractions to edit together?** Does co-change show they are not independent?
10. **Does the abstraction obscure side effects or execution order?**
11. **Could concrete functions/modules replace a generic framework?**
12. **Are external boundaries, authorization, transactions, and domain invariants preserved?**
13. **Is syntactic duplication distinguished from duplicated knowledge?**
14. **Do change surface and active effort improve in real tasks?**
15. **Do characterization/contract tests protect behavior after simplification?**
16. **Can benefits be explained using a concrete upcoming change?**
17. **If evidence is insufficient, can we defer the abstraction and observe?**
18. **Did we stop once structure became clear?** Without over-splitting or over-merging just to hit a number.

**Conclusion:** Abstraction is a tool to clarify responsibilities, protect contracts, and lower coupling; it is not an end in itself. When a small change traverses many wrappers, interfaces, and factories without independent variants or invariants, the structure may be imposing an abstraction tax. Verify with a real change task: navigation hops, test setup dependencies, change surface, review effort, and rework. Keep valuable adapters, policies, and boundaries; simplify pure forwarding; wait for evidence before generalizing. **Good design lets readers see decisions faster and makes the next change less effort, not merely making class diagrams look richer.**

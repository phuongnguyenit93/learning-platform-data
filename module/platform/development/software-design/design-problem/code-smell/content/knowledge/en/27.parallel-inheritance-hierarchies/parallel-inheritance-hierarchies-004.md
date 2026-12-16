# Moving Responsibility to the Right Object or Collapsing One Dimension of Inheritance

In a sales system, every time a **new discount type** is added, the development team has to create both a `DiscountRule` class and a matching `DiscountCalculator` class. `PercentageDiscount` goes with `PercentageDiscountCalculator`, and `FixedDiscount` goes with `FixedDiscountCalculator`. After several extensions, maintainers notice that every change in one hierarchy triggers a change in the other. The two class trees seem **forced to evolve side by side**.

That is a sign of **Parallel Inheritance Hierarchies**. This is not merely about having many classes or using `extends`; the issue is **one responsibility being split across two pair-linked hierarchies**, forcing any new variant to edit or add multiple types in different places.

This lesson belongs to the **Parallel Inheritance Hierarchies** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module scope covers recognizing code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to spot responsibility and maintenance risks, verifying with context, tests, and metrics before choosing a refactoring rather than editing mechanically.

Core focus of this lesson:

> **When two hierarchies always require matching classes, check which responsibility actually belongs to the object holding the data, and whether one dimension of inheritance can be dropped by moving behavior, using a small interface, or applying composition. Yet if the two dimensions are genuinely independent business variations, do not force them into one.**

We will diagnose based on **reasons to change**, walk through before–after TypeScript code, verify with **Vitest** against the caller's contract, compare `Move Method` against composition/strategy, and identify the risks of oversimplifying.

## 1. What Are Parallel Inheritance Hierarchies?

A typical manifestation:

~~~text
DiscountRule                  DiscountCalculator
├── PercentageDiscount       ├── PercentageDiscountCalculator
├── FixedDiscount            ├── FixedDiscountCalculator
└── TieredDiscount           └── TieredDiscountCalculator
           │                             │
           └── each kind must pair up ───┘
~~~

If every addition of `TieredDiscount` requires adding `TieredDiscountCalculator`, updating the registry, editing the factory, and writing another pairing branch, **the relationship between the two hierarchies** can be a source of change cost.

The key signal is not "having two abstract classes," but:

1. Nearly **one-to-one correspondence** between types in the two hierarchies.
2. A type in hierarchy A requires a matching type in hierarchy B to function.
3. Adding a variant causes **co-change**: editing multiple classes, factories, or switches.
4. Callers know too much about **pairing the exact types**.
5. Transformations belonging to one responsibility are scattered across two class trees.

### 1.1. Relationship to Other Code Smells

| Related code smell | How it appears in parallel hierarchies |
| --- | --- |
| **Shotgun Surgery** | Adding a discount kind forces updating rule, calculator, registry, factory, and callers |
| **Feature Envy** | A calculator dedicated to one rule repeatedly reads multiple fields inside that exact rule |
| **Duplicate Code** | Multiple calculators duplicate validation, rounding, property lookups, or total updates |
| **Long Method** | A factory contains a large `switch` pairing dozens of subclass pairs |
| **Large Class** | To avoid multiple class trees, the team dumps all branches into an oversized `DiscountManager` |
| **Inappropriate Intimacy** | Calculators must know `protected` fields or internal representations of rules |
| **Inappropriate Inheritance** | Subclasses are forced to carry unsupported methods to fit a shared hierarchy |
| **Speculative Generality** | Two class trees are built upfront when only one real variant exists |

Do not fix one smell by creating another. Deleting all subclasses and moving everything into a long `switch` may lower class count without **putting responsibilities in the right place**.

### 1.2. Distinguishing from Two Valid Independent Hierarchies

A system might have `Invoice` with `RetailInvoice` and `WholesaleInvoice`, alongside `StorageAdapter` with `SqlStorageAdapter` and `MemoryStorageAdapter`. If **every invoice type** can be persisted through **any storage adapter** under the same contract, and adding an invoice does not require creating a new storage adapter, these are **two independent dimensions**, not smelly parallel hierarchies.

Moreover, a plugin system whose class pairs are mandated by an **external contract** is not automatically a smell to erase right away. Measure **actual change cost and coupling**, rather than inferring from class diagrams alone.

## 2. Before Fixing: Separate Mandatory Parallelism from Coincidence

Build a pairing table to expose dependencies:

| Business kind | Data-holding class | Companion calculation/display class | Must they be added together? |
| --- | --- | --- | --- |
| Percentage discount | `PercentageDiscount` | `PercentageDiscountCalculator` | Yes |
| Fixed discount | `FixedDiscount` | `FixedDiscountCalculator` | Yes |
| Planned tiered discount | `TieredDiscount` | `TieredDiscountCalculator` | Yes, under the old design |
| Add a database adapter | Rule unchanged | `SqlDiscountRepository` | No, belongs to storage axis |

The key question is **why the two types must travel in pairs**.

### 2.1. Facts to Gather

- **Rule owner:** who approves calculation, rounding, monetary caps, and applicability conditions?
- **Data source:** do methods on B mainly read data from a specific class on A?
- **Variant independence:** can one calculator serve multiple rules, or can one rule validly be processed by multiple calculators?
- **PR history:** does adding a subtype usually force creating a subtype in the other tree?
- **Pairing site:** do callers, factories, or registries use `instanceof`, string keys, or casts to concrete types?
- **External contracts:** do ORMs, serializers, plugins, SDKs, or public APIs rely on class identity or module paths?
- **Tests:** can a rule's behavior be verified independently of the factory?
- **Performance:** if inheritance is replaced by delegation/composition, is the hot-path cost significant?

A file named `FooProcessor` sitting next to `Foo` is not enough to prove you should `Move Method`. The processor may **coordinate I/O**, apply an **independently versioned policy**, or act as an **adapter** to an external system.

### 2.2. Testing Two Directions of Change

Ask two questions about the same design:

**Adding a rule kind:** which files must be added? If you have to create a hollow calculator and update a registry, the two class trees are likely forced to change together.

**Changing a policy's calculation algorithm without changing rule kind:** where must edits happen? If the pricing rule belongs to the rule itself, putting it in a separate calculator adds an extra place to hunt. Conversely, if the algorithm depends on an **external pricing system**, keeping it in a separate policy can be right.

This is how you separate **one split responsibility** from **two valid responsibilities that must collaborate**.

## 3. Running Example: Two Hierarchies for the Same Discount Calculation

Suppose a sales app calculates **one discount type for a price quote**. In this lesson, the illustrative policy is clearly defined:

- Currency unit is **cents** of a fixed currency; exchange rates are out of scope.
- `subtotalCents` is an integer between **0 and 1,000,000,000**.
- Percentage discounts take **basis points** from 0 to 10,000, where 10,000 equals 100%.
- Percentage discount amounts are **rounded down to the nearest cent**.
- Fixed discounts never exceed subtotal, so payable amounts are non-negative.
- Rule codes must be non-empty strings.
- There is no I/O, side effect, or stacking of multiple promotions in the example.

The subtotal cap here keeps `subtotalCents × basisPoints` within JavaScript's **safe integer range**: at most \(10^9 \times 10^4 = 10^{13}\). For larger sums, multiple currencies, or complex accounting, consider `bigint`, exact decimals, or an appropriate `Money` value object instead of relying on arbitrary `number`s.

### 3.1. Before: Rule Hierarchy Holding Data

~~~ts
// discount-before.ts
export type PriceQuote = Readonly<{
  ruleCode: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

const MAX_CENTS = 1_000_000_000;

function assertCents(value: number, label: string): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > MAX_CENTS
  ) {
    throw new Error("Invalid " + label);
  }
}

export abstract class DiscountRule {
  protected constructor(readonly code: string) {
    if (!code.trim()) throw new Error("Rule code required");
  }
}

export class PercentageDiscount extends DiscountRule {
  constructor(
    code: string,
    readonly basisPoints: number
  ) {
    super(code);
    if (
      !Number.isSafeInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new Error("Invalid basis points");
    }
  }
}

export class FixedDiscount extends DiscountRule {
  constructor(
    code: string,
    readonly amountCents: number
  ) {
    super(code);
    assertCents(amountCents, "fixed discount");
  }
}

export interface DiscountCalculator {
  supports(rule: DiscountRule): boolean;
  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number;
}
~~~

Here, `PercentageDiscount` and `FixedDiscount` only hold data; their corresponding calculations live in a **second hierarchy**.

### 3.2. Before: Calculator Hierarchy Depending on Rule Subtypes

~~~ts
// discount-calculators-before.ts
import {
  type DiscountCalculator,
  type DiscountRule,
  PercentageDiscount,
  FixedDiscount,
} from "./discount-before";

export class PercentageDiscountCalculator
  implements DiscountCalculator {
  supports(rule: DiscountRule): boolean {
    return rule instanceof PercentageDiscount;
  }

  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number {
    if (!(rule instanceof PercentageDiscount)) {
      throw new Error("Wrong calculator for rule");
    }
    return Math.floor(
      subtotalCents * rule.basisPoints / 10_000
    );
  }
}

export class FixedDiscountCalculator
  implements DiscountCalculator {
  supports(rule: DiscountRule): boolean {
    return rule instanceof FixedDiscount;
  }

  discountFor(
    rule: DiscountRule,
    subtotalCents: number
  ): number {
    if (!(rule instanceof FixedDiscount)) {
      throw new Error("Wrong calculator for rule");
    }
    return Math.min(subtotalCents, rule.amountCents);
  }
}
~~~

Each calculator knows exactly **one subtype** and reads that subtype's specific field. Callers cannot pick calculators arbitrarily: passing `FixedDiscount` into `PercentageDiscountCalculator` throws an error, even though both implement `DiscountCalculator`.

### 3.3. Before: Another Place Selecting the Right Pair

~~~ts
// checkout-before.ts
import {
  type DiscountRule,
  type DiscountCalculator,
  type PriceQuote,
} from "./discount-before";
import {
  PercentageDiscountCalculator,
  FixedDiscountCalculator,
} from "./discount-calculators-before";

const MAX_CENTS = 1_000_000_000;

export const defaultCalculators: readonly DiscountCalculator[] = [
  new PercentageDiscountCalculator(),
  new FixedDiscountCalculator(),
];

export function quoteBefore(
  subtotalCents: number,
  rule: DiscountRule,
  calculators: readonly DiscountCalculator[] = defaultCalculators
): PriceQuote {
  if (
    !Number.isSafeInteger(subtotalCents) ||
    subtotalCents < 0 ||
    subtotalCents > MAX_CENTS
  ) {
    throw new Error("Invalid subtotal");
  }

  const matches = calculators.filter((c) => c.supports(rule));
  if (matches.length !== 1) {
    throw new Error("Expected one calculator for rule");
  }

  const discountCents =
    matches[0].discountFor(rule, subtotalCents);
  if (
    !Number.isSafeInteger(discountCents) ||
    discountCents < 0 ||
    discountCents > subtotalCents
  ) {
    throw new Error("Invalid discount result");
  }

  return {
    ruleCode: rule.code,
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents,
  };
}
~~~

For two discount types, the system already has:

1. Representation classes `PercentageDiscount` / `FixedDiscount`;
2. Calculation classes `PercentageDiscountCalculator` / `FixedDiscountCalculator`;
3. A registration list of calculators;
4. Logic finding exactly one calculator per rule;
5. Rejection logic when mismatched or missing registration.

Adding `TieredDiscount` will force adding `TieredDiscountCalculator` and updating the registry, even though both share the responsibility of **determining the discount cents for a specific rule**. This is a grounded scenario for considering **moving behavior onto the rule**.

### 3.4. Dependency Diagram Before

~~~mermaid
flowchart LR
    Q["Checkout.quoteBefore"] --> R["DiscountRule"]
    Q --> F["Registry / select calculator"]
    R --> P["PercentageDiscount"]
    R --> D["FixedDiscount"]
    F --> PC["PercentageDiscountCalculator"]
    F --> FC["FixedDiscountCalculator"]
    PC -. "knows type and fields" .-> P
    FC -. "knows type and fields" .-> D
~~~

The dashed lines represent **subtype knowledge**, not merely runtime calls. That is the coupling to evaluate.

## 4. Diagnosing Responsibility: Should We Use Move Method?

One direction is **Move Method**: each rule computes its own discount amount. Yet before doing so, verify whether the calculation is genuinely **intrinsic behavior of the rule** or an independent policy.

### 4.1. Signs It Fits Moving Behavior to the Rule Object

- The calculation only uses immutable state on the rule itself and the passed-in subtotal.
- The formula is part of defining the **discount kind**: percentage, fixed, tiered.
- Changing the discount kind usually means changing that kind's characteristic formula.
- No repository, SDK, network call, or global variable reads are needed inside the calculation.
- All call sites share the same semantics for `discountFor(subtotalCents)`.
- Adding a new kind can be done with **one class fulfilling the right contract** without editing a classification registry.

### 4.2. Signs Not to Move All Behavior into the Rule

| Situation | Why keeping a separate policy/service may be better? |
| --- | --- |
| Discount value depends on an external partner contract | Rules should not import SDKs or perform I/O |
| Fee calculation changes by policy version outside the rule | May need policy snapshots or strategies with separate lifecycles |
| One rule has **multiple pricing algorithms** by market | Rules should not contain branches for every market |
| Calculation must read stock, purchase history, or tenant rights | An application service can prepare trusted inputs for a domain policy |
| Rule is merely a storage/serialization DTO | Keep the DTO passive and put behavior in another domain/value object |
| Calculators apply independently to **every rule** | They are a separate axis of variation, not 1:1 parallel calculators |

An easily confused example: `ReceiptHtmlRenderer` reads many fields from `Invoice`, yet the renderer owns presentation and locale; you should not necessarily move HTML/CSS into `Invoice` just to avoid a corresponding renderer. Observe **reasons to change and architectural boundaries**, rather than applying Move Method by class name.

### 4.3. Small-Change Test

Suppose we add **tiered discounts** without changing checkout or currency formatting. If the new architecture lets us:

1. Add `TieredDiscount` with its calculation and validation;
2. Register the rule data at the boundary if JSON inputs need to recognize the kind;
3. Run the same suite of contract tests;

then pricing logic **no longer forces adding a parallel calculator tree**. Note that deserializing the new subtype from JSON may still require boundary updates. Never promise "adding a subtype touches zero other files" when serializers, API schemas, or UIs must recognize the new kind.

## 5. After: Moving Intrinsic Calculation onto Each Rule

A refactoring direction suited to the example is having `DiscountPolicy` express **the behavior of computing discount cents**, while checkout only coordinates input data and checks postconditions.

### 5.1. TypeScript Code for Rules After Moving Responsibility

~~~ts
// discount-after.ts
export type PriceQuote = Readonly<{
  ruleCode: string;
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
}>;

const MAX_CENTS = 1_000_000_000;

function assertCents(value: number, label: string): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > MAX_CENTS
  ) {
    throw new Error("Invalid " + label);
  }
}

export interface DiscountPolicy {
  readonly code: string;
  discountFor(subtotalCents: number): number;
}

export class PercentageDiscountPolicy implements DiscountPolicy {
  constructor(
    readonly code: string,
    readonly basisPoints: number
  ) {
    if (!code.trim()) throw new Error("Rule code required");
    if (
      !Number.isSafeInteger(basisPoints) ||
      basisPoints < 0 ||
      basisPoints > 10_000
    ) {
      throw new Error("Invalid basis points");
    }
  }

  discountFor(subtotalCents: number): number {
    // Caller quoteAfter verifies subtotal is valid.
    return Math.floor(
      subtotalCents * this.basisPoints / 10_000
    );
  }
}

export class FixedDiscountPolicy implements DiscountPolicy {
  constructor(
    readonly code: string,
    readonly amountCents: number
  ) {
    if (!code.trim()) throw new Error("Rule code required");
    assertCents(amountCents, "fixed discount");
  }

  discountFor(subtotalCents: number): number {
    return Math.min(subtotalCents, this.amountCents);
  }
}

export function quoteAfter(
  subtotalCents: number,
  policy: DiscountPolicy
): PriceQuote {
  assertCents(subtotalCents, "subtotal");

  const discountCents = policy.discountFor(subtotalCents);
  if (
    !Number.isSafeInteger(discountCents) ||
    discountCents < 0 ||
    discountCents > subtotalCents
  ) {
    throw new Error("Invalid discount result");
  }

  return {
    ruleCode: policy.code,
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents,
  };
}
~~~

What changed:

- `PercentageDiscountPolicy` owns **basis points and the percentage formula**.
- `FixedDiscountPolicy` owns the **fixed amount and subtotal capping**.
- `quoteAfter` needs no `instanceof`, `supports`, or parallel calculator list.
- A new rule only needs to implement the **small contract** `DiscountPolicy`; typical pricing callers need not know subtypes.
- The shared postcondition `0 ≤ discount ≤ subtotal` is still enforced at checkout.

**Intentional responsibility choice:** each policy knows how to calculate its own discount; checkout knows the payable amount and guards total limits. If the formula begins depending on I/O or external customer data, revisit the boundary instead of endlessly growing parameters on `discountFor`.

### 5.2. Why Is a Small Interface Better Than a Shared Abstract Class?

In the refactored example, `DiscountPolicy` is the **caller's** contract: compute discount cents from subtotal and expose a rule code. There is no need to force policies to inherit a parent class solely to share a constructor or property.

Nor is there a rule that "interfaces are always better than abstract classes." When there is a shared invariant and valuable shared implementation, an abstract class can fit. The issue in the example was not inheritance itself, but **two hierarchies having to pair up** to complete a single responsibility.

### 5.3. Diagram After Collapsing One Dimension of Hierarchy

~~~mermaid
flowchart TD
    Q["Checkout.quoteAfter"] --> I["DiscountPolicy"]
    I --> P["PercentageDiscountPolicy"]
    I --> F["FixedDiscountPolicy"]
    P --> A["Computes percentage discount from basis points"]
    F --> B["Caps fixed discount by subtotal"]
~~~

There is no longer a `DiscountCalculator` tree shadowing each policy. Callers work with a meaningful **discount-calculation capability** without having to pick "who calculates for whom."

### 5.4. Considerations Outside the Example

In a real product, a rule may have validity by tenant, campaign, timestamp, usage limits, or customer segment. Do not bring such state into singleton policies as per-request mutable fields. You can build a validated **input snapshot**, a small `DiscountContext`, or versioned policies. Do not erase one hierarchy dimension only to introduce **global state** or an overly broad `GenericContext`.

## 6. Verifying Behavior Before and After: Beyond Looking at Class Diagrams

A refactoring succeeds only if it **preserves committed results** across cases where it claims to preserve behavior. For the illustrative policy, key test cases include:

| Case | Subtotal | Rule | Discount | Payable |
| --- | ---: | --- | ---: | ---: |
| 15% on 10,000 cents | 10,000 | 1,500 basis points | 1,500 | 8,500 |
| Round-down rule | 10,001 | 1,500 basis points | 1,500 | 8,501 |
| Fixed discount below subtotal | 10,000 | 2,000 cents | 2,000 | 8,000 |
| Fixed discount exceeding subtotal | 5,000 | 9,000 cents | 5,000 | 0 |
| Zero subtotal | 0 | 15% off | 0 | 0 |
| Full 100% discount | 4,999 | 10,000 basis points | 4,999 | 0 |

These are **independent expectations from the policy**, not results copied from either implementation.

### 6.1. Vitest: Verifying Outputs and Equivalence of Both Approaches

~~~ts
// discounts.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type DiscountRule,
  PercentageDiscount,
  FixedDiscount,
} from "./discount-before";
import { quoteBefore } from "./checkout-before";
import {
  type DiscountPolicy,
  PercentageDiscountPolicy,
  FixedDiscountPolicy,
  quoteAfter,
} from "./discount-after";

type Case = Readonly<{
  title: string;
  subtotalCents: number;
  before: DiscountRule;
  after: DiscountPolicy;
  discountCents: number;
  payableCents: number;
}>;

const cases: readonly Case[] = [
  {
    title: "15% on 10,000 cents",
    subtotalCents: 10_000,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 1_500,
    payableCents: 8_500,
  },
  {
    title: "15% on 10,001 cents rounds down",
    subtotalCents: 10_001,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 1_500,
    payableCents: 8_501,
  },
  {
    title: "fixed discount within limit",
    subtotalCents: 10_000,
    before: new FixedDiscount("f2k", 2_000),
    after: new FixedDiscountPolicy("f2k", 2_000),
    discountCents: 2_000,
    payableCents: 8_000,
  },
  {
    title: "fixed discount exceeding subtotal",
    subtotalCents: 5_000,
    before: new FixedDiscount("f9k", 9_000),
    after: new FixedDiscountPolicy("f9k", 9_000),
    discountCents: 5_000,
    payableCents: 0,
  },
  {
    title: "zero subtotal",
    subtotalCents: 0,
    before: new PercentageDiscount("p15", 1_500),
    after: new PercentageDiscountPolicy("p15", 1_500),
    discountCents: 0,
    payableCents: 0,
  },
  {
    title: "full 100% discount",
    subtotalCents: 4_999,
    before: new PercentageDiscount("p100", 10_000),
    after: new PercentageDiscountPolicy("p100", 10_000),
    discountCents: 4_999,
    payableCents: 0,
  },
];

describe("changing hierarchy preserves pricing policy", () => {
  for (const sample of cases) {
    it(sample.title, () => {
      const expected = {
        ruleCode: sample.after.code,
        subtotalCents: sample.subtotalCents,
        discountCents: sample.discountCents,
        payableCents: sample.payableCents,
      };

      expect(
        quoteBefore(sample.subtotalCents, sample.before)
      ).toEqual(expected);

      expect(
        quoteAfter(sample.subtotalCents, sample.after)
      ).toEqual(expected);
    });
  }

  it("guards against invalid subtotal", () => {
    const policy = new FixedDiscountPolicy("f1", 100);
    expect(() => quoteAfter(-1, policy))
      .toThrow("Invalid subtotal");
    expect(() => quoteAfter(Number.NaN, policy))
      .toThrow("Invalid subtotal");
    expect(() => quoteAfter(1_000_000_001, policy))
      .toThrow("Invalid subtotal");
  });
});
~~~

This is an **illustrative test pattern**, not a report of tests executed in a production environment. When integrating, use the actual TypeScript/Vitest versions and verify the module's real contracts.

Before–after comparisons help preserve behavior, yet **if the old version had a bug, both returning the same wrong value can still pass**. Therefore, tests also check numbers confirmed against the rules rather than only comparing two programs to each other.

### 6.2. Testing Adding a Subtype Without Editing Checkout

~~~ts
// extensibility.test.ts
import { expect, it } from "vitest";
import {
  type DiscountPolicy,
  quoteAfter,
} from "./discount-after";

// New rule: 20% off capped at 1,200 cents.
class CappedPercentageDiscount implements DiscountPolicy {
  readonly code = "capped20";

  discountFor(subtotalCents: number): number {
    const percentage = Math.floor(
      subtotalCents * 2_000 / 10_000
    );
    return Math.min(percentage, 1_200);
  }
}

it("checkout does not need to know the new subtype", () => {
  const result = quoteAfter(
    20_000,
    new CappedPercentageDiscount()
  );

  expect(result).toEqual({
    ruleCode: "capped20",
    subtotalCents: 20_000,
    discountCents: 1_200,
    payableCents: 18_800,
  });
});
~~~

The test shows the **general pricing path** needs no edits when adding a rule with the same contract. Still, in a real system, **deserializing** `"capped20"` from an API, persisting the new kind, defining UI, or configuring campaigns may still require edits at related boundaries. Claim only that **co-change across the two calculation trees was reduced**, without promising zero system edits anywhere.

### 6.3. Shared Contract Tests for All Policies

Every new rule must preserve shared postconditions:

~~~ts
// discount-invariants.test.ts
import { describe, expect, it } from "vitest";
import {
  type DiscountPolicy,
  PercentageDiscountPolicy,
  FixedDiscountPolicy,
  quoteAfter,
} from "./discount-after";

const policies: readonly DiscountPolicy[] = [
  new PercentageDiscountPolicy("p15", 1_500),
  new PercentageDiscountPolicy("p100", 10_000),
  new FixedDiscountPolicy("f300", 300),
];

describe("every DiscountPolicy preserves shared invariants", () => {
  for (const policy of policies) {
    it(policy.code, () => {
      for (const subtotalCents of [
        0, 1, 299, 300, 10_000, 1_000_000_000,
      ]) {
        const result = quoteAfter(subtotalCents, policy);
        expect(result.discountCents)
          .toBeGreaterThanOrEqual(0);
        expect(result.discountCents)
          .toBeLessThanOrEqual(subtotalCents);
        expect(result.payableCents).toBe(
          subtotalCents - result.discountCents
        );
      }
    });
  }
});
~~~

Shared tests alone do not prove **each rule's individual formula is right**; dedicated tests for rates, caps, rounding, and validity of each type are still required. If `discountFor` had side effects, call counts, order, and mutated data would also need verification; in this example, the calculation is assumed pure.

## 7. Verifying LSP: Collapsing Hierarchies Must Not Weaken Contracts

When moving methods from calculator to policy, preserve **substitutability as expected by callers**, not just the `discountFor(subtotalCents)` signature.

| What consumers expect | Refactored version must preserve | Example violation |
| --- | --- | --- |
| Valid subtotals are handled | Every policy accepts the published subtotal domain | A policy silently rejects orders under 10,000 cents |
| Discount does not exceed subtotal | `0 ≤ discount ≤ subtotal` | Rule returns negative or exceeds total |
| Same input and policy snapshot yield stable results | No reliance on unclear mutable state | Policy reads `globalCurrentCampaign` mutated by another request |
| Formula has no I/O in the example | Does not place orders or emit events | `discountFor()` unexpectedly calls payment gateway |
| Consistent rounding | Percentage discounts round down to cents | New rule silently rounds half-up |
| Clear validation errors | Invalid input does not silently return 0 | Unit-conversion error gets swallowed |

If after `Move Method` a policy begins reading **the system clock, mutable price tables, another tenant's data, or global caches**, dropping the calculator tree may shorten code while **introducing new state-ownership and timing bugs**.

### 7.1. Do Not Mix Rule Configuration with Runtime Context

A `PercentageDiscountPolicy` can hold **basis points and policy version** as immutable state. Yet `currentCustomerId` or `requestTenant` is per-call data: never set it via setters on a shared instance.

If a policy needs customer tier or application date, you can:

- Accept a small, validated, meaningful `PricingContext`;
- Or pick a matching **policy snapshot** at the application boundary and call a pure function;
- Or keep policy selection in a dedicated service.

There is no need to replace everything with `DiscountRule.calculate(order, customer, inventory, database, flags, config)` and claim all smells are solved.

### 7.2. What Does an "Unsupported" Rule Mean?

If a rule only applies during a VIP campaign, that is usually the **rule's applicability condition**, not a reason to make `discountFor` arbitrarily throw. You can separate:

1. **Eligibility:** does the order qualify for the rule?
2. **Calculation:** if eligible, how much is the discount?

If all policies have eligibility, you can define a contract returning a `not_applicable` status or check beforehand. Do not force every rule to return `0` to mean "not eligible" if `0` is also a valid discount level.

## 8. When Not to Move Behavior into Entities: Collapse **Another** Hierarchy Dimension

The discount example fits `Move Method` because the formula belongs to the rule itself. Yet there are cases of **two parallel class trees** where the method currently sits in the right outer layer.

### 8.1. Example: Document Types and Renderers

Suppose:

~~~text
Document                       HtmlRenderer
├── SalesDocument              ├── SalesDocumentHtmlRenderer
└── RefundDocument             └── RefundDocumentHtmlRenderer
~~~

Whenever a document type is added, the team must add a matching renderer. You might suspect Parallel Inheritance Hierarchies, yet you should not rush to place `renderHtml()` on `SalesDocument` and `RefundDocument`: **HTML, escaping, locale, and CSS** belong to presentation, not necessarily domain entities.

Another direction is defining a meaningful **presentation data projection** and using **one shared renderer** when both kinds share the same layout:

~~~ts
// document-summary.ts
type DocumentSummary = Readonly<{
  documentId: string;
  title: string;
  signedAmountCents: number;
  kind: "sale" | "refund";
}>;

interface DocumentSummarySource {
  summary(): DocumentSummary;
}

function renderSummaryText(
  summary: DocumentSummary
): string {
  const label = summary.kind === "refund"
    ? "Refund"
    : "Sale";
  return (
    label + " " + summary.documentId +
    ": " + summary.signedAmountCents + " cents"
  );
}
~~~

This snippet **illustrates only the summary contract**, not a production HTML renderer. Real HTML needs content escaping, injection protection, and proper locale handling. The idea is:

- Domain holds **amounts, document kinds, and transaction invariants**.
- An adapter/summary source translates data to the presentation contract, without necessarily living directly on the entity.
- Presentation **owns rendering**, instead of creating one renderer subclass per document when only data facts differ.

If `RefundDocument` has a completely different layout, separate legal rules, or another version, **one renderer for all** can produce a giant `switch`. Keeping dedicated strategies/renderers can then be right; judge by **semantics and independence of reasons to change**.

### 8.2. Pass Data or Move Method?

| Question | Move method onto the object | Keep method in service, pass proper data |
| --- | --- | --- |
| Does the formula protect the subtype's intrinsic invariant? | Often justified | Can also use a domain policy when needed |
| Does code depend on UI, HTML, frameworks, or network? | Usually avoid | Keep presenter/adapter in the right layer |
| Can data be expressed as a meaningful snapshot? | Possible | Very suitable to avoid digging deep into entities |
| Does each subtype have a truly distinct algorithm? | Can use polymorphism | Can use dedicated strategy/capability |
| Does a format change force domain edits? | Sign of wrong coupling | Presentation can change independently |

Do not measure solely by class count reduced. Determine whether after the change **one business reason** still triggers edits in many places.

## 9. When Two Dimensions Are Truly Independent: Use Composition Instead of Paired Classes

Another shape is combining **report format** and **storage destination**:

~~~text
Before (pairing every combination can cause explosion):
  CsvToLocalExporter     CsvToCloudExporter
  PdfToLocalExporter     PdfToCloudExporter
  ...
~~~

Here **format** and **storage destination** are two independent reasons to change: adding a new format should not force creating an exporter for every destination. You can keep two separate abstractions and use **composition** instead of building a combined class per pair.

### 9.1. TypeScript Contract Along Two Capabilities

~~~ts
// report-export.ts
export type ReportRow = Readonly<{
  sku: string;
  quantity: number;
}>;

export type RenderedReport = Readonly<{
  bytes: Uint8Array;
  contentType: "text/csv" | "application/pdf";
  extension: "csv" | "pdf";
}>;

export interface ReportRenderer {
  render(rows: readonly ReportRow[]): RenderedReport;
}

export interface ReportSink {
  store(
    key: string,
    report: RenderedReport
  ): Promise<void>;
}

export async function exportReport(
  rows: readonly ReportRow[],
  key: string,
  renderer: ReportRenderer,
  sink: ReportSink
): Promise<void> {
  const report = renderer.render(rows);
  await sink.store(key, report);
}
~~~

`CsvRenderer` and `PdfRenderer` implement `ReportRenderer`; `LocalSink` and `CloudSink` implement `ReportSink`. Every combination **allowed by contract** needs no dedicated `CsvToLocalExporter` class.

### 9.2. Composition Diagram

~~~mermaid
flowchart LR
    U["Export use case"] --> R["ReportRenderer"]
    U --> S["ReportSink"]
    R --> CSV["CsvRenderer"]
    R --> PDF["PdfRenderer"]
    S --> LOCAL["LocalSink"]
    S --> CLOUD["CloudSink"]
~~~

Here **neither dimension of variation should be deleted** because they are genuinely independent; what should be removed are the **per-combination classes** and adding combinations everywhere. This differs from the discount example, where the initial two class trees split **the same single responsibility**.

### 9.3. Limits of Composition

Composition does not mean every renderer works with every sink **under all conditions**:

- A sink may have size limits or accept only specific MIME types.
- PDF/CSV formats may need different configs, fonts, and security settings.
- `Uint8Array` is mutable at runtime; `Readonly<RenderedReport>` does not make its inner bytes immutable.
- `store` performs I/O and needs defined error handling, retries, idempotency, and per-destination permissions.
- If a sink rejects a format, express **capabilities** or boundary validation rather than returning fake success.

If a combination is invalid, handle it **explicitly and at the right boundary**. Do not hide constraints inside `if (renderer instanceof PdfRenderer)` scattered across the application.

## 10. Choosing an Approach: Move Method, One Shared Renderer, or Composition?

| Current structure | Source of parallelism | Direction to consider first |
| --- | --- | --- |
| Rule subtype + calculator subtype, one-to-one | Each rule's intrinsic calculation moved to another tree | **Move Method**, keeping a small rule contract |
| Domain subtype + presenter subtype differing only in data | Same layout, each presenter pulls fields and formats alike | **Projection/parameter object**, one shared presenter if semantics match |
| Domain subtype + presenter subtype with genuinely independent layouts | Presentation differences have separate reasons to change | **Dedicated strategy/renderer**, do not force rendering onto entity |
| Format subtype × storage subtype | Two independent dimensions paired into per-combination classes | **Composition** via `Renderer` and `Sink` |
| Subtype + repository subtype with matching names | Persistence may be needlessly tied to each kind | Examine **generic repository/mapper by contract** and real schema |
| Subtype + dedicated adapter required by external SDK | Integration boundary has distinct mapping rules | May keep thin yet valuable **adapter** |
| Large base class, many subclasses throwing `NotSupported` | Parent contract bundles unrelated capabilities | **Interface Segregation**, avoid Inappropriate Inheritance |

### 10.1. Two Trees Having the Same Element Count Does Not Mean Smelly Parallel Trees

If a team has three product types and three delivery strategies, a count of "3 and 3" may simply be a statistical coincidence. Only diagnose Parallel Inheritance Hierarchies when there is **coupled evolution and pairing**: adding a kind in one tree forces adding a matching kind in the other, and changes arise for the same reason.

### 10.2. Do Not Replace Class Trees with One Giant Factory

~~~ts
// Anti-pattern: cramming every rule's formula into one place.
function discountWithTypeSwitch(
  rule: { kind: string; value: number },
  subtotalCents: number
): number {
  if (rule.kind === "percentage") {
    return Math.floor(
      subtotalCents * rule.value / 10_000
    );
  }
  if (rule.kind === "fixed") {
    return Math.min(subtotalCents, rule.value);
  }
  throw new Error("Unknown discount type");
}
~~~

A small switch at the **boundary converting JSON into domain policies** can make sense. Yet when all business logic sits in a growing switch repeated across callers, you have merely **relocated parallel hierarchies** into Repeated Conditionals/Long Method.

With a small, stable variant set and few extension points, a **discriminated union + exhaustive switch** is sometimes simpler than a full class hierarchy. Evaluate actual scale and reasons to change before choosing polymorphism or unions.

## 11. Migration: Collapsing Hierarchies Without Breaking Public APIs

`quoteBefore` takes `subtotalCents`, `rule`, and optional `calculators`. `quoteAfter` takes only `subtotalCents` and `policy`. **The two signatures differ**; if `quoteBefore` is a public API, replacing it directly is not a contract-preserving refactoring.

### 11.1. Classifying Consumers

| Consumer | What does it depend on? | Migration direction |
| --- | --- | --- |
| Internal checkout | `PriceQuote` result | Switch to `DiscountPolicy`, test results |
| Campaign processing jobs | Legacy `PercentageDiscount` / `FixedDiscount` objects | Adapter or hydrate versioned new policy |
| Custom calculator plugins | `DiscountCalculator` and public registry | **Must not be ignored**; needs compatibility contract or dedicated migration |
| JSON APIs | Type codes, fields, and rule schemas | Decoder/serializer supporting new kinds by version |
| Reports/auditing | Rule code, locked-in results | Preserve locked-in price snapshots; do not arbitrarily recompute history |

If the system lets plugins supply **custom calculators for the same rule kind**, the two dimensions may genuinely represent **two independently varying policies**. Dropping the `calculators` parameter would remove an extension point; verify first rather than claiming Move Method always preserves behavior.

### 11.2. Controlled Step-by-Step Migration

1. Confirm which rule types and calculations **genuinely pair one-to-one**.
2. Write **characterization tests** for results, errors, rounding, ordering, snapshots, and locked-in prices.
3. Add `DiscountPolicy` and new implementations without deleting old classes yet.
4. Migrate internal callers **that have no custom calculators** to the new contract.
5. For public callers/plugins, maintain a **compatibility entry point** or provide adapters with a deprecation plan.
6. Migrate serialization/DI/registries at boundaries with independent tests.
7. Remove the legacy calculator hierarchy only after confirming **no valid uses remain**, following versioning rules.

Do not ship a compatibility adapter like:

~~~ts
// Wrong if old calculators could be a customizable extension point:
function brokenCompatibility(
  subtotalCents: number,
  oldRule: unknown,
  oldCalculators: readonly unknown[]
): number {
  void oldCalculators; // silently ignores customization callers relied on!
  // Picking a new rule and returning fees can change behavior.
  return subtotalCents;
}
~~~

A compatibility layer only has value when it **genuinely preserves the legacy contract**. If custom plugins cannot yet be migrated, keep the old calculation path for that consumer group or announce a planned breaking change. Never silently ignore parameters that used to affect results.

### 11.3. Distinguishing Refactoring from Policy Changes

If percentage discounts previously used `Math.floor` and after refactoring switch to `Math.round`, **amounts change** for non-divisible subtotals. That is a business change, not merely moving a method. Likewise, changing stacking order across multiple discounts, campaign scopes, currencies, or tier-lookup timing must be separated and reviewed explicitly.

## 12. Pitfalls When "Collapsing One Dimension of Inheritance"

### 12.1. Pushing Too Many Responsibilities into Domain Objects

Adding `calculateDiscount`, `renderHtml`, `sendEmail`, `saveToDatabase`, and `generatePdf` onto a rule just to delete external classes will create a **Large Class** and wrong-layer coupling. Move only behavior matching the object's **invariants and reasons to change**.

### 12.2. Merging Two Independent Policies Just Because Data Matches

Two discounts might both be 10% today while being owned and changed independently by two teams. Using a shared constant or base class solely to avoid a duplicate multiplication can create **false coupling**. Share true mathematical helpers if needed; keep policies/config with their owners.

### 12.3. Turning Subtypes into a `GenericRule` with Many Flags

~~~ts
type GenericRule = {
  isPercentage: boolean;
  isFixed: boolean;
  rate?: number;
  amount?: number;
  cap?: number;
};
~~~

This type permits many invalid states: both percentage and fixed, missing both rate and amount, cap undefined as to when it applies. If choosing data over classes, use a **discriminated union** and meaningful validation rather than a "bag of flags" that is hard to verify.

### 12.4. Moving the Method Yet Keeping the Old Subtype Registry

If `PercentageDiscountPolicy` already calculates the discount, yet checkout still has `if (rule instanceof PercentageDiscountPolicy)` to call a similarly named service, coupling to subtype pairs has not been removed. Inspect **consumer call paths**, not just redrawn class diagrams.

### 12.5. Ignoring Serialization Compatibility and Identity

ORM discriminators, JSON `kind`, event schemas, cache keys, or plugin registries may rely on class names and instantiation. TypeScript compiling cleanly does not guarantee old stored data rehydrates properly. For historical data, check versioned migrations and decide whether to **recompute** or use **locked-in amounts**.

### 12.6. Dropping Security/Transaction Boundaries When Merging Classes

A calculator service might inadvertently be the only place enforcing access control, auditing, or transactions. If you move the method onto the rule and delete the service, ensure **those policies move to the right boundary** or remain owned properly. Do not move authorization into the UI just because the UI also calculates/displays discounts.

### 12.7. Adding Pointless Delegation Instead of Reducing Hierarchies

If each `PercentageDiscountCalculator` merely calls `PercentageDiscount.discountFor` while callers still must pick the matching calculator, both hierarchies remain—only with a new **Middle Man**. A temporary compatibility adapter can make sense, provided it has an end plan and clear consumers.

### 12.8. Reducing Classes While Introducing Unmeasured Runtime Overhead

Composition sometimes adds allocations or dynamic dispatch, while `Map`/registries have lookup cost. For most use cases this cost is small compared to I/O, yet **you should not claim zero overhead**. On hot paths running millions of calculations, benchmark on representative data and inspect GC, latency, and memory.

## 13. Decision Workflow from Symptoms to Technique

~~~mermaid
flowchart TD
    A["Two hierarchies with paired classes"] --> B["Map pairings, consumers, and co-change"]
    B --> C{"Are the two dimensions one responsibility or independent?"}
    C -- "One split responsibility" --> D["Identify the behavior owner"]
    D --> E{"Pure behavior belonging to subtype invariants?"}
    E -- "Yes" --> F["Move Method onto rule/value object"]
    E -- "No" --> G["Keep policy/adapter at boundary; pass appropriate data"]
    C -- "Two independent dimensions" --> H["Composition/Strategy, drop per-combination classes"]
    F --> I["Write contract tests and edge cases"]
    G --> I
    H --> I
    I --> J["Check public API, registry, DI, serialization"]
    J --> K{"Behavior and reasons to change improved?"}
    K -- "Yes" --> L["Migrate callers gradually, remove redundant layer after migration"]
    K -- "No" --> M["Adjust abstraction or keep valid hierarchy"]
~~~

**Step 1 — Draw the pairing map.** Pick a concrete change case: "add tiered discount." Note new classes to create, registries/callers to edit, and the reason for each edit.

**Step 2 — Identify behavior ownership.** Does the calculator read the exact fields of the rule? Are there I/O, policy versions, or side effects requiring a dedicated service?

**Step 3 — Check whether the two dimensions are independent.** If each subtype has **one mandatory calculator**, consider Move Method. If each renderer can pair with each storage target, consider composition.

**Step 4 — Pick small consumer-facing contracts.** Do not impose an "everything" interface just to delete subclasses. Consumers may simply need `DiscountPolicy.discountFor()`, `ReportRenderer.render()`, or `ReportSink.store()`.

**Step 5 — Write tests first.** Lock down thresholds, rounding, empty states, errors, locked-in results, ordering, and side effects. Shared tests matter when multiple implementations must uphold one contract.

**Step 6 — Refactor in slices.** Migrate one pair first, keep legacy entry points if needed, compare execution paths and results. Avoid moving UI, persistence, and domain simultaneously when unnecessary.

**Step 7 — Inspect architecture after changes.** When adding a new rule, must a matching calculator still be added? When changing report format, must per-destination exporters still be created? Did a God Class, type switch, or Middle Man emerge?

**Step 8 — Conclude only on evidence.** Files touched, tests updated, missing-registry bugs, and reading cost are concrete signals. Do not evaluate solely by classes removed.

## 14. Practical Evaluation Metrics and Evidence

| Evidence / metric | Question it helps answer | Limitation |
| --- | --- | --- |
| **Count of 1:1 class pairs** | Are two hierarchies coupled by subtype? | Equal counts alone do not prove dependency |
| **Co-change in PRs** | Does adding/editing a subtype always force editing its counterpart? | Legitimate simultaneous changes exist |
| **Registries/factories needing updates** | Does extension touch many dispatch points? | Boundary serialization may still need a registry |
| **Count of `instanceof`/casts in consumers** | Do callers know too much about subtypes? | Type guards on public unions are sometimes fine |
| **Methods only forwarding to the counterpart** | Did refactoring add a Middle Man? | Temporary compatibility adapters can have value |
| **Files edited when adding one subtype** | Does one reason to change spread widely? | New features can validly touch UI/tests/docs |
| **Bugs from missing pair registrations** | Is the registry a source of incidents? | Needs root-cause analysis, not just bug counting |
| **Test isolation** | Can rule formulas be tested without wiring the full factory? | Integration tests are still needed for DI/runtime |
| **Contract test results** | Are pricing, rounding, and error invariants preserved? | High coverage does not prove business expectations are right |
| **New parameters/context fields** | Did Move Method turn into a God Method? | A small business context can be appropriate |
| **Dependencies from domain to SDK/UI** | Was behavior placed in the wrong layer after moving? | A proper adapter may depend on an SDK |
| **Hot-path latency/memory** | Is there a significant runtime processing cost? | Does not measure understandability or maintainability |

### 14.1. Example Before and After One Change

| Goal | Before | After Move Method |
| --- | --- | --- |
| Add a new discount rule | Rule + calculator + registry | New Rule/Policy + boundary mapping when needed |
| Pick matching calculator | `supports`, `instanceof` | Caller invokes `policy.discountFor` |
| Where percentage formula lives | External calculator class | Policy owns basis points |
| Protect non-negative payable | `quoteBefore` | `quoteAfter` |
| Edge-case and rounding tests | Needed | **Still needed** |
| System authorization/transactions | Not shown in example | **Not automatically solved** |
| Legacy custom calculator plugins | May exist | Need dedicated migration if present |

This is an **evaluation on a design example**, not benchmark results or metrics from a deployed codebase. In real applications, verify impact across existing callers.

## 15. Practice Scenarios

### Scenario A — Rules and Calculators Always Travel in Pairs

The system has `PercentRule`/`PercentCalculator`, `FixedRule`/`FixedCalculator`, and `TierRule`/`TierCalculator`. Calculators only use fields from their matching rule and perform no I/O. Adding a new kind requires editing a registry.

**Question:** should one dimension of hierarchy be dropped?

**Hint:** There is a solid case to move calculations onto rules or named value objects/strategies. Write tests for thresholds, rounding, non-negative amounts, and extension contracts. Check public APIs/plugins before deleting legacy calculators.

### Scenario B — Invoices and HTML Renderers

`RetailInvoice` pairs with `RetailInvoiceHtmlRenderer`, `WholesaleInvoice` pairs with `WholesaleInvoiceHtmlRenderer`. The renderers share similar HTML while differing in input facts; the domain must not import UI frameworks.

**Hint:** Do not move HTML into invoices solely to shrink the renderer tree. You can create a read model/projection and one shared renderer if layouts truly match. If layouts or legal rules differ, keep separate presentation strategies.

### Scenario C — CSV/PDF and Local/Cloud Storage

Every format–destination combination has a class: `CsvLocalExporter`, `CsvCloudExporter`, `PdfLocalExporter`, `PdfCloudExporter`.

**Hint:** Two independent dimensions; use `ReportRenderer` and `ReportSink` wired via composition. Validate capabilities and output formats. Do not create a class for every Cartesian product of variants.

### Scenario D — Two Class Trees Mandated by a Public Plugin

An external SDK requires each `PluginCommand` to pair with a `PluginCommandHandler`, and partners have already exported many class pairs. The team wants to Move Method straight onto commands.

**Hint:** First inspect plugin contracts, reflective loading, versions, and consumers. You can keep boundary adapters and migrate internal implementations. Do not break a public SDK merely because class diagrams look repetitive.

### Scenario E — A Rule Needs Database Data

`LoyaltyDiscountCalculator` must read purchase history and policy versions before calculating. A developer suggests passing the entire repository into `LoyaltyDiscount` to remove the calculator.

**Hint:** Do not inject I/O and infrastructure dependencies into value objects just to apply Move Method. An application service can load a trusted snapshot and invoke a pure domain policy, or keep a domain service with clear responsibilities.

### Scenario F — After Refactoring, a Paired Class Registry Remains

Rules now have `discountFor()`, yet checkout still scans `CalculatorRegistry` for a same-named calculator that merely calls `rule.discountFor()`.

**Hint:** The registry layer may have become Middle Man if no value remains. Check compatibility/DI; after migration it can be removed so callers use the rule contract directly.

### Scenario G — New Subclass Rounds Money Differently

The legacy rule gave 15% off rounded down to cents. A new rule at the same rate rounds half-up because a developer used `Math.round`, shifting some quotes by one cent.

**Hint:** That is likely a policy change, not pure refactoring. Confirm rounding rules per kind and test 10,001 cents, boundaries, and fractional totals.

### Scenario H — A Central Class Taking 30 Flags

The team deleted both trees and created `DiscountManager.calculate({isPercent, isFixed, isTiered, requiresVip, ...})`. Every new variant requires editing a switch inside the manager.

**Hint:** Traded Parallel Inheritance Hierarchies for Long Method/Large Class. Pick abstractions by capability and reasons to change. For a few simple variants, a discriminated union + exhaustive switch can work, avoiding ambiguous flags and scattered branches.

### Scenario I — Storage Adapters Independent of Document Types

There are `RetailDocument`, `WholesaleDocument` and `SqlRepository`, `InMemoryRepository`. Every repository stores both document types under a shared contract; adding a document kind requires no new repository.

**Hint:** No evidence of one-to-one parallel hierarchies. Keep both independent dimensions and verify through real changes; do not delete classes just because multiple hierarchies exist.

### Scenario J — Some Reports Do Not Support PDF

The team built a shared `PdfRenderer` for all reports, yet sensitive reports may only stay in internal storage and must never be exported as PDF. Runtime throws `NotSupported` when mispaired.

**Hint:** Composition still needs authoritative capabilities/constraints. Restrict combinations via types, factories, or pre-task validation instead of pretending every format/destination is interchangeable.

### Scenario K — Historical Data and Renaming Types

Legacy campaign records stored the class name `FixedDiscountCalculator`; after refactoring only `FixedDiscountPolicy` exists. Jobs rerunning last year's reports fail to read the data.

**Hint:** Versioned migrations/adapters or legacy data mappings are needed, along with confirming whether **locked-in amounts** must be reproduced. Never assume changing class design is a harmless storage change.

## 16. Review Checklist Before Collapsing One Dimension of Inheritance

- [ ] Identified **subclass pairs that genuinely must travel together**, rather than merely counting class trees.
- [ ] Checked PR history and ripple edits when adding a new kind.
- [ ] Distinguished **one split responsibility** from **two independent axes of variation**.
- [ ] Identified which **invariants and data** belong to the subtype itself.
- [ ] Checked whether methods involve I/O, serialization, UI, transactions, or external policy dependencies.
- [ ] Considered **Move Method** only when behavior truly belongs on that object/value object.
- [ ] Considered **projection or service** when behavior belongs to presentation/integration.
- [ ] Considered **composition** when multiple combinations of two independent dimensions exist.
- [ ] Chosen small consumer-appropriate contracts; avoided interfaces full of unsupported capabilities.
- [ ] Tested independent business expectations: thresholds, rounding, non-negative amounts, states, and errors.
- [ ] Tested extensibility with a new subtype without editing general processing flows.
- [ ] Preserved or planned replacements for public APIs, DI, plugins, serializers, and legacy stored data.
- [ ] Separated bug fixes/policy changes from behavior-preserving refactoring.
- [ ] Checked that no **God Class, Middle Man, Repeated Conditionals**, or global mutable state was introduced after the change.
- [ ] Reviewed access control, policy versions, historical snapshots, and transactional boundaries.
- [ ] Evaluated **actual edit sites**, test clarity, and operational risk, not solely class count reduced.

### Key Takeaways

**Parallel Inheritance Hierarchies deserve attention when two hierarchies evolve in pairs and force consumers, factories, or registries to know how to match them.** When two trees split a single pure behavior, you can **move the method to the object owning the data and rules** to drop the auxiliary tree. When they represent **two independent dimensions**, use **composition** to wire compatible capabilities rather than building a class per combination. When processing belongs to presentation, persistence, or an SDK, keep it at the right boundary and consider **projections/adapters** instead of pushing it into the domain. Always verify with **contract tests, co-change history, and real change scope**: good refactoring cuts synchronized knowledge **without blurring business distinctions or breaking caller contracts**.

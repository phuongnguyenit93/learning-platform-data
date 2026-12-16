# Using Lookup Tables or Strategy Objects When Appropriate

A system may start with three order statuses and a few **if** statements. Later, display, fee calculation, reporting, and notifications all check **status**, **channel**, or **mode** again. When a new variant is added, developers have to locate and update many similar **if/else** or **switch** blocks. This is a common manifestation of the **Repeated Conditionals** code smell.

Sometimes the solution is simply a **lookup table**: mapping statuses to labels, colors, or a constant. In other situations, each variant has its own **algorithm and rules**, requiring a **Strategy object**. Yet converting every **switch** into classes or a registry can create **Premature Generalization** without improving responsibilities. Therefore, ask: **are the conditionals repeating the same business decision, and is what differs data or behavior?**

This lesson belongs to the **Repeated Conditionals** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is identifying responsibility and maintainability risks through context, tests, and metrics, then selecting an appropriate refactoring approach. This evaluation relates directly to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**—not merely aiming to reduce the count of **if** statements.

## 1. What Are Repeated Conditionals a Sign Of?

**Repeated Conditionals** is the situation where multiple sites branch on the same varying factor to decide behavior or data. For example:

~~~ts
// In presentation:
if (status === "PAID") {
  // Display "Paid".
} else if (status === "FAILED") {
  // Display "Failed".
}

// In reporting:
if (status === "PAID") {
  // Choose export format for paid orders.
} else if (status === "FAILED") {
  // Choose export format for failed orders.
}
~~~

The concern is not the conditional statement itself. A decision like **"if paid, issue an invoice"** can be very clear and should be written with **if**. The sign warrants investigation when:

- **The same list of variants** is checked repeatedly across many functions or classes, and adding a variant requires editing multiple places.
- **The same rule** is copied with subtle differences, such as **>=** in one place and **>** in another.
- Multiple branches mix **variant selection** with **long algorithms**, making methods hard to read.
- Adding a new type is scattered across dispatchers, formatters, calculators, validators, and exporters.
- A catch-all **default** accidentally swallows unsupported values and hides bugs when the variant set changes.
- Testing one variant requires instantiating a huge class holding logic for many other variants.

**There is no absolute threshold for switch count.** Three simple branches in one place can be easier to read than three classes; conversely, two branches each holding many independently changing rules may already need splitting.

### How Do Repeated Conditionals Relate to Duplicate Code?

Two snippets with identical syntax are not necessarily **one policy**. One site checks **status === "PAID"** to allow invoice printing; another uses the same expression to start an accounting workflow. They may have different responsibilities and contracts. Branching on the same **status** is only a **candidate** for investigation, not an order to create a shared function.

If two sites truly evaluate **the same eligibility rule**, **Extract Predicate** often suffices. If they select **labels, colors, and descriptions** via static branches, a lookup table may fit. If branches hold **different behaviors and lifecycles**, consider Strategy after confirming the variation axis is real.

## 2. Choosing a Lookup Table or Strategy?

The most important difference lies in the kind of decision being modeled:

| Question | Lookup table | Strategy |
| --- | --- | --- |
| **Where do variants differ?** | Mainly in **known data values**: labels, factors, colors, codes | In **algorithms, rules, dependencies, or side effects** |
| **Representation** | Key → value or a group of related values | Key → object/function with a shared behavioral interface |
| **When adding a variant** | Add one data row and corresponding tests | Add an implementation and register at the selection point |
| **When easily abused** | Stuffing functions and complex multi-branch logic into hard-to-read data tables | Creating excessive interfaces, factories, and classes just to replace a short **switch** |
| **Main risks** | Missing keys, wrong defaults, mutable maps, misexpressed thresholds | Inconsistent contracts across strategies, differing lifecycles, errors, and call counts |
| **Expected outcome** | Reduce repeated conditionals when **data relationships are genuinely unified** | Place **each variant's behavior** in a clear owner |

The two options are not mutually exclusive: a **Map** can be used to *select* a Strategy. Yet that is a **behavior registry**, distinct from a table mapping labels or constants. Classes are unnecessary if a set of functions or object literals expresses Strategy clearly enough.

### Three Questions to Answer Before Restructuring

1. **Are the branching sites talking about the same variant set and same concept?** Or do they merely use the same enum?
2. **Is what differs simple data or behavior with its own rules?** If it is only color and label, creating a subclass per color is usually excessive.
3. **Which behaviors must be preserved?** Results, thresholds, fallbacks, errors, evaluation order, side effects, APIs, and collaborator lifecycles?

## 3. Lookup Tables Fit When Variants Only Select Data

Suppose the UI needs the **display label** and **color tone** for a payment status. Supported statuses in the example are **NEW**, **PAID**, and **FAILED**. For runtime values outside this set, the current API returns label **"Unknown"** and tone **"neutral"**.

### 3.1. Before: Two Conditional Blocks Repeating the Status List

~~~ts
export type PaymentStatus = "NEW" | "PAID" | "FAILED";
export type Tone = "muted" | "success" | "danger" | "neutral";

export function paymentLabel(status: PaymentStatus): string {
  if (status === "NEW") return "New";
  if (status === "PAID") return "Paid";
  if (status === "FAILED") return "Failed";
  return "Unknown";
}

export function paymentTone(status: PaymentStatus): Tone {
  if (status === "NEW") return "muted";
  if (status === "PAID") return "success";
  if (status === "FAILED") return "danger";
  return "neutral";
}
~~~

Both functions check three statuses. If **REFUNDED** is added to the contract, developers can easily update the label and forget the tone. However, this is **data attached to a status**, not three distinct algorithms. There is no need to create **NewPaymentStrategy**, **PaidPaymentStrategy**, or **FailedPaymentStrategy** just to return two constants.

### 3.2. After: One Presentation Table Keyed by Status

~~~ts
export type PaymentStatus = "NEW" | "PAID" | "FAILED";
export type Tone = "muted" | "success" | "danger" | "neutral";

type Presentation = Readonly<{
  label: string;
  tone: Tone;
}>;

const presentations = new Map<PaymentStatus, Presentation>([
  ["NEW", { label: "New", tone: "muted" }],
  ["PAID", { label: "Paid", tone: "success" }],
  ["FAILED", { label: "Failed", tone: "danger" }],
]);

export function paymentLabel(status: PaymentStatus): string {
  return presentations.get(status)?.label ?? "Unknown";
}

export function paymentTone(status: PaymentStatus): Tone {
  return presentations.get(status)?.tone ?? "neutral";
}
~~~

**What improved:** one place expresses the relationship between status, label, and tone; both public functions become simple. The table has no I/O, needs no per-request object instantiation, and does not force callers to know Strategy.

**What must be preserved:** display labels, color tones, function names, return types, and fallbacks for unsupported values. Even though **PaymentStatus** is a TypeScript union, JSON payloads or JavaScript callers can still pass out-of-set strings; **Map.get()** returns **undefined** and the **??** fallback preserves that behavior. If the legacy code threw an error for unknown values, the new version must throw too—never silently convert it into a default.

**Note:** **Map** is a mutable structure. In the example, **presentations** is unexported and has no write paths after initialization. If a table is a read-only contract in a large codebase, you can use **Record** with exhaustiveness checks or encapsulate the table after initialization. When indexing a **Record** with out-of-domain strings, avoid accidentally reading prototype properties; never assume TypeScript validates runtime data.

### 3.3. Testing the Lookup Table Before and After

~~~ts
import { describe, expect, it } from "vitest";
import { paymentLabel, paymentTone } from "./payment-display";

describe("payment presentation contract", () => {
  it.each([
    ["NEW", "New", "muted"],
    ["PAID", "Paid", "success"],
    ["FAILED", "Failed", "danger"],
  ] as const)("renders %s", (status, label, tone) => {
    expect(paymentLabel(status)).toBe(label);
    expect(paymentTone(status)).toBe(tone);
  });

  it("keeps fallback for out-of-union runtime input", () => {
    const unexpected = "ARCHIVED" as never;
    expect(paymentLabel(unexpected)).toBe("Unknown");
    expect(paymentTone(unexpected)).toBe("neutral");
  });
});
~~~

Intentionally passing out-of-union data in tests verifies the runtime contract. It does **not encourage** arbitrary casting in application code. At boundaries receiving untrusted data, parse or validate per real requirements.

### 3.4. When Should You Not Choose a Table?

A table becomes hard to read if every cell is a long callback performing database access, retries, auditing, and state transitions. If variants differ only in a configuration parameter, a constant table can be great. If behavior involves multiple steps changing independently per type, evaluate Strategy or responsibility separation rather than building a config table holding hidden logic.

## 4. When Conditionals Select Algorithms, Consider Strategy

Suppose the shipping module supports three modes:

- **STANDARD:** calculates fee by kilometers plus fragile surcharge; estimated days scale with distance.
- **EXPRESS:** has a base rate, surcharge tiers beyond 20 km, and separate ETA rules.
- **PICKUP:** customer picks up in store; zero fee and zero transit days.

Both **deliveryFeeVnd()** and **deliveryEtaDays()** branch by mode, yet *inside the branches* sit different algorithms. Suppose each policy has a business owner and changes independently. This is a case worth considering grouping **behaviors of the same mode** into a Strategy instead of keeping two switches in two places.

### 4.1. Contract to Preserve When Restructuring

In the illustrative example, the contract is:

1. **DeliveryMode** accepts **STANDARD**, **EXPRESS**, **PICKUP**. **DeliveryRequest** contains **distanceKm** as an integer from **0 to 1,000**, and **fragile** as a boolean. This is **the supported input domain**, not a promise to validate all out-of-domain values automatically.
2. **STANDARD:** fee equals **20,000 + distanceKm × 1,000 + (fragile ? 5,000 : 0)** VND; estimated days equals **2 + Math.ceil(distanceKm / 50)**.
3. **EXPRESS:** base fee **50,000** VND; beyond 20 km, each started or full 10 km block adds **5,000** VND; fragile items add **15,000** VND. Transit time is **1 day** when **distanceKm ≤ 50**, otherwise **2 days**.
4. **PICKUP:** both fee and transit days equal **0**, even when **fragile** is true.
5. When **mode** is unsupported at runtime, both functions throw **Error("UNSUPPORTED_DELIVERY_MODE")**. Checking mode happens before reading request fields.
6. Both functions are synchronous calculations, do not mutate the request, have no I/O, no callbacks, and no business side effects.
7. Both public function names, signatures, and return shapes must stay unchanged.

The numbers and policies exist solely to teach refactoring; they do not represent any real carrier's rate card. Do not add extra validation, change units, or alter rounding during a structural refactoring step.

### 4.2. Before: Two Switches Scattered Along the Same Axis of Variation

~~~ts
export type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";
export type DeliveryRequest = Readonly<{
  distanceKm: number;
  fragile: boolean;
}>;

export function deliveryFeeVnd(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  switch (mode) {
    case "STANDARD":
      return 20_000
        + request.distanceKm * 1_000
        + (request.fragile ? 5_000 : 0);

    case "EXPRESS": {
      const extraDistanceFee = request.distanceKm <= 20
        ? 0
        : Math.ceil((request.distanceKm - 20) / 10) * 5_000;
      return 50_000
        + extraDistanceFee
        + (request.fragile ? 15_000 : 0);
    }

    case "PICKUP":
      return 0;

    default:
      throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
}

export function deliveryEtaDays(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  switch (mode) {
    case "STANDARD":
      return 2 + Math.ceil(request.distanceKm / 50);

    case "EXPRESS":
      return request.distanceKm <= 50 ? 1 : 2;

    case "PICKUP":
      return 0;

    default:
      throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
}
~~~

The before functions **may be completely correct** per contract. The smell lies in change structure: to add a new mode, fee calculation and ETA must be added in two separate places. As the number of operations or variants grows and policies change independently, the risk of forgetting to update a branch rises.

If the module is tiny and the three modes stay stable for years, keeping two switches can be simpler. **Having repeated conditionals does not automatically mean you must use Strategy.**

### 4.3. After: Each Mode Owns Its Pair of Behaviors

A Strategy can be an object providing two operations—one class per mode is not mandatory. The code below is a **complete replacement** for the before code:

~~~ts
export type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";
export type DeliveryRequest = Readonly<{
  distanceKm: number;
  fragile: boolean;
}>;

type DeliveryStrategy = Readonly<{
  feeVnd(request: DeliveryRequest): number;
  etaDays(request: DeliveryRequest): number;
}>;

const standardStrategy: DeliveryStrategy = {
  feeVnd(request) {
    return 20_000
      + request.distanceKm * 1_000
      + (request.fragile ? 5_000 : 0);
  },
  etaDays(request) {
    return 2 + Math.ceil(request.distanceKm / 50);
  },
};

const expressStrategy: DeliveryStrategy = {
  feeVnd(request) {
    const extraDistanceFee = request.distanceKm <= 20
      ? 0
      : Math.ceil((request.distanceKm - 20) / 10) * 5_000;
    return 50_000
      + extraDistanceFee
      + (request.fragile ? 15_000 : 0);
  },
  etaDays(request) {
    return request.distanceKm <= 50 ? 1 : 2;
  },
};

const pickupStrategy: DeliveryStrategy = {
  feeVnd(_request) {
    return 0;
  },
  etaDays(_request) {
    return 0;
  },
};

// Internal registry: a single policy selection point, not a public extension API.
const strategies = new Map<DeliveryMode, DeliveryStrategy>([
  ["STANDARD", standardStrategy],
  ["EXPRESS", expressStrategy],
  ["PICKUP", pickupStrategy],
]);

function strategyFor(mode: DeliveryMode): DeliveryStrategy {
  const selected = strategies.get(mode);
  if (selected === undefined) {
    throw new Error("UNSUPPORTED_DELIVERY_MODE");
  }
  return selected;
}

export function deliveryFeeVnd(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  return strategyFor(mode).feeVnd(request);
}

export function deliveryEtaDays(
  mode: DeliveryMode,
  request: DeliveryRequest
): number {
  return strategyFor(mode).etaDays(request);
}
~~~

**What improved:** STANDARD's two algorithms sit together; EXPRESS's two algorithms do too. When adding a mode with a real contract, an author creates one Strategy and adds it to the selection map, without editing scattered switches. **strategyFor** consolidates unsupported-mode handling in one spot.

**What stayed preserved:** both public function names, parameters, outputs, **20 km** and **50 km** thresholds, **Math.ceil** expressions, fragile surcharges, the PICKUP branch, and the exact runtime error message. Strategies mutate no state, perform no I/O, and retain no request; **Map** is a module-private detail. In both versions, every call to calculate fee or ETA resolves mode before reading request properties.

**A note on cost:** with three static branches, Strategy is longer than a switch. It is a deliberate trade-off when multiple operations vary along mode and requirements frequently add or alter policies. If only three constants differ, Section 3's lookup table usually suffices.

### 4.4. Strategy Does Not Require a Dynamic Registry

Do not add public **registerStrategy(name, plugin)**, reflection, a dependency injection container, or hot-reloading without consumers or constraints requiring them. In the example, **strategies** is merely an internal map choosing supported variants. It does not declare that the module has a plugin API.

If a real application **already** has consumers implementing custom strategies, public contracts around constructors, registration, lifecycles, errors, and invocation timing must be preserved. Never use this simple example to delete an extension point that has real users.

## 5. Tests to Prove Behavior Did Not Change

The same **Vitest** suite can run against both the before and after versions in Section 4. The test suite uses independent expectations from the specification rather than comparing two implementations (since both could share the same bug).

~~~ts
import { describe, expect, it } from "vitest";
import {
  deliveryFeeVnd,
  deliveryEtaDays,
  type DeliveryMode,
  type DeliveryRequest,
} from "./delivery";

describe("delivery mode public contract", () => {
  it("preserves STANDARD fee and ETA", () => {
    const input: DeliveryRequest = Object.freeze({
      distanceKm: 20,
      fragile: true,
    });

    expect(deliveryFeeVnd("STANDARD", input)).toBe(45_000);
    expect(deliveryEtaDays("STANDARD", input)).toBe(3);
    expect(input).toEqual({ distanceKm: 20, fragile: true });
  });

  it("preserves EXPRESS threshold at 20 and 21 km", () => {
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 20,
      fragile: false,
    })).toBe(50_000);
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 21,
      fragile: false,
    })).toBe(55_000);
    expect(deliveryFeeVnd("EXPRESS", {
      distanceKm: 21,
      fragile: true,
    })).toBe(70_000);
  });

  it("preserves EXPRESS ETA threshold at 50 and 51 km", () => {
    const common = { fragile: false } as const;

    expect(deliveryEtaDays("EXPRESS", {
      ...common, distanceKm: 50,
    })).toBe(1);
    expect(deliveryEtaDays("EXPRESS", {
      ...common, distanceKm: 51,
    })).toBe(2);
    expect(deliveryFeeVnd("EXPRESS", {
      ...common, distanceKm: 50,
    })).toBe(65_000);
    expect(deliveryFeeVnd("EXPRESS", {
      ...common, distanceKm: 51,
    })).toBe(70_000);
  });

  it("PICKUP charges no fee or transit days", () => {
    const request = { distanceKm: 500, fragile: true };

    expect(deliveryFeeVnd("PICKUP", request)).toBe(0);
    expect(deliveryEtaDays("PICKUP", request)).toBe(0);
  });

  it("preserves behavior when distance is 0", () => {
    const request = { distanceKm: 0, fragile: false };

    expect(deliveryFeeVnd("STANDARD", request)).toBe(20_000);
    expect(deliveryEtaDays("STANDARD", request)).toBe(2);
    expect(deliveryFeeVnd("EXPRESS", request)).toBe(50_000);
    expect(deliveryEtaDays("EXPRESS", request)).toBe(1);
  });

  it("preserves error for unsupported mode at runtime", () => {
    const unsupported = "DRONE" as DeliveryMode;
    const request = { distanceKm: 5, fragile: false };

    expect(() => deliveryFeeVnd(unsupported, request))
      .toThrow(new Error("UNSUPPORTED_DELIVERY_MODE"));
    expect(() => deliveryEtaDays(unsupported, request))
      .toThrow(new Error("UNSUPPORTED_DELIVERY_MODE"));
  });
});
~~~

**Why test right on boundaries?** If a refactoring accidentally changes **distanceKm <= 20** to **distanceKm < 20**, the 20 km result breaks. If **Math.ceil** turns into **Math.floor**, the 21 km case catches the discrepancy. These tests provide far more value than running a single 100 km example.

In real systems with **side effects** or callbacks, check call counts, execution order, exceptions, rollbacks, and consumer compatibility. Testing pure functions in this example does not prove every Strategy refactoring involving I/O is safe.

## 6. Do Not Change Behavior Just Because Tables and Strategies Look Cleaner

Behavior-preserving refactoring requires checking more facets than typical return values:

| Contract | Risk when merging conditionals | Safeguard |
| --- | --- | --- |
| **Valid inputs** | A new strategy applies different validation or adds defaults | Document input domain, test boundaries, manage validation changes separately |
| **Outputs** | Value, label, unit, rounding, or **>= / >** conditions differ | Test concrete expectations from the specification |
| **Default/fallback** | Missing key in a table returns undefined instead of old default branch | Test runtime unsupported values if required by contract |
| **Errors** | New version throws in constructor instead of when calling method | Check error type, message, and timing |
| **Evaluation order** | Lookup evaluates condition operands earlier/later | Test side effects, short-circuiting, and call order |
| **Side effects** | Strategy is invoked multiple times or commands repeat when picking branch | Test DB writes, events, audits, and retry behavior |
| **State/lifecycle** | Per-call objects turn into a mutable singleton | Check shared state, reentrancy, async/concurrency |
| **Public API** | Changing mode parameter to require caller-supplied strategy | Keep a facade/adapter or manage versioning/migration |
| **Serialization** | Transmitted enum/field turns into class name | Check JSON, event schemas, and integration contracts |

### 6.1. Short-Circuiting and Calls with Side Effects

~~~ts
if (isAccountActive(accountId) && reserveQuota(accountId)) {
  enableFeature(accountId);
}
~~~

In JavaScript, **reserveQuota** is called only if **isAccountActive** returns **true**. When extracting conditions to a table/function, do not accidentally evaluate **reserveQuota** first, call both unconditionally, or run one twice. For expressions with I/O or observable errors, **order is part of the contract**.

If an expression uses only precomputed booleans, changing its structure may be safer. Still, verify whether two expressions **are truly equivalent across every input in the supported domain**.

### 6.2. Do Not Turn a Missing Branch into an Unconditional Default

~~~ts
switch (mode) {
  case "STANDARD": return 30_000;
  case "EXPRESS": return 60_000;
  default: throw new Error("UNSUPPORTED_DELIVERY_MODE");
}
~~~

Changing this to **feeByMode[mode] || 30_000** uses fewer characters yet gives **invalid modes** the STANDARD price; meanwhile a valid **0** value is treated as falsy and replaced. The **??** operator preserves **0** yet still requires deciding the right policy for missing keys. Never silently swap an error-throwing contract for a fallback.

### 6.3. TypeScript Exhaustive Checks Do Not Replace Runtime Validation

**Record<DeliveryMode, T>** or **satisfies Record<...>** helps the compiler catch missing keys in literals when the mode set expands. Yet a value from JSON or JavaScript can still be **"DRONE"** even if TypeScript declares only three modes. At untrusted data boundaries, use a parser/validator per real requirements; during refactoring, do not alter existing runtime errors unintentionally.

## 7. When Should You Only Extract a Shared Condition?

Sometimes places repeat **the same predicate** while subsequent behavior differs. For example:

~~~ts
// Preview flow
if (subtotalVnd >= 500_000 && zone === "CITY") {
  // Show shipping discount badge.
}

// Checkout flow
if (subtotalVnd >= 500_000 && zone === "CITY") {
  // Apply shipping fee discount.
}
~~~

Once verified that this is **the same policy**, you can extract:

~~~ts
function isFreeCityShippingEligible(
  subtotalVnd: number,
  zone: "CITY" | "REMOTE"
): boolean {
  return subtotalVnd >= 500_000 && zone === "CITY";
}
~~~

There is no need to create **FreeShippingStrategy** without algorithmic variation. However, extracting a predicate is right only when both places share **the same specification source and same reason to change**. If one flow uses pre-tax amount and the other post-tax amount, character-identical expressions still carry different semantics.

Similarly, a short **switch** checking an input type at one clear boundary can be kept as-is. The aim is **reducing scattered edits and clarifying responsibilities**, not eliminating conditional statements.

## 8. When Does Strategy Genuinely Improve the Design?

Strategy makes more sense when these conditions hold together:

1. **A confirmed axis of variation exists:** multiple delivery modes, pricing policy types, exporters, or authentication algorithms are supported.
2. **Each variant has substantial distinct behavior** and can change independently, not just two constants.
3. **Multiple operations branch on that axis**, causing adding a variant to edit multiple places simultaneously.
4. A **shared contract** can be defined clearly enough for every Strategy to follow.
5. Splitting strategies reduces risk more than the cost of added interfaces, factories, registries, dependencies, and tests.

**Strategy does not require inheritance.** One interface and multiple object literals/functions can fit TypeScript well. If each strategy needs separate state and dependencies, classes or factories can make sense; if they are pure and stateless, internal singleton objects can be simpler.

### Do Not Force Two Independent Policies into One Strategy

Suppose **RetailEligibility** and **PartnerEligibility** both happen to check **subtotal >= 500_000** today, yet are managed by two different teams with independent change schedules. Creating **UnifiedEligibilityStrategy** just because the expressions match can cause coupling. **One edit site** is a benefit only when consumers must change together for the same requirement.

### Do Not Use Strategy to Hide a Long Method

If a strategy is hundreds of lines long—mixing validation, API calls, DB writes, and notifications—moving the switch into a new class has not solved responsibility mixing. You may need **Extract Function**, splitting steps, and defining I/O boundaries. Do not use Strategy to legitimize a **Large Class** per new variant.

## 9. How to Detect Repeated Conditionals in a Codebase

### 9.1. Search by Branching Axis, Not Just Syntax

Starting from a request to "add a delivery mode", find places reading **DeliveryMode**, **shippingMode**, **deliveryType**, and literals **STANDARD**, **EXPRESS**, **PICKUP**. One place may use **switch**; another uses **if**; another already uses a table or callback. Investigate by **concept**, not only matching strings.

Illustrative **ripgrep** search commands, not scan output from a real repository:

~~~bash
rg -n "STANDARD|EXPRESS|PICKUP" src
rg -n "DeliveryMode|deliveryMode|shippingMode" src
rg -n "switch\s*\(|else if|case " src
~~~

These searches only yield candidates. A **case "PAID"** in reporting and a **case "PAID"** in invoice issuance do not automatically belong together. Read callers and specification sources.

### 9.2. Build a Conditional and Responsibility Matrix

| Location | Branches on | Output/effect | Rule source | Risk when adding a variant |
| --- | --- | --- | --- | --- |
| **paymentLabel** | PaymentStatus | Label | Presentation policy | Forgetting new label |
| **paymentTone** | PaymentStatus | Color tone | Same presentation policy | Forgetting new color tone |
| **deliveryFeeVnd** | DeliveryMode | Amount | Shipping fee policy | Forgetting new fee algorithm |
| **deliveryEtaDays** | DeliveryMode | Days count | Shipping transit-time policy | Forgetting new ETA algorithm |
| **canRefund** | PaymentStatus | Refund eligibility | Separate transaction rule | Do not blindly merge with presentation |

The first two rows likely belong in a **data table**. The next two rows can become **Strategy** if behaviors evolve separately and share a contract. **canRefund** uses the same enum yet has a different responsibility; it does not need to depend on the presentation table.

### 9.3. Inspect Change History and Missed-Update Bugs

Look for commits where every new type required editing multiple switches, bugs occurred because one site was forgotten, or policy edits touched multiple modules together. That is supporting evidence for **Shotgun Surgery** risk.

Still, multiple files changing in one commit does not prove a code smell: a legitimate cross-layer feature may need edits to API, database, UI, and tests. Check **reasons to change**, rather than optimizing by file count alone.

### 9.4. Static Analysis Tools Are Only Hints

ASTs, linters, duplicate-branch finders, or clone detectors can help spot multiple **switch** statements on the same discriminator. Yet tools cannot tell **whether two conditionals share a contract or merely share literals**. Whenever differences affect permissions, money, or transaction states, verify business sources and trust boundaries.

## 10. Technique Selection Workflow

### Step 1 — Describe the Risk to Solve

Write "When adding DeliveryMode, two functions with the same mode list must be edited; once ETA was forgotten", instead of just "There are many switches".

### Step 2 — Verify Variants and Specification Sources

List enums/literals, input types, outputs, default branches, and business owners. Separate shared rules from policies that merely look similar.

### Step 3 — Document Behavior Before Changing

For the shipping example: record each mode's formula, 20/50 km thresholds, fragile surcharge, fallbacks, and error codes. Create a **decision table** and expected values independently from requirements. Never assume existing code is right simply because copies match.

### Step 4 — Place Options Side by Side

| Available evidence | Smallest potentially fitting direction |
| --- | --- |
| One independent, clear, rarely changed branch | Keep **if/switch** |
| One truly duplicated business condition | **Extract Predicate** |
| Variation axis picks labels, colors, multipliers, or constants | **Lookup table / Record / Map** |
| Variation axis picks multiple independent per-variant algorithms | **Strategy**, possibly objects/functions |
| Behavior belongs to the object owning the data | Consider **Move Method** if invariants hold |
| Public framework has used subclasses/hooks | Keep **polymorphism/adapter** and contract tests |
| No evidence of new variants | Avoid speculative factory/plugin frameworks |

### Step 5 — Refactor Incrementally and Keep Compatibility Paths

You can extract predicates/tables first, then replace callers one by one and run the baseline. For public APIs, keep function names and boundary data types, as in **deliveryFeeVnd** and **deliveryEtaDays**. Do not force consumers to instantiate strategies unless that is already the contract.

### Step 6 — Verify Behavior, Errors, and Integration

Run boundary tests, per-variant tests, unknown values, exceptions, and side-effect ordering. If strategies have dependencies/state, test lifecycles and concurrency where relevant.

### Step 7 — Evaluate After the Change

How many edit sites does a new variant now require? Are responsibilities clearer? Did call depth, dependencies, or test setup grow needlessly? **Fewer `if` statements does not automatically mean better design.**

## 11. Useful Metrics and Limitations

| Metric or evidence | Can support evaluating | Limitation |
| --- | --- | --- |
| Sites branching on same discriminator | Risk of missed edits when adding a type | May be multiple independent policies |
| Supported variant count in reality | Level of abstraction needed | One variant can still have a public extension contract |
| Missed-branch bugs | Direct evidence of scattered change | Zero reported bugs does not prove safety |
| Branches with distinct I/O logic | Need for Strategy or responsibility split | Strategy alone does not solve transactions |
| Complexity and call paths | Comprehension, debugging, testing cost | More classes can hurt readability |
| Files touched when adding a mode | Dispersion of variation axis | Valid cross-layer features still edit multiple files |
| Boundary tests and mutation coverage | Protection of **< / <= / > / >=** conditions | Coverage does not prove requirements are right |
| Review time for an equivalent change | Practical maintainability | Affected by author and requirement difficulty |

Before/after comparisons must look at **the same kind of requirement** and support scope, rather than using total class count or total line count as the sole criterion.

## 12. Relationship to Other Code Smells

| Code smell | Link to repeated conditionals | Caution |
| --- | --- | --- |
| **Long Method** | One function holds nested switches/ifs and many steps | Split by real responsibility; do not just move a long block into a strategy |
| **Large Class** | One class handles formatting, pricing, notifications for all types | Strategies along an axis can reduce bloat, yet avoid a **GodRegistry** |
| **Duplicate Code** | Conditionals or algorithms rewritten across methods | Extract only parts sharing a contract; do not merge independent policies |
| **Feature Envy** | Branches in a service repeatedly read many fields of another entity | Consider Move Method or placing logic near the invariant owner |
| **Shotgun Surgery** | Adding a type forces updating switches in many places | Strategy/tables can localize change if variants share one axis |

For instance, replacing a **switch** with a **StrategyFactoryRegistryManager** full of branches and flags may simply shift **Large Class** into another shape. Examine reasons to change and rule ownership.

## 13. Common Mistakes

**Replacing every `if` with a map.** Some conditionals are preconditions, security checks, fallbacks, or time-ordered workflows. A plain lookup table cannot replace those constraints.

**Creating one class per constant.** Labels and tones for three statuses suit a data table; three empty classes add steps to reading code.

**Turning errors into defaults.** A map lookup returning undefined does not authorize substituting STANDARD; preserve the contract for out-of-domain modes.

**Inventing an unneeded axis of variation.** Building a plugin loader, registration API, and multi-layer factories when production has one internal variant can cause **Premature Generalization**.

**Confusing the same enum with the same responsibility.** Displaying statuses and refund eligibility both inspect PaymentStatus yet do not necessarily share a policy or deserve merging.

**Missing evaluation order and side effects.** A table of callbacks or strategies can alter execution timing, call counts, retries, and exceptions.

**Switching from per-request to mutable singleton.** A strategy holding order state shared across requests can leak data or cause intermittent bugs.

**Skipping boundary tests.** Changing **<= 20** to **< 20**, or **Math.ceil** to **Math.floor**, goes undetected if tests only use common middle values.

**Assuming TypeScript eliminates all invalid runtime keys.** Types do not validate JSON, configs, JavaScript callers, or historical data.

**Mixing refactoring with policy changes.** If EXPRESS changes its fee formula, specify and test it as a business change instead of hiding it inside a "clean up repeated conditionals" PR.

## 14. Practice Scenarios

### Scenario A — Statuses and UI

Three components all switch on **"PENDING"**, **"SUCCESS"**, **"ERROR"** to choose icons, colors, and labels. There are no network calls or other logic in the branches.

**Question:** Is a lookup table or Strategy better? What must be preserved?

**Hint:** Try a status-keyed table holding icon, color, and label. Preserve existing fallback or throwing behavior, check key completeness, and test all statuses. If components acquire distinct responsibilities later, do not cram all logic into the table.

### Scenario B — Two Bonus Calculations

**SalaryService** has multiple functions switching on **FULL_TIME**, **PART_TIME**, **CONTRACTOR**. Each type has different bonus, allowance, and tax rules modified by HR under separate contracts.

**Question:** Should Strategy be used? State the deciding evidence.

**Hint:** Consider Strategy for behavior groups sharing one contract and varying by employment type; verify legal/tax boundaries, effective policy dates, rule sources, and whether a single interface truly fits. Avoid wrongly merging independent rules or changing rounding outcomes.

### Scenario C — Similar Conditionals, Different Input Data

One controller checks **amount >= 1_000_000** on **pre-tax** price; a job checks it on **post-tax** price. The team wants to create **isHighValueOrder(amount)** to remove duplication.

**Question:** Is there enough evidence that both conditionals are the same policy?

**Hint:** Not yet. Verify specification sources and which amount is measured. A shared predicate can mask critical differences; extract only if semantics truly match, and clarify units and amount type.

### Scenario D — Lookup Table Accidentally Swallowing Errors

Legacy code threw **UNSUPPORTED_MODE** on unknown modes. New code uses **feeByMode[mode] || 0**. Both a valid mode with fee 0 and an unsupported mode return 0.

**Question:** What are the two latent bugs?

**Hint:** Missing keys turn into a default value instead of throwing; and the **||** operator treats **0** as falsy. Fix per contract: check key presence and preserve the error, rather than just switching to **??** while ignoring the requirement for unknown modes.

### Scenario E — Strategy with Request State

The app creates a singleton **DiscountStrategy** with a **currentCustomerId** field. Two concurrent requests overwrite this field before calculating discounts.

**Question:** Did fixing Repeated Conditionals introduce a new smell?

**Hint:** Likely yes. This is hidden shared mutable state/global data inside a strategy. Pass customerId as a parameter, choose proper instance lifecycles, or protect state per contract. Strategy organizes behavior but does not guarantee concurrency safety.

### Scenario F — Just One Small Switch

An internal function:

~~~ts
function isVisible(role: "ADMIN" | "GUEST"): boolean {
  return role === "ADMIN";
}
~~~

A reviewer demands two classes **AdminVisibilityStrategy** and **GuestVisibilityStrategy** to "follow design patterns".

**Question:** Does this need to change?

**Hint:** No evidence for it. A short, clear predicate with a simple contract is usually better than adding interfaces/factories/classes. Only reconsider if independent rules, multiple operations repeating along the same axis, or an extension point with real consumers emerge.

## 15. Checklist When Reviewing Moving Conditionals to Maps or Strategy

1. **Signal:** Does the same discriminator appear in multiple places, or is it a single simple conditional?
2. **Semantics:** Do branches share the same specification source and reason to change?
3. **Variation type:** Is it just data values, or separate algorithms, dependencies, and side effects?
4. **Minimal choice:** Does keeping switch, Extract Predicate, lookup table, or Strategy have the best cost-benefit fit?
5. **Input domain:** How are valid keys/modes and out-of-domain values handled?
6. **Thresholds:** Are **>**, **>=**, rounding, units, and defaults preserved accurately?
7. **Behavior:** Are errors, call counts, side-effect ordering, and callbacks preserved?
8. **State:** Does a Strategy have improper lifecycle sharing or request data inside a singleton?
9. **API:** Must public callers change signatures, or is a forwarding facade/adapter needed?
10. **Verification:** Are there tests from independent contracts, boundary tests, and integration tests when needed?
11. **Coupling:** Did you add a registry, GodContext, factory, or wrapper classes beyond real need?
12. **Benefit:** When adding a variant after refactoring, is there lower risk of missed edits and clearer ownership?

## Key Takeaways

- **Repeated Conditionals is a signal to investigate scattered changes**, not a rule banning **if/else** or **switch**.
- **Lookup tables** fit when variants mainly select **static data**; **Strategy** fits better when each variant owns **behaviors/algorithms** changing independently.
- **A Map can select a Strategy**, yet do not build plugin frameworks or pointless classes without real constraints and demand.
- **Preserve contracts when refactoring:** values, thresholds, default branches, errors, timing and call counts, side effects, APIs, and state.
- **Evaluate with context, tests, and maintainability metrics**: a clear switch can beat many classes, while a well-bounded Strategy can prevent Shotgun Surgery as variants grow.

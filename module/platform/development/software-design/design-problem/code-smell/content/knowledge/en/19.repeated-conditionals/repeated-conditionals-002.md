# Detecting the Same Type Code Branched in Multiple Places

> **Chapter:** Repeated Conditionals  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to assess risks around responsibility and maintainability; verifying with context, tests, and metrics before choosing a refactoring.

A program often represents business variants using a **type code** such as `"STANDARD"`, `"EXPRESS"`, or `"PICKUP"`. There is nothing wrong with a `switch` on a type code if it is the place that **turns external data into an explicit decision**. The problem starts when **the same code** is read for branching in multiple independent places: the fee calculation module, time estimation module, service description screen, eligibility logic, order creation logic, and tests. Adding a new variant forces developers to hunt down multiple `switch`/`if` statements; missing one site can cause the system to produce inconsistent results.

That is a major manifestation of the **Repeated Conditionals / Repeated Switches** code smell: **the same classification decision keeps repeating** across multiple responsibilities. It relates to **Duplicate Code** and **Shotgun Surgery**, yet cannot be concluded merely by counting occurrences of the word `switch`. To pick the right refactoring, you must understand **what concept the type code represents**, which branches truly share one policy, which sites have distinct technical boundaries, and what behavior must be preserved.

This lesson focuses on the skill of **detecting and verifying repetition of a type code**, without advocating replacing every `switch` with classes. We will examine an illustrative case with three delivery types, map out branching sites, distinguish harmful repetition from legitimate dispatch, evaluate refactoring options, and verify compatibility with tests.

After this lesson, you can:

- Recognize type codes appearing in `switch` statements, `if/else` chains, ternary operators, lookup-table configs, and `instanceof` branches.
- Build a **type code × branching site matrix** to see where a new variant will touch.
- Distinguish **repetition of one business decision** from conditionals that merely happen to check the same value.
- Spot risks of **missed branches, implicit defaults, inconsistent rules, and reliance on unknown runtime values**.
- Weigh **policy lookup tables, Strategy/polymorphism, factories, Extract Function**, or **keeping a `switch` intentionally**.
- Protect behavior with **characterization tests, boundary tests, caller tests, variant completeness checks, and runtime contracts**.
- Evaluate effectiveness by change sites, readability, and policy ownership—not merely by counting remaining `switch` statements.

## 1. What Is a Type Code?

In this lesson, a **type code** is a data value used to **classify variants of the same concept**, not synonymous with TypeScript's `type` keyword or static data types.

Example:

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

type DeliveryChoice = {
  kind: DeliveryKind; // Type code of the delivery choice.
  weightGrams: number;
};
```

`kind` may be stored in a database, transmitted via JSON, appear in events, or exist as a union type at a TypeScript boundary. By itself it is not a code smell: when data must cross APIs or storage, **an explicit discriminator is normal and useful**.

The design smell forms when **every site wanting to do something with the delivery choice must inspect what `kind` is on its own** and copy a decision table or a slice of policy.

### Type Codes Can Hide in Many Forms

| Form | Example | How to spot |
| --- | --- | --- |
| `switch` | `switch (order.deliveryKind)` | Multiple `case` branches with the same value set |
| `if/else` chain | `if (kind === "EXPRESS") ...` | Multiple places comparing one discriminator |
| Ternary operator | `kind === "PICKUP" ? 0 : ...` | Classification decisions scattered inside expressions |
| Boolean flags | `isExpress`, `isPickup` | Possibly a type code split into flags; check for invalid combinations |
| Numeric codes / constants | `kind === 1`, `kind === 2` | Low-expressiveness values; map to domain concepts |
| `instanceof` / class checks | `if (payment instanceof CardPayment)` | Caller decides behavior based on object runtime type |
| Lookup tables in multiple places | `priceByKind[kind]`, `labelByKind[kind]` | No `switch`, yet the same decision table repeats across modules |
| Feature flags / statuses | `if (status === "PAID")` | May be valid branching; verify **same reason to change** |

**Do not overlook cases without `switch`.** Three maps `feeByKind`, `daysByKind`, and `labelByKind` in three separate files still risk missing `"SAME_DAY"` when a new delivery type is added.

## 2. When Are Repeated Conditionals a Problem?

Place two hypotheses side by side:

1. **One decision scattered:** the same concept `DeliveryKind` determines multiple attributes of *one delivery policy package*, yet each attribute is implemented separately. Adding a new variant can create **Shotgun Surgery**.
2. **Independent contracts reading one code:** pricing, display, authorization, or a workflow with different I/O ordering may have **different owners and change cadences**. Seeing the same `kind` is not enough to force them into a single class.

### Quick Litmus Test

| Question | Signal worth centralizing | Counter-evidence to look for |
| --- | --- | --- |
| Same set of variants? | `STANDARD/EXPRESS/PICKUP` reappear in many places | Two places intentionally use different lists |
| How many edits does one new variant cause? | Must touch multiple layers, files, and tests | Those edits genuinely belong to different external contracts |
| Who owns the decision table? | Nobody is accountable; each caller decides on its own | Multiple independent policies need separate owners |
| Do branches share boundary conditions? | Multiple places repeat the same validation/default | Policies differ by region, time, or tenant |
| Are there "false-safe" defaults? | Unknown values fall back to Standard in one place but error in another | Fallback is a documented compatibility requirement |
| Do callers interpret intent? | Everywhere builds names, prices, and timelines for the same option | Callers only do presentation/routing at their own boundary |
| Does changing one decision make others drift? | Bug history from forgetting to update a `case` | Two places are allowed to change independently |

**"One reason to change" heuristic:** if Product adds `"SAME_DAY"`, which places must the team check to ensure each delivery option has consistent fee, timeline, and description? If they live in disconnected modules with no single place controlling the variant catalog, that is a reason to re-examine boundaries.

## 3. Case Study: Three `switch` Statements on the Same `DeliveryKind`

Suppose the application has three options:

- **STANDARD:** base fee 2,000 cents, plus 300 cents per started kg; estimated time 4 days; label `"Standard delivery"`.
- **EXPRESS:** base fee 5,000 cents, plus 700 cents per started kg; estimated time 1 day; label `"Express delivery"`.
- **PICKUP:** store pickup, shipping fee 0, estimated time in the model is 0 days; label `"Store pickup"`.

These numbers are **illustrative rules**, not a real-world fee schedule or delivery SLA. Fees use cents in a specified currency, weight uses positive integer grams, and billable kg is rounded **up**. "0 days" in the example is just a value in a minimal model, not a substitute for real order-preparation time policies.

### 3.1. Before Refactoring: Each Site Reads the Type Code Independently

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

function assertNever(value: never): never {
  throw new Error("Unsupported delivery kind: " + String(value));
}

function quoteDeliveryFeeCents(
  kind: DeliveryKind,
  weightGrams: number
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const startedKg = Math.ceil(weightGrams / 1_000);
  switch (kind) {
    case "STANDARD": return 2_000 + 300 * startedKg;
    case "EXPRESS": return 5_000 + 700 * startedKg;
    case "PICKUP": return 0;
    default: return assertNever(kind);
  }
}

function deliveryEtaDays(kind: DeliveryKind): number {
  switch (kind) {
    case "STANDARD": return 4;
    case "EXPRESS": return 1;
    case "PICKUP": return 0;
    default: return assertNever(kind);
  }
}

function deliveryLabel(kind: DeliveryKind): string {
  switch (kind) {
    case "STANDARD": return "Standard delivery";
    case "EXPRESS": return "Express delivery";
    case "PICKUP": return "Store pickup";
    default: return assertNever(kind);
  }
}
```

The three individual `switch` statements **are all easy to understand**. The issue is that **the same variant catalog** must be maintained in three places; when `"SAME_DAY"` is added, who will remember to update all three?

`assertNever()` helps TypeScript catch a missing `case` **at compile time** if the `DeliveryKind` union grows and a branch is unhandled. Yet you cannot rely on it alone in a real system:

- TypeScript types are erased at runtime; JavaScript clients or JSON payloads can carry unknown codes.
- If an author replaces `default: return assertNever(kind)` with an arbitrary fallback, the compiler no longer forces adding a branch.
- Each `switch` can still be edited inconsistently: one place adds a new fee while another keeps an old label.
- There may be lookup tables, string literals, or policies in other packages not type-checked together.

### 3.2. Building a Branching Location Matrix

| Branching point | STANDARD | EXPRESS | PICKUP | When adding a new variant |
| --- | --- | --- | --- | --- |
| `quoteDeliveryFeeCents` | `2000 + 300×kg` | `5000 + 700×kg` | `0` | Needs fee schedule and tests |
| `deliveryEtaDays` | `4` | `1` | `0` | Needs ETA convention |
| `deliveryLabel` | `Standard delivery` | `Express delivery` | `Store pickup` | Needs display label |
| Delivery-type selector UI | Show option | Show option | Show option | Must confirm UI support |
| API/JSON boundary | Accept code | Accept code | Accept code | Consider client versions and validation |
| Persistence/event consumer | Store/read code | Store/read code | Store/read code | Check old consumers receiving new code |

**The matrix is a discovery tool**: it points out where code depends on the same type code and each site's responsibility—it does not demand stuffing UI, API, and storage into one class. Some places genuinely need branching at **boundaries**, while others duplicate domain policy.

### 3.3. When a Caller Combines Three Decisions

```ts
type DeliveryPreview = Readonly<{
  label: string;
  feeCents: number;
  etaDays: number;
}>;

function previewDeliveryChoice(
  kind: DeliveryKind,
  weightGrams: number
): DeliveryPreview {
  return {
    label: deliveryLabel(kind),
    feeCents: quoteDeliveryFeeCents(kind, weightGrams),
    etaDays: deliveryEtaDays(kind)
  };
}
```

The caller invokes three APIs yet **does not branch directly**; it merely composes a preview result. This is a place that already keeps intent clear. When refactoring, you do not necessarily need to change `previewDeliveryChoice`'s signature or move all UI logic into a policy object.

### 3.4. Contract Table Before Making Changes

| Input | Fee | ETA | Label |
| --- | ---: | ---: | --- |
| STANDARD, 1,000 g | 2,300 cents | 4 days | Standard delivery |
| STANDARD, 1,001 g | 2,600 cents | 4 days | Standard delivery |
| EXPRESS, 1,001 g | 6,400 cents | 1 day | Express delivery |
| PICKUP, 1,000 g | 0 cents | 0 days | Store pickup |
| PICKUP, 0 g | Error `Invalid shipping weight` | Calling ETA alone returns 0 | Calling label alone returns Store pickup |
| Unknown runtime code | Error `Unsupported delivery kind` after weight check | Error `Unsupported delivery kind` | Error `Unsupported delivery kind` |

**A detail very easily changed by accident:** `quoteDeliveryFeeCents("PICKUP", 0)` still **throws** because weight validation runs before the `switch`, even though PICKUP's fee is 0. This is concrete behavior to record before refactoring; if the business wants PICKUP to skip weight, that is a **rule change** and must be separated from consolidating branches.

## 4. Finding Repeated Conditionals in Real Code

Do not search only for the text `switch (`. A structured investigation is usually more effective:

1. **Identify the discriminator:** `deliveryKind`, `paymentType`, `channel`, `orderStatus`, `documentFormat`, or an equivalent flag.
2. **Find where it is read:** every `switch`, `if`, lookup table, label-generating helper, serializer, validation, workflow, and test.
3. **Group by intent:** pricing, business policy, display, integration, state, authorization; do not count two `switch` statements in the same function as two separate owners.
4. **Build the matrix:** each row is a decision site, each column is a variant; include defaults, throws, and behavior on missing/unknown codes.
5. **Check reasons to change:** adding a value touches which rows? Are there duplicated policies or just independent contracts?
6. **Cross-reference bugs/PRs/tests:** has adding a type ever missed updating UI, ETA, or validation?
7. **Choose a direction:** only after identifying policy ownership and boundaries that must retain dispatch.

### Source Search Is a Screening Step, Not a Conclusion

Examples of queries you can **refer to** in a repo using ripgrep:

```bash
rg 'deliveryKind|DeliveryKind' src test
rg 'switch\s*\(|case "STANDARD"|case "EXPRESS"|case "PICKUP"' src
rg 'kind\s*===|isExpress|isPickup|feeByKind|etaByKind' src test
```

Actual folder names, patterns, and project structures may differ; use your IDE's **Find References/call hierarchy** to verify callers. Search results can include sample code, comments, tests, generated code, or sites using the same string with **a different meaning**. Never treat every match as a code smell.

### Detecting by Behavior Instead of Just by Text

Sometimes modules use different names: `"NEXT_DAY"` in an old API maps to `"EXPRESS"` in the domain; or numeric code `2` in the DB corresponds to `"PICKUP"`. Counting literals alone will miss repeated decisions. Trace **mappings** and conversion contracts, especially when adding new type codes or deprecating old ones.

Conversely, `status === "PAID"` in a payment system and `status === "PAID"` in reconciliation data may share the spelling yet have different lifecycles and rules. Do not merge before confirming they are the same concept.

## 5. Refactoring Option: Consolidate the Decision Table Without Hiding Intent

In the example, all three value groups (`fee`, `eta`, `label`) are **attributes of the same delivery option** under the illustrative contract. We can centralize them in a **policy lookup** managed per `DeliveryKind`, keeping the existing API functions as the facade.

### 5.1. After Refactoring: One Policy Table for the Same Catalog

This is a **replacement version** for `quoteDeliveryFeeCents`, `deliveryEtaDays`, and `deliveryLabel` in Section 3.1; do not declare both versions with the same names in one scope.

```ts
type DeliveryKind = "STANDARD" | "EXPRESS" | "PICKUP";

type DeliveryPolicy = Readonly<{
  feeForStartedKgCents: (startedKg: number) => number;
  etaDays: number;
  label: string;
}>;

const DELIVERY_POLICIES: Record<DeliveryKind, DeliveryPolicy> = {
  STANDARD: {
    feeForStartedKgCents: kg => 2_000 + 300 * kg,
    etaDays: 4,
    label: "Standard delivery"
  },
  EXPRESS: {
    feeForStartedKgCents: kg => 5_000 + 700 * kg,
    etaDays: 1,
    label: "Express delivery"
  },
  PICKUP: {
    feeForStartedKgCents: _kg => 0,
    etaDays: 0,
    label: "Store pickup"
  }
};

function policyForDeliveryKind(kind: DeliveryKind): DeliveryPolicy {
  // Runtime may receive codes outside the TypeScript union.
  if (!Object.prototype.hasOwnProperty.call(
    DELIVERY_POLICIES, kind
  )) {
    throw new Error("Unsupported delivery kind: " + String(kind));
  }
  return DELIVERY_POLICIES[kind];
}

function quoteDeliveryFeeCents(
  kind: DeliveryKind,
  weightGrams: number
): number {
  if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
    throw new Error("Invalid shipping weight");
  }

  const startedKg = Math.ceil(weightGrams / 1_000);
  return policyForDeliveryKind(kind)
    .feeForStartedKgCents(startedKg);
}

function deliveryEtaDays(kind: DeliveryKind): number {
  return policyForDeliveryKind(kind).etaDays;
}

function deliveryLabel(kind: DeliveryKind): string {
  return policyForDeliveryKind(kind).label;
}
```

This design preserves key properties:

- **Centralized variant catalog** in `DELIVERY_POLICIES`, which can be reviewed when adding a new type.
- TypeScript `Record<DeliveryKind, DeliveryPolicy>` requires an entry for every valid union value at compile time within the same project.
- `policyForDeliveryKind` still checks **unknown codes at runtime**. JSON data and JavaScript callers are not protected by union types alone.
- `quoteDeliveryFeeCents`, `deliveryEtaDays`, and `deliveryLabel` retain **meaningful names and signatures** for callers.
- Weight validation runs **before** selecting the policy as in the old version; even PICKUP rejects 0 grams.
- `previewDeliveryChoice` in Section 3.3 can remain unchanged, as it composes three decisions without branching itself.

If `"SAME_DAY"` is added to the union, TypeScript will report a missing entry in `DELIVERY_POLICIES` (with appropriate type-checking tools). However, that **does not mean** HTTP clients, UI, warehouses, or queue consumers automatically support the new variant: those boundaries must still be inventoried and tested.

### 5.2. Before/After Diagram

```mermaid
flowchart LR
    subgraph BEFORE["Before: same type code decided in many places"]
      T1["DeliveryKind"] --> P1["switch: fee"]
      T1 --> P2["switch: ETA"]
      T1 --> P3["switch: label"]
    end
    subgraph AFTER["After: catalog policy in one place"]
      T2["DeliveryKind"] --> M["DELIVERY_POLICIES"]
      M --> P4["quoteDeliveryFeeCents"]
      M --> P5["deliveryEtaDays"]
      M --> P6["deliveryLabel"]
    end
```

**The focus is not reducing three `switch` statements to 0 at all costs.** The focus is **putting the variant list and synchronized information in an owned location**, so changes reveal all related consequences while keeping responsibilities separated at sensible boundaries.

### 5.3. When Is a Policy Table a Good Choice?

A data table or lookup fits when each variant has **a short, stable set of attributes or calculations**, such as fee, label, and ETA. If variants have separate workflows involving I/O, transactions, retry handling, and distinct states, an object full of callbacks doing everything can turn into complex configuration. In that case consider **Strategy, State, or separate use cases**, rather than just turning a `switch` into a function map.

Conversely, if there is only a single `switch` at one boundary and variants rarely change, keeping it can be **simpler** than one class/interface per `case`.

## 6. Polymorphism/Strategy: Appropriate When Variants Have Distinct Behavior

If each delivery type genuinely differs in how it **schedules, reserves slots, enforces limits, and quotes fees**, you can define an interface:

```ts
interface DeliveryStrategy {
  quoteFeeCents(weightGrams: number): number;
  estimateDays(): number;
  displayLabel(): string;
}

// Illustrative shape; implementations and factory must match
// actual policies of each delivery type.
function resolveDeliveryStrategy(
  kind: DeliveryKind
): DeliveryStrategy {
  throw new Error("Implement concrete strategy registry");
}
```

This snippet is an **API sketch**, not complete production code: `resolveDeliveryStrategy` is intentionally unimplemented, illustrating only the selection point. In a real system, strategies and a mapping factory must be implemented, testing each type and the missing-type path.

### Benefits

- Behaviors of **the same variant** can live close together if they change for the same reason.
- Callers operate through an interface instead of detailed `if` checks.
- When one variant has a different algorithm, you do not have to cram all logic into one giant `switch`.

### Trade-offs

- Can create many classes prematurely for a few constants, harder to read than a lookup table.
- An `ExpressStrategy` class that knows pricing policy, UI labels, authentication, and DB persistence can become a **Large Class**; not all responsibilities share the same lifecycle.
- You may still need a dispatch at **a boundary/factory** to select the strategy—that is **not a bug**, because it is an intentional conversion point.
- If variants are managed by plugins, changing a runtime registry needs validation, registration order, configuration error handling, and tests.

**Do not equate every branch with a need for inheritance.** Choose the smallest structure that expresses responsibilities accurately, protects behavior, and withstands real change.

## 7. When Should Branches on the Same Type Code Not Be Merged?

### 7.1. Same Type Code, Different Decision Owners

Suppose `DeliveryKind` is used in:

- **Pricing:** rules owned by the Pricing team.
- **ETA forecasting:** data from carriers and real-world conditions.
- **UI labels:** translations by locale and user experience.
- **Authorization:** which customer tiers are allowed to choose express delivery.
- **Fulfillment:** warehouse operations and dispatch workflows.

In the simplified example, putting price, ETA, and label into one table may make sense. But once ETA comes from an external service prediction, UI has localization, and pricing policy varies by tenant, forcing everything into `DeliveryPolicy` mixes **multiple reasons to change**.

An appropriate approach may be **a unified catalog of delivery types**, while separate policies are owned by context:

```text
DeliveryKind (code catalog)
├── PricingPolicy: price by kind + tenant/policy version
├── EtaEstimator: estimate by kind + zone/carrier
├── DeliveryCatalog: availability + product configuration
└── Presentation: localized labels by locale
```

Modules may still need some dispatch, yet **shared rules are not duplicated** and independent boundaries remain clear. "One type code" does not mean "one class must do everything".

### 7.2. State-Based Branches Are **State Transitions**, Not Just Lookups

For example, `OrderStatus` has `DRAFT`, `PAID`, `SHIPPED`, `CANCELLED`. `canCancel` and `applyPayment` may both inspect status, yet they must protect **the state transition contract**. Simply replacing them with an `allowedByStatus` table without modeling effects and errors can miss transition rules.

When states have a complex lifecycle, consider **State Pattern, a state machine, or a tested transition table**, and clarify where state/transactions are stored. Do not merge logic solely because both use `status`.

### 7.3. A `switch` at a Boundary Is Clear and Necessary

When reading an API payload:

```ts
function parseDeliveryKind(raw: string): DeliveryKind {
  switch (raw) {
    case "STANDARD":
    case "EXPRESS":
    case "PICKUP":
      return raw;
    default:
      throw new Error("Unsupported delivery kind: " + raw);
  }
}
```

This is **a dispatch/validation at an untrusted data boundary**. Keeping this `switch` can be clearer than an abstract registry. What is worth investigating is how many **business decisions** are scattered behind the boundary, not the existence of the `switch` at the boundary.

### 7.4. Two `if` Statements Look Alike but Have Different Semantics

`if (payment.type === "CARD")` in payment authorization and `if (refund.type === "CARD")` in reconciliation may look syntactically identical. Yet authorizing transactions and reconciling refunds may follow two different contracts. Verify **owner, boundary conditions, errors, side effects, and time of application** before sharing a policy.

## 8. Verifying with Characterization Tests and Exhaustiveness Checks

The first goal is **preserving known behavior** when moving from three `switch` statements to a registry. Do not merely check that the post-refactor policy table matches the new wrapper; both could be wrong together.

### 8.1. Testing a Behavior Table Independent of the Policy

Example using **Vitest**, runnable against **either the before or after version interchangeably**:

```ts
import { describe, expect, it } from "vitest";

const cases: ReadonlyArray<{
  kind: DeliveryKind;
  weightGrams: number;
  feeCents: number;
  etaDays: number;
  label: string;
}> = [
  {
    kind: "STANDARD",
    weightGrams: 1000,
    feeCents: 2300,
    etaDays: 4,
    label: "Standard delivery"
  },
  {
    kind: "STANDARD",
    weightGrams: 1001,
    feeCents: 2600,
    etaDays: 4,
    label: "Standard delivery"
  },
  {
    kind: "EXPRESS",
    weightGrams: 1001,
    feeCents: 6400,
    etaDays: 1,
    label: "Express delivery"
  },
  {
    kind: "PICKUP",
    weightGrams: 1000,
    feeCents: 0,
    etaDays: 0,
    label: "Store pickup"
  }
];

describe("delivery kind behavior contract", () => {
  it.each(cases)(
    "$kind at $weightGrams grams keeps the same contract",
    ({ kind, weightGrams, feeCents, etaDays, label }) => {
      expect(quoteDeliveryFeeCents(kind, weightGrams)).toBe(feeCents);
      expect(deliveryEtaDays(kind)).toBe(etaDays);
      expect(deliveryLabel(kind)).toBe(label);
    }
  );
});
```

Test data supplies **independent expected outcomes**, not deriving `expectedFee` from the registry under test. It catches swapped Standard/Express pricing, rounding bugs at 1,001 grams, and missing Pickup labels.

### 8.2. Checking Errors and Boundary Conditions

```ts
describe("delivery kind exceptional behavior", () => {
  it.each([0, -1, 1.5, Number.NaN])(
    "rejects invalid weight: %s",
    weightGrams => {
      expect(() => quoteDeliveryFeeCents("STANDARD", weightGrams))
        .toThrow("Invalid shipping weight");
    }
  );

  it("PICKUP still validates weight per legacy contract", () => {
    expect(() => quoteDeliveryFeeCents("PICKUP", 0))
      .toThrow("Invalid shipping weight");
  });

  it("unknown code at runtime must fail explicitly", () => {
    const unsupported = "OVERNIGHT" as DeliveryKind;

    expect(() => deliveryEtaDays(unsupported))
      .toThrow("Unsupported delivery kind");
    expect(() => deliveryLabel(unsupported))
      .toThrow("Unsupported delivery kind");
    expect(() => quoteDeliveryFeeCents(unsupported, 1000))
      .toThrow("Unsupported delivery kind");
  });
});
```

`as DeliveryKind` in tests intentionally simulates **un-type-checked data from an external boundary**; it is not advice to cast arbitrarily in production. In real code, parse/validate untrusted input before entering the domain.

### 8.3. Testing at Callers to Catch Wrong Selection

```ts
describe("delivery preview", () => {
  it("displays Express configuration accurately", () => {
    expect(previewDeliveryChoice("EXPRESS", 1001)).toEqual({
      label: "Express delivery",
      feeCents: 6400,
      etaDays: 1
    });
  });
});
```

Tests for individual policies do not prove **use cases choose the right delivery kind**. Test mappings from user selections, commands, APIs, or orders to `DeliveryKind`, especially when aliases and client versions exist.

### 8.4. Compile-Time Exhaustiveness Differs from Runtime Validation

In the `switch` version, `assertNever(kind)` lets the compiler report errors when a union value is added without a `case`. In the registry version, `Record<DeliveryKind, DeliveryPolicy>` forces defining every entry at the declaration site. However:

- It only catches sites **participating in the same type-check project**; separate consumer packages may lag behind.
- It does not guarantee values in the registry are **business-correct**; tests remain necessary.
- It does not prevent JSON, databases, or message queues from injecting unknown codes at runtime.
- It does not guarantee every **policy in other modules** has added the variant.
- If using `Partial<Record<...>>`, type casts, or defaults returning Standard, the compiler may not detect missing branches as expected.

For multi-client systems, use **contract tests** and version compatibility plans, not just `tsc --noEmit`.

### 8.5. When Branches Have Side Effects

If the type code decides **which gateway to call, whether to send email, transactions, or retries**, also test:

| Aspect | Potential bug when merging branches | Safeguard |
| --- | --- | --- |
| **`await` ordering** | Emitting events before saving or dropping `await` | Fakes recording traces and controllable Promises |
| **Call count** | Factory re-creates dependencies/gateways multiple times | Spies verifying call counts |
| **Exceptions** | One branch's error is swallowed or mapped to the wrong type | Test every failure path |
| **Transactions** | Logic moved outside commit/rollback scope | Integration tests with real transactions |
| **Tenant data** | Global registry holds per-user state | Stateless policies or proper scoping; parallel tests |
| **Idempotency** | Unintended retry produces duplicate side effects | Idempotency and retry contract tests |
| **Default values** | Unknown code silently shifts from throw to Standard | Runtime unknown and legacy consumer tests |

A refactoring that removes `switch` does not prove side effects were preserved. **A policy registry holding pure functions** like the fee-quoting case is usually safer and easier to test than stuffing whole workflows into callbacks.

## 9. Identifying Repetition via Change History and Metrics

Certain metrics help prioritize investigation, yet **there is no absolute threshold** to conclude Repeated Conditionals.

| Signal | What does it suggest? | Limitation |
| --- | --- | --- |
| Number of sites checking `DeliveryKind` | Branching spread of a type code | May include valid technical boundaries |
| Repeated `case` sets | Variants must be maintained in many places | Two branches may belong to independent policies |
| Files edited when adding one variant | Risk of Shotgun Surgery | API/UI/DB may have legitimate reasons to change |
| "Added a new type, forgot one place" bugs | Direct evidence of dispersion | Does not prove polymorphism is the solution |
| Lint/compile missing-`case` errors | Evidence that type exhaustiveness helps | Does not validate business logic or runtime |
| Inconsistent defaults | Risk of fallbacks producing wrong results | Some places need intentional defaults |
| Review time when changing type codes | Difficulty inventorying impact | Also depends on test/documentation quality |
| Policy/class count after splitting | Cost of new abstraction | More classes do not inherently mean good/bad design |

Try two hypothetical changes:

1. **Add `SAME_DAY`:** is it clear where fee, ETA, label, availability, serializer, and client contracts are defined? Can you add one policy entry and update necessary boundaries, or must you still hunt down unowned branches?
2. **Change only the Express price:** are only Pricing policy and fee tests affected, or must label/ETA modules also change? If a shared policy forces independent responsibilities to edit in lockstep, you may have over-merged.

A good outcome is **an inventoryable variant catalog, owned policies, and independent responsibilities changing independently**—not "zero `switch` statements left".

## 10. Practical Workflow: Detect First, Decide Second

```mermaid
flowchart TD
    A["Observe a type code / discriminator"] --> B["Find all conditionals and lookups on the code"]
    B --> C["Build location × variant matrix"]
    C --> D["Inspect contracts, callers, errors, defaults"]
    D --> E{"Do multiple places own the same decision?"}
    E -- "No" --> F["Keep needed dispatches; document boundaries"]
    E -- "Unclear" --> G["Check PR/bug history, tests, and owners"]
    G --> D
    E -- "Yes" --> H["Write characterization and caller tests"]
    H --> I["Choose policy table, strategy, or factory"]
    I --> J["Migrate callers incrementally and verify runtime"]
    J --> K{"Behavior correct and easier to change?"}
    K -- "Not yet" --> L["Revisit boundaries / pick simpler option"]
    L --> I
    K -- "Yes" --> M["Remove duplicate branches, update docs and tests"]
```

### Step 1 — Find Type Codes Causing Widespread Changes

Prioritize types where the team frequently adds variants or has suffered missed-`case` bugs. Do not reflexively replace a single short `switch` with clear requirements.

### Step 2 — Draw the Decision Matrix

Record branching locations, variant lists, outputs, errors/defaults, and owners. Mark which branches run at **boundaries** and which are **domain rules**. Do not treat three identically named types as sufficient proof.

### Step 3 — Confirm Semantics with Tests and Rules

Check input types, units, historical data, error states, and boundary cases. Write tests with independent expected results, especially when branches handle pricing/money or authorization.

### Step 4 — Pick the Smallest Abstraction

- **Lookup table** for pure attribute/value tables.
- **Strategy/polymorphism** when variants have different algorithms and one interface is useful.
- **Factory** at the boundary converting type codes into objects/policies.
- **State machine** if the type code represents states with transition rules.
- **Keep a switch intentionally** when it is a clear, testable dispatch without duplicated responsibility.

### Step 5 — Keep APIs and Usage Paths Readable

In the case study, keep `quoteDeliveryFeeCents`, `deliveryEtaDays`, `deliveryLabel`, and `previewDeliveryChoice`, changing only how they fetch the policy. Do not force every caller to import `DELIVERY_POLICIES` and compute prices itself, as that scatters the decision back across callers.

### Step 6 — Verify All Variants and Dependent Paths

Run static/runtime tests, caller tests, unknown-data checks, migrations, and out-of-repo consumers when applicable. For workflows with I/O, verify side-effect traces and failure paths.

### Step 7 — Re-measure Change Impact

After refactoring, try adding a variant or changing one variant's price on a trial branch/design review: can the team locate everything that needs changing? Did it produce oversized policy classes, circular dependencies, or hard-to-follow callbacks? If so, refine the model instead of defending a new abstraction just because it is written.

## 11. Common Refactoring Mistakes

### 11.1. Replacing Three `switch` Statements with Three Separate Tables

```ts
const feeByKind = { STANDARD: 2300, EXPRESS: 5700, PICKUP: 0 };
const etaByKind = { STANDARD: 4, EXPRESS: 1, PICKUP: 0 };
const labelByKind = {
  STANDARD: "Standard delivery",
  EXPRESS: "Express delivery",
  PICKUP: "Store pickup"
};
```

The code is shorter, yet **the same variant catalog still sits in three independent objects**. That can be perfectly sensible when each table has a separate owner; however, if the goal was centralizing one shared policy package, the risk of missed updates remains unresolved. Moreover, this `feeByKind` table is only for **one assumed weight**, so it does not directly replace the weight-based fee formula in the example.

### 11.2. Defaulting to Standard for Every Unknown Code

```ts
function unsafeKindFallback(raw: string): DeliveryKind {
  return raw === "EXPRESS" ? "EXPRESS" : "STANDARD";
}
```

When `"PICKUP"`, `"SAME_DAY"`, or an unknown code arrives, the program silently substitutes Standard. Unless fallback is an explicit, tested contract, this is a source of bugs. At untrusted data boundaries, usually parse and raise a clear error or enforce approved compatibility rules.

### 11.3. A Strategy Knowing Too Many Responsibilities

An `ExpressEverythingStrategy` that calculates pricing, queries inventory, sends emails, decides auth, serializes events, and calls gateways easily becomes a **Large Class**. Group behaviors that share **the same reason to change**; keep cross-cutting infrastructure and independent rules in their proper places.

### 11.4. Stateless Policy Turned into a Request-Mutable Singleton

```ts
// Anti-pattern: current tenant state should not live in
// a process-wide shared policy.
const expressPolicyState = { currentTenantId: "" };
```

If a singleton policy serves concurrent requests, tenant/user data leaks across requests. The static `Record<DeliveryKind, DeliveryPolicy>` table in the example holds only pure functions and fixed data; if real pricing depends on tenant or policy version, pass input/context explicitly or use properly scoped dependencies. Do not cure Repeated Conditionals with new **Global Data**.

### 11.5. Treating UI Labels as Permanent Domain Rules

`label: "Express delivery"` was grouped into the illustrative table, yet once the product supports multiple locales or A/B copywriting, labels may belong to presentation policy. Reclassify according to reason to change; do not use a small example to conclude every system must place translations in domain objects.

### 11.6. Ignoring Places Outside the Same Source Code

Adding `"SAME_DAY"` to a TypeScript union does not make old mobile apps, independent workers, Java APIs, data warehouses, or other dashboards understand the new code. Check versioning, compatibility, contracts/schemas, and unknown-data handling in consumers. Do not count `switch` statements in one repo alone and declare all risk eliminated.

### 11.7. Refactoring Simultaneously with Changing Business Rules

If while consolidating the fee table you also conveniently let PICKUP pass `weight=0`, change EXPRESS ETA from 1 to 2, or add a remote-area fee, before/after tests no longer share the same contract. Separate **behavior-preserving refactoring** from **intentional policy changes** to ease code review and bug attribution.

## 12. Applied Exercises

### Exercise A — Find All Branches for the Same Type Code

A system has `PaymentKind = "CARD" | "BANK" | "WALLET"`. You observe:

- `calculateFee()` branches on `PaymentKind`.
- `displayPaymentLabel()` branches on `PaymentKind`.
- `validatePaymentData()` branches on `PaymentKind`.
- `processPayment()` also branches on `PaymentKind` to call a gateway.

Build a four-row matrix and answer: which decisions can share an owner, and which have reasons to stay separate?

*Hint:* Matching type codes alone is not enough to merge. Fees, validation, labels, and gateways may be governed by different policies. Look for shared invariants, ownership, sensitive data, and error contracts; keeping a factory at the boundary may make sense.

### Exercise B — Adding a Variant While Default Hides Errors

An enum adds `"SAME_DAY"`. The fee function is updated, yet `deliveryEtaDays` has `default: return 4`, causing same-day to display four days. Why did TypeScript not catch the missing branch? How would you fix and test it?

*Hint:* A generic default prevents the compiler from detecting a missing `case`. Use exhaustiveness checking or an appropriately typed registry, remove non-contract fallbacks, and test `SAME_DAY` expectations at callers too.

### Exercise C — Should Three `switch` Statements Always Be Merged?

`quoteDeliveryFeeCents`, `deliveryLabel`, and `authorizeDeliveryKind` all switch. Pricing depends on tenant and rate-table version; label depends on locale; authorize depends on account permissions. Should you create a `DeliveryAllPurposeStrategy`?

*Hint:** Not by default. You may need a unified catalog/type code, yet the three policies have different owners, dependencies, and lifecycles. Consider reducing duplication of **the variant catalog** while keeping responsibilities independent.

### Exercise D — Accuracy on Weight Boundaries

A PR replaces three switches with `DeliveryPolicy`. Tests only check `weight=1000`. The developer uses `Math.round(weight/1000)` instead of `Math.ceil`, and tests still pass. What tests would you add?

*Hint:* Add 1,001 g to distinguish rounding; verify exact fee results, errors for weight=0, negative/fractional values, and PICKUP which is validated under the legacy contract.

### Exercise E — When a `switch` Is Valid

An API parser has exactly one `switch` converting JSON codes into `DeliveryKind`; the domain already uses a policy registry with no duplicated branching. Should you replace the parser with a three-class hierarchy just to eliminate `switch`?

*Hint:* Unnecessary. Explicit dispatch/validation at a boundary is a valid design. Only build complex abstractions when there are concrete benefits for contracts, testing, and modifiability.

### Exercise F — Same Condition, Different Semantics

In Billing, `if (status === "PAID")` decides refund eligibility. In Reporting, `if (status === "PAID")` decides revenue recognition under a different cut-off. Should they be merged into `isPaid()` and shared?

*Hint:* No evidence yet. Check cut-off times, rollbacks, refunds, accounting rules, and owners. Two places may read status yet enforce **different domain conditions**. An overly generic helper can mask contract divergence.

### Exercise G — Testing the Registry Alone Is Not Enough

`Record<DeliveryKind, DeliveryPolicy>` has all three entries and type-checks cleanly. Yet when the UI selects EXPRESS, it still sends `"STANDARD"` to the API. Why did the compiler not catch it? Where must tests be added?

*Hint:* The compiler only checks structure, not that the mapping from UI selection to domain code is right. Add caller, adapter, and contract integration tests; use independent rule expectations rather than comparing two values produced by the same registry.

### Repeated Conditionals Investigation Worksheet Template

```text
Type code:                DeliveryKind
Values:                   STANDARD / EXPRESS / PICKUP
Source and contracts:     API, domain union, persistence
Branching sites:          quoteDeliveryFeeCents, deliveryEtaDays, deliveryLabel
Variant selection site:   Checkout UI / API adapter
Repeated behavior:        Same delivery option decision table
Boundary values:          1000/1001 g, PICKUP weight=0
Unknown runtime behavior: Unsupported delivery kind
Change risk:              Adding a type but missing fee/ETA/label
Owner:                    Use case delivery policy
Counter-evidence:         Could fee/ETA/label have different owners long-term?
Candidate refactoring:    Typed policy lookup, keep named APIs
Tests:                    Per-kind matrix, errors, callers, runtime unknown
Do not merge:             Auth, transaction, UI localization if independent
Success criteria:         Controlled catalog, clear caller intent
```

## Key Takeaways

**Repeated Conditionals deserves attention when the same type code repeatedly forces multiple places to decide the same concept independently.** Detect `switch`, `if/else`, ternaries, lookup tables, and class checks alike; then build a **variant × location** matrix, comparing reasons to change, defaults, errors, and owners. If a scattered policy truly exists, centralize the catalog and related behavior with a **lookup table, Strategy, factory, or appropriate model**, keep APIs/callers clear, and test every variant. If multiple places read one code yet have **independent responsibilities or are valid boundaries**, do not merge mechanically. The goal is reducing missed updates and Shotgun Surgery **without obscuring business rules or changing behavior unintentionally**.

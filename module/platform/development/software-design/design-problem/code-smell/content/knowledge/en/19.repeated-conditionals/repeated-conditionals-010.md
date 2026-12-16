# Avoiding Creating Hierarchies Just to Eliminate the `switch` Keyword

**Repeated Conditionals** is a signal worth investigating when multiple places in a system branch on a type, status, or value set: every time a variant is added, developers must find and update many `if/else` or `switch` blocks. What makes maintenance hard is **scattered knowledge about the variants**, not the `switch` keyword itself.

A common reaction is creating an abstract superclass and adding one subclass per `case` to be "more object-oriented." Sometimes that is right, yet it can also turn three simple data branches into a crowd of unnecessary classes, factories, interfaces, and dependencies. **Deleting `switch` from a file does not prove the design improved.**

In the **Repeated Conditionals** chapter of the Code Smell module, we learn to identify reasons to change, responsibilities, and contracts across variants, compare solutions at the right level, and verify with tests. This thinking connects directly to Duplicate Code, Large Class, Feature Envy, and Shotgun Surgery: a business change should affect places with clear responsibilities, rather than being forced across many modules merely due to syntactic layout.

After this lesson, you can:

- Distinguish a legitimate `switch` from repeated branches scattering rules.
- Identify **what varies**: a few config values, a pure calculation, a business workflow, or algorithms with separate dependencies.
- Choose among an exhaustive `switch`, lookup tables, pure functions, discriminated unions, composition/Strategy, or polymorphism.
- Explain why an inheritance hierarchy created just to "eliminate `switch`" can be **Speculative Generality** or **Lazy Class**.
- Verify before/after behavior at boundaries, invalid inputs, and public contracts.

## 1. Where Is the Smell: `switch` or Scattered Knowledge?

A simple `switch` can be direct and easy to test:

```ts
type JobStatus = "queued" | "running" | "completed";

function statusLabel(status: JobStatus): string {
  switch (status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "completed":
      return "Completed";
  }
}
```

This function is short, clear in intent, stateless, and needs no three classes just to return three strings. With the union type here, TypeScript tracks handled cases. If the system receives unvalidated JSON data, you must still **parse and validate at runtime**; declaring `JobStatus` does not constrain network strings by itself.

The larger problem is when multiple places enumerate the same value set **for the same business reason**:

```ts
// Module A: calculates fee by delivery method.
switch (method) { /* pickup / standard / express */ }

// Module B: estimates time by the same delivery method.
switch (method) { /* pickup / standard / express */ }

// Module C: picks label by the same delivery method.
switch (method) { /* pickup / standard / express */ }
```

When adding a new method, the team can forget to update one of the three sites, leaving fees right while time or labels are wrong. That signals **Repeated Switches** and may entail **Shotgun Surgery**. Still, if all three merely read fixed data, creating three subclasses does not necessarily help. A lookup table can describe differences more concisely and check exhaustiveness more effectively.

| Observation | What else to ask? | Cautious conclusion |
| --- | --- | --- |
| One `switch` at a system entry boundary | Does it consolidate variant selection in one place? | Can be very reasonable |
| Many `switch`es on the same enum | Do branches share one rule or just data type? | Investigate reasons to change |
| Each `case` only returns constants | Can it be described as data? | A lookup table usually suffices |
| Each `case` calls I/O, algorithms, and different dependencies | Do variants have own responsibilities needing separate tests? | Consider Strategy/composition |
| Hierarchy exists, many subclasses only return getters | Do subclasses have real independent behavior or contracts? | Likely over-abstraction |
| One `switch` handles events with union states | Does it show all cases right at orchestration? | Keeping `switch` can be clearer than polymorphism |

**Key criterion:** do changes with the same meaning require edits in many places; does a new boundary lower comprehension, testing, and rule-change costs without introducing new coupling?

## 2. Example Contract: Three Delivery Methods

We build a simple TypeScript checkout slice. The system supports:

| Method | Code | Base fee | Ready in | Free when |
| --- | --- | ---: | ---: | --- |
| Store pickup | `pickup` | 0 VND | 0 days | Always free |
| Standard delivery | `standard` | 25,000 VND | 3 days | Subtotal from 300,000 VND |
| Express delivery | `express` | 50,000 VND | 1 day | Not applicable |

`leadTimeDays` here is **an estimated day count by lesson convention**, not a delivery commitment or calendar-date addition. For `pickup`, 0 expresses "ready for same-day pickup" under a simplified assumption. Real systems must consider opening hours, zones, holidays, and SLAs.

Agreed contract for the example:

1. `subtotalVnd` is a non-negative integer within JavaScript's safe integer range; unit is **VND**.
2. `standard` becomes free at **300,000 VND or above**, not strictly greater than threshold.
3. `pickup` is always 0 VND; `express` remains 50,000 VND even for high subtotals.
4. Fee, label, and estimated days do not change based on prior calls.
5. Unsupported method types must be rejected at **the input-receiving boundary**, never silently falling back to a default.
6. Refactoring may change only **code organization**; known fees, labels, estimated days, subtotal exceptions, and output formats must be preserved.

Money and time conventions can differ in real products. Do not treat 25,000, 50,000, or 300,000 as universal rules.

Shared types and helpers used throughout:

```ts
type ShippingMethod = "pickup" | "standard" | "express";

type ShippingQuote = Readonly<{
  method: ShippingMethod;
  feeVnd: number;
  leadTimeDays: number;
  label: string;
}>;

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_SHIPPING_METHOD");
}

function parseShippingMethod(raw: unknown): ShippingMethod {
  if (raw === "pickup" || raw === "standard" || raw === "express") {
    return raw;
  }
  throw new Error("UNSUPPORTED_SHIPPING_METHOD");
}
```

`parseShippingMethod` validates data at runtime, e.g., from HTTP, messages, or JSON. `assertNever` is used where branching over **an already-valid union**; if `"same-day"` is later added to the type without handling it in a `switch`, the compiler catches the `assertNever` path no longer receiving `never`. These are **two distinct purposes**: compile-time type checking and runtime validation of untrusted data.

## 3. Before Refactoring: The Same Three Cases Appear Across Functions

The initial version uses `switch` to select fee, lead time, and display name:

```ts
function shippingFeeBefore(
  method: ShippingMethod,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return subtotalVnd >= 300_000 ? 0 : 25_000;
    case "express":
      return 50_000;
    default:
      return assertNever(method);
  }
}

function leadTimeBefore(method: ShippingMethod): number {
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return 3;
    case "express":
      return 1;
    default:
      return assertNever(method);
  }
}

function shippingLabelBefore(method: ShippingMethod): string {
  switch (method) {
    case "pickup":
      return "Store pickup";
    case "standard":
      return "Standard delivery";
    case "express":
      return "Express delivery";
    default:
      return assertNever(method);
  }
}

function quoteShippingBefore(
  method: ShippingMethod,
  subtotalVnd: number
): ShippingQuote {
  return {
    method,
    feeVnd: shippingFeeBefore(method, subtotalVnd),
    leadTimeDays: leadTimeBefore(method),
    label: shippingLabelBefore(method),
  };
}
```

Call-site example:

```ts
const method = parseShippingMethod("standard");
console.log(quoteShippingBefore(method, 299_999));
// {
//   method: "standard",
//   feeVnd: 25000,
//   leadTimeDays: 3,
//   label: "Standard delivery"
// }

console.log(quoteShippingBefore("standard", 300_000).feeVnd);
// 0
```

**Accurate diagnosis:** there is no evidence the initial code calculates wrong prices. It checks subtotal and handles all three cases. What deserves attention is **knowledge structure**: whoever adds a new method must remember to update three functions. If these values are always specified together in one product catalog, they are scattered.

Distinguish this from another scenario: if `shippingFeeBefore` is owned by finance, `leadTimeBefore` is updated by an independent logistics system, and `shippingLabelBefore` is managed by localization, **putting all three into one shared table** couples unrelated reasons to change. Read real requirements and responsibilities before merging.

## 4. Counter-Example: Three Subclasses Just to Avoid Writing `switch`

A hasty refactoring might introduce a base class, three subclasses, and a factory. Each subclass returns a few constants or a short expression:

```ts
abstract class ShippingMethodBase {
  abstract readonly method: ShippingMethod;
  abstract readonly label: string;
  abstract readonly leadTimeDays: number;
  abstract feeVnd(subtotalVnd: number): number;

  quote(subtotalVnd: number): ShippingQuote {
    return {
      method: this.method,
      feeVnd: this.feeVnd(subtotalVnd),
      leadTimeDays: this.leadTimeDays,
      label: this.label,
    };
  }
}

class PickupShipping extends ShippingMethodBase {
  readonly method = "pickup" as const;
  readonly label = "Store pickup";
  readonly leadTimeDays = 0;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return 0;
  }
}

class StandardShipping extends ShippingMethodBase {
  readonly method = "standard" as const;
  readonly label = "Standard delivery";
  readonly leadTimeDays = 3;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return subtotalVnd >= 300_000 ? 0 : 25_000;
  }
}

class ExpressShipping extends ShippingMethodBase {
  readonly method = "express" as const;
  readonly label = "Express delivery";
  readonly leadTimeDays = 1;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return 50_000;
  }
}

function createShippingObject(
  method: ShippingMethod
): ShippingMethodBase {
  switch (method) {
    case "pickup":
      return new PickupShipping();
    case "standard":
      return new StandardShipping();
    case "express":
      return new ExpressShipping();
    default:
      return assertNever(method);
  }
}
```

This option can yield the right **numeric results**, yet in exchange:

1. Three new classes carry a few constants, one short formula, and lots of boilerplate; mostly lacking state, identity, or independent lifecycles.
2. A factory is needed to turn input `ShippingMethod` into an object. **The `switch` did not vanish**; it merely moved to the instantiation boundary.
3. Adding a delivery type requires adding a class, registering in the factory, updating types, and updating tests. Files and dependency layers grow while actual differences are just config values.
4. A subclass can override `quote` and bypass expected base checks; substitutability requires extra protection.
5. Readers must open multiple classes to view a policy table that previously fit on one screen.

This is **not proof that inheritance is always wrong**. If delivery types are genuinely different algorithms with separate dependencies, manage part of their own lifecycle, and are used through a stable contract, Strategy objects or subtypes can help. Yet under the current contract, building a hierarchy solely to dodge the word `switch` makes design cost exceed proven benefit.

A useful criterion is **behavioral substitutability** (*Liskov Substitution Principle*): can any subclass be used wherever `ShippingMethodBase` is expected without weakening shared commitments like subtotal validation, non-negative results, and contract formatting? Identical signatures do not guarantee those automatically.

## 5. Better Option: Configuration Table and Shared Function

Because differences among `pickup`, `standard`, and `express` lie solely in **policy parameters published together**, we place them in a clearly typed table while keeping the calculation formula in a shared function.

```ts
type ShippingConfig = Readonly<{
  label: string;
  leadTimeDays: number;
  baseFeeVnd: number;
  freeFromSubtotalVnd: number | null;
}>;

const SHIPPING_CONFIG = {
  pickup: {
    label: "Store pickup",
    leadTimeDays: 0,
    baseFeeVnd: 0,
    freeFromSubtotalVnd: null,
  },
  standard: {
    label: "Standard delivery",
    leadTimeDays: 3,
    baseFeeVnd: 25_000,
    freeFromSubtotalVnd: 300_000,
  },
  express: {
    label: "Express delivery",
    leadTimeDays: 1,
    baseFeeVnd: 50_000,
    freeFromSubtotalVnd: null,
  },
} as const satisfies Record<ShippingMethod, ShippingConfig>;

function shippingConfig(method: ShippingMethod): ShippingConfig {
  return SHIPPING_CONFIG[method];
}

function shippingFeeAfter(
  method: ShippingMethod,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  const config = shippingConfig(method);

  if (
    config.freeFromSubtotalVnd !== null &&
    subtotalVnd >= config.freeFromSubtotalVnd
  ) {
    return 0;
  }
  return config.baseFeeVnd;
}

function leadTimeAfter(method: ShippingMethod): number {
  return shippingConfig(method).leadTimeDays;
}

function shippingLabelAfter(method: ShippingMethod): string {
  return shippingConfig(method).label;
}

function quoteShippingAfter(
  method: ShippingMethod,
  subtotalVnd: number
): ShippingQuote {
  return {
    method,
    feeVnd: shippingFeeAfter(method, subtotalVnd),
    leadTimeDays: leadTimeAfter(method),
    label: shippingLabelAfter(method),
  };
}
```

Example calls:

```ts
console.log(quoteShippingAfter("standard", 299_999));
// { method: "standard", feeVnd: 25000,
//   leadTimeDays: 3, label: "Standard delivery" }

console.log(quoteShippingAfter("standard", 300_000).feeVnd); // 0
console.log(quoteShippingAfter("express", 900_000).feeVnd);  // 50000
console.log(quoteShippingAfter("pickup", 0).feeVnd);        // 0
```

**Concrete advantages:**

- Each row holds **all attributes belonging to one method** and can be cross-checked directly against product requirements.
- One function owns the "free if threshold met" policy; no need to copy the conditional into every class.
- `Record<ShippingMethod, ShippingConfig>` combined with `satisfies` lets TypeScript verify the table covers all keys of the union type. Adding a value to `ShippingMethod` without updating the table triggers a compiler error.
- Avoids creating objects and a hierarchy just to calculate a flat fee.
- Preserves signatures of `shippingFee...`, `leadTime...`, and `shippingLabel...` in a way directly comparable to the legacy version.

**Limitation:** `as const` and `satisfies` protect declarations at the TypeScript level, not making values immutable at JavaScript runtime. If a table is a shared mutable resource or exported for many places to modify, design explicit ownership, config updates, validation, and snapshots. In the example, the table is a **module-internal constant** with no need for runtime mutation.

### Why Could You Not Also Just Use One `if (method === "standard")`?

You certainly can, if the rule only has one readable exception and is not duplicated. A table is not an absolute optimum. The benefit of the table here comes from **centralizing three parameters specified together** and limiting how many places enumerate all methods.

If delivery time must be fetched from a real-time logistics system and labels translated per locale, forcing both into a static fee table would be wrong. Splitting APIs by data source/lifetime is better then; having some methods keep a `switch` is not a problem in itself.

## 6. Keeping `switch` When It Expresses One Clear Decision

A `switch` at a **composition root** (where implementations are selected or wired) is usually clear. For example, a service using multiple separately configured providers can pick an adapter after validating the method:

```ts
interface ShippingGateway {
  createShipment(orderId: string): Promise<string>;
}

type ShippingGateways = Readonly<{
  standard: ShippingGateway;
  express: ShippingGateway;
}>;

function selectGateway(
  method: ShippingMethod,
  gateways: ShippingGateways
): ShippingGateway | null {
  switch (method) {
    case "pickup":
      return null; // Store pickup does not call a carrier.
    case "standard":
      return gateways.standard;
    case "express":
      return gateways.express;
    default:
      return assertNever(method);
  }
}
```

This `switch` selects a **concrete dependency at a single boundary**. It does not duplicate algorithms across three places; the meaning that `pickup` has no gateway is stated directly. Replacing it with three subclasses just to delete the keyword would not make the flow clearer.

A `switch` also shines with **discriminated unions**, where each case has its own payload shape:

```ts
type ShippingEvent =
  | { type: "shipment-created"; trackingId: string }
  | { type: "shipment-delivered"; deliveredAtMs: number }
  | { type: "pickup-ready"; storeId: string };

function eventSummary(event: ShippingEvent): string {
  switch (event.type) {
    case "shipment-created":
      return "Created shipment " + event.trackingId;
    case "shipment-delivered":
      return "Delivered at " + event.deliveredAtMs;
    case "pickup-ready":
      return "Ready for pickup at store " + event.storeId;
    default:
      return assertNever(event);
  }
}
```

In each branch, TypeScript narrows to the exact event shape. Putting them into a hierarchy just to avoid one `switch` removes the ability to read the entire event protocol in one place. Only if each event type later develops large behavior, distinct dependencies, or independent execution needs should you re-evaluate.

## 7. When Do Composition or Strategy Create Real Value?

Suppose requirements change: shipping fees are no longer fixed. `standard` and `express` must call a carrier API, with authentication, network errors, and retries at the integration layer; `pickup` still sends no requests to providers. Now **variation is no longer just a few constants**. Establishing a contract for swappable behavior begins to pay off.

A composition-based design:

```ts
type Shipment = Readonly<{
  orderId: string;
  weightGrams: number;
  destinationCode: string;
}>;

interface RateQuoteStrategy {
  quoteVnd(shipment: Shipment): Promise<number>;
}

interface CourierRatePort {
  requestRateVnd(
    service: "standard" | "express",
    shipment: Shipment
  ): Promise<number>;
}

function requireShipment(shipment: Shipment): void {
  if (shipment.orderId.trim().length === 0 ||
      shipment.destinationCode.trim().length === 0 ||
      !Number.isSafeInteger(shipment.weightGrams) ||
      shipment.weightGrams <= 0) {
    throw new Error("INVALID_SHIPMENT");
  }
}

class PickupRateStrategy implements RateQuoteStrategy {
  async quoteVnd(shipment: Shipment): Promise<number> {
    requireShipment(shipment);
    return 0;
  }
}

class CourierRateStrategy implements RateQuoteStrategy {
  constructor(
    private readonly service: "standard" | "express",
    private readonly port: CourierRatePort
  ) {}

  async quoteVnd(shipment: Shipment): Promise<number> {
    requireShipment(shipment);
    const fee = await this.port.requestRateVnd(this.service, shipment);
    if (!Number.isSafeInteger(fee) || fee < 0) {
      throw new Error("INVALID_PROVIDER_RATE");
    }
    return fee;
  }
}

function chooseRateStrategy(
  method: ShippingMethod,
  courier: CourierRatePort
): RateQuoteStrategy {
  switch (method) {
    case "pickup":
      return new PickupRateStrategy();
    case "standard":
      return new CourierRateStrategy("standard", courier);
    case "express":
      return new CourierRateStrategy("express", courier);
    default:
      return assertNever(method);
  }
}
```

**What is valuable here is not eliminating a `switch`:** a `switch` at the strategy-selection point is still present. The value is confining network calls within `CourierRatePort`, making the quoting contract testable with a fake port, and keeping `pickup` free of external API dependencies. If real business rules diverge between standard and express, two separate Strategies can make sense; for now we **do not** create two subclasses differing only by a `service` parameter.

This example is a **new-requirement scenario**, not a behavior-preserving refactoring of the earlier flat-fee example. Replacing 25,000/50,000 fees with provider responses is a business and integration change requiring separate tests. Never swap this Strategy code into legacy checkout and claim outputs are equivalent.

### Why Does Using an Interface Not Require Inheritance?

An implementation can **satisfy an interface** without inheriting code from a parent class. `PickupRateStrategy` and `CourierRateStrategy` above share the `RateQuoteStrategy` contract without needing an `AbstractRateCalculator` full of `protected` state or override chains. This is polymorphism through interfaces and composition.

**Inheritance** should only be considered when there is a useful *is-a* relationship and a stable algorithm skeleton with carefully designed extension points—such as a standard workflow requiring fixed step order where subtypes swap one well-contracted step. Even then, Template Method must be compared against passing a Strategy or function into an orchestrating service.

```mermaid
flowchart TD
    A["Validated delivery method"] --> B{"What kind of variation?"}
    B -- "Fixed values / config" --> C["Config table + function"]
    B -- "One small decision" --> D["switch/if with exhaustive check"]
    B -- "Swappable algorithm or I/O" --> E["Composition + Strategy/port"]
    B -- "Stable algorithm frame, true is-a" --> F["Consider inheritance/Template Method"]
    E --> G["Select implementation at composition root"]
    F --> H["Verify subtype contract and overrides"]
```

The flowchart is a guiding heuristic, not a design law. One system can simultaneously use a data table for static attributes, Strategy for dynamic rate calculation, and a small `switch` at provider selection. Options complement one another when responsibilities are clearly separated.

## 8. Comparing Techniques Before Refactoring

| Technique | When appropriate | Benefits | Risk if misapplied |
| --- | --- | --- | --- |
| **Keep `switch`/`if`** | Small case set, one decision site, readable | Direct, low abstraction, easy debugging | If copied everywhere, adding variants misses sites |
| **Extract Function** | Same predicate/formula repeated across sites | Centralizes exactly one piece of knowledge | Accidentally sharing two coincidentally similar policies |
| **`Record` / lookup table** | Cases differ mostly in fixed parameters | Single config list, type exhaustiveness, fewer classes | Turns into a giant table holding unowned logic |
| **Discriminated union + `switch`** | Finite events/states with distinct payloads | Narrowing and exhaustive case checks | Does not replace runtime validation; function can grow long |
| **Composition / Strategy** | Different algorithms, runtime swapping, or separate integrations | Separates dependencies, testable with fakes, swappable | Many empty interfaces/classes for trivial logic |
| **Inheritance / Template Method** | True is-a, stable workflow skeleton, limited hooks | Reuses mandatory sequence | Fragile base class, breaks LSP, deep coupling |
| **State machine** | Valid state transitions are core business logic | Explicit phase-transition rules | Overkill if just picking one label from an enum |

**Two checks to keep separate:** (1) Do these variants share **the same reason to change**? (2) Do they have **genuinely different behavior** or merely carry different data values? "Same reason to change" tells where to centralize rules. "Different behavior" chooses between data tables and objects executing distinct responsibilities.

A table can also hold callback functions per key. However, if callbacks grow large, hold many dependencies, state, or async side effects, stuffing everything into an object literal blurs test boundaries and ownership. Dedicated function modules or Strategy are clearer then. Never treat **zero `switch` keywords** as the end goal.

## 9. Characterization Tests: Proving Outcomes Did Not Change

For multi-case smells, the test suite must verify **all existing variants**, fee thresholds, and data errors. One way is defining a shared contract for before and after functions, running identical scenarios against both:

```ts
import { describe, expect, it } from "vitest";

type ShippingFunctions = Readonly<{
  fee: (method: ShippingMethod, subtotalVnd: number) => number;
  days: (method: ShippingMethod) => number;
  label: (method: ShippingMethod) => string;
  quote: (method: ShippingMethod, subtotalVnd: number) => ShippingQuote;
}>;

const variants: Array<{ name: string; api: ShippingFunctions }> = [
  {
    name: "before: multiple switches",
    api: {
      fee: shippingFeeBefore,
      days: leadTimeBefore,
      label: shippingLabelBefore,
      quote: quoteShippingBefore,
    },
  },
  {
    name: "after: policy table",
    api: {
      fee: shippingFeeAfter,
      days: leadTimeAfter,
      label: shippingLabelAfter,
      quote: quoteShippingAfter,
    },
  },
];

const expectedMethods: Array<{
  method: ShippingMethod;
  subtotalVnd: number;
  feeVnd: number;
  leadTimeDays: number;
  label: string;
}> = [
  {
    method: "pickup",
    subtotalVnd: 0,
    feeVnd: 0,
    leadTimeDays: 0,
    label: "Store pickup",
  },
  {
    method: "standard",
    subtotalVnd: 299_999,
    feeVnd: 25_000,
    leadTimeDays: 3,
    label: "Standard delivery",
  },
  {
    method: "standard",
    subtotalVnd: 300_000,
    feeVnd: 0,
    leadTimeDays: 3,
    label: "Standard delivery",
  },
  {
    method: "express",
    subtotalVnd: 900_000,
    feeVnd: 50_000,
    leadTimeDays: 1,
    label: "Express delivery",
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    for (const expected of expectedMethods) {
      it(
        expected.method + " / " + expected.subtotalVnd,
        () => {
          const { method, subtotalVnd, feeVnd, leadTimeDays, label } =
            expected;
          expect(variant.api.fee(method, subtotalVnd)).toBe(feeVnd);
          expect(variant.api.days(method)).toBe(leadTimeDays);
          expect(variant.api.label(method)).toBe(label);
          expect(variant.api.quote(method, subtotalVnd)).toEqual({
            method, feeVnd, leadTimeDays, label,
          });
        }
      );
    }

    it("rejects negative, fractional, or NaN subtotals", () => {
      for (const invalid of [-1, 0.5, NaN, Infinity]) {
        expect(() => variant.api.fee("standard", invalid))
          .toThrow("INVALID_SUBTOTAL");
        expect(() => variant.api.quote("express", invalid))
          .toThrow("INVALID_SUBTOTAL");
      }
    });

    it("pickup remains free at high subtotals", () => {
      expect(variant.api.fee("pickup", 800_000)).toBe(0);
    });

    it("express never becomes free despite high subtotal", () => {
      expect(variant.api.fee("express", 800_000)).toBe(50_000);
    });
  });
}
```

Expectations are **independent values from the spec**, not merely comparing before/after outputs. Because both implementations could share a bug, tests first assert that `standard` below 300,000 costs 25,000, at 300,000 is free, and `express` always costs 50,000 within example bounds.

### Testing Runtime Input Validation

```ts
describe("shipping method input boundary", () => {
  it("accepts only the three valid values", () => {
    expect(parseShippingMethod("pickup")).toBe("pickup");
    expect(parseShippingMethod("standard")).toBe("standard");
    expect(parseShippingMethod("express")).toBe("express");
  });

  it("rejects unsupported methods", () => {
    for (const raw of ["overnight", "", null, 42, {}]) {
      expect(() => parseShippingMethod(raw))
        .toThrow("UNSUPPORTED_SHIPPING_METHOD");
    }
  });
});
```

This is easily missed when switching to a lookup table: if you skip parsing and index `SHIPPING_CONFIG[raw as ShippingMethod]` on JSON data, unsupported values produce `undefined` and cause unintended property-access errors. Type assertions are not validation. Guarding **data boundaries** and **code exhaustiveness** are complementary tasks.

### Testing When Adding a New Variant

Suppose `"same-day"` is added in the future. Do not write only "factory creates new class". Verify fee, lead time, label, errors, valid inputs, and relevant integrations for the new method. `satisfies Record<ShippingMethod, ShippingConfig>` is a compile-time guardrail for the table; `assertNever` is an exhaustive guardrail for `switch`; **neither replaces business testing**.

If real checkout uses JSON, DB, cache, carrier gateways, or locales, add corresponding contract/integration tests. These illustrative tests cover pure functions only and do not prove whole-system correctness in all scenarios.

## 10. Evidence-Based Refactoring Workflow

When an analysis tool or reviewer points out multiple `switch` statements on the same field, follow this process:

1. **Locate all branching sites.** List functions/classes using the value type; identify external input receivers, calculators, orchestrators, and presentation sites.
2. **Table cases by behavior.** For each variant, record outputs and dependencies of each branch. Do not skip `null`, unsupported data, default states, and error outcomes.
3. **Analyze reasons to change.** Are branches edited under **the same product decision**? Commit history, incidents, and team contracts are evidence; `switch` count is only an initial lead.
4. **Separate data from behavior.** Which cases differ only in constants, labels, configs? Which have distinct formulas, I/O, state, or workflows?
5. **Evaluate the smallest sufficient change.** Does a centralized `switch`, Extract Function, or `Record` table solve it? If so, skip hierarchies. If algorithms/ports must swap independently, try composition/Strategy; inheritance is only an option when a stable subtype contract truly exists.
6. **Lock the contract to preserve.** Document APIs, fees, units, thresholds, labels, timing values, validation order, and error reporting. Clearly separate structural edits from policy changes.
7. **Write characterization tests.** For untested code, create cases for every variant, boundary, and error. If real behavior varies by tenant, test supported groups separately.
8. **Migrate and remove duplicates.** Centralize the rule at the new boundary, move callers incrementally, verify public APIs and DI, then delete obsolete `switch`/helpers. Never let a config table and subclasses hold two diverging copies of a policy.
9. **Verify system scope.** Run relevant unit/integration tests when deploying; inspect dynamic callers, input parsers, persistence, serialization, providers, and config updates.
10. **Evaluate post-refactor results.** Where must edits happen to add a new method? Can readers see the whole policy, know its owner, and trace flows without opening dozens of classes? Did edit sites for one rule, missed-case bugs, and testing cost go down?

### Recognizing Two Kinds of Change When Adding a Case

Suppose product adds `"same-day"` with a fixed rate. In the **config table** model, extend the union type, update the parser, add the config entry, add tests, and update genuinely affected integration points. Changes are scoped by responsibility, without implying "edit one single line": API, UI, and input still have their own contracts.

If `"same-day"` requires a dynamic pricing algorithm using GPS and driver availability, adding one constant row is insufficient. You can design a Strategy and port for dynamic quoting alongside validation/timeout boundaries. Never cram callbacks and network calls into a static table just to keep a formal promise of "no new classes".

### Metrics Guide Direction Without Deciding the Solution

| Signal | What can be inferred | What cannot be concluded yet |
| --- | --- | --- |
| Repeated `switch`es on same enum | Possible scattered knowledge | That all branches share one responsibility |
| Modules edited when adding a case | Potential Shotgun Surgery | That moving to inheritance will reduce module count |
| Many subclasses with 1–3-line getters | Classes may just wrap data | That all small classes are useless |
| Many `method` conditionals inside a superclass | Variants may not be isolated yet | That every `if` in a base class is wrong |
| Tests only swap object factories per case | Possible real polymorphic contract | That benefit outweighs hierarchy cost |
| Multiple places accept bad codes from JSON | Boundary runtime validation has gaps | That turning `switch` into a table auto-fixes it |
| Policy results differ across modules | Possible diverging Duplicate Code | That all must share one single owner |

## 11. Ways of "Eliminating Conditionals" That Create New Problems

### 11.1. One Subclass per Enum Value

If each subclass merely returns fixed fee, days, and label, those classes mainly represent **data as source code**. When a rate changes, navigating factories, superclasses, and many files adds no clear value. A table structure is usually more transparent.

### 11.2. Moving `switch` from Service to Factory and Declaring the Smell Gone

Keeping a `switch` in a factory **is not an error**. Yet merely relocating branches without changing rule ownership, edit sites, or readability does not prove refactoring helped. Evaluate data flow and responsibility, not keyword counts.

### 11.3. Using Subclasses for Two Independent Dimensions of Variation

With three delivery methods and three pricing zones, creating `PickupNorth`, `PickupSouth`, `ExpressNorth`... invites combinatorial explosion. Dimensions like **method**, **region**, and **customerTier** may belong to independent policies or configs. Composition or multi-dimensional data tables often fit better than subclassing every combination.

### 11.4. Turning `switch` into Helper Functions While Still Repeating All Cases

```ts
function isPickup(method: ShippingMethod): boolean {
  return method === "pickup";
}

function isExpress(method: ShippingMethod): boolean {
  return method === "express";
}

function isStandard(method: ShippingMethod): boolean {
  return method === "standard";
}
```

This is illustrative only. If every caller still calls three predicates in sequence to decide one policy, knowledge of the whole variant set **remains scattered**. Named predicates help isolated checks, yet swapping keywords for wrapper functions does not solve Repeated Conditionals.

### 11.5. A "Safe" `default` Silently Swallowing New Types

```ts
// Dangerous if the contract forbids fallback:
function unsafeFee(method: string): number {
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return 25_000;
    default:
      return 0; // "express" or unknown codes treated as free.
  }
}
```

`default` is not always wrong. It makes sense if the system **genuinely has a confirmed fallback policy**. Yet for this lesson's shipping fees, unknown types must be rejected rather than defaulted to free. Union types, `assertNever`, and runtime parsers help catch missing cases. The "no fee" bug here stems from a bad default policy, not an inherent flaw of `switch`.

### 11.6. Stuffing Every Callback into One Giant Table

Tables work well for **relatively stable data**. When each row starts holding permission checks, external API calls, retries, DB reads, and dozens of states, readability and independent testability degrade. Once behavior grows complex, dedicated function modules or dependency-isolated Strategies help more.

### 11.7. A Superclass Having to Know Every Subclass

If the base class contains `if (this instanceof ExpressShipping)` or repeatedly checks `this.method` to steer workflows, differences are not placed properly. Conditional branches merely moved from outer callers into the parent class, bloating the base. Identify true shared parts and real variation; avoid inheritance when contracts are unstable.

### 11.8. Wrongly Sharing Two Syntactically Similar Policies

A shipping-fee `switch` and an operational-alert `switch` may both contain `"express"` without sharing meaning. Merging on matching case names couples two domains. Merge only after proving shared knowledge, shared source of truth, and shared reason to change.

### 11.9. Removing Conditionals While Dropping Data Boundaries

`SHIPPING_CONFIG` expects a `ShippingMethod` valid **by type**. If an HTTP route accepts arbitrary strings and uses `as ShippingMethod`, TypeScript checks nothing at runtime; errors become `Cannot read properties of undefined` instead of `UNSUPPORTED_SHIPPING_METHOD`. Refactoring must never strip existing parsing/validation.

### 11.10. Adding a Hierarchy for "Easy Testing" When Tests Only Check Getters

If each subclass's tests only assert `label === "Express delivery"` and `leadTimeDays === 1`, you are testing **config data** across multiple files. A table test is far easier to audit. When subclasses hold real algorithms, shared contract tests and variant tests carry real value: let **behavior** dictate abstraction level.

## 12. Design-Choice Exercises

**Scenario A — differing only by constants.** A system has five priority levels with five labels, display colors, and default SLA times; three similar `switch`es exist. A developer proposes `PriorityBase` and five subclasses. What would you ask?

Hint: do those values share an owner and reason to change? If it is pure configuration data, a key-checked table is simpler. If SLAs depend on system load or region, dynamic policies may need to separate from display labels.

**Scenario B — a single `switch` in a reducer.** UI handles three events `started`, `succeeded`, `failed` in one reducer. Each case produces a valid next state. Is this Repeated Conditionals?

Hint: not yet. One `switch` centralizing variants at the right boundary helps trace a state machine. Evaluate by contract, exhaustiveness checks, and transition tests, not case counts.

**Scenario C — genuinely different providers.** Card payment connects to a card gateway; bank transfer reconciles bank webhooks; e-wallet uses a dedicated SDK. All three live in one long `switch` inside checkout service. What is a sensible solution?

Hint: consider a `PaymentMethodHandler` interface and implementations with separate dependencies, selected at the composition root. Still check idempotency, authentication, errors, and transactions. This problem has genuinely different behavior, not three constants.

**Scenario D — base class full of `instanceof`.** The team created `ShippingMethodBase` and subclasses, yet every new method forces adding `if (this instanceof ...)` in the base class. What does this indicate?

Hint: subclasses do not truly own variants, or the base knows too many details. Move behavior to the proper subtypes if *is-a* holds, or drop the hierarchy for tables and small services. Inspect responsibilities before applying Move Method.

**Scenario E — adding a new method missed.** After adding `"same-day"`, frontend shows the label yet checkout charges 0 due to an un-updated `default`. What layers of control are needed?

Hint: runtime parser for the new value, union types and exhaustive tables/switches, characterization tests for fee/label/lead time, and integration path reviews. If policy does not make it free, never use default 0.

**Scenario F — two axes of variation.** Shipping fee depends on `method` and `region`. The team wants a class per combination. What is the main risk?

Hint: class explosion, duplicated logic, and difficulty changing each axis independently. Consider config data, Strategy for an axis with real algorithms, or two cooperating policies with clear contracts. Not every matrix needs a hierarchy.

**Scenario G — caching to speed up.** A developer wants a mutable `ShippingMethodBase` singleton caching fees by subtotal, yet prices vary by promotion and tenant. Should the singleton be shared by default?

Hint: no. Consider cache keys, config lifecycles, invalidation, tenant isolation, and concurrency. Creating strategy objects does not solve caching; static tables do not model dynamic pricing either.

**Scenario H — a long switch with one owner.** A parser reads 15 device message codes, each case having a different payload under one protocol version. Comprehensive tests exist and all protocol edits happen in the parser. Should you create 15 subclasses?

Hint: not by default. A parser with an exhaustive `switch`, per-structure helpers, and proper validation can be easier to test. Consider swappable handlers/modules only when algorithms are truly independent or plugins are needed.

## 13. Review Checklist Before Creating a Hierarchy

- Is there evidence of **multiple conditionals repeating the same knowledge**, or just one clear `switch` at the right boundary?
- Do cases differ by **config values** or genuinely different **behavior, dependencies, and lifecycles**?
- Do data fields share an owner and reason to change so they belong in one table?
- Would a pure function, `Record` table, or exhaustive `switch` solve the problem sufficiently?
- If proposing inheritance, is the **is-a** relationship meaningful, and do subclasses preserve preconditions/postconditions and base behavior?
- If using Strategy/composition, is the interface small enough, are dependencies isolated, and is implementation selection in one clear place?
- Does anywhere still duplicate the case list or check `instanceof` across all subclasses?
- Is JSON/HTTP input **runtime-validated** before indexing a table or calling Strategy?
- Do tests protect all methods, thresholds, error cases, and before/after return characteristics?
- Does adding a variant require edits only where **genuinely responsible**, or still across piles of forwarding files?
- Is the new structure simpler to read, test, and maintain, or did it merely lower `switch` keyword counts?

**Key point:** Repeated Conditionals matters because of **scattered business decisions**, not because JavaScript or TypeScript has a `switch` statement. When variants differ mainly in data, config tables and shared functions usually suffice. When genuine algorithms, states, or integration ports differ, composition and Strategy isolate responsibilities better; inheritance should be chosen only with valid subtype contracts and concrete benefits. Verify behavior before removing redundant branches, rather than building an entire hierarchy just to avoid seeing the `switch` keyword.

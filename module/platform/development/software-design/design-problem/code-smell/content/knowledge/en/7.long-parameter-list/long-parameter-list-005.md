# Introducing a Parameter Object When Values Share Meaning

A method taking six or seven parameters is not automatically bad design. The problem arises when callers must memorize the order of easily confused values, when groups of values that always travel together repeat across multiple signatures, or when a domain concept has its own rules yet remains unnamed. **Introduce Parameter Object** helps express that group of values as a meaningful concept while providing a clear place to enforce related invariants.

This lesson belongs to the **Long Parameter List** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Within evidence-based code smell detection and refactoring, we examine how to tell genuinely cohesive parameter groups apart from arbitrary "parameter bags"; evaluate impact on callers, tests, coupling, and maintainability; and apply changes step by step without accidentally altering behavior.

## 1. Learning Objectives

After this lesson, you can:

- Identify signs of **Long Parameter List** through usage context rather than parameter count alone.
- Spot **data clumps**: multiple values sharing a domain role and routinely passed together.
- Decide when to create a `Parameter Object`, when to keep parameters separate, or when to redesign method responsibilities.
- Distinguish **value objects**, **request/command objects**, **options objects**, and arbitrary catch-all objects.
- Use types, property names, units of measure, invariants, and immutability to prevent bugs.
- Refactor safely and test before/after equivalence, especially when modifying public APIs.
- Relate Long Parameter List to **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to avoid treating mere symptoms.

## 2. From Parameter List to Domain Concept

Consider an API estimating shipping fees in a retail app (with purely hypothetical fee rules):

~~~typescript
type ServiceLevel = "STANDARD" | "EXPRESS";

function estimateShippingFeeVnd(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  serviceLevel: ServiceLevel
): number {
  const volumetricGrams = Math.ceil(
    (lengthCm * widthCm * heightCm) / 5
  );
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}
~~~

At a caller, usage might look like:

~~~typescript
const feeVnd = estimateShippingFeeVnd(
  1_200,
  30,
  20,
  10,
  1_500_000,
  "STANDARD"
);
~~~

Readers have to check the signature to tell `30` is length, `20` is width, `10` is height, and `1_500_000` is declared insurance value. Because all five are typed `number`, **swapping two parameters still passes type checking**.

Not all six values play the same role. The first five describe the **parcel**; `serviceLevel` is the sender's **service choice**. That forms a natural boundary to consider:

- `weightGrams`, `lengthCm`, `widthCm`, `heightCm`, `declaredValueVnd` → belong to the concept **ParcelSpecification**.
- `serviceLevel` → independent choice requesting a tier of service; can stay a separate parameter.

If other operations also use parcel specs—such as max-size checks, label generation, or partner rate queries—naming this group becomes even more valuable.

## 3. When Does a Group of Parameters Truly "Share Meaning"?

Do not ask only "do these parameters stand next to each other?" Ask deeper questions:

| Criterion | Signal favoring grouping | Signal requiring caution |
| --- | --- | --- |
| **One domain concept** | Weight, dimensions, and declared value of a parcel | Parcel weight and customer wallet balance merely share type `number` |
| **Same lifecycle** | Values are created, validated, and passed together in one flow | Values arise at different times and belong to different owners |
| **Shared invariants** | Weight must be positive; dimensions must be valid | Fields have no relationship beyond one function needing them |
| **Repeated across APIs** | Same field set appears in quoting, shipment creation, and parcel checks | Callers need widely different subsets |
| **Clear natural name** | `ParcelSpecification`, `DateRange`, `Money`, `PostalAddress` | `Arguments`, `Data`, `EverythingContext` convey no meaning |
| **Independently testable** | Parcel contract and validity rules can be verified on their own | Object is just an arbitrary bundle with no clear responsibility |

**Repetition is a clue, not a prerequisite.** Even when used in only one method, a concept like `DateRange` with rule `start <= end` can deserve its own type. Conversely, the same five parameters appearing in a few places is not enough to prove they share semantics.

### 3.1. Asking "if one value changes, do the others follow?"

A group can cohere because its members **jointly describe one entity or measurement**, not solely because they change together arithmetically.

For instance, length, width, and height are three axes of the same parcel. You do not need to prove changing length *forces* changing width; together they define **a parcel's dimensions** and obey shared invariants.

By contrast, `userId`, `paymentGateway`, and `retryCount` are all used during payment processing yet do not form a single concept. Bundling them into `PaymentContext` just to shorten the signature can conceal completely different dependencies.

### 3.2. Asking "will callers have to know more details?"

If a service previously only needed weight and length, forcing callers to pass an entire `Order` with hundreds of fields can raise coupling and leak structure. A good parameter object **encapsulates just what the contract needs**, rather than smuggling an internal data model across every layer.

## 4. Step-by-Step Refactoring: From Six Parameters to One Clear Concept

### 4.1. Step A — Lock down the behavior to preserve

In the example above, the algorithm uses a hypothetical test rule:

- Volumetric weight: `ceil(lengthCm × widthCm × heightCm / 5)` grams.
- Billable weight is the greater of actual weight and volumetric weight.
- Base fee: 20,000 VND for `STANDARD`, 40,000 VND for `EXPRESS`.
- Surcharge per 1,000 grams rounded up: 5,000 VND.
- Illustrative insurance fee: 1,000 VND per 1,000,000 VND of declared value rounded up.

This is a **hypothetical formula for comparing refactorings**, not real carrier pricing. Changing formulas, units, insurance policy, or rounding rules is a **separate behavioral change** and must not be folded into a parameter-restructuring step.

### 4.2. Step B — Name the group with a data type

A lightweight version can use `Readonly`:

~~~typescript
type ParcelSpecification = Readonly<{
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
}>;
~~~

The name `ParcelSpecification` makes clear that all five values describe one parcel. Suffixes `Grams`, `Cm`, and `Vnd` distinguish units and reduce mistakes among `number` fields.

`Readonly` in TypeScript prevents property reassignment during type checking; it **does not freeze objects at runtime** and **does not validate input values**. If data arrives from JSON, APIs, or untyped JavaScript, validate at a trusted boundary.

### 4.3. Step C — Update the signature while keeping the formula

~~~typescript
function estimateShippingFeeVnd(
  parcel: ParcelSpecification,
  serviceLevel: ServiceLevel
): number {
  const {
    weightGrams,
    lengthCm,
    widthCm,
    heightCm,
    declaredValueVnd,
  } = parcel;

  const volumetricGrams = Math.ceil(
    (lengthCm * widthCm * heightCm) / 5
  );
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}
~~~

This **replaces** the earlier function rather than declaring both in the same file. Formula and result remain unchanged. Callers now explicitly name each field:

~~~typescript
const parcel: ParcelSpecification = {
  weightGrams: 1_200,
  lengthCm: 30,
  widthCm: 20,
  heightCm: 10,
  declaredValueVnd: 1_500_000,
};

const feeVnd = estimateShippingFeeVnd(parcel, "STANDARD");
// Illustrative formula result: 32_000 VND.
~~~

`feeVnd` is 32,000 VND because billable weight is 1,200 grams (30,000 VND transport) and insurance is 2,000 VND. After refactoring, **same data → same output**.

Going from six positional parameters to two is not success by itself; success lies in `ParcelSpecification` having **clear semantics**, lower positional-swap risk, and sensible reusability.

### 4.4. Step D — Verify callers and object construction sites

Before editing many callers, check what form of data they already hold:

```mermaid
flowchart LR
    A["Parcel input form"] --> B["ParcelSpecification"]
    C["Quote API"] --> B
    D["Shipment booking flow"] --> B
    B --> E["estimateShippingFeeVnd"]
    F["ServiceLevel"] --> E
```

This diagram illustrates a hypothetical scenario, not a mandatory architecture for all systems. If callers already hold a `ParcelSpecification`, the new signature eliminates unpacking and repassing fields. If many callers only know weight while dimensions are unknown at that point, examine requirements and data lifecycle; never create objects full of `undefined` just to force a new signature.

## 5. Invariants: When a Parameter Object Deserves Its Own Behavior

A parameter object can start as a plain data structure to **improve how arguments are passed**. Later, if requirements and tests establish shared rules for the group, it can evolve into a **value object**.

In the parcel example, sensible constraints to *consider* include:

- Weight is a positive integer in grams.
- Length, width, and height are positive finite numbers.
- Declared value is a non-negative integer in VND.
- Volume and intermediate calculations stay within safe system limits.

Adding validation **can change behavior** for previously unrejected invalid inputs. Therefore, confirm the existing contract and new requirements first, then add validation and tests in a separate step.

An illustrative value object:

~~~typescript
type ParcelInput = {
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
};

class ParcelSpec {
  readonly weightGrams: number;
  readonly lengthCm: number;
  readonly widthCm: number;
  readonly heightCm: number;
  readonly declaredValueVnd: number;

  constructor(input: ParcelInput) {
    const positiveInteger = (value: number): boolean =>
      Number.isSafeInteger(value) && value > 0;
    const positiveFinite = (value: number): boolean =>
      Number.isFinite(value) && value > 0;

    if (
      !positiveInteger(input.weightGrams) ||
      !positiveFinite(input.lengthCm) ||
      !positiveFinite(input.widthCm) ||
      !positiveFinite(input.heightCm) ||
      !Number.isSafeInteger(input.declaredValueVnd) ||
      input.declaredValueVnd < 0
    ) {
      throw new Error("Invalid parcel measurements or declared value");
    }

    this.weightGrams = input.weightGrams;
    this.lengthCm = input.lengthCm;
    this.widthCm = input.widthCm;
    this.heightCm = input.heightCm;
    this.declaredValueVnd = input.declaredValueVnd;
    Object.freeze(this);
  }

  get volumetricWeightGrams(): number {
    return Math.ceil(
      (this.lengthCm * this.widthCm * this.heightCm) / 5
    );
  }
}
~~~

A production app would also consider size caps, multiplication overflow/precision, partner rate rules, and explicit domain error classes. This snippet illustrates **centralizing invariants**, not a universal carrier-ready class.

Benefits of an intentional value object:

1. **Enforces validity:** every parcel creation site passes the same checks.
2. **Names the concept:** `ParcelSpec` becomes part of the domain model.
3. **Co-locates data-bound behavior:** volumetric weight is no longer duplicated across callers.
4. **Simplifies testing:** validity and intrinsic calculations can be tested independently of shipping APIs.

Still, avoid placing **carrier rate tables** inside `ParcelSpec` if it owns only parcel measurements. Carrier pricing policies change for different reasons and belong in a `ShippingRatePolicy` or adapter.

### 5.1. When is a plain data type better than a class?

If a parameter group lacks complex invariants or shared behavior, a structural `type`/`interface` suffices. Adding constructors, factories, inheritance, and interfaces just to hold five fields increases reading overhead.

Do not conflate three distinct moves:

- **Introduce Parameter Object:** replace a parameter group with a named object.
- **Introduce Value Object:** model a concept, potentially with invariants and related behavior.
- **Extract Class:** move responsibilities/behavior out of an owning class.

These techniques can combine when supported by evidence, yet **not every Parameter Object should evolve into a domain class**.

## 6. Object Roles Easily Confused

| Kind | Purpose | Example | Watch out for |
| --- | --- | --- | --- |
| **Value object** | Models a meaningful concept with invariants | `DateRange`, `Money`, `ParcelSpec` | Do not stuff independently changing fields outside the concept |
| **Request / Command object** | Describes an intent to execute a use case | `CreateShipmentCommand` | Do not turn it into a bag holding services and app state |
| **Options object** | Collects configuration choices for an operation | `ExportCsvOptions` | Avoid dozens of flags with meaningless or conflicting combinations |
| **DTO (data transfer object)** | Transfers data across APIs, queues, or boundaries | `CreateShipmentRequestDto` | External wire schemas are not always good domain models |

For example, `CreateShipmentCommand` can hold `parcel`, `destination`, `serviceLevel`, and `requestId` because all belong to **one shipment creation request**. That does not mean `requestId` belongs inside `ParcelSpec`. Concepts with different lifecycles should remain distinct.

~~~typescript
type CreateShipmentCommand = Readonly<{
  parcel: ParcelSpecification;
  destination: Readonly<{
    postalCode: string;
    countryCode: string;
  }>;
  serviceLevel: ServiceLevel;
  requestId: string;
}>;
~~~

Here `CreateShipmentCommand` bundles use-case inputs, while `parcel` represents a genuine sub-concept. If destination address fields carry invariants and appear across many flows, consider a dedicated `PostalAddress`. Do not add wrapper layers merely to invent more names.

## 7. When Not to Group Parameters

### 7.1. Values appearing in the same signature by coincidence

~~~typescript
async function chargeOrder(
  orderId: string,
  paymentGateway: PaymentGateway,
  retryPolicy: RetryPolicy
): Promise<void> {
  // ...
}
~~~

These three parameters do not describe one object. `orderId` is a business identifier, `paymentGateway` is a dependency, and `retryPolicy` is an execution policy. Wrapping them into `ChargeContext` obscures caller responsibility and mixes domain data with infrastructure dependencies.

If this is a method on an application service, consider **injecting dependencies via constructor** and passing only per-request data. That is an architectural/lifecycle decision, **distinct from** Introduce Parameter Object.

### 7.2. An all-purpose system-wide "context" object

~~~typescript
// Warning: overly broad name, expresses no single responsibility.
type EverythingContext = {
  user?: User;
  order?: Order;
  paymentGateway?: PaymentGateway;
  database?: DatabaseClient;
  locale?: string;
  retryCount?: number;
  parcel?: ParcelSpecification;
};
~~~

An object filled with optional fields lets callers construct invalid inputs and forces functions to check field presence and guess execution modes. Even with one parameter on the signature, complexity and coupling can **increase**.

### 7.3. Parameters forming mutually distinct option combinations

Suppose standard delivery needs an estimated date while scheduled delivery needs a time slot. Putting everything into one object of `?` optional fields allows invalid combinations. A discriminated union expresses the exact valid variants:

~~~typescript
type DeliveryPreference =
  | { kind: "STANDARD" }
  | { kind: "SCHEDULED"; timeSlotId: string };

function requestDelivery(
  parcel: ParcelSpecification,
  preference: DeliveryPreference
): void {
  if (preference.kind === "SCHEDULED") {
    // timeSlotId exists in this branch.
    console.log(preference.timeSlotId);
  }
}
~~~

This illustrates type-level safety; real-world scheduling may also require checking slot availability and timezones in the domain layer.

### 7.4. Few parameters, each with a distinct role

`convertCurrency(amount: Money, targetCurrency: CurrencyCode)` has two clear parameters. Wrapping them into one object just to get down to a single parameter rarely adds value unless a **conversion request** itself is passed around across multiple places.

### 7.5. Same technical type does not imply shared semantics

`startTime` and `endTime` can form `TimeRange`. Yet `timeoutMs` and `retryDelayMs` should not become a `TimeRange` simply because both are millisecond counts. Name and group by domain meaning, not machine type.

## 8. Effects on Other Code Smells

**Long Parameter List** can connect to other design signals, though you cannot infer them from parameter count alone:

| Smell | Possible connection | Evidence to verify |
| --- | --- | --- |
| **Long Method** | Many parameters feed a function containing multiple independent decisions | Is the function pricing, saving, and emailing all at once? |
| **Large Class** | Multiple methods accept different parameter sets because the class holds too many roles | Do the methods have independent reasons to change? |
| **Duplicate Code** | Identical weight/size validation logic is copied across callers | Are the invariants and rules genuinely identical? |
| **Feature Envy** | Function drills deeply into `order.customer.address...` to build arguments | Which object should own the rule or data? |
| **Shotgun Surgery** | Adding a new parcel field forces editing many signatures and callers | Is this a duplicated concept or genuinely distinct behaviors? |

### 8.1. Data Clumps and Long Parameter List

**Data Clumps** refers to groups of values **repeatedly appearing together** across places. For example:

~~~typescript
getQuote(weightGrams, lengthCm, widthCm, heightCm);
createLabel(weightGrams, lengthCm, widthCm, heightCm);
checkLimits(weightGrams, lengthCm, widthCm, heightCm);
~~~

These lists suggest `ParcelMeasurements`. Still, verify whether every call uses the **same units, subject, and meaning**. If one function expects *packaged* dimensions and another expects *unpackaged product* dimensions, blindly merging them corrupts the domain.

### 8.2. Shotgun Surgery is more than multi-site renames

Changing a signature requires updating callers and tests once; that is normal refactoring cost. Shotgun Surgery is more suspect when **small, recurring rule changes over time** force scattered edits because a parameter group lacks a clear owner.

A Parameter Object can limit edit spread when adding a **valid attribute of the same concept**. Yet if every function must change business behavior to consume the new attribute, those edits still have to happen; an object does not erase real domain impact.

### 8.3. Do not dump misplaced responsibilities into a Parameter Object

If `calculateShippingFee` also looks up shipments, writes to the database, and sends notifications, wrapping parameters solves neither Long Method nor Large Class. Clarify **what responsibility the function owns** first, then pick parameter groups that reflect that responsibility.

## 9. Controlled Refactoring Technique

You can proceed in small, evidence-backed steps:

```mermaid
flowchart TD
    A["Identify requirements and actual callers"]
    B["Group parameters by concept and invariants"]
    C{"Does the group have independent meaning?"}
    D["Keep parameters separate; review responsibilities"]
    E["Define a small Parameter Object"]
    F["Write/preserve current behavior tests"]
    G["Update signature and migrate callers"]
    H["Run typecheck, tests, compare outputs"]
    I["Decide if value object or validation is needed separately"]
    A --> B --> C
    C -->|No| D
    C -->|Yes| E --> F --> G --> H --> I
```

### Step 1 — Document the existing contract

Record units, meanings, defaults, nullability, exceptions, side effects, and consumers. In the shipping example, `declaredValueVnd` differs from `orderTotalVnd`: insured declared value is not necessarily the payment total.

### Step 2 — Trace callers and co-occurring parameter sets

Trace paths from UI, APIs, jobs, or message consumers to the target method. Identify places constructing the values from one source and places needing only a subset. Distinguish matching field names from matching semantics.

### Step 3 — Name the object appropriately

Names like `ParcelSpecification` or `ShippingMeasurements` communicate far better than `Params`. Keep `serviceLevel` separate if it represents a distinct option. If the object balloons with unrelated `userToken`, `db`, or `locale` fields, stop and reconsider boundaries.

### Step 4 — Preserve computation and behavior

Replace the parameter group with the object and read values via named properties. Do not alter rounding, fee tiers, error conditions, or persistence in the same step unless required by the task.

### Step 5 — Update callers by symbol

Use IDE symbol-aware refactoring when available, and check dynamic calls, reflection, and serialization that tools might miss. Every caller must pass the **exact same values and units** as before.

### Step 6 — Verify externally

Run type checks, policy unit tests, flow integration tests, and boundary-value checks. When only changing types/signatures, skip pointless tests asserting "an object has five properties"; test **real outcomes** and **boundary data mapping**.

### Step 7 — Consider validation as a separate change

Once legacy behavior is preserved, you can introduce a constructor or factory to enforce invariants. Explicitly test rejected inputs, error messages, and impact on previously accepted data. **Do not label adding validation a pure refactoring** if it changes behavior for any input set.

## 10. Testing Before and After Grouping Parameters

For the illustrative function, verify **same input yields same output**. A test matrix keeps focus on fields prone to mapping mistakes during migration from positional arguments to named properties:

| Parcel | Service | Example formula result | What it protects |
| --- | --- | ---: | --- |
| 1,200g, 30×20×10cm, value 1,500,000 VND | STANDARD | 32,000 VND | Mapping of all 5 fields |
| Same parcel | EXPRESS | 52,000 VND | Service level stays an independent parameter |
| 600g, 20×10×10cm, value 0 VND | STANDARD | 25,000 VND | Actual weight exceeds volumetric weight |
| 1,001g, 20×10×10cm, value 0 VND | STANDARD | 30,000 VND | Rounding up per 1,000g |
| 1,000g, 20×10×10cm, value 1,000,001 VND | STANDARD | 27,000 VND | Insurance fee threshold rounding |

These are **values from the illustrative formula**, not real carrier quotes.

Jest example for the grouped version:

~~~typescript
describe("estimateShippingFeeVnd", () => {
  it.each([
    [{
      weightGrams: 1_200,
      lengthCm: 30,
      widthCm: 20,
      heightCm: 10,
      declaredValueVnd: 1_500_000,
    }, "STANDARD", 32_000],
    [{
      weightGrams: 1_200,
      lengthCm: 30,
      widthCm: 20,
      heightCm: 10,
      declaredValueVnd: 1_500_000,
    }, "EXPRESS", 52_000],
    [{
      weightGrams: 600,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 0,
    }, "STANDARD", 25_000],
    [{
      weightGrams: 1_001,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 0,
    }, "STANDARD", 30_000],
    [{
      weightGrams: 1_000,
      lengthCm: 20,
      widthCm: 10,
      heightCm: 10,
      declaredValueVnd: 1_000_001,
    }, "STANDARD", 27_000],
  ] as const)("quotes parcel %#", (parcel, level, expected) => {
    expect(estimateShippingFeeVnd(parcel, level)).toBe(expected);
  });
});
~~~

Here `it.each` holds tuples with string literals compatible with `ServiceLevel`. In a real project, also test that **callers construct `ParcelSpecification` accurately from source data**, because an accurate calculation function can still receive mis-mapped fields from an API layer.

### Testing by responsibility layer

| Test layer | What it protects |
| --- | --- |
| Fee-calculation unit tests | Same data, same formula and outputs; rounding boundaries |
| Value-object unit tests (if added) | Valid inputs, invariants, invalid-input rejection |
| Mapper/controller tests | Distinguishing `weightGrams` from `weightKg`, `declaredValueVnd` from order total |
| Quote/booking integration tests | Data flows accurately across components |
| Contract tests (if object crosses APIs) | Schema/fields, versioning, and consumer compatibility |

**Note:** high coverage does not prove field mappings are right. Two numeric fields can be swapped and tests that only assert "no errors" will still pass. Assert on distinct example values and domain boundaries.

## 11. Existing API Consumers and Phased Rollout

Changing parameters on an **internal** function and updating all callers within one repository is usually straightforward. For exported functions, SDKs, multi-team libraries, or public endpoints, changing a signature directly can break compilation or data contracts for existing consumers.

### 11.1. Keeping a temporary wrapper when compatibility is needed

One migration tactic is introducing the new function and having the legacy function delegate to it, while **preserving data semantics**:

~~~typescript
// New function modeled around parcel concept.
function estimateFeeFromParcelVnd(
  parcel: ParcelSpecification,
  serviceLevel: ServiceLevel
): number {
  const {
    weightGrams, lengthCm, widthCm, heightCm, declaredValueVnd
  } = parcel;
  const volumetricGrams =
    Math.ceil((lengthCm * widthCm * heightCm) / 5);
  const billableGrams = Math.max(weightGrams, volumetricGrams);
  const transportFeeVnd =
    (serviceLevel === "EXPRESS" ? 40_000 : 20_000) +
    Math.ceil(billableGrams / 1_000) * 5_000;
  const insuranceFeeVnd =
    Math.ceil(declaredValueVnd / 1_000_000) * 1_000;

  return transportFeeVnd + insuranceFeeVnd;
}

/** @deprecated Use estimateFeeFromParcelVnd instead. */
function estimateShippingFeeVnd(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  serviceLevel: ServiceLevel
): number {
  return estimateFeeFromParcelVnd({
    weightGrams, lengthCm, widthCm, heightCm, declaredValueVnd
  }, serviceLevel);
}
~~~

This snippet is an **alternative migration example**, not meant to be pasted verbatim alongside identically named functions from earlier sections. Once callers move to the new function and compatibility policy permits, remove the wrapper. Never maintain two independent fee formulas that can drift apart.

### 11.2. Do not turn an internal refactoring into a schema change

`ParcelSpecification` can be an internal type while the external API continues accepting:

~~~json
{
  "weightGrams": 1200,
  "lengthCm": 30,
  "widthCm": 20,
  "heightCm": 10,
  "declaredValueVnd": 1500000,
  "serviceLevel": "STANDARD"
}
~~~

A controller can map flat JSON into the internal object. Grouping parameters in code **does not force** clients to send nested `parcel` JSON. Changing a public request schema requires compatibility decisions, versioning, client updates, contract tests, and a separate rollout plan.

### 11.3. Avoid duplicating data that obscures the source of truth

If `ParcelSpecification` holds both `weightGrams` and a computed `billableWeightGrams`, the two can fall out of sync when one changes. Prefer computing derived values via methods/getters; store derived snapshots only when the domain explicitly requires **freezing a point-in-time quote**.

## 12. Metrics and Evidence for Evaluating Improvement

Before and after refactoring, compare more than "six parameters down to two":

| Signal | Before | What to check after | Interpretation |
| --- | --- | --- | --- |
| Swappable positional parameters | 5 consecutive `number` args | 1 `ParcelSpecification` with named fields | Lowers positional-swap risk |
| Repeated data clumps at callers | Multiple places assembling identical fields | One consistent concept used | Can reduce data clumps |
| Validation location | Scattered or unclear | Single owner of invariants (if added) | Requires invalid-input tests |
| Coupling | Callers expose loose fields | Callers know only the needed object | Can simplify boundaries, or worsen if object is too broad |
| Readability | Callers must inspect signature | Property names appear inline | Evaluate via code reviews by actual maintainers |
| Edits when adding an attribute | Many signatures/callers touched | Localized to construction and consumption | Cannot eliminate real domain changes |
| Outputs | Existing test suite | Unchanged for equivalent inputs | Mandatory condition for pure refactoring |

An oversized parameter object can raise **fan-out** and consumer coupling. If every caller must receive sensitive or unrelated fields, "fewer parameters" is only a superficial win.

Evaluate alongside context: is the group stable, does it change together, does it make calls less error-prone, and do tests still communicate intent clearly?

## 13. Common Pitfalls When Introducing Parameter Objects

### Pitfall 1: Grouping everything just because the signature is long

`User`, `Database`, `RetryPolicy`, `Logger`, and `timeoutMs` do not form one concept just by sitting side by side. An overly broad `Context` creates new responsibility and maintenance hazards.

### Pitfall 2: Using an object to dodge API design

Turning `doEverything(a, b, c, d, e)` into `doEverything(params)` does not give the method a single responsibility. If the method suffers from Long Method or Large Class, fix the scope of responsibilities.

### Pitfall 3: Forgetting units of measure

`weight` could mean grams, kilograms, or pounds; `amount` could mean VND, USD, or cents. Objects are only safe when names and types clarify **units and meaning**; use branded types or value objects when stronger guarantees are needed.

### Pitfall 4: Building a constructor with the same positional-swap bug

~~~typescript
// Still easy to swap numeric arguments by position.
new ParcelSpec(1_200, 30, 20, 10, 1_500_000);
~~~

A constructor accepting an object with named properties such as `new ParcelSpec({ weightGrams: ..., ... })` avoids recreating the original issue. Multi-step validation can use factories with meaningful error messages.

### Pitfall 5: Treating mutable objects like shared global state

A caller mutating `parcel.widthCm` after another function computed a fee can cause inconsistent results. Specify when new instances are created or snapshots frozen if the contract demands it. `Readonly` is only compile-time type checking; runtime still needs data discipline or explicit freezing.

### Pitfall 6: Mixing data from different points in time

Declared value at quote time, measured weight at pickup, and actual fee at delivery can be **distinct snapshots**. Do not force one "parcel" object to represent every lifecycle stage if semantics and trust levels shift. Separate estimated models from confirmed models when the domain requires it.

### Pitfall 7: Merging similar-looking concepts with different validity rules

A `DateRange` for delivery history and a `DateRange` for an accounting period may differ in timezone, boundary inclusivity, and day semantics. Do not share a value object solely because both have `start` and `end`; check the contract.

### Pitfall 8: Adding validation in the same PR and claiming "no behavior change"

If zero used to return a fee and the constructor now throws, behavior changed. That may be right and necessary, yet it requires its own requirement, tests, and impact review.

### Pitfall 9: Treating parameter count as an absolute quality metric

A function with four clear, stable, easily tested parameters can be superior to one taking an object with 30 optional properties. List length is only an initial clue.

## 14. Self-Check Exercises

### Scenario A — Which group shares meaning?

A function signature:

~~~typescript
function createDelivery(
  recipientName: string,
  recipientPhone: string,
  street: string,
  cityCode: string,
  parcelWeightGrams: number,
  requestedLevel: ServiceLevel,
  requestId: string
): Promise<void> {
  throw new Error("Illustrative only");
}
~~~

**Task:** Propose one or two meaningful groups, and state which parameters should stay separate.

**Hint:** `recipientName`, `recipientPhone`, and address fields may form `Recipient` or `RecipientContact` + `Address` depending on the domain. `parcelWeightGrams` belongs in `ParcelSpecification` if other parcel metrics exist; `requestedLevel` is the service choice; `requestId` is tracing/idempotency metadata. Do not bundle everything into `DeliveryContext` just to have one parameter.

### Scenario B — Five values appearing together with different meanings

`generateAuditReport(startDate, endDate, customerId, logger, database)` takes five parameters. Should you create `AuditParams` containing all five?

**Hint:** `startDate` and `endDate` can form `DateRange` if they share boundary and timezone rules. `logger` and `database` are dependencies, suited for constructor configuration. `customerId` is an independent filter. No single object should mix all roles.

### Scenario C — One dataset passed across three functions

`estimateRate(weightGrams, lengthCm, widthCm, heightCm)`, `checkParcelLimit(...)`, and `createParcelLabel(...)` all take the exact same four parcel measurements.

**Task:** Name the evidence to verify before introducing `ParcelMeasurements`.

**Hint:** Do all three use the same units and measurement timing? Could pre-packaging weight differ from post-packaging weight? Do they share invariants? Do callers actually construct and pass the bundle together? If semantics align, Introduce Parameter Object is a strong candidate.

### Scenario D — Type-safe at compile time, unsafe at runtime

`ParcelSpecification` is typed `Readonly`. An HTTP request sends `weightGrams: -5`. Is the object guaranteed valid?

**Hint:** No. TypeScript checks types during development; it does not validate JSON at runtime. Validate at the boundary or inside a value object factory. Note that rejecting previously accepted inputs is a behavioral change.

### Scenario E — Public API

An SDK exports `estimateFeeVnd(weight, length, width, height, value, level)` to many applications. The team wants to move to `estimateFeeFromParcelVnd(parcel, level)`.

**Task:** Outline a controlled rollout.

**Hint:** Keep a wrapper with the old name and signature delegating to the new function for compatibility; add equivalence tests; migrate callers in phases; deprecate, communicate, and remove only in an allowed release. No JSON schema changes are needed if refactoring is strictly internal to the SDK.

### Scenario F — "Fewer parameters" with higher coupling

An old method took `amountVnd` and `customerTier`. The new version takes an entire `Order` and navigates `order.customer.account.tier` and `order.pricing.total`. What is suspicious?

**Hint:** The method now knows deep internals of `Order` and `Customer`; this may indicate **Feature Envy** or higher coupling. A small object capturing only needed data may be preferable to passing the full aggregate. Check who owns the decision to choose the right boundary.

## 15. Checklist Before Applying Introduce Parameter Object

- [ ] Read **callers and use cases** relying on the parameter list.
- [ ] Distinguished positional parameter risk from **function responsibility** issues.
- [ ] Grouped values represent **one named concept**, not just matching technical types.
- [ ] The group shares a lifecycle, invariants, or explainable domain relationship.
- [ ] Avoided pulling dependencies, global state, or unrelated data into the object.
- [ ] The new type or class has clear properties and units; no unreadable positional constructor was introduced.
- [ ] Decided clearly whether the object is pure **data** or needs **validation/behavior**.
- [ ] Preserved outputs and side effects during pure structural refactoring.
- [ ] Added tests covering boundary values, rounding rules, and source-to-field mapping.
- [ ] Checked impact on dynamic calls, public exports, DTOs, and schemas.
- [ ] Planned a compatibility migration path if consumers cannot update simultaneously.
- [ ] After the change, callers are easier to read and coupling has not grown unreasonably.
- [ ] Prepared to **keep parameters separate** if they do not genuinely form a meaningful group.

## 16. Conclusion

**Introducing a parameter object means naming a group of values that jointly express one concept.** The core value is not turning six parameters into one object, but clarifying data semantics, reducing positional swaps, centralizing validity rules, and establishing stabler boundaries as requirements evolve.

Apply it only when backed by evidence of group cohesion, callers, and the current contract. A small `ParcelSpecification` with clear field names and units is a strong candidate; an `EverythingContext` holding all state and dependencies is a red flag. During refactoring, guard behavior with tests, respect API consumer compatibility, and separate new validation or policy changes. That is how to handle **Long Parameter List** contextually—aligned with diagnostic code-smell thinking rather than mechanical edits.

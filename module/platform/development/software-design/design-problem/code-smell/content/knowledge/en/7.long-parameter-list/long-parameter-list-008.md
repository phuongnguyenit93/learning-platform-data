# Avoiding Meaningless Parameter Structures Created Only to Shorten Signatures

A call like **calculateShippingFee(weight, length, width, height, declaredValue, zone, level)** forces readers to memorize the order and meaning of many arguments. That can signal a **Long Parameter List**: an unreadable signature prone to mistakes and repeated caller edits. A common fix is **Introduce Parameter Object**—grouping parameters into an object. Yet merely wrapping all parameters into an object named **params** shortens the signature without solving responsibility issues, and can even increase coupling and hide unwanted dependencies.

This lesson belongs to the **Long Parameter List** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is diagnosing root causes before refactoring: check whether parameters share a domain concept, invariants, and lifecycle; cross-check context, tests, and metrics; then pick the right technique. The same thinking supports identifying **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery** rather than treating surface length.

## 1. What Is a Long Parameter List and Where Does It Hurt?

**Long Parameter List** is a signal that a function or method accepts more parameters than readers can comfortably understand and use safely in context. No single count threshold fits every language, API, and problem domain. What matters is **understandability, misuse risk, and blast radius**, not simply "more than five parameters."

Example:

~~~ts
createReport(
  customerId,
  startDate,
  endDate,
  includeCanceled,
  groupByRegion,
  locale,
  currency,
  outputFormat
);
~~~

To understand the call, readers must know argument order, valid value ranges, which parameters depend on one another, and why one operation needs all of them. Typical risks include:

- **Swapping same-typed parameters:** **startDate** and **endDate** are both dates; amounts, quantities, and dimensions are all **number**, so compilers do not always catch positional swaps.
- **Wide change propagation:** adding a rule can force updating many callers just to forward another argument.
- **Blurred responsibilities:** many parameters often reveal a function doing multiple jobs or pulling data from the wrong place.
- **Scattered validation rules:** if **startDate ≤ endDate** is a business invariant, every caller must remember to check it.
- **Untested boundary combinations:** large argument spaces create many edge cases, especially when boolean flags drive multiple branches.

Still, a calculation taking six independent coordinates with very few callers may not need an object. A standard API or low-level library may intentionally use multiple parameters to avoid allocations, ease FFI/interoperability, or match mathematical conventions. **Investigate the signal before concluding the design is flawed.**

## 2. The Trap: Replacing a Long List with a "Parameter Bag"

Suppose you start with:

~~~ts
function createOrder(
  customerId: string,
  productId: string,
  quantity: number,
  coupon: string | null,
  locale: string,
  auditEnabled: boolean,
  retryCount: number
) {
  // ...
}
~~~

A "quick fix":

~~~ts
type Params = {
  customerId: string;
  productId: string;
  quantity: number;
  coupon: string | null;
  locale: string;
  auditEnabled: boolean;
  retryCount: number;
};

function createOrder(params: Params) {
  // Still has to understand and handle seven distinct meanings.
}
~~~

The signature now has one parameter, yet **Params** clarifies no single concept unifying those seven fields. It mixes order inputs, presentation locale, auditing, and retry mechanics. Every new option bloats the object into a catch-all configuration that multiple components depend on. If the function keeps reading all fields across multiple responsibilities, Long Method or Large Class risks remain.

**What improved?** In languages supporting named object literals, callers see field names and are less likely to swap same-typed numbers. That is a real benefit and occasionally sufficient. **What did not improve?** The object models no shared concept, reduces no responsibilities, clarifies no invariants, and can encourage passing an overly broad "context" across classes.

Do not assume every options object is bad. An **options object** is a reasonable API when multiple settings are optional, have clear defaults, and configure **one cohesive operation**. Contrast that with an object bundling domain data, infrastructure config, logger, repository, and control flags solely to make a signature look shorter.

## 3. What Makes a Parameter Group Meaningful?

Before defining a new type, ask **whether these values belong to one concept and are genuinely used together**. Four useful clues:

1. **Has a domain name:** **DateRange**, **Money**, **Dimensions**, **Address**, **Parcel**, or **Pagination** are concepts domain experts recognize too.
2. **Shares rules or invariants:** start date cannot follow end date; money carries its currency; dimensions share a unit across length, width, and height.
3. **Shares lifecycle or origin:** fields are created, validated, transformed, and used together; changing one often requires checking the others.
4. **Used as a unit across sensible places:** related functions need that same group—unlike a helper needing only one field yet forced to take a huge object.

For instance, **startDate** and **endDate** can become **DateRange** when they define an interval and enforce ordering. By contrast, **startDate**, **locale**, **logger**, and **connectionPool** do not become a domain concept just by sharing a function signature.

| Grouping style | When sensible | Warning sign to review |
| --- | --- | --- |
| **Value Object** like **DateRange**, **Money**, **Dimensions** | Clear meaning and invariants; fields form one value | Object merely renames **a**, **b**, **c** without expressing a relationship |
| **Parameter Object** like **Parcel** | Data group used as a unit across related calculations | Each method uses only one or two fields while callers pass the whole object out of habit |
| **Options Object** like **RenderOptions** | Configuration choices for one operation, often with defaults | Mixes business state, dependencies, and config for unrelated features |
| **Context Object** like **RequestContext** | Clear scope: request identity, tracing, or per-request metadata | Turns into a service locator holding every dependency and knob |
| **Keep parameters independent** | Each parameter has distinct meaning, readable count, few callers, low churn | Two co-occurring values have an invariant that callers keep duplicating |

**A good object should justify its existence even if parameter count were ignored.** If you cannot explain what the new type represents, consider keeping the current signature or fixing responsibilities first.

## 4. Running Example: Calculating Shipping Fee

Consider a seven-parameter shipping fee function: weight, three dimensions, parcel declared value, delivery zone, and service level. This is a simplified example comparing parameter styles; rates do not represent real carrier tariffs.

### 4.1. Contract before changes

Assume caller and function agree on:

- **weightGrams** is a positive integer; **lengthCm**, **widthCm**, **heightCm** are positive integers in centimeters.
- **declaredValueVnd** is a non-negative integer. All multiplications, additions, and fees stay within JavaScript's safe integer range.
- **zone** is **CITY** or **REMOTE**; **level** is **STANDARD** or **EXPRESS**.
- Base fee: weight **≤ 1,000 g** is 30,000 VND; heavier is 50,000 VND.
- Parcels with volume **> 30,000 cm³** add 20,000 VND; **REMOTE** zone adds 25,000 VND; **EXPRESS** adds 40,000 VND.
- Declared value **> 1,000,000 VND** adds **Math.ceil(declaredValueVnd × 0.01)**; at the exact threshold, nothing is added.
- Function returns a **number** in VND, does not mutate caller inputs, and performs no I/O or side effects.

These input domains are **illustrative preconditions**. The legacy version does not validate negatives, NaN, or out-of-range numbers; a pure refactoring must not silently add or alter error handling for such cases as if it were purely structural.

### 4.2. Before: long signature, swappable numbers

~~~ts
export type DeliveryZone = "CITY" | "REMOTE";
export type ServiceLevel = "STANDARD" | "EXPRESS";

export function shippingFee(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  const base = weightGrams <= 1_000 ? 30_000 : 50_000;
  const volume = lengthCm * widthCm * heightCm;
  const bulkyFee = volume > 30_000 ? 20_000 : 0;
  const remoteFee = zone === "REMOTE" ? 25_000 : 0;
  const expressFee = level === "EXPRESS" ? 40_000 : 0;
  const insuranceFee =
    declaredValueVnd > 1_000_000
      ? Math.ceil(declaredValueVnd * 0.01)
      : 0;

  return base + bulkyFee + remoteFee + expressFee + insuranceFee;
}
~~~

Callers must remember the positional order of five leading **number** arguments:

~~~ts
const fee = shippingFee(
  1_000,     // weightGrams
  20,        // lengthCm
  10,        // widthCm
  10,        // heightCm
  1_000_000, // declaredValueVnd
  "CITY",
  "STANDARD"
);
~~~

Swapping **widthCm** and **heightCm** passes TypeScript without warning because both have the same type. In this formula multiplication commutes so swapping those two does not change the fee, yet in an algorithm enforcing per-axis limits or another step, swapped dimensions can break logic. Worse, swapping **weightGrams** and **declaredValueVnd** immediately yields the wrong fee.

### 4.3. Inadequate fix: creating a nameless bag holding all seven fields

~~~ts
type ShippingArgs = {
  weightGrams: number;
  lengthCm: number;
  widthCm: number;
  heightCm: number;
  declaredValueVnd: number;
  zone: DeliveryZone;
  level: ServiceLevel;
};

function shippingFeeWithArgs(args: ShippingArgs): number {
  return shippingFee(
    args.weightGrams,
    args.lengthCm,
    args.widthCm,
    args.heightCm,
    args.declaredValueVnd,
    args.zone,
    args.level
  );
}
~~~

**ShippingArgs** gives callers field names and reduces positional swaps, which can help if you merely want named-argument call syntax. Still, this object mixes **parcel attributes** with **destination** and **service level**. Without a domain concept or shared invariants, grouping solely to get down to one parameter adds little design clarity.

Because **shippingFeeWithArgs** simply forwards to the legacy calculation, its main value is named call syntax rather than clarifying group responsibilities. The next section shows a semantically grounded alternative.

### 4.4. After: grouping parcel attributes while keeping delivery choices independent

**DimensionsCm** models an object's three dimensions in a single unit. **Parcel** holds the physical attributes and declared value of the parcel being priced. Delivery zone and service level remain independent parameters because they are **delivery choices**, not physical properties of the parcel.

~~~ts
export type DeliveryZone = "CITY" | "REMOTE";
export type ServiceLevel = "STANDARD" | "EXPRESS";

export type DimensionsCm = Readonly<{
  length: number;
  width: number;
  height: number;
}>;

export type Parcel = Readonly<{
  weightGrams: number;
  dimensionsCm: DimensionsCm;
  declaredValueVnd: number;
}>;

export function calculateShippingFee(
  parcel: Parcel,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  const base = parcel.weightGrams <= 1_000 ? 30_000 : 50_000;
  const dimensions = parcel.dimensionsCm;
  const volume =
    dimensions.length * dimensions.width * dimensions.height;
  const bulkyFee = volume > 30_000 ? 20_000 : 0;
  const remoteFee = zone === "REMOTE" ? 25_000 : 0;
  const expressFee = level === "EXPRESS" ? 40_000 : 0;
  const insuranceFee =
    parcel.declaredValueVnd > 1_000_000
      ? Math.ceil(parcel.declaredValueVnd * 0.01)
      : 0;

  return base + bulkyFee + remoteFee + expressFee + insuranceFee;
}

// Adapter preserving the legacy public signature for existing callers.
export function shippingFee(
  weightGrams: number,
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  declaredValueVnd: number,
  zone: DeliveryZone,
  level: ServiceLevel
): number {
  return calculateShippingFee(
    {
      weightGrams,
      dimensionsCm: {
        length: lengthCm,
        width: widthCm,
        height: heightCm,
      },
      declaredValueVnd,
    },
    zone,
    level
  );
}
~~~

This applies **Introduce Parameter Object** around clear concepts: grouping parcel measurements while keeping zone and level outside. Legacy **shippingFee** remains to protect existing callers. New or migrated callers can write:

~~~ts
const parcel: Parcel = {
  weightGrams: 1_000,
  dimensionsCm: { length: 20, width: 10, height: 10 },
  declaredValueVnd: 1_000_000,
};

const fee = calculateShippingFee(parcel, "CITY", "STANDARD");
~~~

**fee** equals **30,000 VND** in both forms. Fee rules, thresholds, addition order, and **Math.ceil** remain intact. **Readonly** blocks field reassignment during TypeScript type checking, though it **does not freeze objects at runtime**. Positive-integer invariants, units, and safe integer bounds must still be enforced at appropriate boundaries per the contract.

**Why not create one ShippingContext holding parcel, zone, level, logger, and repository?** Because this operation is a pure calculation. Pulling unused dependencies and unrelated data into one object couples modules to a bloated type without clarifying responsibilities.

### 4.5. Testing to catch unintended behavioral changes

Run the same contract tests against both old and new signatures. Example with Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import { calculateShippingFee, shippingFee } from "./shipping";

describe("shipping fee contract", () => {
  it("preserves fees at weight and declared-value boundaries", () => {
    const legacy = shippingFee(
      1_000, 20, 10, 10, 1_000_000, "CITY", "STANDARD"
    );
    const grouped = calculateShippingFee(
      {
        weightGrams: 1_000,
        dimensionsCm: { length: 20, width: 10, height: 10 },
        declaredValueVnd: 1_000_000,
      },
      "CITY",
      "STANDARD"
    );

    expect(legacy).toBe(30_000);
    expect(grouped).toBe(legacy);
  });

  it("preserves bulky, remote, express, and insurance surcharges", () => {
    const legacy = shippingFee(
      1_001, 40, 30, 30, 1_000_001, "REMOTE", "EXPRESS"
    );
    const grouped = calculateShippingFee(
      {
        weightGrams: 1_001,
        dimensionsCm: { length: 40, width: 30, height: 30 },
        declaredValueVnd: 1_000_001,
      },
      "REMOTE",
      "EXPRESS"
    );

    expect(legacy).toBe(145_001);
    expect(grouped).toBe(legacy);
  });

  it("does not mutate caller-provided parcel data", () => {
    const dimensionsCm = Object.freeze({
      length: 50, width: 30, height: 20,
    });
    const parcel = Object.freeze({
      weightGrams: 1_000,
      dimensionsCm,
      declaredValueVnd: 0,
    });

    expect(calculateShippingFee(parcel, "CITY", "STANDARD"))
      .toBe(30_000);
    expect(parcel.dimensionsCm).toEqual(dimensionsCm);
  });

  it("accurately distinguishes the 30,000 cm³ volume threshold", () => {
    expect(shippingFee(
      1_000, 50, 30, 20, 0, "CITY", "STANDARD"
    )).toBe(30_000);
    expect(shippingFee(
      1_000, 50, 30, 21, 0, "CITY", "STANDARD"
    )).toBe(50_000);
  });
});
~~~

Comparing against fixed expected constants avoids a classic trap: if both legacy and new signatures share a broken implementation, asserting **legacy === grouped** alone still passes. Always verify against **expected behavior** derived from the original contract, golden datasets, or pre-edit characterization tests.

In production systems, expand cases by risk: inputs at and near boundaries, all zone/level combinations, numeric precision, serialization if crossing APIs, and caller usages of public types. Out-of-range inputs should follow a separate specification rather than sneaking validation changes into this refactor.

## 5. A Many-Field Object Does Not Guarantee Lower Coupling

Consider this code:

~~~ts
type OrderContext = {
  customerId: string;
  cartLines: readonly { sku: string; quantity: number }[];
  currency: string;
  locale: string;
  logger: { info(message: string): void };
  orderRepository: { save(id: string): void };
  paymentGateway: { charge(amountVnd: number): Promise<void> };
  retryCount: number;
};

function formatInvoiceTitle(context: OrderContext): string {
  return "Invoice for " + context.customerId;
}
~~~

Here **formatInvoiceTitle** needs only **customerId**, yet its signature demands a massive object holding logger, repository, payment gateway, and retry count. The function **depends on a type far broader than its needs**, forcing callers to construct or forward unrelated data. Such types can also trigger circular imports or force tests to mock irrelevant dependencies.

When a function needs only a customer ID, a simple signature is usually clearer:

~~~ts
function formatInvoiceTitle(customerId: string): string {
  return "Invoice for " + customerId;
}
~~~

An orchestration layer is where workflow dependencies belong, while still avoiding turning it into a catch-all bag. **Dependency injection** should reflect real dependencies. Threading a giant object deep down just to extract one field exemplifies the very coupling problem Long Parameter List warns against.

### 5.1. Preserve Whole Object requires judgment too

If a caller already has a **DateRange**, passing **DateRange** directly to a function needing both **start** and **end** is cleaner than unpacking and reassembling them. Yet if the function needs only **start**, passing the whole object widens its dependency unnecessarily.

Pragmatic rule: **pass the exact concept the function needs**. Avoid both extremes: shredding a cohesive concept with invariants into loose fields, and passing a complex object to a helper needing one attribute.

### 5.2. Should logic move into the data-owning object?

If several functions take the same parameter bundle from one object and operate purely on that object's data, consider **Move Method** or **Replace Parameter with Query**. For instance, computing volume can belong alongside **DimensionsCm** or a matching value object when widely used:

~~~ts
type DimensionsCm = Readonly<{
  length: number;
  width: number;
  height: number;
}>;

function calculateVolumeCm3(dimensions: DimensionsCm): number {
  return dimensions.length
    * dimensions.width
    * dimensions.height;
}
~~~

**calculateVolumeCm3** has one clear responsibility, independent of delivery options. Conversely, do not shove billing, persistence, shipping, and notification logic onto **Dimensions** merely because they read dimension properties.

## 6. Preserving Contracts Across Signature Changes

**Changing a public signature is a potential contract change.** In TypeScript, Java, C#, or any language with positional calls, external consumers outside your repository may still rely on the old signature. Even if your IDE updates every reference inside one repo, published packages or older client builds may still call the old way.

Properties to preserve or manage explicitly:

| Aspect | Questions to verify |
| --- | --- |
| **Inputs** | Have valid ranges, units, required parameters, defaults, or null/undefined handling changed? |
| **Outputs** | Have return values, types, ordering, precision, rounding, or formatting changed? |
| **Errors** | Are exception types, error codes, validation order, and failure conditions unchanged? |
| **Side effects** | If writing to DB, calling APIs, or emitting events, have call order or counts changed? |
| **API** | Are names, signatures, overloads, parameter slots, binary/source compatibility, or reflection affected? |
| **Identity / lifecycle** | Did a shared object become freshly allocated per call, or are callers forced to pass mutable objects differently? |
| **Serialization** | Is the new object used as a public DTO, JSON config, or event payload? |

In the shipping example, legacy **shippingFee** delegates to **calculateShippingFee**. This keeps existing callers working while introducing and rolling out the new design. Retiring the adapter later must wait for evidence that no required callers remain, or follow a clear deprecation and versioning schedule.

### 6.1. Do not silently alter validation

An ideal value object can enforce invariants on construction:

~~~ts
// Illustrates a separate API improvement, not applied in section 4's refactoring.
function createDimensions(
  length: number,
  width: number,
  height: number
): DimensionsCm {
  for (const value of [length, width, height]) {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("INVALID_DIMENSIONS");
    }
  }
  return { length, width, height };
}
~~~

If legacy code accepted out-of-range inputs in ways real consumers rely on, adding validation changes behavior. Confirm desired policy, write tests, and roll out as an **intentional bug fix or API change**. In a pure refactoring, model the type first, then add validating factories in a separate agreed step.

### 6.2. Avoid overly broad defaults and optional fields

Wrapping parameters in an object often tempts authors to write:

~~~ts
type BadOptions = {
  parcel?: Parcel;
  zone?: DeliveryZone;
  level?: ServiceLevel;
};
~~~

If all three were required in the legacy contract, making them optional pushes missing-input detection from compile time to runtime—or silently applies wrong defaults. Mark fields optional only when an **intentional, tested default rule** exists.

### 6.3. Watch evaluation order when constructing objects

When callers compute arguments via side-effecting calls, evaluation order can matter:

~~~ts
shippingFee(
  readWeight(),
  readLength(),
  readWidth(),
  readHeight(),
  readDeclaredValue(),
  readZone(),
  readLevel()
);
~~~

In JavaScript, arguments evaluate left to right. Building an object in a different property order or deferring those calls inside a helper can reorder side effects of **readWeight()** and its siblings. Object modeling helps readers interpret parameters, yet does not automatically preserve value-construction side effects. When side effects exist, inspect callers and test observable ordering before changing.

## 7. How Long Parameter List Relates to Other Code Smells

| Related signal | Hypothesis to check | Possible appropriate direction |
| --- | --- | --- |
| **Long Method** | Function needs many parameters because it runs multiple independent steps | Extract Function with minimal inputs per step; do not thread one huge params object through all helpers |
| **Large Class** | Class accumulates dependencies and turns them into a shared context | Identify responsibility groups and invariants; consider Extract Class or scoped DI |
| **Duplicate Code** | Functions duplicate parameter checks for the same domain rule | Model a shared value object or rule once identical semantics are verified |
| **Feature Envy** | Function receives fields of another object and repeatedly manipulates them | Pass the proper object or consider Move Method to the rule owner without leaking internals |
| **Shotgun Surgery** | Adding one domain field forces edits across dozens of caller argument lists | Identify a stable domain concept and migration API; re-measure change cost |

Relationships are not one-to-one. A function with one parameter taking a system-wide **GodContext** can carry equal or worse risk than a Long Parameter List. Counting parameters after refactoring while ignoring coupling and responsibility scope leads to bad calls.

## 8. Diagnostic and Technique-Selection Workflow

### Step 1 — State the concrete risk

Never start with "the function has eight arguments." State a concrete issue such as "callers routinely swap **weightGrams** and **declaredValueVnd**" or "adding an end date forces updating many places passing two separate dates."

### Step 2 — Observe how parameters are built and consumed

Check callers, tests, change history, and related field clusters. Ask whether **weight**, **dimensions**, and **declared value** originate from one parcel or were merely assembled for one function. Verify whether helpers receiving the same parameter set truly share responsibilities.

### Step 3 — Form competing hypotheses

For example:

- **H1:** the five parcel numbers represent one domain concept; **Parcel** prevents swaps and centralizes validation.
- **H2:** each number comes from an independent source for separate steps; creating **Parcel** raises coupling without fixing the function's bloated scope.

Look for evidence that can **disprove H1**, not only confirming clues. Fields with similar names are not necessarily managed or changed together.

### Step 4 — Pick the smallest meaningful change

| Investigation finding | Consider doing | Avoid doing mechanically |
| --- | --- | --- |
| Domain concept with shared invariants | Introduce Parameter Object / Value Object | Creating an anonymous object and stuffing extra options inside |
| Caller already holds a matching object | Preserve Whole Object if function truly needs the whole concept | Passing a large object to a helper using one field |
| Function does multiple tasks | Extract Function, clarify responsibilities, Move Method | Building a giant context and passing the whole long function down |
| Many independent options for one action | Well-named Options Object with contracted defaults | Making every field optional or adding silent defaults |
| Parameters are independent and API is clear | Keep current signature, improve names or docs | Adding classes solely over parameter count |
| Many public consumers | Adapter, overload/deprecation, or API versioning | Breaking consumers immediately without a migration plan |

### Step 5 — Protect contracts, refactor in small steps

Capture baseline tests and docs; extract meaningfully named groups; keep legacy adapters where needed; run tests at public boundaries after each step. Watch same-typed parameters, null/optional semantics, defaults, units, validation rules, and object-construction side effects.

### Step 6 — Measure benefits with evidence

Useful indicators include: swap defects, caller edit scope per new requirement, tests forced to build irrelevant context, time to understand calls, and unneeded dependencies per function. **Shrinking seven parameters down to one is weak evidence of success** if the new object bloats and couples classes together.

## 9. Common Mistakes

**Using generic names.** **Args**, **Data**, **Request**, and **Context** can fit at certain boundaries, yet if they fail to explain their contents and scope, the new name adds no clarity.

**Mixing dependencies and domain data in one object.** Bundling logger, repository, connection, user, and rules into **params** hides what helpers actually need. Clarify who owns each responsibility.

**Mirroring the caller's structure blindly.** Just because a controller holds **HttpRequest** does not mean a domain service should accept the entire request, cookies, headers, and response stream.

**Building value objects without invariants—or adding unagreed invariants.** Both hurt: a meaningless wrapper adds noise, while new validation alters behavior.

**Deleting legacy signatures immediately.** Callers in other libraries or services may still depend on the old API; assess compatibility scope and migration schedules.

**Turning every choice into a boolean.** `true, false, true` is hard to read; putting them into a named-field object helps somewhat, yet flags driving distinct workflows often signal splitting actions or using enums/strategies.

**Assuming green tests prove good design.** Tests protect behavior; design quality must still be verified via clear responsibilities, sensible coupling, and practical modifiability.

## 10. Practice Scenarios

### Scenario A — Date-range reporting

A function takes **startDate**, **endDate**, **timezone**, **locale**, **includeArchived**, and **logger**. The team plans to create **ReportContext** containing all six fields.

**Question:** Which fields form a meaningful concept? Which should likely remain separate?

**Hint:** **startDate/endDate** can form **DateRange** if they express a shared interval with invariants. **timezone** may belong to the calendar date range if domain semantics require it; **locale** and **includeArchived** are formatting/filtering choices to weigh separately. **logger** is a dependency, generally outside a domain value object. Decide by behavior and data ownership, not field count.

### Scenario B — Order status transition function

**updateOrder(orderId, status, reason, performedBy, timestamp, notifyCustomer, sendEmail, retryCount)** frequently triggers edits across many files on new requirements.

**Question:** Should you wrap all eight parameters in **OrderOptions**?

**Hint:** First separate parameters belonging to the **state transition event** (status, reason, actor, timestamp) from notification and retry orchestration controls. Consider modeling **OrderTransition** if it is a domain concept with invariants, while splitting notification/retry handling if it changes for separate reasons. Do not bundle everything to mask a Long Method.

### Scenario C — Public API with many consumers

A library exports **search(query, page, pageSize, sortField, sortDirection)**. The team wants to replace it with **search(options)** and delete the old signature in a minor release.

**Question:** Can this be treated as an internal structural change?

**Hint:** No—external consumers may rely on the old signature. Plan API compatibility, overloads/adapters, versioning, and tests covering defaults, pagination, and sort direction. **Pagination** may be a meaningful group for page/pageSize; sortField/sortDirection may form **SortSpec**. Not everything has to sit in one flat object.

### Scenario D — Same type, different units

**scheduleRetry(timeoutMs, maxAttempts, backoffSeconds)** takes three **number** arguments and has already suffered positional mix-ups.

**Question:** What solution prevents errors without creating a meaningless bag?

**Hint:** Include units in names, consider branded types or duration value objects when unit safety matters across the codebase, and model **RetryPolicy** if all three express a policy with shared rules. Add boundary tests and unit checks at boundaries; avoid merely wrapping into **{ a, b, c }**.

## 11. Checklist Before Moving to a Parameter Object

1. **Symptom:** What is the real hazard—poor readability, argument swaps, wide edits, or mixed responsibilities?
2. **Meaning:** Does the new group have a clear domain name, shared invariants, or shared lifecycle?
3. **Scope:** Do receiving functions actually need all fields of the object, or just a tiny subset?
4. **Responsibilities:** Does the new object mask Long Method/Large Class or spread dependencies across layers?
5. **Contract:** Are inputs, thresholds, rounding, errors, side effects, and evaluation order preserved?
6. **Compatibility:** Are public callers still using the old signature? Do you need an adapter, overload, or deprecation?
7. **Verification:** Are boundary tests, edge cases, and before/after equivalence checks in place?
8. **Payoff:** Did clarity, modifiability, and coupling actually improve, rather than merely shortening one call line?

## Key Takeaway

- **Long Parameter List is a diagnostic signal**, never a flaw judged solely by argument count.
- **A Parameter Object earns its keep when it models a meaningful concept** with clear responsibilities, relationships, or invariants; an object named **params** fixes nothing by itself.
- **Pass only the data a function needs.** Avoid both shredding cohesive concepts into loose primitives and handing giant contexts to helpers needing one field.
- **Refactoring must preserve existing contracts.** When altering public signatures, check callers and plan adapters or migrations; changing validation or defaults is a separate business decision.
- **Use context, tests, and metrics** to choose among Introduce Parameter Object, Preserve Whole Object, Extract Function, Move Method, or leaving the design unchanged—never optimize parameter count mechanically.

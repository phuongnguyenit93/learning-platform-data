# Tracing Repeated Value Sets Across Fields, Parameters, and Call Sites

When reading source code, we sometimes notice four values—`street`, `city`, `postalCode`, and `countryCode`—appearing together as properties of a class, in the parameters of several functions, and then passed as a bundle at multiple call sites. Each individual variable may be well named, yet **the fact that they always travel together** suggests an unmodeled concept: *shipping address*.

That is a sign of **Data Clumps**. This lesson belongs to the **Data Clumps** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module and focuses on the skill of **tracing the same set of values across three places: data fields, function signatures, and call sites**. By doing so, learners can investigate responsibility and maintainability issues using context, tests, and evidence, and choose an appropriate refactoring rather than mechanically bundling variables.

Data Clumps can also appear alongside *Long Parameter List*, *Large Class*, *Duplicate Code*, *Feature Envy*, or *Shotgun Surgery*. However, the co-occurrence of several data fields is **not enough** to prove that the system needs a new class. What matters is whether the values **share meaning, share invariants, and are genuinely used together**.

## 1. What Is a Data Clump?

Data Clumps is a code smell where a **related group of data repeats** across multiple locations, yet the group lacks an appropriate design name or boundary. Repetitions may use different variable names while carrying the same business meaning.

Three places to observe:

| Location | Signal | Example | Problems That Can Arise |
| --- | --- | --- | --- |
| **Fields / properties** | Multiple records/classes contain the same related fields | `shippingStreet`, `shippingCity`, `shippingPostalCode`, `shippingCountryCode` | A single address rule must be enforced across multiple models. |
| **Parameters** | Different functions accept the same group of values | `isAddressComplete(street, city, postalCode, countryCode)` | Long signatures, easy to swap same-typed parameters, hard to enforce shared invariants. |
| **Call sites** | Callers repeatedly unpack and pass each field individually | `formatAddress(order.street, order.city, ...)` | Changing data structure may require updating many places; callers know too many details. |

**How to state a good diagnostic hypothesis:**

> "The shipping address field group appears in two models, is passed as a full set to three functions, and repeats across multiple callers. If we treat them as a `ShippingAddress`, we can clarify intent and reduce points of change, provided those places actually follow the same rules."

This hypothesis can be tested. If it turns out that billing address and shipping address have two different policies, or one function only needs the country code, merging all fields into a single data type may make the design **less clear**.

### No Fixed Count Threshold

There is no universal rule that "three values appearing three times must be extracted into a class". Sometimes two fields like `latitude` and `longitude` already form a coordinate concept worth protecting. Elsewhere, four columns appearing together in a protocol-generated DTO are a completely reasonable representation.

Look at **semantic relationships, usage, and cost of change**, rather than merely counting fields or lines of code.

## 2. Tracing the Trail: Fields → Parameters → Callers

Suppose an e-commerce system has a workflow for preparing shipping information. To make the example concrete, we use **hypothetical application rules**: street, city, and postal code must be non-empty strings after trimming leading/trailing whitespace; country code accepts only `VN` or `SG`. These are **not general address rules for every country**.

### 2.1. Step One: Find Fields That Often Travel Together

Two data types have very similar shapes:

```ts
type CountryCode = "VN" | "SG";

type CheckoutDraft = Readonly<{
  orderId: string;
  deliveryStreet: string;
  deliveryCity: string;
  deliveryPostalCode: string;
  deliveryCountryCode: CountryCode;
}>;

type ShipmentRow = Readonly<{
  orderId: string;
  destinationStreet: string;
  destinationCity: string;
  destinationPostalCode: string;
  destinationCountryCode: CountryCode;
}>;
```

`CheckoutDraft` and `ShipmentRow` do not share the same field prefix, yet both contain the **four components of a shipping address**. This is the first trail. We cannot yet conclude we should unify both types: `ShipmentRow` may be a persistence schema or integration message that must stay intact, while `CheckoutDraft` may be an internal model.

### 2.2. Step Two: Find Similar Groups in Function Signatures

```ts
function isDestinationComplete(
  street: string,
  city: string,
  postalCode: string,
  countryCode: CountryCode
): boolean {
  return street.trim().length > 0
    && city.trim().length > 0
    && postalCode.trim().length > 0
    && (countryCode === "VN" || countryCode === "SG");
}

function formatDestination(
  street: string,
  city: string,
  postalCode: string,
  countryCode: CountryCode
): string {
  return street.trim() + " | " + city.trim()
    + " | " + postalCode.trim() + " | " + countryCode;
}
```

The two functions have different purposes: **validating data** and **formatting a label**. Yet they accept the **same group of four parameters**, three of which have the same `string` type and are easy to pass in the wrong order. This is the second trail, and it also exhibits symptoms close to *Long Parameter List*.

### 2.3. Step Three: Find Repeated Passing at Call Sites

```ts
type ShipmentPreview = Readonly<{
  label: string | null;
  shipment: ShipmentRow | null;
}>;

function prepareShipment(draft: CheckoutDraft): ShipmentPreview {
  const complete = isDestinationComplete(
    draft.deliveryStreet,
    draft.deliveryCity,
    draft.deliveryPostalCode,
    draft.deliveryCountryCode
  );

  if (!complete) {
    return { label: null, shipment: null };
  }

  const label = formatDestination(
    draft.deliveryStreet,
    draft.deliveryCity,
    draft.deliveryPostalCode,
    draft.deliveryCountryCode
  );

  return {
    label,
    shipment: {
      orderId: draft.orderId,
      destinationStreet: draft.deliveryStreet,
      destinationCity: draft.deliveryCity,
      destinationPostalCode: draft.deliveryPostalCode,
      destinationCountryCode: draft.deliveryCountryCode,
    },
  };
}
```

A single function `prepareShipment` already has to **unpack the same four fields twice** to pass them into two other functions, then **copy the four values again** when building the shipment record. That is the third trail: the data clump not only repeats at declarations, it **moves together across multiple boundaries**.

In a real system, look for more callers using find-references, call hierarchy, or usage views in your IDE. Avoid searching only by the string `street`: names may vary, such as `recipientLine1` or `destinationStreet`. Finding the **same meaning** is what matters.

### 2.4. Comparison Table of the Three Trails

| Component | Field in Record | Function Parameter | Call Site |
| --- | --- | --- | --- |
| Street | `deliveryStreet` / `destinationStreet` | `street` | `draft.deliveryStreet` |
| City | `deliveryCity` / `destinationCity` | `city` | `draft.deliveryCity` |
| Postal code | `deliveryPostalCode` / `destinationPostalCode` | `postalCode` | `draft.deliveryPostalCode` |
| Country code | `deliveryCountryCode` / `destinationCountryCode` | `countryCode` | `draft.deliveryCountryCode` |

When the same set of values repeats across all three columns, there is a basis to **investigate a shared data object**. Still, before making edits, we must confirm that they describe the **shipping address at the same point in time**, rather than historical data and current data with different lifecycles.

## 3. Verification: Real Data Clump or Surface Similarity?

Finding four fields that appear together is only an **observation**. To conclude there is a Data Clump worth addressing, answer these questions:

1. **Same concept?** Do `street` and `city` at the destination genuinely represent a shipping address, or do they belong to a sender address, billing address, or event venue?
2. **Same lifecycle?** Are they created, validated, updated, and stored at the same time, or does each field have its own source?
3. **Shared invariants?** For instance, an incomplete address set cannot generate a shipment; is that check scattered across multiple places?
4. **Frequent co-change?** When adding address line 2 or changing postal code rules, which functions and classes must be updated alongside?
5. **Passed across multiple boundaries together?** Do callers usually pass the whole group, or does each consumer only need a small part?
6. **Risk of wrongful reuse if merged?** Current delivery data, historical invoice address, and account address may share the same shape but have different snapshot policies.

### The "Drop One Field" Test Is Only a Heuristic

A useful question is: **"If we remove one field, do the remaining fields still form a meaningful concept and usually travel together?"** For example, `street`, `city`, and `countryCode` can still form an address, whereas `couponPercent` sitting beside them only does so because both appear on a checkout form, not because it belongs to the address.

This test is not a theorem. Some concepts require all components, such as two-dimensional coordinates needing both latitude and longitude; dropping one value destroys the meaning. **Business semantics and data usage rules** remain the decisive criteria.

### Signs That Refute the Hypothesis

| Counter-Observation | Why Caution Is Needed |
| --- | --- |
| `billingAddress` and `shippingAddress` share the same four properties | They may share a *value type* while serving **two independent roles**; they do not necessarily change together. |
| `countryCode` and `currencyCode` often sit next to each other | Country and currency are not one concept; a single country can transact in multiple currencies. |
| One function only uses `countryCode` to compute fees | Passing the entire `ShippingAddress` can introduce unnecessary coupling. |
| Shared fields only appear in one protocol-defined DTO | The protocol may require a flat structure; do not break the schema just to avoid Data Clumps. |
| Records have similar names, but one is an old snapshot | Sharing a mutable object can inadvertently mutate historical data. |

## 4. Small Refactoring: Naming the Address Group

After confirming that the four values represent the **shipping address of an order**, we try **Introduce Parameter Object** with an explicit data type. Since this is a TypeScript example, we can start with a `type`; **no class, builder, or hierarchy is needed yet**.

### 4.1. Create a Type Representing the Same Concept

```ts
type ShippingAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: CountryCode;
}>;

type CheckoutDraft = Readonly<{
  orderId: string;
  deliveryAddress: ShippingAddress;
}>;
```

Here `ShippingAddress` changes no values; it simply states that these fields belong to **one meaningful unit of data**. `Readonly` helps restrict property reassignment through TypeScript, though it is only a type-checking guard, not a runtime freeze or deep protection for nested objects.

### 4.2. Update Functions That Need the Full Set of Values

```ts
function isDestinationComplete(address: ShippingAddress): boolean {
  return address.street.trim().length > 0
    && address.city.trim().length > 0
    && address.postalCode.trim().length > 0
    && (address.countryCode === "VN"
      || address.countryCode === "SG");
}

function formatDestination(address: ShippingAddress): string {
  return address.street.trim() + " | " + address.city.trim()
    + " | " + address.postalCode.trim()
    + " | " + address.countryCode;
}
```

Both functions **genuinely need the address components**, so accepting `ShippingAddress` simplifies their signatures and reveals intent. Do not change validation conditions, label component order, or whitespace handling in the same refactoring step.

### 4.3. Update Callers, Keeping External Schemas Intact When Needed

Suppose `ShipmentRow` is a record already consumed by another system. We can **keep the flat structure of `ShipmentRow` declared in Section 2** and use the new type only inside the code region under our control:

```ts
function prepareShipment(draft: CheckoutDraft): ShipmentPreview {
  const address = draft.deliveryAddress;
  if (!isDestinationComplete(address)) {
    return { label: null, shipment: null };
  }

  return {
    label: formatDestination(address),
    shipment: {
      orderId: draft.orderId,
      destinationStreet: address.street,
      destinationCity: address.city,
      destinationPostalCode: address.postalCode,
      destinationCountryCode: address.countryCode,
    },
  };
}
```

In this snippet, `ShippingAddress` is an **internal** model; `ShipmentRow` remains a DTO with flat fields. Mapping at the storage/integration boundary is intentional, not an "unfinished Data Clumps fix". Changing the external schema at the same time would also require considering data compatibility, migrations, and consumers.

Callers now prepare a named address:

```ts
const draft: CheckoutDraft = {
  orderId: "ORD-1",
  deliveryAddress: {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    postalCode: "550000",
    countryCode: "VN",
  },
};

const result = prepareShipment(draft);
```

Calls to `prepareShipment` no longer manually reassemble four arguments every time a helper is invoked. If the application later needs another address component, we know to check the **`ShippingAddress` model and integration boundaries**, instead of hunting down every site passing four separate variables.

### 4.4. What Changed and What Must Stay the Same?

| Part | Intended Change | What Must Be Preserved |
| --- | --- | --- |
| Internal `CheckoutDraft` | Four fields grouped into `deliveryAddress` | Exact input values and their meaning. |
| `isDestinationComplete` | From four positional parameters to one object | `true/false` result for the same data. |
| `formatDestination` | Reads from `address` instead of four parameters | Label string, trimming behavior, and component order. |
| `prepareShipment` | Passes one `address` to both helpers | Error branches, `null` results, and fields in `ShipmentRow`. |
| `ShipmentRow` at outer boundary | **Kept unchanged** for compatibility | Field names, field types, and stored raw values. |

Changing the shape of `CheckoutDraft` still impacts callers and tests that construct drafts. If this is a public API, an adapter or versioning plan is required; **you cannot call a public shape change a compatibility-free refactoring**.

## 5. Using Tests to Verify the Grouped Data Clump

To test well, do not just test `isDestinationComplete` in isolation. The observable output of `prepareShipment` matters: **the same data must produce the same label, the same shipment content, and the same result for incomplete addresses**.

Example with Vitest (assuming the types and `prepareShipment` are exported from the module under test):

```ts
import { expect, it } from "vitest";
import { prepareShipment } from "./shipping";

it("produces unchanged label and record values", () => {
  const preview = prepareShipment({
    orderId: "ORD-1",
    deliveryAddress: {
      street: " 12 Tran Phu ",
      city: " Da Nang ",
      postalCode: "550000",
      countryCode: "VN",
    },
  });

  expect(preview).toEqual({
    label: "12 Tran Phu | Da Nang | 550000 | VN",
    shipment: {
      orderId: "ORD-1",
      destinationStreet: " 12 Tran Phu ",
      destinationCity: " Da Nang ",
      destinationPostalCode: "550000",
      destinationCountryCode: "VN",
    },
  });
});

it("does not create a shipment for an incomplete address", () => {
  const preview = prepareShipment({
    orderId: "ORD-2",
    deliveryAddress: {
      street: "  ",
      city: "Da Nang",
      postalCode: "550000",
      countryCode: "VN",
    },
  });

  expect(preview).toEqual({ label: null, shipment: null });
});
```

In this example, address data is **trimmed when displaying the label**, whereas fields stored in `ShipmentRow` **retain their raw values**. If a refactoring silently stored trimmed strings instead, that would be an external value change requiring separate contract confirmation. The test intentionally distinguishes these two behaviors.

You should add tests for each empty field, unsupported country codes at **runtime boundaries**, whitespace-only cases, re-passing from callers, and persistence integration. With real data arriving from HTTP/JSON, TypeScript union types **do not validate automatically at runtime**: a parser/validator is needed at the ingress boundary.

### Evidence to Collect Beyond Unit Tests

- **Before/after diff:** Did validation or formatting formulas change? Did any caller accidentally pass `city` into `postalCode`?
- **Contract tests:** If `ShipmentRow` is an external message, are field names and JSON shape preserved?
- **Integration tests:** When creating orders and shipments, are values saved/read in the right columns?
- **Live call paths:** Is any caller passing billing address instead of shipping address?
- **Historical bug data:** Did past bugs occur when adding address fields, changing validation, or updating mappings?

Green tests **only prove the checked cases**; they do not automatically guarantee full system equivalence. For code that writes to databases or emits events, side effects and operation order must also be protected.

## 6. Do Not Bundle Data That Only Coincidentally Appears Together

Data Clumps are about **semantic** relationships, not type correlations. Appearing together in a form or class does not mean fields belong to one concept.

### 6.1. Shipping Address and Billing Address

```ts
type Checkout = Readonly<{
  shippingAddress: ShippingAddress;
  billingAddress: ShippingAddress;
}>;
```

Using the same **value type** can make sense, but they must remain **two distinct roles**. Users may choose a billing address different from the shipping address. Moreover, an issued invoice may need a historical address snapshot that must not change when the customer profile changes.

If billing address rules differ significantly from shipping rules, separate `BillingAddress` and `ShippingAddress` types—or a shared base component with distinct policies—may be needed. Do not force two address types under the same policy just because they share four fields.

### 6.2. A Helper Needing Only Part of the Data

Suppose the shipping fee depends only on country code and weight:

```ts
function calculateShippingFeeVnd(
  countryCode: CountryCode,
  weightGrams: number
): number {
  const base = countryCode === "VN" ? 25_000 : 90_000;
  return base + Math.max(0, Math.ceil(weightGrams / 1_000) - 1) * 5_000;
}
```

In this hypothetical example, the function **does not need** `street`, `city`, or `postalCode`. There is no reason to change it to `calculateShippingFeeVnd(address, weightGrams)` just so every function takes `ShippingAddress`. If a function only uses `address.countryCode`, passing the full object can increase coupling and expose unnecessary details.

At the call site, you can call `calculateShippingFeeVnd(address.countryCode, weightGrams)`. Grouping data where appropriate and **keeping inputs minimal elsewhere** do not contradict each other.

### 6.3. Same Set of Fields, Different Points in Time

`shippingAddress` in a shopping cart is **editable** data, while the address on an issued shipment is a **point-in-time record**. Even with the same value type, the two objects must not share mutable state. If a snapshot is needed, create a separate value at the order-confirmation boundary; do not share an object that could be mutated later and inadvertently rewrite history.

In TypeScript, `Readonly` provides protection during type-checking; it **does not freeze objects at runtime**. If the application receives mutable objects from JavaScript or external libraries, consider copying/validating as required by the contract.

## 7. Choosing a Refactoring Technique Backed by Evidence

Finding a data clump does not mean there is only one way to fix it. Common techniques include:

| Technique | When to Try It | Risks to Verify |
| --- | --- | --- |
| **Introduce Parameter Object** | Several related parameters are always passed together across multiple functions. | Is the new object genuinely a concept, or just hiding a long list? |
| **Extract Class / Extract Value Object** | A group of fields shares a responsibility, invariants, or behavior. | Data ownership, mutability, serialization, and caller impact. |
| **Preserve Whole Object** | Caller already holds a sensible object; helper needs its related fields. | Do not pass a large aggregate if the helper only uses one field. |
| **Move Method** | Behavior primarily operates on the data group and may belong to the object owning it. | Avoid moving logic into the new class when the policy actually belongs to another service. |
| **Keep DTO flat, map at boundary** | External schema, ORM, or protocol requires preserving compatibility. | Mapping must be complete; old and new data must be reconciled. |
| **Keep as-is and document contract** | Clump is small, few callers, framework/performance reasons, causes no confusion. | Ensure decision is context-driven, not ignoring known bugs. |

### No Need to Create a Class Just Because There Are Four Properties

If `ShippingAddress` only carries data from callers to a formatter, a `type` or interface may be enough. If meaningful invariants or behaviors like `formatLabel` or `withPostalCode` need protection, a value object with a factory can be considered. Yet **moving every operation into the new class** is not necessarily good: delivery-zone checks may require an external service, and shipping-fee policies still have their own owner.

### Grouping Data Does Not Replace Responsibility Design

When a large class manages addresses, inventory, payment, promo codes, and emails, creating a `ShippingAddress` only addresses the data clump. *Large Class* or *Long Method* may still remain. Choose **one small, targeted change with clear tests**, then evaluate the next need.

## 8. Tracking Evidence in a Real Codebase

You do not need to start by writing a program to scan every variable. An IDE and a short tracking table suffice:

| Place to Observe | How to Find | Evidence to Record |
| --- | --- | --- |
| Fields in records/classes | Inspect models, DTOs, entities with similar field groups | Field names, meaning, lifecycle, validation, schemas that must remain intact. |
| Function/method signatures | Search functions accepting corresponding parameter groups | Whether functions need the full set or only parts; whether parameter order gets swapped. |
| Call sites | Find Usages / call hierarchy | Frequency of unpacking and re-passing the group, number of affected callers. |
| Change history | Inspect diffs/commits touching these fields | Which fields are added/edited together; whether edits repeat across many files. |
| Bugs/tests | Review mapping bugs, missing fields, mismatched validation, contract tests | Whether the risk is real or merely an aesthetic hypothesis. |
| Performance/integration | Inspect boundaries and hot paths when needed | Whether there is copy overhead, serialization cost, or compatibility breakage risk. |

Counts can **guide investigation** rather than serve as mechanical scoring: how many places repeat the field set, how many callers must change when adding a field, how many bugs stemmed from mis-mapping, test coverage levels, and how often fields change together.

For example, if the address group appears in **one API-mandated DTO and one single mapper**, the repetition is intentional. If it appears across **multiple domain models, multiple helpers, and multiple callers**, where adding a field forces mass edits, the evidence for creating a shared concept is stronger. Count alone does not prove bad design.

### Tracing Diagram

```mermaid
flowchart LR
    A["Fields: CheckoutDraft"] --> B["Group street / city / postal / country"]
    C["Fields: ShipmentRow"] --> B
    B --> D["Parameters: validate & format"]
    D --> E["Call sites: prepare shipment"]
    E --> F{"Same meaning and invariants?"}
    F -- "Yes" --> G["Try ShippingAddress + tests"]
    F -- "Unclear" --> H["Read callers, specs, bug history"]
    H --> F
    F -- "No" --> I["Keep separate roles"]
```

The goal of tracing is to **describe a concept and ownership boundary**, not merely highlight matching variable names.

## 9. Common Mistakes

**Merging only because fields share names or types.** `countryCode` in an address and in a tax policy may serve different purposes. Verify semantics and business rules before reusing.

**Bundling all parameters into a giant "context".** A `CheckoutContext` containing address, cart, user, discount, payment, and logger may give functions fewer parameters while increasing hidden coupling. Data Clumps improve when the new group is **semantically cohesive**, not just wrapped in an object name.

**Migrating all callers at once without tests.** When an API has many consumers, try one area first, build an adapter, or migrate incrementally where appropriate. A huge diff easily hides field-mapping bugs.

**Changing validation rules while grouping data.** For instance, `postalCode` was previously allowed to be empty, but the new class enforces six digits. That is a behavior change, not a pure refactoring; confirm the spec and write acceptance tests.

**Replacing snapshot data with a shared mutable object.** A profile address edit could accidentally modify an address on an old invoice. Define lifecycle, ownership, and copying rules.

**Trying to remove all flat fields from DTOs/databases.** A storage protocol may force keeping the old schema. You can represent the concept cleanly in the domain layer and map it at system ingress/egress.

**Making a helper depend on the whole object when it needs one field.** That can increase *Feature Envy* or coupling. Accept the full `ShippingAddress` when genuinely handling an address; do not use it as a "whatever data is needed" carrier.

**Assuming a type alias/class guarantees valid data.** JSON and JavaScript runtimes do not enforce TypeScript types at runtime. When invariants must be protected, use parsers, validation, and boundary tests.

**Equating duplication with a defect.** Having the same set of values across two independent boundaries can be an intentional choice. Duplicating a schema for compatibility, auditing, or historical retention is sometimes safer than sharing mutable references.

## 10. Exercise: Tracing a Time-Range Clump

Suppose a report-scheduling application uses this data:

```ts
type ReportRequest = {
  startAt: Date;
  endAt: Date;
  timeZone: string;
  reportType: "sales" | "inventory";
};

type ScheduledExport = {
  rangeStartAt: Date;
  rangeEndAt: Date;
  rangeTimeZone: string;
  destinationEmail: string;
};

function formatRange(
  startAt: Date,
  endAt: Date,
  timeZone: string
): string {
  return startAt.toISOString() + " -> " + endAt.toISOString()
    + " @ " + timeZone;
}

function isRangeValid(
  startAt: Date,
  endAt: Date,
  timeZone: string
): boolean {
  return Number.isFinite(startAt.getTime())
    && Number.isFinite(endAt.getTime())
    && startAt.getTime() <= endAt.getTime()
    && timeZone.trim().length > 0;
}

function previewReport(request: ReportRequest): string | null {
  if (!isRangeValid(
    request.startAt, request.endAt, request.timeZone
  )) return null;

  return formatRange(
    request.startAt, request.endAt, request.timeZone
  );
}
```

The illustrative code treats `timeZone` as a non-empty string and **does not yet check for a valid IANA time zone identifier**; this is a hypothetical limitation of the example, not complete production timezone validation.

**Question 1:** Point out the Data Clumps evidence across **fields, parameters, and callers**. Which set of data can be named?

**Question 2:** Propose a small step to reduce passing three separate values without changing validation semantics or the preview string.

**Question 3:** If `ScheduledExport` is an external schema that must stay intact, what should be done? If this data is a snapshot used in audit reports, what risk occurs when sharing mutable objects?

**Question 4:** If sales reports use the half-open interval `[startAt, endAt)` while the scheduling screen treats the end date as **inclusive**, should both be merged directly into one `DateRange` with shared behavior?

### Solution Hints

The three fields `startAt`, `endAt`, and `timeZone` appear in `ReportRequest`, have a similar meaning in `ScheduledExport`, and are passed as a set in `formatRange`, `isRangeValid`, and `previewReport`. A candidate concept is `ReportPeriod`:

```ts
type ReportPeriod = Readonly<{
  startAt: Date;
  endAt: Date;
  timeZone: string;
}>;

function isPeriodValid(period: ReportPeriod): boolean {
  return Number.isFinite(period.startAt.getTime())
    && Number.isFinite(period.endAt.getTime())
    && period.startAt.getTime() <= period.endAt.getTime()
    && period.timeZone.trim().length > 0;
}

function formatPeriod(period: ReportPeriod): string {
  return period.startAt.toISOString() + " -> "
    + period.endAt.toISOString() + " @ " + period.timeZone;
}
```

You can replace the three fields in the internal model with `period: ReportPeriod`, then call `isPeriodValid(request.period)` and `formatPeriod(request.period)`. The expressions preserve the example's semantics, so before/after output comparison tests are feasible.

If `ScheduledExport` has a public schema, you can preserve `rangeStartAt`, `rangeEndAt`, and `rangeTimeZone` at the boundary and map from `ReportPeriod` internally. Do not share mutable `Date` objects with historical records if the contract requires a snapshot; shallow `Readonly` on the outer object does not prevent calling mutating methods on `Date`. Copy the timestamp value or use an appropriate immutable representation.

The final point is critical: if two places have **different inclusive/exclusive end-boundary rules**, merging their handlers into the same `ReportPeriod` can alter behavior. Check whether they truly represent the same concept or need two explicit policies/types. Merging data structure does not automatically mean merging all business rules.

### Worthwhile Test Cases

| Case | Example Expectation |
| --- | --- |
| `startAt` before `endAt`, non-empty timezone | `isPeriodValid` returns `true`. |
| Equal timestamps | Valid because `<=` is used; do not switch to `<` during refactoring. |
| `startAt` after `endAt` | `false`. |
| An invalid `Date` | `false`, without accidentally throwing during validation check. |
| Timezone is whitespace-only string | `false`. |
| Valid preview | Preserves ISO ordering, separator characters, and timezone in output. |

## 11. Checklist for Identifying Data Clumps

Before proposing a refactoring, ask yourself:

1. **Which value set travels together?** Have field names, parameters, and corresponding call sites been listed?
2. **Do they share the same meaning?** Or do they merely look structurally similar while having different policies, roles, or lifecycles?
3. **Is any shared invariant duplicated?** Which places must validate or normalize the same rule?
4. **Is there evidence of maintenance pain?** Callers repeatedly passing, swapping order, edits across many places when adding a field, bug history?
5. **Do all consumers need the full set?** Functions using only one component can keep receiving a smaller parameter.
6. **Does the candidate object have a clear name and owner?** Does it genuinely form a business concept?
7. **Should we use a type, value object, or keep a flat DTO?** Are behavior, validation, immutability, or external compatibility needed?
8. **What is the smallest scope of change?** Can we migrate one area and use an adapter instead of rewriting multiple layers?
9. **Is the contract protected by tests?** Return values, error branches, external schemas, side effects, snapshots, and boundary data?
10. **Is a stopping condition set?** If the new group only adds indirection, re-evaluate benefits before expanding further.

**Key takeaway:** To identify *Data Clumps*, do not stop at a long field list. **Trace the same set of values from its declaration, through function signatures, down to call sites**, then examine semantics, invariants, change history, and each consumer's actual needs. Only bundle them when the new boundary clarifies responsibilities, reduces the risk of mix-ups, and can be verified without unintentionally changing behavior.

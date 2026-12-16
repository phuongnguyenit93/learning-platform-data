# Identifying Recurring Data Clumps That Appear Together

## Learning Objectives

In the **Data Clumps** chapter, we study **Data Clumps**: groups of values or data fields that frequently appear together in multiple places in a program, yet have not been modeled as an explicit concept. When a property of the group changes, developers may have to update multiple function signatures, constructors, classes, or payloads and easily miss a location.

Data Clumps belong to the **code smell** identification process alongside **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**. A smell is a **signal to investigate**, not a conclusion that the code is definitely wrong. The goal is to use context, tests, and maintenance evidence to determine when repeated values truly belong to a concept before considering refactoring.

After this lesson, you can:

- Identify recurring data clumps in **function parameters**, **class fields**, **local variables**, **constructors**, and **data exchange contracts**.
- Distinguish **syntactic co-location** from **cohesion in meaning and business invariants**.
- Map where a group of values is passed and used; trace the impact of adding, removing, or renaming a field.
- Recognize when **Data Clumps** accompany Long Parameter List, Duplicate Code, Large Class, or Shotgun Surgery.
- Choose a conditional treatment: `Introduce Parameter Object`, `Extract Class`, value object, narrow projection, or **leave as-is**; verify the result with tests.

## 1. What Is a Data Clump?

Suppose several functions all accept:

```ts
streetLine: string,
wardCode: string,
districtCode: string,
provinceCode: string
```

And the same group of fields also appears in a shipping-label builder object or a delivery record. These values may together represent a **delivery destination address**. If every place passes four separate values on its own, the code has to repeatedly maintain an unnamed data structure.

That is a **Data Clumps candidate**: a group of fields that tends to travel together across multiple contexts and likely represents a concept that should be modeled.

The word "often" should be understood through **evidence in the codebase and domain**, without a universal count threshold. Three or four parameters repeated in a few places is an obvious signal, but even just two values like `amount` and `currency` can form an important concept if they share an invariant. Conversely, multiple fields standing next to each other do not automatically warrant merging.

### Three Layers of Evidence

| Layer of Evidence | Question | Example |
| --- | --- | --- |
| **Syntactic** | Which group of values repeats across multiple signatures, fields, or payloads? | `streetLine`, `wardCode`, `districtCode`, `provinceCode` in three functions |
| **Semantic** | Do the values express the same concept or rule? | Four fields describe a single delivery address |
| **Change Behavior** | When a business requirement changes, which places must change together? | Adding a new region code forces updates across many call sites and serializers |

**Syntactic duplication generates a hypothesis. Semantic cohesion and change evidence help decide whether to introduce an abstraction.**

A useful question is: *"If we remove one of the fields in this group, do the remaining fields still express the full meaning that the functions need?"* If the answer is usually "no", the group may contain an unnamed concept. Still, this remains only a thought experiment: some datasets contain optional fields, or separate business rules need to be kept apart.

## 2. Where Do Data Clumps Appear?

Data Clumps are not limited to long function signatures.

| Location | Observable Signal | What to Check |
| --- | --- | --- |
| **Function parameters** | A set of `startAt`, `endAt`, `zoneId` passed through multiple methods | Do they share the concept of a "time range with a time zone"? |
| **Constructors** | Multiple classes all accept `amount` and `currency` | Do they share currency, unit, and rounding invariants? |
| **Class fields** | Multiple classes copy address fields with the same names and meaning | A `DeliveryAddress` or shared data type may be missing |
| **Local variables** | Multiple blocks compute `minPrice`, `maxPrice`, `currency` in sequence and pass them on | Do these variables share a lifecycle and validation rules? |
| **DTOs, events, API payloads** | A group of JSON keys repeats across messages | Is it a shared domain concept or independently versioned snapshots? |
| **Configuration** | Each client repeats `host`, `port`, `timeoutMs` | Do they share a single connection configuration or have per-client policies? |

**Easiest to spot** are groups of fields in the same order across multiple parameter lists. **Easiest to miss** are groups with different naming conventions but the same meaning, such as `startTimestamp` in a service and `fromUtc` in a DTO. Do not merge based on similar names alone; verify units, time zones, and contracts.

## 3. Running Example: Delivery Address Data Group

Consider three illustrative TypeScript functions:

```ts
function formatDestination(
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
): string {
  return [streetLine, wardCode, districtCode, provinceCode].join(", ");
}

function buildShippingLabel(
  orderId: string,
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
) {
  return {
    orderId,
    destination: formatDestination(
      streetLine, wardCode, districtCode, provinceCode
    )
  };
}

function createDeliveryDraft(
  orderId: string,
  streetLine: string,
  wardCode: string,
  districtCode: string,
  provinceCode: string
) {
  return { orderId, streetLine, wardCode, districtCode, provinceCode };
}
```

These functions are intentionally kept simple. The values `wardCode`, `districtCode`, and `provinceCode` are **codes**, not postal-standard display names. `formatDestination` merely joins strings to illustrate data passing; it should not be treated as a real-world shipping label address formatter. There is no I/O in this example.

### 3.1. What Can Be Observed?

There are **four repeated fields** across all three signatures. Both `buildShippingLabel` and `createDeliveryDraft` also include `orderId`, but `orderId` is not part of the address; it identifies the order using that address.

| Function | `streetLine` | `wardCode` | `districtCode` | `provinceCode` | `orderId` |
| --- | :---: | :---: | :---: | :---: | :---: |
| `formatDestination` | ✓ | ✓ | ✓ | ✓ | – |
| `buildShippingLabel` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `createDeliveryDraft` | ✓ | ✓ | ✓ | ✓ | ✓ |

This is a **co-occurrence matrix**. It reveals a repeated group clear enough to ask: "Are we passing around a `DeliveryAddress` without calling it by that name?"

### 3.2. What Does This Observation *Not* Yet Prove?

We cannot yet assert that:

- The region codes across all functions belong to the **same administrative boundary catalog version**.
- The delivery address and billing address share the **same validation rules**.
- Every consumer needs **all** four fields.
- Adding a value object will automatically validate the relationship among ward, district, and province.
- Changing the code structure is enough to preserve serializers or public APIs.

Those are **things to verify** if the refactoring touches them.

### 3.3. Data Group Diagram

```mermaid
flowchart LR
    A["formatDestination"] --> D["streetLine + wardCode + districtCode + provinceCode"]
    B["buildShippingLabel"] --> D
    C["createDeliveryDraft"] --> D
    D --> V["Candidate: DeliveryAddress"]
    B --> O["Separate orderId"]
    C --> O
```

The group of four fields is an **object-creation candidate**, while `orderId` remains task-specific data.

## 4. How Do We Know Values Truly Belong Together?

Counting occurrences alone is not enough. Use five questions:

1. **Same concept?** Can we give the group a clear noun or noun phrase, such as "Delivery address", "Effective period", or "Amount and currency"?
2. **Same invariants?** Does the group have rules that must hold simultaneously, such as `startAt <= endAt`, `amount` paired with `currency`, or consistent region codes?
3. **Same lifecycle?** Are those values created, validated, modified, and stored at the same time?
4. **Same consumers?** Do the functions requiring this group actually use most of the fields, or only a small subset?
5. **Same reason to change?** When policies about that concept change, are the fields usually updated together?

Examples:

| Candidate Clump | Preliminary Assessment | Needs Verification |
| --- | --- | --- |
| `amountVnd`, `currencyCode` | Possibly a monetary value | If `amountVnd` is always fixed to VND, is adding `currencyCode` redundant or contradictory? |
| `startAt`, `endAt`, `timeZoneId` | Possibly a time window | Are start/end instants or local wall-clock times? What are the DST rules? |
| `latitude`, `longitude` | Possibly coordinates | What are the coordinate system, precision, bounds, and null handling? |
| `email`, `phone`, `studentId` | May merely co-occur on a profile screen | Fields have separate lifecycles and rules; unlikely to form a shared value object |
| `shippingStreet`, `shippingDistrict` | Possibly a delivery address | How does it differ from a billing address and what are each type's business rules? |

A **meaningful Data Clump** usually exists because the program is repeatedly representing an unmodeled concept. If a group only appears together because an API returns many columns or a summary report aggregates them, merging them can produce the wrong model.

## 5. Distinguishing Data Clumps from Related Code Smells

| Code Smell | Focus | Relationship to Data Clumps |
| --- | --- | --- |
| **Long Parameter List** | A function takes too many parameters; calls are hard to read | Data Clumps are **groups of related parameters repeated across multiple places**; a parameter list can be long even when parameters do not form a clump |
| **Duplicate Code** | Multiple places repeat logic or code structure | Data Clumps can exist **even when the algorithms in each place are completely different** |
| **Large Class** | A class holds too many responsibilities, states, and methods | Repeated field groups across classes may signal a missing value object; this does not by itself prove the whole class is too large |
| **Feature Envy** | A method knows or manipulates too much of another object's data | Extracting a data group can clarify ownership; however, moving a method must be based on invariants, not access counts |
| **Shotgun Surgery** | A small change requires edits scattered across many places | Data Clumps can be a cause: adding a field to an unnamed concept forces changes across many signatures and call sites |

For example, a function accepting 12 parameters including `logger`, `timeout`, `filePath`, and other operational options may suffer from **Long Parameter List** without having any cohesive business group suitable for a value object. Conversely, `amount`–`currency` pairs repeated across APIs can be Data Clumps even though each function only accepts two parameters.

**Do not mechanically map one symptom to a single refactoring technique.**

## 6. Illustrative Refactoring: Introduce Parameter Object

After confirming that the four fields represent the same **delivery address**, we can create a named data type:

```ts
type DeliveryAddress = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;

function formatDestination(address: DeliveryAddress): string {
  return [
    address.streetLine,
    address.wardCode,
    address.districtCode,
    address.provinceCode
  ].join(", ");
}

function buildShippingLabel(orderId: string, address: DeliveryAddress) {
  return {
    orderId,
    destination: formatDestination(address)
  };
}

function createDeliveryDraft(orderId: string, address: DeliveryAddress) {
  return {
    orderId,
    streetLine: address.streetLine,
    wardCode: address.wardCode,
    districtCode: address.districtCode,
    provinceCode: address.provinceCode
  };
}
```

This is an **illustrative refactoring** that preserves the string concatenation and returned object structure from the example. Receiving functions can state `DeliveryAddress` explicitly in their signatures; callers no longer need to memorize the order of four parameters.

A call site becomes easier to read:

```ts
const deliveryAddress: DeliveryAddress = {
  streetLine: "12 Nguyen Trai",
  wardCode: "W01",
  districtCode: "D01",
  provinceCode: "P01"
};

const label = buildShippingLabel("ORDER-42", deliveryAddress);
const draft = createDeliveryDraft("ORDER-42", deliveryAddress);
```

The region codes above are **illustrative values only**; they do not assert that the address is valid or belongs to a real administrative unit.

### What Improves

- **Concept naming:** the entire group has the name `DeliveryAddress`.
- **Fewer ordering mistakes:** missing or misplaced fields are easier to spot when constructing the object.
- **Reduced scattered changes:** when the address contract changes, there is a named type to update and check usages against.
- **Increased valid reuse:** functions needing an address can accept a single properly constructed value.

### What Is *Not* Guaranteed

- TypeScript's `Readonly` checks types primarily **at compile time**; it does not freeze the object at runtime, nor does it protect business invariants.
- Region codes are not yet validated against an administrative catalog, and there is no check on the `wardCode`–`districtCode`–`provinceCode` combination.
- Not all functions and modules should necessarily depend on the **entire** `DeliveryAddress`.
- If legacy APIs or messages pass flat fields, the data exchange contract must be preserved and mapped at the appropriate boundary.

**Creating a shared type is a code-model change; adding validation or changing data representation can be a separate behavioral change that requires explicit verification.**

## 7. When Should You Create a Value Object with Invariants?

If places that create and use an address frequently repeat the same checks—such as required fields not being blank or region codes forming a valid hierarchy—a **value object** can enforce those rules at creation time.

A separate example for a **non-empty** condition:

```ts
type DeliveryAddressData = Readonly<{
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
}>;

function createDeliveryAddress(data: DeliveryAddressData): DeliveryAddressData {
  const values = [
    data.streetLine,
    data.wardCode,
    data.districtCode,
    data.provinceCode
  ];
  if (values.some(value => value.trim().length === 0)) {
    throw new Error("INVALID_DELIVERY_ADDRESS");
  }

  return Object.freeze({
    streetLine: data.streetLine.trim(),
    wardCode: data.wardCode.trim(),
    districtCode: data.districtCode.trim(),
    provinceCode: data.provinceCode.trim()
  });
}
```

The factory above performs **validation and normalization**; if the original code accepted whitespace-only strings, this is no longer a pure refactoring. Add this only after the rule is confirmed and covered by tests. Because the fields in the example are primitive strings, `Object.freeze` freezes the direct properties; with nested objects, shallow `freeze` does not protect the entire data tree.

Another consideration: verifying **validity across administrative codes** may depend on point-in-time lookup tables or external systems. Do not arbitrarily stuff network queries into the constructor of an object meant for pure computation. Catalog verification can be separated into a service layer or a dedicated component, which then constructs the validated value.

### Data Clumps Do Not Have to Become a Class

`Introduce Parameter Object` can start with a `type`, interface, or record. Create a class/value object with behavior only when **invariants, rules, and methods tied to the data** are genuinely needed. A class with only a constructor and getters for every field can increase file count without improving design.

## 8. Choosing the Right Boundary: Do Not Over-Bundle

One risk of refactoring Data Clumps is growing a **God Parameter Object**: stuffing everything sitting nearby into one huge object.

Example:

```ts
type ShipmentEverything = {
  orderId: string;
  customerId: string;
  recipientPhone: string;
  streetLine: string;
  wardCode: string;
  districtCode: string;
  provinceCode: string;
  weightGrams: number;
  prepaid: boolean;
  requestId: string;
};
```

This object may fit as an **input command for a use case** if that use case genuinely needs every field. However, it is usually **unsuitable to pass into every function** that only needs an address, shipping fee, or tracking code.

Distinguish between:

- `DeliveryAddress`: delivery destination data group and related invariants.
- `ParcelSpec`: dimensions, weight, and item type if together they form parcel specifications.
- `RecipientContact`: contact information, which has its own lifecycle and protection requirements.
- `CreateShipmentCommand`: orchestration command that may include the above groups and order ID; not necessarily used directly inside low-level calculations.

This is a **conceptual separation suggestion**, not a mandate to always create four types. Evaluate each group based on consumers, change patterns, and dependency cost.

### Example: Two Structurally Similar Groups with Different Semantics

```ts
type BillingAddress = Readonly<{
  streetLine: string;
  districtCode: string;
  provinceCode: string;
}>;

type DeliveryAddress = Readonly<{
  streetLine: string;
  districtCode: string;
  provinceCode: string;
}>;
```

Both types have the same structure, yet **billing address** and **delivery address** can have different lifecycles, edit permissions, and required rules. In TypeScript, they may be structurally compatible at the type level; that does not prove they share the same business concept. A smaller shared component can be used if the invariants are confirmed to be truly identical, but they should not be merged wholesale just to eliminate a few declaration lines.

## 9. "Pass the Whole Object" or "Pass Selected Fields"?

Not every function that needs `districtCode` needs all of `DeliveryAddress`.

Suppose a regional surcharge calculator only cares about `districtCode` and `provinceCode`. Giving it a full address object can widen dependencies and expose it to unrelated street addresses.

| Consumer's Need | Potentially Suitable Option |
| --- | --- |
| Needs the full address and its invariants | Pass `DeliveryAddress` |
| Only needs the region code pair with shared rules | Create `DeliveryRegion` or pass the exact pair if simple |
| Needs behavior from an object owning the rules | Call a well-named operation on the object/domain service |
| Only needs a snapshot across an API, queue, or module | Create a DTO/projection with the exact fields needed |
| Only takes two independent, clear values | Can **keep** two parameters; creating an object is not mandatory |

**A narrow type is not necessarily a narrow object at runtime.** For example, in TypeScript:

```ts
type RegionView = Pick<DeliveryAddress, "districtCode" | "provinceCode">;

// Still holds the full object at runtime:
const view: RegionView = deliveryAddress;

// Create an actual projection if data exposure must be limited:
const regionOnly: RegionView = {
  districtCode: deliveryAddress.districtCode,
  provinceCode: deliveryAddress.provinceCode
};
```

The variable `view` only has a narrow declared type; if serialized, the underlying object can still carry `streetLine` and `wardCode`. For integration contracts or flows that need data minimization, construct a new projection explicitly.

## 10. How to Investigate Data Clumps in a Codebase

### Step 1 — Pick a Candidate from a Concrete Maintenance Pain Point

Do not start by "creating a class for every trio of parameters". Start from a meaningful situation:

> "Every time we add a delivery address field, the team has to edit multiple functions for label generation, draft saving, and display, and bugs happen from missing fields."

That is a scattered-change signal that may relate to Data Clumps and Shotgun Surgery.

### Step 2 — Find Repeated Locations

Use **Find References**, search signatures and call sites in the IDE; look for matching field names, getters, JSON keys, DTOs, or mappings. Watch for aliases and different names across modules, but do not merge them before verifying their meaning.

Build an investigation table:

| Location | `streetLine` | `wardCode` | `districtCode` | `provinceCode` | Role |
| --- | :---: | :---: | :---: | :---: | --- |
| Address formatting function | ✓ | ✓ | ✓ | ✓ | Presentation |
| Label creation command | ✓ | ✓ | ✓ | ✓ | Label output |
| Save delivery draft | ✓ | ✓ | ✓ | ✓ | Persistence |
| Regional surcharge calculation | – | – | ✓ | ✓ | Calculation |
| Send delivery notification | – | – | – | – | Does not use address |

The group of four fields appears together in three places. The surcharge calculation uses only two region codes: this is a sign to consider **a projection or sub-concept** instead of dragging the entire address into every function.

### Step 3 — Analyze Relationships and Ownership

- Are the fields created from the same data source and required to conform to a single rule?
- Who has permission to update them? Are there historical addresses that must not be edited?
- Do places use them at different points in time, such as order-time address vs. current address?
- Do callers outside the repository depend on legacy signatures or payloads?
- Does any serializer/framework automatically bind parameters by name or position?

If the answers are unclear, record **hypotheses and unknowns** before editing.

### Step 4 — Cross-Check Change History

A parameter group that frequently changes together when adding new requirements can be evidence of a concept. However, **change coupling** metrics can be noisy due to bulk renames, formatting, or broad migrations. Read a few representative changes to tell whether they changed together **for one rule** or merely happened to sit in the same commit.

### Step 5 — Decide Whether to Keep As-Is or Extract

A candidate should be extracted when it helps **name a concept, protect invariants, reduce confusion, or curb cascading changes**. If it only appears twice, differs in semantics, and poses no real maintenance risk, keeping the parameters separate may be better.

### Step 6 — Define Completion Criteria

For example: "All three locations use a named `DeliveryAddress`; formatted output and persisted field values are unchanged; all verified callers still work; `streetLine` is not passed to the surcharge calculator that only needs region codes."

## 11. How Can Refactoring Help?

| Confirmed Situation | Technique to Consider | Key Condition |
| --- | --- | --- |
| Parameter group repeats across multiple methods | **Introduce Parameter Object** | Fields belong to the same concept and contract |
| Field group has clear invariants and behavior | **Value Object/Extract Class** | Shared validation rules and clear data ownership |
| Multiple fields of an existing object are always passed separately | **Preserve Whole Object** | Receiver genuinely needs the whole object; no excess state leaked |
| Caller only needs a subset of data | **Narrow Projection/DTO** | Preserve meaning and contract version at boundaries |
| Multiple functions independently validate the same fields | **Centralize Validation**, when appropriate | Rules are identical; does not unintentionally alter timing or error codes |
| Similar clumps with different business domains | **Keep separate** or share small sub-components | Do not force one abstraction onto two distinct lifecycles |

You may also need **Extract Function** to isolate logic receiving the data group, or **Move Method** if an operation belongs near the state owning the rule. However, **Data Clumps do not dictate the same technique** in every context.

## 12. Verification Before and After Changes

A true refactoring must preserve observable behavior. For the address example, check:

| Scenario | What Must Be Preserved |
| --- | --- |
| Valid address with four fields | `formatDestination` produces the exact same string before/after extraction |
| Build shipping label | `orderId` and `destination` value remain unchanged |
| Create delivery draft | Field names and stored values remain unchanged |
| Caller passing the same address to multiple functions | Ward, district, and province codes are not swapped |
| API using flat payload | External schema stays compatible or has a planned migration adapter |
| Invalid address | Error handling remains unchanged for pure refactoring; new validation needs its own tests and requirements |
| Versioned address regions | Old data is not misread as current data when switching abstractions |
| Unnecessary fields | Region-only calculation does not start receiving street names or PII |

Example functional checks for the extraction:

```ts
// Illustrative pseudo-test: use the project's assertion library when implementing.
const address: DeliveryAddress = {
  streetLine: "12 Nguyen Trai",
  wardCode: "W01",
  districtCode: "D01",
  provinceCode: "P01"
};

expect(formatDestination(address))
  .toBe("12 Nguyen Trai, W01, D01, P01");

expect(buildShippingLabel("ORDER-42", address))
  .toEqual({
    orderId: "ORDER-42",
    destination: "12 Nguyen Trai, W01, D01, P01"
  });

expect(createDeliveryDraft("ORDER-42", address))
  .toEqual({
    orderId: "ORDER-42",
    streetLine: "12 Nguyen Trai",
    wardCode: "W01",
    districtCode: "D01",
    provinceCode: "P01"
  });
```

When moving from discrete parameters to an object, keep **characterization tests** before making changes to protect existing behavior, then cross-check against **confirmed business rules**. If existing behavior turns out to be buggy, separate the bug fix from the refactoring for clear review and testing.

### Integration Boundary Check

If a data clump appears in a public API or event, do not silently change:

```json
{
  "streetLine": "12 Nguyen Trai",
  "wardCode": "W01",
  "districtCode": "D01",
  "provinceCode": "P01"
}
```

into a nested `address` payload in the same version if external clients still rely on the old schema. You can **keep the external schema intact**, map it to `DeliveryAddress` **internally**, and treat any schema change as a separate compatibility decision if needed.

**A data boundary is a contract.** Cleaner internal code does not permit unintended changes to semantics, formatting, or side-effect ordering.

## 13. Hasty Conclusions to Avoid

### "Any three parameters appearing together are Data Clumps"

Three parameters may happen to appear together once for a single use case. Count does not replace **repetition, meaning, and reason to change**.

### "Same names always mean the same concept"

`startAt` and `endAt` may represent a registration deadline or a delivery slot. Despite sharing structure, they can have different time zones, effective dates, and edit permissions. An overly generic type like `Period` sometimes erases domain meaning.

### "Data Clumps always require creating a class"

A named record like `DeliveryAddress` may suffice. Creating a class with methods and a constructor is only helpful when the group truly has invariants or behavior worth centralizing.

### "Passing the whole entity is always better than multiple parameters"

A function computing a region surcharge does not need to see phone numbers, street lines, or payment info. Passing the whole entity can increase coupling and leak data through serializers.

### "Grouping data eliminates Duplicate Code"

Values traveling together are wrapped in an object, yet **formulas or rules** can still be duplicated in multiple places. Analyze Duplicate Code separately: do two identical-looking formulas share the same meaning?

### "Unit tests for the new object are enough"

If signatures change across modules, you also must verify callers, JSON mappings, ORMs, serializers, and affected asynchronous flows. Unit tests for a formatter do not prove full integration compatibility.

## 14. Self-Check Workflow During Code Review

When encountering a repeated data group, you can apply this workflow:

1. **State the observation:** which fields appear together, and in at least which locations?
2. **Name the hypothesis:** what concept might the group represent?
3. **Verify invariants and lifecycle:** which values must stay consistent, where are they created/updated, is there historical data?
4. **Look for mismatches:** which locations need only part of the group or use the same names with different meanings?
5. **Assess change impact:** how many signatures/callers must change when adding a field, and is there risk of wrong ordering or missing fields?
6. **Choose the boundary:** value object, parameter object, DTO, projection, or keep as-is?
7. **Protect the contract:** test outputs, persisted data, APIs/events, and related error behavior.
8. **Make a small change and re-evaluate:** does the abstraction make the next requirement change clearer without creating unnecessary dependencies?

Short note template:

```text
Candidate clump: streetLine, wardCode, districtCode, provinceCode
Repeated locations: formatDestination, buildShippingLabel, createDeliveryDraft
Proposed concept: DeliveryAddress
Evidence: same field set, same delivery-destination meaning, change together
Exception: regional surcharge only needs districtCode + provinceCode
Invariants to verify: region codes valid for data version
Contracts to preserve: label, draft, API schema
Approach: Introduce Parameter Object internally
Tests: formatted string, draft, callers, contract
Unknowns: ...
```

## 15. Practice Exercise

An online learning platform has these illustrative functions:

```ts
function scheduleLiveClass(
  courseId: string,
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string,
  teacherId: string
) { /* ... */ }

function displayClassTime(
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string,
  locale: string
) { /* ... */ }

function notifyClassReminder(
  learnerId: string,
  startsAtUtc: number,
  endsAtUtc: number,
  timeZoneId: string
) { /* ... */ }

function calculateSessionDuration(
  startsAtUtc: number,
  endsAtUtc: number
): number {
  return endsAtUtc - startsAtUtc;
}
```

Analyze on your own:

1. Which group of values appears together across multiple functions? Which parameters do **not** belong to the group?
2. Why might `calculateSessionDuration` needing only two timestamps be a reasonable exception?
3. What would you name the candidate object: `LiveSessionWindow`, `TimeWindow`, or something else? Explain semantically.
4. Which invariants need verification? For example, end time not before start time, timestamp units, and time zone rules.
5. If the UI only needs local display time, is it necessary to pass an object containing course, teacher, and learner IDs?
6. Which tests are needed to preserve results and avoid daylight saving time (DST) bugs when displaying schedules?
7. When should you **keep two separate parameters** in the duration function, even if other functions use the new object?

### Reference Hints

- `startsAtUtc`, `endsAtUtc`, and `timeZoneId` are **Data Clumps candidates** in the first three functions. `courseId`, `teacherId`, `learnerId`, and `locale` serve separate tasks.
- You can consider `LiveSessionWindow` holding the three values if they share the same meaning and rules. **UTC timestamps** represent instants; `timeZoneId` serves local interpretation/display. You must verify whether a session stores "scheduled local wall-clock time" or a fixed pair of instants.
- `calculateSessionDuration` may only need two UTC values; forcing it to accept the whole object can sometimes add unnecessary coupling. If the "end after start" invariant must be enforced everywhere, accepting a validated value object might still make sense.
- Tests should cover a normal session, a DST transition date in the applicable time zone, zero duration if business rules allow it, and reversed timestamps.
- **Do not replace `number` with `Date` or change local-time calculation in a pure refactoring** before the contract is finalized.

## 16. Key Takeaways

**Data Clumps are a signal that a data concept may be fragmented and duplicated across multiple places.** Identify groups of fields that regularly appear together, then check **meaning, invariants, lifecycle, and consumers** before creating a shared object.

Naming a data group properly can reduce confusion, help protect rules, and curb scattered changes. Yet an abstraction is only useful when it clarifies responsibilities, preserves compatibility, and avoids forcing receivers to know about data outside their scope. **Use tests and change evidence to confirm the effectiveness of refactoring, rather than merging every group of fields based on count or similar shape.**

# Detecting Type Codes and Scattered Validation Rules

A retail application receives shipping method codes as strings **ST**, **EX**, and **PU**. The API layer validates allowed codes, the data-import job maintains its own code list, the fee calculator uses conditional chains to apply rates, and the UI infers display labels on its own. Elsewhere, order-creation flows all check that **product quantity must be a positive integer**, yet each expresses the check differently. The system may work under normal conditions, but adding one shipping method or receiving one boundary input causes flows to diverge.

These symptoms suggest **Primitive Obsession**: important domain concepts and rules are represented primarily with **string**, **number**, **boolean**, or unconstrained codes, forcing meaning to be guessed and validated in multiple places.

This lesson in the **Primitive Obsession** chapter focuses on two concrete manifestations:

- **Type code:** a string, number, or flag used to distinguish business cases, accompanied by repeated conditional branches on the code value.
- **Scattered validation:** the same invariant repeated across multiple processing points with the risk of diverging thresholds, formats, or error reporting.

Both are **signals to investigate**, not sufficient by themselves to mandate creating new classes. We must verify context, specifications, tests, change history, and responsibility boundaries before choosing an appropriate refactoring.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reasonable primitive values** from type codes or business rules lacking an expressive representation.
2. Spot risks of **magic strings/magic numbers**, combined boolean flags, and duplicated validation branches across places.
3. Verify which rules need a **single owning source** and which rules genuinely differ by context.
4. Apply **enum/union types**, **value objects**, **validated factories**, **policies**, or **discriminated unions** when beneficial.
5. Write boundary tests and cross-flow consistency tests, and refactor incrementally without silently altering behavior.

## 1. Primitive Obsession Is About Meaning, Not Just Data Types

Primitive types are not bad. A loop index using **number**, a string building a message, or a simple internal boolean can be the right choice. The smell arises when a **domain concept with its own meaning** is continually treated as a raw value and forces every caller to remember its rules.

Example:

~~~typescript
function chargeShipping(methodCode: string, amountVnd: number): number {
  // Which list must methodCode belong to?
  // Can amountVnd be negative or fractional?
  // Who is responsible for enforcing these conditions?
  return 0;
}
~~~

This signature does not state allowed code values, units, or amount invariants. You cannot conclude it is wrong from two parameters alone; however, if calling flows all have to check the string and amount under the same rules, that is stronger evidence.

| Manifestation | Example | Diagnostic question |
| --- | --- | --- |
| **Magic string** | **ST**, **EX**, **PU** in many comparisons | Is there a confirmed value set whose changes are controlled? |
| **Magic number** | Threshold **100**, fee **30_000**, status **2** | Does this number represent a rule or a technical constant? What is the unit? |
| **Boolean flags** | **isExpress**, **isPickup**, **requiresSignature** | Are there meaningless or contradictory flag combinations? |
| **Repeated validation** | Checking positive integer quantity in API, job, and domain | Do these places guard the same invariant or different requirements? |
| **Stringly typed API** | Passing **orderId**, **customerId** both as string | Can ID types be swapped without the compiler catching it? |
| **Switches on codes** | Every module switches on a status code | Are we duplicating the same business decision? |

**Important distinction:** a switch statement on a type code is **not automatically wrong**. For a small, closed, controlled set of cases, an exhaustive switch can be clearer than creating multiple classes. Only when rules, invariants, or shared logic scatter and make changes costly is there grounds to adjust the model.

## 2. Identifying "Type Codes": Technical Type vs. Business Kind

In this lesson, a **type code** is a data value indicating which business kind a record, action, or case belongs to. It is not TypeScript's **type** keyword.

For example, a shipping system has three methods:

| Code received from external system | Business meaning | Illustrative fee |
| --- | --- | --- |
| **ST** | Standard delivery | 30,000 VND |
| **EX** | Express delivery | 65,000 VND |
| **PU** | Pickup point collection | 0 VND |

These are assumptions used in this lesson, not a real product's rate table. Each code is a **contractual input value**, yet using raw strings throughout the system allows modules to fall out of sync on the code list.

### 2.1. Smelly Current State: Each Place Understands a Different Set of Codes

~~~typescript
function shippingFeeVnd(code: string): number {
  if (code === "ST") return 30_000;
  if (code === "EX") return 65_000;
  return 0;
}

function isValidShippingMethodAtApi(code: string): boolean {
  return code === "ST" || code === "EX" || code === "PU";
}

function isValidShippingMethodAtImporter(code: string): boolean {
  return code === "ST" || code === "EX";
}
~~~

In this code:

- **The API** accepts all three codes.
- **The Importer** rejects **PU**, even though the specification allows it.
- **The fee calculator** returns **0** for any code other than ST/EX, including typos like **XP**.

If a typo **XP** yields a fee of 0, the behavior is a domain bug, not merely a naming issue. When adding a new code, each place has to update its list manually and can miss entries.

We observe **three places interpreting the same code set differently**. That is concrete evidence to investigate Primitive Obsession, Duplicate Code, and potential Shotgun Surgery, rather than merely noting that there are many strings.

### 2.2. Questions to Ask Before Fixing

1. Do the three flows truly share **the same shipping method catalog**, or does the importer have its own restricted code contract?
2. Is returning 0 for an unrecognized code a confirmed rule or a dangerous fallback default?
3. Do external systems already send additional valid codes not yet supported internally?
4. Has adding a new method previously caused drift bugs across API, UI, and jobs?
5. Which team/policy owns this catalog, and can the deployment flows share it?

If the importer **intentionally** supports only ST/EX, define a distinct name and contract such as **supportedImportShippingMethods** rather than forcing the importer to accept PU. Conversely, if the catalog must stay unified, scattered lists are a real maintenance problem.

## 3. Smallest Step: Define a Controlled Code Set and Validate at Boundaries

In TypeScript, for a small, stable code set, a **literal union** can suffice to express the concept:

~~~typescript
type ShippingMethodCode = "ST" | "EX" | "PU";

function parseShippingMethodCode(
  input: unknown
): ShippingMethodCode | null {
  switch (input) {
    case "ST":
    case "EX":
    case "PU":
      return input;
    default:
      return null;
  }
}
~~~

Here, **parseShippingMethodCode** accepts **unknown**, because data from HTTP/CSV/JSON is untrusted. When valid, the value proceeds as **ShippingMethodCode**; when invalid, the caller receives **null** and handles the error per contract.

~~~typescript
function requireShippingMethod(
  rawMethod: unknown
): ShippingMethodCode {
  const code = parseShippingMethodCode(rawMethod);

  if (code === null) {
    throw new Error("Unsupported shipping method");
  }

  return code;
}

const method = requireShippingMethod(externalPayload.method);
// method has type ShippingMethodCode in subsequent processing.
~~~

**externalPayload** is hypothetical data coming from an integration boundary. The example illustrates data validation; in a real API, error types and HTTP responses must map to the contract.

### 3.1. Union Types Do Not Validate Runtime Values

~~~typescript
// Unsafe: type assertion hides unverified data.
const unsafeCode = rawCode as ShippingMethodCode;
~~~

Such a cast can turn **XP** into a value TypeScript *believes* is valid, even though runtime data has not changed. Likewise, deserialized data can cross boundaries the compiler does not inspect.

**Principle:** define **static types** to limit bugs in type-checked code; use **runtime validation** at untrusted boundaries. Do not equate a union type or enum with an input validator.

### 3.2. Code-Based Decisions Must Handle All Cases

Once input is validated, use an exhaustive switch:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected shipping method: " + String(value));
}

function shippingFeeForMethodVnd(
  method: ShippingMethodCode
): number {
  switch (method) {
    case "ST":
      return 30_000;
    case "EX":
      return 65_000;
    case "PU":
      return 0;
    default:
      return assertNever(method);
  }
}
~~~

When a new member is added to **ShippingMethodCode**, the **never** type in the final branch helps the type checker catch unhandled cases, provided TypeScript checking is run and errors are not suppressed. This improves on **return 0** for unknown codes.

**Limitation:** if fees depend on distance, region, weight, or time, a real function must take the required inputs or delegate to an appropriate policy. The flat-fee example only illustrates controlling the code set. Adding a new method code may also require checking rules beyond fees.

## 4. Not Every Switch on the Same Code Should Be Merged into One Block

Suppose three modules read **ShippingMethodCode**:

- The pricing module decides the shipping fee.
- The delivery planner decides the estimated delivery date.
- The presentation module decides display labels in the user's language.

All three may switch on the same code set, yet **they do not own the same decision**. Packing all fees, delivery plans, and UI labels into a giant **ShippingMethodUtils** just to reduce switch statements can worsen responsibility boundaries.

Distinguish two kinds of duplication:

| Observation | Reasonable interpretation |
| --- | --- |
| API and importer both check whether **the code belongs to the supported catalog** using two hand-written lists. | May need a shared parser or canonical code contract, if support scope is genuinely identical. |
| FeePolicy and DeliveryPlanner both branch on the same code to decide two independent concerns. | Two distinct responsibilities can be in the right places, even while using the same type code. |
| API, job, and UI all compute **the same fee rates** with separate if/switch blocks. | Likely duplication of fee policy; needs one owner or contractual distribution of the fee result. |
| A method signature takes multiple flags allowing meaningless combinations. | Consider a data model that represents only valid variants. |

A **single source of rules** does not require a single class containing all logic. Good design gives components clear responsibilities, validated input data, and genuine consistency for decisions that must agree.

## 5. When Type Codes Accompany Different Data, Consider Discriminated Unions

Suppose home delivery requires a **delivery address**, whereas pickup requires a **pickup point code**. A model using primitives and flags can permit contradictory states:

~~~typescript
type DeliverySelectionLoose = {
  isPickup: boolean;
  isExpress: boolean;
  addressId?: string;
  pickupPointId?: string;
};
~~~

This object can have **isPickup = true** while missing **pickupPointId**, or simultaneously have both a pickup point and a delivery address even though only one is valid. Software then has to check invalid state combinations repeatedly.

A clearer variant model:

~~~typescript
type DeliverySelection =
  | {
      kind: "HOME";
      speed: "STANDARD" | "EXPRESS";
      addressId: string;
    }
  | {
      kind: "PICKUP";
      pickupPointId: string;
    };

function destinationLabel(selection: DeliverySelection): string {
  switch (selection.kind) {
    case "HOME":
      return "Address " + selection.addressId;
    case "PICKUP":
      return "Pickup point " + selection.pickupPointId;
    default:
      return assertNever(selection);
  }
}
~~~

Here **kind** is still a discriminant type code, yet it is **intentional** and used by the type system to constrain which fields may exist. Not every type code is a smell; a **discriminant** can be a clean way to represent valid states.

**Runtime limitation:** if data arrives from JSON, the entire payload still needs validation—for example, **kind = "HOME"** must have a non-empty address and valid speed. Union types describe the contract only at compile time; they do not sanitize external data automatically.

### When to Consider Polymorphism?

If each variant has complex behavior that changes independently and the same conditional chain on the code repeats across multiple algorithms serving the same purpose, strategy objects/polymorphism can be considered. For three small cases, however, an exhaustive switch is usually simpler, easier to review, and involves fewer extra classes. **Replace Type Code with State/Strategy/Polymorphism** is an option when needed, not a mandatory destination.

## 6. Second Manifestation: The Same Value Validation Appears in Many Places

Consider the business rule: **an order line quantity must be a safe integer greater than 0**. The order-creation API, data-import job, and an internal flow all need valid quantities.

Initial code:

~~~typescript
function canAcceptQuantityFromApi(qty: number): boolean {
  return Number.isInteger(qty) && qty > 0;
}

function canAcceptQuantityFromImporter(qty: number): boolean {
  return qty > 0;
}

function canAcceptQuantityForOrder(qty: number): boolean {
  return Number.isSafeInteger(qty) && qty >= 1;
}
~~~

The three functions look similar yet are not equivalent:

- The API uses **Number.isInteger**, which can accept integers beyond the safe integer range.
- The Importer checks only greater than 0, allowing **1.5**.
- The line-item policy uses **Number.isSafeInteger** and a minimum of 1.

Under the stated rule, only the last function expresses the full condition. If these flows genuinely create **OrderLineQuantity** with a shared requirement, scattered logic risks letting invalid data pass through certain entry paths.

### 6.1. Separate "Input Format Validation" from "Business Invariants"

They may relate, yet they are not identical:

1. **Input validation:** can a CSV string be parsed as a number, does JSON have the right type, are fields missing?
2. **Domain value invariants:** is order quantity a positive safe integer, is money non-negative, is a time range's start before its end?
3. **Contextual rules:** does quantity exceed current stock, customer limits, or campaign quotas?

The **quantity must be positive** rule can be an invariant across all orders. The **must not exceed available stock** rule depends on time-varying state and normally belongs to the ordering/reservation workflow at execution time. Cramming both into a quantity parser mixes responsibilities and causes concurrency bugs.

## 7. Encapsulate Meaningful Invariants in a Value Object or Factory

One option is to define an **OrderQuantity** structure and a single place validating the value on construction:

~~~typescript
type OrderQuantity = Readonly<{
  units: number;
}>;

function createOrderQuantity(units: number): OrderQuantity {
  if (!Number.isSafeInteger(units) || units <= 0) {
    throw new Error("Order quantity must be a positive safe integer");
  }

  return Object.freeze({ units });
}
~~~

Instead of each place checking on its own, order-creation flows can convert input into **OrderQuantity** and work with the validated value:

~~~typescript
function parseQuantityFromCsv(raw: string): OrderQuantity {
  const text = raw.trim();

  // Only accepts unsigned decimal digits in this hypothetical CSV format.
  if (!/^[0-9]+$/.test(text)) {
    throw new Error("Invalid quantity format");
  }

  return createOrderQuantity(Number(text));
}

const quantity = parseQuantityFromCsv("12");
console.log(quantity.units); // 12
~~~

**parseQuantityFromCsv** handles formatting at the CSV boundary; **createOrderQuantity** enforces the quantity concept's invariant. The two functions have distinct responsibilities and can be tested independently.

**Limitation to understand clearly:** TypeScript uses structural typing, so external code can still construct `{ units: 0 }` and assign it to **OrderQuantity** unless stronger barriers are enforced. **Readonly** protects at the type-checking level; **Object.freeze** prevents mutating the returned object at runtime, yet does not stop someone from forging a fake object. If the invariant must be strictly enforced across the entire codebase, consider a class with a private constructor, a branded type with a factory, or an appropriate boundary model alongside runtime checks at entry points.

### 7.1. Stock Checks Should Not Be Mixed into the Quantity Factory

~~~typescript
function canReserve(
  requested: OrderQuantity,
  availableUnits: number
): boolean {
  return requested.units <= availableUnits;
}
~~~

**canReserve** depends on current inventory data. When executing an order placement, consistency between checking and updating inventory must be protected; a comparison against stale data is insufficient to guarantee reservation success under concurrent requests.

This is why not every check belongs inside a **value object**. **Intrinsic invariants** of a value and **context-dependent policies** must live in their proper owners.

### 7.2. When Values Have Multiple Units or Calculation Rules

Monetary values may require a **Money** model to represent amount, currency, rounding, and valid addition/subtraction. Durations may require **Duration**, rather than a number that obscures milliseconds versus seconds. Country codes may need a dedicated type/validator.

Do not create a class for every string or number, however. An intermediate dataset with three simple calculations, no rules, and no risk of swapping can keep primitive types. **A concept with clear invariants, behavior, and role** is the valid reason to model it.

## 8. Which Rules Are Truly the Same? Avoid Merging Validation Across Wrong Contexts

Two screens checking values with similar expressions do not imply **both rules share the same owner**.

Examples:

| Context | Rule | Should they be merged? |
| --- | --- | --- |
| Sales order line item | Quantity must be a positive integer. | Can share a quantity type if this is a unified invariant. |
| Inventory adjustment | Allows negative numbers to represent stock reduction. | Do not force into **OrderQuantity**, which forbids negatives; this is a different concept. |
| Quantity ordered during a promotion | Maximum 5 units per customer. | This is a campaign policy, not a universal invariant of Quantity. |
| Quantity read from CSV | Accepts digit-only string and converts to number. | Format rule belongs to CSV import adapter, then calls shared domain factory. |
| Quantity read from JSON | Value must have type number per API contract. | JSON format differs from CSV, though both yield a valid domain value. |

If promotional limits are folded into **createOrderQuantity**, non-promotional flows can be wrongly blocked. If positive-integer checks are duplicated independently in every adapter, drift can occur. Identify **shared invariants** and **use-case-specific rules** before extracting.

### "Single Source of Truth" Is Not "One Giant Function"

Business decisions can be unified via a **domain policy**, while adapters handle format validation and UI renders appropriate messages. These parts need not live in the same deployment module. What to avoid is having each place **re-decide the same rule independently** with the risk of divergence.

If flows run in separate services, you can use a policy-evaluation API, a versioned contract, or a shared library with a release process; the choice depends on consistency requirements, latency, deployability, and ownership. Do not automatically turn a pure check into a network call just for "reuse."

## 9. Testing to Catch Drift and Preserve Behavior During Refactoring

### 9.1. Test Case Table for Type Codes

| Input | Parser result | Fee result after validation |
| --- | --- | --- |
| **ST** | Accepted | 30,000 VND |
| **EX** | Accepted | 65,000 VND |
| **PU** | Accepted | 0 VND |
| **XP** | Rejected | Fee calculation must not be called with invalid code |
| Empty string, **null**, number **2** | Rejected | Not treated as a valid method |

Tests must cover both valid and invalid inputs. In particular, letting an unknown code default to a 0 fee can mask bugs; after refactoring, rejecting invalid codes must be confirmed against the contract, because that may be a **bug fix** rather than purely structural change.

Jest/Vitest-style example:

~~~typescript
const knownCodes: Array<{
  input: unknown;
  expected: ShippingMethodCode | null;
}> = [
  { input: "ST", expected: "ST" },
  { input: "EX", expected: "EX" },
  { input: "PU", expected: "PU" },
  { input: "XP", expected: null },
  { input: null, expected: null },
  { input: 2, expected: null }
];

for (const testCase of knownCodes) {
  it("parses shipping method " + String(testCase.input), () => {
    expect(parseShippingMethodCode(testCase.input))
      .toBe(testCase.expected);
  });
}
~~~

This illustrative test assumes a runner like Jest/Vitest with the functions defined in earlier sections.

### 9.2. Test Case Table for Quantity Rules

| Input value to factory | Expected |
| --- | --- |
| **1**, **12** | Creates valid OrderQuantity. |
| **0**, **-1** | Rejected because not positive. |
| **1.5** | Rejected because not an integer. |
| **NaN**, **Infinity** | Rejected. |
| Value exceeding safe integer range | Rejected. |
| String **"12"** passed directly to factory | Invalid under TypeScript contract; for runtime data, validate format/type at adapter. |

Alongside factory unit tests, add **integration/contract tests** for APIs, imports, jobs, and data-conversion steps to verify every flow applies the confirmed invariant. Passing unit tests on the factory do not mean every caller actually uses the factory.

### 9.3. Testing Multi-State Branches

When using a discriminated union, add tests for **home delivery missing an address** and **pickup missing a pickup point code** at the parse/validation layer. Internally, use exhaustive type checks to detect when a new variant is added without updating handlers.

When migrating from raw strings to domain types, distinguish:

- **Behavior-preserving refactoring:** same set of valid codes, same outputs, same rules.
- **Intentional business bug fix:** rejecting a code previously accepted silently; changing fee levels; changing error precedence.

Both kinds of changes may be needed, yet they must be verified and reviewed against their distinct goals.

## 10. Gathering Evidence Instead of Guessing from Repeated Strings

When encountering Primitive Obsession, you can start with a hypothesis: **"rule X has multiple copies that may drift."** To verify it, connect signs in the code to concrete consequences.

| Evidence | How to check | Limitation |
| --- | --- | --- |
| Number of magic-code comparison sites | Find code branches and classify by responsibility. | Multiple switches may belong to different policies and be valid design. |
| Similar validation conditions | Compare thresholds, types, boundaries, and error codes. | Identical expressions do not guarantee the same context. |
| Commit/PR history | Check which places had to change when adding a code or changing a rule. | Files changing together in a cross-cutting feature do not prove Shotgun Surgery. |
| Data bugs and regressions | Look for cases where one flow accepts and another rejects the same value. | Must confirm the flows were supposed to share the same policy. |
| Number of callers and entry points | Identify blast radius and where runtime checks are needed. | Many callers alone do not prove wrong boundaries. |
| Ease of testing | Can domain invariants be tested without mocking HTTP/DB? | Valid integration workflows still need integration tests. |
| Time to add a new kind | Assess time and edit locations when introducing a code. | Depends on the nature of the new variant, not only code design. |

No threshold of magic strings or wrapper classes automatically proves a refactoring is worthwhile. A simple kind code read once may not need a dedicated type; a monetary invariant duplicated across two sensitive flows deserves high priority.

## 11. Step-by-Step Adjustment Process

### Step 1 — Identify Meaning and Ownership

List codes, valid values, units, boundary conditions, and data entry points. Verify domain terminology: does **ST** mean standard delivery or a specific carrier service level? Does the quantity rule apply identically to sales orders, returns, and inventory adjustments?

### Step 2 — Reproduce Behavior and Drift

Write a case table with representative inputs; compare API, importer, job, and UI. Test unknown codes, empty values, boundary values, and multiple simultaneous invalid conditions. If behavior already violates the specification, log the bug before changing structure.

### Step 3 — Protect the Current Contract

Add unit tests for parsers, value objects, and policies, plus integration tests on critical entry paths. For legacy systems lacking specs, characterization tests can document current behavior, though you must verify with the domain to avoid enshrining a bug.

### Step 4 — Create the Minimal Model Expressing the Rules

Depending on the case:

- **Literal union/enum:** a simple finite set of codes.
- **Parser/factory:** converts untrusted data into valid values.
- **Value object:** concept with its own invariants or behavior.
- **Discriminated union:** variants with different valid fields.
- **Policy/strategy:** complex business decisions needing separate ownership or variant-specific behavior.

Choose based on the **confirmed root cause**, not the most elaborate structure.

### Step 5 — Migrate Callers Incrementally

Route entry points through the parser; move shared invariant checks into the factory or domain policy; replace legacy branches with usage of validated results. While legacy API surfaces remain, use compatibility adapters/wrappers with a clear migration plan.

A temporary wrapper retains risk for unmigrated callers, so track remaining scope; do not declare completion while legacy code remains the primary path.

### Step 6 — Compare Before and After

Ask:

- When adding a shipping code, does any place silently accept it as an old code or apply a default fee?
- Do order-creation flows still define positive-integer quantity rules independently?
- Does changing a business threshold require editing the same decision in multiple places?
- Do names and boundaries of parsers, policies, and value objects match their responsibilities?
- Do tests and integration contracts still pass, including unexpected inputs?

If you only reduced string literals while adding forwarding layers, increasing coupling, or complicating deployment, reconsider.

## 12. Common Refactoring Pitfalls

### 12.1. Replacing Magic Strings with Constants While Still Scattering the Same Policy

~~~typescript
const SHIPPING_STANDARD = "ST";
const SHIPPING_EXPRESS = "EX";
~~~

Constants prevent typos, yet if five places still determine **fee amounts** independently with separate rate tables, policy duplication remains. **Reducing repeated literals** is not the same as **centralizing decision ownership**.

### 12.2. Enum Has All Codes Yet Still Receives Unverified Data

Casting payloads to an enum/union without parsing can let unknown codes into the domain. Validate at runtime at trusted boundaries and do not mask bad data with a **default** branch returning a valid result.

### 12.3. One Giant Utility Class for All Rules

**CommonValidator** may bundle email checks, monetary amounts, warehouse codes, and shipping fees just because they all "validate." When requirements change, this class becomes a Large Class with multiple reasons to change. Group by **concept and ownership**, not merely by a technical verb.

### 12.4. Merging Coincidentally Similar Conditions

Sales orders require positive quantity; stock adjustments may accept negative quantity. Sharing one **validateQuantity** and forcing both onto the same rule breaks business logic. Only merge **genuinely identical invariants**.

### 12.5. Using Classes/Value Objects for Every Primitive

A message string without its own invariants does not need a **MessageValue** class if that class helps neither users nor maintainers. Over-abstraction makes tracing data harder. Prefer clear names, small APIs, and right-sized models.

### 12.6. Cramming Dynamic Checks into Constructors

How much stock remains, what credit limit a customer has, or whether a promotion is active depends on **context and timing**, making it poorly suited as a permanent invariant of a quantity value. Place these in an appropriate policy or use case; at execution time, re-check with a consistency mechanism.

## 13. Relationships to Other Code Smells

Primitive Obsession can cause or reveal other issues, though do not infer mechanically from names:

| Code smell | Possible relationship |
| --- | --- |
| **Duplicate Code** | Same validation or code lookup table copied across multiple places. |
| **Shotgun Surgery** | Adding a new kind code forces edits across multiple copies of the same decision. |
| **Long Method** | A method contains many string and number validation branches before doing its main work. |
| **Large Class** | A utility class accumulates unrelated codes, validators, and rule logic. |
| **Feature Envy** | Logic validating a domain concept's invariants sits inside an adapter or another class. |

Sometimes multiple switches are reasonable because they belong to independent responsibilities. Other times a shared factory suffices, without needing domain services or complex architectures. Verify **reasons to change**, **dependency directions**, and **real maintenance risk**.

## 14. Self-Assessment Exercises

### Exercise A — Identifying Unchecked Type Codes

~~~typescript
function calculateHandlingFee(kind: string): number {
  if (kind === "NORMAL") return 10_000;
  if (kind === "FRAGILE") return 25_000;
  return 0;
}
~~~

**Question:** Where is the suspicious point? Is there enough basis for a class hierarchy?

**Analysis guide:** **kind** is a type code represented as a string without explicit validation; unknown codes receive a fee of 0. First verify the code set and fee policy, distinguishing an error default from an actual free-fee rule. You can start with a union type, parser, and exhaustive switch; there is not yet enough evidence to mandate a class hierarchy.

### Exercise B — Validation Differing by One Detail

The API accepts quantity **1.5** because it only checks greater than 0, while the job requires a positive integer and the domain specifies a positive safe integer.

**Analysis guide:** If these flows all create OrderLineQuantity, this is a clear divergence. Write tests for the API and job paths, put the invariant in a shared factory; each adapter still validates input formatting per its own contract.

### Exercise C — Two Rules That Look Alike

**stockAdjustment** can take negative numbers; **orderQuantity** must be positive. The team wants to use the same **PositiveQuantity** for both to avoid duplication.

**Analysis guide:** Unreasonable if negative numbers are valid business behavior for stock adjustments. The two concepts require different constraints. A shared name or similar check is not enough reason to merge.

### Exercise D — Does a Union Type Block Bad JSON Data?

A developer receives **{ "method": "XP" }** over HTTP and writes a type cast **as ShippingMethodCode**.

**Analysis guide:** No. A cast only alters the compiler's belief, without runtime validation. A parser at the data ingestion point is needed to return an appropriate error for unsupported codes.

### Exercise E — Adding a New Kind Code

The system adds shipping code **SD**. The code set is updated, yet the fee calculator, planner, and UI still miss handling it in some places.

**Analysis guide:** Use exhaustiveness checking to locate unhandled decisions, test the contract for the new code, and distinguish genuinely different decisions (fee, delivery time, display) from duplicated rules. Do not pack all behavior into one class merely because they switch on the same code.

## 15. Code Review Diagnostic Checklist

Before proposing a Primitive Obsession refactoring, check these questions:

- **Type codes:** do codes have confirmed names and domain meanings?
- **Inputs:** is data from HTTP, CSV, databases, and messages validated at boundaries?
- **Unknown values:** when encountering an unknown code or malformed number, does the system reject it or silently apply a dangerous default?
- **Invariants:** which conditions belong to the domain concept, and which belong only to an adapter or use case?
- **Duplication:** do the snippets truly implement the same rule, or do they only happen to share a similar expression?
- **Changes:** did prior rule edits or code additions cause missed updates and regression bugs?
- **Solution:** what concrete benefit does a union, parser, value object, policy, or polymorphism bring?
- **Testing:** are there tests for boundaries, unknown codes, invalid data, and paths through key callers?
- **Compatibility:** does the refactoring preserve contracts for stored data, external APIs, or messages?

A PR description might state: "Normalize shipping method codes at ingestion boundaries, replacing scattered list checks with a parser over an explicit code set; add tests for ST/EX/PU and unsupported codes; keep fee and delivery-time decisions separated by responsibility." For the **behavior change** from defaulting to 0 to rejecting unknown codes, explicitly note it as an approved bug fix/policy change along with its impact on legacy data and callers.

## Conclusion

Primitive Obsession merits attention when **type codes** or **business invariants** are represented as raw values, causing flows to infer and validate them in divergent ways. Concrete signs include magic strings, magic numbers, boolean flags, repeated code branches, and scattered validation. To improve, first verify rules and ownership using context, tests, metrics, and change history; then pick a sufficient model such as a **literal union**, **parser**, **value object**, **discriminated union**, or **policy**. The desired outcome is clearly guaranteed valid data, unified truly shared decisions, and each component carrying only its own responsibility.

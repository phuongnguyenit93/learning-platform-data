# Passing the Right Object Without Exposing Too Much Data

## Learning Objectives

A **Long Parameter List** occurs when a function or method takes so many parameters that readers struggle to tell what each value means, which values travel together, or which changes will ripple across callers. A common refactoring is **passing an object instead of loose values**. However, passing an entire large object can introduce a different problem: the function receives far more data than it needs, couples to the object's internal structure, and easily uses unrelated state by mistake.

This lesson belongs to the **Long Parameter List** chapter and focuses on the question: **"Which object should we pass to clarify call intent while still bounding data exposure and coupling?"** This is part of diagnosing code smells in software design: like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, parameter count is a signal to investigate, not an automatic refactoring command. Use context, contracts, tests, and maintenance evidence to choose the right response.

After this lesson, you can:

- Distinguish **meaningful data groups** from values passed together by coincidence.
- Choose among `Introduce Parameter Object`, `Preserve Whole Object`, creating a **dedicated input projection**, or keeping simple parameters as is.
- Reduce data exposed across function and class boundaries, especially sensitive data and unrelated internal state.
- Analyze the impact of refactoring on types, callers, validation, state, and compatibility.
- Write tests proving outputs and observable side effects do not change unexpectedly.

## 1. Identifying the Problem: How Do Many Parameters Hurt?

Example:

```ts
createShippingQuote(
  orderId,
  customerId,
  recipientName,
  recipientPhone,
  districtCode,
  region,
  weightGrams,
  fragile,
  subtotalVnd,
  isGold,
  requestId
);
```

A call like this raises hard questions when reading only the call site:

- How do `region` and `districtCode` relate? Must they be consistent with each other?
- Is `subtotalVnd` the item total, discounted total, or final payable amount?
- Does quoting need `isGold`, or only the already-determined **shipping benefit**?
- Does the shipping fee formula even need `recipientPhone`?
- When adding an address field, must every caller update its signature?
- Could two parameters of the same `string` or `number` type be swapped while TypeScript still compiles?

**The risk lies in parameter relationships and function responsibilities**, not a fixed number beyond which bugs are guaranteed.

| Observed signal | Possible impact | What to verify |
| --- | --- | --- |
| Many primitive parameters of the same type | Value order swapped without compiler errors | Call sites, tests with easily confused values |
| Same parameter clump repeated across functions | Data-structure changes force editing multiple signatures | Do all clumps share the exact same semantics and rules? |
| Function receives unused information | Receiver knows too much data; risk of hidden coupling | What is actually used, including inside helpers? |
| Passing large entities across layers | Infrastructure or policies couple to internal domain structure | Can you use a value object, query result, or small projection? |
| Multiple boolean flags | Callers struggle with `true/false` combinations and invalid states | Can clear enums, commands, or policies replace them? |
| Parameters keep growing with each requirement | Function contract bloats and callers break repeatedly | Is the function taking on multiple responsibilities or missing a data model? |

Even a short list can be obscure, such as `transfer(200, 300, true, false)`. Conversely, a relatively long list of independent, clearly declared parameters in a low-level API can sometimes be completely reasonable.

## 2. Principle for Choosing an Object: Right Concept, Right Scope

Do not turn:

```ts
sendNotice(email, locale, templateId, orderId);
```

into:

```ts
sendNotice(customer, order, systemConfig, applicationContext);
```

just because the new call looks shorter. The second version has fewer parameters, yet the notification sender now sees all of `customer`, `order`, and `systemConfig`. It becomes coupled to large objects that may hold password hashes, payment details, order line items, or unrelated config.

An object passed across a boundary should meet these criteria:

1. **Clear single concept:** e.g., `DeliveryAddress`, `ParcelSpec`, `ShippingBenefit`, `PaymentCommand`.
2. **Contains only data the receiver truly needs:** tailored to the task, not everything available at the caller.
3. **Expresses the contract:** currency units, weight units, timestamp semantics, required vs. optional fields.
4. **Keeps invariants at the proper owner:** if data has validity rules, enforce them at the boundary or in a suitable value object.
5. **Reduces ripple effects:** changing an entity's internals does not force every projection consumer to change.
6. **Avoids circular dependencies and hidden I/O:** a calculation function should not query a database simply because it received a rich aggregate with methods.

### Comparing four ways to pass inputs

| Approach | When to consider | Risk if applied mechanically |
| --- | --- | --- |
| **Keep separate parameters** | Few, independent, clear parameters; primitives match the contract | Call sites hard to read if many parameters share a type |
| **Introduce Parameter Object** | Cohesive values traveling together as a stable concept | Creating a meaningless "data bag" or stuffing extra fields over time |
| **Preserve Whole Object** | Receiver genuinely operates on **that whole object**, needing its identity and behavior | Exposes excessive state; creates unnecessary coupling to domain entities |
| **Dedicated projection / command** | Receiver needs only a slice of data, especially across module boundaries | Mapping overhead and maintaining projection contracts; avoid redundant DTOs |

Related techniques like `Replace Parameter with Query` can shrink parameter lists when values come from an existing object. However, they can make dependencies **hidden**, hinder testing, and trigger extra I/O. Use them only when the source is explicit, stable, and side-effect-free.

## 3. Running Example: Creating a Shipping Quote

Suppose a system calculates and stores shipping quotes. The simplified TypeScript below intentionally takes many parameters to make the issue visible:

```ts
type Region = "INNER" | "OUTER";

async function createShippingQuote(
  orderId: string,
  customerId: string,
  recipientName: string,
  recipientPhone: string,
  districtCode: string,
  region: Region,
  weightGrams: number,
  fragile: boolean,
  subtotalVnd: number,
  isGold: boolean,
  requestId: string
): Promise<number> {
  const baseVnd = region === "INNER" ? 20_000 : 35_000;
  const weightFeeVnd = Math.ceil(weightGrams / 500) * 2_000;
  const fragileFeeVnd = fragile ? 5_000 : 0;
  const regularFeeVnd = baseVnd + weightFeeVnd + fragileFeeVnd;
  const feeVnd =
    isGold && subtotalVnd >= 100_000 ? 0 : regularFeeVnd;

  await shippingQuoteRepo.save({
    orderId,
    customerId,
    recipientName,
    recipientPhone,
    districtCode,
    region,
    weightGrams,
    fragile,
    subtotalVnd,
    isGold,
    requestId,
    feeVnd
  });

  return feeVnd;
}
```

**Example assumptions:** money is integer VND; base fee depends on region; weight fee charges per 500 g rounded up; fragile items incur a surcharge; GOLD customers receive free shipping starting at 100,000 VND subtotal. This is an illustrative formula, not a standard carrier policy. Inputs are assumed validated before reaching this code; do not infer that production code can omit validation.

### 3.1. Classifying parameters by data consumer

| Group | Values | Where used? | Needs exposure to fee calculator? |
| --- | --- | --- | --- |
| Identity & tracing | `orderId`, `customerId`, `requestId` | Persisting quote, correlating business records | **No** |
| Recipient contact | `recipientName`, `recipientPhone` | Persisting and delivery handling | **No** |
| Destination | `districtCode`, `region` | Storing address; `region` drives fee | Only `region` |
| Parcel | `weightGrams`, `fragile` | Fee calculation and storing parcel details | **Yes** |
| Policy | `subtotalVnd`, `isGold` | Determining free-shipping eligibility | Yes, preferably as a shipping benefit rather than raw customer tier if domain allows |

A hasty fix would invent `ShippingEverythingRequest` holding all 11 fields and pass that object through every layer. The top-level call site shrinks, yet **the fee calculator still sees names, phone numbers, customer IDs, and request IDs** even though none participate in the formula.

### 3.2. Defining data boundaries

Separate two responsibilities:

- **Quote creation coordinator:** receives data to persist, resolves eligibility, calls the fee calculator, saves the result.
- **Shipping fee calculation:** needs only pricing region, parcel characteristics, subtotal, and shipping benefit.

Target dependency structure:

```mermaid
flowchart LR
    API["API / Application service"] --> CMD["CreateShippingQuoteCommand"]
    CMD --> COORD["Shipping quote coordinator"]
    COORD --> RATE["calculateShippingFee"]
    COORD --> STORE["Shipping quote repository"]
    RATE --> IN["ShippingRateInput"]
    IN --> PARCEL["ParcelSpec"]
    IN --> BENEFIT["ShippingBenefit"]
```

This diagram shows **data boundaries**; it omits transactions, networking, or specific storage mechanics.

## 4. Step One Improvement: Grouping Meaningful Values

Replace the 11 loose parameters with a structured command:

```ts
type Region = "INNER" | "OUTER";

type Recipient = Readonly<{
  name: string;
  phone: string;
}>;

type Destination = Readonly<{
  districtCode: string;
  region: Region;
}>;

type ParcelSpec = Readonly<{
  weightGrams: number;
  fragile: boolean;
}>;

type ShippingBenefit = Readonly<{
  freeShippingEligible: boolean;
}>;

type CreateShippingQuoteCommand = Readonly<{
  orderId: string;
  customerId: string;
  requestId: string;
  recipient: Recipient;
  destination: Destination;
  parcel: ParcelSpec;
  subtotalVnd: number;
  isGoldAtQuoteTime: boolean;
}>;
```

These structures express **meaningful concepts**: recipient, destination, parcel, shipping benefit, and the quote command. Clear names help reviewers grasp data relationships before reading the algorithm.

At the coordination layer, `CreateShippingQuoteCommand` legitimately carries name and phone to persist the quote. However, **do not pass the entire command down to the fee calculator**. Step one fixes call-site readability; the next step narrows **how much data each component sees**.

Note: TypeScript's `Readonly<T>` only prevents certain reassignments during compile-time type checking; it does not enforce deep immutability at runtime. Data arriving from APIs still needs runtime validation, normalization, and copying where needed.

## 5. Step Two Improvement: Minimal Input for the Calculation

Define the fee calculator's contract:

```ts
type ShippingRateInput = Readonly<{
  region: Region;
  parcel: ParcelSpec;
  subtotalVnd: number;
  benefit: ShippingBenefit;
}>;

function calculateShippingFee(input: ShippingRateInput): number {
  const baseVnd = input.region === "INNER" ? 20_000 : 35_000;
  const weightFeeVnd =
    Math.ceil(input.parcel.weightGrams / 500) * 2_000;
  const fragileFeeVnd = input.parcel.fragile ? 5_000 : 0;
  const regularFeeVnd = baseVnd + weightFeeVnd + fragileFeeVnd;

  return input.benefit.freeShippingEligible
      && input.subtotalVnd >= 100_000
    ? 0
    : regularFeeVnd;
}
```

The fee calculator **never receives** `customerId`, `recipientPhone`, `requestId`, or recipient name. Nor does it need to know about GOLD tier directly: the component owning customer rules can translate tier into a **shipping benefit** before calling.

The coordinator then passes only the required slice:

```ts
async function createShippingQuote(
  command: CreateShippingQuoteCommand
): Promise<number> {
  // Preserve legacy rule: GOLD grants free-shipping eligibility.
  const benefit: ShippingBenefit = {
    freeShippingEligible: command.isGoldAtQuoteTime
  };
  const feeVnd = calculateShippingFee({
    region: command.destination.region,
    parcel: command.parcel,
    subtotalVnd: command.subtotalVnd,
    benefit
  });

  await shippingQuoteRepo.save({
    orderId: command.orderId,
    customerId: command.customerId,
    recipientName: command.recipient.name,
    recipientPhone: command.recipient.phone,
    districtCode: command.destination.districtCode,
    region: command.destination.region,
    weightGrams: command.parcel.weightGrams,
    fragile: command.parcel.fragile,
    subtotalVnd: command.subtotalVnd,
    isGold: command.isGoldAtQuoteTime,
    requestId: command.requestId,
    feeVnd
  });

  return feeVnd;
}
```

This code **preserves the illustrative rule**: `isGold` at quote time is still persisted in the stored record, while the coordinator translates it into `ShippingBenefit` for the calculator. Thus, the calculator stays decoupled from customer tiers while historical records keep their original meaning. Verify that `isGoldAtQuoteTime` comes from a trusted server-side source rather than blindly trusting a client-supplied flag.

If free shipping later also comes from vouchers, campaigns, or other programs, `isGoldAtQuoteTime` and `freeShippingEligible` will **no longer be equivalent**. At that point, deliberately update how benefit is derived while keeping customer tier persisted separately if required by the data contract; never silently store `freeShippingEligible` into the `isGold` column. This shows why **passing the right object must preserve data semantics at every boundary**.

## 6. When Should You Pass the Whole Original Object?

`Preserve Whole Object` helps when a set of values comes from **one valid object** and the receiver needs to interact with that object directly.

For example, if `calculateBoundingBox` needs the whole `Rectangle` along with its width/height invariants, accepting a `Rectangle` is clearer than accepting loose `x`, `y`, `width`, `height` arguments—provided the object belongs to the **natural contract of the operation**.

By contrast, if a function only needs customer tier to check a shipping perk, **do not pass the entire `CustomerAccount`** containing unrelated fields:

```ts
// Risk of exposing data and widening dependencies:
function calculateShippingFeeForCustomer(
  customer: CustomerAccount,
  parcel: ParcelSpec,
  region: Region,
  subtotalVnd: number
) {
  // Sees every public field and method on CustomerAccount.
}
```

A narrower approach lets the customer-owning component expose the **needed domain outcome**:

```ts
// Example: customer component evaluates the current policy.
const benefit: ShippingBenefit = {
  freeShippingEligible: customer.shippingBenefit().eligible
};

const feeVnd = calculateShippingFee({
  region,
  parcel,
  subtotalVnd,
  benefit
});
```

Here `customer.shippingBenefit()` is an illustrative API. If eligibility depends on effective date, sales channel, or policy version, the method must take the relevant context and be covered by tests.

The practical question is: **"Does the receiver need the object itself and its invariants, or only a result/snapshot derived from it?"** Answer that before applying `Preserve Whole Object`.

## 7. Do Not Confuse a "Narrow Type" with "Less Data Actually Passed"

A subtle TypeScript pitfall is assuming `Pick` or a narrow interface strips fields at runtime.

```ts
type ContactSummary = Pick<CustomerAccountDto, "id" | "tier">;

// Narrow static type, yet the runtime value is still the full object:
const summary: ContactSummary = customerDto;
sendToOtherModule(summary);
```

TypeScript checks structure primarily at compile time. `summary` still points to the full object containing email, phone number, or other fields. If the receiver serializes the object, logs it wholesale, or forwards it externally, extra fields leak out.

To pass **only the intended data**, construct a fresh object explicitly:

```ts
const summary: ContactSummary = {
  id: customerDto.id,
  tier: customerDto.tier
};
sendToOtherModule(summary);
```

This practices **data minimization** at system boundaries, reducing structural coupling while controlling what ends up in logs, messages, or APIs. Sensitive data still requires proper security controls and authorization; narrow projections do not replace those safeguards.

### Watch three boundaries in particular

- **Across modules or bounded contexts:** define dedicated input contracts instead of passing entities carrying lifecycles and internal methods foreign to the target module.
- **Across APIs, queues, logs, or telemetry:** construct explicit payloads via an allowlist of fields; never serialize a domain object "for convenience."
- **Across pure functions:** pass validated value objects rather than repositories, controllers, or request contexts when only a few values are needed.

## 8. Parameter Objects Need Contracts, Not "Catch-All Bags"

Poor example:

```ts
type Options = {
  orderId?: string;
  amount?: number;
  customer?: unknown;
  locale?: string;
  retry?: boolean;
  useCache?: boolean;
  extra?: Record<string, unknown>;
};
```

This object makes too many fields optional, mixes technical controls with domain data, and fails to state which combinations are valid. It turns a Long Parameter List into a **Large Parameter Object**.

Better designs typically feature:

- **Task-specific naming:** `CreateShippingQuoteCommand` instead of generic `Options` or `Context`.
- **Meaningful nested groups:** `Recipient`, `Destination`, `ParcelSpec`.
- **Invariant-preserving types:** enums/unions instead of booleans for multi-state modes; value objects for complex rules.
- **Required fields for required domain facts:** avoid slapping `?` everywhere just for call convenience.
- **Point-in-time clarity:** `customerTierAtQuoteTime` rather than `tier` when historical snapshots matter.
- **Explicit units:** `weightGrams`, `subtotalVnd` rather than `weight` or `amount`.
- **Separation of independent lifecycles:** avoid forcing tracing, benefits, and delivery fields into one flat bag.

Using immutable objects where appropriate prevents functions from silently mutating caller inputs. Still, `Readonly` alone does not block runtime mutation, and deep cloning can add cost; choose protection proportional to real risk.

## 9. Placing Validation and Behavior in the Right Owner

Not every group of values needs to become a class. Three levels of options exist:

| Level | Example | Appropriate when |
| --- | --- | --- |
| **Plain type / record** | `ParcelSpec = {weightGrams, fragile}` | Lightweight data, invariants checked at boundary, little custom behavior |
| **Value object with invariants** | `Weight` enforcing positive grams and unit | Validity must hold across many places with clear domain behavior |
| **Behavioral domain object** | `CustomerAccount.shippingBenefit(...)` | Rule derives from state owned by the entity; callers ask for outcomes instead of reading internals |

Example value object protecting weight units:

```ts
class Weight {
  private constructor(readonly grams: number) {}

  static fromGrams(grams: number): Weight {
    if (!Number.isSafeInteger(grams) || grams <= 0) {
      throw new Error("INVALID_WEIGHT");
    }
    return new Weight(grams);
  }
}
```

This is an **additional design step** if the system lacks matching validation, not necessarily a behavior-preserving refactoring. Separate validation changes from signature refactors whenever accepting existing inputs is part of a committed contract.

A helpful heuristic is **Tell, Don't Ask** around business invariants: ask an object to perform behavior or return a decision over state it owns, rather than forcing callers to read multiple fields and interpret them. Even so, you do not need to move every calculation into entities; pure functions taking projections can be clearer and easier to test when rules belong to an independent policy.

## 10. Checking Impact on Callers Before Changing Signatures

Refactoring a parameter list can affect more places than expected:

```mermaid
flowchart TD
    A["Change function signature"] --> B["Direct callers"]
    A --> C["Interfaces / implementations"]
    A --> D["Tests and mocks"]
    A --> E["Serializers, routes, RPC"]
    A --> F["Framework bindings"]
    E --> G["External clients outside repository"]
```

Questions to answer:

1. Is the function a **private method**, public API, callback, interface method, or payload endpoint?
2. Do callers rely on **parameter order, default values, error types, or overloads**?
3. Is the function passed as a callback, invoked via reflection, dependency injection, or runtime config?
4. If the new object is mutable, could callers retain a reference and mutate fields across async steps?
5. Will passing an object force infrastructure modules to import domain entities directly?
6. Where do values originate? Turning a parameter into an internal query could alter read timing or side effects.

For public APIs, consider a **forwarding adapter/facade** when compatibility must be preserved: legacy inputs map into the new command while callers migrate incrementally. Avoid maintaining two diverging logic paths long-term without clear justification.

## 11. Tests: Proving Semantics and Behavior Stay Intact

For the shipping fee example, compare inputs and behavior before and after restructuring; **do not rely solely on TypeScript compiling**.

| Scenario | Expected result per illustrative formula | What it protects |
| --- | --- | --- |
| INNER, 500 g, non-fragile, not eligible | 22,000 VND | Region and weight rounding |
| OUTER, 501 g, fragile, not eligible | 44,000 VND | Rounding up to two 500 g tiers and fragile fee |
| INNER, 500 g, eligible, subtotal 100,000 | 0 VND | Free-shipping threshold, unaffected by phone number |
| INNER, 500 g, eligible, subtotal 99,999 | 22,000 VND | Just below threshold |
| Two commands with identical fee fields but different recipients | Identical fee | Calculator ignores unrelated PII |
| `isGold` field in historical record | Stored per legacy contract | Tier meaning is not silently altered into a different benefit |

Illustrative test snippet:

```ts
// Pseudo-test: replace expect with the project's test framework.
expect(calculateShippingFee({
  region: "INNER",
  parcel: { weightGrams: 500, fragile: false },
  subtotalVnd: 99_999,
  benefit: { freeShippingEligible: true }
})).toBe(22_000);

expect(calculateShippingFee({
  region: "OUTER",
  parcel: { weightGrams: 501, fragile: true },
  subtotalVnd: 0,
  benefit: { freeShippingEligible: false }
})).toBe(44_000);
```

Structural and behavioral verification should include:

- **Characterization tests:** capture current outputs and errors before changes; cross-check against true business specs.
- **Pure calculation unit tests:** edge cases for money, weight, regions, and benefits.
- **Integration tests:** verify exact persisted records and returned values at the coordinator layer.
- **Contract tests:** when signatures touch APIs, events, or RPCs, ensure payloads and field names do not drift unexpectedly.
- **Historical data checks:** using approved test-environment samples, verify tier, benefit, and point-in-time snapshot meanings remain unchanged.
- **Data-exposure checks:** verify payloads passed to calculators or external modules contain only allowlisted fields, even when serializers or loggers run automatically.

**Things not verified by this simplified example:** transactions, concurrency, idempotency, retries on `save` failure, and production carrier tariffs. If changes touch those areas, test them explicitly; never assume extracting an object protects them.

## 12. Metrics and Evidence for Deciding Whether to Refactor

Numbers only highlight candidates for improvement:

- **Parameter count and same-typed parameter count:** locate positional-swap hazards at call sites.
- **Callers impacted when adding a field:** measures actual blast radius.
- **Data clumps:** do groups of values repeatedly travel together across signatures and state?
- **Feature Envy:** must the new function inspect many internal fields of an entity it does not own?
- **Fan-out / module coupling:** does passing a whole object increase the packages, types, or domains a function knows about?
- **Change coupling:** does a single rule change force edits across scattered functions or DTOs?
- **Unused fields and excess payload data:** assesses unnecessary information crossing boundaries.
- **Test coverage around affected paths:** verifies data contracts and error handling.

For example, shrinking 11 parameters down to 1 object is not automatically a win if that object has 40 fields and gets passed to five modules. Conversely, two cohesive objects (`Destination` and `ParcelSpec`) plus a couple of clear business inputs can be far easier to read and less coupled than one generic object.

## 13. Common Counterexamples

### 13.1. Passing a "God Context" through every layer

```ts
function calculateFee(appContext: ApplicationContext) {
  // appContext contains request, user, DB, config, logger, cache...
}
```

The fee function can now reach anything inside the context; dependencies and side effects become opaque. Pass a small `ShippingRateInput` instead wherever possible.

### 13.2. Narrowing the type on paper while keeping a large runtime reference

Declaring `const input: Pick<Customer, "tier"> = customer` does not strip fields at runtime. Whenever data minimization matters, **construct a new projection via allowlist**.

### 13.3. Changing units or validation inside the same refactoring

Turning `weightGrams` into `Weight` can be helpful, yet adding new limits or changing rounding is a behavior change. Separate those decisions for clearer reviews and tests.

### 13.4. Replacing source objects with scattered getters

`calculateFee(customer)` reading `customer.profile.level`, `customer.orders.total`, and `customer.flags` can introduce **Feature Envy** or couple to external state. Have the owning component expose a **specific benefit decision** when context supports it.

### 13.5. Cramming everything into an object of optional fields

When one command serves multiple distinct tasks, `?` optional fields make invalid combinations type-valid. Consider splitting commands per use case or using a discriminated union when real variants exist.

### 13.6. Adding an object without reducing responsibilities

If a function still calculates prices, records payments, sends emails, and updates reports, a new `RequestObject` leaves mixed responsibilities untouched. Investigate **Long Method**, **Large Class**, or **Shotgun Surgery** along with their invariants.

## 14. Practical Code Review Workflow

1. **Describe the real pain:** callers swap positions, duplicate parameter groups, or rule edits ripple widely.
2. **List every parameter and where it is used:** separate direct, indirect, and unused values.
3. **Group by concept and lifecycle:** shipping address, parcel measurements, benefits, identifiers, historical data.
4. **Identify rule owners:** what behavior does an entity provide; what computed result does a calculator actually need?
5. **Choose exposure level:** whole object if it fits the contract; narrow projection/command if only a slice is needed.
6. **Design types and validation:** names, units, required fields, mutability, point-in-time semantics.
7. **Trace callers and integration contracts:** identify direct updates vs. compatibility adapters.
8. **Lock down behavior before editing:** test outputs, side effects, errors, payloads, and relevant historical data.
9. **Refactor incrementally:** group inputs, extract pure functions, narrow exposed data, migrate callers.
10. **Evaluate after changing:** clearer call sites, fewer module dependencies, preserved behavior, and cleaner boundaries.

Short review note template:

```text
Current signature: ...
Observed pain: ...
Meaningful data groups: ...
What receiver truly needs: ...
Data not to expose: ...
Chosen object(s): ...
Why not whole object: ...
Affected callers/contracts: ...
Protective tests: ...
Open questions to verify: ...
```

## 15. Practice Exercise

Consider a course-enrollment discount calculator:

```ts
function calculateEnrollmentOffer(
  studentId: string,
  email: string,
  membershipTier: "STANDARD" | "PREMIUM",
  courseId: string,
  baseFeeVnd: number,
  courseCategory: "TECH" | "COMMUNITY",
  enrollmentDate: Date,
  referralCode: string | null,
  isFirstEnrollment: boolean,
  locale: string
): number {
  // Computes fee after offer; signature illustrated here only.
  return baseFeeVnd;
}
```

Assume after reading the implementation and verifying business rules, the calculation **only needs**: `membershipTier`, `baseFeeVnd`, `courseCategory`, `enrollmentDate`, `referralCode`, and `isFirstEnrollment`. `studentId`, `email`, `courseId`, and `locale` do not participate in the algorithm.

Tasks:

1. Classify all 10 parameters into **identity**, **contact**, **course**, **student policy**, **timing**, and **referral** groups.
2. Propose a minimal input type for the **offer calculator**; name nested groups only where genuinely meaningful.
3. Explain why passing full `StudentAccount` and `CourseEntity` objects could introduce unnecessary coupling.
4. Write how to build a **fresh projection** from source objects; explain why `Pick` does not remove runtime fields.
5. List two conditions to verify before changing the signature, such as policy effective date and rounding rules.
6. Propose tests confirming calculation outputs, error codes, and caller behavior remain unchanged.

### Reference solution

You might structure the input object as:

```ts
type OfferInput = Readonly<{
  studentBenefit: Readonly<{
    membershipTier: "STANDARD" | "PREMIUM";
    isFirstEnrollment: boolean;
  }>;
  course: Readonly<{
    baseFeeVnd: number;
    category: "TECH" | "COMMUNITY";
  }>;
  enrollmentDateEpochMs: number;
  referralCode: string | null;
}>;

const input: OfferInput = {
  studentBenefit: {
    membershipTier: student.membershipTier,
    isFirstEnrollment: enrollmentHistory.isFirst
  },
  course: {
    baseFeeVnd: course.baseFeeVnd,
    category: course.category
  },
  enrollmentDateEpochMs: enrollmentDate.getTime(),
  referralCode
};
```

This is an **explicit projection**; it holds no reference to the full `student` or `course`. Still, verify whether membership tier should reflect tier at enrollment time or current tier, and whether converting `Date` to an epoch timestamp preserves timezone/effective-date interpretation. When uncertain, keep the original representation and test the contract before switching.

Depending on context, you could simplify further by having the benefit owner compute `eligibleDiscount` and pass that result to the fee calculator. No need to proliferate classes solely to eliminate primitive parameters.

## 16. Key Takeaway

Solving **Long Parameter List** does not mean blindly "replacing many parameters with one object." Choose objects representing **real domain concepts**, and pass only the data **needed for the exact task**.

- Use **Parameter Object** when a group of values shares semantics and invariants.
- Use **Preserve Whole Object** when the receiver truly operates on that object.
- Use a **narrow projection or command** when only part of the data is needed, especially across module, API, and event boundaries.
- Keep contracts, validation, point-in-time semantics, units, errors, and side effects verified by tests.
- Judge by real maintainability and coupling—not merely by counting parameters before and after.

**Deciding question:** "Which object helps the function understand its exact job without exposing anything outside that job?"

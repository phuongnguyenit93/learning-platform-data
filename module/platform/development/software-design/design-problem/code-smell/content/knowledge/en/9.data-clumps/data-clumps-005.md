# Extracting a Data Object or Value Object by Meaning

In a delivery system, several consecutive functions take parameters such as **streetLine**, **city**, **countryCode**, and **postalCode**; another group of functions always passes **deliveryStartUtcMs** and **deliveryEndUtcMs**. Each function may work correctly, yet anyone editing the code must remember which parameters travel together, validate them in multiple places, and repeatedly decide which data truly belongs to one concept.

This situation suggests **Data Clumps**: a group of values that frequently appears or changes together, potentially lacking an appropriate name and design boundary. Common remedies are **Introduce Parameter Object**, **Extract Class**, or creating a **Value Object**. However, simply seeing several fields sitting next to each other is not a reason to merge them. The right boundary must reflect **business meaning**, **invariants**, **ownership**, and **reason to change**.

This lesson belongs to the **Data Clumps** chapter of the Code Smell module. We will distinguish **data objects** from **value objects**, analyze TypeScript examples, verify effectiveness through tests and real changes, and avoid refactorings that merely add wrapper layers without improving maintainability.

## 1. Learning Objectives

After this lesson, you can:

1. Identify Data Clumps in function parameters, class fields, data-exchange objects, and call chains across modules.
2. Distinguish a **data group with a shared meaning** from values that merely appear together due to current UI or workflow.
3. Choose between **Parameter Object**, **Data Object/record**, **Value Object**, or **Entity** based on responsibility, invariants, identity, and lifecycle.
4. Design validated value construction, value-based equality, and usage interfaces that clarify contracts.
5. Refactor step by step, preserve behavior at APIs and persistence layers, add appropriate tests, and evaluate maintainability with evidence.

## 2. What Are Data Clumps and Why Do They Matter?

A **data clump** is a group of values that tends to travel together in multiple places: appearing together in function signatures, passing through multiple layers, stored side by side in multiple classes, or frequently changing in sync. For example:

~~~ts
function estimateDeliveryFee(
  streetLine: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined
): number {
  // ...
  return 0;
}

function printShippingLabel(
  streetLine: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined
): string {
  // ...
  return "";
}
~~~

Both functions accept four components that look like a **delivery address**. If only one place uses **countryCode**, other places may still have to accept or forward the whole group. When the system adds a second address line, multiple signatures and call sites must change together. Placing the data group inside a meaningful boundary can reduce missing arguments, ordering mistakes, and duplicated validation logic.

Even so, **Data Clumps are a signal, not a design conclusion**. Several parameters may be grouped solely because an API needs enough information for one operation, not because they share a lifecycle. You must prove **they form a real concept** before creating a new type.

### 2.1. Common Signals

| Signal | Example | Question to Investigate |
| --- | --- | --- |
| Same parameter group repeats across functions | **line1, city, countryCode, postalCode** | Do they share an "address" meaning and validation rules? |
| Same field pair/trio in multiple classes | **startAt, endAt** in delivery and pickup schedules | Is there a start-before-end invariant and shared comparison rules? |
| Multiple same-typed arguments easy to swap | **minAmount, maxAmount** both numbers | Is this a value range with valid bounds? |
| Repeated normalization and validation | Every place trims address and checks time range | Is the rule truly a single shared source of truth? |
| Values forwarded through layers that do not use them | Controller → service → repository carries all four fields | Can a single concept be passed instead of an error-prone parameter bundle? |
| Same group edited together in PRs | Every address addition touches multiple functions | Is the boundary fragmented, or is this a legitimate cross-layer contract update? |

A heuristic test is **trying to drop one component**: if the remaining components can no longer express the full concept or a set of rules becomes awkward to enforce, they likely belong to one group. Yet this is not an absolute proof: **postalCode** may be optional depending on the country; an address without a postal code can still be valid under the contract.

### 2.2. Why "Traveling Together" Is Not Enough

**customerName**, **customerEmail**, and **lastLoginAt** appear together in a customer report, yet they can have different purposes and lifecycles. Bundling all three into **CustomerInfo** with shared validation logic may only create an overly broad "data bag". Likewise, **orderId** and **paymentId** passed together during reconciliation do not necessarily become a Value Object named **OrderPayment**; first clarify the business relationship, owner, and usage scope.

What you are looking for is **semantic cohesion**, not mere syntactic proximity.

## 3. Distinguishing Parameter Object, Data Object, Value Object, and Entity

These concepts can take similar syntactic forms in code while serving **different needs**:

| Model Kind | Primary Purpose | Identity and Invariants | Example |
| --- | --- | --- | --- |
| **Parameter Object** | Groups related parameters to clarify interfaces, prevent swapped order, and ease evolution | May be a simple data type without self-enforcing all rules | **DeliveryRequestOptions** |
| **Data Object / record / DTO** | Carries structured data across layers or protocols | Usually describes shape only; data is not necessarily validated | **DeliveryAddressDto** |
| **Value Object** | Represents a meaningful value with immutability and its own operations/contract | Compared by **value**, usually immutable, independent of instance ID | **DeliveryWindow**, **PostalAddress**, **Money** |
| **Entity** | Represents an object with its own identity and lifecycle even as attributes change | Compared by **identity** and manages state transitions/invariants | **Order**, **Shipment**, **Customer** |

**Not every Parameter Object needs to become a Value Object.** If a parameter group is meaningful only for a single operation and has no rules to encapsulate, an interface or readonly record suffices. A **Value Object** makes more sense when the group has a domain definition, invariants like **start < end**, or operations like **contains**, **overlaps**, **equals**.

A **delivery address of an order at confirmation time** can often be a Value Object. In contrast, an account's **address book**, containing records with IDs and independent update lifecycles, may contain **Entities**. Both models coexist naturally: entities manage saved address records; address values store snapshots on orders.

### 3.1. What Should a Value Object Own?

1. Clear **name and meaning** in the system's language.
2. **Validity conditions** of the value, to the extent the component can verify itself.
3. **Appropriate operations** on the value: comparison, formatting, intersection, or containment checks.
4. **Equality semantics**: two values are considered equal when their meaningful attributes match according to agreed rules.
5. **Immutability or controlled change**: preventing a caller from mutating a component and breaking validity.

**Do not force every Value Object to be a class.** A readonly type and a validating factory may be enough; a class is helpful when encapsulating constructors, invariants, or behavior. Choose the simplest abstraction that protects the meaning.

## 4. Running Example: Delivery Data Scattered as Parameters

Suppose a delivery application has these requirements:

- A shipping address consists of **line1, city, countryCode**, and **postalCode** when required by country.
- The scheduled window has **startAtUtcMs** and **endAtUtcMs** in milliseconds since the Unix epoch in UTC.
- In this example, **start must be strictly less than end**; the window is treated as a half-open interval **[start, end)** so adjacent windows do not overlap.
- Input arriving at the HTTP boundary must be validated before creating a delivery command.

This is a **hypothetical lesson contract**, not a global postal address rule or a complete delivery scheduling system.

### 4.1. Before Improvement: Repeated Parameter Lists

~~~ts
function scheduleDelivery(
  orderId: string,
  line1: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined,
  startAtUtcMs: number,
  endAtUtcMs: number
): void {
  if (!line1.trim() || !city.trim()) {
    throw new Error("INVALID_ADDRESS");
  }
  if (startAtUtcMs >= endAtUtcMs) {
    throw new Error("INVALID_WINDOW");
  }
  // Persist delivery schedule via the application repository.
}

function calculateDeliveryQuote(
  line1: string,
  city: string,
  countryCode: string,
  postalCode: string | undefined,
  startAtUtcMs: number,
  endAtUtcMs: number
): number {
  // May duplicate reading and validating these components.
  return 0;
}
~~~

Both functions carry the same **address** and **time window** groups. Every call site risks swapping the two timestamps or omitting a field when the contract changes. If one place checks **start < end** while another forgets, the system can persist invalid schedules. Also distinguish: **address** and **time window** do not have to be a single object; they have **separate meanings, rules, and reasons to change**.

### 4.2. A Mechanical Bundle That Does Not Solve the Problem

~~~ts
type DeliveryDataBag = {
  orderId: string;
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
  startAtUtcMs: number;
  endAtUtcMs: number;
  debug?: boolean;
};

function scheduleDelivery(data: DeliveryDataBag): void {
  // Callers can still construct start >= end,
  // and each function can still validate/normalize differently.
}
~~~

**DeliveryDataBag** reduces positional arguments, yet does not clarify **who owns validation**, which data forms a single concept, or which fields are valid. If the system uses it for storage, display, quoting, and network messaging, this type can grow into an unfocused parameter bag.

Bundling data into an object is a **valid first step** in some situations. However, if the group already suffers from duplicated invariant checks, an object with only public fields may fail to address the root cause.

## 5. Splitting by Meaning: Value Objects for Address and Window

We separate **two concepts**: delivery address and delivery window. Each value has a validating factory, read-only fields, and no knowledge of **Order** or databases. The examples below use TypeScript; the classes can live in the same demo module or be organized along the project's domain boundaries.

### 5.1. DeliveryAddress: Protecting Minimal Structure

~~~ts
type DeliveryAddressInput = Readonly<{
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}>;

class DeliveryAddress {
  private constructor(
    readonly line1: string,
    readonly city: string,
    readonly countryCode: string,
    readonly postalCode?: string
  ) {}

  static create(input: DeliveryAddressInput): DeliveryAddress {
    const line1 = input.line1.trim();
    const city = input.city.trim();
    const countryCode = input.countryCode.trim().toUpperCase();
    const postalCode = input.postalCode?.trim() || undefined;

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new Error("INVALID_DELIVERY_ADDRESS");
    }

    return Object.freeze(
      new DeliveryAddress(line1, city, countryCode, postalCode)
    );
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.countryCode === other.countryCode &&
      this.postalCode === other.postalCode;
  }
}
~~~

**DeliveryAddress** represents a value and needs no separate ID. Two instances are considered equal in this example when their fields match after basic normalization. We **do not automatically lowercase all of line1/city**, because address comparison rules across languages and countries can be complex.

Limitations to understand:

- The two-letter regex checks only the **format** of countryCode, not whether it is a valid or supported country. A real system needs a catalog and proper rules.
- **Postal code** may be optional or required depending on the country; the example does not enforce one global regex.
- A syntactically valid address does not prove that it **exists**, **is deliverable**, or **belongs to the recipient**. Those checks belong to integration or corresponding business steps.
- TypeScript's **Readonly** is checked at compile time; **Object.freeze** adds runtime protection on direct properties. For nested objects, evaluate deeper protection.
- **equals** compares minimally normalized representations; it does not claim that two different textual spellings of the same physical place are equivalent.

If there are **tax address** and **delivery address** with different contracts, do not force both into one class merely because they share similar fields.

### 5.2. DeliveryWindow: Invariants and Behavior of a Time Interval

~~~ts
class DeliveryWindow {
  private constructor(
    readonly startAtUtcMs: number,
    readonly endAtUtcMs: number
  ) {}

  static create(
    startAtUtcMs: number,
    endAtUtcMs: number
  ): DeliveryWindow {
    if (
      !Number.isSafeInteger(startAtUtcMs) ||
      !Number.isSafeInteger(endAtUtcMs) ||
      startAtUtcMs >= endAtUtcMs
    ) {
      throw new Error("INVALID_DELIVERY_WINDOW");
    }

    return Object.freeze(
      new DeliveryWindow(startAtUtcMs, endAtUtcMs)
    );
  }

  contains(instantUtcMs: number): boolean {
    return Number.isSafeInteger(instantUtcMs) &&
      this.startAtUtcMs <= instantUtcMs &&
      instantUtcMs < this.endAtUtcMs;
  }

  overlaps(other: DeliveryWindow): boolean {
    return this.startAtUtcMs < other.endAtUtcMs &&
      other.startAtUtcMs < this.endAtUtcMs;
  }

  equals(other: DeliveryWindow): boolean {
    return this.startAtUtcMs === other.startAtUtcMs &&
      this.endAtUtcMs === other.endAtUtcMs;
  }
}
~~~

With the half-open interval **[start, end)**, an instant equal to **end** does not belong to the window, and two windows **[10:00, 11:00)**, **[11:00, 12:00)** do not overlap. Placing the invariant in the factory ensures every caller constructs windows under the same rule instead of manually comparing start/end.

The example uses UTC milliseconds to avoid sharing mutable **Date** objects. However, timestamps do not carry a **display time zone**, holiday calendar, daylight saving time, or courier shifts. If the domain requires "deliver at 9 AM in Hanoi", explicitly define how **local time and time zone** convert to absolute instants at the boundary instead of silently treating local time as UTC.

### 5.3. API After Separating the Concepts

~~~ts
type DeliveryCommand = Readonly<{
  orderId: string;
  address: DeliveryAddress;
  window: DeliveryWindow;
}>;

function scheduleDelivery(command: DeliveryCommand): void {
  const { orderId, address, window } = command;
  // Verify permission to act on orderId, order status,
  // and persist information via the repository.
  console.log(orderId, address.city, window.startAtUtcMs);
}

const address = DeliveryAddress.create({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN"
});
const window = DeliveryWindow.create(
  Date.parse("2026-12-10T02:00:00Z"),
  Date.parse("2026-12-10T04:00:00Z")
);

scheduleDelivery({
  orderId: "ORD-123",
  address,
  window
});
~~~

**DeliveryCommand** is a **Parameter Object** tailored to a single use case, not necessarily a Value Object. It groups the request's data, where **address** and **window** are Value Objects carrying their own invariants. **orderId** is the order's identity and should not become part of **address equality** or **window equality**.

The snippet keeps **orderId: string** to keep focus on Data Clumps. An application with multiple identifier types can introduce a dedicated **OrderId** after verifying requirements. Separating values does not replace checking **whether the order exists, whether the user has permission, and whether the order status allows scheduling**.

### 5.4. Responsibility Map After Improvement

~~~mermaid
flowchart TD
    A["HTTP DTO: raw data"] --> B["Parser / validation at boundary"]
    B --> C["DeliveryAddress: address value"]
    B --> D["DeliveryWindow: valid time interval"]
    C --> E["DeliveryCommand: use-case parameter"]
    D --> E
    E --> F["Delivery service: permissions & workflow"]
    F --> G["Repository / adapter: persistence"]
~~~

The Value Objects enforce **intrinsic invariants**; the use case orchestrates the action and checks conditions **related to identity, permissions, slot availability, or Order state**; the repository handles persistence. Consequently, you do not have to cram all business logic into an address or window class.

## 6. Group by Reason to Change, Not by Surface Similarity

When you see two repeated field groups, ask:

1. **Do users or domain experts call this group by a shared name?** "Delivery window" carries clearer meaning than "two numbers start/end".
2. **Do the values share invariants?** A window requires start before end; an address requires specific fields per contract.
3. **Are the values usually used as one unit?** Scheduling needs both start and end; one should not be used while forgetting the other.
4. **Does the group share a lifecycle or reason to change?** The window may change due to rescheduling; the address may change when the customer provides updated details.
5. **Is there meaningful shared behavior to name?** For example, a window can **overlaps** and **contains**, rather than merely holding two numbers.
6. **Does grouping create unnecessary coupling?** Should a service needing only countryCode to select tax depend on the entire **DeliveryAddress**, or accept a **CountryCode**?

### 6.1. Counter-Example: Two Groups with Identical Structure but Different Meaning

Suppose **PromotionPeriod** and **DeliveryWindow** both contain start and end. They may match as two timestamps, yet their boundary rules can differ: a promotion may run through the end of a day in the business time zone, whereas a delivery window is a half-open UTC instant interval. Merging both into a single **TimeRange** class can force every caller to deal with flags or exception rules.

If the exact same interval math is genuinely reused widely under the **same contract**, a general **TimeInterval** can help. Still, **prove identical semantics** before reusing. Likewise, **BillingAddress** and **DeliveryAddress** can share a basic address structure while keeping distinct validation rules, lifecycles, and owners.

### 6.2. Counter-Example: Every Parameter Appearing in One Call

~~~ts
function renderOrderSummary(
  customerName: string,
  orderTotalCents: number,
  orderStatus: string,
  themeName: string
): string {
  // Values needed together to render, but not yet a Value Object.
  return "";
}
~~~

They appear together because of the **rendering** task. An **OrderSummaryViewModel** can be a reasonable Parameter Object to pass to the UI, but creating a domain Value Object with shared invariants between **themeName** and **orderTotalCents** would lack justification.

## 7. Checking Identity, Immutability, and Ownership

### 7.1. Where Do Values Differ from Entities?

Two **DeliveryWindow** instances with the same start/end are considered equal by **value** in this model. In contrast, two **Shipment** instances may share the same address and window yet remain **two separate shipments** with distinct identities and histories. Shipment fits an **Entity** when tracking numbers, status, and independent lifecycles must be tracked.

~~~ts
type ShipmentId = string;

class Shipment {
  constructor(
    readonly id: ShipmentId,
    readonly address: DeliveryAddress,
    readonly window: DeliveryWindow
  ) {}
}
~~~

This is a simplified data sample to contrast identity; it does not model the full shipment lifecycle. Do not put delivery status, payment, or edit permissions into **DeliveryAddress** merely because those fields sit near address fields.

### 7.2. Do Not Arbitrarily Introduce Mutable State into Value Objects

A **DeliveryWindow** class that lets callers reassign **startAtUtcMs** or **endAtUtcMs** can slip into an invalid `start >= end` state. The safeguard is **no setters**—create a new value on reschedule and pass it through the workflow owner.

TypeScript's **Readonly** protects during type-checking; **Object.freeze** in the example protects direct fields at runtime. Data read back from JSON or an ORM must still pass through a valid factory/parser rather than being cast directly and bypassing invariants.

### 7.3. Do Not Confuse Co-Storage with Co-Ownership

Address and window columns may reside in the same **shipments** table. That does not force them into a single Value Object. Columns belong to the **database schema**, while values belong to the **domain model**; multiple Value Objects can map to one table, and one Value Object can span multiple columns.

When a **confirmed order** needs to retain the delivery address at placement time, the system can store an address snapshot in Order/Shipment rather than referencing a **profile address that can be edited later**. The questions to resolve are **which point in time this value belongs to, who may change it, and who retains the historical copy**.

## 8. Tests Protecting Value Boundaries Before and After Refactoring

These tests use **node:assert/strict**, assuming the classes from Section 5 are defined/imported into the test module.

### 8.1. Value Creation and Invariant Tests

~~~ts
import assert from "node:assert/strict";

const addressA = DeliveryAddress.create({
  line1: " 12 Example Street ",
  city: " Ho Chi Minh City ",
  countryCode: "vn",
  postalCode: "700000"
});
const addressB = DeliveryAddress.create({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN",
  postalCode: "700000"
});

assert.equal(addressA.countryCode, "VN");
assert.equal(addressA.equals(addressB), true);
assert.throws(
  () => DeliveryAddress.create({
    line1: "",
    city: "Hanoi",
    countryCode: "VN"
  }),
  /INVALID_DELIVERY_ADDRESS/
);

const morning = DeliveryWindow.create(1_000, 2_000);
const noon = DeliveryWindow.create(2_000, 3_000);
const overlapping = DeliveryWindow.create(1_500, 2_500);

assert.equal(morning.contains(1_000), true);
assert.equal(morning.contains(2_000), false);
assert.equal(morning.overlaps(noon), false);
assert.equal(morning.overlaps(overlapping), true);
assert.throws(
  () => DeliveryWindow.create(2_000, 1_000),
  /INVALID_DELIVERY_WINDOW/
);
assert.throws(
  () => DeliveryWindow.create(Number.NaN, 3_000),
  /INVALID_DELIVERY_WINDOW/
);
~~~

These assertions verify rules **owned by the two Value Objects themselves**. They do not prove the address is deliverable or the time slot has capacity. Those rules require additional data sources and tests at the calling layer.

### 8.2. Test Use-Case Behavior, Not Just Class Structure

Before changing a function signature from seven parameters to **DeliveryCommand**, record observable behavior: which requests succeed, when requests are rejected, what gets saved, and whether errors affect transactions. Tests confirming only that **the parameter count dropped** do not protect behavior.

A unit test for the use case can use a fake repository to record saved data; integration tests should protect database mappings, JSON, and external systems. If address normalization alters display text or strips whitespace users expect preserved, verify requirements before treating it as a pure refactoring.

### 8.3. Testing Tricky Boundaries

| Scenario | Check Needed | Why? |
| --- | --- | --- |
| start equals end | Factory rejects | Empty intervals are disallowed under example contract |
| Two adjacent intervals | Non-overlapping under [start, end) | Avoid false conflict bookings from off-by-one boundaries |
| Non-integer or unsafe UTC timestamps | Factory rejects | Prevent unstable timestamp comparisons |
| Lowercase countryCode | Intentional normalization | Avoid inconsistent handling across callers |
| Address missing city | Reject under example contract | Minimal structural invariant |
| Address with Unicode and punctuation | Preserve valid data | Do not apply ASCII-only regex to street or city names |
| Loading legacy records missing new fields | Explicit migration/compatibility mechanism | Avoid breaking historical data on schema change |
| Two concurrent reschedule requests | Concurrency control in repository/use case | Immutable Value Objects alone do not prevent lost updates |

You do not need tests for every getter line. Prioritize **invariants, real usage paths, boundary conditions, and compatibility risks**.

## 9. Incremental Refactoring to Preserve Compatibility

A manageable approach:

1. **Read all usages of the data group.** Separate callers applying the same rules from callers that merely share similar structure.
2. **Name the group meaningfully.** E.g., **DeliveryAddress** and **DeliveryWindow** instead of **CommonFields** or **DataBundle**.
3. **Clarify the current contract.** Which values are optional, how normalization works, whether intervals are closed or half-open, how errors are handled, and which schemas are in use?
4. **Write characterization tests.** Capture existing behavior before changing structure; separate bug fixes from requested business changes.
5. **Create the new types internally.** Add validated factories/parsers and meaningful operations. No need to change public APIs right away.
6. **Migrate one tested flow.** Introduce the Parameter Object or Value Object into the use case, keeping boundary mappings while external consumers still send flat fields.
7. **Remove duplicate logic once verified.** Move checks belonging to the value into the factory/value object; avoid maintaining two sources of rules.
8. **Review diffs and run appropriate checks.** Type-check, unit tests, integration tests, serialization tests, and migrations when storage contracts change.
9. **Measure results on the next change.** When adding a new address rule or editing window conditions, are there fewer unrelated edit sites?

### 9.1. External DTOs Can Keep Legacy Fields

~~~ts
type ScheduleDeliveryDto = {
  orderId: string;
  line1: string;
  city: string;
  countryCode: string;
  postalCode?: string;
  startAtUtcMs: number;
  endAtUtcMs: number;
};

function toDeliveryCommand(dto: ScheduleDeliveryDto): DeliveryCommand {
  return {
    orderId: dto.orderId,
    address: DeliveryAddress.create({
      line1: dto.line1,
      city: dto.city,
      countryCode: dto.countryCode,
      postalCode: dto.postalCode
    }),
    window: DeliveryWindow.create(
      dto.startAtUtcMs,
      dto.endAtUtcMs
    )
  };
}
~~~

The DTO continues matching the legacy payload; internally, the use case receives validated concepts. The example assumes **dto has passed runtime schema validation** before calling **toDeliveryCommand**. In real systems, data from HTTP must be treated as untrusted even when TypeScript types the variable.

### 9.2. Caution with Public Changes

Changing an API from flat parameters/fields to **address: {...}** and **window: {...}** can break legacy clients. Do not treat this as an internal refactoring. Keep a compatibility adapter, version the API, or roll out a phased migration. If the database previously stored addresses as a single free-form string, plan data migration/preservation carefully; do not split strings on commas and claim they are normalized.

### 9.3. When a Value Object Becomes a "Shared Bottleneck"

If multiple teams have different address policies, forcing everything through one **GlobalAddress** with dozens of options creates coupling. **DeliveryAddress** and **BillingAddress** can share a basic structural type while keeping context-specific validation rules when requirements differ. Do not turn a value object into a dumping ground for other objects' behaviors.

## 10. Relating Data Clumps to Other Code Smells

Data Clumps often appear alongside core smells of this module, though each label is only a **clue**, not automatic proof of root cause:

| Code Smell | Possible Connection | What to Verify |
| --- | --- | --- |
| **Long Method** | A long function accepts many loose variables and repeats address/window checks | Does extracting the data group clarify business steps, or just add a wrapper? |
| **Large Class** | A class holds multiple unrelated field groups and validation logic | Which groups have independent invariants and reasons to change? |
| **Duplicate Code** | Multiple functions trim/parse addresses or check start < end | Do they genuinely share the same value contract, or do domain rules differ? |
| **Feature Envy** | An external service repeatedly reads a group's fields to make decisions | Do operations like **overlaps** belong near **DeliveryWindow**? |
| **Shotgun Surgery** | Adding one address field forces edits to many signatures and adapters | Is this fragmentation of one concept, or legitimate updates across external contracts? |

For example, moving **startAtUtcMs/endAtUtcMs** into **DeliveryWindow** can reduce Duplicate Code in checks and help avoid swapped arguments. Yet if changing a time window still forces rewriting pricing, notifications, and driver scheduling, examine broader **business responsibility** boundaries, not just data types.

## 11. Verifying Through Context, History, and Metrics

### 11.1. Investigation Questions Should Start from Real Changes

Suppose the team receives a requirement: **"Reject inverted delivery windows and return consistent errors across all endpoints."** Before refactoring, investigate:

- How many places currently compare start and end manually?
- Does any place treat end as **inclusive** while another treats it as **exclusive**?
- Does any point read local-time timestamps and treat them as UTC?
- Do these places share **the same delivery window concept**, or are some promotion periods/inventory holds with different rules?
- Do existing tests cover start = end and adjacent windows?

This gives evidence for consolidating rules into a **DeliveryWindow** with a clear contract. If the codebase has only one short local function with no reuse demand or complex invariants, extracting a value object may not be worth the cost.

### 11.2. Supporting Metrics, Not Automatic Decisions

| Observation | How It Helps | Limitation |
| --- | --- | --- |
| Number of times the same parameter group repeats | Pinpoints potential Data Clumps | Identical names do not guarantee shared semantics |
| Function signature length | Flags risk of swapped arguments and poor readability | Many parameters can be reasonable in a simple adapter |
| Number of places validating/normalizing the same shape | Reveals scattered rules | Must confirm they enforce the exact same policy |
| Bugs from swapped arguments, missing fields, wrong units/bounds | Quantifies real design cost | Needs reliable defect data and context |
| PR history: files changing together | Detects changes rippling across many places | One PR may bundle unrelated tasks |
| Reading, review, and test-editing time | Assesses post-refactor maintainability | Depends on team experience and requirement scope |
| Increase in types/classes after refactor | Flags risk of over-abstraction | Neither good nor bad by itself; judge by responsibility and behavior |

There is no fixed threshold like "three occurrences require creating a class". **Repetition count prioritizes investigation; invariants and reasons to change determine boundaries.**

## 12. Common Mistakes When Extracting Data Clumps

**Mistake 1: Turning every parameter list into an object.** This simply shifts variables into a data bag, forcing readers to open the type definition to see which fields matter. For simple local functions, a few well-named parameters can be clearer.

**Mistake 2: Merging due to identical shape.** Two time intervals with different boundary conditions should not necessarily share one Value Object. Two addresses with different lifecycles and rules should not be forced into one policy either.

**Mistake 3: Adding public getters/setters and assuming invariants are safe.** Callers can still produce `start >= end`. If the goal is guaranteeing valid values, control creation and mutation.

**Mistake 4: Mixing entity data into a value object.** Adding **shipmentId**, delivery status, and retry logic to **DeliveryWindow** destroys focus. Value Objects describe a value; Entities manage identity and lifecycle.

**Mistake 5: Pushing all checks into the constructor.** A value object can validate `start < end` on its own, whereas **slot availability**, **user scheduling permission**, or **carrier support for an address** depend on external resources and context, and usually belong in the appropriate service/domain layer.

**Mistake 6: Silently changing data normalization.** Trimming, uppercasing, or timestamp parsing can change behavior and displayed values. Verify legacy contracts, tests, and compatibility plans before changing them.

**Mistake 7: Sharing one system-wide Value Object too early.** A shared type may accumulate flags or dependencies on many modules, turning into a new **Large Class** or widening the blast radius of small changes.

## 13. Practice Exercises and Suggested Answers

### Exercise 1. Do Two Parameters Form a Value Object?

~~~ts
function applyPriceFilter(minCents: number, maxCents: number): void {
  // ...
}
~~~

**Question:** Should we create **PriceRange**?

**Hint:** If multiple places need the same **min <= max** rule, same currency semantics, and **contains/overlaps** operations, a Value Object can help. If this is merely a local UI filter where **min/max** can be left blank independently, a simple Parameter Object may also suffice. Also consider how "unbounded" is represented.

### Exercise 2. Name, Email, and Phone Number Clump

A delivery registration page uses **recipientName, recipientEmail, recipientPhone**. Two other APIs also use these three fields, yet one sends only email notifications while the other contacts drivers by phone.

**Hint:** A **RecipientContact** concept may exist, but ask whether email/phone are required simultaneously or per channel, whether validation rules match, and whether data changes per recipient or per delivery order. Do not turn all customer info into a large **CustomerData** or force email-only APIs to pass phone numbers.

### Exercise 3. Equality by Value or by Identity?

Two shipments A and B have the same delivery address and same time window. Should A and B be considered identical?

**Hint:** No. **DeliveryAddress** and **DeliveryWindow** can be equal by value, whereas **Shipment** is an entity with its own ID and lifecycle. Do not use **address.equals()** to determine shipment identity.

### Exercise 4. When Does Refactoring Change Behavior?

Previously, the system allowed start = end and interpreted it as a "request to reschedule delivery time". After refactoring, **DeliveryWindow.create** rejects all equal cases.

**Hint:** This is a **business behavior change** if legacy data used start = end with a valid meaning. Identify the actual data variants and contract—perhaps modeling a distinct **unscheduled** state—instead of forcing it into an invalid time range. Extracting an object must not silently alter accepted rules.

### Exercise 5. Distinguishing Data Clumps from Use-Case Parameters

A **CreateOrder** command includes **customerId, cartItems, shippingAddress, couponCode, paymentMethod**. Should all of them become a Value Object with an **equals** method?

**Hint:** A **CreateOrderCommand** as a Parameter Object can be clear and helpful for passing data. However, its parts have distinct responsibilities; there is insufficient basis to treat the entire command as a domain Value Object with shared invariants or value equality. **shippingAddress** can be its own Value Object; **customerId** is an identity; **cartItems** may belong to a cart model.

### Exercise 6. Evaluating Post-Extraction Results

The team created **DeliveryAddress** yet still maintains five copies of **isValidDeliveryAddress** across services. Adding a new country rule still requires editing all five places.

**Hint:** Increasing class count did not reduce Duplicate Code or Shotgun Surgery. Confirm whether all five places share the same contract, move value-intrinsic rules into a parser/factory or appropriately owned policy, and update tests and consumers. If the places have different rules, give them separate names and boundaries instead of forcing one shared function.

## 14. Key Takeaways

**Data Clumps are a signal that a data group may lack an explicit concept and clear responsibilities**, not an order to merge every repeated field. Check whether the group has **shared meaning, shared invariants, shared operations, and related reasons to change**.

**Parameter Object** eases parameter passing; **DTO/Data Object** describes exchange shape; **Value Object** models a value with a contract, typically immutable and compared by value; **Entity** manages identity and lifecycle. Choose the kind that fits the context rather than creating classes out of habit.

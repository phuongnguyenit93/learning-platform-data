# Handling Measurement Units, Currencies, and Timezones When Data Has Its Own Semantics

In business software, `1.25`, `150000`, and `2026-01-01T09:00:00` may be just `number` and `string`. Yet to understand them properly, a reader must know whether it is **1.25 kilograms or grams**, **150,000 dong or 150,000 cents**, and **where 09:00 is, whether it is an occurred instant or a future scheduled time**. Primitives do not carry enough information to prevent every usage mistake.

That is a form of **Primitive Obsession**: the same data type represents concepts with different rules, scattering unit, currency, and time checks across the code. Variable names can aid readability; when risk is significant, we also need contracts, types, or value objects to preserve consistent semantics.

This lesson belongs to the **Primitive Obsession** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is not to replace every `number` and `string` with a class. The goal is to recognize risk using **context, tests, and change evidence**, then pick a suitable refactoring while understanding relationships with **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **quantity**, **representation unit**, **precision**, and **rounding rules**.
- Catch gram/kilogram mix-ups at call sites even when TypeScript allows them because both share type `number`.
- Represent money with an amount plus **currency code**, controlling minor units, addition, and conversion.
- Distinguish **instant**, **local date/time**, **calendar date**, **duration**, **UTC offset**, and **IANA timezone**.
- Analyze appointment bugs around Daylight Saving Time (DST) transitions and UTC-shifted reporting dates.
- Decide where a **Value Object** is needed, where a clearly named conversion function suffices, and where primitives should remain.
- Plan refactorings, tests, and contract migrations without silently changing behavior.

## 2. An Order with Three Easily Misinterpreted Fields

Suppose a system receives a request for quoting and scheduling delivery:

~~~typescript
type RawCheckoutRequest = {
  weight: number;
  total: number;
  deliverAt: string;
};
~~~

Example payload:

~~~json
{
  "weight": 1.25,
  "total": 150000,
  "deliverAt": "2026-01-01T09:00:00"
}
~~~

Three mandatory questions:

| Field | Unclear meaning | Real bug that can occur |
| --- | --- | --- |
| `weight` | Grams, kilograms, or pounds? | Unit mix-up and wrong shipping fee calculation |
| `total` | VND, USD, cents, or a converted value? | Adding incompatible currencies, wrong payment amount |
| `deliverAt` | Instant or 09:00 at the delivery destination? Which timezone? | Wrong hour or date, especially around DST |

You cannot solve everything merely by renaming `weight` to `weightKg`. Naming is one layer of defense, yet code can still pass `weightKg` into a function expecting `weightGrams: number` because both have type `number`.

### Diagram of Semantic Data Flow

~~~mermaid
flowchart LR
  A["HTTP / JSON / CSV<br/>number, string"] --> B["Boundary validation & normalization"]
  B --> W["Weight<br/>explicit unit"]
  B --> M["Money<br/>amount + currency"]
  B --> T["Instant / LocalDateTime<br/>explicit timezone"]
  W --> C["Calculate shipping fee"]
  M --> C
  T --> D["Schedule delivery"]
  C --> E["Order / Event"]
  D --> E
~~~

The diagram illustrates one design option. There is no rule forcing every system to create three standalone classes. What matters is **not letting multiple services guess the meaning of raw data in different ways**.

## 3. When Do Primitives Start Creating Risk?

A `number` representing a loop counter or a `string` representing a UI label is not necessarily a code smell. Primitive Obsession is worth investigating when:

1. Multiple callers write their own `kg * 1000`, `usd * 100`, or `Date.parse(...)` conversions.
2. Functions take multiple numbers whose positions are easy to swap while carrying different meanings: grams, centimeters, dong, seconds.
3. Operations combine incompatible quantities without the compiler catching it.
4. Repeated checks appear: `weight > 0`, supported currency codes, valid dates.
5. A partner contract change forces multiple classes to edit the same rule.
6. Production bugs or failed tests arise from unit, timezone, or rounding mix-ups.

Example:

~~~typescript
function createQuote(
  weight: number,
  shippingFee: number,
  declaredValue: number,
  deliverAt: string
): number {
  return weight + shippingFee + declaredValue;
}
~~~

This addition is valid only if all three numbers share the same quantity and unit, which neither names nor types guarantee. Here, **adding weight to money is dimensionally wrong**. A stronger data type helps catch such bugs early.

## 4. Measurement Units: Quantity vs. Representation Unit

A **quantity** states what is being measured (mass, length, volume, temperature, duration). A **unit** states how the value is represented (gram, kilogram, centimeter, meter, second).

| Quantity | External input | Potential canonical internal unit | What to confirm |
| --- | --- | --- | --- |
| Parcel mass | 1.25 kg | 1,250 g | Measurement precision and rounding |
| Length | 35 cm | 350 mm | Tolerance and measurement source |
| Delivery distance | 12.4 km | 12,400 m | Road distance or straight-line distance? |
| Duration | 90 minutes | 5,400 seconds | Duration or local calendar? |
| Temperature | 25°C | Unit-aware temperature type | Conversion has an offset, not just a multiplier |

A canonical internal unit reduces conversions, yet requires an **explicit boundary definition** and rules for fractional values.

### 4.1. Unit Mix-Up Bug Even When Type Checking Passes

~~~typescript
function calculateWeightFeeVnd(weightGrams: number): number {
  return Math.ceil(weightGrams / 1_000) * 5_000;
}

const weightKg = 1.25;

const feeVnd = calculateWeightFeeVnd(weightKg);
// Function expects 1,250 grams, yet receives 1.25 kilograms.
~~~

Under the hypothetical formula, the right fee for 1,250 grams is **10,000 VND**. Passing `1.25` produces **5,000 VND**. The formula is not broken; unit information was lost.

### 4.2. Preserving Semantics with a `Weight` Value Object

~~~typescript
class Weight {
  private constructor(public readonly grams: number) {}

  static fromGrams(value: number): Weight {
    if (!Number.isSafeInteger(value) || value <= 0) {
      throw new Error("Weight must be positive whole grams");
    }
    return new Weight(value);
  }

  static fromKilograms(value: number): Weight {
    if (!Number.isFinite(value) || value <= 0) {
      throw new Error("Weight in kg must be positive");
    }

    const rawGrams = value * 1_000;
    const rounded = Math.round(rawGrams);

    if (
      !Number.isSafeInteger(rounded) ||
      Math.abs(rawGrams - rounded) > 1e-7
    ) {
      throw new Error("Weight requires sub-gram precision");
    }

    return Weight.fromGrams(rounded);
  }
}

function calculateWeightFeeVnd(weight: Weight): number {
  return Math.ceil(weight.grams / 1_000) * 5_000;
}

const weight = Weight.fromKilograms(1.25);
const feeVnd = calculateWeightFeeVnd(weight); // 10_000
~~~

The two factory names state the contract explicitly. Internally, whole grams prevent unit mix-ups. The small tolerance check only serves this example's conversion approach; **it is not a universal measurement rule for every project**.

If the system must accept 0.1 grams, you cannot force a "whole grams" rule and claim it is a neutral refactoring. Change the representation or canonical unit to match the real contract. TypeScript's `readonly` assists type checking, yet JSON inputs still require runtime validation.

### 4.3. Be Careful with Rounding Rules

For input `1.2504 kg`, multiple policies are possible:

- Reject because it exceeds three decimal places in kilograms.
- Round to the nearest gram if permitted.
- Round up to the next 100 grams or 1 kilogram for tariff calculation.

These choices change outputs. Do not replace `Math.ceil` with `Math.round` when extracting a class. Confirm **who owns the rule, at which step rounding occurs, and which inputs are accepted**.

## 5. Currencies: An Amount Is Not Just a Number

`150000` cannot by itself tell you whether it is Vietnamese dong or US cents. A monetary amount needs at least **value and currency**. Many applications also need to know whether it is a **list price, payable total, refund, tax, or locked price**.

### 5.1. Avoid Uncontrolled Floating-Point Money Calculations

JavaScript uses binary floating-point for `number`. Some decimals cannot be represented exactly:

~~~typescript
0.1 + 0.2 === 0.3; // false
~~~

If exact amounts are required, use **integers in minor units** or a decimal library with an explicit rounding policy. Required precision depends on the currency and product.

Never assume every currency has two decimal places:

| Amount | Interpretation | Illustrative minor unit |
| --- | --- | --- |
| 150,000 VND | 150,000 dong | 150,000 whole units |
| 12.34 USD | 12 dollars 34 cents | 1,234 cents |
| 0.99 USD | 99 cents | 99 cents |

VND typically has **0 decimal places** under ISO 4217 currency codes, whereas USD typically has **2**. Payment gateways may impose specific conventions, so always verify the contract of the system in use.

### 5.2. A `Money` Value Object

~~~typescript
type Currency = "VND" | "USD";

class Money {
  private constructor(
    public readonly currency: Currency,
    public readonly minorUnits: bigint
  ) {}

  static ofMinor(currency: Currency, minorUnits: bigint): Money {
    return new Money(currency, minorUnits);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
    return Money.ofMinor(
      this.currency,
      this.minorUnits + other.minorUnits
    );
  }
}

const subtotal = Money.ofMinor("VND", 150_000n);
const shipping = Money.ofMinor("VND", 25_000n);
const total = subtotal.add(shipping);
// 175_000 VND minor units

const usd = Money.ofMinor("USD", 1_234n);
subtotal.add(usd); // Throws due to currency mismatch.
~~~

The `bigint` type avoids floating-point error in integer addition, yet **does not work automatically with JSON**: `JSON.stringify` cannot directly serialize `bigint` in the usual way. Convert to a string or agreed schema at the API boundary.

The object above allows negative values because some domains require refunds or adjustments. If **product selling price** must be non-negative, that is an invariant of selling prices, not necessarily a universal invariant of all `Money`.

### 5.3. USD/VND Conversion Is Not Addition

Never add two `Money` values in different currencies and treat them as equivalent. Conversion requires:

- A directed currency pair: e.g., USD → VND.
- An exchange rate source and effective timestamp.
- Rounding rules and where the rate is locked in.
- Handling for refunds, accounting entries, and reconciliation.

Foreign exchange operations can live in an `ExchangeRateService` or dedicated policy. Do not put an exchange-rate lookup inside `Money.add`, because that makes a seemingly pure addition depend on network, time, and external state.

### 5.4. Currency Formatting Is Only Presentation

~~~typescript
const label = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
}).format(150_000);
~~~

`Intl.NumberFormat` helps format by locale. It does not convert currencies, define exchange-rate sources, or decide when business rounding happens. **UI locale is not the same as settlement currency.**

## 6. Timezones: What Does a Date-Time String Express?

You cannot reason about time without separating these concepts:

| Concept | Example | Question answered |
| --- | --- | --- |
| **Instant** | `2025-12-31T17:15:00Z` | At what absolute point in time did the event occur? |
| **Local date/time** | `2026-01-01 00:15` | What does the wall clock at a location show? |
| **Date-only** | `2026-01-01` | Which business calendar date is it? |
| **IANA timezone** | `Asia/Ho_Chi_Minh` | What are the region's offset rules over time? |
| **UTC offset** | `+07:00` | At a specific instant, how far is it from UTC? |
| **Duration** | 24 hours, 90 minutes | How long is an absolute span of time? |

An offset is not a full timezone. `+07:00` carries no historical or future rules for regions with DST. When appointments rely on local wall clocks, include an **IANA timezone** or an equivalent explicit contract.

### 6.1. Same Instant, Different Calendar Dates

~~~text
Vietnam time: 2026-01-01 00:15 +07:00
Same instant: 2025-12-31 17:15 Z
~~~

~~~typescript
const instant = new Date("2026-01-01T00:15:00+07:00");

console.log(instant.toISOString());
// "2025-12-31T17:15:00.000Z"
~~~

If a report defines "January 1 revenue in Vietnam time," taking the UTC date from `toISOString()` files this transaction under **2025-12-31**, the wrong period. Yet if a technical logging system **intentionally** uses UTC dates, that may be the intended behavior. Read business requirements before changing it.

### 6.2. Local Date/Time Alone Cannot Identify an Instant

The string:

~~~text
2026-01-01T09:00:00
~~~

contains no offset or timezone. It could mean 09:00 in Hanoi, Paris, or the server's timezone. In JavaScript, parsing a date-time string **without an offset** typically uses the runtime environment's local timezone. This can yield different results between developer machines and servers.

If a user books delivery for "09:00 at the recipient's location," store **date, local time, applicable timezone**, and the policy for resolving the instant. If an event **has already occurred**, store the normalized instant and render it in the viewer's timezone.

### 6.3. Displaying an Instant in a Specific Timezone

~~~typescript
const occurredAt = new Date("2025-12-31T17:15:00Z");

const localLabel = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "medium",
  timeStyle: "short",
}).format(occurredAt);
~~~

`Intl.DateTimeFormat` renders an instant according to locale and timezone. It **does not solve** constructing an instant from a future local time when a DST gap or overlap occurs.

### 6.4. DST: Non-Existent Hours and Repeated Hours

Many regions observe Daylight Saving Time (DST):

- When clocks **spring forward**, certain local wall-clock times are skipped.
- When clocks **fall back**, a one-hour interval occurs twice, representing two different instants.

Example for `Europe/Paris` in 2026:

| Local time | Meaning | Decision needed |
| --- | --- | --- |
| `2026-03-29 02:30` | Does not exist during spring-forward | Reject, ask user to re-select, or adjust? |
| `2026-10-25 02:30` | Could be either of two instants | Pick the first occurrence, the second, or require confirmation? |

Never silently shift `02:30` to `03:30` or pick one occurrence without a business rule. That choice directly affects delivery arrival times or job execution times.

### 6.5. A Calendar Day Is Not Always 24 Hours Long

- "Expires after **24 hours**" is usually a duration calculation on an instant.
- "Runs at **09:00 tomorrow local time**" is a calendar and timezone calculation.
- "Fetch all transactions for **January 1 Vietnam time**" requires local start-of-day and end-of-day boundaries converted to instants for querying.

In DST regions, midnight to the next midnight can span **23 or 25 hours**. Never replace every "add one day" operation with "add 86,400,000 milliseconds."

## 7. Choosing the Time Model Matching the Business Domain

### Events That Have Occurred

A completed payment should record an instant with an explicit offset, for example:

~~~json
{
  "paymentId": "pay-123",
  "capturedAt": "2025-12-31T17:15:00Z"
}
~~~

Users in different regions view different wall-clock times, yet `capturedAt` still points to a single instant.

### Appointments Based on Local Wall Clocks

A sample request:

~~~json
{
  "localDate": "2026-10-25",
  "localTime": "02:30",
  "timeZone": "Europe/Paris",
  "overlapChoice": "later"
}
~~~

`overlapChoice` is an **illustrative field** representing the choice for repeated hours, not a mandatory field for every API. Systems must explicitly define how to handle **non-existent** hours, **repeated** hours, and schedule edits.

Once local time is resolved to an instant, you may also store the instant for executing jobs. For recurring schedules like "09:00 daily" or appointments that must preserve local wall-clock time even if timezone rules change, clarify whether the **source of truth** is the local schedule or the locked instant.

### Business Dates Are Not Necessarily Timestamps

Birthdays, accounting periods, and coupon expiration dates valid through end-of-day in a country are typically **date-only** or dates tied to a timezone. Never store "December 31" by defaulting to `2026-12-31T00:00:00Z` and assuming the meaning is complete.

### Use Timezone-Aware Tools Instead of Adding Offsets Manually

When turning local date/time into an instant:

1. Validate date/time formatting and the IANA zone.
2. Use a timezone-data-backed library or API to detect gaps/overlaps.
3. Apply business policy to choose or reject.
4. Persist the resolved instant alongside whatever data is needed to keep the time promise.
5. Test regions with DST; do not test only with `Asia/Ho_Chi_Minh`.

You can use modern time APIs such as Temporal or your project's chosen timezone library after verifying runtime support. Never write your own DST table by manually adding/subtracting an hour.

## 8. A Semantically Clear Model from Boundary to Domain

Primitives still legitimately appear in JSON, CSV, and databases. What matters is **converting raw data into internal contracts**.

~~~typescript
type DeliverySchedule = Readonly<{
  localDate: string; // Format validated.
  localTime: string;
  timeZone: string;  // IANA zone ID validated.
}>;

type CheckoutDomainInput = Readonly<{
  parcelWeight: Weight;
  payableAmount: Money;
  schedule: DeliverySchedule;
}>;
~~~

`DeliverySchedule` above is only a **named structure**, not a value object capable of validating DST times on its own. Validity conditions must be enforced at the boundary or via an appropriate factory/domain service. Using `type` alone does not ensure all JSON inputs are valid.

A flow can be structured as follows:

~~~mermaid
flowchart TB
  P["Partner API<br/>kg / USD / local time"] --> A["Partner Adapter"]
  A --> W["Weight (grams)"]
  A --> M["Money (currency + minor units)"]
  A --> T["Local date/time + IANA zone"]
  W --> F["Shipping Policy"]
  M --> X["FX / Pricing Policy"]
  T --> S["Scheduling Policy"]
  F --> Q["Order Quote"]
  X --> Q
  S --> B["Delivery Booking"]
~~~

This is a hypothetical diagram. If a partner merely renames field `weight_kg`, edits should concentrate in the adapter and contract tests instead of repeating across services. If the partner genuinely changes billing policy or time definitions, the domain contract itself may need updates; no adapter can eliminate a genuine business change.

## 9. Diagnosing from a Real Change Request

Suppose a ticket arrives:

> "Add a carrier that returns weight in kilograms, quotes insurance fees in USD, and provides delivery slots in the recipient's local time. Checkout computes tariffs in grams/VND; the support screen displays the delivery schedule to customers."

Create a diagnostic sheet:

| Item | Evidence / Question |
| --- | --- |
| Flow | Quote → order confirmation → shipment creation → support |
| Data source | New carrier contract |
| Weight details | Is `weight_kg` decimal kilograms, and to what precision? |
| Money details | Is USD in major or minor units, and who determines exchange rates? |
| Time details | Which timezone binds local time, and how is DST handled? |
| Risk | Wrong tariffs, wrong insurance fee, wrong delivery time |
| Smell signs | Scattered conversions, adding mismatched currencies, zone-less date parsing |
| Verification evidence | Schemas, sample logs, callers, boundary tests, bugs, and edit history |
| Candidate refactorings | Normalizing adapter, Weight/Money, scheduling policy |
| Behavior to preserve | Locked prices, historical data, contracts with existing consumers |

Distinguish **what was observed** from **what still needs asking**. Seeing `kg * 1000` does not by itself prove a code smell: a conversion placed once in an adapter, backed by tests and a clear contract, is reasonable design.

## 10. Refactoring or Behavior Change?

True refactoring **preserves observable behavior** within known contracts. With semantic data, adding validation or changing units can easily alter behavior.

| Change | Can behavior be preserved? | Boundary to watch |
| --- | --- | --- |
| `weightGrams: number` → `Weight` | Yes, if unit and values stay identical | A new factory rejecting legacy inputs changes behavior |
| `amountMinorUnits` + `currency` → `Money` | Yes, if arithmetic and rounding stay identical | Blocking VND + USD may change legacy outputs |
| ISO string with `Z` → instant type | Yes, if preserving the same instant | Parsing in server timezone can shift the instant |
| Changing API from kilograms to grams | Usually a contract change | Legacy clients send values in the old unit |
| Adding a DST policy | A business decision | May shift instants or reject legacy schedules |
| Changing round/truncate in money | Usually changes results | Needs explicit acceptance criteria and separate tests |

If the old system previously allowed invalid inputs, blocking them may be a **necessary bug fix**; still report it as a behavior change and test within the right scope.

## 11. Impact on Related Code Smells

| Code smell | Relation to units/currencies/timezones | Investigation direction |
| --- | --- | --- |
| **Long Method** | One function performs all conversions, fee calculation, billing, and scheduling | Are there independent decisions that should be separated? |
| **Large Class** | `OrderService` knows kg, USD, timezones, HTTP, and database | Do responsibilities have independent reasons to change? |
| **Duplicate Code** | Multiple places write the same gram/kg or rounding rules | Do those places share the same semantics? |
| **Feature Envy** | A service reaches deep into `order.customer.address.timeZone` to infer delivery schedules | Who owns the timezone and scheduling decision? |
| **Shotgun Surgery** | A carrier unit change forces many classes to edit the same conversion | Can it be centralized at the adapter or domain boundary? |

Conclusions to avoid:

- Splitting a Long Method into smaller functions while keeping ambiguous `number`s may not reduce unit bugs.
- Creating an `EverythingContext` holding all state can worsen coupling and Large Class.
- Writing a generic `convert(value, factor)` for grams, USD, and hours can mix rules with unrelated semantics.
- A symbol rename touching many files **does not by itself prove** Shotgun Surgery. What matters is duplicated business rules requiring repeated edits.

## 12. Safe Refactoring Workflow

### Step 1 — Pin Down Data Meaning

Identify source, unit, currency, timezone, effective timing, precision, rounding, nullability, and historical data state. Do not guess semantics from old variable names.

### Step 2 — Trace Callers and Conversions

Find where data enters, is added/compared/formatted/persisted, and exits. Search for `* 1000`, `* 100`, `Date.parse`, or timezone string comparisons. Search hits are only a reading list.

### Step 3 — Choose the Smallest Type Addressing the Risk

For units, use branded types or `Weight`. For money, use `Money` when multiple calculations must protect currency/precision. For time, separate instants from local date/time and add policy where needed. An adapter with clearly named conversion functions may suffice for small flows.

### Step 4 — Change at Boundaries, Protect External Contracts

Keep old API contracts if consumers cannot migrate yet. Normalize data in adapters/controllers, migrate internal services to semantic types, and emit the schema consumers expect. Public schema changes need versioning or a separate transition phase.

### Step 5 — Write Tests Before Changing Behavior

Test:

- Kg → grams and rounding boundaries.
- Same-currency and cross-currency money operations.
- VND/USD formatting without altering business logic.
- Same instant across offset-bearing ISO strings.
- Non-existent or repeated slots during DST.
- Historical records with legacy units, timezones, or schemas.

### Step 6 — Review Diffs and Measure Results

Verify that conversion sites decreased, callers understand contracts better, tests catch unit mix-ups, and no unnecessary abstractions crept in. The goal is reducing **semantic confusion and change blast radius**, not maximizing class count.

## 13. Test Examples for `Weight`, `Money`, and Time

### 13.1. Measurement Units

~~~typescript
describe("Weight", () => {
  it("converts 1.25 kg to 1250 g", () => {
    expect(Weight.fromKilograms(1.25).grams).toBe(1_250);
  });

  it("rejects negative mass", () => {
    expect(() => Weight.fromGrams(-5)).toThrow();
  });

  it("rejects sub-gram input under whole-gram policy", () => {
    expect(() => Weight.fromKilograms(1.0005)).toThrow();
  });

  it("keeps the shipping fee meaning", () => {
    const weight = Weight.fromKilograms(1.25);
    expect(calculateWeightFeeVnd(weight)).toBe(10_000);
  });
});
~~~

These tests reflect only the **example's whole-gram policy**. If a real product supports 0.1 grams, update the model and tests to match that spec.

### 13.2. Currencies

~~~typescript
describe("Money", () => {
  it("adds minor units within the same currency", () => {
    const result = Money.ofMinor("VND", 150_000n)
      .add(Money.ofMinor("VND", 25_000n));

    expect(result.currency).toBe("VND");
    expect(result.minorUnits).toBe(175_000n);
  });

  it("rejects different currencies", () => {
    expect(() =>
      Money.ofMinor("VND", 150_000n)
        .add(Money.ofMinor("USD", 1_234n))
    ).toThrow("Currency mismatch");
  });
});
~~~

Test **parsing decimal USD into cents** separately per system rounding/precision rules. Do not rely on `BigInt(12.34 * 100)` as a general conversion for arbitrary decimals.

### 13.3. Offset-Bearing Instants

~~~typescript
describe("instant", () => {
  it("keeps the same instant across UTC offsets", () => {
    const actual = new Date("2026-01-01T00:15:00+07:00");

    expect(actual.toISOString())
      .toBe("2025-12-31T17:15:00.000Z");
  });
});
~~~

This test protects **already-resolved instants**, not local appointment scheduling. For `Europe/Paris` schedules, add gap/overlap tests using your timezone library and chosen policy; tests can confirm rejecting non-existent times or resolving one of the two occurrences.

## 14. Historical Data, APIs, and Multi-Version Rollouts

Suppose an old database stores:

~~~json
{
  "weight": 1250,
  "amount": 150000,
  "createdAt": "2025-12-31T17:15:00Z"
}
~~~

Before migrating data, verify whether `weight` was grams or kilograms at **write time**, which currency's minor unit `amount` used, and whether `createdAt` was always stored as an offset-explicit instant.

If defining metadata is missing, never blindly add `"currency": "VND"` or `"timeZone": "Asia/Ho_Chi_Minh"` and declare all records accurate. Inspect schemas, record versions, relevant logs/tickets, and establish verifiable migration rules.

A rollout plan may include:

1. Defining internal types and adapters translating from existing contracts.
2. Testing representative datasets, including historical versions.
3. Keeping responses/events on committed contracts during transition.
4. When changing schemas, adding new versions or fields with explicit interpretation.
5. Updating consumers on an agreed schedule.
6. Monitoring logs for parse errors, currency mismatches, timezone failures, and conversions.
7. Removing legacy conversion paths once sufficient safety evidence exists.

**Renaming a field does not convert its unit.** `weightKg` and `weightGrams` differ in both name and value. So do `totalMajorUnits` and `totalMinorUnits`. If a public model changes meaning, that is a contract change.

## 15. Signals and Evidence to Prioritize

| Signal | What it can uncover | Limitation |
| --- | --- | --- |
| Number of scattered unit conversions | Unit knowledge is duplicated | Does not prove every conversion shares the same rule |
| Number of functions taking many `number`s | Risk of swapping arguments | Still must read each function's responsibility |
| Number of `amount` fields without currency | Ambiguous monetary contract | A VND-only module may already follow a clear convention |
| Number of zone-less local time parses | Risk of environment dependence | Must confirm whether it is truly local time |
| Failing tests around rounding or DST | Unprotected edge cases | High coverage does not guarantee right assertions |
| PRs editing the same conversion | Change coupling and maintenance cost | Bundled commits, formatting, and renames add noise |
| Production/reconciliation bugs | Real harm already materialized | Must identify root cause rather than blaming primitives |

A codebase with many `number`s is not necessarily bad. Prioritize by **churn rate, confusion risk, bug impact, and maintenance cost**, not by counting primitives.

## 16. Common Design Mistakes

### 16.1. Renaming Without Normalizing

`weightGrams` is clearer than `weight`, yet callers can still pass kilograms. Where real risk exists, convert at the boundary or use a unit-protecting type.

### 16.2. Multiplying Every Currency by 100

USD typically has two decimal places, whereas VND typically does not. Determine minor units per currency and payment contract; never apply one blanket formula.

### 16.3. Adding Money in Floating-Point and Comparing Strictly

`0.1 + 0.2` does not equal `0.3` in binary floating point. Use an appropriate representation and verified rounding rules.

### 16.4. Treating an Offset as a Timezone

`+07:00` does not capture DST or regional history. Local schedules need proper timezone/rules, especially for future appointments.

### 16.5. Adding 24 Hours to Reach "Same Time Tomorrow"

In DST regions, the same local clock time tomorrow can be 23 or 25 hours away from the current instant. Use calendar math for day-based rules and durations for elapsed time.

### 16.6. Dumping Everything into a Context Object

A `CheckoutContext` holding database, payment gateway, weight, exchange rates, and timezone passed to every function increases coupling. Meaningful objects should wrap one clear concept or request.

### 16.7. Creating Classes for Every Primitive

A loop counter does not need a Value Object. Increasing class count does not equal improving design. Place abstractions where risks and invariants deserve protection.

### 16.8. Changing Validation and Rounding Silently in the Same Refactor

If previously accepted data is now rejected or results shift due to new rounding, that is a behavior change. Document, test, and assess impact explicitly.

## 17. Practice Exercises

### Exercise A — Kg and Grams

A function takes `weightGrams: number`, yet a caller reads `weightKg = 1.25` from a partner API and passes it straight through.

**Question:** Where is the bug, and what is the minimal fix?

**Hint:** The contract lacks a named conversion at the boundary. Confirm the source unit, convert kg → grams via a tested factory/function, and maintain one canonical unit internally.

### Exercise B — Adding VND and USD Revenue

A report computes `vndRevenue + usdRevenue` to display one total. Both are `number`.

**Hint:** Financially invalid. Needs `Money`, exchange-rate rules with effective timestamps, rounding, and an explicit target currency.

### Exercise C — UTC Date vs. Vietnam Date

A customer pays at `2026-01-01T00:15:00+07:00`, yet the report takes the date from `toISOString()` and places the transaction on 2025-12-31.

**Hint:** If reporting by Vietnam calendar date, compute boundaries in `Asia/Ho_Chi_Minh`. If the report intentionally uses UTC, current behavior may be right.

### Exercise D — 02:30 in Paris

A user selects `2026-10-25 02:30 Europe/Paris`.

**Hint:** That local time occurs twice. A date-time string alone is insufficient; timezone and a disambiguation choice—or user confirmation—are required.

### Exercise E — Validation Changing Behavior

A new Value Object rejects `weightKg = 0.0005` because it cannot represent whole grams, whereas the old system charged a fee for that value.

**Hint:** Not a behavior-preserving refactoring. Clarify required domain precision and rounding before changing the contract.

### Exercise F — Carrier Change Forces Edits Across Five Services

Five services each write `raw.weight_kg * 1000` and apply their own rounding.

**Hint:** Primitive Obsession, Duplicate Code, and possible Shotgun Surgery. Trace flows sharing the same semantics, consider an adapter converting to `Weight`, and add boundary and primary-flow tests.

### Exercise G — Daily 09:00 Schedule

A job sets `nextAt = previousAt + 86_400_000` even though users chose "09:00 daily local time" in a DST region.

**Hint:** A 24-hour duration does not always equal one local calendar day. Compute using calendar and timezone rules, then resolve the instant via policy.

## 18. Verification Checklist

- [ ] I clearly identified **quantity, unit, data source, and precision**.
- [ ] I do not mix grams, kilograms, length, duration, or temperature merely because they share a type.
- [ ] I control **currency code, minor units, and rounding rules**.
- [ ] I separate foreign exchange conversion from ordinary money addition.
- [ ] I distinguish **instant, local date/time, date-only, duration, offset, and timezone**.
- [ ] I have a policy for non-existent or repeated local times around DST.
- [ ] I normalize data at boundaries and keep semantics consistent across services.
- [ ] I inspect contracts of APIs, events, databases, and historical data before altering schemas.
- [ ] I separate pure refactoring from validation, rounding, or business changes.
- [ ] I have tests for **boundary values, currency mismatches, timezones, and data mappings**.
- [ ] I gather evidence before concluding Primitive Obsession relates to Duplicate Code or Shotgun Surgery.
- [ ] I do not create complex classes or conversion frameworks when a clearly named function suffices.

## 19. Summary

**Measurement units, currencies, and timezones are part of data meaning, not decorative details.** Values that both have type `number` or `string` can follow completely different rules for addition, comparison, conversion, and storage.

A `Weight` with a canonical unit, a currency-bound `Money`, and a time model separating instants from local calendars clarify contracts and protect essential invariants. Introduce them, however, only after verifying responsibilities, data sources, confusion risks, and blast radius. Verify with tests and real data, and choose the smallest change that addresses the root cause of the code smell rather than replacing primitives mechanically.

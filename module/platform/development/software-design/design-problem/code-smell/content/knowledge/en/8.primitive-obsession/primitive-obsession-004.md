# Detecting Numbers and Strings with Implicit Meaning (Magic Numbers / Magic Strings)

> **Chapter:** Primitive Obsession  
> **Focus:** Recognize when a number or string in source code is quietly standing in for a business rule, status, unit, or domain concept. Verify meaning and change scope before deciding to name constants, create domain types, introduce value objects, or extract policies.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize **magic numbers** and **magic strings** by missing semantics at the usage site, not merely by how many times a literal appears.
2. Distinguish **business**, **protocol/integration**, **algorithmic**, and **data-structure** literals; explain why not every inline literal needs to become a constant.
3. Identify risks of implicit-meaning values: unit mix-ups, inconsistent conditions, typos, invalid values, and missed edits across multiple places.
4. Use context, tests, change history, and caller review to decide between **Replace Magic Number with Symbolic Constant**, **Replace Type Code**, **Introduce Value Object**, **Extract Method**, and appropriate policy/configuration structures.
5. Refactor step by step while preserving existing behavior, protecting boundary conditions, and avoiding turning a simple value into an unnecessarily complex class hierarchy.

## 1. Literals in Code: Plain Data or Hidden Rule?

Consider three TypeScript snippets:

~~~typescript
const retryCount = 3;
const pageIndex = 0;

if (order.totalVnd >= 500_000) {
  enableFreeShipping();
}

if (order.status === "PAID") {
  issueReceipt();
}
~~~

The literals **3**, **0**, **500_000**, and **"PAID"** are all written inline, yet they do not carry the same risk:

- **0** as the first index of an array can be self-evident in context.
- **3** is a retry limit, though it is unclear whether it comes from system behavior, an operational SLA, or a temporary choice; inspect its usage sites.
- **500_000** may be a policy threshold for free shipping, carrying a specific unit and reason to change. Without an explanatory name, readers must guess.
- **"PAID"** may be an order lifecycle status or an API protocol value. Written free-form in many places, typos or contract changes can cause branches to drift.

A **magic number** is a numeric literal whose important meaning is not expressed clearly enough at its usage site. A **magic string** is a string literal playing a similar role, often representing a status, kind, configuration key, business code, or event.

The word **magic** does not mean the number or string itself is "bad"; it describes the situation where **readers need implicit knowledge to understand why that value is right**. Two developers may look at **30** and one reads *30 days* while the other assumes *30 minutes*. That is a design and maintainability issue.

### 1.1. Primitive Obsession Is Broader Than Magic Literals

**Primitive Obsession** is the tendency to use primitive types like **string**, **number**, and **boolean** to represent concepts that have their own rules or invariants, without a structure protecting those semantics.

For example, both currency codes and monetary amounts can be strings/numbers:

~~~typescript
function transfer(amount: number, currency: string) {
  // Is amount in dong, cents, or decimal units?
  // Does currency accept "VND", "USD", or any string?
}
~~~

Replacing **"VND"** with a constant reduces typos, yet it does not stop someone from passing USD into a function expecting VND, or using amounts in two different units. When the problem is **invariants and relationships between values**, a domain type or **value object** may fit better.

Therefore, distinguish carefully:

| Situation | Symptom | Question to examine |
| --- | --- | --- |
| Inline number/string lacking a clarifying name. | Magic number / magic string. | We do not know *why* that value is used. |
| A business value repeated in multiple independent places. | Duplicate Code or Shotgun Surgery may accompany it. | A single rule change risks missed updates. |
| Multiple interchangeable strings/numbers with different meanings. | Primitive Obsession. | Type contracts are too weak to prevent invalid values. |
| Function has many conditions comparing against status codes. | May accompany Long Method. | Missing state model; branches are hard to follow. |
| One class reads many codes from another object to decide policy itself. | May accompany Feature Envy. | Where does ownership of the business decision live? |

These labels only help frame questions. A single literal alone does not prove the related code smells.

## 2. Common Categories of Magic Numbers to Look For

### 2.1. Business Thresholds

~~~typescript
if (cart.subtotalVnd >= 500_000) {
  // Free standard domestic shipping.
}

if (student.progressPercent >= 80) {
  // Eligible for completion.
}
~~~

**500_000** and **80** are hard to understand without knowing what thresholds they represent, which market or course they apply to, which quantity is measured, and whether equality counts.

Name them by meaning:

~~~typescript
const FREE_STANDARD_SHIPPING_THRESHOLD_VND = 500_000;
const MIN_REQUIRED_PROGRESS_PERCENT = 80;

const isEligibleForFreeShipping =
  cart.subtotalVnd >= FREE_STANDARD_SHIPPING_THRESHOLD_VND;

const hasEnoughProgress =
  student.progressPercent >= MIN_REQUIRED_PROGRESS_PERCENT;
~~~

A named constant states **purpose and unit**, yet does not by itself guarantee the policy is right. Confirm where the threshold is defined, when it applies, and any exceptions.

### 2.2. Hidden Units of Measurement

~~~typescript
setTimeout(sendReminder, 30_000);
const expiration = createdAt + 86_400_000;
~~~

**30_000** is 30 seconds in milliseconds; **86_400_000** is 24 hours in milliseconds. Readers can deduce this by arithmetic, yet units should be exposed explicitly:

~~~typescript
const MILLISECONDS_PER_SECOND = 1_000;
const REMINDER_DELAY_SECONDS = 30;
const reminderDelayMs = REMINDER_DELAY_SECONDS * MILLISECONDS_PER_SECOND;

setTimeout(sendReminder, reminderDelayMs);
~~~

**Caution:** "24 hours" is not always equal to "one local calendar day" across all timezones and daylight saving transitions. If the business rule says **expires at the end of the local day**, adding exactly 86,400,000 ms can be wrong. Naming constants improves readability, yet cannot replace proper modeling of **instants, durations, and timezones**.

### 2.3. Fees, Rates, Limits, and Rounding

~~~typescript
const discount = Math.floor(subtotalVnd * 0.1);
const shipping = isExpress ? 50_000 : 25_000;
~~~

**0.1** could be a 10% VIP discount, tax, or service fee. **50_000** and **25_000** could be shipping fee tiers. Use role-descriptive names such as **VIP_DISCOUNT_RATE**, **DOMESTIC_EXPRESS_FEE_VND**, and **DOMESTIC_STANDARD_FEE_VND**.

Do not rush to share one **TEN_PERCENT = 0.1** constant across every 10% policy. Two rules that currently share a rate yet have **different reasons to change** should not be tied to a single shared source. Name by **domain meaning**, not merely by numeric value.

For currency, representation also matters:

- **500_000 VND** can often be represented as integer dong in illustrative systems.
- **USD** normally has fractional minor units, where conversion, rounding, and precision limits must follow product requirements.
- **JavaScript number** does not guarantee exact representation for very large integers or every decimal fraction. Choose minor units, valid bounds, or an appropriate decimal type before designing critical calculations.

### 2.4. Algorithm Constants, Bit Flags, and Protocol Values

Not every unnamed number is a business rule:

~~~typescript
const first = values[0];
const next = currentIndex + 1;
const maxByte = 255;
~~~

**0** and **1** in basic indexing operations can be completely clear. **255** is the maximum byte value, though inside an image processor or protocol handler, a name like **MAX_UINT8_VALUE** prevents confusion with color codes or other limits.

For officially standardized protocols, prefer **standard library constants/enums** when they accurately express the contract. Do not invent redundant business constants for standard values already provided by your library.

## 3. Common Categories of Magic Strings

### 3.1. Status Codes and Domain Kinds

~~~typescript
if (order.status === "PAID") { /* ... */ }
if (order.status === "PADI") { /* typo, yet TypeScript accepts it if status is string */ }
if (shipment.type === "EXPRESS") { /* ... */ }
~~~

When **status** has only type **string**, the compiler does not know which values are valid. A typo **"PADI"** can cause a branch never to run, surfacing only at runtime with matching data.

A lightweight TypeScript improvement is a **union type**:

~~~typescript
type OrderStatus = "DRAFT" | "PAID" | "CANCELLED";

function canIssueReceipt(status: OrderStatus): boolean {
  return status === "PAID";
}
~~~

This constrains values at **type-checking time**. It does not automatically validate external JSON data: payloads arriving over HTTP or read from a database still need validation at ingestion boundaries if untrusted or legacy values can appear.

### 3.2. Event Names and Integration Keys

~~~typescript
eventBus.publish("OrderPaid", payload);
eventBus.subscribe("OrderPaId", handler); // Casing mismatch.
~~~

Here the string is an **integration contract**. Centralized naming avoids typos:

~~~typescript
const DOMAIN_EVENT = {
  ORDER_PAID: "OrderPaid",
  ORDER_CANCELLED: "OrderCancelled"
} as const;

eventBus.publish(DOMAIN_EVENT.ORDER_PAID, payload);
eventBus.subscribe(DOMAIN_EVENT.ORDER_PAID, handler);
~~~

However, aligning event names is **not enough**: payload shape, versioning, idempotency, emission timing, and error-handling policies are also part of the contract. If two systems release independently, a shared constants file may require version compatibility management; do not couple two systems' codebases just to eliminate duplicated strings.

### 3.3. Country Codes, Currencies, Roles, and Configuration Keys

~~~typescript
if (customer.countryCode === "VN") { /* ... */ }
if (user.role === "ADMIN") { /* ... */ }
const apiKey = environment["PAYMENT_API_KEY"];
~~~

**"VN"** is a country code, **"ADMIN"** is a role, and **"PAYMENT_API_KEY"** is a configuration key name. They belong to **three different kinds of concepts**:

| String | Main risk | Potentially suitable organization |
| --- | --- | --- |
| **"VN"** | Typos, confusing code with display name, forgetting supported-country scope. | Type or constant for country code; separate policies per market if needed. |
| **"ADMIN"** | Case mismatches, missing valid-role list, scattered authorization checks. | Role/permission types and centralized tested authorization logic. |
| **"PAYMENT_API_KEY"** | Configuration key misspelled or missing at deployment. | A typed config loader/function validated at startup. |

A constant named **ADMIN_ROLE** does not replace access-control enforcement. Similarly, **API_KEY** names must not be confused with **secret values**: configuration key names can live in code, while secrets must be supplied and protected via appropriate deployment mechanisms.

### 3.4. Display Strings Are Not Automatically Magic Strings

~~~typescript
return "Order not found";
~~~

This string can be a user-facing message rather than a logic-control code. If localization is needed, move text into a localization mechanism as required. Do not create a dedicated constant for every sentence merely because it is a literal, especially when the string is short and used once.

Conversely, **"Order not found"** should not be used in error comparison conditions: display text can change, whereas **error codes** need a stable contract.

## 4. Distinguishing Obvious Literals from Implicit-Meaning Literals

A good review avoids turning every **0**, **1**, or **""** into a wall of constants:

| Snippet | Likely magic? | Key question |
| --- | --- | --- |
| **items.length === 0** | Usually not. | **0** expresses an empty list clearly. |
| **index + 1** | Usually not. | **1** simply indicates the next step in index incrementation. |
| **score >= 80** | Usually yes. | Is **80** a passing threshold, tier, or per-program setting? |
| **timeoutMs = 30_000** | Depends on context. | The name includes the unit, yet why 30 seconds and is it an operational rule? |
| **Math.round(value * 100) / 100** | Possibly. | **100** stands for two decimal places; is this rounding right for money or only display? |
| **order.status === "PAID"** | Possibly. | Which contract defines **"PAID"**, and where is it controlled? |
| **headers["Content-Type"]** | Usually standard protocol. | Does the framework provide an API or standard constant? |
| **user.email === ""** | Usually not, though validation is worth checking. | Must empty string, whitespace, and null be distinguished? |
| **priority === 3** | Usually yes. | Does **3** mean high priority, alert severity, or sequence number? |
| **slice(0, 10)** | Depends on context. | Is **10** a product limit, formatting char count, or UI parameter? |

**Pragmatic criterion:** if a reader must know a rule **not expressed at the usage site**, that literal is worth examining; if the literal's meaning is already self-evident in a simple operation, adding a name can make code longer and harder to read.

## 5. Running Example: Spotting Magic Numbers and Magic Strings in Shipping Fee Calculation

Suppose an e-commerce platform has an **illustrative policy**:

1. Fees are quoted only for orders in **PAID** status.
2. Domestic shipping (country code **VN**) via **STANDARD** method costs **25,000 VND**.
3. Domestic orders, STANDARD method, with subtotal **500,000 VND or more** get free shipping.
4. Domestic **EXPRESS** shipping costs **50,000 VND**, and is not waived by the threshold above.
5. International shipping has a flat fee of **150,000 VND**, regardless of method in this example.

This is hypothetical data for design analysis, not a real business rate card. In a real product, definitions of subtotal, taxes, discounts, and when fees apply must be confirmed.

### 5.1. Initial Code: Values Both Hide Meaning and Are Maintained Twice

~~~typescript
type ShippingInputBefore = {
  status: string;
  countryCode: string;
  method: string;
  subtotalVnd: number;
};

function shippingFeeBefore(order: ShippingInputBefore): number {
  if (order.status !== "PAID") {
    throw new Error("NOT_PAID");
  }

  if (order.countryCode === "VN") {
    if (order.method === "EXPRESS") return 50_000;
    if (order.subtotalVnd >= 500_000) return 0;
    return 25_000;
  }

  return 150_000;
}

function showFreeShippingBadgeBefore(
  order: ShippingInputBefore
): boolean {
  return order.status === "PAID"
    && order.countryCode === "VN"
    && order.method !== "EXPRESS"
    && order.subtotalVnd >= 500_000;
}
~~~

Checkable observations:

- **500_000** is a policy threshold, expressed twice in fee calculation and badge-display logic.
- **25_000**, **50_000**, and **150_000** are in VND and correspond to three different cases; their meaning cannot be read from the numbers alone.
- **"PAID"**, **"VN"**, and **"EXPRESS"** are codes with domain or protocol meaning, yet **string** accepts typos and invalid values.
- Two places independently answer **"is the fee 0?"**. If a free-shipping exception is added, the badge can diverge from the quoted fee.
- In this version, any **method** other than **"EXPRESS"** is treated as domestic standard. Switching to a type accepting only STANDARD/EXPRESS can change how invalid inputs are handled; that must be noted when refactoring.

**Root-cause hypothesis:** the shipping fee policy lacks a clear single owner. Extracting numbers into constants solves only part of the issue; if the badge continues recomputing conditions, divergence risk remains.

### 5.2. Small Step: Name Statuses, Methods, and Policy Values

~~~typescript
const ORDER_STATUS = {
  DRAFT: "DRAFT",
  PAID: "PAID",
  CANCELLED: "CANCELLED"
} as const;

type OrderStatus =
  typeof ORDER_STATUS[keyof typeof ORDER_STATUS];

const SHIPPING_METHOD = {
  STANDARD: "STANDARD",
  EXPRESS: "EXPRESS"
} as const;

type ShippingMethod =
  typeof SHIPPING_METHOD[keyof typeof SHIPPING_METHOD];

const COUNTRY_CODE_VN = "VN";

const SHIPPING_RULES = {
  FREE_STANDARD_THRESHOLD_VND: 500_000,
  DOMESTIC_STANDARD_FEE_VND: 25_000,
  DOMESTIC_EXPRESS_FEE_VND: 50_000,
  INTERNATIONAL_FLAT_FEE_VND: 150_000
} as const;
~~~

The names state **what each value represents**, and the **VND** suffix avoids unit confusion. The value sets also help TypeScript catch typos in type-checked code.

**Technical note:** **as const** preserves literal types and prevents reassigning object properties in TypeScript. It **does not deeply freeze data at runtime**, nor does it validate JSON from an API. When code takes external input, put validation at the ingestion boundary.

### 5.3. Next Step: Centralize the Fee Decision in One Function

Below is a minimal design for the exact policy described. It uses the constants and types defined above and returns a **decided result**, so display sites do not repeat conditions:

~~~typescript
type ShippingInput = {
  status: OrderStatus;
  countryCode: string;
  method: ShippingMethod;
  subtotalVnd: number;
};

type ShippingQuote = {
  feeVnd: number;
  isFree: boolean;
};

function quoteShipping(order: ShippingInput): ShippingQuote {
  if (order.status !== ORDER_STATUS.PAID) {
    throw new Error("NOT_PAID");
  }

  let feeVnd: number;

  if (order.countryCode !== COUNTRY_CODE_VN) {
    feeVnd = SHIPPING_RULES.INTERNATIONAL_FLAT_FEE_VND;
  } else if (order.method === SHIPPING_METHOD.EXPRESS) {
    feeVnd = SHIPPING_RULES.DOMESTIC_EXPRESS_FEE_VND;
  } else if (
    order.subtotalVnd >= SHIPPING_RULES.FREE_STANDARD_THRESHOLD_VND
  ) {
    feeVnd = 0;
  } else {
    feeVnd = SHIPPING_RULES.DOMESTIC_STANDARD_FEE_VND;
  }

  return { feeVnd, isFree: feeVnd === 0 };
}

function showFreeShippingBadge(order: ShippingInput): boolean {
  if (order.status !== ORDER_STATUS.PAID) return false;
  return quoteShipping(order).isFree;
}
~~~

In this function, **0** does not necessarily need its own constant: in **feeVnd = 0**, it directly expresses "no fee charged." **isFree** is derived from **feeVnd**, avoiding a new policy condition.

Compared to the initial code, this version improves multiple aspects:

| Aspect | Before | After |
| --- | --- | --- |
| **Numbers and units** | **500_000**, **25_000** unnamed. | Policy names and VND suffix clarify meaning. |
| **Status/kind strings** | All properties are **string**. | TypeScript constrains status/method to valid sets in type-checked code. |
| **Decision source** | Fee calculator and badge both check threshold. | **quoteShipping** decides the fee; badge uses the result. |
| **Changing threshold** | Easy to miss one of several comparisons. | Edit threshold in policy, test one rule set. |
| **Tests** | Must test duplicated formula. | Test policy branches and integration with consumers. |

### 5.4. Two Limitations to State Explicitly

**First: normalizing input is a separate job.** In the original code, any method other than EXPRESS fell back to STANDARD fees. After introducing **ShippingMethod**, the intent is to allow only two values. If a JSON source contains **"FAST"**, do not quietly cast with **as ShippingMethod** and pretend input is valid. Define the contract: reject unsupported values, or preserve legacy behavior intentionally during migration. This can be a **behavior change**, which must never be hidden inside a refactoring.

**Second: rules may have effective timestamps.** If an order already locked in a 25,000 VND fee, changing the constant to 30,000 VND later does not mean historical invoices should be recalculated. Real systems may need to store the **approved ShippingQuote**, a policy version ID, or an effective timestamp. Do not always recompute from current constants when re-rendering old invoices.

## 6. Testing to Protect Meaning and Boundary Conditions

Nice constant names are not enough to prove a refactor is right. Start from confirmed existing behavior. For the illustrative policy, critical cases include:

| Case | Key input | Expected result |
| --- | --- | --- |
| Domestic standard below threshold | VN, STANDARD, **499,999 VND**, PAID. | Fee **25,000 VND**, not free. |
| Domestic standard at threshold | VN, STANDARD, **500,000 VND**, PAID. | Fee **0 VND**, free. |
| Domestic standard above threshold | VN, STANDARD, **500,001 VND**, PAID. | Fee **0 VND**, free. |
| Domestic express above threshold | VN, EXPRESS, **700,000 VND**, PAID. | Fee **50,000 VND**, not free. |
| International above threshold | US, STANDARD, **700,000 VND**, PAID. | Fee **150,000 VND**, not free. |
| Unpaid order | VN, STANDARD, **700,000 VND**, DRAFT. | **quoteShipping** rejects; badge returns false. |

Jest or Vitest test example. The snippet assumes **ShippingInput**, **ORDER_STATUS**, **SHIPPING_METHOD**, and **quoteShipping** from section 5 are in scope:

~~~typescript
const paidDomesticStandard = (
  subtotalVnd: number
): ShippingInput => ({
  status: ORDER_STATUS.PAID,
  countryCode: COUNTRY_CODE_VN,
  method: SHIPPING_METHOD.STANDARD,
  subtotalVnd
});

describe("shipping policy", () => {
  it.each([
    [499_999, 25_000, false],
    [500_000, 0, true],
    [500_001, 0, true]
  ])("subtotal %i -> fee %i", (subtotal, fee, isFree) => {
    expect(quoteShipping(paidDomesticStandard(subtotal))).toEqual({
      feeVnd: fee,
      isFree
    });
  });

  it("does not waive express shipping at the threshold", () => {
    expect(quoteShipping({
      ...paidDomesticStandard(700_000),
      method: SHIPPING_METHOD.EXPRESS
    }).feeVnd).toBe(50_000);
  });

  it("uses international flat fee", () => {
    expect(quoteShipping({
      ...paidDomesticStandard(700_000),
      countryCode: "US"
    }).feeVnd).toBe(150_000);
  });

  it("rejects an unpaid order and hides its badge", () => {
    const draft: ShippingInput = {
      ...paidDomesticStandard(700_000),
      status: ORDER_STATUS.DRAFT
    };

    expect(() => quoteShipping(draft)).toThrow("NOT_PAID");
    expect(showFreeShippingBadge(draft)).toBe(false);
  });
});
~~~

**Test scope:** These cases prove specific examples, not all inputs. Before real deployment, also test negative subtotals, values beyond numeric representation limits, invalid JSON, unsupported countries, overlapping promotions, and fee lock-in timing if covered by the contract.

### 6.1. Before/After Tests to Separate Refactoring from Rule Changes

For inputs valid in both versions, write a **characterization test** comparing results:

~~~typescript
const input = paidDomesticStandard(500_000);

const before = shippingFeeBefore({
  status: input.status,
  countryCode: input.countryCode,
  method: input.method,
  subtotalVnd: input.subtotalVnd
});

const after = quoteShipping(input).feeVnd;
expect(after).toBe(before);
~~~

If previously accepted invalid values will now be rejected, record that as a **separate** contract change with tests and explicit business sign-off. Do not treat every change from **string** to **union type** as a harmless runtime refactor.

## 7. Choosing the Right Level of Abstraction: From Named Constants to Value Objects

A team can overdo things when spotting magic literals: instead of naming one threshold, they create classes with factories, registries, and inheritance. Choose a protection level **proportionate to the problem at hand**.

| Verified problem | Usually sufficient minimal solution | When to consider a higher level? |
| --- | --- | --- |
| A fixed number is unclear in one calculation. | **Named constant** or explanatory variable. | When the number belongs to a context-varying policy or needs a separate config source. |
| The same numeric rule is computed in multiple places. | Centralize a named **policy function** with clear input and output. | When multiple business variants genuinely change independently. |
| A string field holds a fixed set of statuses. | **String union**, enum, or **as const** object per project style. | When state-transition rules and distinct behavior exist, consider a state machine/domain object. |
| A value has invariants (e.g., percentage in 0–100). | Validated constructor function or **value object**. | When many domain operations must preserve invariants and units. |
| A group of values always travels together with one meaning. | **Parameter object** or record with clear field names. | When they have dedicated behavior, invariants, or lifecycle, create a value object. |
| Thresholds vary by market, date, or contract. | **Typed, validated configuration policy with clear authority**. | When effective versions and multiple policies exist, consider a rule/version management model. |

### 7.1. When a Constant Is Enough

~~~typescript
const MAX_LOGIN_ATTEMPTS = 5;

function shouldLockAccount(failedAttempts: number): boolean {
  return failedAttempts >= MAX_LOGIN_ATTEMPTS;
}
~~~

This is clear if the current system has one confirmed global login limit. You do not need an **AttemptLimitFactory** or **SecurityRuleRegistry** just for "flexibility." If the limit actually varies by account tier or anti-fraud policy, however, a single fixed constant will not express the requirement.

### 7.2. When a Value Object Helps Preserve Invariants

Suppose a discount rate passes through many functions. A raw **number** permits -0.5 or 7.5 if unchecked:

~~~typescript
type DiscountRate = Readonly<{ fraction: number }>;

function createDiscountRate(fraction: number): DiscountRate {
  if (!Number.isFinite(fraction) || fraction < 0 || fraction > 1) {
    throw new Error("Discount rate must be between 0 and 1");
  }
  return Object.freeze({ fraction });
}

function calculateDiscountVnd(
  subtotalVnd: number,
  rate: DiscountRate
): number {
  return Math.floor(subtotalVnd * rate.fraction);
}

const vipRate = createDiscountRate(0.1);
const discountVnd = calculateDiscountVnd(500_000, vipRate);
~~~

Here, the object guarantees the rate stays within **[0, 1]** upon creation and cannot be mutated via **fraction** afterward. **Object.freeze** applies shallowly; since the object holds only a number, it suffices for this structure.

However, **DiscountRate** does not guarantee subtotal is a valid VND amount; negative inputs, overflows, non-integers, or mixed currencies still need handling per contract. Only create a **Money** value object when it protects real units, precision, operations, and invariants—not out of a rule that "every number must be wrapped."

### 7.3. When Multiple Units Are Involved: The Bug Is Not a Single Magic Number

~~~typescript
function estimateArrival(duration: number, startedAtMs: number): number {
  return startedAtMs + duration;
}
~~~

Is **duration** in seconds or milliseconds? Improve it with naming:

~~~typescript
function estimateArrival(
  durationSeconds: number,
  startedAtMs: number
): number {
  const MILLISECONDS_PER_SECOND = 1_000;
  return startedAtMs + durationSeconds * MILLISECONDS_PER_SECOND;
}
~~~

If the system exchanges multiple units across many modules, consider **Duration**, **Instant**, or explicit unit types to prevent accidental mixing. Pick the solution based on usage scope: renaming plus one conversion may suffice for a small function; a dedicated time library may be needed when dealing with timezones and calendars.

## 8. Code Constant, Configuration, or Business Data?

An important question after naming a value is: **Who has the authority to change it, and when does it take effect?**

| Nature of value | Example | Usually suitable location |
| --- | --- | --- |
| Stable rule applied uniformly in the current release. | Default retry count for a simple task. | Named constant in the responsible module. |
| Policy varying by market, product, or campaign. | Free-shipping threshold per country. | Policy module with typed, validated parameters/configuration. |
| Operational value differing per deployment environment. | Connection timeout, endpoint name, worker count. | Environment config with type and bounds checking. |
| External contract. | API status code, country code, or event name. | Contract-aligned types/constants and mapping adapter at boundary. |
| Value persisted per transaction or point in time. | Applied tax rate, locked exchange rate, approved shipping fee. | Transaction record or appropriate policy snapshot, not only reading current constants. |
| User-entered data. | Product quantity, address, customer name. | Validated data; never turn into constants. |

**Not every magic number belongs in a config file.** A config file with hundreds of unvalidated keys may merely **move ambiguity out of the code**. Allowing runtime edits also carries costs: managing the source of truth, change authorization, audit history, versioned tests, and rollback policies.

When a value must be configurable, specify **unit**, **type**, **valid range**, **missing-value default**, **owning source**, and **effective timing**. Do not merely turn **500_000** into a **shipping.threshold** key and consider the job done.

## 9. Process for Detecting and Diagnosing Magic Literals

### Step 1 — Find Candidates Through Observation

During code reviews or codebase searches, watch for:

- Inline numbers in **if**, **switch**, fee formulas, limits, timeouts, and boundary comparisons.
- Inline strings representing status, role, payment type, event, routing, or config keys.
- The same number/string appearing across modules with different responsibilities.
- Values hard to explain if neighboring comments are removed.
- Calculations mixing **seconds/milliseconds**, **dong/cents**, or **percentages/fractions**.

These are only **candidates**. Searching for **500000** misses **500_000**, computed values, or differently worded semantic duplicates. Duplicate-literal tools help locate occurrences, yet cannot confirm business meaning on their own.

### Step 2 — Ask What the Literal Actually Represents

For each value, record:

| Question | Example for **500_000** |
| --- | --- |
| **Meaning** | Free standard domestic shipping threshold. |
| **Unit** | VND, integer dong. |
| **Scope** | Domestic orders only, STANDARD method. |
| **Timing** | Applied when creating/locking a quote, per confirmed contract. |
| **Decision authority** | Product team's shipping policy. |
| **Boundary** | Is exactly 500,000 already free or not? |
| **Reason to change** | Shipping promotion rule, not UI change. |

If you cannot answer, ask domain owners or check tests, documentation, and change history. Guessing constant names can nail **wrong meaning** into the code.

### Step 3 — Trace Usages and Separate Semantic Duplication from Coincidental Text

For instance, both **tax rate** and **VIP discount** may equal **0.1**. They do not share a reason to change. Conversely, the free-shipping threshold might appear as **subtotal >= 500_000**, **subtotal > 499_999**, or **subtotal / 1_000 >= 500**. Differently written expressions can represent **one decision** and must be checked to prevent drift.

Distinguishing **syntactic duplication** from **knowledge duplication** is central to DRY and reveals where a shared policy is needed.

### Step 4 — Formulate Root-Cause Hypotheses and Counter-Evidence

| Hypothesis | Supporting evidence | Counter-evidence or alternative explanation |
| --- | --- | --- |
| One policy was copied. | Multiple places change the same threshold for one request; past bugs from missed edits. | Thresholds only coincide numerically, with separate owners and effective dates. |
| Magic string causes status bugs. | Bugs from wrong casing or unsupported values. | String is an isolated display label, not used in decisions. |
| A number fails to express unit. | Bugs from adding seconds to ms or mixing VND with other units. | Parameter names and APIs already state units clearly with no mix-up paths. |
| Value object is needed. | Multiple invariants, domain operations, and wrong-type-value bugs exist. | Just a simple constant with no behavior or invariants worth abstracting. |
| Config needed instead of constant. | Values differ by market, contract version, environment, or time. | Single fixed rule with no need for runtime flexibility. |

### Step 5 — Check Tests and Boundary Conditions

For threshold **500_000**, test at least **499_999**, **500_000**, **500_001**, plus shipping-method exceptions. For status strings, test every valid code, missing values, unsupported values, and runtime behavior at API boundaries.

Do not just swap a literal for a constant and skip tests: **condition order**, **`>=` vs `>`**, **money rounding**, **lock-in timing**, and **default values** can affect behavior.

### Step 6 — Choose the Smallest Solution Addressing the Root Cause

~~~mermaid
flowchart TD
  A["Spot unclear literal"] --> B["Verify meaning, unit, owner"]
  B --> C{"Only missing a clear name?"}
  C -- "Yes" --> D["Name constant or variable"]
  C -- "No" --> E{"Duplicating a decision?"}
  E -- "Yes" --> F["Centralize policy and result"]
  E -- "No" --> G{"Invariants or value kind to protect?"}
  G -- "Yes" --> H["Domain type / value object / validation"]
  G -- "No" --> I["Keep literal if already clear, or improve context"]
  D --> J["Test boundaries and review callers"]
  F --> J
  H --> J
  I --> J
~~~

In the diagram, the **"only missing a clear name"** branch assumes you have already checked that no deeper policy duplication or invariant issue exists. When a value must be configured over time, add policy-management and versioning branches per real requirements.

### Step 7 — Measure Maintenance Cost Again

After refactoring, simulate a request to "change the domestic standard free-shipping threshold." If every fee-display site consumes the same quote result, the change has become more localized. If updating the constant still leaves three places with custom conditions, decision-scattering remains.

Do not measure success solely by **number of literals replaced**. Evaluate ease of locating the policy, edit scope, missed-update risk, tests, and new dependencies.

## 10. Common Wrong Refactorings and Why They Fail

### 10.1. Merging Identical Numbers into One Shared Constant

~~~typescript
const TEN_PERCENT = 0.1;

const vipDiscount = subtotalVnd * TEN_PERCENT;
const serviceFee = bookingPriceVnd * TEN_PERCENT;
~~~

If promotion rates and service fees have **independent lifecycles**, changing one rule accidentally alters the other. Better names are **VIP_DISCOUNT_RATE** and **SERVICE_FEE_RATE** in their respective policies, even while both happen to equal **0.1**.

### 10.2. Creating an Enum for Every String That Appears Once

A display string **"Saved"** does not automatically need an enum or class. Adding abstractions without real responsibility makes code harder to trace. For UI messages, prefer localization when multi-language support, reuse, or content-team management is needed.

### 10.3. Using a Named Constant While Letting Multiple Places Decide Independently

~~~typescript
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

// Controller
const free = subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

// Email
const showFreeBadge =
  countryCode === "VN" && subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
~~~

The constant is shared, yet **policy scope** is inconsistent: the controller forgot the domestic condition, and both ignored express shipping. Centralize the **business answer** via a quote function or persisted result instead of sharing only one number.

### 10.4. Moving Every Value into Config to Avoid Magic Numbers

If every calculation can be edited through a config file without validation, a bad setting can break multiple behaviors; tests also struggle to know which rule version runs. Make configurable only **values that genuinely vary by environment or context**, and guard them with types, bounds, audits, and tests.

### 10.5. Using TypeScript Types to Assume Runtime Inputs Are Safe

~~~typescript
type Tier = "BASIC" | "GOLD";

const tier = payload.tier as Tier;
~~~

The **as Tier** cast does not inspect **payload.tier**. If the payload carries **"GLOD"**, runtime still holds an invalid value. For external data, use an actual parser/validator or verified mapping.

### 10.6. "Removing" a Magic Number with Unclear Arithmetic

~~~typescript
const threshold = 5 * 100_000;
~~~

This expression still fails to explain **why the threshold is 500,000 VND**. Splitting into a multiplication does not automatically clarify code. Name by policy and, when constrained, document the decision source.

## 11. Magic Literals in Multi-Team Systems

A magic string in a small function causes local readability issues. Across multiple services, it becomes an **inter-system contract** issue:

~~~text
Order Service -- "OrderPaid" --> Message Broker --> Billing Service
                                              --> Notification Service
~~~

If each team writes event names independently, changing **"OrderPaid"** to **"order.paid.v2"** can desynchronize producers and consumers. Using schemas, versioning, or shared contract libraries **when a clear coordination process exists** reduces risk. Sharing a constants package alone, however, does not solve payload differences, event ordering, or independent deployment.

**Distinguish two kinds of change:**

- **Internal refactoring:** replacing a literal with a constant or clearer name without changing strings on the wire.
- **External contract change:** modifying event names, status codes, or JSON field names. This is a behavior/integration change that may require migration, backward compatibility, and cross-team coordination.

The same applies to country codes, shipping methods, error codes, and role labels: **literal strings can be part of stored data and protocols**, not just source-code text.

## 12. Using Metrics and Evidence to Prioritize

| Evidence source | How to use | Limitation |
| --- | --- | --- |
| **Static analysis** flagging magic numbers/strings. | Find candidates lacking semantics for review. | Produces false positives on array indices, math, standard literals; misses differently worded policy duplicates. |
| **Searching literals in code.** | Inspect value usage scope, method names, and callers. | Appearing multiple times does not prove identical meaning. |
| **Git/PR history.** | Find rule edits requiring many files or missed updates. | A multi-file commit is not necessarily Shotgun Surgery. |
| **Bug reports/incidents.** | Spot unit mix-ups, status typos, mismatched results, and threshold bugs. | One bug does not represent the entire design. |
| **Tests and coverage.** | Verify boundary conditions, wrong-type inputs, contracts, and consistency. | High coverage does not guarantee assertions are right or sufficient. |
| **Domain docs and policy owners.** | Confirm names, units, scope, and effective timing. | Docs can be stale; cross-check against running code. |
| **Churn/co-change.** | Prioritize high-churn, error-prone areas; inspect reasons for each change. | Frequency metrics do not say whether a literal is wrong or needs abstraction. |

Give higher priority to values with **high business impact**, frequent changes, past bugs, or multiple copies. Literals inside stable, clear, well-tested algorithms may not need immediate refactoring.

## 13. Practical Diagnostic Scenarios

### Scenario A — One Fee Constant Used for Two Decisions

**Observation:** The app uses **25_000** in two places: domestic shipping fee and return processing fee. A reviewer suggests sharing **DEFAULT_FEE_VND = 25_000**.

**Diagnosis:** Same value does not mean same policy. If shipping operations and returns teams can adjust fees independently, merging creates wrong coupling. Use two names aligned with the two responsibilities or two policies; identical numeric values can coexist without violating semantic DRY.

### Scenario B — String "CANCELLED" Appears in Seven Modules

**Observation:** Controllers, report exports, and batch jobs all compare **"CANCELLED"**. A few places use **"CANCELED"**.

**Diagnosis:** Confirm the canonical value in stored data and APIs. Status types and boundary validation prevent typos. If modules also **independently decide when cancellation is allowed**, review policy ownership. Reports merely filtering by status, however, may remain valid while sharing one contract.

### Scenario C — 86,400,000 ms Looks Like "One Day"

**Observation:** The API allows cancellation 24 hours in advance, while the email says "cancel before one local calendar day." The two interpretations differ across daylight saving transitions or daily cutoff times.

**Diagnosis:** Before naming **ONE_DAY_MS**, confirm whether the requirement is **24 elapsed hours** or **one calendar day**. If calendar day, handle timezones and local dates rather than merely turning the literal into a constant.

### Scenario D — Ten Statuses with Many `if` Branches

**Observation:** A Long Method compares strings against ten status codes. The team proposes creating an enum while keeping the long **if** chain.

**Diagnosis:** An enum/union controls valid codes yet does not clarify **state transitions** by itself. If risk stems from complex transition rules, consider a tested transition table or state machine. Refactoring must target the confirmed root cause.

### Scenario E — An Inline HTTP Error Code

**Observation:** An HTTP adapter checks **response.status === 404**.

**Diagnosis:** **404** is a standard protocol code immediately understood by experienced developers. Using a library standard constant if available helps readability and prevents mistakes, yet do not build an `Error404NumberValueObject` class just to remove a literal. More important is mapping HTTP errors to domain errors as the adapter's proper responsibility.

## 14. Self-Check Exercises

### Exercise 1 — Magic Number or Obvious Value?

Given expressions **list.length === 0**, **quantity + 1**, **score >= 70**, **setTimeout(fn, 15_000)**.

**Question:** Which numbers should be investigated first and why?

**Hint:** **70** may be a passing threshold and **15_000** is a duration in ms; confirm their meaning and rule source. **0** in an emptiness check and **1** in incrementing quantity are usually already clear, unless special rules surround them.

### Exercise 2 — Two Policies Sharing the Same Rate

Consumption tax and VIP discount currently share a **10%** rate. A developer creates **RATE_10_PERCENT** for both.

**Question:** What happens when only the VIP rate changes?

**Hint:** Editing the shared constant alters tax too, violating responsibility boundaries. Name and own per policy—such as **VAT_RATE** and **VIP_DISCOUNT_RATE** or domain-confirmed names—even when they currently share a value.

### Exercise 3 — Is a TypeScript Union Enough?

An API receives **status: string** from JSON. The team changes the interface to **status: "PAID" | "DRAFT"** and casts **payload.status as Status**.

**Question:** What remains unprotected?

**Hint:** Runtime can still receive arbitrary strings. Add a boundary parser/validator or external data mapping, specify handling for invalid or unsupported values, and test accordingly.

### Exercise 4 — Threshold Changed, Yet the Badge Is Wrong

The free-shipping threshold changes from **500,000** to **600,000 VND**. The fee function uses **FREE_SHIPPING_THRESHOLD_VND**; the badge still has its own condition showing free shipping for express orders.

**Question:** Did sharing the constant solve the problem?

**Hint:** No. The badge still **decides** free shipping via separate logic. Establish one policy source or pass a finalized quote result to the badge. Test domestic/international, STANDARD/EXPRESS, and boundary thresholds together.

### Exercise 5 — Config or Constant in Code?

A retry limit of **3** for a background job is stable. Someone wants to move the limit into a database with a runtime admin UI even though no requirement asks for it.

**Question:** Which direction balances KISS/YAGNI?

**Hint:** A named constant in the module with retry tests can suffice. If operations later need per-environment or per-partner tuning, introduce validated configuration with auditing and clear change handling then. Do not build an admin system from unconfirmed assumptions.

### Exercise 6 — Point-in-Time Valid Values

Last year's invoice locked in a shipping fee of **25,000 VND**. Today the policy in code changes to **30,000 VND**, and the system re-exports the invoice by recalculating from the current constant.

**Question:** Where is the bug, and what needs modeling?

**Hint:** Locked-in amounts belong to **historical transaction data**, not just a global constant. Persist the approved amount (and policy version/effective timestamp if required by the business), separating new price calculation from displaying past transactions.

### Exercise 7 — One Value Switching Units

An API requires expiration **in seconds**, whereas the timeout library takes **milliseconds**. The function passes the raw **30** from the API into **setTimeout**.

**Question:** Are constant names alone enough to prevent the bug?

**Hint:** Express and convert units explicitly—e.g., **timeoutSeconds × MILLISECONDS_PER_SECOND**—and add tests for boundaries and expected duration. If multiple modules work with durations, consider a dedicated type.

## 15. Code Review Note Template

Before proposing a literal refactor, write down:

| Field | Details to verify |
| --- | --- |
| **Literal and location** | Which number/string, where does it appear, in what condition or calculation? |
| **Business/technical meaning** | Does it represent a threshold, status code, unit, config key, or structural value? |
| **Unit and valid domain** | VND or USD, seconds or ms, 0–1 ratio or 0–100 percentage, which valid code list? |
| **Owner and effective timing** | Who authorizes changes, and does it vary by market or version? |
| **Current impact** | Have bugs, duplicated policies, wrong units, multi-site edits, or swapped values occurred? |
| **Alternative hypothesis** | Might the literal be obvious, protocol-standard, or belong to two independent policies? |
| **Evidence** | Tests, requirements, PR history, API contracts, logs/incidents, and domain expert input. |
| **Minimal choice** | Keep literal, name constant, extract policy, add union/enum, value object, or config? |
| **Behavior to preserve** | Comparison operators, boundary conditions, units, rounding, bad-input cases, and historical data. |
| **Success criteria** | One clear source per decision, readable callers, low-risk policy edits, and passing tests. |

## Key Takeaways

- **Magic numbers/magic strings signal missing semantics**, not simply any inline number or string. Distinguish self-evident literals from important thresholds, codes, and contracts.
- **Constant names must express role and unit.** Two identical values should not automatically be shared if they belong to two policies with different reasons to change.
- **Named constants do not replace a unified decision source.** If multiple places apply the same policy independently, consider centralizing logic and passing results.
- **Union types/enums reduce mistakes in type-checked code**, yet external data still requires runtime validation.
- **Value objects, policies, or configuration should be added only when real invariants, variants, or needs exist.** A well-named constant can be the best solution for a simple situation.
- **Refactoring must preserve behavior:** check boundary conditions, units, rounding, invalid states, and point-in-time locked results.

When encountering a cryptic number or string, start with three questions: **"What does this value mean?", "Who is authorized to change it and within what scope?", and "If it changes, what else must change for the same decision?"** Those answers matter far more than replacing every literal with a constant name just to satisfy a static analyzer.

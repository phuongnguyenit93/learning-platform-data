# Extracting a Processing Object When Multiple Fields Coexist for One Task

A **ShippingQuoteService** class serves multiple functions of a delivery system, yet has a group of fields assigned only when **quote()** is called: **currentZone**, **billableWeightGrams**, **baseFeeCents**, **remoteFeeCents**, and **insuranceFeeCents**. Outside a quote calculation, those fields hold no meaning. Other service methods can observe them in default, uninitialized, or leftover states from a previous request.

This is a sign of **Temporary Field**: data placed at object level even though it **only needs to exist during one processing run, one phase, or one conditional scenario**. When multiple related fields coexist to complete **one task**, **Extract Class / Replace Method with Method Object** (also called **Method Object** or **Calculation Object**) can create a short-lived processing object where intermediate variables and calculation steps are managed together.

However, **having temporary fields does not automatically require creating a class**. If there are only a few variables and simple calculations, **local variables in a pure function** are usually better. The issue to solve is **state lifetime and ownership**, not increasing object count. This fits the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module's approach: diagnose smells in context, verify with tests and change data, and select refactorings rather than fixing mechanically.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify fields meaningful only during a single run, not belonging to the object's long-term lifecycle.
2. Distinguish **Temporary Field** from valid optional data, multi-step workflow state, caches, and value objects.
3. Explain risks from **method call order**, **half-initialized state**, **leftover data from prior runs**, and **multiple requests sharing an instance**.
4. Extract a group of fields serving one task into a **processing object scoped to a single call** with clear invariants and output.
5. Compare **Extract Class / Method Object** with **Extract Function**, local variables, pure functions, **Introduce Parameter Object**, and state machine models.
6. Protect behavior with tests covering results, boundary conditions, mid-way failures, and interleaved calls.
7. Evaluate effectiveness by cohesion, data ownership, and change cost; avoid trading Temporary Field for a new **Large Class** or **Data Clumps**.

## 2. What Is a Temporary Field?

A field is a property stored in an object **instance**. It typically lives as long as the object, or at least remains accessible across multiple calls to the object. Meanwhile, a local variable lives within a function's execution scope. **Temporary Field** is suspect when a variable **needed only for a short-lived calculation** is stored in the state of a longer-lived object.

Example:

~~~ts
class DeliveryFeeService {
  private currentWeightGrams = 0;
  private currentFeeCents = 0;

  calculate(weightGrams: number): number {
    this.currentWeightGrams = weightGrams;
    this.currentFeeCents =
      2_000 + Math.ceil(this.currentWeightGrams / 1_000) * 500;
    return this.currentFeeCents;
  }
}
~~~

In this simple example, **currentWeightGrams** and **currentFeeCents** are needed solely to compute and return the result of **calculate()**. Storing them on the instance yields no clear responsibility. For such a calculation, refactoring directly to local variables suffices:

~~~ts
function calculateDeliveryFeeCents(weightGrams: number): number {
  const startedKilograms = Math.ceil(weightGrams / 1_000);
  return 2_000 + startedKilograms * 500;
}
~~~

Both examples are intentionally simple to highlight **state storage scope**; they do not yet validate input data, numeric bounds, or currency policies. In production code, place those checks at the appropriate boundaries.

### 2.1. Detection Signals

| Signal | Question to Ask |
| --- | --- |
| Field assigned/read only inside one method | Why isn't it a local variable? |
| Several fields always assigned together right before calling a series of helpers | Is a dedicated **processing object** missing? |
| Fields initialized to **null**, **undefined**, **0**, or empty string though most methods ignore them | Is invalid/unready state being stored on the instance? |
| One method works properly only after another method was called | Is there unexpressed **temporal coupling** in the API? |
| After execution, code must reset several fields | Why does the previous run's result remain on the service? |
| Two requests sharing the service can write to the same fields | Is there a risk of **cross-request data mixing**? |
| Multiple helpers only read intermediate fields of one calculation | Are they steps of one task that belong close together? |

Do not simply hunt for **null fields** and label them a smell. A **trackingNumber?** field on Order can be valid when unshipped; it belongs to the **business lifecycle** rather than necessarily being a Temporary Field.

### 2.2. A Lifecycle Test

Ask: **"If I created a new instance for every execution of this task, which fields could move to that instance without the old class losing any long-term data?"** If a group of fields appears only during calculation, has no independent identity, needs no retention after returning the result, and is always overwritten on the next run, they may be temporary task state.

This test does not automatically prove you must Extract Class. It simply reveals that **the fields' lifetime is shorter than the current object's lifetime**.

## 3. Why Multiple Temporary Fields Hurt Maintainability

### 3.1. Object Has Too Many Meaningless States

Suppose a service holds seven fields serving three different calculations. While processing task A, fields for B and C remain on the instance, holding defaults or values from prior runs. Maintainers struggle to tell **which combinations are valid**.

Some fields are declared with **!** (TypeScript's definite assignment assertion) to silence compiler initialization errors, yet this syntax **does not guarantee at runtime that the field was assigned**. Using **!**, **as**, or broad nullability to mask unclear lifecycles increases risk.

### 3.2. Call Order Becomes an Implicit Contract

~~~ts
class QuoteSteps {
  private subtotalCents?: number;
  private discountCents?: number;

  setSubtotal(value: number): void {
    this.subtotalCents = value;
  }

  computeDiscount(): void {
    // Assumes setSubtotal() has already been called.
    this.discountCents = (this.subtotalCents ?? 0) * 0.1;
  }

  getTotal(): number {
    return (this.subtotalCents ?? 0) -
      (this.discountCents ?? 0);
  }
}
~~~

A caller can invoke **getTotal()** before **setSubtotal()** and receive **0**, even though no quote was calculated. Using **?? 0** hides missing data rather than enforcing invariants. An interface letting callers jump arbitrarily across stages creates **temporal coupling**.

### 3.3. A Failed Run Can Leave Leftover Traces

If a function sets **currentZone**, computes **baseFee**, and then loading insurance configuration fails, the object retains partial results. On the next call, if any branch skips initializing one field, it can accidentally use stale data. Resetting in **finally** is only a partial mitigation in some designs; it **does not fix concurrent requests accessing state before reset**, and makes logic depend further on cleanup.

### 3.4. Higher Risk When Services Are Reused

In web applications, services can be managed as **singletons**, request-scoped, or via another framework lifecycle. If they hold per-request working fields while the instance is shared, async requests can interleave and **overwrite each other's state**. Keep the distinction clear: temporary data in **local variables** across two calls stays isolated per call, whereas **this.currentX** fields belong to the same instance.

## 4. When Should a Field Group Become a Processing Object?

A group is a good candidate to extract when:

1. **They serve one specific task together**, such as calculating a shipping quote, building a tax allocation table, or planning a data migration.
2. **They share a short lifetime**: created when the task starts, used across internal steps, discarded once output is produced.
3. There are several **related intermediate values** and the calculation breaks into business-named steps.
4. Those steps need a **shared validated input set**, without exposing fields to other parts of the system.
5. Keeping them on a long-lived service lets unrelated methods see or depend on temporary state.
6. Extraction actually **clarifies** logic rather than adding a class merely wrapping a few simple assignments.

The processing object here may be called a **Calculation Object**, **Method Object**, controlled **Context Object**, or a task-named class. It is **not necessarily** a Domain Entity with an ID, nor a DTO for data exchange.

### 4.1. Comparing Three Ways to Place Data

| Placement | Suitable When | Risk If Misused |
| --- | --- | --- |
| **Local variables in a pure function** | Few intermediate values, clear steps, no separate state management needed | Function may become a Long Method if branches grow hard to read |
| **Short-lived processing object** | Several related intermediates, named calculation steps, single-run lifetime | Can become a Data Bag or bloated class without real behavior |
| **Fields on a long-lived service** | State is genuinely a durable characteristic of the service with clear sync contract | Temporary Field, leftover state between turns, order coupling, concurrency bugs |

**There is no rule like "extract class at four fields".** Counts only help flag where to investigate; **meaning and lifetime** determine the boundary.

## 5. Running Scenario: Delivery Quoting

A delivery system needs to compute a quote from:

- **actualWeightGrams**: actual physical weight of the parcel.
- **volumetricWeightGrams**: dimensional weight, already computed per policy by a related system.
- **zone**: delivery zone, in this lesson only **inner_city** and **remote**.
- **declaredValueCents**: declared value for insurance calculation, in cents.
- **RateCard**: tariff containing version, base fee, fee per started kilogram, remote surcharge, and insurance rate.

Example rules: **billable weight is the greater of actual and volumetric weight**; base fee equals **2,000 cents + 500 cents per started kilogram**; remote zone adds **1,500 cents**; insurance equals **1% of declared value, rounded up to the nearest cent**. Total quote equals the sum of those components.

These are **assumptions for the lesson**, not a real carrier's tariff. The example omits VAT, COD fees, discounts, refunds, or currency conversion. Values and expressions are kept within JavaScript safe integer bounds.

### 5.1. Data and Tariff Used in the Example

~~~ts
type DeliveryZone = "inner_city" | "remote";

type QuoteRequest = Readonly<{
  actualWeightGrams: number;
  volumetricWeightGrams: number;
  zone: DeliveryZone;
  declaredValueCents: number;
}>;

type RateCard = Readonly<{
  version: string;
  baseFeeCents: number;
  perStartedKgCents: number;
  remoteSurchargeCents: number;
  insuranceRateBasisPoints: number;
}>;

type ShippingQuote = Readonly<{
  billableWeightGrams: number;
  baseFeeCents: number;
  remoteFeeCents: number;
  insuranceFeeCents: number;
  totalCents: number;
  rateVersion: string;
}>;

const rateV1: RateCard = Object.freeze({
  version: "v1",
  baseFeeCents: 2_000,
  perStartedKgCents: 500,
  remoteSurchargeCents: 1_500,
  insuranceRateBasisPoints: 100 // 100/10,000 = 1%.
});

interface RateProvider {
  load(): Promise<RateCard>;
}

class StaticRateProvider implements RateProvider {
  async load(): Promise<RateCard> {
    return rateV1;
  }
}
~~~

**RateProvider** is a boundary that may be necessary if tariffs are genuinely loaded from configuration or an external service. If tariffs are always static constants inside an internal function, an interface is unnecessary; we use it here to illustrate a **realistic await point**.

### 5.2. Two Requests That Must Yield Independent Results

| Request | Billable Weight | Base Fee | Remote | Insurance | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: remote, 1,800 g, volumetric 1,600 g, declared 80,000 cents | 1,800 g | 3,000 | 1,500 | 800 | **5,300 cents** |
| B: inner_city, 900 g, volumetric 1,100 g, no insurance | 1,100 g | 3,000 | 0 | 0 | **3,000 cents** |

The two requests share no working state. The service can be invoked concurrently with A and B, and A's result **must not depend** on when B was called.

## 6. Counterexample: Keeping Working State on a Shared Service

The following version intentionally stores intermediate values on the instance:

~~~ts
class MutableShippingQuoteService {
  private currentZone: DeliveryZone = "inner_city";
  private billableWeightGrams = 0;
  private declaredValueCents = 0;
  private baseFeeCents = 0;
  private remoteFeeCents = 0;
  private insuranceFeeCents = 0;

  constructor(private readonly rates: RateProvider) {}

  async quote(request: QuoteRequest): Promise<ShippingQuote> {
    this.currentZone = request.zone;
    this.billableWeightGrams = Math.max(
      request.actualWeightGrams,
      request.volumetricWeightGrams
    );
    this.declaredValueCents = request.declaredValueCents;

    const rate = await this.rates.load();
    this.baseFeeCents = rate.baseFeeCents +
      Math.ceil(this.billableWeightGrams / 1_000) *
        rate.perStartedKgCents;
    this.remoteFeeCents = this.currentZone === "remote"
      ? rate.remoteSurchargeCents
      : 0;
    this.insuranceFeeCents = Math.ceil(
      this.declaredValueCents *
        rate.insuranceRateBasisPoints / 10_000
    );

    return {
      billableWeightGrams: this.billableWeightGrams,
      baseFeeCents: this.baseFeeCents,
      remoteFeeCents: this.remoteFeeCents,
      insuranceFeeCents: this.insuranceFeeCents,
      totalCents: this.baseFeeCents +
        this.remoteFeeCents + this.insuranceFeeCents,
      rateVersion: rate.version
    };
  }
}
~~~

This is an example of an **unsafe design**. Beyond lacking boundary validation, the issue is that **seven fields serving a single quote** sit on the service and can be overwritten by other calls. Loading the rate card uses **await**, giving a second call the opportunity to update those fields.

### 6.1. Interleaving Order Causing Data Mixing

~~~mermaid
sequenceDiagram
    participant A as Quote A (remote)
    participant S as Same service
    participant B as Quote B (inner_city)
    A->>S: Set zone=remote, weight=1800, insured=80000
    A->>S: await rates.load()
    B->>S: Set zone=inner_city, weight=1100, insured=0
    B->>S: await rates.load()
    S-->>A: A resumes but reads B's fields
    S-->>B: B resumes with B's fields
~~~

Within a single Node.js event loop, A's code before **await** completes and B runs; both continuations can resume after B has written state. **Two parallel execution threads are not needed** to trigger a logical race condition.

### 6.2. Characterization Test for the Bug

~~~ts
import assert from "node:assert/strict";

const bad = new MutableShippingQuoteService(
  new StaticRateProvider()
);

const requestA: QuoteRequest = {
  zone: "remote",
  actualWeightGrams: 1_800,
  volumetricWeightGrams: 1_600,
  declaredValueCents: 80_000
};

const requestB: QuoteRequest = {
  zone: "inner_city",
  actualWeightGrams: 900,
  volumetricWeightGrams: 1_100,
  declaredValueCents: 0
};

const [badA, badB] = await Promise.all([
  bad.quote(requestA),
  bad.quote(requestB)
]);

assert.equal(badA.totalCents, 3_000); // Wrong: A should be 5,300.
assert.equal(badB.totalCents, 3_000); // Correct for B alone.
~~~

This test **intentionally demonstrates buggy behavior**, not a product acceptance criterion. Because **StaticRateProvider.load()** returns a Promise, each **quote()** call suspends at **await**; since both calls start back-to-back before continuations run, A ends up reading fields overwritten by B. Once fixed, the true expectation is **A = 5,300** and **B = 3,000**, independent of order.

**Here Temporary Field is also a concurrency risk.** Yet even a strictly sequential service can break if one branch skips overwriting a field, or a failed run leaves stale data behind. Therefore, good organization should match the **single-calculation lifetime**, rather than merely slapping a mutex onto this example.

## 7. Defining New Boundaries: Quoting Job, Not Service State

We can partition responsibilities as follows:

| Component | Responsibility | Lifetime |
| --- | --- | --- |
| **ShippingQuoteService** | Receive request, load rate card, invoke calculator, return result | Reusable across requests |
| **RateProvider** | Supply rate card per contract, version, and loading mechanism | Infrastructure-dependent; holds no per-quote working state |
| **ShippingQuoteCalculation** | Group **intermediate values of a single calculation** and fee steps | Single calculation only |
| **QuoteRequest** | Carry externally parsed input with input semantics | Per request |
| **ShippingQuote** | Output value of one calculation, for display or workflow confirmation | Per result |

~~~mermaid
flowchart TD
    A["Request A"] --> S["ShippingQuoteService"]
    B["Request B"] --> S
    S --> P["RateProvider"]
    S --> CA["ShippingQuoteCalculation A"]
    S --> CB["ShippingQuoteCalculation B"]
    CA --> RA["ShippingQuote A"]
    CB --> RB["ShippingQuote B"]
~~~

The diagram shows **A and B have separate calculation objects**. The rate card loads through one contract, yet calculation state for the two requests does not live on the shared service. **Calculation Object does not need singleton registration or DI container lifetime**; it is typically instantiated inside the call to keep intermediate values close to their behavior.

## 8. Extracting a Calculation Object with an Explicit Contract

When there are multiple calculation steps and related intermediates, a short-lived processing class can be used. Before calculating, validate inputs and rate cards using **bounds tailored to each value type**. Do not apply one generic numeric limit across base fees, per-kilogram fees, and insurance rates: they have different units and value domains.

### 8.1. Validating Input and Rate Card

First, the example's rate-card checks:

~~~ts
function assertRateCard(rate: RateCard): void {
  if (typeof rate.version !== "string" || !rate.version.trim()) {
    throw new Error("INVALID_RATE_VERSION");
  }
  if (
    !Number.isSafeInteger(rate.baseFeeCents) ||
    rate.baseFeeCents < 0 ||
    rate.baseFeeCents > 1_000_000 ||
    !Number.isSafeInteger(rate.perStartedKgCents) ||
    rate.perStartedKgCents < 0 ||
    rate.perStartedKgCents > 1_000 ||
    !Number.isSafeInteger(rate.remoteSurchargeCents) ||
    rate.remoteSurchargeCents < 0 ||
    rate.remoteSurchargeCents > 1_000_000 ||
    !Number.isSafeInteger(rate.insuranceRateBasisPoints) ||
    rate.insuranceRateBasisPoints < 0 ||
    rate.insuranceRateBasisPoints > 1_000
  ) {
    throw new Error("INVALID_RATE_CARD");
  }
}
~~~

Next, validate a quote request. Positive integer bounds apply specifically to weights, whereas declared value allows **0**:

~~~ts
function assertQuoteRequest(request: QuoteRequest): void {
  if (request.zone !== "inner_city" && request.zone !== "remote") {
    throw new Error("INVALID_ZONE");
  }
  for (const weight of [
    request.actualWeightGrams,
    request.volumetricWeightGrams
  ]) {
    if (
      !Number.isSafeInteger(weight) ||
      weight <= 0 ||
      weight > 1_000_000
    ) {
      throw new Error("INVALID_WEIGHT");
    }
  }
  if (
    !Number.isSafeInteger(request.declaredValueCents) ||
    request.declaredValueCents < 0 ||
    request.declaredValueCents > 100_000_000
  ) {
    throw new Error("INVALID_DECLARED_VALUE");
  }
}
~~~

The bounds are illustrative so multiplication products stay within **Number.MAX_SAFE_INTEGER**. Real projects require business-driven constraints and currency units; for larger amounts, use appropriate money/integer types. Never cast a JSON payload to **QuoteRequest** with **as** and assume data is validated: runtime parsing remains a boundary responsibility.

### 8.2. Processing Object Living Only for One Calculation

~~~ts
class ShippingQuoteCalculation {
  private readonly billableWeightGrams: number;
  private readonly baseFeeCents: number;
  private readonly remoteFeeCents: number;
  private readonly insuranceFeeCents: number;

  private constructor(
    request: QuoteRequest,
    private readonly rate: RateCard
  ) {
    this.billableWeightGrams = Math.max(
      request.actualWeightGrams,
      request.volumetricWeightGrams
    );
    this.baseFeeCents =
      rate.baseFeeCents +
      Math.ceil(this.billableWeightGrams / 1_000) *
        rate.perStartedKgCents;
    this.remoteFeeCents = request.zone === "remote"
      ? rate.remoteSurchargeCents
      : 0;
    this.insuranceFeeCents = Math.ceil(
      request.declaredValueCents *
        rate.insuranceRateBasisPoints / 10_000
    );
  }

  static calculate(
    request: QuoteRequest,
    rate: RateCard
  ): ShippingQuote {
    assertQuoteRequest(request);
    assertRateCard(rate);
    const calculation = new ShippingQuoteCalculation(request, rate);
    return calculation.buildResult();
  }

  private buildResult(): ShippingQuote {
    const totalCents = this.baseFeeCents +
      this.remoteFeeCents + this.insuranceFeeCents;

    return Object.freeze({
      billableWeightGrams: this.billableWeightGrams,
      baseFeeCents: this.baseFeeCents,
      remoteFeeCents: this.remoteFeeCents,
      insuranceFeeCents: this.insuranceFeeCents,
      totalCents,
      rateVersion: this.rate.version
    });
  }
}

class ShippingQuoteService {
  constructor(private readonly rates: RateProvider) {}

  async quote(request: QuoteRequest): Promise<ShippingQuote> {
    const rate = await this.rates.load();
    return ShippingQuoteCalculation.calculate(request, rate);
  }
}
~~~

**ShippingQuoteCalculation** computes four related intermediate values, uses them to build **one result**, and does not retain the instance once the function returns. The service remains reusable while **owning no per-quote fields**.

In this design:

- **State lifetime is narrowed:** one Calculation Object is instantiated per calculation.
- **Inputs and rates are validated** before producing any intermediate values.
- Derived fields are assigned in the constructor and never change; no setters exist for callers.
- **RateCard.version** appears in the result, tracing which tariff produced the quote.
- **ShippingQuote** is a snapshot of primitives shallow-frozen at runtime; consumers cannot alter a finished calculation.
- **ShippingQuoteService** still coordinates I/O; the calculator has no database or HTTP dependencies.

### 8.3. Why Private Constructor and Static calculate?

Callers cannot instantiate a half-baked Calculation Object and call **buildResult()** before all intermediates are determined. The **calculate()** entry point validates the contract and returns only a complete result. These checks represent the example's **structural and arithmetic invariants**, not shipping authorization or quote-locking business rules.

In real systems, sub-calculations can carry distinct names like **calculateBillableWeight**, **calculateRemoteSurcharge**, and **calculateInsuranceFee**. Extract such methods only when their names clarify rules without forcing readers to hop endlessly across one-line helpers.

### 8.4. Do Not Confuse Calculation Object with Entity

A **ShippingQuoteCalculation** does not need a **calculationId**, repository, **created/finished** status, or lifetime beyond the calculation. It is an **internal tool for one execution**, not a business-approved quote record.

If the business workflow needs to persist a **Quote** with an ID, expiration, approvals, and history, that is a separate **Entity**. The Calculation Object merely produces an **output value** for a business flow to decide whether to persist or lock in.

## 9. Testing the Refactored Version: Independent and Immutable Results

Using **rateV1**, **requestA**, and **requestB** from earlier sections, tests verify correct behavior:

~~~ts
const service = new ShippingQuoteService(
  new StaticRateProvider()
);

const [quoteA, quoteB] = await Promise.all([
  service.quote(requestA),
  service.quote(requestB)
]);

assert.deepEqual(quoteA, {
  billableWeightGrams: 1_800,
  baseFeeCents: 3_000,
  remoteFeeCents: 1_500,
  insuranceFeeCents: 800,
  totalCents: 5_300,
  rateVersion: "v1"
});
assert.deepEqual(quoteB, {
  billableWeightGrams: 1_100,
  baseFeeCents: 3_000,
  remoteFeeCents: 0,
  insuranceFeeCents: 0,
  totalCents: 3_000,
  rateVersion: "v1"
});
~~~

The test shares a single **ShippingQuoteService** instance, yet each call constructs its own Calculation Object. No service-wide lock is needed to stop two quotes from misreading working fields, because those fields no longer live on the service.

### 9.1. Validation and Boundary Condition Tests

~~~ts
assert.throws(
  () => ShippingQuoteCalculation.calculate({
    ...requestA,
    actualWeightGrams: -1
  }, rateV1),
  /INVALID_WEIGHT/
);

assert.throws(
  () => ShippingQuoteCalculation.calculate({
    ...requestA,
    declaredValueCents: Number.NaN
  }, rateV1),
  /INVALID_DECLARED_VALUE/
);

assert.throws(
  () => ShippingQuoteCalculation.calculate(requestA, {
    ...rateV1,
    insuranceRateBasisPoints: -100
  }),
  /INVALID_RATE_CARD/
);

const exactKilogram = ShippingQuoteCalculation.calculate({
  zone: "inner_city",
  actualWeightGrams: 1_000,
  volumetricWeightGrams: 1_000,
  declaredValueCents: 0
}, rateV1);
assert.equal(exactKilogram.baseFeeCents, 2_500);
~~~

At exactly **1,000 g**, the weight charge covers one started kilogram; at **1,001 g**, it covers two. Tests should cover both sides of thresholds, insurance values not divisible by 100, invalid boundary data types, and malformed rate cards.

### 9.2. Sequential and Interleaved Call Tests

Try calling **A → B → A** on the same service: the second A result must match the first A result if tariffs and inputs have not changed. For concurrent requests, test **A and B interleaved before/after the await point**, rather than a single **Promise.all** that might pass by luck.

When rate versions load from a dynamic source, results can differ across **valid versions**. In that case, tests should pin the rate or verify **each result is consistent with its own rateVersion**, instead of demanding all requests use the same version at all costs.

### 9.3. These Tests Do Not Prove System-Wide Concurrency Safety

A short-lived Calculation Object eliminates **shared mutable state inside the service**, yet RateProvider might still return a mutable cache; tariffs could update mid-flight; a repository saving locked quotes could hit lost updates. Those risks must be verified at their **respective data sources**—they do not vanish automatically from extracting a class.

## 10. When Are Pure Functions and Local Variables Even Better?

In the current example, Calculation Object has only four arithmetic steps. If they stay short with minimal interdependence and no stages worth naming, a **pure function** can be clearer:

~~~ts
function calculateShippingQuote(
  request: QuoteRequest,
  rate: RateCard
): ShippingQuote {
  assertQuoteRequest(request);
  assertRateCard(rate);

  const weight = Math.max(
    request.actualWeightGrams,
    request.volumetricWeightGrams
  );
  const base = rate.baseFeeCents +
    Math.ceil(weight / 1_000) * rate.perStartedKgCents;
  const remote = request.zone === "remote"
    ? rate.remoteSurchargeCents
    : 0;
  const insurance = Math.ceil(
    request.declaredValueCents *
      rate.insuranceRateBasisPoints / 10_000
  );

  return Object.freeze({
    billableWeightGrams: weight,
    baseFeeCents: base,
    remoteFeeCents: remote,
    insuranceFeeCents: insurance,
    totalCents: base + remote + insurance,
    rateVersion: rate.version
  });
}
~~~

This function **produces the exact same result** and also shares no temporary fields. It has less ceremony and is easy to test. It is a **good choice while the four steps remain simple**. Never claim a Method Object is always superior to a pure function: the choice depends on step count, flow length, reuse, and **team readability**.

### 10.1. Criteria Favoring Pure Functions

- Intermediate values are easy to grasp and used within one expression/short block.
- No group of methods needs shared access to internal calculation state.
- No multi-step lifecycle requires protection.
- Naming local variables already makes logic clear.
- Creating a class would only add constructors, getters, and extra file jumping.

### 10.2. Criteria Favoring Method Objects

- The task has multiple **meaningful phases** and related intermediate values.
- Extracting every step into functions with long parameter lists creates **Data Clumps** and scattered changes.
- A cohesive set of invariants governs **results scoped to one calculation**.
- You want to split a method to shrink a Long Method while **keeping data-flow traceable** under one owner.
- The object carries a fitting domain name, explicit lifetime, and **is never shared across requests**.

**Extract Method Object is an optional technique, not an end in itself.** Whenever a pure function is shorter, safer, and easier to read, use the pure function.

## 11. Caution Against "Packing Fields into a Context"

A seemingly quick refactoring creates a **QuoteContext** with public setters:

~~~ts
type QuoteContext = {
  request?: QuoteRequest;
  rate?: RateCard;
  weight?: number;
  base?: number;
  insurance?: number;
  total?: number;
};

function beginCalculation(context: QuoteContext): void {
  context.weight = Math.max(
    context.request?.actualWeightGrams ?? 0,
    context.request?.volumetricWeightGrams ?? 0
  );
}
~~~

The issue is that the object **can exist in many incomplete states**, methods must guess which fields have been populated, and callers can still mutate the context in arbitrary order. If the context lives in a singleton service, shared-state bugs persist.

**Introduce Parameter Object** only groups cohesive input data; it **does not automatically enforce** invariants or processing lifecycles. A **Calculation Object** provides stronger guarantees when it owns result construction and prevents callers from touching half-finished state.

### 11.1. Is a Mutable Context Ever Reasonable?

Yes—for example, a compiler's **CompilationContext** holding symbol tables and analysis state for **one compilation pass**, with controlled lifetime and write permissions. Yet if a context is shared system-wide or passed across modules as a grab-bag for everything, it invites **Large Class, Feature Envy, and temporal coupling**.

Ask: **Does the context have a clear lifetime, update owner, and verified usage contract?** If not, moving fields from an old class into a new context merely **relocates the smell**.

### 11.2. Avoid Turning Processing Objects into Vague State Machines

A class exposing public **prepare()**, **load()**, **compute()**, and **finish()** methods without forbidding wrong call orders can be just as bad as the original class. If a process truly has multi-stage phases observable externally, consider an **explicit state model**, phased constructors/factories, or a high-level API executing the whole task.

## 12. Distinguishing Temporary Fields from Conditional Business State

Do not delete every field used only in certain phases. An **Order** may have **trackingNumber** only after shipment; a **Job** may have **completedAt** only upon completion; an **Upload** may have **checksum** only after verification. These can be **long-lived object state and business lifecycle milestones**, not intermediate variables of a single calculation.

| Property | Suspect Temporary Field | Valid Conditional Field |
| --- | --- | --- |
| Reason for existence | Serves one method run or algorithm | Reflects a real stage, state, or event of an entity |
| Needs keeping after the run? | Usually no | May need persistence, re-reading, or auditing |
| Is previous run's value useful? | Usually noise or a hazard | May be valid business information |
| Validity rules | Depends on calculation steps within one invocation | Belongs to entity state machine/invariants |
| Handling direction | Local variables, short-lived Calculation Object | Keep field while guarding state transitions via API |

For instance, **trackingNumber** persisted with an order after shipment should not move to a Calculation Object and vanish after the call. Conversely, **temporarySurcharge** used only during one quote should not linger on an Order entity before price lock-in.

### 12.1. Caches and Lazy-Loaded Fields

A **cachedRate** field initialized on first demand and reused to cut I/O can be a **valid cache**, yet requires a contract for **invalidation, TTL, synchronization, and versioning**. If a value is used merely between two steps of a single quote, calling it a cache does not justify keeping it on the instance.

### 12.2. Fields Used Only in Error Handling

A **lastError** field may make sense on a Job tracking error history; however, if a singleton service stores **lastError** for "the current request", users easily collide. Distinguish **long-lived job status information** from **temporary variables of one retry attempt**.

## 13. Do Not Overlook Concurrency and Side Effects

### 13.1. Each Call Has Separate State, Yet Data Sources Can Still Be Shared

Extracting **ShippingQuoteCalculation** isolates calculations in memory. Even so, **RateProvider** might return a shared mutable object, or another pricing engine might alter tariffs mid-flight. TypeScript's **Readonly** protects only at compile time; if tariffs must be snapshots, the provider layer must guarantee consistency/versioning per contract.

If a calculation loads multiple rate sources, define whether they must share one **policy version**. Do not instantiate Calculation Objects and assume snapshots fetched at different times are automatically consistent.

### 13.2. Calculation Objects Do Not Have to Be Strictly Synchronous

A processing object can coordinate async steps if it is **owned by exactly one invocation** and enforces valid step ordering. Still, keeping a multi-stage async object easily invites half-initialized states, so consider:

- **Loading all required inputs before creating the calculation object**, as in the example.
- Exposing only the final result through a validated API.
- Never sharing calculation instances across requests.
- Handling cancellation and exceptions without leaking resources or side effects.
- When writing to databases or external systems, placing **transactions/retries** at the responsible boundary.

### 13.3. Avoid Treating Post-await Cleanup as a Universal Fix

~~~ts
// Insufficiently safe idea if the instance is shared.
async function unsafeWithReset(): Promise<void> {
  try {
    // Write this.currentRequest, await I/O, use temp fields.
  } finally {
    // Reset fields back to null after finishing.
  }
}
~~~

Two calls can interleave **before finally runs**; call A resets fields while B still needs them. Thus **finally** helps release resources owned by the caller, yet cannot substitute for narrowing state down to one invocation.

## 14. Protecting Invariants and Contracts During Refactoring

A pure refactoring must **preserve accepted behavior**: identical requests and rate cards yield identical outputs, valid errors carry equivalent meaning, and no extra side effects appear. Discovering that old code lacks validation does not authorize changing the entire contract in the same PR.

### 14.1. Characterization Tests and New Expected-Behavior Tests

Before moving code, write characterization tests covering:

- Normal rates and boundary values (exactly 1 kg, one gram above 1 kg).
- Remote zone, inner-city zone, and zero insurance.
- Behavior when RateProvider fails.
- Multiple sequential calls A → B → A.
- Multiple concurrent calls A and B on the same instance.
- Invalid inputs from APIs and malformed rate-card data.

**Characterization tests** record what the existing system actually does. If one demonstrates a bug—like A receiving B's price—keep it to explain the root cause, then **convert it to a test asserting correct behavior** when fixing the bug. Do not lock bugs into long-term regression suites as required features.

### 14.2. Error Behavior and Atomicity

Putting calculations and validation in a Calculation Object protects **against returning incomplete results**, yet if payment gateways were already called or quotes persisted beforehand, mid-way failures require separate rollback or compensation mechanisms. Clarify whether an object is an **in-memory calculator** or a **side-effecting workflow** before drawing boundaries.

### 14.3. Money and Unit Rules

The examples use **integer cents** and **grams**, with numeric limits and **basis points** rates. When rounding insurance upward, the example uses **Math.ceil()** per the illustrative contract. Real policies may use different rounding, zone tiers, taxes, or exchange rates; never turn a Temporary Field refactoring into an unapproved pricing-policy change.

## 15. Step-by-Step Guide to Extracting a Processing Object

### Step 1. Scope Down to One Specific Task

Pick **quote()** rather than all of ShippingQuoteService. List which fields are used only during quoting, where they are written/read, and whether callers rely on leftover values afterward.

### Step 2. Determine Lifetime and Owner of Each Field

Classify:

- Validated input (**QuoteRequest**).
- Independent config/tariff (**RateCard**).
- Per-calculation intermediate values (**billableWeightGrams**, **remoteFeeCents**).
- Persistable/lockable output (**ShippingQuote**).

Do not dump all of these into a global mutable context.

### Step 3. Lock Down Rules and Current Tests

Document formulas, units, rounding, error conditions, side-effect order, and behavior when RateProvider fails. Write characterization tests for the old flow and tests reproducing state mixing.

### Step 4. Choose the Smallest Change

If there are only a few variables and one calculation, **convert to local variables / pure function**. If multiple steps coordinate through a group of intermediates, consider **Extract Class / Method Object**. If the group is just a repeated input tuple, **Introduce Parameter Object** may suffice.

### Step 5. Create a Short-Lived Object with a High-Level API

Design **ShippingQuoteCalculation.calculate(request, rate)** to instantiate, validate, compute parts, and return a snapshot. Do not allow callers to build an unready instance and set fields in arbitrary order.

### Step 6. Move Calculation Steps and Remove Old Fields

Migrate calculations belonging to the task into the new object or function. Leave the service orchestrating I/O only. Once callers have migrated and tests pass, delete the service's working fields; do not leave **two sources of state** coexisting indefinitely.

### Step 7. Check Concurrency, Errors, and Stale Data

Call multiple requests on the same service, test exceptions after await, varying RateCard versions, invalid inputs, serialization, and persistence paths. If a database is involved, integration tests for concurrent writes and transactions are necessary; pure object tests are not enough.

### Step 8. Evaluate Overall Impact After the Change

Can a newcomer immediately see **where intermediate values live**, when they are created, and who owns the rules? Did field write sites decrease? Is logic easier to test? Revisit if you had to add many getters/setters or pure pass-through layers.

## 16. When Not to Extract a Method Object

| Context | Why Unnecessary or Needs Caution |
| --- | --- |
| Pure calculation with three local variables | Creating a class usually increases reading effort |
| Field is real lifecycle state of Order/Job | Moving to a short-lived calculation object risks losing persistable data |
| Cache with clear validity and sync contract | Inspect caching properly; do not delete just because field starts empty |
| Multi-phase protocol genuinely needing a state machine | Model allowed states explicitly, do not just extract a class |
| Fields do not share the same reason to change | Grouping them into one class can create a new **Large Class** |
| Context only ferries parameters through layers | Parameter Object may suffice; Method Object lacks real behavior to own |
| A step requires transactions or external calls | Do not pull all infrastructure into a Calculation Object just to "group one job" |

**Extracting a class is not a mandatory outcome.** The goal is state lifetime proportional to the task and understandable responsibilities. Often reducing fields via **Extract Function** with local variables is the best solution.

## 17. Relationships with Other Code Smells

| Code Smell | Relation to Temporary Field | Verification Question |
| --- | --- | --- |
| **Long Method** | Many intermediates appear because a long algorithm was split into hard-to-follow steps | Does a Method Object clarify flow better than local variables and pure functions? |
| **Large Class** | A service holds dozens of fields from unrelated operations | Does each field group belong to one task with its own lifetime? |
| **Duplicate Code** | Multiple places compute surcharges, rounding, or temporary state resets | Are they truly the same policy, or syntactically similar formulas? |
| **Feature Envy** | External helpers read/modify multiple temporary service fields to complete a calculation | Should logic live close to values inside one Calculation Object? |
| **Shotgun Surgery** | Changing one calculation step requires editing service fields, helpers, resets, and callers | Can the source of change be isolated inside one processing object? |

For example, if after Extract Class, **ShippingQuoteService** still retains **currentZone**, **ShippingQuoteCalculation** also holds **zone**, and another helper computes **remoteFee** on its own, responsibilities remain scattered. Refactoring succeeds only when **ownership of intermediate data and pricing policies becomes clear**.

### 17.1. Do Not Turn Temporary Field into Data Class

A class with only public fields and no rules for constructing output can worsen the problem: the old service drops fields, yet callers can mutate them freely. A **Calculation Object** should expose clear transformations and an API prohibiting half-valid outputs. If you only want to bundle inputs, call it a **DTO/Parameter Object** and do not promise behavior protection.

### 17.2. Do Not Let DRY Force Two Different Jobs into One Object

A method computing **delivery fees** and one computing **return fees** might both use weight and zone, yet policies/thresholds can be owned by different teams. Do not build a **UniversalShippingCalculation** with ten modes just because formulas look alike today. Share only rules verified to be unified.

## 18. Measuring Effectiveness and Limits of Metrics

| Evidence | Helps Answer | Limitation |
| --- | --- | --- |
| Fields used in only one method | Are there Temporary Field candidates? | Some fields are caches or valid state |
| Fields needing resets/re-initialization | Is there dependency on cleaning old state? | Resetting can be a legitimate lifecycle step |
| Methods dependent on call order | Does the API have awkward half-initialized states? | A proper state machine may enforce order |
| Writers on the same instance | How high is data-mixing and concurrency risk? | Depends on instance scope and runtime |
| Tests needing the whole service just to test formulas | Is calculation logic tightly coupled to infrastructure? | Integration tests remain necessary for full flows |
| PR history co-editing fields/helpers/resets | Is one task scattered across many places? | PRs may bundle unrelated changes |
| Cross-request wrong-quote bugs | Is there evidence of state leakage? | Must rule out rate versions and policy updates |
| Review time and effort to change one rule | Do new boundaries help pinpoint edit sites? | Influenced by reviewer and requirement complexity |

There is no threshold like "extract class at more than three temporary fields". Use metrics to **pick where to investigate**, then verify using behavior, reasons to change, and readability.

## 19. Case Exercises and Suggested Answers

### Exercise 1. Distinguishing Temporary Fields from Business Data

**Invoice** has **paidAt?: Date** appearing only after payment. **InvoicePrintService** has **currentPageNumber** and **currentPageTotal** assigned only while printing an invoice.

**Hint:** **paidAt** can be valid lifecycle state of an invoice, requiring persistence and guarded transitions. The two **currentPage...** fields are likely temporary state of **one print run**, suited for local variables or a dedicated **InvoicePrintCalculation**. Do not rely solely on whether a field can be empty.

### Exercise 2. Three Fee Steps via Helpers

~~~ts
class FeeService {
  private weight = 0;
  private distance = 0;
  private total = 0;

  prepare(weight: number, distance: number): void {
    this.weight = weight;
    this.distance = distance;
  }

  compute(): void {
    this.total = this.weight * 2 + this.distance * 3;
  }

  result(): number {
    return this.total;
  }
}
~~~

**Question:** Should we Extract Class or just write one function?

**Hint:** For a short formula, a **pure function** taking weight/distance, validating input, and returning the result is usually clearer. Three public methods also introduce temporal coupling: callers can call **result()** before **compute()**. Consider a Method Object only when the task grows larger with related steps needing encapsulated intermediate state.

### Exercise 3. Singleton Quoting Service

A singleton **QuoteService** holds **private currentCustomerId**, **private currentDiscount**, and calls **await loyaltyApi.getTier()** between assigning customer and computing discount. Two concurrent requests return wrong discounts across customers.

**Hint:** This is **state leakage** across invocations; move temporary data to local variables or per-request objects rather than using singleton fields for temporary results. Add controlled concurrency tests. Also check whether the provider caches per-customer data accurately and consistency mechanisms if quotes are saved.

### Exercise 4. Creating a Context with 12 Optional Fields

A team proposes **CalculationContext** with 12 optional fields and 8 public methods callable in any order to replace 12 fields on a service.

**Hint:** Moving fields is insufficient if the context still permits half-valid states. Identify meaningful steps, input constraints, and an API returning complete results; or use pure functions with locals. If a true state machine exists, represent phases explicitly rather than letting callers assign arbitrary fields.

### Exercise 5. Should Inputs and Outputs Be Persisted?

An app generates a delivery quote that users can confirm within 30 minutes. Tariffs change during that window.

**Hint:** **ShippingQuoteCalculation** is solely an instant computation tool; the **Quote presented to the user** may need persistence alongside version, expiry, and its own business ID. Do not keep a Calculation Object alive in memory for 30 minutes to replace a finalized entity/snapshot. Explicitly define price validity timing and recomputation policy upon expiration.

### Exercise 6. Tests Failing Under Parallel Runs

Two requests A/B share **MutableShippingQuoteService**. A is remote with insurance; B is inner-city without insurance. Running alone, both pass; running in parallel, A sometimes receives B's price.

**Hint:** Look for fields like **currentZone** and **declaredValueCents** assigned before await and read after await. Write a test forcing scheduling so both assign state before continuations run. Isolate state per invocation and test **A and B independently**, rather than just adding resets.

### Exercise 7. Extracted Calculator Turning into a Large Class

After extraction, **UniversalCalculationObject** holds delivery quotes, return quotes, taxes, commissions, promotions, and dozens of state fields.

**Hint:** The boundary is still too broad because it spans multiple **reasons to change**. Identify tasks with separate lifecycles and policies; each Calculation Object should own a single responsibility, or use domain-scoped pure functions. Do not lump them together merely because steps are all "calculations".

## 20. Summary

**Temporary Field signals a mismatch between data lifetime and the lifetime of the object holding it.** Fields meaningful only during a single run should not default to living on reusable services. They invite confusing defaults, temporal coupling, bugs after partial runs, and data mixing when requests interleave.

When multiple fields **serve one task together**, verify their meaning, calculation steps, and duration. If the process has many intermediate values and clearly named steps, a short-lived **Extract Class / Method Object** is an option. If the calculation is short, **local variables and pure functions** are usually better. Never mistake business-lifecycle fields, contracted caches, or DTOs for Temporary Fields; nor create a mutable context merely to shift the smell to another class.

Refactorings should be guarded by tests for outputs, boundary conditions, errors after await, and multiple interleaved invocations. **Success means each task's state has a clear owner and lifetime, invariants hold, calls do not interfere with each other, and maintenance cost drops**—not creating lots of classes or deleting every field that can ever be empty.

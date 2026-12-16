# Representing State and Lifecycles Explicitly to Reduce Null Checks

A checkout system has an order-processing object holding fields **currentQuote**, **holdId**, and **confirmedOrderId**. When newly created, all three are empty. After calculating the price, only **currentQuote** has a value; after reserving inventory, **holdId** appears; and after confirmation, **confirmedOrderId** is populated. Methods constantly ask: "Is this value present yet?", "Which stage are we in?", "Can the next step be called?". A single out-of-order call can trigger an exception, use stale data, or silently skip an action.

This is a suspect setting for **Temporary Field**: an object carries fields meaningful only during brief stages of a workflow, leaving them unused or empty most of the time. However, **not every nullable field is a code smell**. A delivery timestamp absent because an order has not shipped yet, an optional middle name, or a cache with explicit refresh rules can all be valid data.

This lesson belongs to the **Temporary Field** chapter of the Code Smell module, focusing on how to **represent state and lifecycles explicitly to reduce unnecessary null checks**. We will gather evidence on phase-only fields, separate local data from domain state, model valid states in TypeScript, and test transitions. The aim is not to eliminate every null check, but so that **once state is known, types and APIs reflect what is guaranteed to exist**.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize Temporary Fields through **when fields are assigned, read, cleared, and meaningful**.
2. Distinguish abnormal temporary fields from **truly optional data**, **caches**, **DTOs**, and **lifecycle domain state**.
3. Identify **invalid state combinations** created by multiple independent nullable fields.
4. Choose among **local variables**, **per-execution context objects**, **discriminated unions**, **state-specific types**, or **behavior-rich aggregates**.
5. Test pre/post-conditions, expiration timestamps, operation ordering, boundary data, and side effects during refactoring.
6. Understand why explicit type models cut null checks yet **do not automatically solve concurrency, persistence, or runtime validation**.

## 1. Temporary Field Is Not Simply "A Field That Can Be Null"

A field is considered *temporary* in the smell sense when stored on an object with a broad lifetime, yet **meaningful only during a very brief part of the lifecycle or one branch of an algorithm**. The rest of the program must remember when reading the field is permitted.

Example:

~~~typescript
class ShippingPriceCalculator {
  private distanceBands?: number;
  private weightBands?: number;

  calculate(distanceKm: number, weightKg: number): number {
    this.distanceBands = Math.ceil(distanceKm);
    this.weightBands = Math.ceil(weightKg);

    return 20_000 +
      this.distanceBands * 2_500 +
      this.weightBands * 1_000;
  }
}
~~~

Both **distanceBands** and **weightBands** exist solely to compute one result of a single call. If there is no reason to retain them after calculate completes, storing them as **instance fields** stretches their lifetime longer than needed and forces maintainers to check whether the next call overwrites them.

In this case, local variables suffice:

~~~typescript
function calculateShippingPriceVnd(
  distanceKm: number,
  weightKg: number
): number {
  const distanceBands = Math.ceil(distanceKm);
  const weightBands = Math.ceil(weightKg);

  return 20_000 + distanceBands * 2_500 + weightBands * 1_000;
}
~~~

The example illustrates only **where state is stored**, not full validation of distance or rate cards. In a real system, inputs and monetary outputs must be validated per business rules.

**Key point:** if data serves only one synchronous call and does not need to live on, **there is no automatic reason to make it a field**. Yet if multiple steps spanning time must retain validated state, local variables alone may not suffice; the **lifecycle** must be modeled properly.

### 1.1. Signals to Start Investigating

| Signal | Diagnostic Question | Why Insufficient to Conclude Alone? |
| --- | --- | --- |
| Multiple fields initialized to null or undefined. | In which phases is each field meaningful? | Optional data can be a real requirement. |
| Functions routinely write **if (!this.temp)** before using. | Is this checking a **valid phase** or masking unclear design? | Boundary validation remains necessary. |
| Field assigned and cleared within the same method. | Can it become a local variable or return value? | Could be an intentionally managed resource buffer. |
| Function must read a field already assigned by another method. | Is call order expressed in the API/types? | Could be a valid state machine if state is guarded. |
| Multiple nullable fields have interdependencies. | Can valid combinations be represented as separate variants? | DB data might use nullable schemas for compatibility. |
| Object reused across multiple requests. | Can fields from an old request leak into a new request? | Reusing an object with well-managed caching can be sound design. |
| Tests always assign fields directly before calling methods. | Are meaningful transition APIs missing? | Tests might be reaching into private state instead of testing contracts. |

Do not invent a rule like "more than two nullable fields is a smell". **Lifecycle meaning and misuse risk** are the real evidence.

## 2. Distinguishing Four Kinds of "Missing Value"

The same null or undefined in source code can carry different semantics.

### 2.1. Truly Optional Data

A customer may have no **middleName**, an unshipped order lacks **deliveredAt**, or a product has no image. Absence is a **valid business outcome**; there is no mandate to create another object just to avoid null.

Example:

~~~typescript
type CustomerProfile = Readonly<{
  customerId: string;
  middleName?: string;
}>;
~~~

The optional **middleName** field does not depend on having called some prior method. When absent, handling the missing middle name is part of the normal contract.

### 2.2. Field Meaningful Only in One Phase

**holdId** is meaningful only after reserving inventory succeeds. If an object has both **status = "DRAFT"** and **holdId**, that is a state combination to inspect or prevent in the model itself.

### 2.3. Computation Cache

**cachedTotal** may be uncomputed yet, or need recomputing when source data changes. This is a caching mechanism; what needs diagnosis are **invalidation rules, ownership, expiration, and correctness**, not merely an initial undefined value.

### 2.4. Unloaded or Unknown Data

An API may return an unpopulated field, or information is loading asynchronously. If UI states include **idle/loading/success/error**, a state union can express it better than **data? + error? + isLoading**. Still, at data boundaries, distinguishing missing fields, null, and wrong types still requires validation.

| Semantics | Example | Usually Suitable Choice |
| --- | --- | --- |
| Valid optional | middleName, secondaryPhone | Optional field or intentional representation. |
| Appears only after transition | reservationId after reserve | State-specific type or state machine. |
| Calculation temporary | distanceBands used only inside calculate | Local variable or return value. |
| Cache with lifecycle | cachedExchangeRate | Cache with invalidation/expiry and owner. |
| Async data loading | request data or error | Discriminated union of idle/loading/success/error. |
| Missing data in external input | JSON missing required field | Parser/validator at boundary returning clear error. |

## 3. Practical Case: Checkout with Multiple Temporary Fields

Suppose a checkout flow has four business phases:

1. **DRAFT:** has a cart, no valid quote yet.
2. **QUOTED:** has computed quote, total amount, and expiry.
3. **RESERVED:** inventory reserved successfully; has a hold ID.
4. **CONFIRMED:** confirmation task succeeded across external system and data store; has an order ID.

This is a hypothetical flow for the lesson, not a mandatory process for every product. Real payment, reservation, and confirmation steps require dedicated transactions, authorization, idempotency, and error handling.

### 3.1. Fields Have Different Existence Windows

| Field | DRAFT | QUOTED | RESERVED | CONFIRMED |
| --- | --- | --- | --- | --- |
| cartId and subtotalVnd | Present | Present | Present | May only need cartId in order record |
| shippingFeeVnd | Absent | Present | Present | May be stored as invoice data |
| quoteExpiresAtMs | Absent | Present | Present | No longer meaningful for next decision step |
| holdId | Absent | Absent | Present | May be stored in audit, not needed to confirm further |
| orderId | Absent | Absent | Absent | Present |

If one object holds **all five fields as independent optional values**, the compiler cannot tell which combinations are valid. That forces numerous check branches, even inside functions meant to run only after holding inventory.

### 3.2. Suspect Current State

~~~typescript
type Quote = Readonly<{
  shippingFeeVnd: number;
  totalVnd: number;
  expiresAtMs: number;
}>;

class CheckoutFlowLoose {
  cartId = "";
  subtotalVnd = 0;

  currentQuote?: Quote;
  holdId?: string;
  confirmedOrderId?: string;

  setCart(cartId: string, subtotalVnd: number): void {
    this.cartId = cartId;
    this.subtotalVnd = subtotalVnd;
    // If the object is reused, are the other fields still valid?
  }

  setQuote(quote: Quote): void {
    this.currentQuote = quote;
  }

  setReservation(holdId: string): void {
    this.holdId = holdId;
  }

  confirmationPayload(): {
    cartId: string;
    holdId: string;
    totalVnd: number;
  } {
    if (!this.currentQuote) {
      throw new Error("MISSING_QUOTE");
    }

    if (!this.holdId) {
      throw new Error("MISSING_RESERVATION");
    }

    return {
      cartId: this.cartId,
      holdId: this.holdId,
      totalVnd: this.currentQuote.totalVnd
    };
  }
}
~~~

In the code above:

- **setReservation** can be called before **setQuote**; the class does not forbid it.
- **setCart** can switch carts while keeping the old cart's quote and hold, creating stale state mismatched with new data.
- Downstream functions must check **currentQuote** and **holdId** every time they use them.
- **confirmedOrderId** can be assigned in any order if real code adds a corresponding setter.
- If the same instance spans multiple async calls, mutable fields can be overwritten by another request.

Having **undefined** in unpopulated fields is not a bug by itself. The smell lies in **the public API failing to express ordering and required preconditions**, making too many invalid states representable.

### 3.3. Why Adding Non-Null Assertions Cannot Fix It

~~~typescript
function unsafeTotal(flow: CheckoutFlowLoose): number {
  return flow.currentQuote!.totalVnd;
}
~~~

TypeScript's **!** merely tells the compiler "trust that a value exists". It **does not create a value at runtime**, check operation ordering, or make an expired quote valid. If called in DRAFT, a crash still occurs.

**Do not replace null checks with non-null assertions just to cut lines of code.** Make the presence of data a **consequence of valid state**.

## 4. From Independent Nullable Fields to Named States

A simple and clear TypeScript approach uses a **discriminated union** to describe the phases.

### 4.1. Phased Model

~~~typescript
type CartSnapshot = Readonly<{
  cartId: string;
  subtotalVnd: number;
}>;

type PriceQuote = Readonly<{
  shippingFeeVnd: number;
  totalVnd: number;
  expiresAtMs: number;
}>;

type DraftCheckout = Readonly<{
  kind: "DRAFT";
  cart: CartSnapshot;
}>;

type QuotedCheckout = Readonly<{
  kind: "QUOTED";
  cart: CartSnapshot;
  quote: PriceQuote;
}>;

type ReservedCheckout = Readonly<{
  kind: "RESERVED";
  cart: CartSnapshot;
  quote: PriceQuote;
  holdId: string;
}>;

type ConfirmedCheckout = Readonly<{
  kind: "CONFIRMED";
  cartId: string;
  orderId: string;
}>;

type CheckoutState =
  | DraftCheckout
  | QuotedCheckout
  | ReservedCheckout
  | ConfirmedCheckout;
~~~

In this model:

- **DraftCheckout** has no **quote** field for callers to read by mistake.
- **QuotedCheckout** always has **quote** by static type contract.
- **ReservedCheckout** always has **quote** and **holdId**.
- **ConfirmedCheckout** carries data meaningful after confirmation, instead of dragging every temporary field to the end of the lifecycle.

The **kind** field is an intentional state discriminant, not a "scattered magic string" if used consistently across types and transition functions.

**TypeScript note:** these types remain structural. If callers type-cast, ingest unvalidated JSON, or construct shape-compatible objects with bad contents, the compiler cannot enforce runtime invariants. The next section uses validating factories; for stricter requirements, constructors/branded types can hide direct construction and control creation paths.

### 4.2. Functions Accept Only the Required State

~~~typescript
function reservationSummary(
  state: ReservedCheckout
): string {
  return state.holdId + ":" + state.quote.totalVnd;
}
~~~

This function **needs no checks for whether holdId or quote exists**, because the parameter type narrows input to **ReservedCheckout**. The precondition "call only in RESERVED phase" now appears directly in the **signature**.

~~~typescript
function totalForCheckoutScreen(
  state: CheckoutState
): number | null {
  switch (state.kind) {
    case "DRAFT":
      return null;
    case "QUOTED":
    case "RESERVED":
      return state.quote.totalVnd;
    case "CONFIRMED":
      // Final amount, if needed, comes from the order record.
      return null;
  }
}
~~~

Here **null still carries valid meaning**: the screen has no quote total to display in those two designed phases. The goal is not banning every null from interfaces, but **not forcing every function to guess which data exists**.

### 4.3. Exhaustiveness Checking as the System Evolves

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected checkout state: " + String(value));
}

function checkoutLabel(state: CheckoutState): string {
  switch (state.kind) {
    case "DRAFT":
      return "Not quoted";
    case "QUOTED":
      return "Quoted";
    case "RESERVED":
      return "Reserved";
    case "CONFIRMED":
      return "Confirmed";
    default:
      return assertNever(state);
  }
}
~~~

If a **CANCELLED** phase is added to **CheckoutState** and someone forgets to update the switch, TypeScript flags an error at **assertNever** during strict typechecking. Avoid using **default: return ""** to swallow an unhandled new state.

## 5. Creating Valid States with Factories and Transitions

A union only states shape. To truly control lifecycles, define **valid ways to transition from one state to another** and the conditions enforced.

In this example:

- **subtotalVnd** and **shippingFeeVnd** are non-negative safe integers.
- **totalVnd = subtotalVnd + shippingFeeVnd** and stays within safe integer bounds.
- **expiresAtMs** is a safe integer timestamp greater than the quote time **nowMs**.
- When reserving, **nowMs < expiresAtMs**.
- **holdId**, **cartId**, and **orderId** must be non-blank strings.
- Each step returns a new state value without mutating the input state.

These rules are purely an **illustrative specification**. If a system has discounts, taxes, multiple currencies, or other fees, replace formulas and invariants per verified requirements rather than forcing the example.

### 5.1. Creating DRAFT

~~~typescript
function requireNonBlank(value: string, field: string): void {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + field);
  }
}

function createDraft(
  cartId: string,
  subtotalVnd: number
): DraftCheckout {
  requireNonBlank(cartId, "CART_ID");

  if (!Number.isSafeInteger(subtotalVnd) ||
      subtotalVnd < 0) {
    throw new RangeError("INVALID_SUBTOTAL_VND");
  }

  const cart = Object.freeze({
    cartId,
    subtotalVnd
  });

  return Object.freeze({
    kind: "DRAFT" as const,
    cart
  });
}
~~~

**createDraft** centralizes CartSnapshot input checks in one place. It also copies primitives into a dedicated object and uses **Object.freeze** to keep the snapshot immutable at runtime in the example.

When receiving data straight from JSON/HTTP typed as **unknown**, a structure-validating parser is required before passing to functions, rather than casting **as DraftCheckout**.

### 5.2. Transitioning from DRAFT to QUOTED

~~~typescript
function attachQuote(
  draft: DraftCheckout,
  shippingFeeVnd: number,
  expiresAtMs: number,
  nowMs: number
): QuotedCheckout {
  if (!Number.isSafeInteger(shippingFeeVnd) ||
      shippingFeeVnd < 0) {
    throw new RangeError("INVALID_SHIPPING_FEE_VND");
  }

  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(expiresAtMs) ||
      expiresAtMs <= nowMs) {
    throw new RangeError("INVALID_QUOTE_EXPIRY");
  }

  const totalVnd =
    draft.cart.subtotalVnd + shippingFeeVnd;

  if (!Number.isSafeInteger(totalVnd)) {
    throw new RangeError("TOTAL_VND_OVERFLOW");
  }

  const quote = Object.freeze({
    shippingFeeVnd,
    totalVnd,
    expiresAtMs
  });

  return Object.freeze({
    kind: "QUOTED" as const,
    cart: draft.cart,
    quote
  });
}
~~~

**attachQuote** accepts only **DraftCheckout**. It cannot accidentally be invoked on a **ReservedCheckout** in typechecked TypeScript without a corresponding compiler error. Behavior moved out of an instance with three nullable fields into **a transformation with explicit preconditions**.

The **nowMs** parameter is passed in so expiry checks can be tested deterministically. In a real application service, a clock source can be injected externally, avoiding direct **Date.now()** calls inside pure functions when exact data reproducibility is desired.

### 5.3. Transitioning from QUOTED to RESERVED

~~~typescript
function attachReservation(
  quoted: QuotedCheckout,
  holdId: string,
  nowMs: number
): ReservedCheckout {
  requireNonBlank(holdId, "HOLD_ID");

  if (!Number.isSafeInteger(nowMs) ||
      nowMs >= quoted.quote.expiresAtMs) {
    throw new Error("QUOTE_EXPIRED");
  }

  return Object.freeze({
    kind: "RESERVED" as const,
    cart: quoted.cart,
    quote: quoted.quote,
    holdId
  });
}
~~~

This function **only models the outcome of a successful reservation**. It **does not call inventory storage and does not actually reserve stock**. In practice, the application service must call the inventory system, receive a verified hold result, and only then construct **ReservedCheckout**.

There is a time gap between checking quote expiry and actually reserving inventory. An in-memory **nowMs** check does not guarantee stock availability or reservation validity. Durable update boundaries still require consistency mechanisms.

### 5.4. Transitioning from RESERVED to CONFIRMED

~~~typescript
function recordConfirmation(
  reserved: ReservedCheckout,
  orderId: string
): ConfirmedCheckout {
  requireNonBlank(orderId, "ORDER_ID");

  return Object.freeze({
    kind: "CONFIRMED" as const,
    cartId: reserved.cart.cartId,
    orderId
  });
}
~~~

The name **recordConfirmation** here means **representing an event already confirmed by an authoritative system**. It does not charge money, send notifications, or replace a transaction.

If business logic needs the final fee, hold ID, or timestamps persisted on the confirmed order, **ConfirmedCheckout** must carry the required fields per contract. The example intentionally omits fields that served only quote calculation to illustrate **not keeping temporary fields once they lose meaning**.

### 5.5. Trying a Valid Transition Chain

~~~typescript
const draft = createDraft("CART-101", 100_000);

const quoted = attachQuote(
  draft,
  12_000,
  2_000,
  1_000
);

const reserved = attachReservation(
  quoted,
  "HOLD-123",
  1_500
);

const confirmed = recordConfirmation(
  reserved,
  "ORDER-456"
);

console.log(draft.kind);             // DRAFT
console.log(quoted.quote.totalVnd);  // 112000
console.log(reserved.holdId);        // HOLD-123
console.log(confirmed.orderId);      // ORDER-456
~~~

Timestamps 1,000, 1,500, and 2,000 are **hypothetical test values**, not real ordering timestamps. Previous snapshots remain intact. Each variable in the snippet has a **clear phase type**, so downstream functions do not have to keep checking whether fields are empty.

## 6. Eliminating Meaningless States

The old model had three independent **currentQuote?**, **holdId?**, and **confirmedOrderId?** fields. Combinatorially, three presence/absence flags yield **2³ = 8** combinations before even checking contents. Most are invalid: having a hold without a quote, confirmed without knowing the order, or changing carts while keeping the old cart's quote.

A discriminated union removes those combinations from defined type variants:

~~~typescript
type InvalidLooseState = {
  kind: "DRAFT";
  holdId: "HOLD-123"; // Having a hold ID in DRAFT makes no sense.
};
~~~

This is **an example of a nonsensical state**, not a valid variant of **CheckoutState**. In typechecked TypeScript, an object literal with **kind: "DRAFT"** and **holdId** fails to match the expected DraftCheckout model on direct assignment.

**Caution:** TypeScript uses structural typing and contextual excess property checking. Objects coming from intermediate variables, JSON payloads, casts, or plain JavaScript can still carry extra fields. Unions describe **valid shapes and usage at compile time**, without preventing all runtime data corruption.

### 6.1. When Are Null Checks Truly Reduced?

They drop when a function requires **the exact state** and the compiler infers required fields are present:

~~~typescript
function canProceedToConfirmation(
  state: ReservedCheckout
): boolean {
  return state.holdId.length > 0 &&
    state.quote.totalVnd >= 0;
}
~~~

Functions **accepting general CheckoutState** must switch on **kind** to select behavior. That is **valid state dispatch**, not repeating scattered independent null checks.

Checking state once centrally and then invoking phase-specific functions reads far better than every function checking **quote**, **holdId**, and **orderId** independently.

## 7. Distinguishing "Business Phases" from "Technical Call States"

A workflow can have two distinct lifecycles:

- **Business state**: order in DRAFT, reserved, confirmed, cancelled.
- **Technical execution state**: API loading, fee calculating, retry #2, request timed out.

Do not cram everything into one object with independent flags like **isLoading**, **hasQuote**, **isReserved**, **retryCount**, and **lastError** without a clear model.

### 7.1. Asynchronous UI Phases

Remote data can be expressed as:

~~~typescript
type RemoteResult<T> =
  | { kind: "IDLE" }
  | { kind: "LOADING" }
  | { kind: "SUCCESS"; data: T }
  | { kind: "ERROR"; message: string };

function describeRemoteQuote(
  result: RemoteResult<PriceQuote>
): string {
  switch (result.kind) {
    case "IDLE":
      return "Quote not requested";
    case "LOADING":
      return "Loading quote";
    case "SUCCESS":
      return "Total: " + result.data.totalVnd;
    case "ERROR":
      return "Error: " + result.message;
  }
}
~~~

Such a **RemoteResult** prevents unwanted states like **isLoading = true** alongside an **error** treated as the final result. However, a UI might legitimately **reload** while still showing **stale data**. In that case, extend the model for stale-while-revalidate behavior instead of declaring all data absent during LOADING.

### 7.2. Do Not Confuse UI State with Order Lifecycle

A request **ERROR** can fail in the UI layer while the real order on the server succeeded. **RemoteResult.ERROR** does not equal **CheckoutState.CANCELLED**. Check the source of truth and re-query mechanisms to avoid deriving wrong domain state from a network glitch.

## 8. When Is Converting Temporary Fields to Locals Enough?

Not every temporary field represents a business phase. If a calculation needs data only during one call, **Replace Temporary Field with Local Variable** or **Extract Function** is usually simpler than a state machine.

### 8.1. Fields Serving Only One Formula

~~~typescript
class DiscountCalculatorBefore {
  private grossVnd?: number;
  private discountVnd?: number;

  totalAfterDiscount(
    unitPriceVnd: number,
    quantity: number
  ): number {
    this.grossVnd = unitPriceVnd * quantity;
    this.discountVnd = Math.floor(this.grossVnd * 0.1);

    return this.grossVnd - this.discountVnd;
  }
}
~~~

In the example, **grossVnd** and **discountVnd** do not need to exist after the function returns. They can become local variables:

~~~typescript
function totalAfterDiscountVnd(
  unitPriceVnd: number,
  quantity: number
): number {
  const grossVnd = unitPriceVnd * quantity;
  const discountVnd = Math.floor(grossVnd * 0.1);

  return grossVnd - discountVnd;
}
~~~

Both illustrations share **the same formula**, omitting monetary and quantity validation. In real systems, guard inputs, units, overflow, rounding, and policy effective timing.

**Main benefit:** variables live only inside the call; one calculation never reads a leftover temporary result from the previous one. There is no need for a four-class **PriceCalculationState** with phases just to replace two local variables.

### 8.2. When Multiple Small Functions in One Algorithm Share Temporary Data

Some programs use fields to share **single-execution state** across private methods. Instead of placing them on a long-lived service, use a **parameter object** scoped to one execution:

~~~typescript
type CalculationContext = Readonly<{
  grossVnd: number;
  shippingFeeVnd: number;
}>;

function calculateTaxVnd(
  context: CalculationContext
): number {
  return Math.floor(
    (context.grossVnd + context.shippingFeeVnd) * 0.08
  );
}

function calculateGrandTotalVnd(
  context: CalculationContext
): number {
  return context.grossVnd +
    context.shippingFeeVnd +
    calculateTaxVnd(context);
}
~~~

**CalculationContext** has an explicit lifetime: existing for one calculation and passed explicitly, never stored in a singleton or reusable service. Data in the example must be created via a suitable parser/factory if invalid values or overflow risks exist.

Do not turn all temporary fields into a giant **EverythingContext** holding database, HTTP request, logger, transaction, and domain data. Keep contexts small, focused, and used only within a meaningful scope.

## 9. When Are Extract Class or State Objects Needed?

If a workflow has valid distinct steps runnable at different times and needing invariants guarded across them, **creating an object representing state** can make more sense than locals.

Common choices:

| Confirmed Situation | Choice | Considerations |
| --- | --- | --- |
| Field used only in one synchronous function. | Local variable. | Avoid adding useless objects. |
| Temporary dataset passed among a few functions in one operation. | Per-call parameter object/context. | Do not retain context beyond the operation. |
| State has distinct phases with differing required data. | Discriminated union and transition functions. | Runtime parser, transition tests, phased API. |
| Object has identity, lifecycle, and critical invariants. | Aggregate/state object with controlled behavior. | Persistence, concurrent updates, transactions. |
| Phased rules implemented across complex object variants. | State pattern/polymorphism when evidence warrants. | Multiple classes can be overkill for simple phases. |
| Absent value is valid optionality. | Well-documented optional or nullable field. | Do not erase optionality just to dodge null. |
| Cache with invalidation, TTL, and ownership. | Dedicated cache responsibility. | Check stale data, thread/process safety. |

**Extract Class** helps when moving a cluster of temporary fields and behavior belonging genuinely to **one concept**. Yet merely stuffing **lastPrice**, **lastError**, **retryCount**, and **dbConnection** into **RequestContext** without clarifying lifetimes just relocates the problem.

### 9.1. Setters Do Not Solve a Class with Many Nullable Fields

~~~typescript
class CheckoutContextWithSetters {
  quote: PriceQuote | null = null;
  holdId: string | null = null;

  setQuote(quote: PriceQuote): void {
    this.quote = quote;
  }

  setHoldId(holdId: string): void {
    this.holdId = holdId;
  }
}
~~~

This routes field writes through methods yet **still allows setHoldId before setQuote**. **Encapsulate Field** helps only when the new API **enforces invariants or state-transition rules**, rather than merely changing assignment syntax.

## 10. Verifying Lifecycles with Tests, Not Just Looking at Types

### 10.1. Transition Test Matrix

| Data / Phase | Action | Expected | Protected Risk |
| --- | --- | --- | --- |
| Valid DRAFT | attachQuote with valid fee and expiry | QUOTED has quote; old DRAFT unchanged | Phase-owned quotation |
| DRAFT | attachQuote with negative fee | Reject INVALID_SHIPPING_FEE_VND | Money invariant |
| DRAFT | attachQuote with expired deadline | Reject INVALID_QUOTE_EXPIRY | Prevent issuing expired quotes |
| Unexpired QUOTED | attachReservation with valid holdId | RESERVED has quote and holdId | Condition-guarded transition |
| Expired QUOTED | attachReservation | Reject QUOTE_EXPIRED | Prevent using stale quotes |
| QUOTED | attachReservation with blank holdId | Reject INVALID_HOLD_ID | Prevent anonymous reservations |
| RESERVED | recordConfirmation with valid orderId | CONFIRMED has orderId | Express confirmation result |
| RESERVED | recordConfirmation with blank orderId | Reject INVALID_ORDER_ID | Prevent orders missing identifiers |
| DRAFT | Call function accepting only RESERVED | Fails static type contract | Block wrong-phase processing in typechecked code |
| Any phase | Receive invalid JSON | Rejected by parser at boundary | Distrust external data |

This table reflects the **lesson's hypothetical contract**. In a real product, add **cancel**, **expire**, **retry**, **release reservation**, and partial-failure handling if within business scope.

### 10.2. Post-Transition Behavior and Invariant Tests

~~~typescript
describe("checkout state transitions", () => {
  it("moves from draft to quoted to reserved", () => {
    const draft = createDraft("C-1", 100_000);

    const quoted = attachQuote(
      draft,
      12_000,
      2_000,
      1_000
    );

    const reserved = attachReservation(
      quoted,
      "H-1",
      1_500
    );

    expect(draft.kind).toBe("DRAFT");
    expect(quoted.kind).toBe("QUOTED");
    expect(quoted.quote.totalVnd).toBe(112_000);
    expect(reserved.kind).toBe("RESERVED");
    expect(reserved.holdId).toBe("H-1");

    // Previous phase state remains an independent snapshot.
    expect(draft).not.toHaveProperty("quote");
    expect(quoted).not.toHaveProperty("holdId");
  });

  it("rejects expired quotations", () => {
    const draft = createDraft("C-2", 100_000);
    const quoted = attachQuote(
      draft,
      12_000,
      2_000,
      1_000
    );

    expect(() =>
      attachReservation(quoted, "H-2", 2_000)
    ).toThrow("QUOTE_EXPIRED");
  });
});
~~~

This is illustrative Jest/Vitest-style syntax. Functions are assumed in scope or properly imported; small timestamps are test-control values.

### 10.3. Quote Boundary Tests

~~~typescript
it("rejects invalid quote money and expiry", () => {
  const draft = createDraft("C-3", 100_000);

  expect(() =>
    attachQuote(draft, -1, 2_000, 1_000)
  ).toThrow("INVALID_SHIPPING_FEE_VND");

  expect(() =>
    attachQuote(draft, 0, 1_000, 1_000)
  ).toThrow("INVALID_QUOTE_EXPIRY");
});

it("does not allow a blank confirmation identifier", () => {
  const draft = createDraft("C-4", 5_000);
  const quoted = attachQuote(draft, 0, 2_000, 1_000);
  const reserved = attachReservation(
    quoted,
    "H-4",
    1_500
  );

  expect(() =>
    recordConfirmation(reserved, " ")
  ).toThrow("INVALID_ORDER_ID");
});
~~~

Tests must cover **empty inputs**, **boundary values**, **expired values**, **fields no longer present after transitions**, and **invalid boundary data**. If tests cover only happy paths, adding unions can make code look nicer without protecting business invariants.

### 10.4. Type Checking During Build

A major benefit of unions is catching wrong-phase operations during typecheck.

~~~typescript
const aDraft = createDraft("C-5", 5_000);

// In typechecked code, the following function does not accept DraftCheckout.
// recordConfirmation(aDraft, "O-5");
// ReservedCheckout is required after valid transitions.
~~~

Runtime tests cannot replace **TypeScript typechecking**. Conversely, typechecking cannot replace runtime tests for HTTP, JSON, local storage, or deserialized data.

If compile-time tests are desired, **@ts-expect-error** can be used in the project's dedicated type-test suite; this lesson does not add build scripts or modify compiler configs.

## 11. Organizing Orchestration Flows and Side Effects

The state-building functions above **should not be mistaken for the whole checkout**. A real application service must orchestrate quoting, reserving inventory, payment, and saving the order.

~~~mermaid
flowchart TD
  A["DRAFT: valid cart"] --> B["Fetch quote from pricing policy"]
  B --> C["QUOTED: quote + expiry"]
  C --> D["Request inventory hold at inventory service"]
  D --> E["RESERVED: holdId"]
  E --> F["Charge/save order per contract"]
  F --> G["CONFIRMED: orderId"]
  D -->|Error or expired| R["Report error / request re-quote"]
  F -->|Error| S["Retry or compensate per policy"]
~~~

The diagram shows **domain state** and **side effects** are related yet distinct. Instantiating a **ReservedCheckout** object does not reserve inventory; only the authoritative inventory system confirms a real reservation.

### 11.1. Separating "In Progress" from "Completed"

A common mistake is putting **holdId** into state the moment the reservation API *starts*. If the request fails, the state looks already reserved. Transition to **RESERVED** only after receiving and verifying the result from the authoritative system.

If representing **awaiting reservation** is needed, add **RESERVING** or a separate async state layer. Do not force a "completed" state to represent an unfinished task.

### 11.2. Handling Mid-Flow Errors

Suppose inventory hold succeeds yet payment fails. One cannot simply flip a variable **kind = "DRAFT"** and assume reserved stock was released. Business actions—**release reservation**, retries, timeouts, or compensation per contract—are required. A union helps distinguish states, yet **does not automatically execute transactions or roll back side effects**.

### 11.3. Expiry and Real Clocks

attachReservation checks **nowMs < expiresAtMs** using the passed-in value. In distributed systems, clocks can skew, quotes can be revoked, or inventory can change. The system holding reservation authority must still verify its own conditions at execution time.

**Do not treat client or domain-model expiry checks as a guarantee of payment/reservation success.**

## 12. State Types Do Not Automatically Solve Concurrent Updates

Two requests might both read CheckoutState **QUOTED** and both attempt to reserve inventory. If both construct different **ReservedCheckout** objects in memory and overwrite without version checks, the system can still create two holds or lose state.

### 12.1. Controlling State Transitions in Persistence

One conceptual example is a conditional update:

~~~sql
UPDATE checkout_sessions
SET state = 'RESERVED',
    hold_id = :holdId,
    version = version + 1
WHERE session_id = :sessionId
  AND state = 'QUOTED'
  AND version = :expectedVersion;
~~~

The application must check affected row counts, handle lost transition races, protect hold uniqueness, and synchronize with the real reservation system. If the external reservation succeeded yet the DB update failed, an appropriate retry/idempotency or compensation strategy is needed.

The SQL above describes only one conditional step, **not an entire order transaction**. Proper handling depends on DB isolation, message delivery, and business rules.

### 12.2. Do Not Confuse TypeScript Constraints with Security

A client can send JSON containing **kind: "CONFIRMED"** and a fake **orderId**. Never trust it just because the JSON matches ConfirmedCheckout's shape. Confirmation of success must rely on **authoritative systems**, authorization, persisted data, and transaction outcomes.

Types help developers **use APIs correctly**; they do not replace input validation, authorization, or sources of truth.

## 13. Choosing Organization When Persisting State to a Database

Relational databases frequently store nullable columns when one table holds data spanning multiple phases. For instance, columns like:

~~~text
checkout_sessions
  id
  state
  cart_id
  subtotal_vnd
  shipping_fee_vnd       NULL in DRAFT
  quote_expires_at_ms    NULL in DRAFT
  hold_id                NULL before RESERVED
  order_id               NULL before CONFIRMED
  version
~~~

Some nullable columns are **reasonable in a storage schema**. What is worth improving is **not carrying that object of a dozen nullable fields across the entire domain** and forcing every function to re-check every field.

### 13.1. State-Based Mappers

At the repository boundary:

1. Read **state** and columns.
2. Validate that required fields for that state are present and valid.
3. Map to **DraftCheckout**, **QuotedCheckout**, **ReservedCheckout**, or **ConfirmedCheckout**.
4. If a row violates the contract, return an observable, handleable data error; **do not fill in dummy defaults to hide corruption**.

For example, a row with **state = RESERVED** yet **hold_id = NULL** is inconsistent under the lesson's rules. The mapper must not construct a **ReservedCheckout** with a fake holdId.

### 13.2. Cases Where Changing the Whole Schema Is Unnecessary

In a legacy system with many consumers reading the table directly, altering the schema can cause major breaking changes. You can **keep the schema compatible** while moving validation and mapping to a boundary layer, letting the domain work with explicit states.

Conversely, if data is stored as events or per-phase tables, the physical model may differ. Never choose a database schema solely because TypeScript uses a discriminated union.

## 14. Valid States and When Not to Eliminate Null

An extreme demand for "zero nulls anywhere" easily breeds fake values or unnecessary classes.

### 14.1. Optionality as Business Truth

**deliveredAt = null** on an undelivered order can be a reasonable contract; whether to add an **isDelivered()** method or a state-based union depends on risk and responsibilities. Not all optional data is Temporary Field.

### 14.2. Unknown Data Differs from Not-Applicable Data

A **taxId** absent because the customer **does not need** to provide one means something different from **taxId not yet loaded** due to an API error. For precision, a model might need **NOT_APPLICABLE**, **UNKNOWN**, and **AVAILABLE** instead of collapsing all three into null.

### 14.3. Null Object Can Mask an Invalid State

Replacing **currentQuote = null** with **Quote.zero()** and always pricing at 0 can be dangerous: an unquoted cart does not mean the real quote is zero. **Null Object/Special Case** is valid only when the default object has confirmed business semantics, not to disguise an incomplete phase.

### 14.4. Data Does Not Always Need to Be Stored in Classes

A functional pipeline can use **Result<T, E>** outcomes, state types, and pure functions without creating four classes. What matters is **clear contracts and enforced invariants**, not how many methods hang off an object.

## 15. Matching Refactoring Techniques

| Confirmed Issue | Suitable Technique | What to Preserve |
| --- | --- | --- |
| Field used temporarily only inside one method. | **Replace Temporary Field with Local Variable**, Extract Function. | Same calculations and input errors. |
| Multiple temporary fields used only within one operation. | Per-call **Introduce Parameter Object** / context. | Prevent cross-request data leaks. |
| Field exists only after a defined phase. | **Discriminated union**, state-specific value, factory. | Business-accurate phases, conditions, and transitions. |
| Entity with important lifecycle and identity. | **Encapsulate Field**, state machine, behavioral aggregate. | Disallow bypassing invariants/transitions. |
| State branches have substantially different behaviors. | Consider **State pattern** or polymorphism when evidence warrants. | Avoid spawning many classes for simple flows. |
| Field nullable due to external data or DB. | State-aware mapper/parser matching contract. | Serialization, versioning, and data errors. |
| Temporary cache with clear lifecycle. | Cache/invalidation management; field may remain. | Do not reuse stale values violating policy. |

**No single technique fits every Temporary Field.** A standalone calculation should start with local variables; a multi-step workflow may need state-based types; a cache may need an invalidation policy rather than being forced into a domain state machine.

## 16. Metrics and Evidence for Prioritizing Fixes

| Signal | Verification Method | Limitation |
| --- | --- | --- |
| Number of fields populated only in certain branches. | Build phase/field table, locate write–read–reset sites. | Valid optional data is not a smell. |
| Repeated null checks. | Count after grouping by responsibility. | Boundary null checks remain necessary. |
| Meaningless state combinations. | Examine relationships among fields and valid states. | Not every theoretical combination is reachable in real flows. |
| Paths callable out of order. | Inspect public API, out-of-order tests, real bugs. | External orchestration may guard order; verify. |
| Bugs from stale data/cross-request aliasing. | Logs, incidents, tests with reused instances. | Absence of logged bugs does not prove safety. |
| Churn when adding a phase. | Compare edit sites needed, exhaustive checking support. | Cross-layer business changes may still touch many files. |
| Difficulty testing individual steps. | Check what state setup/mocking is needed. | Integration steps still need separate I/O tests. |
| Allocation cost of creating new states. | Benchmark memory/latency if workflow is hot. | Do not optimize prematurely just because objects are allocated. |

The post-refactoring target is not necessarily **null checks = 0**. A better measure is **within a function requiring a specific phase, are needed fields guaranteed valid**, and are wrong-phase calls easier to catch?

## 17. Step-by-Step Refactoring Process

### Step 1 — Document the Real Phases

Read business requirements, logs, and callers to know which states exist in the workflow. For checkout, are "quoted", "reserving", "reserved", and "confirmed" truly distinct? Are there cancel, expiry, retry, or rollback paths?

### Step 2 — Tabulate Fields by Phase

Record **which fields are mandatory**, **which have no meaning**, **which are allowed optional**, and who creates them. Do not invent a state solely because fields happen to appear together.

### Step 3 — Verify Ownership and Lifespan

Some fields are needed only within **one call**; move them to local variables. Some exist during **one request**; pass an explicit context. Some represent **durable domain state**; model proper lifecycles and persistence.

### Step 4 — Write Characterization and Contract Tests

Capture current behavior for success paths, missing quote, missing hold, out-of-order calls, expired quotes, and cart changes mid-flow. For old behavior violating specs, record it to fix intentionally; do not claim every buggy old outcome must stay preserved.

### Step 5 — Choose the Smallest Sufficient Representation

Local variables, parameter objects, or phased unions usually suffice. Use State pattern or multiple subclasses only when variants are genuinely complex, need distinct behavior, and show clear benefits.

### Step 6 — Add Factories and Mappers at Boundaries

Ensure HTTP/JSON/DB data cannot become valid domain state merely via type casting. Validate phase-required fields, currency units, timestamps, hold IDs, and invariants.

### Step 7 — Migrate Callers Gradually

Replace **setQuote / setReservation** calls on shared instances with value-returning state transitions, or an aggregate with equivalent behavior. When migrating multi-channel entry points, temporary compatibility adapters can stay, provided paths creating invalid states are controlled.

### Step 8 — Check Side Effects and Concurrency

For checkout, verify which system owns inventory holds, charges, and order saves, and what transactions or idempotency are needed. Type unions protect APIs only in memory and at compile time.

### Step 9 — Re-measure

Ask: Can **holdId exist without quote** anymore? Must functions taking ReservedCheckout still check for null quote? Does editing the cart leave old quotes active? Are DB rows missing fields rejected at the right spot?

If the system is more stable without overcomplicating design, refactoring is justified. If it only added classes and mapping without reducing misuse paths, revisit the approach.

## 18. Common Mistakes

### 18.1. Replacing Null Fields with Fake Defaults

Setting **holdId = "NONE"** or **totalVnd = 0** to skip null checks can trick the system into treating missing state as a valid outcome. Use defaults only when the business confirms they are **genuinely meaningful values**.

### 18.2. Using Non-Null Assertions to Silence the Compiler

A **!** adds no runtime safety, enforces no call order, and fixes no stale state. Change the model or add appropriate validation instead.

### 18.3. Creating One Giant Context for Every Step

A **CheckoutEverythingContext** holding all optional fields merely moves nulls from the service to another object. Model **each valid phase** and data lifetime scope instead.

### 18.4. Pushing Everything into an Overly Complex State Machine

If only two locals are needed for a multiplication, four state classes and many transitions are **Premature Generalization**. Pick the simplest fix addressing the actual risk.

### 18.5. Ignoring Serialization and Legacy Data Versions

Nullable DB rows, legacy APIs, or old events may still exist. If a mapper throws errors on valid legacy-version data without a plan, refactoring becomes a breaking change. Define contracts and migration paths.

### 18.6. Treating State Objects as Transactions

Creating **ReservedCheckout** does not reserve inventory; creating **ConfirmedCheckout** does not prove payment succeeded. Require authoritative system outcomes and durable persistence mechanisms.

### 18.7. Skipping Instance Reuse Checks

If a service remains mutable, a new request can inherit the prior request's **quote/holdId** when resets are missed. Isolating per-request contexts or using immutable state reduces risk, yet check actual component lifecycles.

### 18.8. Defining Unions While Letting Callers Forge States

A caller might cast JSON to **ReservedCheckout** and jump straight to payment. Enforce runtime boundary validation and state-creation control rather than relying on client-side type annotations.

## 19. Relationships with Other Code Smells

| Code Smell | Potential Relationship |
| --- | --- |
| **Long Method** | One large function computes quotes, reserves stock, confirms, and checks every empty field. |
| **Large Class** | One service holds temporary data for multiple phases, requests, and responsibilities. |
| **Duplicate Code** | Identical null checks or order checks copied across multiple callers. |
| **Feature Envy** | External helpers constantly read and interpret internal workflow state. |
| **Shotgun Surgery** | Adding a new phase forces editing scattered null checks across many files. |
| **Primitive Obsession** | Status is a loose string; holdId and amounts lack explicit constraints. |
| **Data Clumps** | quote, expiry, and fee always travel together and could form a named concept. |
| **Data Class** | An object holds only fields with public setters and no transition guards. |
| **Premature Generalization** | Building a heavy state framework for an algorithm needing only local variables. |

These links only suggest **diagnostic hypotheses**. Do not bundle sweeping refactors just to address multiple smell names at once. Identify real consequences: wrong data, out-of-order calls, hard testing, or rising maintenance cost.

## 20. Self-Assessment Exercises

### Exercise A — Temporary Fields in a Simple Calculation

A class keeps **discountAmount** and **grossAmount** as fields, assigns them inside **calculate()**, and no function reads them after returning the result.

**Analysis direction:** Good candidate for moving to local variables. Verify there is no persistence or caching requirement, and test pre/post-change results. No state machine needed.

### Exercise B — Is Null Always a Smell?

A **CustomerProfile** has **middleName?: string** because users are not required to have a middle name.

**Analysis direction:** This is truly optional data. Eliminating null or creating a separate "has middle name" state brings no clear benefit when there are no phased invariants or behaviors.

### Exercise C — Hold Before Quote

A **CheckoutFlowLoose** allows calling **setReservation("H-1")** before **setQuote**.

**Analysis direction:** This is a nonsensical state under the lesson's flow. Use QuotedCheckout as input to attachReservation, or an aggregate with controlled transitions. Tests should demonstrate rejection on out-of-order calls.

### Exercise D — Cart Changed While Old Quote Remains

A user modifies items, the object updates **cartId/subtotal**, yet **currentQuote** from the old cart lingers; UI shows the old total.

**Analysis direction:** The bug lies in data lifecycle and invalidation. State models returning a **fresh DRAFT** upon cart edits force re-quoting before holding; or an aggregate must clear/invalidate the old quote per contract.

### Exercise E — Why Do Unions Still Need Parsers?

An API receives **{ kind: "RESERVED", holdId: "", quote: null }** and casts it **as ReservedCheckout**.

**Analysis direction:** Unions are static constraints; runtime data can still be malformed. Fully validate phase-required fields, verify data sources, and reject invariant violations.

### Exercise F — Checkout Confirmed Yet Payment Failed

An application service calls **recordConfirmation** before calling the payment gateway, which subsequently returns an error.

**Analysis direction:** The **CONFIRMED** phase was entered prematurely. Confirm results from authoritative systems and durable workflows before representing terminal states; if an in-flight state exists, model it separately.

### Exercise G — Quote Expiration

A quote has **expiresAtMs = 2,000** and **attachReservation** is called with **nowMs = 2,000**.

**Analysis direction:** Per the lesson's rule, the quote has expired because validity requires **nowMs < expiresAtMs**. Exact-boundary tests catch **<** vs **<=** bugs. In real systems, the inventory authority must verify actual expiration and conditions at operation time.

### Exercise H — Is Using a Cache a Temporary Field?

A calculator holds **cachedRate** with TTL, version-based invalidation, bounded scope, and update tests.

**Analysis direction:** The field can be valid if it is an owned cache with measurable benefit. Do not delete it just because it starts undefined. Watch for stale data and refresh policies.

### Exercise I — UI Reloading Data While Showing Old Data

An app allows displaying **lastSuccessfulQuote** while fetching a new quote. The design team wants LOADING to never contain data.

**Analysis direction:** That may be the wrong UI contract. Model **reloading with prior data** if business rules allow it, instead of forcing data to disappear just to simplify the union.

### Exercise J — Concurrent Updates

Two workers both read QUOTED state, both obtain holds from inventory, and both write RESERVED state.

**Analysis direction:** State types do not protect against races. Enforce idempotency, versioning, conditional updates, excess-hold handling, or compensation at the integration layer. Refactoring object models does not replace transactions.

## 21. Code Review Checklist

Before commenting on a Temporary Field, check:

- **Timing:** In which phases does the field appear, get used, and lose meaning?
- **Semantics:** Is data absent due to valid optionality, unloaded state, caching, or unreached phase?
- **Ownership:** Does the field live too long on a reused singleton/service?
- **Valid states:** Do nullable fields allow meaningless combinations?
- **Preconditions:** Which calls require a specific phase, and can signatures express that?
- **Representation:** Is a local variable, per-run context, union, aggregate, or state pattern the smallest sufficient fix?
- **Validation:** Do factories and mappers verify data from runtime boundaries?
- **Side effects:** Are transition functions being confused with committed transactions?
- **Concurrency:** Are state transitions controlled in persistence and external services?
- **Tests:** Are out-of-order calls, expiry, missing data, stale state, and boundaries tested?
- **Compatibility:** Are legacy schemas, APIs, or event versions still supported?
- **Outcome:** After refactoring, do phased functions genuinely need fewer null checks and read more clearly?

A clear refactoring proposal can be written as:

> **Symptom:** CheckoutFlow stores currentQuote, holdId, and orderId as optional fields on an instance spanning multiple steps.  
> **Confirmed issues:** callers can record a hold before a quote; changing the cart fails to invalidate old quotes; multiple methods repeat null checks.  
> **Contract to preserve:** valid quote before reserving; quote must be unexpired; confirm only after external operations succeed.  
> **Plan:** separate DRAFT, QUOTED, RESERVED, and CONFIRMED via a union and transition functions; move single-call data to local variables.  
> **Safety net:** unit tests for transitions and expiry bounds, parser contract tests, integration tests for reservation and durable updates.  
> **Criterion:** callers in the RESERVED phase hold valid quote and holdId without checking two separate nullable fields.

## Conclusion

Temporary Field is suspect when **an object holds data meaningful only during a brief segment of a process**, forcing the rest of the code to guess state via numerous null fields and guard operation order with scattered checks. The fix depends on the cause: **local variables** for single-calculation data, **per-call contexts** for short-lived data, or **named phase models** when workflows have clear lifecycles.

Discriminated unions, factories, and state-specific APIs express **what can exist in each phase**, thereby reducing null checks in functions where state is already known. Yet null still belongs when data is genuinely optional; type constraints never replace runtime validation, concurrency control, idempotency, or external transactions.

**Verify context, test boundary cases, and clarify ownership before refactoring. The goal is making valid states easy to represent, invalid states hard to construct, and lifecycles easy to follow — not eliminating every null value at all costs.**

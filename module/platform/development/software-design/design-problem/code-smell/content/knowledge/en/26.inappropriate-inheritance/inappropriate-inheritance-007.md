# Replacing Inheritance With Composition to Share Behavior Selectively

> **Chapter:** Inappropriate Inheritance  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to recognize code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to evaluate responsibility and maintainability risks; verify with context, tests, and metrics before picking a refactoring technique, rather than editing code mechanically.

Some classes use `extends` not because the child object **is genuinely a kind of the parent object**, but because the author wanted to reuse a few lines of code: a fee formula, validation function, retry logic, or formatter. The trouble is that inheritance usually brings along **far more than the snippet you wanted to reuse**: public APIs, lifecycle assumptions, `protected` state, constructor dependencies, and a promise that the subclass can be used anywhere the parent is expected.

For example, a checkout total preview screen only needs the standard shipping fee formula. If `CheckoutPreview` inherits from `StandardDeliveryService` to call `protected quoteStandardFeeCents()`, it simultaneously **inherits the real delivery-booking method** and must accept a `CarrierGateway` despite never calling the gateway when only previewing a quote. `CheckoutPreview` is not a delivery-booking service; an `is-a` relationship was used to achieve a `uses-a` purpose.

This is an **Inappropriate Inheritance** candidate. One direction for improvement is **Replace Inheritance with Delegation / Prefer Composition over Inheritance**: extract the exact behavior to reuse into a collaborator with a small contract; classes needing that behavior **receive the collaborator via constructor** and delegate to it. Unneeded capabilities such as booking a delivery stay out of the quote-preview screen's API.

Yet you should not convert every inheritance tree to composition mechanically. Inheritance is valid when there is a **solid substitution relationship**, a stable shared contract, and subclasses preserve the parent's invariants, preconditions, and postconditions. This lesson guides you through **verifying why inheritance is used, selecting only the behavior that truly needs sharing, migrating safely, and testing contracts**.

After this lesson, you can:

- Spot subclasses using `extends` merely for code reuse without representing a meaningful **is-a** relationship.
- Detect **refused bequest**, unused extra methods, throwing overrides, unnecessary dependencies/`protected` fields, and coupling to parent implementation.
- Distinguish **type inheritance (subtyping)** from **behavior reuse**, rather than relying on class names alone.
- Extract shared behavior into a **narrow-interface policy/value object/service** and compose selectively.
- Preserve clear separation of responsibilities between pure fee quoting, I/O-performing delivery booking, and infrastructure.
- Verify changes across **APIs, errors, gateway call order, monetary outputs, state scope, and types/runtime** using Vitest and integration tests when needed.
- Judge when keeping inheritance, using Strategy/Decorator, or using pure helpers beats creating needless abstractions.

## 1. Why Inheriting to Reuse a Few Methods Easily Becomes a Code Smell

In object-oriented programming, `class Child extends Parent` is commonly understood as: **Child is a kind of Parent**, so anywhere Parent is required, Child can be used while preserving Parent's expectations. When a subclass merely wants to **borrow the implementation** of one method, that promise may fail.

```ts
class ReportEmailSender {
  sendReportByEmail(): Promise<void> {
    throw new Error("Example implementation");
  }

  protected formatCsvCell(value: string): string {
    return '"' + value.replaceAll('"', '""') + '"';
  }
}

class CsvPreview extends ReportEmailSender {
  showCell(value: string): string {
    return this.formatCsvCell(value);
  }
}
```

`CsvPreview` only wants to format a CSV cell, yet **inherits the email-sending API**. Calling `sendReportByEmail()` on a preview object makes no business sense. If the parent constructor requires an email client, preview also becomes coupled to a resource it never uses. This is a signal, not yet a verdict: a framework might have a special contract, which requires evidence.

### Typical Signals

| Observation | Hypothesis | Verification Question |
| --- | --- | --- |
| Subclass uses only one `protected` parent function | Inheritance used solely for implementation reuse | Can the function become an independent object or pure function? |
| Subclass inherits many unused public methods | **Refused Bequest** / ill-fitting API | Do Parent callers expect those methods on Child? |
| Subclass overrides a method to `throw UnsupportedOperation` | Possible substitution violation | Can the subclass truly substitute for the parent? |
| Child constructor must accept a gateway/DB it does not need | High-level layer coupled to infrastructure | Does that dependency stem from inherited behavior? |
| Changing parent implementation breaks many subclasses | **Fragile Base Class** | Is there reliance on hook order or `protected` fields? |
| A child-specific business change forces editing parent | Misplaced responsibility owner | Are multiple reasons to change stuffed into the base class? |
| Hierarchy has many `isSpecial` flags and tangled overrides | Unstable behavioral classification | Would separate Strategies/policies be clearer? |
| Subclass has real domain meaning and honors parent contract | Inheritance may be appropriate | Are substitutability and invariants sufficiently tested? |

**Counting inherited lines is not enough.** A base class with a few shared methods can be completely sound if it is a stable abstraction. Conversely, a subclass overriding just one method can still be wrong if it breaks Parent's preconditions or semantics.

## 2. "Is-a" and "Uses-a" Must Be Verified by Contract

You cannot establish an `is-a` relationship merely from a sentence like "an express delivery is a delivery." Ask **what callers expect to be able to do with the object**, rather than examining nouns alone.

- **Is-a / substitutability:** one implementation can replace another under the **same contract** without forcing callers to add branches or handle new errors.
- **Uses-a / composition:** an object **needs a capability** of another object to do its job without adopting the latter's full identity and API.
- **Has-a / ownership:** an object owns a component with related lifecycle or invariants, possibly without exposing it publicly.

### Practical Liskov Substitution Principle (LSP)

LSP is not simply `Child extends Parent` compiling cleanly. A subclass must uphold **observable expectations** of the parent contract, for instance:

- Do not introduce **tighter preconditions** on already-published methods.
- Do not return results or cause side effects **contrary to caller expectations**.
- Do not weaken postconditions or invariants callers rely on.
- Do not turn a valid Parent operation into **always throwing** simply because Child lacks support.
- Preserve timing semantics, resource lifecycles, idempotency, or transactions if part of the contract.

A `CheckoutPreview` inheriting `bookStandardDelivery()` and overriding it to throw `"Preview cannot book"` is a clear signal: callers typed as `StandardDeliveryService` **are promised delivery booking**, which preview fails to provide.

By contrast, if `QuotePolicy` is an interface promising only `quoteFeeCents(request)`, both standard and express shipping policies can be valid implementations **provided they obey the same input rules, errors, and result types**.

### Composition Does Not Mean Abandoning Interfaces

A small interface remains very useful:

```ts
interface ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number;
}
```

Classes using this interface **do not have to inherit any concrete implementation**. They receive `ShippingFeePolicy` through their constructor and gain access only to the declared capability. In TypeScript, `implements` checks structure at compile time; interfaces are erased at runtime, so JSON inputs still need validation.

## 3. Case Study: Preview Screen Inherits Delivery-Booking Service

Suppose an e-commerce system has two needs:

1. **Checkout preview:** compute cart subtotal plus **estimated standard shipping fee**, without booking delivery.
2. **Delivery booking:** compute the same fee, then **call the carrier gateway** to create a real shipment.

Both use the same **standard fee policy**, yet differ in **side effects and lifecycle**. Preview may be called repeatedly as users edit their cart, whereas booking requires authorization, idempotency, persistence, and proper error controls in a real system.

### 3.1. Illustrative Rules and Assumptions

In this example:

- `weightGrams` must be a **positive safe integer**.
- `zone` accepts only `"LOCAL"` or `"REMOTE"`.
- Billable kilograms equal `Math.ceil(weightGrams / 1000)`.
- Base fee: **2,000 cents**; each started kg: **300 cents**.
- `REMOTE` zone adds **1,000 cents**.
- Each cart line has a non-negative integer unit price in cents and a positive integer quantity.
- Arithmetic rejects totals exceeding `Number.MAX_SAFE_INTEGER`; real applications also need currency constraints and business limits.
- **No** taxes, vouchers, discounts, multiple currencies, or historical pricing; this is a narrow example focused on inheritance relationships.

Quoting and booking **share a formula**, not permission to call the gateway. A checkout preview is not a delivery-booking service and should not depend on a carrier merely to reuse a formula.

### 3.2. Behavior Table to Preserve

| Scenario | Standard Shipping Fee | Preview Result When Subtotal Is 2,700 | Notes |
| --- | ---: | ---: | --- |
| `LOCAL`, 1,000 g | 2,300 cents | 5,000 cents | Exactly 1 started kg |
| `LOCAL`, 1,001 g | 2,600 cents | 5,300 cents | Rounds up to 2 kg |
| `REMOTE`, 1,001 g | 3,600 cents | 6,300 cents | Includes remote zone surcharge |
| `LOCAL`, 0 g | Error `Invalid shipping weight` | No result | Does not call gateway |
| Unknown zone at runtime | Error `Unsupported zone` | No result | Does not fall back automatically |
| Cart line with negative quantity | Fee not calculated | Error `Invalid cart line` | Cart validated before fee |
| Money addition exceeds safe integer range | Error `Amount exceeds safe integer range` | No result | Prevents precision loss |

These numbers are **independent expected outcomes** for tests. If a real policy uses different prices, change the spec and re-test; do not treat these hypothetical numbers as market rates.

## 4. Shared Types and Helpers in the Example

The following code blocks present **before/after versions** sharing the foundational types and functions below. In a real project, define/import them once and run only the active checkout/booking implementation.

```ts
type DeliveryZone = "LOCAL" | "REMOTE";

type ShippingRequest = Readonly<{
  weightGrams: number;
  zone: DeliveryZone;
}>;

type CartLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type BookingReceipt = Readonly<{
  trackingId: string;
  feeCents: number;
}>;

interface CarrierGateway {
  createBooking(request: ShippingRequest): Promise<string>;
}

function addSafeCents(left: number, right: number): number {
  const result = left + right;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Amount exceeds safe integer range");
  }
  return result;
}

function subtotalCents(lines: ReadonlyArray<CartLine>): number {
  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid cart line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Amount exceeds safe integer range");
    }

    subtotal = addSafeCents(subtotal, lineTotal);
  }

  return subtotal;
}
```

Here `subtotalCents` and `addSafeCents` are **pure functions requiring no object state**. They are shared across both versions to preserve behavior during comparison; **never** use them as an excuse to create a `BaseEverythingService` just to share helpers.

**Arithmetic note:** checking `Number.isSafeInteger` avoids many integer precision pitfalls, yet financial apps also need currency bounds, rounding rules, and proper types (e.g., integer minor units or decimals per contract). This lesson models only a hypothetical cents-based currency policy.

## 5. Before Refactoring: `extends` to Borrow One `protected` Method

### 5.1. Parent Class: Quotes Fee and Books Delivery

```ts
class StandardDeliveryService {
  constructor(
    protected readonly carrier: CarrierGateway
  ) {}

  protected quoteStandardFeeCents(
    request: ShippingRequest
  ): number {
    if (!Number.isSafeInteger(request.weightGrams)
        || request.weightGrams <= 0) {
      throw new Error("Invalid shipping weight");
    }

    if (request.zone !== "LOCAL"
        && request.zone !== "REMOTE") {
      throw new Error("Unsupported zone");
    }

    const startedKg = Math.ceil(request.weightGrams / 1_000);
    const zoneSurchargeCents =
      request.zone === "REMOTE" ? 1_000 : 0;

    const feeCents = 2_000
      + 300 * startedKg
      + zoneSurchargeCents;

    if (!Number.isSafeInteger(feeCents)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return feeCents;
  }

  async bookStandardDelivery(
    request: ShippingRequest
  ): Promise<BookingReceipt> {
    // Compute and validate fee before any I/O with carrier.
    const feeCents = this.quoteStandardFeeCents(request);
    const trackingId = await this.carrier.createBooking(request);

    return { trackingId, feeCents };
  }
}
```

For a standard delivery-booking service, `bookStandardDelivery()` makes sense. In the sample code, the gateway returns `trackingId` and the method returns a receipt. There is **no** retry, auth, transaction, idempotency, or booking persistence; production code must address those contracts.

The problem lies in **how another class reuses** `quoteStandardFeeCents`.

### 5.2. Subclass: Wants Only the Quote, Yet Inherits the Entire Booking API

```ts
class CheckoutPreviewBefore extends StandardDeliveryService {
  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    const subtotal = subtotalCents(lines);

    // The only part wanted from the parent class.
    const shipping = this.quoteStandardFeeCents(request);
    return addSafeCents(subtotal, shipping);
  }
}
```

Here `CheckoutPreviewBefore` must be constructed with a `CarrierGateway`, even though `quoteTotalCents` never calls the gateway. Worse, by inheriting the **public method**, a caller can invoke:

```ts
const preview = new CheckoutPreviewBefore(carrierGateway);

// Intended purpose:
preview.quoteTotalCents(cartLines, shippingRequest);

// Inherited API that violates preview semantics:
await preview.bookStandardDelivery(shippingRequest);
```

`carrierGateway`, `cartLines`, and `shippingRequest` are hypothetical caller-supplied dependencies/values, not a standalone snippet with pre-initialized variables. Notably, **TypeScript allows calling booking on preview** because that method was inherited.

### 5.3. Why Is This the Wrong Relationship?

| Aspect | What Happened Before Refactor | Risk |
| --- | --- | --- |
| **Identity** | `CheckoutPreviewBefore extends StandardDeliveryService` | Preview is treated as a delivery-booking service |
| **Public API** | Preview inherits `bookStandardDelivery` | Callers can trigger unintended I/O |
| **Dependencies** | Preview constructor requires `CarrierGateway` | Complex test/DI setup; coupling to infrastructure |
| **Reuse** | Needed only protected `quoteStandardFeeCents` | Partial reuse bought the entire inheritance contract |
| **Parent changes** | Carrier/booking flow changes | Preview can be impacted despite being unrelated |
| **Substitutability** | Code accepting StandardDeliveryService accepts Preview | Object semantics misled; callers may misuse it |
| **Testing** | Preview tests must supply a fake carrier | Extra setup for an uninvolved dependency |
| **Maintenance** | Future public methods added to parent | Preview automatically inherits new APIs |

**Not every subclass with an unused method is wrong.** Ask whether that method belongs to the subtype's contract. Here, a "preview screen" is not a "delivery-booking service," so inheriting booking behavior is inappropriate.

### 5.4. Counterexample: Overriding the Method to Hide Inheritance

```ts
class CheckoutPreviewWithRefusal extends StandardDeliveryService {
  override async bookStandardDelivery(
    _request: ShippingRequest
  ): Promise<BookingReceipt> {
    throw new Error("Preview cannot book delivery");
  }
}
```

If this substitutes for `StandardDeliveryService`, it makes an operation valid under the parent contract **always fail**. That is a strong **Refused Bequest/LSP violation** signal. Overriding to throw also fails to remove the constructor's carrier dependency or coupling to protected methods.

An exception may exist when the parent contract **explicitly allows** unsupported methods, though even then the parent abstraction may be overly wide and warrant splitting interfaces. **Do not patch a fundamentally wrong relationship with throwing overrides.**

## 6. After Refactoring: Sharing the Formula via Composition

We separate the **standard shipping fee policy** from the **booking operation**. Both checkout preview and booking use the same policy, while only booking requires the gateway.

### 6.1. Small Contract for the Fee Calculation Capability

```ts
interface ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number;
}

class StandardShippingFeePolicy implements ShippingFeePolicy {
  quoteFeeCents(request: ShippingRequest): number {
    if (!Number.isSafeInteger(request.weightGrams)
        || request.weightGrams <= 0) {
      throw new Error("Invalid shipping weight");
    }

    if (request.zone !== "LOCAL"
        && request.zone !== "REMOTE") {
      throw new Error("Unsupported zone");
    }

    const startedKg = Math.ceil(request.weightGrams / 1_000);
    const zoneSurchargeCents =
      request.zone === "REMOTE" ? 1_000 : 0;

    const feeCents = 2_000
      + 300 * startedKg
      + zoneSurchargeCents;

    if (!Number.isSafeInteger(feeCents)) {
      throw new Error("Amount exceeds safe integer range");
    }
    return feeCents;
  }
}
```

`ShippingFeePolicy` promises only a **pure capability**: computing a fee from a request. It does not promise booking, sending email, opening transactions, or knowing application state.

The calculation is moved **intact**, keeping validation order and exact outputs. In this document we show before and after code side by side, so the formula appears twice; **in production post-refactor code, only one authoritative implementation exists** in `StandardShippingFeePolicy`—never maintain two long-lived price sources.

### 6.2. Checkout Preview Uses Only the Capability It Needs

```ts
class CheckoutPreviewAfter {
  constructor(
    private readonly shippingFee: ShippingFeePolicy
  ) {}

  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    const subtotal = subtotalCents(lines);
    const shipping = this.shippingFee.quoteFeeCents(request);
    return addSafeCents(subtotal, shipping);
  }
}
```

`CheckoutPreviewAfter` **does not inherit** `StandardDeliveryService`, **does not know** `CarrierGateway`, and exposes no booking method. Its unit tests can pass a fake `ShippingFeePolicy` solely to verify total calculation.

**The goal of composition is not merely turning `extends` into a field.** We are reducing access, dependencies, and substitution obligations on preview while making the fee formula a **distinct shared responsibility**.

### 6.3. Booking Also Composes the Policy, Plus the Gateway

```ts
class StandardDeliveryBookingAfter {
  constructor(
    private readonly shippingFee: ShippingFeePolicy,
    private readonly carrier: CarrierGateway
  ) {}

  async bookStandardDelivery(
    request: ShippingRequest
  ): Promise<BookingReceipt> {
    const feeCents = this.shippingFee.quoteFeeCents(request);
    const trackingId = await this.carrier.createBooking(request);

    return { trackingId, feeCents };
  }
}
```

Two important decisions stand out:

- **Selective sharing:** `CheckoutPreviewAfter` and `StandardDeliveryBookingAfter` share `ShippingFeePolicy`; only booking receives the gateway.
- **No I/O pushed into the policy:** `StandardShippingFeePolicy` stays pure, so quoting can run without ever accidentally booking delivery.

Separating these responsibilities also distinguishes **domain calculation** from **application/integration workflow**. If real booking needs authorization, idempotency, transactions/outbox, or gateway error policies, those belong to the use case/adapter with dedicated tests.

### 6.4. Before/After Dependency Diagram

```mermaid
flowchart LR
  subgraph BEFORE["Before: Preview inherits full booking service"]
    C1["CheckoutPreviewBefore"] -- "extends" --> B1["StandardDeliveryService"]
    B1 --> F1["quoteStandardFeeCents"]
    B1 --> G1["CarrierGateway"]
    C1 -. "inherits unwanted bookStandardDelivery" .-> G1
  end
  subgraph AFTER["After: composes only needed capabilities"]
    C2["CheckoutPreviewAfter"] --> P["ShippingFeePolicy"]
    B2["StandardDeliveryBookingAfter"] --> P
    B2 --> G2["CarrierGateway"]
  end
```

In the after version, dependencies point toward **small abstractions**. Later, if a valid `ExpressShippingFeePolicy` arrives, both use cases can be wired with the needed policy at the composition root instead of adding subclasses onto an I/O-heavy service.

### 6.5. Post-Refactor Responsibility Matrix

| Component | Post-Refactor Responsibility | Should Not Do |
| --- | --- | --- |
| `StandardShippingFeePolicy` | Validate fee inputs, compute standard fee | Call gateway, know sessions, mutate cart |
| `CheckoutPreviewAfter` | Compute subtotal and add shipping fee | Create bookings, alter payment state |
| `StandardDeliveryBookingAfter` | Validate fee via policy, call gateway, return receipt | Act as a base class for every quote |
| `CarrierGateway` | Communicate with shipping carrier | Decide app-wide pricing outside its contract |
| `subtotalCents` | Validate cart lines and compute pure subtotal | Hold state or unneeded I/O |
| Composition root | Select and wire dependencies | Put mutable "current user" into a singleton policy |

A **stateless** calculation can also be a pure function instead of a class; a policy interface is used here to illustrate **substitutable sharing**. If the system has one stable formula and needs no injection, a pure function in the right module can be simpler than `StandardShippingFeePolicy`.

## 7. Verifying Before/After Behavior With Vitest

**The central concern after refactoring is the contract**, not line count. We must protect numbers, boundaries, errors, and I/O ordering, while proving preview **is no longer granted booking access** in its API.

### 7.1. Shared Fixtures and Fake Gateway

```ts
import { describe, expect, it } from "vitest";

const cart: ReadonlyArray<CartLine> = [
  { sku: "A", unitPriceCents: 1200, quantity: 2 },
  { sku: "B", unitPriceCents: 300, quantity: 1 }
];

const localWeight1000: ShippingRequest = {
  weightGrams: 1000,
  zone: "LOCAL"
};

const localWeight1001: ShippingRequest = {
  weightGrams: 1001,
  zone: "LOCAL"
};

const remoteWeight1001: ShippingRequest = {
  weightGrams: 1001,
  zone: "REMOTE"
};

function fakeGateway() {
  const calls: ShippingRequest[] = [];

  const carrier: CarrierGateway = {
    async createBooking(request) {
      calls.push({ ...request });
      return "TRACK-001";
    }
  };

  return { carrier, calls };
}
```

The cart has subtotal `1200×2 + 300 = 2700` cents, so 5000, 5300, and 6300 from the earlier table can all be verified independently.

### 7.2. Quoting Contract Tests With Concrete Values

```ts
describe("checkout total: inheritance vs composition", () => {
  it.each([
    { request: localWeight1000, expected: 5000 },
    { request: localWeight1001, expected: 5300 },
    { request: remoteWeight1001, expected: 6300 }
  ])("preserves result for $request.zone, $request.weightGrams g", ({
    request, expected
  }) => {
    const oldGateway = fakeGateway();
    const before = new CheckoutPreviewBefore(oldGateway.carrier);
    const after = new CheckoutPreviewAfter(
      new StandardShippingFeePolicy()
    );

    expect(before.quoteTotalCents(cart, request)).toBe(expected);
    expect(after.quoteTotalCents(cart, request)).toBe(expected);

    // Quoting must never call the gateway.
    expect(oldGateway.calls).toEqual([]);
  });

  it("invalid cart line fails before calculating shipping fee", () => {
    const after = new CheckoutPreviewAfter(
      new StandardShippingFeePolicy()
    );

    const badCart: CartLine[] = [
      { sku: "A", unitPriceCents: 100, quantity: 0 }
    ];

    expect(() => after.quoteTotalCents(
      badCart,
      localWeight1000
    )).toThrow("Invalid cart line");
  });

  it.each([0, -1, 1.5, Number.NaN])(
    "rejects invalid weight %s",
    weightGrams => {
      const invalidRequest: ShippingRequest = {
        ...localWeight1000,
        weightGrams
      };
      const fee = new StandardShippingFeePolicy();

      expect(() => fee.quoteFeeCents(invalidRequest))
        .toThrow("Invalid shipping weight");
    }
  );
});
```

This is a **characterization/regression test** with expected values derived from the rules, rather than solely comparing `before === after`. Testing against independent expected values matters because a shared bug in both implementations will not disguise wrong numbers as "passing."

### 7.3. Testing Unknown Zone Values at Runtime

```ts
it("does not fall back when zone is outside union at runtime", () => {
  // Intentional cast to simulate JSON/JavaScript data
  // unchecked by TypeScript at runtime.
  const unknown = {
    weightGrams: 1000,
    zone: "INTERPLANETARY"
  } as unknown as ShippingRequest;

  const policy = new StandardShippingFeePolicy();

  expect(() => policy.quoteFeeCents(unknown))
    .toThrow("Unsupported zone");
});
```

**Do not** use casts like this to bypass validation in production. Data arriving from HTTP, queues, or storage must be parsed/validated at appropriate boundaries even when typed as a union.

### 7.4. Before/After Booking Tests Under the Same Contract

```ts
describe("standard delivery booking compatibility", () => {
  it("creates one booking and returns the same fee", async () => {
    const oldFake = fakeGateway();
    const newFake = fakeGateway();

    const before = new StandardDeliveryService(oldFake.carrier);
    const after = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      newFake.carrier
    );

    const expected: BookingReceipt = {
      trackingId: "TRACK-001",
      feeCents: 3600
    };

    await expect(before.bookStandardDelivery(remoteWeight1001))
      .resolves.toEqual(expected);
    await expect(after.bookStandardDelivery(remoteWeight1001))
      .resolves.toEqual(expected);

    expect(oldFake.calls).toEqual([remoteWeight1001]);
    expect(newFake.calls).toEqual([remoteWeight1001]);
  });

  it("validation fails before carrier I/O", async () => {
    const fake = fakeGateway();
    const booking = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      fake.carrier
    );

    await expect(booking.bookStandardDelivery({
      zone: "LOCAL", weightGrams: 0
    })).rejects.toThrow("Invalid shipping weight");

    expect(fake.calls).toEqual([]);
  });

  it("gateway errors propagate without fabricating a receipt", async () => {
    const carrier: CarrierGateway = {
      async createBooking() {
        throw new Error("Carrier unavailable");
      }
    };

    const booking = new StandardDeliveryBookingAfter(
      new StandardShippingFeePolicy(),
      carrier
    );

    await expect(booking.bookStandardDelivery(localWeight1000))
      .rejects.toThrow("Carrier unavailable");
  });
});
```

Booking tests protect **calculating fees before I/O**, invoking the gateway on valid requests, and propagating errors. If the real system persists an order before/after calling the carrier, add tests for transactions, idempotency, retries, and call counts per real contract. The example alone does not prevent duplicate bookings on timeout.

### 7.5. Testing That Preview Depends Only on Policy Without Carrier

```ts
it("checkout preview accepts pure policy without needing gateway", () => {
  const calls: ShippingRequest[] = [];

  const fixedFee: ShippingFeePolicy = {
    quoteFeeCents(request) {
      calls.push({ ...request });
      return 777;
    }
  };

  const preview = new CheckoutPreviewAfter(fixedFee);

  expect(preview.quoteTotalCents(cart, localWeight1000)).toBe(3477);
  expect(calls).toEqual([localWeight1000]);
});
```

This proves the preview constructor requires only `ShippingFeePolicy`; it **cannot place bookings** through its declared class API. You can also add a compile-time type check when supported:

```ts
type CheckoutExposesBooking =
  "bookStandardDelivery" extends keyof CheckoutPreviewAfter
    ? true
    : false;

const expectedNoBooking: CheckoutExposesBooking = false;
```

This is a **type-surface check**, not a security test. TypeScript's structural type system and JavaScript runtime do not replace authorization. The test's value lies in clarifying **the dependencies and methods granted to callers**.

### 7.6. Two Tests That Create a False Sense of Safety

- A test calling only `new CheckoutPreviewBefore(fakeCarrier)` and `quoteTotalCents()` misses the extra booking API; you must **review APIs/types and callers**.
- Testing `after.quoteTotalCents()` with a fake policy returning 777 proves composition wiring, **not that the real fee formula is right**; hence `StandardShippingFeePolicy` needs independent rate-table and boundary tests.

A solid test suite covers **collaborator contracts**, **consumer class contracts**, and **integration paths**. Never rely on a single test to claim all responsibilities are cleanly separated.

## 8. Which Public API Changes Must Be Managed?

In the example, `CheckoutPreviewBefore` took `CarrierGateway` in its constructor and inherited `bookStandardDelivery()`. After refactoring, `CheckoutPreviewAfter` takes `ShippingFeePolicy` and **no longer has** the booking method.

That is an **intentional public API change**, even though `quoteTotalCents` keeps its signature. Inside an internal app controlling all callers, updating injection sites may be straightforward. In a published SDK/package, changing constructors or removing inherited methods can **break** external consumers.

### Compatibility Inventory

| Change Point | Risk | Mitigation |
| --- | --- | --- |
| Constructor changes from Gateway to Policy | Composition root and old tests fail to compile | Migrate wiring deliberately, add adapter if needed |
| Removal of inherited `bookStandardDelivery` on Preview | External callers relying on old behavior break | Inventory callers; if booking is genuinely needed, move them to booking service |
| Published parent public API | Breaking change across package boundary | Deprecation/versioning and contract tests |
| Changes to quote errors/boundary conditions | Fails behavior preservation | Characterization tests, concrete amount checks |
| Reordered fee calc vs carrier call | Side effects may change | Trace and error tests; keep validation before I/O |
| Changed object lifetime or scope | Leaked state, stale cache, or races | DI scope review, concurrency tests when needed |
| Serialization changes | Clients reading JSON break | Keep DTOs/mappers at boundaries |
| Per-tenant/versioned policies added | Wrong rates across requests | Pass context/version in scope, avoid mutable globals |

### Compatibility Adapter Only When Truly Needed

An adapter class can **preserve old signatures** during migration, yet should not keep an unused carrier dependency forever solely to satisfy an old constructor. When legacy consumers exist, consider a facade accepting the gateway **strictly to support a published transition contract**, or keep the old class while migrating callers one by one.

Example of an adapter preserving only the **old quoting API**, without keeping the misassigned booking power:

```ts
class LegacyCheckoutQuoteAdapter {
  private readonly preview = new CheckoutPreviewAfter(
    new StandardShippingFeePolicy()
  );

  quoteTotalCents(
    lines: ReadonlyArray<CartLine>,
    request: ShippingRequest
  ): number {
    return this.preview.quoteTotalCents(lines, request);
  }
}
```

**Warning:** this adapter is not a drop-in replacement for the `CheckoutPreviewBefore(carrier)` constructor or the inherited booking method. If real consumers depend on those signatures, plan dedicated migration and testing. **Never claim full compatibility** just because an adapter shares one method name.

## 9. What Must Not Accidentally Change When Switching to Composition?

### 9.1. Errors and Validation Ordering

In the sample case, `quoteTotalCents` computes subtotal before shipping fee. With both invalid cart quantity and invalid weight, the first error is `Invalid cart line`. If refactoring swaps the order to compute fee before subtotal, visible errors change; when a policy performs I/O, call counts can change too.

Verify:

```text
Before: subtotal(lines) -> fee(request) -> addSafeCents
After:  subtotal(lines) -> fee(request) -> addSafeCents

Booking:
Before: fee(request) -> carrier.createBooking(request) -> receipt
After:  fee(request) -> carrier.createBooking(request) -> receipt
```

Equivalence must be **tested**, not inferred from glancing at identical formulas.

### 9.2. Scope and State of Collaborators

If the old fee policy was a stateless method on the parent, the new implementation can be **shared as a stateless dependency**. Yet if it stores mutable `currentTenantId` on a singleton, two concurrent requests can get the wrong policy. Pass tenant/pricing context into methods, capture the right version snapshot, or configure proper DI scopes.

An injected collaborator is not automatically **concurrency-safe**. Check:

- Does the policy hold mutable state or caches?
- Do cache keys include zone, weight, tenant, and policy version?
- Should pricing use live rates or the order's locked-in rate?
- Can two requests call the same instance and mutate fields?
- Is resource cleanup needed after a request/job?

### 9.3. Pricing Policy Responsibility Is Not Authorization

`StandardShippingFeePolicy` only calculates fees. It **does not check** whether the user is authorized to book delivery, validate address legality, or record ledger charges. Keeping the gateway out of Checkout improves API scope, yet **does not replace** auth/authz at the application boundary.

### 9.4. Do Not Split Parent State Across Multiple Objects Without an Owner

If the old parent held mutable `discount`, `zone`, or counters shared across methods, splitting into two collaborators can create **two unsynchronized copies**. Before applying Replace Inheritance with Delegation, determine:

- Which field is the **source of truth**?
- Which invariants require atomic updates?
- Do any callers hold references to the parent or protected state?
- Do the new objects share the same lifetime as the old object?
- When one collaborator updates a value, is the other notified under contract?

In the sample case, the pure fee policy has no state, making extraction smooth. Do not generalize that smoothness to stateful inheritance trees.

### 9.5. Substitution Conditions and Strategy Contracts

Adding `ExpressShippingFeePolicy` implementing `ShippingFeePolicy` does not mean every scenario swaps automatically. Both implementations must agree on `ShippingRequest`, currency, units, rounding, and errors while differing in formula. Distinguish:

- **Same interface:** callers request fees through one consistent contract.
- **Same output:** not required—Express can cost more than Standard.
- **Same side effects:** `ShippingFeePolicy`'s contract here is pure, so an implementation calling the gateway unexpectedly is a bug.
- **Same availability:** not necessarily; a policy may return a meaningful error for unsupported zones if the contract permits.

**Composition enables selective polymorphism**, yet stays safe only when the abstraction is precise enough for all implementations to uphold the contract.

## 10. Options Beyond Replace Inheritance with Delegation

There is no one-size-fits-all formula. Choose by how responsibilities differ:

| Situation | Candidate | When Appropriate |
| --- | --- | --- |
| Reusing a small stateless calculation | **Extract Function** | No object, lifecycle, or injection needed |
| Need multiple swappable fee algorithms | **Strategy/Policy + Composition** | Callers depend solely on the fee interface |
| Need logging/metrics around a capability | **Decorator** | Decorator keeps the same contract without weakening invariants |
| Need behavior and state reuse without an is-a relationship | **Composition with state-owning collaborator** | Clear owner, no duplicated mutable state |
| Base class is already a stable abstraction | **Keep inheritance** | LSP and invariants are proven |
| A base class mixes unrelated capabilities | **Split interfaces + Extract Class** | Shrinks API surface, one reason to change per part |
| Subtypes differ only in small configuration | **Parameter object/Policy configuration** | Data differences can be declared explicitly |
| Subtypes differ in major workflows | **Strategy or State machine** | Distinct behaviors and transitions modeled clearly |
| One class merely forwards dozens of methods to a collaborator | Beware **Middle Man** | Hand the narrow interface directly to callers if sensible |
| Callers drill deep through collaborators | Beware **Message Chains** | Hide Delegate makes sense at proper boundaries |

### How Composition and Decorator Differ

- **Composition:** `CheckoutPreviewAfter` uses `ShippingFeePolicy` to perform part of its job; Checkout is **not** a ShippingFeePolicy.
- **Decorator:** an `InstrumentedShippingFeePolicy` can implement **`ShippingFeePolicy` itself** and wrap another implementation to record timing/metrics, provided it keeps the pure contract and avoids leaking sensitive data.

A decorator must also avoid adding unexpected side effects or changing errors/units. **Pattern names cannot substitute for tests.**

## 11. When Should Inheritance Still Be Kept?

The maxim "favor composition over inheritance" is a **heuristic**, not a ban on `extends`. Inheritance can fit when:

1. There is a **genuine is-a relationship** in domain and contract, not just shared code.
2. The parent defines a **stable abstraction** with clear invariants and extension points.
3. Subclasses **do not refuse** the parent's public capabilities.
4. Callers can use subclasses via the parent type without writing `if (instanceof SpecialChild)` to avoid errors.
5. Parent implementation edits are governed by contract tests across subtypes.
6. There is no **protected mutable state** and ambiguous hook order making parent edits break subclasses unpredictably.
7. Expressive/contractual benefits outweigh coupling costs.

### Example of One Interface With Healthy Multiple Implementations

```ts
interface FeeQuote {
  quoteFeeCents(request: ShippingRequest): number;
}

class FlatFeeQuote implements FeeQuote {
  constructor(private readonly fixedFeeCents: number) {}

  quoteFeeCents(_request: ShippingRequest): number {
    return this.fixedFeeCents;
  }
}
```

`FlatFeeQuote` implements an interface **without inheriting implementation**. This is a **structural example**: a real flat-fee policy must define validation, fee bounds, and supported zones; this snippet alone cannot drop directly into every `StandardShippingFeePolicy` use case. It shows that **polymorphism via contract** does not require subclasses to inherit methods from another service.

Class inheritance remains suitable when frameworks or domains supply a tight base contract; evaluate by **substitutability and testing**, not syntactic preference.

## 12. Signs of Overusing Composition After Fixing Inheritance

Switching to composition is a first step, yet the resulting design can still deteriorate:

### 12.1. A Class Forwarding Dozens of Methods

```ts
class ShippingFacade {
  constructor(private readonly delegate: ShippingFeePolicy) {}

  quoteFeeCents(request: ShippingRequest): number {
    return this.delegate.quoteFeeCents(request);
  }
}
```

This method can be worth keeping as a stable API, yet if a class consists of dozens of such wrappers when callers could simply depend on `ShippingFeePolicy`, it may be a new **Middle Man**. Do not replace a heavy base class with pointless delegation layers everywhere.

### 12.2. Callers Forced to Traverse Too Many Dependencies

`checkout.getShipping().getPolicy().getCalculator().quote(request)` creates **Message Chains**. If callers truly only need `checkout.quoteTotalCents(lines, request)`, keep a meaningful API on Checkout instead of forcing callers to navigate the object graph.

### 12.3. An "Everything Capability" Interface

```ts
interface EverythingShippingService {
  quoteFeeCents(request: ShippingRequest): number;
  book(request: ShippingRequest): Promise<BookingReceipt>;
  cancel(trackingId: string): Promise<void>;
  emailReceipt(trackingId: string): Promise<void>;
}
```

Injecting such an interface into checkout preview still grants **unrelated permissions** to the caller. That merely shifts the problem from inheritance to a **fat interface**. Split `ShippingFeePolicy`, `CarrierGateway`, or use cases by real responsibility.

### 12.4. Injection Secretly Mutates Policy Mid-Request

A mutable singleton `CurrentShippingPolicy` can flip between tenant A and tenant B, causing checkout to use the wrong rates. Wire policies at the composition root or pass explicit context; never introduce new Global Data while eliminating inheritance.

### 12.5. Using Composition to Mask an Existing Bug

If the old formula had a bug at 1,001 grams, moving the code verbatim into a policy keeps the bug; changing the formula opportunistically while moving makes it unclear whether test failures come from Move Method or a business fix. Separate **behavior-preserving refactoring** from **intentional rule fixes**, recording independent expectations.

### 12.6. Runtime-Only Policies Without Adequate Tests

The compiler verifies a policy implements `quoteFeeCents`, not remote-zone fees, rounding, overflow, or error order. Vitest and contract/integration tests remain essential; an interface is not a full business specification.

## 13. Step-by-Step Refactoring Process

```mermaid
flowchart TD
    A["Spot subclass borrowing a few parent methods"] --> B["Inventory extra APIs, protected state, callers"]
    B --> C["Determine real is-a vs mere uses-a"]
    C --> D{"Does subclass uphold Parent's contract?"}
    D -- "Yes, stable relationship" --> E["Consider keeping inheritance and LSP tests"]
    D -- "No / reuse only" --> F["Isolate behavior to share"]
    F --> G["Lock outputs, errors, side-effect order"]
    G --> H["Extract narrow-API policy/collaborator"]
    H --> I["Switch use cases to composition"]
    I --> J["Test fee, preview, booking, API, and scope"]
    J --> K{"Preserves contract and reduces coupling?"}
    K -- "No" --> L["Revisit owner, lifetime, and abstraction"]
    L --> H
    K -- "Yes" --> M["Migrate callers, drop unneeded inheritance on schedule"]
```

### Step 1 — List What the Subclass Actually Uses

Find called inherited methods, public methods meaningless on Child, `protected` fields, constructor dependencies, overridden hooks, and `super` calls. Mark everything Parent users might expect from Child. **Do not rely on class names alone.**

### Step 2 — Verify the Reason for Inheritance

Ask: "Is checkout preview a delivery-booking service?"; "Does anything accepting `StandardDeliveryService` get passed `CheckoutPreviewBefore`?"; "Does the subclass override methods to throw or no-op?". If only formula reuse is needed, composition is a strong candidate.

### Step 3 — Write a Contract Table and Baseline Tests

Record formulas, cutoffs, boundary values, currency/units, errors, validation order, I/O counts, and serialization. For booking, record **compute fee before calling gateway**, receipt outputs, and error paths. Test concrete numbers rather than only comparing old vs new implementations.

### Step 4 — Extract Behavior Into the Right Owner

Use `Extract Function` for pure formulas or `Extract Class/Policy` when multiple implementations or lifecycles exist. Here, `StandardShippingFeePolicy` owns the calculation and `ShippingFeePolicy` declares only the one needed method.

### Step 5 — Replace `extends` With Collaborators

Have `CheckoutPreviewAfter` take `ShippingFeePolicy` instead of CarrierGateway. Have `StandardDeliveryBookingAfter` take **both policy and gateway**. Do not expose booking on preview; do not let the policy know the carrier.

### Step 6 — Verify No Hidden Obligations Changed

Compare validation order, outputs, exceptions, gateway call counts, overflow handling, and types/APIs. Review dependency lifetimes, state, transactions, and access permissions. If public constructors or inherited APIs changed, plan migration/deprecation.

### Step 7 — Migrate Real Callers Incrementally

Update the composition root, controllers/use cases, and tests. For public libraries, avoid abruptly removing `extends` or old methods before consumers migrate. Keep an adapter with a **sufficient contract**, set a sunset target, then remove leftovers.

### Step 8 — Test Future Change Scenarios

- Change Standard's per-kg rate: edit **one policy**, or still touch both preview and booking?
- Add a new carrier: must checkout preview alter its constructor?
- Add an Express algorithm: introduce a new Strategy, or add more overrides onto an inheritance tree?
- Change booking persistence: is the fee policy affected?
- A request needs an old policy version: where is the authoritative snapshot held?

Good design ensures **independent reasons to change do not force unrelated classes to change together**.

## 14. Integration Checks Where Unit Tests Are Not Enough

### 14.1. Booking Transactions, Retries, and Idempotency

In the example, `bookStandardDelivery` calls the gateway once. Real systems can time out after the carrier created the booking but before the response returns. Retrying without an idempotency key can create **duplicate bookings**. Moving the fee formula to a policy does not solve this.

Verify where you manage:

- Idempotency keys or stable booking references.
- Retryable errors, backoff, deadlines, and cancellation.
- Transactions/compensation when both writing DB and calling carrier.
- Events/outbox when downstream notifications are needed after booking.
- Whether events or finalized fee states require snapshots/versions.

**Do not blindly add retries to `StandardShippingFeePolicy`** since fee calculation is pure behavior, not an external operation that can time out.

### 14.2. Identity, Caching, and Policy Versions

If the old parent held a mutable `protected currentRateTable` instance, subclasses might have shared that table by reference. When splitting into injected policies, instance counts and lifetimes can change. Check cache keys, refresh rules, and how "active pricing" is chosen. Never let finalized orders recompute from current rate tables if the contract requires historical rates.

### 14.3. Public Subtypes and Plugin Extension Points

An external package might write `class PartnerPreview extends CheckoutPreviewBefore` or override `quoteStandardFeeCents`. Dropping inheritance breaks those extension points even when internal code compiles. Inventory consumers, check language-specific source/binary compatibility, write migration guides, and run contract tests if a public ecosystem exists.

### 14.4. Performance When Adding Collaborators

Composition often introduces an extra object or delegation call; many applications see negligible impact compared to I/O. Still, never claim composition is **always faster** or **always slower** than inheritance. On hot paths, profile and benchmark under realistic load. Do not sacrifice sound boundaries for unrepresentative microbenchmarks.

### 14.5. Security and Permission Scope

A class not inheriting `book` has a **narrower API**, reducing accidental misuse in typechecked code. Yet it is not a security boundary: booking routes/APIs still require authentication/authorization, tenant checks, and rate limiting. JavaScript runtime is not enforced by TypeScript interfaces.

## 15. Evidence and Metrics Supporting Decisions

| Signal | Helps Detect | Insufficient to Conclude |
| --- | --- | --- |
| Inherited methods unused in Child | Refused Bequest | Every unused method is wrong |
| Overrides only throwing/no-oping | LSP risk | Every override is invalid |
| Constructor dependencies unneeded for use case | Unnecessary coupling | A dependency may serve a hidden contract |
| `protected` fields mutated directly by Child | Fragile Base Class and hard-to-track mutation | Protected state is always wrong |
| Preview tests forced to construct a gateway | Testability and extra dependencies | Having many mocks is always bad |
| Files touched when editing Standard fee | Shotgun Surgery from wrong-owner reuse | Every multi-layer change is unreasonable |
| Public APIs mismatching Child's identity | Misuse risk | Even 1 method guarantees a production bug |
| Bugs where parent edits break subclasses | Evidence of inheritance coupling | Cause may simply be missing contract tests |
| LSP/behavioral contract tests across subtypes | Level of substitutability protection | Tests cover all consumers |
| Collaborator count after switching to composition | Cost of new structure | More objects are always better |

Do not use a KPI of **"how many `extends` were deleted."** Success means **callers receive the exact capabilities needed, boundaries make sense, errors and side effects match contracts, and independent changes are not chained together by one inheritance tree**.

## 16. Practice Exercises

### Exercise A — Is-a or Uses-a?

`CheckoutPreview extends StandardDeliveryService` to reuse `quoteStandardFeeCents`, while also inheriting `bookStandardDelivery`. Explain why this is an Inappropriate Inheritance candidate and propose a new relationship.

*Hint:* Preview **uses a fee policy**, not a booking service. Extract `ShippingFeePolicy`, inject into preview and booking; only booking holds CarrierGateway.

### Exercise B — Throwing Override

A subclass overrides `book()` with `throw "Not supported"` to prevent calls. If `book()` is part of Parent's contract, what happens when callers accept Parent's type?

*Hint:* Callers can pass the subclass as Parent and receive an unexpected error. Revisit the abstraction, split interfaces, or compose; do not just add throwing overrides to dodge calls.

### Exercise C — Preserving Validation Order

The old version computes subtotal before shipping fee. The new version calls policy before subtotal. A cart has quantity 0 and weight 0. Which error might each throw and why does it matter?

*Hint:* Old version throws `Invalid cart line`; new version may throw `Invalid shipping weight`. That is an observable behavioral change, not just structural. Test double-error cases if order is contracted.

### Exercise D — Exact Price at Weight Boundaries

A developer replaces `Math.ceil(weightGrams / 1000)` with `Math.round(...)` while extracting the policy. Tests at 1000 g still pass. What tests are missing?

*Hint:* Test 1001 g LOCAL and REMOTE with expected 2600/3600 cents, weights ≤ 0/fractional, and overflow if specified.

### Exercise E — Missing Booking Method Does Not Mean Security

After composition, `CheckoutPreviewAfter` lacks `bookStandardDelivery`. Can authorization be dropped from the booking API because "preview can no longer call it"?

*Hint:* No. API boundaries still require authentication/authorization. TypeScript limits compile-time surface, not security enforcement.

### Exercise F — When a Pure Function Suffices

A team has only one fixed fee formula and needs no policy switching or fake injection. Must they create a `ShippingFeePolicy` interface and three classes?

*Hint:* Not necessarily. A pure function `calculateStandardFeeCents(request)` in an appropriate module may be clearer. Choose abstractions around real change needs rather than applying Strategy out of habit.

### Exercise G — When Is Inheritance Still Reasonable?

A framework provides a base class representing `CommandHandler` with a clear lifecycle and error contract; subclasses implement specific commands and pass substitutability tests. Must inheritance be removed?

*Hint:* No. If is-a, invariants, extension points, and contracts hold, inheritance can be sound. Evaluate protected-state coupling and change cost instead of banning syntax.

### Exercise H — Duplicated State After Splitting

The old base held `protected currentDiscount` read/written by several methods. After splitting into two collaborators, each holds its own `currentDiscount` copy and occasionally disagrees. How can this be resolved?

*Hint:* Establish a single owner/source of truth, immutability, and lifecycle; pass immutable values/context or inject a controlled state-managing component, testing mutation/transaction paths. Poor composition can also create Mutable Data.

### Exercise I — Overly Broad Interface

A team drops inheritance yet injects `EverythingShippingService` (`quote`, `book`, `cancel`, `refund`) into CheckoutPreview. Is that a sufficient improvement?

*Hint:* Not yet. It still grants unneeded capabilities. Split interfaces around caller needs, such as `ShippingFeePolicy` with only `quoteFeeCents`.

### Exercise J — Public API and Out-of-Repo Consumers

A published library exposes `CheckoutPreviewBefore` with a `CarrierGateway` constructor and inherited `bookStandardDelivery`. The team wants to swap in `CheckoutPreviewAfter` immediately in a minor version. What must be considered?

*Hint:* Public contracts, extension points, semver/versioning, deprecation, migration, and consumer tests. Never assume "no internal references" justifies removing methods.

### Exercise K — Wrong Owner of Pricing Policy

A requirement calls for pricing by tenant, order date, and policy version. The team puts mutable `currentTenantId` onto a singleton `StandardShippingFeePolicy` so callers avoid passing context. What risks arise?

*Hint:* Global Data and cross-request races, plus non-deterministic snapshot pricing. Pass policy data/versions explicitly and review lifecycle, cache keys, and concurrency tests if needed.

### Review Card: Replacing Inheritance With Composition

```text
Candidate:               CheckoutPreviewBefore extends StandardDeliveryService
Real inheritance motive: Wanted to reuse quoteStandardFeeCents()
Is-a relationship?:      No; preview is not a booking service
Extra public API:        bookStandardDelivery()
Extra dependency:        CarrierGateway in preview
Protected state/method:  quoteStandardFeeCents() in parent
Behavior to share:       Standard shipping fee from weight + zone
New owner:               StandardShippingFeePolicy
New contract:            ShippingFeePolicy.quoteFeeCents(request)
Preview use case:        subtotal + shipping fee; never calls gateway
Booking use case:        compute fee first, then create booking
Test checkpoints:        1000/1001 g, LOCAL/REMOTE, invalid inputs
Error contract:          Invalid cart line / weight / zone / range
I/O:                     Preview does no I/O; Booking calls gateway once
API risk:                Constructor and inherited methods change
Long-term risk:          Policy versions, tenant scope, idempotency
Do not do:               Do not stuff booking into fee policy
Success criteria:        Selective reuse, role-accurate API, tests PASS
```

## Key Takeaways

**Replace inheritance with object composition when a subclass only wants to reuse a capability and is not truly a kind of the parent class.** Inspect the **is-a** relationship, substitution promises, and the APIs/dependencies/`protected` state the subclass inherits. Extract shared behavior under the right owner into **pure functions or narrow collaborators/interfaces**, and inject them only into classes that truly need them. In our example, checkout preview and booking share **`ShippingFeePolicy`**, while only booking knows **`CarrierGateway`**. Never replace every `extends` with pointless classes, and never let composition breed Middle Man, Message Chains, mutable global state, or fat interfaces. Protect the change with **independent expected-value tests, boundary conditions, errors, I/O ordering, API permissions, and compatibility checks**, then verify reduced coupling against real change scenarios. A good refactoring ensures **each class receives only the capabilities it needs, contracts stay clear, and observable behavior remains intact**.

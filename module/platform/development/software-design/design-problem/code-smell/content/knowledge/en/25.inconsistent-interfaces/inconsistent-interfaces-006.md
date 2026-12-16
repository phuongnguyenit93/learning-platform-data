# Merging Shared Parts After Clarifying Semantic Differences

Two providers may both answer the question "how much does it cost to ship this order?", yet one returns a **firm committed price**, while the other returns only an **estimate excluding customs duties**. If an application normalizes both behind a single `getShippingFee(): number` function, screens become syntactically easier to call, yet may display an estimate as a final price and allow order confirmation under invalid terms.

This is a recurring problem when addressing **Inconsistent Interfaces**. Some differences are merely method names or data representations; others express **two non-equivalent contracts**. Refactoring should only unify the genuinely shared parts **after** semantics are understood, rather than forcing every implementation into one lookalike signature template.

This lesson belongs to the **Inconsistent Interfaces** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains you to recognize code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them using context, tests, and metrics, and select fitting refactorings rather than mechanical edits. Core focus of this lesson:

> **Good interface unification reduces the implementation-specific knowledge callers must carry while preserving meaningful differences in results, guarantees, errors, timing, and execution capabilities. A syntactically uniform API that hides semantic differences can be more dangerous than the original differing APIs.**

The goal is not "every adapter must have the same number of methods." The goal is **consumers receive an accurate, testable contract without having to guess each provider's behavior**.

## 1. Inconsistent Interfaces: At Which Layers Do Things Match or Differ?

A system can perform the same job through multiple APIs with differing names, inputs, or contracts:

~~~ts
// Example API names; do not yet reflect full contracts:
domesticCarrier.quoteDomestic({ zip, massGrams });
globalCarrier.estimateWorldwide({
  postal_code: zip,
  billable_weight_kg: massKg,
});
~~~

Two different names are not automatically a code smell. The words `quote` and `estimate` can highlight **different levels of certainty**. Conversely, two methods both named `getQuote` still cannot substitute for one another if one returns a firm price and the other returns an approximate price.

### 1.1. Three Layers of Differences to Separate

| Layer | Example | How Can They Be Unified? |
| --- | --- | --- |
| **Syntactic differences** | `postalCode` vs. `zip`, `getById` vs. `find` | Unified naming/contract or adapter |
| **Representational differences** | Grams vs. kilograms; epoch milliseconds vs. ISO date; nested vs. flat data | Unit conversion, data mapping, validation |
| **Semantic differences** | Committed price vs. estimated price; authorization vs. capture; unsupported vs. network error | Preserve differences in types/results, capabilities, and workflows |

Renaming `estimateWorldwide` to `getQuote` only solves the first layer. If it still returns an estimated price while the result type claims `finalTotal`, we have **lost business truth**.

### 1.2. Signals Worth Investigating in the Codebase

- Callers contain repeated `if (provider === "A")` and `switch` branches to map data manually.
- Different teams wrap the same SDK differently, causing inconsistent error and currency handling.
- Changing one provider forces edits across controllers, UI, batch jobs, services, and integration tests.
- Methods sharing the same purpose pass `null`, `undefined`, throw exceptions, or return error codes under conflicting conventions.
- The same word "success" means *request accepted* in one place and *fully completed* in another.
- A shared interface accumulates `supportsX` flags, optional parameters, or `any` to mask differing capabilities.
- Consumers must import SDK types just to read a business value.

**Do not diagnose solely by counting differently named methods.** Examine caller coupling, bug-fix history, reasons to change, and runtime semantics.

## 2. Unifying the Shared Part Differs from Forcing Identical Behavior

Two implementations can share:

1. **Shared input:** delivery request with zone, postal code, and weight.
2. **Shared query intent:** attempt to obtain a shipping quote for a valid request.
3. **Shared display info:** provider, quote ID, currency, estimated delivery window.
4. **Definable shared errors/capabilities:** unsupported route, invalid input, temporary service error.

Yet still differ in:

- **Commitment level:** whether the quote can finalize a transaction or is informational only.
- **Cost scope:** which fees are included and which remain unknown.
- **Validity window:** when it expires and whether the price can change.
- **Supported shipping modes:** domestic, international, oversized freight.
- **Error and retry policy:** timeouts do not mean service unavailability.

Good design **unifies the first four parts if they are genuinely equivalent**, and expresses the remaining differences through explicit types and usage conditions.

### 2.1. A Contract Comparison Table Before Writing Interfaces

Suppose there are two fictional providers:

| Property | LocalFast | GlobalShip | Design Decision |
| --- | --- | --- | --- |
| Coverage | Domestic delivery | International delivery | `not_supported` has clear meaning |
| Weight input | Integer grams | Billable kilograms, rounded up to **whole kg** | Each adapter converts per its provider contract |
| Money result | `totalCents` including surcharges within quote scope | `baseCents + fuelSurchargeCents`, **excluding customs** | Do not merge both into `finalTotalCents` |
| Certainty level | Firm committed price until expiry | Estimated price, not a final payment commitment | `kind: "firm" \| "estimate"` |
| Expiry | ISO timestamp | Unix epoch milliseconds | Normalize to `expiresAtMs` |
| Delivery time | Single estimated business-day count | Earliest/latest business-day range | Normalize to `min/max` range without inventing an "exact day" |
| Reference ID | `reference` | `quoteRef` | Normalize to `quoteId` |
| Route not supported | LocalFast does not serve international | GlobalShip does not serve domestic | Result distinguishes "not supported" |
| Timeout | Promise rejects | Promise rejects | Never turn timeout into `0` fee or `not_supported` |

These are **specific assumptions for this example**, not specs of real-world carriers. In real projects, verify the table against provider contracts, sample payloads, business owners, and existing tests.

### 2.2. Shared Properties Do Not Imply Arbitrary Substitutability

If `LocalFast` only serves domestic and `GlobalShip` only serves international, both can implement a **quote lookup** operation, yet callers must not assume **every provider serves every route**.

If a function needs *a quote usable for confirming an order*, it cannot accept an `estimate` result and treat it like `firm`. The contract must specify which cases are eligible and how callers react when information is insufficient.

## 3. Semantic Questions to Answer Before Merging

### 3.1. Do Inputs Mean the Same Thing?

One API takes `weightGrams`; another takes `billable_weight_kg`. Converting units may require **billing-rule rounding**, not just dividing by 1,000 and keeping decimals.

~~~ts
// If Carrier B requires whole kilograms rounded up:
const billableWeightKg = Math.ceil(weightGrams / 1_000);
~~~

For 1,001 grams, `billableWeightKg` is 2, not 1.001. If a provider rounds in **0.5 kg** increments, the snippet above is wrong; follow the real provider contract.

Similarly, `priceCents` and `amountMinor` can only be merged when **currency, minor unit, timing, and rounding policy** match. Never use a generic `amount` name that forces callers to guess the unit.

### 3.2. Do Outputs Carry the Same Guarantees?

Two `number` outputs might represent:

- **Firm committed price** until a specific deadline;
- **Estimated price** before surcharges;
- **Minimum price**;
- **Post-tax price**;
- **Locked historical price**.

These are not merely syntactic variants. If a client needs to display "Amount due," it must never derive it directly from an `estimatedAmount`.

### 3.3. What Do Errors and Missing Data Mean?

`undefined` can mean "not found," "not supported," "not attempted," or "service did not respond." Each state needs a different reaction.

| Situation | Meaning | Typical Appropriate Reaction |
| --- | --- | --- |
| Route unsupported | Provider does not accept this request type | Try another provider or report unsupported |
| Invalid input | Request fails validation | Return validation error; do not retry endlessly |
| Expired | Quote is no longer valid | Fetch a fresh quote |
| Timeout / network error | Query outcome unknown | Controlled retry or display indeterminate status |
| Estimated quote | Cost indication, cannot finalize | Display clearly as estimate; handle confirmation separately |
| Valid firm quote | Usable in checkout step *if* other conditions hold | Proceed along workflow per contract |

**An API returning `0` to indicate a timeout is very dangerous**: `0` can also be valid free shipping. Always separate **business values** from **success/failure states**.

### 3.4. Are Side Effects and Idempotency Identical?

Two methods named `createPayment` might differ in that one only **authorizes** while the other immediately **captures**. Those two operations are **not equivalent**, even though both return a transaction ID.

If one API is **read-only** while another **creates a reservation** or deducts inventory, placing both under `getQuote` without declaring side effects violates the contract. For write operations, define idempotency, retries, timeouts, and post-error verification.

## 4. Before Refactoring Example: Caller Handles Two Different APIs Manually

We build a TypeScript example small enough to trace end-to-end. Two fictional carriers match the table above; all monetary amounts are cents in USD, so the example does not handle currency conversion.

### 4.1. Provider API Types

~~~ts
// carrier-sdks.ts
export interface LocalFastApi {
  quoteDomestic(input: {
    zip: string;
    massGrams: number;
  }): Promise<{
    reference: string;
    totalCents: number;
    etaDays: number;
    validUntilIso: string;
  }>;
}

export interface GlobalShipApi {
  estimateWorldwide(input: {
    postal_code: string;
    billable_weight_kg: number;
  }): Promise<{
    quoteRef: string;
    baseCents: number;
    fuelSurchargeCents: number;
    earliestBusinessDays: number;
    latestBusinessDays: number;
    expiresAtEpochMs: number;
    excludesCustomsDuties: true;
  }>;
}
~~~

These interfaces are **hypothetical contracts provided for this lesson**. TypeScript does not automatically validate runtime JSON, so adapters will validate critical fields affecting results.

### 4.2. Before Code: One Number for Every Quote Kind

~~~ts
// shipping-before.ts
import {
  type LocalFastApi,
  type GlobalShipApi,
} from "./carrier-sdks";

type RawShippingRequest = {
  destination: "domestic" | "international";
  postalCode: string;
  weightGrams: number;
};

export async function getShippingFeeBefore(
  request: RawShippingRequest,
  local: LocalFastApi,
  global: GlobalShipApi
): Promise<number> {
  if (request.destination === "domestic") {
    const quote = await local.quoteDomestic({
      zip: request.postalCode,
      massGrams: request.weightGrams,
    });
    return quote.totalCents;
  }

  const estimate = await global.estimateWorldwide({
    postal_code: request.postalCode,
    billable_weight_kg: Math.ceil(request.weightGrams / 1_000),
  });
  return estimate.baseCents +
    estimate.fuelSurchargeCents;
}
~~~

The function looks convenient: callers simply receive a `number`. Yet it **erases** vital differences between the two sources:

- Domestic fee is a **firm price**, whereas international fee is an **estimate excluding customs**.
- Validity deadlines, quote IDs, delivery windows, and recalculation triggers are lost.
- Checkout can easily treat the international number as the final payable total.
- Validation and error policies get scattered across callers when edge cases arise.

Even when `getShippingFeeBefore` adds `base + fuel` accurately, **its return type still fails to express business semantics**. This is a **contract-semantics issue**, not merely Duplicate Code.

### 4.3. Another Flawed "Standardization" Approach

~~~ts
// Anti-pattern: hiding differences behind uniform field names.
type BadUnifiedQuote = {
  feeCents: number;
  guaranteed: boolean; // Callers can forget to check this.
};
~~~

A `guaranteed` flag is better than returning only a `number`, yet a caller can still read `feeCents` and ignore the flag. When two variants have **different fields and usage conditions**, a **discriminated union** lets the compiler force callers to branch intentionally. Booleans are not always wrong, yet should not blur two semantically distinct outcomes.

## 5. After Refactoring: Unify the Query Operation, Keep Differences in Result Types

We pick the shared contract **"request a quote"**, not **"always return a final price"**. Outcomes are either an available quote or a notice that the route is unsupported. Quotes share a common field set plus one of two variants: **firm** or **estimate**.

### 5.1. Application-Level Contract Definition

~~~ts
// delivery-contract.ts
export type Destination = "domestic" | "international";

export type DeliveryRequest = Readonly<{
  destination: Destination;
  postalCode: string;
  weightGrams: number;
}>;

export type DeliveryQuoteCommon = Readonly<{
  provider: "local-fast" | "global-ship";
  quoteId: string;
  currency: "USD";
  etaBusinessDays: Readonly<{
    min: number;
    max: number;
  }>;
  expiresAtMs: number;
}>;

export type FirmQuote = DeliveryQuoteCommon & Readonly<{
  kind: "firm";
  totalCents: number;
}>;

export type EstimatedQuote = DeliveryQuoteCommon & Readonly<{
  kind: "estimate";
  estimatedCents: number;
  excludedCosts: readonly "customs-duties"[];
}>;

export type DeliveryQuote = FirmQuote | EstimatedQuote;

export type QuoteOutcome =
  | Readonly<{ kind: "available"; quote: DeliveryQuote }>
  | Readonly<{
      kind: "not_supported";
      reason: "route" | "weight";
    }>;

export interface DeliveryQuoteSource {
  getQuote(request: DeliveryRequest): Promise<QuoteOutcome>;
}
~~~

**Intentional design choices:**

- `getQuote` clearly denotes a *query*, without promising a price is always returned.
- `QuoteOutcome` separates **quote available** from **route unsupported**.
- `DeliveryQuote` separates **firm** from **estimate**, forcing checkout to branch.
- `etaBusinessDays` is always a range; LocalFast uses `min === max` when the partner provides a single estimated day count. That does not turn an estimate into a **guaranteed delivery date**.
- `expiresAtMs` shares one **epoch milliseconds unit**.
- `excludedCosts` exists only on estimates, letting callers show excluded charges clearly.
- `provider` and `quoteId` preserve traceability for downstream steps.

In practice, you can split an interface **returning only firm quotes** for payment and an interface **returning estimates** for browsing if consumers' needs and guarantees diverge strongly. Here both live under **one quote-discovery query**, while checkout confirmation strictly checks `kind`.

### 5.2. Error Conventions at the Contract Layer

`QuoteOutcome.not_supported` is strictly for cases where the provider **is known not to serve the route/weight**. It does not replace exceptions for invalid requests or network failures:

- **Invalid input:** reject with a validation error.
- **Provider does not serve route:** return `not_supported`.
- **Timeout, provider auth error, corrupted response:** reject or return a typed integration error; never call it "not supported".
- **Estimated fee:** `available` with `quote.kind === "estimate"`, not an error.

Document these rules in API docs and test them; if a system uses `Result` instead of exceptions, model errors in their own union, never accidentally treating a timeout as `feeCents = 0`.

## 6. Centralize Shared Validation at Boundaries, Keep Mapping in Adapters

Adapters should share one input contract while **taking responsibility for accurately translating provider semantics**. Consumers should not see `quoteDomestic`, `estimateWorldwide`, weight units, or deeply nested SDK JSON.

### 6.1. Shared Validation Helpers

~~~ts
// delivery-validation.ts
import {
  type DeliveryRequest,
} from "./delivery-contract";

export function assertValidDeliveryRequest(
  request: DeliveryRequest
): void {
  if (
    !request ||
    (request.destination !== "domestic" &&
     request.destination !== "international")
  ) {
    throw new Error("Unsupported destination value");
  }
  if (
    typeof request.postalCode !== "string" ||
    !request.postalCode.trim()
  ) {
    throw new Error("Postal code is required");
  }
  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
}

export function requireNonNegativeCents(
  value: number,
  field: string
): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("Invalid provider money field: " + field);
  }
}

export function requirePositiveDays(
  value: number,
  field: string
): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new Error("Invalid provider days field: " + field);
  }
}
~~~

These validators centralize what is **truly shared**: request shape, non-negative cents, and positive business days. Weight rounding rules and commitment status stay inside each respective adapter.

### 6.2. LocalFast Adapter — Firm Price

~~~ts
// local-fast-adapter.ts
import { type LocalFastApi } from "./carrier-sdks";
import {
  type DeliveryQuoteSource,
  type DeliveryRequest,
  type QuoteOutcome,
} from "./delivery-contract";
import {
  assertValidDeliveryRequest,
  requireNonNegativeCents,
  requirePositiveDays,
} from "./delivery-validation";

export class LocalFastAdapter implements DeliveryQuoteSource {
  constructor(private readonly sdk: LocalFastApi) {}

  async getQuote(
    request: DeliveryRequest
  ): Promise<QuoteOutcome> {
    assertValidDeliveryRequest(request);
    if (request.destination !== "domestic") {
      return { kind: "not_supported", reason: "route" };
    }

    const raw = await this.sdk.quoteDomestic({
      zip: request.postalCode,
      massGrams: request.weightGrams,
    });

    requireNonNegativeCents(raw.totalCents, "totalCents");
    requirePositiveDays(raw.etaDays, "etaDays");
    const expiresAtMs = Date.parse(raw.validUntilIso);
    if (!Number.isFinite(expiresAtMs)) {
      throw new Error("Invalid provider expiry");
    }
    if (
      typeof raw.reference !== "string" ||
      !raw.reference.trim()
    ) {
      throw new Error("Invalid provider quote id");
    }

    return {
      kind: "available",
      quote: {
        kind: "firm",
        provider: "local-fast",
        quoteId: raw.reference,
        currency: "USD",
        totalCents: raw.totalCents,
        etaBusinessDays: {
          min: raw.etaDays,
          max: raw.etaDays,
        },
        expiresAtMs,
      },
    };
  }
}
~~~

The adapter does not leak raw SDK objects; a consumer reading `DeliveryQuote` never needs to know `validUntilIso`. In this example, LocalFast is a **firm-price provider per the fictional contract**, so only this adapter sets `kind: "firm"`.

**Limitation:** this code does not encode LocalFast's real weight limits; if a provider caps weight, add capability checks/validation based on its spec, and return `not_supported: weight` when definitely unsupported. Do not invent limits just to exercise every union branch.

### 6.3. GlobalShip Adapter — Estimated Price

~~~ts
// global-ship-adapter.ts
import { type GlobalShipApi } from "./carrier-sdks";
import {
  type DeliveryQuoteSource,
  type DeliveryRequest,
  type QuoteOutcome,
} from "./delivery-contract";
import {
  assertValidDeliveryRequest,
  requireNonNegativeCents,
  requirePositiveDays,
} from "./delivery-validation";

export class GlobalShipAdapter implements DeliveryQuoteSource {
  constructor(private readonly sdk: GlobalShipApi) {}

  async getQuote(
    request: DeliveryRequest
  ): Promise<QuoteOutcome> {
    assertValidDeliveryRequest(request);
    if (request.destination !== "international") {
      return { kind: "not_supported", reason: "route" };
    }

    // Fictional provider contract: round up to whole kilograms.
    const billableWeightKg =
      Math.ceil(request.weightGrams / 1_000);
    if (!Number.isSafeInteger(billableWeightKg)) {
      throw new Error("Billable weight out of range");
    }

    const raw = await this.sdk.estimateWorldwide({
      postal_code: request.postalCode,
      billable_weight_kg: billableWeightKg,
    });

    requireNonNegativeCents(raw.baseCents, "baseCents");
    requireNonNegativeCents(
      raw.fuelSurchargeCents,
      "fuelSurchargeCents"
    );
    requirePositiveDays(
      raw.earliestBusinessDays,
      "earliestBusinessDays"
    );
    requirePositiveDays(
      raw.latestBusinessDays,
      "latestBusinessDays"
    );

    if (
      raw.latestBusinessDays < raw.earliestBusinessDays
    ) {
      throw new Error("Invalid provider ETA range");
    }
    if (
      !Number.isFinite(raw.expiresAtEpochMs) ||
      !Number.isSafeInteger(raw.expiresAtEpochMs)
    ) {
      throw new Error("Invalid provider expiry");
    }
    if (
      typeof raw.quoteRef !== "string" ||
      !raw.quoteRef.trim()
    ) {
      throw new Error("Invalid provider quote id");
    }
    if (raw.excludesCustomsDuties !== true) {
      throw new Error("Unsupported provider cost semantics");
    }

    const estimatedCents =
      raw.baseCents + raw.fuelSurchargeCents;
    if (!Number.isSafeInteger(estimatedCents)) {
      throw new Error("Estimated cost exceeds safe integer range");
    }

    return {
      kind: "available",
      quote: {
        kind: "estimate",
        provider: "global-ship",
        quoteId: raw.quoteRef,
        currency: "USD",
        estimatedCents,
        excludedCosts: ["customs-duties"],
        etaBusinessDays: {
          min: raw.earliestBusinessDays,
          max: raw.latestBusinessDays,
        },
        expiresAtMs: raw.expiresAtEpochMs,
      },
    };
  }
}
~~~

Notice how the adapter **actively preserves differences**:

- `base + fuel` maps to **estimatedCents**, never to `totalCents`.
- `excludesCustomsDuties` is verified at runtime; if the SDK shifts semantics, the adapter throws instead of silently claiming unknown charges are included.
- Weight is converted under **the provider's billing rule**, rather than scattered across UI/checkout.
- Malformed responses surface as **integration errors**, not `not_supported`.
- `etaBusinessDays` preserves the range instead of fabricating a single exact day.

Having an `expiresAt` field **does not turn an estimate into a commitment**. Expiry here only states how long the estimate may be shown or referenced.

### 6.4. Translation Diagram

~~~mermaid
flowchart LR
    A["Consumer: DeliveryRequest"] --> I["DeliveryQuoteSource.getQuote"]
    I --> L["LocalFastAdapter"]
    I --> G["GlobalShipAdapter"]
    L --> LS["LocalFast SDK: grams, ISO, firm"]
    G --> GS["GlobalShip SDK: whole kg, epoch, estimate"]
    L --> F["QuoteOutcome.available + FirmQuote"]
    G --> E["QuoteOutcome.available + EstimatedQuote"]
    F --> U["Consumer branches on kind"]
    E --> U
~~~

Both adapters share one **query contract** at the application layer, yet do not hide business differences in the results. This is **selective unification**, not a single homogenizing naming layer.

## 7. Callers Using the New Contract Properly

A display consumer can support both variants. A checkout confirmation step requires a **valid, unexpired firm price**, so an estimate must not qualify.

### 7.1. Displaying Quote Kind Clearly

~~~ts
// delivery-presentation.ts
import {
  type DeliveryQuote,
} from "./delivery-contract";

export function labelForQuote(
  quote: DeliveryQuote
): string {
  if (quote.kind === "firm") {
    return (
      "Firm fee: " + quote.totalCents +
      " cents (USD), valid until " +
      new Date(quote.expiresAtMs).toISOString()
    );
  }

  return (
    "Estimated fee: " + quote.estimatedCents +
    " cents (USD), excluding " +
    quote.excludedCosts.join(", ")
  );
}
~~~

These are **illustrative strings**; a production UI needs currency formatting, local timezone display, accessibility, and localization. If `expiresAtMs` on an estimate also needs displaying, consumers can read the shared field—**never drop the estimate label**.

### 7.2. Confirmation Step Accepts Only Unexpired Firm Quotes

~~~ts
// delivery-checkout.ts
import {
  type DeliveryQuote,
  type FirmQuote,
} from "./delivery-contract";

export function isUsableFirmQuote(
  quote: DeliveryQuote,
  nowMs: number
): quote is FirmQuote {
  if (!Number.isFinite(nowMs)) {
    throw new Error("Invalid current time");
  }
  return quote.kind === "firm" &&
    quote.expiresAtMs > nowMs;
}

export function feeForCheckout(
  quote: DeliveryQuote,
  nowMs: number
): number {
  if (!isUsableFirmQuote(quote, nowMs)) {
    throw new Error("Firm shipping quote required");
  }
  return quote.totalCents;
}
~~~

In TypeScript, after narrowing on `kind === "firm"`, the compiler allows reading `totalCents`; it rejects reading `totalCents` on an `EstimatedQuote`. That is the payoff of a **discriminated union**.

**Note:** checking `expiresAtMs > nowMs` is only an illustrative guard. When finalizing real transactions, the system may need to validate a quote token with the provider, verify route/weight stayed unchanged, confirm price validity, and run a contract-compliant transaction. A union type **does not enforce** a carrier's business commitment on its own.

### 7.3. Do Not Let the UI Decide Confirmation Authority

The UI can call `isUsableFirmQuote` to enable/disable buttons, yet the backend must still validate data and quotes at **the exact moment of execution**. Never trust client-sent `kind` or `totalCents` as authoritative for final billing.

This also distinguishes **fixing Inconsistent Interfaces** from accidentally changing **security/contracts**. Standardizing APIs never justifies skipping validation at authoritative boundaries.

## 8. Testing: Identical for Shared Parts, Distinct Where Differences Must Remain

A test suite verifying only that `getQuote` returns an object with `currency` and `quoteId` is **insufficient**. You must test **commitment levels, weight units, excluded charges, errors, and result usability**.

The **Vitest** snippets below illustrate test design, not executed project test results. During real integration, verify against actual library versions, fixtures, and provider contracts.

### 8.1. LocalFast Adapter Tests

Example files are assumed to live in the same directory. `LocalFastApi` is the interface from `carrier-sdks.ts`:

~~~ts
// local-fast-adapter.test.ts
import { describe, expect, it, vi } from "vitest";
import { type LocalFastApi } from "./carrier-sdks";
import { LocalFastAdapter } from "./local-fast-adapter";

const domestic = {
  destination: "domestic",
  postalCode: "70000",
  weightGrams: 1_250,
} as const;

describe("LocalFastAdapter", () => {
  it("preserves firm price and converts ISO to milliseconds", async () => {
    const quoteDomestic = vi.fn(async () => ({
      reference: "LF-100",
      totalCents: 2_400,
      etaDays: 2,
      validUntilIso: "2030-05-02T10:00:00.000Z",
    }));
    const api: LocalFastApi = { quoteDomestic };
    const adapter = new LocalFastAdapter(api);

    expect(await adapter.getQuote(domestic)).toEqual({
      kind: "available",
      quote: {
        kind: "firm",
        provider: "local-fast",
        quoteId: "LF-100",
        currency: "USD",
        totalCents: 2_400,
        etaBusinessDays: { min: 2, max: 2 },
        expiresAtMs: Date.parse("2030-05-02T10:00:00.000Z"),
      },
    });
    expect(quoteDomestic).toHaveBeenCalledWith({
      zip: "70000",
      massGrams: 1_250,
    });
  });

  it("does not call SDK when route is outside service scope", async () => {
    const quoteDomestic = vi.fn(async () => ({
      reference: "unused",
      totalCents: 0,
      etaDays: 1,
      validUntilIso: "2030-05-02T10:00:00.000Z",
    }));
    const adapter = new LocalFastAdapter({ quoteDomestic });

    await expect(adapter.getQuote({
      ...domestic,
      destination: "international",
    })).resolves.toEqual({
      kind: "not_supported",
      reason: "route",
    });
    expect(quoteDomestic).not.toHaveBeenCalled();
  });

  it("rejects invalid provider money amount", async () => {
    const adapter = new LocalFastAdapter({
      async quoteDomestic() {
        return {
          reference: "LF-invalid",
          totalCents: -1,
          etaDays: 2,
          validUntilIso: "2030-05-02T10:00:00.000Z",
        };
      },
    });
    await expect(adapter.getQuote(domestic))
      .rejects.toThrow("Invalid provider money field");
  });
});
~~~

These are **hypothetical adapter contract tests** without real network calls. With real SDKs, add contract tests backed by fixtures or provider sandboxes to catch mapping breaks across SDK updates.

### 8.2. GlobalShip Tests: Estimated Fee and Weight Rounding

~~~ts
// global-ship-adapter.test.ts
import { describe, expect, it, vi } from "vitest";
import { GlobalShipAdapter } from "./global-ship-adapter";

const international = {
  destination: "international",
  postalCode: "10001",
  weightGrams: 1_001,
} as const;

describe("GlobalShipAdapter", () => {
  it("rounds up to whole kg and preserves excluded customs duties", async () => {
    const estimateWorldwide = vi.fn(async () => ({
      quoteRef: "GS-200",
      baseCents: 2_400,
      fuelSurchargeCents: 600,
      earliestBusinessDays: 5,
      latestBusinessDays: 9,
      expiresAtEpochMs: Date.parse("2030-05-04T00:00:00Z"),
      excludesCustomsDuties: true as const,
    }));
    const adapter = new GlobalShipAdapter({
      estimateWorldwide,
    });

    expect(await adapter.getQuote(international)).toEqual({
      kind: "available",
      quote: {
        kind: "estimate",
        provider: "global-ship",
        quoteId: "GS-200",
        currency: "USD",
        estimatedCents: 3_000,
        excludedCosts: ["customs-duties"],
        etaBusinessDays: { min: 5, max: 9 },
        expiresAtMs: Date.parse("2030-05-04T00:00:00Z"),
      },
    });
    expect(estimateWorldwide).toHaveBeenCalledWith({
      postal_code: "10001",
      billable_weight_kg: 2,
    });
  });

  it("does not turn network error into not_supported", async () => {
    const adapter = new GlobalShipAdapter({
      async estimateWorldwide() {
        throw new Error("provider timeout");
      },
    });
    await expect(adapter.getQuote(international))
      .rejects.toThrow("provider timeout");
  });

  it("rejects response missing excluded-cost semantics", async () => {
    const adapter = new GlobalShipAdapter({
      async estimateWorldwide() {
        return {
          quoteRef: "GS-bad",
          baseCents: 2_400,
          fuelSurchargeCents: 600,
          earliestBusinessDays: 5,
          latestBusinessDays: 9,
          expiresAtEpochMs: Date.parse("2030-05-04T00:00:00Z"),
          // Simulate runtime payload violating SDK type.
          excludesCustomsDuties: false as unknown as true,
        };
      },
    });
    await expect(adapter.getQuote(international))
      .rejects.toThrow("Unsupported provider cost semantics");
  });
});
~~~

`false as unknown as true` is used **only in tests deliberately simulating contract-violating runtime payloads**. Never use casts like this to bypass validation in production. The test shows that TypeScript interfaces do not guarantee runtime validity of external payloads.

### 8.3. Consumer Tests Confirming Estimates Are Never Treated as Firm

~~~ts
// delivery-checkout.test.ts
import { describe, expect, it } from "vitest";
import { type DeliveryQuote } from "./delivery-contract";
import {
  feeForCheckout,
  isUsableFirmQuote,
} from "./delivery-checkout";
import { labelForQuote } from "./delivery-presentation";

const nowMs = Date.parse("2030-05-01T10:00:00Z");

const firm: DeliveryQuote = {
  kind: "firm",
  provider: "local-fast",
  quoteId: "LF-100",
  currency: "USD",
  totalCents: 2_400,
  expiresAtMs: Date.parse("2030-05-02T10:00:00Z"),
  etaBusinessDays: { min: 2, max: 2 },
};

const estimate: DeliveryQuote = {
  kind: "estimate",
  provider: "global-ship",
  quoteId: "GS-200",
  currency: "USD",
  estimatedCents: 3_000,
  excludedCosts: ["customs-duties"],
  expiresAtMs: Date.parse("2030-05-04T10:00:00Z"),
  etaBusinessDays: { min: 5, max: 9 },
};

describe("firm and estimate semantics", () => {
  it("accepts firm quote while unexpired", () => {
    expect(isUsableFirmQuote(firm, nowMs)).toBe(true);
    expect(feeForCheckout(firm, nowMs)).toBe(2_400);
  });

  it("rejects expired firm quote for checkout", () => {
    expect(isUsableFirmQuote(
      firm,
      Date.parse("2030-05-02T10:00:00Z")
    )).toBe(false);
  });

  it("does not mistake estimate for a firm committed price", () => {
    expect(isUsableFirmQuote(estimate, nowMs)).toBe(false);
    expect(() => feeForCheckout(estimate, nowMs))
      .toThrow("Firm shipping quote required");
    expect(labelForQuote(estimate)).toContain("Estimated");
    expect(labelForQuote(estimate)).toContain("customs-duties");
  });
});
~~~

**Purpose of this suite:** one query method without forcing every result into a single meaning. If a refactoring later deletes the `estimate` branch and returns `feeCents`, these business tests catch **the lost contract**.

## 9. Not Every Case Needs One Unified Interface

An abstraction can serve **the shared part**, yet you should never create a **falsely unified interface** filled with meaningless methods.

### 9.1. Anti-Pattern: An Interface Absorbing Every Capability

~~~ts
// Anti-pattern: not every provider supports all of these.
interface MegaShippingProvider {
  quoteDomestic(input: unknown): Promise<unknown>;
  quoteWorldwide(input: unknown): Promise<unknown>;
  reserve(input: unknown): Promise<unknown>;
  cancelReservation(id: string): Promise<void>;
  requestPickup(input: unknown): Promise<unknown>;
}
~~~

If GlobalShip does not support reservations, a developer might write:

~~~ts
reserve(): Promise<never> {
  return Promise.reject(
    new Error("Not implemented")
  );
}
~~~

The contract looks uniform, yet **callers still must know which provider supports which capability**. That reduces substitutability and causes runtime failures. Instead of forcing every implementation to carry unsupported methods, consider **Interface Segregation**:

~~~ts
interface QuoteSource {
  getQuote(request: DeliveryRequest): Promise<QuoteOutcome>;
}

interface ReservableFirmQuoteSource {
  reserve(
    quoteId: string,
    idempotencyKey: string
  ): Promise<{ reservationId: string }>;
}
~~~

Here `DeliveryRequest` and `QuoteOutcome` come from `delivery-contract.ts`. The interfaces sit side by side only to describe capabilities; real `reserve` needs provider-specific contracts, errors, concurrency, and idempotency. If a provider only supports estimates, **do not force it to pretend it supports reservations**.

### 9.2. When Should APIs Stay Intentionally Distinct?

- Two methods have **different side effects**: `authorize` vs. `capture`.
- Two algorithms have **different timing contracts**: real-time vs. batch eventual consistency.
- A feature applies only to **one provider group or one use case**.
- Two data sources differ in **permission levels and trustworthiness**.
- Contracts have **independent reasons to change** despite similar names or shapes.

You can share genuine validators, value objects, converters, or small calculations without **forcing one public interface over every behavior**.

### 9.3. Unification Can Happen at the Result Layer, Not the Operation Layer

Two APIs may differ in invocation style—one event-driven, one query-based—yet both can produce a stable **domain event** or **read model** once past their adapters.

Conversely, two providers sharing a `POST /quotes` endpoint do not guarantee equivalent results if expiry, confirmation status, or side effects differ. Judge at **the contract level consumers need**, not by URL similarity.

## 10. Common Traps When Merging Semantics

### 10.1. "Success" Does Not Mean "Completed"

One provider returns `accepted` meaning **queued for processing**, while another returns `settled` meaning **transaction finalized**. A shared `success: true` flag can lead consumers to overlook in-progress states.

Define a **state machine** or union matching real business states; never translate `accepted` into `completed` just so two responses share a type.

### 10.2. `null` and Exceptions Are Not Two Spellings of the Same Thing

One repository returns `undefined` when missing; an HTTP API returns `404`. Both can normalize to `not_found` when they truly mean the same thing. Yet `403` permission errors and timeouts must never be called "not found" just so the application avoids catching exceptions.

**Resource-existence disclosure policies** may also depend on security requirements. Some systems intentionally return 404 instead of 403 at external boundaries. Confirm the contract before standardizing.

### 10.3. Sync and Async Differ in Observation Timing

One implementation reads memory synchronously; another calls a remote service asynchronously. You can standardize on `Promise<Result>` if callers only need the result after I/O, yet that is a **signature change** if the legacy API was synchronous.

Never silently change `getPrice(): number` into `getPrice(): Promise<number>` and call it mere interface refactoring; plan caller migration and contract tests.

### 10.4. Ordering and Pagination Can Be Part of the Contract

Two `listOrders` methods may differ in default sort order, whether archived records are included, filter timezone, or cursor semantics. Merging them into one method with many optional flags invites callers to pick the wrong semantics.

Define **ordering, consistency, pagination, and filtering** as part of the contract when standardizing. If they cannot align accurately, split capabilities or give clearer distinct names.

### 10.5. Rounding and Units

Values `0.1`, `10`, and `1_000` can all express a 10% rate in three different units. Use explicit names like `discountBasisPoints` or `taxRate` plus rounding rules. Never merge calculations solely because both use `number`.

### 10.6. Retries Can Alter Side Effects

For a pure read API, bounded retries are relatively safe. For an API creating reservations or payments, retrying after a timeout can cause **duplicate side effects** if the provider lacks idempotency.

An adapter should never apply the same retry policy to every method merely because they share an interface. Classify reads vs. writes, idempotency keys, timeouts, unknown states, and verification mechanisms.

## 11. Choosing the Right Refactoring Technique

| Verified Issue | Candidate Technique | Benefit | Caution |
| --- | --- | --- | --- |
| Two methods share semantics, differ in name | **Change Function Declaration / Rename Method** | Callers use consistent names, easier to find | Needs adapters/deprecation for public APIs |
| Parameters share meaning, differ in order and type | **Introduce Parameter Object**, typed value objects | Reduces swapped order/units | Avoid bloated multi-purpose objects |
| SDK differs in format | **Adapter / Anti-corruption layer** | Confines SDK coupling to boundary | Mapping must preserve real semantics |
| Multiple callers repeat identical mappings | **Extract Function** or shared mapper | Reduces Duplicate Code | Do not merge policies with different reasons to change |
| Partial operational overlap, differing capabilities | **Extract Interface** (small, capability-based) | Callers depend only on what they need | Avoid `not implemented` methods |
| Results have two business states | **Discriminated Union / Result type** | Compiler forces handling key cases | Avoid unnecessary extra variants |
| One place repeatedly switches `if provider` | **Polymorphism / Strategy / Adapter** | Moves provider details where they belong | Do not hide errors/differences under an overly broad interface |
| A facade merely forwards to SDK, returning raw SDK types | **Replace with mapping adapter or Remove Middle Man** | Hides dependencies or drops useless indirection | Check contracts and existing consumers |
| Multiple policies with independent reasons to change | **Keep separate**, sharing only pure math/validators | Prevents wrong coupling | Accept intentional minor syntactic duplication |

Never force **one pattern onto every situation**. In our example, combining **adapters + small query interface + union outcome** works because it protects the commitment difference between two carriers. For two internal functions differing only in name with identical semantics, renaming one well-named function and updating callers may be all that is needed.

## 12. Migration: Separating Behavioral Bug Fixes from Structural Standardization

In `getShippingFeeBefore`, an estimate was flattened into a `number` just like a final fee. If customers previously paid using that international number, **blocking estimates at checkout** after refactoring is an **intentional behavioral change**, not 100% output-preserving refactoring.

Distinguish clearly:

1. **Characterization:** old code returned `base + fuel` without marking it as an estimate.
2. **True requirement:** estimates excluding customs must be labeled and never treated as final prices.
3. **Bug/contract fix:** introduce `kind`, `excludedCosts`, and checkout rules.
4. **Unify shared parts:** move name, unit, and expiry mappings into adapters and define `DeliveryQuoteSource`.
5. **Consumer migration:** UI, checkout, and support tools adopt the new types/results on a clear plan.

### 12.1. When Multiple Consumers Already Use the API

Do not replace `getShippingFeeBefore(): Promise<number>` with `getQuote(): Promise<QuoteOutcome>` and delete the old signature immediately in a public library. Instead:

- Introduce a **new API** with a standardized contract and clear version.
- Keep a **compatibility adapter** for consumers whose old semantics remain valid and safe.
- **Do not** preserve business-unsafe compatibility that lets checkout bill with estimates; handle that security/business change as an explicit migration.
- Mark deprecation, monitor usage, and migrate callers in batches.
- Write contract tests for both existing public entries and new entries while they coexist.

For display flows, an old adapter can still supply a properly labeled **reference price** without promising a final rate. For checkout flows, a firm commitment contract is required; no adapter can conjure commitment out of an estimate merely by renaming a field.

### 12.2. Choosing a Verifiable Change Sequence

~~~mermaid
flowchart TD
    A["Locate APIs with seemingly shared function"] --> B["List callers, inputs, outputs, errors, and side effects"]
    B --> C["Build semantic equivalence matrix"]
    C --> D{"Genuine shared part?"}
    D -- "No" --> E["Keep APIs separate; share safe utilities if any"]
    D -- "Yes" --> F["Define minimal consumer-side contract"]
    F --> G["Express differences via union/capabilities"]
    G --> H["Adapters convert units, fields, errors per contract"]
    H --> I["Test mappings + edge cases + failures"]
    I --> J["Migrate callers and public APIs incrementally"]
    J --> K{"Contracts, safety, and operations still right?"}
    K -- "Yes" --> L["Accept, monitor, retire old code when ready"]
    K -- "No" --> M["Separate behavior change / adjust abstraction scope"]
~~~

**Step 1 — Record evidence of differences.** Inspect SDK contracts, fixture responses, tests, privacy-safe production logs, and bug history. Never infer semantics from `get` or `fetch`.

**Step 2 — Build a contract table.** Compare units, states, errors, time calculations, commitment levels, supported scope, and side effects. Flag unknowns to verify with owners.

**Step 3 — Identify what consumers truly need.** Quote display UI can use firm and estimate; checkout uses only firm. That leads to one query contract yet **a separate confirmation contract**.

**Step 4 — Use types to preserve differences.** Avoid nullable fields and boolean flags callers easily overlook; use discriminated unions for a small set of meaningfully distinct variants.

**Step 5 — Push mappings to boundaries.** Each adapter translates provider names, units, day ranges, and statuses, validates at runtime, and keeps SDK types out of domain.

**Step 6 — Keep tests independent of new code.** Use real-contract fixtures and business assertions (estimates rejected at checkout), not just checks that two adapters share a shape.

**Step 7 — Migrate APIs carefully.** Watch sync/async callers, errors, versions, and side effects. When fixing bugs, track behavioral-change scope separately.

**Step 8 — Evaluate maintainability.** After a provider renames a field, how many consumers must change? When adding a new provider, do you edit `if provider` across every screen or only add an adapter/mapping?

## 13. Evidence and Metrics to Track

| Evidence / Metric | Question It Helps Answer | Limitation |
| --- | --- | --- |
| **Provider branches in callers** | Do callers still know SDK-specific details? | Some branches are valid by capability or business logic |
| **SDK type imports outside integration layer** | Are provider types leaking into core/UI? | Adapters inside integration legitimately import them |
| **Co-change between callers and adapters** | Does changing a provider force edits across consumers? | Genuine semantic changes may require updating multiple consumers |
| **Sites doing unit conversion** | Are kg/gram or cent/dollar rules duplicated? | Different providers may legitimately have distinct mappings |
| **Bugs confusing estimate and firm** | Does the new contract prevent misinterpreting results? | Requires testing and observation, not mere bug counting |
| **Rate of `not implemented` in interfaces** | Does the interface bundle unsupported capabilities? | Experimental implementations may have temporary limits |
| **Count of provider-specific optional fields/flags** | Is the shared result hiding semantic variants? | Not every optional field is bad |
| **Per-provider contract test passes** | Do mappings and errors match real fixtures? | Providers can change without notice |
| **Unit/expiry boundary test coverage** | Are values, thresholds, and deadlines preserved? | Does not guarantee full business policy completeness |
| **Time to onboard a new provider** | Are fewer callers needing edits? | Influenced by provider contract complexity |
| **Latency, retries, network errors** | Did adapters add new cost or risk? | Design quality cannot be judged from speed alone |

There is no golden rule like "all APIs must have the same name" or "zero `if` statements allowed." A well-designed interface can keep important `kind` branches, which is **good design** because it protects semantics.

## 14. Relationship to Other Code Smells

| Code Smell | Relationship to Inconsistent Interfaces | How to Avoid Fixing Wrongly |
| --- | --- | --- |
| **Duplicate Code** | Callers repeat `kg/gram`, `ISO/epoch` conversions | Centralize mappings when semantics match; do not copy distinct policies |
| **Shotgun Surgery** | Changing one provider forces UI, checkout, and service edits | Move provider details behind adapters/stable contracts |
| **Long Method** | One big method contains multiple provider branches and all error handling | Extract adapters and decision logic by responsibility |
| **Large Class** | `UniversalProviderManager` absorbs all SDKs and capabilities | Small interfaces, separate adapters, avoid God Services |
| **Feature Envy** | Callers dig into SDK responses to make decisions | Map at the boundary or use policies with domain inputs |
| **Middle Man** | Wrapper only renames methods while returning raw SDK DTOs | Remove redundant forwarding or upgrade into a real mapping adapter |
| **Inappropriate Intimacy** | Core knows private provider fields and enums | Define consumer-oriented result types |
| **Repeated Conditionals** | Multiple `if provider === X` checks and status probes | Centralize equivalent choices while keeping distinct capabilities separate |
| **Speculative Generality** | Building an over-general rule engine/adapter framework from two APIs | Start with the smallest contract justified by a real use case |

Reducing Inconsistent Interfaces often reduces Duplicate Code and Shotgun Surgery. Yet trying to force **one generic interface for every provider** can simultaneously introduce Middle Man, Large Class, or Speculative Generality. Choose refactorings from **verified reasons to change**, not aesthetic uniformity.

## 15. Practice Scenarios

### Scenario A — Two Customer-Lookup Functions with Different Names

Module A uses `lookupCustomer(id): Customer | undefined`; Module B uses `findCustomer(id): Customer | undefined`. Both share authorization, freshness, error rules, and published schema.

**Question:** Is a large adapter needed?

**Hint:** If semantics are genuinely equivalent and consumers need one contract, align names or add a small adapter for public compatibility. Do not invent factories/strategies and extra layers just to standardize a simple signature.

### Scenario B — Same Name `"charge"`, Different Payment States

Provider A's `charge()` **captures** immediately; Provider B's `charge()` only **authorizes**. Someone proposes a shared `PaymentResult { success: boolean }`.

**Hint:** Never merge `authorized` and `captured` into "completed success." Use meaningful business states or separate capabilities; check side effects, idempotency, refunds, and errors before standardizing.

### Scenario C — Two Quotes with Identical Numeric Values

LocalFast returns a committed 3,000 cents; GlobalShip returns a 3,000-cent estimate excluding customs. UI must "display both, while checkout accepts only firm prices."

**Hint:** Shared fields like currency, ETA, and quote ID can be unified; use `kind: "firm" | "estimate"`. Never set both as `finalFeeCents = 3000` or infer semantic equivalence from equal numbers.

### Scenario D — Timeout Mapped to "Not Found"

SDK B throws a network error; the adapter returns `undefined`, so the UI shows "service unavailable." Business analytics starts falsely recording that the route is unserved.

**Hint:** Separate unsupported/not-found from provider unavailable. Design an error taxonomy and error tests. Retry only when appropriate to operation semantics and provider contracts.

### Scenario E — Grams and Kilograms

API A expects grams; B expects whole kilograms rounded up. A developer uses `weightGrams / 1000` and calls both identically. A 1,001-gram order gets billed as 1.001 kg instead of 2 kg.

**Hint:** Conversion belongs in Adapter B per the provider contract. Test 999, 1,000, 1,001, and 2,000 grams; do not alter rounding across all providers.

### Scenario F — Shared Interface Forces Every Provider to Have `cancelReservation`

An estimate-only provider implements `cancelReservation()` by throwing `NotImplementedError`.

**Hint:** Interface is too broad. Split query, reservation, and cancellation capabilities by use case. Callers needing reservations should receive the right capability instead of calling and catching errors.

### Scenario G — Two Repositories Differ in Meaning of "Not Found"

Repository A returns `undefined` when ID does not exist. Repository B returns `undefined` when the viewer lacks permission. The team suggests normalizing both to `not_found`.

**Hint:** Clarify security policy first. Never instinctively merge missing permissions with non-existence; if an external boundary intentionally masks existence, document the contract and test authorization. Internal queries may still need both states kept distinct.

### Scenario H — An Intermediate Class Only Renames a Method

`ShippingFacade.getQuote()` merely calls `sdk.estimateWorldwide()` and returns the raw SDK JSON. Callers still access `baseCents`, `fuelSurchargeCents`, and `excludesCustomsDuties`.

**Hint:** The class has not decoupled callers from SDK representation and semantics. Upgrade it into an adapter returning domain contract types, or remove the Middle Man if it adds no protection.

### Scenario I — Result Type with Too Many Optional Fields

`UnifiedResult` has `amount?`, `base?`, `tax?`, `authorized?`, `captured?`, `expires?`, `providerCode?`, and `isFinal?`. Consumers inspect different fields per provider.

**Hint:** The new contract is likely masking non-equivalent variants. Group variants via a discriminated union, or split interfaces by capability. Keep only fields genuinely meaningful to all variants.

### Scenario J — SDK Change Breaks Multiple Screens

A provider changes `validUntilIso` to `expiresAtEpochMs`. Even with `DeliveryFacade`, every screen has to update its parser.

**Hint:** The facade failed to shield representation. Move time normalization into the adapter and expose a single meaningful `expiresAtMs` field. Test with fixtures from both SDK versions and verify consumers no longer import external types.

### Scenario K — Sync API Converted to Async

A core function `getPrice(): number` is replaced by `async getPrice(): Promise<number>` because a new provider makes network calls. A developer calls this "renaming the interface for consistency."

**Hint:** This is a contract change. Isolate an async layer or fetch data before synchronous core calculations. Plan caller migration, error/timing tests, and side-effect verification—never treat it as syntactic refactoring.

## 16. Interface-Merging Review Checklist

- [ ] Identified **consumers** and behaviors truly needing unification, beyond comparing method names.
- [ ] Built a matrix covering **inputs, units, outputs, states, errors, timing, and side effects**.
- [ ] Separated **syntactic differences** from **semantic differences**.
- [ ] Recorded each provider's exact **guarantee level**, without turning estimates into firm prices.
- [ ] Confirmed rounding rules, currency, timezones, and data versions.
- [ ] Separated **unsupported** from invalid input, timeouts, and provider failures.
- [ ] Chose a **small consumer-facing contract** rather than mirroring an entire SDK.
- [ ] Used adapters to translate units, field names, and errors without hiding semantics.
- [ ] Evaluated **discriminated unions** or capability-specific interfaces instead of optional flags.
- [ ] Avoided `NotImplemented` methods on providers lacking those capabilities.
- [ ] Separated queries from reserve/capture or non-equivalent side effects.
- [ ] Wrote independent business tests for differences that must be preserved.
- [ ] Tested provider fixtures, errors, expiry deadlines, missing fields, and rounding thresholds.
- [ ] Separated **bug fixes/new contracts** from behavior-preserving refactorings.
- [ ] Checked public APIs, backward compatibility, DI, and consumer migration.
- [ ] Evaluated **caller provider branches**, SDK coupling, and change scope after refactoring.
- [ ] Considered latency, retries, idempotency, consistency, and authorization at real boundaries.

### Remember

**Merging interfaces creates value only when it clarifies what is genuinely shared without erasing important business differences.** Two methods with the same name may not share semantics; two methods with different names may be doing the exact same job. Analyze **units, states, guarantees, timing, errors, capabilities, and side effects** first, then standardize with appropriate names, value objects, adapters, small interfaces, or union outcomes. Verify with contract tests plus cases where two providers **must behave differently**, not only tests checking identical structure. Good design lets callers know less about SDK specifics while knowing **precisely** what their data means.

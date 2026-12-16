# Distinguishing Shared Responsibility from Coincidentally Similar Operations

Two classes having similar-looking methods do not necessarily need to implement the same interface. Conversely, two classes using different method names may still be fulfilling **the same responsibility** and forcing callers to write repetitive conversion branches. If a team simply looks for names like `get`, `send`, or `process` and forces every class into a shared contract, the design can end up adding special-case branches, producing meaningless results, and violating business invariants.

For example, two shipping carriers provide **delivery rate quotes**. Carrier A exposes `requestRate` and returns `feeMinorVnd`; Carrier B exposes `calculateDelivery` and returns `pricing.estimateVnd`. Their names and data structures differ, yet both satisfy checkout's need: **view an estimated fee without reserving a shipment**. An adapter with a unified domain contract can be useful here. By contrast, `quoteShipping` and `reserveShipment` both deal with shipping yet have **different responsibilities**: one queries information, while the other mutates state. They should not be merged into a single `processShipping` method with a `commit` flag just to make the interface look "consistent".

This lesson belongs to the **Inconsistent Interfaces** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. It practices identifying code smells and risks to responsibility and maintainability—especially when inconsistent interfaces lead to **Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery**. We will use context, tests, contracts, and change history to choose evidence-based refactorings instead of mechanical edits.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **signature similarity**, **technical operation similarity**, and **shared business responsibility**.
- Recognize cases where two classes play the same role yet expose different interfaces, forcing callers to write `if/switch` statements or ad-hoc adapters in multiple places.
- Identify cases where methods share names like `send`, `save`, `validate`, or `process` yet differ in meaning, side effects, permissions, and postconditions.
- Verify **behavioral substitutability** (Liskov Substitution Principle, LSP), not merely whether TypeScript compiles.
- Use ports and adapters to standardize contracts **when responsibilities are genuinely equivalent**, while avoiding oversized interfaces or "fake polymorphism".
- Choose among **Rename Method**, **Change Function Declaration**, **Extract Interface**, **Adapter**, **Move Method**, **Split Interface**, or intentionally leaving interfaces separate.
- Write contract tests across implementations and check errors, side effects, empty/unsupported data, retries, versioning, and permissions.
- Plan migrations when existing callers, APIs, events, or historical data depend on the old interface.

## 2. The Problem with Inconsistent Interfaces

An interface should help its user reason clearly:

> "When I need a specific kind of work done, what contract can I invoke it with, and what is guaranteed when the call succeeds or fails?"

If multiple components provide the same capability but use differing names, parameters, return types, and error conventions without intent, callers must learn implementation specifics and repeat conversions:

~~~typescript
if (provider === "ALPHA") {
  const raw = await alpha.requestRate({ zone: "INNER", grams: 1500 });
  return raw.feeMinorVnd;
}

if (provider === "BETA") {
  const raw = await beta.calculateDelivery({
    shippingZone: "INNER",
    kilograms: 1.5
  });
  return raw.pricing.estimateVnd;
}

throw new Error("Unsupported provider");
~~~

This is an illustration, not a production adapter. The caller knows **payload details of both providers** and converts inputs manually. If this logic is duplicated across the cart page, API, background jobs, and reports, changing one provider triggers widespread edits.

Yet the opposite extreme is equally dangerous:

~~~typescript
interface AnyProcessor {
  process(payload: unknown): Promise<unknown>;
}
~~~

A `PaymentCaptureService`, an `EmailSender`, and a `SearchIndexer` could all define a `process` method, yet they **do not share a responsibility, do not have the same postconditions, and must not be substituted for one another**. Forcing all of them into `AnyProcessor` merely trades inconsistency for a nearly meaningless contract.

### 2.1. Three Levels of Similarity

| Level | Example | Should They Share an Interface? |
| --- | --- | --- |
| **Word/syntax similarity** | `send(email)` and `send(money)` | Not sufficient; usually no |
| **Technical operation similarity** | Both send HTTP POST and parse JSON | Not sufficient; transport is not a domain responsibility |
| **Shared purpose and contract** | Two providers both return an **estimated shipping quote** for equivalent inputs | Possibly, if preconditions, postconditions, and errors align |
| **Partial capability overlap** | Provider A has quote + reserve; Provider B only has quote | Extract the quote interface; do not force B to reserve |
| **Related within a workflow** | Quote, reserve, confirm shipment | Do not merge by default; they have different timing and side effects |

**"Same responsibility" is a statement about semantics and ownership of change**, not a comparison of method names.

## 3. Use Six Questions to Test Whether Responsibility Is Truly Shared

When looking at two classes, answer:

1. **Purpose:** Is the caller trying to answer the same business question or perform the same business action?
2. **Preconditions:** Do valid inputs, permissions, limits, and timing carry the same meaning?
3. **Postconditions:** On success, what must be true? On failure, what must not happen?
4. **Side effects:** Is it read-only, reserving, charging money, emitting events, or sending notifications? Can it be retried safely?
5. **Result and error types:** Can they be normalized **without losing essential information or misrepresenting facts**?
6. **Reason to change:** Are the two implementations interchangeable in the same use case, or do they merely happen to share a word?

A brief evaluation table:

| Criterion | Two Shipping Quote APIs | Quote vs. Reserve Shipment |
| --- | --- | --- |
| Caller's question | What is the estimated fee? | One asks for fee, the other books a reservation |
| Business side effect | Creates no reservation | Reserve mutates state |
| Primary input | Destination, weight, service level | Quote facts vs. command with order/key |
| Result | Estimate, currency, provider | Reservation ID / status / expiry |
| Errors | Unsupported zone, provider unavailable | Out of capacity, conflict, post-commit timeout |
| Retry | Query does not consume a reservation | Requires idempotency |
| Substitutability | Possible if estimate contracts match | Cannot substitute directly |

**Key takeaway:** If two similarly named methods fail this table, there is no reason to create a shared interface.

## 4. Substitutability Principle: Matching Types Are Not Enough

TypeScript uses structural type checking. Two objects with structurally equivalent signatures can satisfy the same interface:

~~~typescript
interface Action {
  execute(id: string): Promise<void>;
}

const sendReminder: Action = {
  async execute(id) {
    // Send a reminder for id.
  }
};

const deleteAccount: Action = {
  async execute(id) {
    // Delete account data for id.
  }
};
~~~

Both have `execute(id: string): Promise<void>`, yet they have completely **different semantics**. A caller expecting to send a reminder cannot substitute account deletion, even though the compiler raises no error.

### 4.1. Liskov Substitution Principle in Practice

One implementation can only substitute for another behind a port if **consumers still receive the guarantees the port promised**. Watch out for:

- Never quietly requiring **stronger preconditions** so requests valid under the port get unexpectedly rejected.
- Never delivering **weaker postconditions** so callers must inspect the provider type to trust the result.
- Never breaking invariants regarding state, side effects, permissions, and error details.
- Never changing unit meanings: grams vs. kilograms, integer VND vs. floating-point amounts in another currency.
- Never turning a read-only quote into a reserve or charge command.
- Never dropping support for a capability the interface claims is universal; if a provider lacks a feature, model capability support explicitly or split the port.

LSP does not require every provider to return **the same fee**: different price results are legitimately allowed. It requires the same question to be answered with **the same meaning**, such as the same currency, representation, and commitment semantics.

### 4.2. The Contract Must Carry Enough Information to Distinguish

If one provider only gives an **estimate** while another gives a **30-minute guaranteed locked rate**, do not return both as a `GuaranteedQuote`. You can:

- Unify only the truly shared part as `EstimatedQuote`.
- Separate `GuaranteedRateReservationPort` for rate-locking capability.
- Use a result type that distinguishes estimate vs. guarantee with appropriate conditions.
- If the use case strictly requires a guarantee, select only providers that satisfy that contract.

Flattening important business differences into null/defaults or a "do-anything" method creates a **falsely unified interface**.

## 5. Running Scenario: Two Carriers Quoting Fees with Different APIs

Suppose checkout needs to display an **estimated delivery fee quote** without reserving goods or shipments. The system integrates:

- **AlphaCarrier:** accepts weight in grams and `zoneCode`; returns integer VND in `feeMinorVnd`.
- **BetaCarrier:** accepts weight in kilograms and `shippingZone`; returns integer VND at `pricing.estimateVnd`.

Both APIs and figures in this lesson are **fictional for learning purposes**. For VND, the common smallest unit shown here is integer VND. Real systems must verify minor units by currency, provider API, and rounding rules before use.

### 5.1. What the Business Requires

- Input has destination `INNER`/`OUTER` and positive integer weight in grams.
- The query returns a **non-negative** estimated fee, represented as a safe integer in VND.
- The result indicates **provider**, `currency`, and `ESTIMATE` nature.
- The query creates no shipment order, makes no reservation, and deducts no inventory.
- Unsupported zones, timeouts, missing data, or malformed schemas must be expressed per contract; never silently treat fee as `0`.
- Callers do not need to know that Alpha uses grams while Beta uses kilograms.
- When placing an actual order, pricing must be re-verified or locked according to checkout rules; a quote is only a point-in-time snapshot.

### 5.2. The External APIs

~~~typescript
type Zone = "INNER" | "OUTER";

interface AlphaCarrierClient {
  requestRate(request: {
    zoneCode: string;
    weightGrams: number;
  }): Promise<unknown>;
}

interface BetaCarrierClient {
  calculateDelivery(request: {
    shippingZone: string;
    weightKilograms: number;
  }): Promise<unknown>;
}
~~~

The clients return `unknown` to emphasize that **HTTP JSON must be validated at runtime**, not merely cast to an expected type. In production, APIs also involve authentication, versioning, timeouts, cancellation, quotas, correlation IDs, and zone policies.

An illustrative Alpha response:

~~~json
{
  "feeMinorVnd": 30000
}
~~~

An illustrative Beta response:

~~~json
{
  "pricing": {
    "estimateVnd": 32000
  }
}
~~~

**Two different numbers are not a contract violation**: each carrier may quote a different fee. Both fulfill the responsibility of "returning an **estimated shipping fee** for valid input".

## 6. Shared Port: Standardizing Semantics at the Domain Boundary

~~~typescript
type ShippingQuoteRequest = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type CarrierId = "ALPHA" | "BETA";

type EstimatedShippingQuote = Readonly<{
  carrier: CarrierId;
  kind: "ESTIMATE";
  feeVnd: number;
  currency: "VND";
}>;

interface ShippingQuotePort {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
}
~~~

The port defines **responsibility**, not HTTP details:

- Input consists of quote facts, not carrier-specific structures.
- Output is an estimate meaningful to checkout.
- `kind: "ESTIMATE"` prevents confusion with locked rates or booked shipments.
- `currency: "VND"` clarifies `feeVnd`; it is not "some arbitrary number".
- Returning a Promise states the source may be async; it does **not** imply business side effects.

### 6.1. Input and Output Invariants

~~~typescript
function assertQuoteRequest(
  request: ShippingQuoteRequest
): void {
  if (
    request.zone !== "INNER" &&
    request.zone !== "OUTER"
  ) {
    throw new Error("Unsupported zone");
  }

  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    throw new Error("Invalid weight");
  }
}

function requireFeeVnd(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("Invalid carrier quote");
  }
  return value;
}
~~~

These two validation functions are illustrative. When data arrives over the network, `zone` validation still needs to happen at the real boundary. For huge weights or values exceeding provider limits, the adapter must reject them specifically; dividing to kilograms **does not guarantee** the provider supports that input.

### 6.2. What the Port Must Not Overpromise

The port above **does not promise**:

- Both providers will return the same fee.
- Providers are always available.
- Results remain guaranteed in the future.
- A quote alone suffices to book a shipment.
- Calling this query locks the price.
- The result can replace validation during checkout commit.

Declaring less—but **accurately**—is better than an interface containing guarantees implementations cannot uphold.

## 7. Adapter for AlphaCarrier

~~~typescript
class AlphaShippingQuoteAdapter implements ShippingQuotePort {
  constructor(private readonly client: AlphaCarrierClient) {}

  async quote(
    request: ShippingQuoteRequest
  ): Promise<EstimatedShippingQuote> {
    assertQuoteRequest(request);

    const raw = await this.client.requestRate({
      zoneCode: request.zone,
      weightGrams: request.weightGrams
    });

    if (
      typeof raw !== "object" ||
      raw === null ||
      !("feeMinorVnd" in raw)
    ) {
      throw new Error("Invalid Alpha quote payload");
    }

    return {
      carrier: "ALPHA",
      kind: "ESTIMATE",
      feeVnd: requireFeeVnd(raw.feeMinorVnd),
      currency: "VND"
    };
  }
}
~~~

The adapter owns the mapping between `ShippingQuoteRequest` and Alpha's concrete request. If the API changes `feeMinorVnd` to a different object structure, **only the Alpha adapter and its contract tests** need to understand the new schema, as long as the domain result's meaning stays intact.

Note: the example does not translate network errors into a specific domain error type. In production, you must define retry policies, timeouts, and "unsupported zone" versus "temporary provider failure". Exception handling is part of the contract; never collapse all errors into `feeVnd = 0`.

## 8. Adapter for BetaCarrier

~~~typescript
class BetaShippingQuoteAdapter implements ShippingQuotePort {
  constructor(private readonly client: BetaCarrierClient) {}

  async quote(
    request: ShippingQuoteRequest
  ): Promise<EstimatedShippingQuote> {
    assertQuoteRequest(request);

    const raw = await this.client.calculateDelivery({
      shippingZone: request.zone,
      weightKilograms: request.weightGrams / 1_000
    });

    if (
      typeof raw !== "object" ||
      raw === null ||
      !("pricing" in raw) ||
      typeof raw.pricing !== "object" ||
      raw.pricing === null ||
      !("estimateVnd" in raw.pricing)
    ) {
      throw new Error("Invalid Beta quote payload");
    }

    return {
      carrier: "BETA",
      kind: "ESTIMATE",
      feeVnd: requireFeeVnd(raw.pricing.estimateVnd),
      currency: "VND"
    };
  }
}
~~~

Beta accepts kilograms, so the adapter converts `weightGrams / 1_000`. The example assumes Beta's API accepts decimal kilograms with suitable precision. In real systems, **precision, billing tiers, rounding up to 0.5 kg increments, weight limits, and currency** must be verified against provider docs; do not round at the domain port if carriers follow different rules.

### 8.1. Two External Interfaces Do Not Need the Same Name

Alpha uses `requestRate`, while Beta uses `calculateDelivery`. They can stay as-is because those are **partner contracts**. The unified interface is `ShippingQuotePort.quote` at the application/domain layer—not forcing external SDKs to rename methods.

### 8.2. An Adapter Can Contain Deep Access Without Being a Smell

~~~typescript
const fee = raw.pricing.estimateVnd;
~~~

A deep property path inside a **schema-translating adapter** can be appropriate. It becomes a sign of spreading **Message Chains/Inappropriate Intimacy** only when the checkout controller, notification service, report, and business rules all read `raw.pricing.estimateVnd` directly.

### 8.3. Different Results Still Satisfy the Same Contract

Alpha might return 30,000 VND and Beta 32,000 VND for the same facts. Price differences are **valid provider characteristics**, provided shared guarantees hold: quote kind, unit, valid data, no reservation created, and errors per contract.

## 9. Caller After Standardizing the Interface

A quote comparison service can work with implementations through the port:

~~~typescript
class QuoteComparisonService {
  constructor(
    private readonly carriers:
      ReadonlyArray<ShippingQuotePort>
  ) {}

  async listQuotes(
    request: ShippingQuoteRequest
  ): Promise<ReadonlyArray<EstimatedShippingQuote>> {
    assertQuoteRequest(request);

    const results: EstimatedShippingQuote[] = [];

    for (const carrier of this.carriers) {
      results.push(await carrier.quote(request));
    }

    return results;
  }
}
~~~

This example has an **all-or-nothing contract**: if one provider throws, the function throws and returns no partial list. Completed earlier calls made no reservation under the query contract. If the product requires returning quotes from healthy carriers even when one fails, design an explicit **partial result** instead of silently swallowing every exception.

### 9.1. Do Not Hide Failures Behind a Zero Price

A flawed design:

~~~typescript
try {
  return await quotePort.quote(request);
} catch {
  return {
    carrier: "ALPHA",
    kind: "ESTIMATE",
    feeVnd: 0,
    currency: "VND"
  };
}
~~~

A price of `0` can be interpreted as free shipping. This is not a neutral fallback. If the business wants checkout to proceed when a fee cannot be calculated, the result type must express **"unable to quote"**, not fabricate a valid value.

### 9.2. Labeled Success and Failure Results

Another option when partial results are genuinely needed:

~~~typescript
type QuoteAttempt =
  | Readonly<{
      ok: true;
      quote: EstimatedShippingQuote;
    }>
  | Readonly<{
      ok: false;
      carrier: CarrierId;
      reason: "UNAVAILABLE" | "UNSUPPORTED_ZONE";
    }>;
~~~

To use this type properly, the adapter must reliably classify network vs. unsupported errors; programmer bugs or invalid input **must not automatically** be masked as `UNAVAILABLE`. Not every application is required to implement this result type.

## 10. Boundary Diagram: Unify the Domain, Keep Differences at Adapters

~~~mermaid
flowchart TB
    UI["Checkout / quote comparison"] --> P["ShippingQuotePort.quote(request)"]
    P --> A["AlphaShippingQuoteAdapter"]
    P --> B["BetaShippingQuoteAdapter"]
    A --> AC["Alpha API<br/>requestRate: grams"]
    B --> BC["Beta API<br/>calculateDelivery: kilograms"]
    A --> V["EstimatedShippingQuote<br/>feeVnd / carrier / ESTIMATE"]
    B --> V
    V --> UI
~~~

The port lets a use case depend on **one meaningful responsibility**. Each adapter remains responsible for its provider's schema, measurement units, errors, and limits.

## 11. Counter-Example: Two Methods with the Same Name but Different Responsibilities

~~~typescript
interface NotificationSender {
  send(message: {
    recipientEmail: string;
    subject: string;
    body: string;
  }): Promise<void>;
}

interface MoneyTransferService {
  send(request: {
    sourceAccountId: string;
    targetAccountId: string;
    amountMinor: bigint;
    currency: string;
  }): Promise<string>;
}
~~~

Same method name `send`, same async invocation style. Yet:

| Criterion | Send Email | Money Transfer |
| --- | --- | --- |
| Purpose | Communicate with a recipient | Alter balances or record a transfer order |
| Input | Address, subject, content | Accounts, money, permissions |
| Result | Sent / queued per contract | Transaction ID or order status |
| Retry | May send duplicate email | May transfer money twice without idempotency |
| Invariants | Consent, deliverability, template | Balances, currency, duplicate-transaction protection |
| Errors | Invalid recipient, provider unavailable | Insufficient funds, fraud review, conflict |
| Shared `send(any)` interface? | No domain value | Potentially extremely dangerous |

A generic `Sender` that strips away domain data might satisfy the compiler easily, yet consumers cannot reason safely. If there is a shared infrastructure library for HTTP transport, that belongs to a **different layer**, not evidence of shared business responsibility.

### 11.1. Sharing a Verb Is Not Enough Either

Two services both named `validate` do not necessarily share a contract:

- `ValidateEmailAddress` checks syntax or domain validity.
- `ValidatePaymentAuthorization` checks permission to create a transaction.
- `ValidateShipmentAddress` may call a partner API to verify service coverage.

If a caller swaps validator implementations without realizing differences in side effects or permissions, bugs can follow. The method name `validate` is too generic and needs **context about input and meaning**.

## 12. Quote and Reserve: Same Domain, Different Promises

A shipping provider often offers multiple capabilities:

- `quote`: query estimated fee.
- `reserve`: book space or create a shipment order.
- `confirm`: confirm dispatch.
- `cancel`: cancel a request under conditions.
- `track`: check status.

They relate to the same domain, yet **they are not one operation**.

### 12.1. Wrong Interface: Intent-Controlling Flag

~~~typescript
interface ShippingProcessor {
  process(
    input: {
      zone: string;
      weightGrams: number;
      orderId?: string;
    },
    reserve: boolean
  ): Promise<number | string>;
}
~~~

Callers must decode it manually:

- If `reserve = false` it returns a fee; if `true` it returns a reservation ID?
- When reserve fails, might a quote still succeed?
- Could a single call create side effects?
- What if `orderId` is omitted when reserving?
- Could retries write duplicates?

This is a **Boolean Parameter / Flag Argument** hiding two responsibilities. The `number | string` union also forces runtime checks at callers, and `orderId?` permits structurally invalid states.

### 12.2. Split Interfaces by Behavior

~~~typescript
interface ShippingQuotePort {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
}

type ReserveShipmentCommand = Readonly<{
  orderId: string;
  carrier: CarrierId;
  idempotencyKey: string;
  zone: Zone;
  weightGrams: number;
}>;

type ShipmentReservation = Readonly<{
  reservationId: string;
  carrier: CarrierId;
  status: "RESERVED";
}>;

interface ShipmentReservationPort {
  reserve(
    command: ReserveShipmentCommand
  ): Promise<ShipmentReservation>;
}
~~~

One provider can implement both interfaces; a quote-only provider **should not have to fake reserve** with a method throwing `NotImplementedError`. That is a sign of **violating the Interface Segregation Principle (ISP)** and can violate the shared interface's preconditions/postconditions.

### 12.3. Do Not Turn a Quote into a Reservation

If an adapter calls a booking API just to fetch a fee, a "view price" request could create a waybill or incur service charges. Naming it `quote` is not enough; contracts and tests must verify provider side effects.

A `reserve` command that times out may have succeeded on the provider side without the client receiving the response. Therefore, idempotency, reconciliation, and durable transactions are required depending on business needs. **Do not use quote tests to prove reserve safety.**

## 13. Interface Segregation: Unify What Is Shared, Do Not Force What Differs

An "everything for every carrier" interface is usually too wide:

~~~typescript
interface EveryCarrierFeature {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
  reserve(command: ReserveShipmentCommand):
    Promise<ShipmentReservation>;
  printLabel(reservationId: string):
    Promise<Uint8Array>;
  track(reservationId: string):
    Promise<string>;
  cancel(reservationId: string):
    Promise<void>;
}
~~~

If a provider has no label-printing feature, it should not write dummy methods. If the UI only needs quotes, it should not be granted access to call `cancel`.

Split by **capabilities with stable contracts**:

| Consumer | Capability Truly Needed | Suitable Port |
| --- | --- | --- |
| Shopping cart | Fee estimation | `ShippingQuotePort` |
| Order creation | Shipment booking | `ShipmentReservationPort` |
| Warehouse label printing | Generate shipping label | `ShipmentLabelPort` |
| Order tracking | Retrieve delivery status | `ShipmentTrackingPort` |
| Delivery cancellation | Request shipment cancellation | `ShipmentCancellationPort` |

You do not need to create every port upfront without use cases. Split only when there are **differences in responsibility, permissions, or support**, not "one interface per method".

### 13.1. One Class May Implement Multiple Ports

If Alpha supports both quote and reserve, a single adapter implementation can provide both capabilities. That is fine. What should be avoided is **forcing a consumer that only needs quotes to depend on the entire feature set** of the adapter.

### 13.2. Unsupported Capabilities Must Be Modeled Properly

If Beta only quotes for `INNER` zones, decide the contract:

- `ShippingQuotePort.quote` accepts any `Zone` but explicitly returns **unsupported zone** via a clearly defined error.
- Or the port exposes **capabilities/coverage** and consumers only call for supported zones.
- Or Beta is only registered for use cases where it actually fits.

Do not return a fake price to hide missing capability, and do not promise a provider supports all zones when it does not.

## 14. Shared Responsibility and Same Reason to Change

A very useful question to ask:

> "If a business requirement changes, must these two classes change **for the same kind of reason**? Or do they just happen to use a similar verb?"

Consider this ticket:

> "The cart must compare estimated fees between Alpha and Beta; when changing providers, the UI must not edit payload mappings."

This ticket suggests both Alpha and Beta supply the **quote capability** for the use case. A unified port helps reduce coupling.

Now consider another ticket:

> "When a customer confirms an order, the shipment must be reserved once, preventing duplicates on network timeout."

This is **reserve**, not quote. Adding a `reserve` flag to quote could cause price-lookup callers to trigger unintended side effects.

### 14.1. Reasons-to-Change Table

| Change | Alpha Quote Adapter | Beta Quote Adapter | Quote Domain/Use Case | Reserve Workflow |
| --- | --- | --- | --- | --- |
| Alpha renames `feeMinorVnd` field | Yes | No | No, if contract holds | No |
| Beta changes weight unit | No | Yes | No, if adapter converts accurately | Possibly separate |
| Cart wants to display currency | Maybe if missing from source | Maybe | View may change | No |
| Add a new delivery zone | Maybe | Maybe | Domain type may change | Maybe |
| Change reserve idempotency | No | No | No | Yes |
| Change quote timeout | Maybe | Maybe | Policy may change | Not by default |
| Add a third quote carrier | Usually no | Usually no | Register new adapter | No, if quote-only |

If changing **Alpha's schema** forces every other component to change, that signals the interface is leaking details. If changing a **shared pricing policy** legitimately updates contracts in several places, do not automatically call that Shotgun Surgery.

## 15. Three Signs of a "Falsely Unified" Interface

### 15.1. Type or Provider Flags Inside Every Method

~~~typescript
function getQuote(provider: string, input: unknown) {
  if (provider === "ALPHA") {
    // Alpha-only details.
  } else if (provider === "BETA") {
    // Beta-only details.
  }
}
~~~

If the same `if/switch` appears across UI, API, worker, and reports, callers may be depending directly on provider specifics. An adapter/registry at the composition root can isolate the differences.

However, a switch **centralized at the provider selection point** is not automatically a smell; the system has to pick an implementation somewhere. The problem is **provider-specific logic scattered across consumers**, not the existence of a single selection step.

### 15.2. Methods with Optional Parameters Used Only by One Implementation

~~~typescript
interface ConfusingQuote {
  quote(input: {
    zone: string;
    grams?: number;
    kilograms?: number;
    customerToken?: string;
    betaPlanCode?: string;
  }): Promise<number>;
}
~~~

A caller wanting a quote has to know "Alpha uses grams, Beta uses kilograms." This is not a shared contract—it is a **union of provider-specific parameters**.

### 15.3. Results with Fields That Are Never Meaningful Together

~~~typescript
type AmbiguousResult = {
  price?: number;
  deliveryCost?: number;
  reservationId?: string;
  errorCode?: string;
};
~~~

Consumers must write `if (provider === ...)` or fallback `price ?? deliveryCost ?? 0`. It can mistake **0** for valid free shipping, or treat a reservation ID as a quote. Separate results by **business semantics**, using a discriminated union when states truly differ.

## 16. Similarity Does Not Mandate Inheritance

A class sharing an interface with another class does not have to inherit from a base class.

Options:

| Option | When to Consider | Risk |
| --- | --- | --- |
| **Rename Method** | Same responsibility, differing call names in the same codebase | Breaking change for public callers |
| **Extract Interface** | Multiple implementations fulfill the same contract | Interface designed too broadly |
| **Adapter** | External SDK differs in schema/names/units | Adapter hides critical errors or adds overhead |
| **Strategy** | Multiple algorithmic variants for the same task | Strategy per constant turns into boilerplate |
| **Polymorphism** | Callers can swap implementations by behavior | Forcing subtypes that break the contract |
| **Composition** | A class coordinates multiple independent capabilities | May add unnecessary layers |
| **Shared pure function** | Two places genuinely share the exact same rule | Accidentally merging rules with different versions |
| **Keep two interfaces** | Only syntactic similarity, different responsibilities | May leave acceptable technical duplication |

Inheritance is a tool, not a goal. Two carriers can both implement `ShippingQuotePort` via **structural typing/composition** without inheriting from an `AbstractCarrier` class stuffed with state, retries, loggers, tokens, policies, and unrelated methods.

### 16.1. "Alternative Classes with Different Interfaces"

This is a common code smell when **two classes serve the same role in a use case yet are invoked via different method sets**, forcing code to branch by object type. Approaches can include:

- Rename/Change Function Declaration for contracts in owned code.
- Extract Interface expressing shared behavior.
- Adapter when SDKs/legacy APIs cannot be edited.
- Extracting variations into purposeful strategies.

Always verify **they truly share the same responsibility**. Otherwise, renaming them to look alike only makes the code harder for readers to understand.

### 16.2. Consumer-Driven Rather Than Provider-Driven Abstractions

`AlphaCarrier` and `BetaCarrier` might expose dozens of APIs: rate quoting, waybill booking, status tracking, label printing. The domain does not need one giant `Carrier` interface containing everything.

The "compare quotes" use case needs `ShippingQuotePort`. The "book shipment" use case needs `ShipmentReservationPort`. **Consumer-responsibility-driven ports** prevent changing the whole application when a provider adds an unrelated API.

## 17. Contract Tests: Verifying Implementations Are Substitutable

An implementation qualifies as a `ShippingQuotePort` when it satisfies the same **contract invariants**. Unit testing against a fake only shows the caller uses the interface properly—it does not prove real adapters map schemas correctly.

### 17.1. Shared Invariant Helper

~~~typescript
function assertEstimatedQuote(
  quote: EstimatedShippingQuote,
  expectedCarrier: CarrierId
): void {
  expect(quote.carrier).toBe(expectedCarrier);
  expect(quote.kind).toBe("ESTIMATE");
  expect(quote.currency).toBe("VND");
  expect(Number.isSafeInteger(quote.feeVnd)).toBe(true);
  expect(quote.feeVnd).toBeGreaterThanOrEqual(0);
}
~~~

This is **part of the shared contract**, not enough to verify exact amounts or side effects. Dedicated tests are required for each carrier's payload and units.

### 17.2. Alpha Adapter Tests

~~~typescript
describe("AlphaShippingQuoteAdapter", () => {
  it("maps rate response to a VND estimate", async () => {
    const requestRate = jest.fn().mockResolvedValue({
      feeMinorVnd: 30_000
    });
    const adapter = new AlphaShippingQuoteAdapter({
      requestRate
    });

    const result = await adapter.quote({
      zone: "INNER",
      weightGrams: 1_500
    });

    expect(requestRate).toHaveBeenCalledWith({
      zoneCode: "INNER",
      weightGrams: 1_500
    });
    expect(result.feeVnd).toBe(30_000);
    assertEstimatedQuote(result, "ALPHA");
  });

  it("rejects an invalid provider amount", async () => {
    const adapter = new AlphaShippingQuoteAdapter({
      requestRate: async () => ({
        feeMinorVnd: -20
      })
    });

    await expect(adapter.quote({
      zone: "INNER",
      weightGrams: 1_500
    })).rejects.toThrow("Invalid carrier quote");
  });
});
~~~

Tests must also cover missing fields, wrong currency if the provider returns currency, timeouts, and "unsupported zone" states. With mocked providers, the tests above primarily verify mapping; **contract tests against official sandboxes/fixtures** are what confirm real provider schemas.

### 17.3. Beta Adapter and Unit Conversion Tests

~~~typescript
describe("BetaShippingQuoteAdapter", () => {
  it("converts grams to kilograms and normalizes the quote", async () => {
    const calculateDelivery = jest.fn().mockResolvedValue({
      pricing: {
        estimateVnd: 32_000
      }
    });
    const adapter = new BetaShippingQuoteAdapter({
      calculateDelivery
    });

    const result = await adapter.quote({
      zone: "OUTER",
      weightGrams: 1_500
    });

    expect(calculateDelivery).toHaveBeenCalledWith({
      shippingZone: "OUTER",
      weightKilograms: 1.5
    });
    expect(result.feeVnd).toBe(32_000);
    assertEstimatedQuote(result, "BETA");
  });

  it("rejects a payload without a valid price", async () => {
    const adapter = new BetaShippingQuoteAdapter({
      calculateDelivery: async () => ({
        pricing: {}
      })
    });

    await expect(adapter.quote({
      zone: "INNER",
      weightGrams: 1_000
    })).rejects.toThrow("Invalid Beta quote payload");
  });
});
~~~

Keep in mind in tests: converting from `grams` to `kilograms` can change meaning if Beta's API only accepts fixed increments or rounds up internally. If the contract requires billable weight, the policy must state rounding rules explicitly rather than testing only a single 1.5 kg example.

## 18. Consumer-Level Tests: Agnostic to Concrete Providers

~~~typescript
describe("QuoteComparisonService", () => {
  it("uses the same contract for both providers", async () => {
    const alpha: ShippingQuotePort = {
      quote: async () => ({
        carrier: "ALPHA",
        kind: "ESTIMATE",
        feeVnd: 30_000,
        currency: "VND"
      })
    };

    const beta: ShippingQuotePort = {
      quote: async () => ({
        carrier: "BETA",
        kind: "ESTIMATE",
        feeVnd: 32_000,
        currency: "VND"
      })
    };

    const service = new QuoteComparisonService([alpha, beta]);
    const result = await service.listQuotes({
      zone: "INNER",
      weightGrams: 1_500
    });

    expect(result).toEqual([
      {
        carrier: "ALPHA",
        kind: "ESTIMATE",
        feeVnd: 30_000,
        currency: "VND"
      },
      {
        carrier: "BETA",
        kind: "ESTIMATE",
        feeVnd: 32_000,
        currency: "VND"
      }
    ]);
  });

  it("returns an empty list when no providers are configured", async () => {
    const service = new QuoteComparisonService([]);
    await expect(service.listQuotes({
      zone: "INNER",
      weightGrams: 1_500
    })).resolves.toEqual([]);
  });
});
~~~

Per the example contract, an empty provider list returns `[]`, not a `0` fee. A real product might choose a `NO_PROVIDERS_CONFIGURED` error instead of an empty list; document that rule from requirements. Never assume "no quote available" means "free shipping".

### 18.1. Prefer Testing Behavior Over Hardcoding Implementation Names

Callers can receive Alpha or Beta via dependency injection without knowing any SDK names. Consumer tests should assert domain results and guaranteed errors. Adapter tests verify payloads and conversions; do not force UI tests to construct `raw.pricing.estimateVnd` responses.

### 18.2. Testing When a Provider Does Not Support an Input

If Beta does not support `OUTER`, contract tests must verify it **reports unsupported per the contract** rather than returning `0` or fabricating a price. The consumer decides whether to display "quote unavailable" or omit that provider. Exact implementation depends on the agreed result/error type.

## 19. LSP: Testing Behaviors Not Visible in the Signature

A function callable via `ShippingQuotePort` is not automatically a valid implementation. Consider these cases:

| Case | Could TypeScript Miss It? | Why It Violates the Contract or Requires Redesign |
| --- | --- | --- |
| Returning USD amount while setting `currency: "VND"` | Yes | Wrong currency unit |
| Fetching a quote and implicitly calling `reserveShipment` | Yes | Query causes business side effects |
| Returning a negative number or `NaN` | Yes | Breaks value invariants |
| Returning `0` on timeout | Yes | Fabricates a valid price |
| Requiring `orderId` even though port only asks for zone + weight | Yes if implementation throws at runtime | Strengthens preconditions |
| Returning a locked price when contract promises an estimate | Not strictly a violation, but semantics must be clear | Offers stronger capability, must not mislead callers |
| Dropping outer-zone support when port promises all zones | Yes | Fails input domain |
| Emitting `ShipmentReserved` during a query | Yes | Unexpected side effect |
| Reading cache without tenant when pricing depends on tenant | Yes | Can leak or mix data |
| Lacking retry protection on reserve command | Yes | Duplicate side effects on timeout |

**Matching signatures is not enough.** LSP must be evaluated via preconditions, postconditions, errors, side effects, and what consumers are entitled to rely on.

### 19.1. Do Not Force Every Provider to Have the Same Limits

Provider A may cap at 20 kg while Provider B caps at 30 kg. If the port promises quotes for all positive weights, both cannot fully satisfy the contract. You need to:

- Narrow the port's input domain to what is genuinely shared (if reasonable).
- Separate capability/coverage queries before invoking.
- Model unsupported states explicitly in the contract.
- Register adapters only for use cases/scopes they can satisfy.

What you must **not** do is silently clamp 25 kg down to 20 kg "to make them match".

## 20. Do Not Conflate Technical Errors with Business Rejections

An adapter can encounter:

- **Validation error**: invalid input.
- **Unsupported capability**: provider does not serve the requested zone.
- **Unavailable**: network timeout / carrier maintenance.
- **Invalid provider payload**: malformed response schema or invalid fee.
- **Rate limited**: quota exceeded.
- **Business rejection**: provider rejects after policy evaluation.
- **Unknown outcome**: write command was sent, commit status unknown.

A shared interface should express what consumers **need to distinguish**. Not every exception needs a complex hierarchy, yet never compress errors with different consequences into `false` or `0` when doing so leads to wrong decisions.

### 20.1. Quote Queries and Reserve Commands Need Different Error Classifications

For quotes, a timeout usually only means the fee could not be fetched. For reserve, a timeout **might have already created a reservation** in the external system. Catching both and returning `tryAgain: true` can be dangerous if reserve lacks idempotency.

### 20.2. Empty-Provider State

`[]` from `listQuotes` could mean:

- No providers configured.
- All providers do not serve the zone.
- All providers are currently failing.
- User lacks permission to view.
- Missing input.

If the product needs to distinguish these, return a result type with appropriate reasons. Returning just `[]` is only reasonable when the **use case contract** states "no display options available" and other failures are handled elsewhere.

## 21. Inconsistent Interfaces Can Be Name Drift, Not Architecture

Not every case needs adapters or domain ports. For instance, in a codebase owned by the team:

~~~typescript
class UserRepository {
  findById(id: string): Promise<User | null> {
    throw new Error("Example");
  }
}

class OrderRepository {
  getOrder(id: string): Promise<Order | null> {
    throw new Error("Example");
  }
}
~~~

Both look up an entity by ID, yet **UserRepository and OrderRepository are not interchangeable**. If `findById` and `getOrder` hurt convention consistency, **Rename Method** can improve internal consistency without creating a shared `IRepository<unknown>`.

### 21.1. Consistent Naming Has Value, Without Equating Responsibilities

A convention where `findById` returns `null` on absence and `getById` throws helps callers understand contracts. Conversely, using both arbitrarily forces API users to read implementations to guess.

Unifying names should go hand in hand with **unifying not-found semantics, errors, and side effects**. Do not rename every `get` method to `find` in one big PR without checking callers.

### 21.2. Do Not Force One Interface onto Every Repository

User and Order have different invariants, relationships, storage mechanisms, and permissions. A generic repository at the infrastructure layer may have its own rationale, yet it must not be treated as the default answer whenever "both methods are queries".

## 22. Evidence-Based Refactoring Workflow

### Step 1 — Pick a Real Flow or Ticket

For example:

> "Add Carrier Beta to the fee comparison page without letting the checkout controller know about kilograms or Beta's pricing schema. Must not create a shipment when merely viewing fees."

From the ticket, infer the goal of **shared quote responsibility**, not standardizing every shipping API.

### Step 2 — Locate Callers and Existing Contracts

Inspect call sites of `requestRate`, `calculateDelivery`, duplicated fee calculations, error handling, and `if/switch` provider selections. Review SDK/provider contracts, consumers, tests, and supported versions.

### Step 3 — Build a Semantic Comparison Table

Record purpose, inputs, outputs, units, currency, permissions, errors, side effects, consistency, timeouts, and retry safety. If two implementations cannot honor the same promise, **stop merging the interface** or narrow the shared portion honestly.

### Step 4 — Choose the Smallest Meaningful Consumer Contract

For example, `ShippingQuotePort.quote(ShippingQuoteRequest)` returning `EstimatedShippingQuote`. Do not include `reserve` in the same port because the cart does not need it.

### Step 5 — Write Characterization Tests

Test current mappings and real edge cases: 0 grams, fractional weights, negative fees, missing response fields, provider unavailable, and unsupported currency. If old code had a bug, document it explicitly as a bug fix; avoid calling policy changes pure refactoring.

### Step 6 — Write Adapters Without Changing Public SDKs

Keep Alpha/Beta APIs untouched at the boundary. Map to domain inputs/outputs and validate at runtime. Do not let peripheral data leak into presenters or use cases.

### Step 7 — Migrate Callers One by One

Try migrating the cart page first. If a historical report needs booked fees, **do not** switch it to the live quote query just to share an interface. It has a different responsibility.

### Step 8 — Add Per-Implementation Contract Tests

Run shared invariants against Alpha/Beta, plus unit- and schema-specific tests. With real providers, use sandboxes or valid fixtures; do not assume mocks alone prove integration contracts.

### Step 9 — Review the Diff and Measure Impact

Does a Beta schema change still force edits in the checkout UI? Are provider-specific branches appearing where providers should be unknown? Were pointless abstractions added or error details lost?

### Step 10 — Preserve Compatibility Where Needed

If the old interface is public, you may need wrappers, API versioning, a deprecation plan, and a consumer inventory. Never delete methods called by plugins, jobs, or external clients without verification.

## 23. Impact of Versioning and Historical Data

Estimated quotes and booked shipping charges are two different kinds of data:

~~~typescript
type EstimatedShippingQuote = Readonly<{
  carrier: CarrierId;
  kind: "ESTIMATE";
  feeVnd: number;
  currency: "VND";
}>;

type BookedShippingCharge = Readonly<{
  kind: "BOOKED";
  orderId: string;
  carrier: CarrierId;
  chargedFeeVnd: number;
  currency: "VND";
  rateVersion: string;
}>;
~~~

If a provider later raises prices, **do not recompute booked orders** using current `quote` calls. History must store fee snapshots or rate-version details sufficient for contract reconciliation.

### 23.1. Adapters Must Manage Multiple Schemas If Legacy Data Exists

Carrier Beta might change from `pricing.estimateVnd` to `quote.totalMinorVnd` in API v2. The adapter or a versioned decoder may need to support both per contract. Never use a cast to "make them match" and accidentally misread units.

### 23.2. Public APIs Can Be Intentionally Non-Uniform

If API v1 exposes `shippingFee` while API v2 exposes `deliveryEstimate`, protect v1 consumers as long as support obligations remain. An internal domain port can standardize internally without breaking public JSON immediately.

## 24. Relationship to Module Code Smells

| Code Smell | Situation Where It May Appear | Diagnostic Question |
| --- | --- | --- |
| **Long Method** | Controller contains `if provider` chains, unit conversions, response parsing, formatting, and retries | Are multiple responsibilities mixed together? |
| **Large Class** | `CarrierManager` holds quote, reserve, payment, email, and track for all providers | Do behavior groups have independent reasons to change? |
| **Duplicate Code** | Multiple callers copy schema/fee mappings and conditional logic | Is there shared knowledge needing one source of truth? |
| **Feature Envy** | Checkout service digs deep into carrier SDK structures to calculate fees itself | Should mapping/policy live in an adapter or domain? |
| **Shotgun Surgery** | Beta renaming a field forces UI, API, report, and worker edits together | Can Beta's schema be isolated in an adapter? |
| **Repeated Conditionals** | Multiple places have `switch (provider)` making the same choice | Where should implementation selection be centralized? |
| **Message Chains** | Callers read `response.data.pricing.total...` | Can schema traversal be hidden inside an adapter? |
| **Inappropriate Intimacy** | Consumers know provider state, units, and internals | Do they know more than they need to? |
| **Inconsistent Interfaces** | Two implementations of the same responsibility use different names/contracts; or a shared interface misrepresents semantics | Are they truly behaviorally substitutable? |

### 24.1. Do Not Confuse Duplicate Code with "Similar-Looking Operations"

Two places calling `send` is not meaningful Duplicate Code if one sends email and the other transfers money. Two places converting **grams to kilograms for the same provider** can be duplicated knowledge worth centralizing in an adapter.

### 24.2. Do Not Confuse Shotgun Surgery with Genuine Feature Expansion

Adding a new shipping method may require pricing, UI, fulfillment, notifications, and migrations. Those are multiple contracts **legitimately extended**, not necessarily a bad interface. However, changing one Beta field name forcing edits across all four components signals unwanted coupling.

### 24.3. Do Not Fix Large Class with an Even Wider Interface

`ICarrierEverything` might group common methods into one interface, yet **fails to separate responsibilities**. If many consumers only need quotes, use a narrow quote port and keep the reserve workflow separate.

## 25. Metrics for Measuring Improvement

There is no threshold like "more than three differently named methods must be merged." You can track:

| Signal | Potential Meaning | Limitation |
| --- | --- | --- |
| Provider-specific branches in consumers | Adapter differences may be leaking | Selecting providers at the composition root can be valid |
| Locations parsing Alpha/Beta schemas | Mapping may be scattered | Adapters can legitimately span multiple files/tests |
| Times adding a provider forces UI edits | Missing shared port | UI might legitimately change for a genuinely new feature |
| Count of `NotImplementedError` methods | Interface includes non-universal capabilities | Some APIs legitimately report unsupported states |
| Count of provider-specific optional fields | Contract is too vague | Optionals may be needed for real domain reasons |
| Count of `any/unknown` types outside adapters | External data is not yet normalized | `unknown` at boundaries is good for validation |
| Bugs from unit or currency mix-ups | Contract lacks explicit units | Root causes must be verified via tests/logs |
| Change coupling between SDK and domain | External schema leaking outward | Public contracts may be legitimately coupled |
| Contract test coverage | Are implementations verified equally? | Coverage does not guarantee assertions are right |
| Stability of consumer contracts | Callers change less for internals | Must weigh added latency or complexity |

**A reasonable indicator** is that adding a new quote provider only requires a new adapter, registration, and contract tests when the quote use case is unchanged. Never turn that into a goal of "adding any provider without ever touching the domain": when a provider brings genuinely new capabilities, contracts may need to expand or split.

## 26. Common Mistakes

### Mistake 1 — Merging Two Classes Merely Because They Share a Method Name

`send(email)` and `send(money)` share no domain responsibility. Creating `ISender<any>` destroys semantics and permission boundaries.

### Mistake 2 — Aligning Names While Forgetting Pre/Post-Conditions

Renaming `calculateDelivery` to `quote` does not make it equivalent if it still creates reservations or returns fees without currency.

### Mistake 3 — Forcing Capability-Lacking Providers to Implement Dummy Methods

`printLabel() { throw new Error("Not supported"); }` signals an overly broad interface if the port promises every carrier prints labels.

### Mistake 4 — Returning `null`/`0` for All Errors

No quote available, network error, unsupported zone, and legitimate free shipping mean different things. Contracts must preserve enough information for callers to decide correctly.

### Mistake 5 — Stuffing All Provider Fields into One Parameter Bag

`quote({ grams?, kilograms?, alphaToken?, betaPlanCode? })` forces consumers to understand providers. Shared ports should use domain units and concepts; adapters convert.

### Mistake 6 — Using a Boolean Flag to Merge Query and Command

`processShipping(input, true/false)` hides the difference between checking a fee and booking with side effects. Separate methods/ports with explicit names and contracts.

### Mistake 7 — Creating Inheritance for Simple Mappings

A small adapter or mapper function can be easier to maintain than an abstract class tree with complex hooks. Pick an abstraction level matching real needs.

### Mistake 8 — Relying Only on TypeScript Compilation

The same `execute(id)` shape could send a reminder or delete an account. LSP requires **behavioral** equivalence, not just structural matching.

### Mistake 9 — Swapping Provider APIs Across All Consumers at Once

When an external library is an uncontrolled dependency, use an adapter and migrate callers incrementally. Do not edit fictional SDKs just to match naming.

### Mistake 10 — Using Live Quotes for Historical Charges

Orders with locked prices must use appropriate snapshots/rate versions, not recompute via current estimate APIs.

### Mistake 11 — Ignoring Unsupported Provider Zones or Weights

A port with a shared input domain must specify unsupported behavior. Never silently clamp weights or pick another zone just to "keep the interface unified".

### Mistake 12 — Assuming Every Adapter Needs Identical Retries

Quote queries and reserve commands carry different risks. Providers also have differing rate limits and idempotency APIs. Contracts may unify **observable behavior**, while internal retries must respect each provider.

### Mistake 13 — Renaming Many Methods Without Checking Consumers

A method in a public API may be called by external clients or plugins outside the repo. Versioning and deprecation are needed when contracts are published.

### Mistake 14 — Minimizing Interface Count at All Costs

One giant interface can look "clean" in a diagram while widening access and coupling consumers to unneeded capabilities. Interface segregation serves responsibility, not line count.

### Mistake 15 — Maximizing Interface Count at All Costs

A pure helper used within one module does not automatically need an interface, abstract factory, registry, and adapter. Extra layers must defend a justified boundary.

## 27. Case-Study Exercises

### Case A — Two Quote Providers, Different API Names

Alpha has `requestRate(zone, grams)`, Beta has `calculateDelivery(zone, kilograms)`; both return VND estimates without reserving.

**Hint:** Same domain responsibility. Create `ShippingQuotePort` and two adapters standardizing units, schemas, and errors. Do not force partner SDKs to rename methods.

### Case B — Sending Mail and Transferring Money Both Named `send`

A team wants `ISender<T>` to reuse a shared controller for both actions.

**Hint:** Responsibilities, permissions, retry risks, and postconditions differ. Transport/observability infrastructure can be reused, but do not treat the two domain actions as substitutable.

### Case C — Fee-Only Provider

Beta only provides quotes; Alpha supports both quote and reserve. The team requires every adapter to implement `CarrierService` with both methods.

**Hint:** Split capabilities/ports. Beta implements quote only; do not write a dummy reserve method throwing from an interface that promises reservation.

### Case D — Responses Differ in Field Names

Alpha uses `feeMinorVnd`; Beta uses `pricing.estimateVnd`. The UI currently has `if (provider)` in three places to parse them.

**Hint:** This is a schema difference that can be isolated in adapters. Write per-adapter mapping tests and shared contract tests; the UI should receive only domain quotes.

### Case E — Two Methods Named `validate`

One validator checks local inputs; one calls a remote API and may write a business audit record.

**Hint:** Do not rush to share an interface if side effects, timeouts, permissions, and errors differ. Consider splitting `parse/validateLocal` and `verifyWithProvider` with clear contracts.

### Case F — Estimate Treated as a Locked Price

One carrier returns an estimate; another returns a 15-minute locked rate only when creating a reservation. The team wants a single `feeVnd` result ignoring this distinction.

**Hint:** Do not erase decision-critical data. You can unify estimates for read-only views, while separating rate-locking/reservation into commands and expiry policies.

### Case G — Adding a Measurement Unit

Beta switches to accepting kilograms in 0.5 kg increments; domain input remains grams. The adapter currently divides by `/1000`.

**Hint:** Verify conversion/rounding rules against provider and pricing contracts. Do not round up system-wide if only Beta requires it. Test boundaries like 499/500/501 grams per real policy.

### Case H — Generic Repository

`UserRepository.findById` and `OrderRepository.findById` share `string -> entity | null` signatures. The team wants to merge them into `Repository<unknown>`.

**Hint:** Similar retrieval mechanics do not equal shared domain responsibility. Naming conventions can be aligned, yet permissions, invariants, and schemas may still require separate ports.

### Case I — Runtime LSP Violation

An adapter returns `feeVnd: 0` whenever a network timeout occurs, while the contract treats `0` as valid free shipping.

**Hint:** Not equivalent in postconditions. Distinguish quote-retrieval errors from valid `0` fees, and add timeout tests.

### Case J — Retrying a Reserve Command

A client times out after a `reserve` call, and the service retries without an idempotency key.

**Hint:** A reservation may already have been created. Deduplication/reconciliation contracts and integration tests are needed. Never apply query retry rules to commands.

### Case K — Duplicated Provider Selection Across Layers

UI, controller, job, and report each have `switch(provider)` to call Alpha/Beta. The team wants one giant switch for all features.

**Hint:** Quote adapter selection can live at the composition root/registry behind a narrow port. Do not bundle quote, reserve, tracking, and payment into one God Service just to have a single switch.

### Case L — Provider Schema Change

Beta changes its response from `pricing.estimateVnd` to `quote.amountMinorVnd`, breaking 14 modules.

**Hint:** Identify where external schema leaked; move mapping into an adapter protected by contract tests. Fourteen consumers should not know raw API variants.

### Case M — No Configured Providers

`QuoteComparisonService([])` returns `[]`. A PM asks to display "Free shipping."

**Hint:** `[]` means no quote options, not a `0` fee. Decide UI/error/empty-state behavior from requirements; do not change the output's meaning.

### Case N — Changing a Public Method

API v1 exposes `getShippingCost`, while new code uses `quote`. An older client still calls v1.

**Hint:** Provide a compatibility adapter, versioning, or deprecation plan; do not delete public methods simply because newer names look nicer.

### Case O — Interface with Many Optional Fields

`ShippingProcessor.process({ orderId?, grams?, kg?, quoteOnly?, labelFormat? })` is used for quote, reserve, and label printing.

**Hint:** The interface mixes multiple responsibilities and invalid parameter combinations. Split requests/commands and ports by capability; use discriminated unions when states share a domain yet require different fields.

### Case P — Only One Implementation and One Caller

A pure function `calculateTax(amount, rate)` in one module is called once. The team wants to add a port, adapter, and factory to "standardize interfaces".

**Hint:** There is no evidence polymorphism or external-source isolation is needed. A well-named function and appropriate tests may be the better choice.

## 28. Decision Checklist

- [ ] Did I start from **use cases and responsibilities**, rather than matching method names?
- [ ] Have I checked inputs, outputs, pre/post-conditions, errors, side effects, and permissions?
- [ ] Are both implementations genuinely **behaviorally substitutable** within the same consumer?
- [ ] Did I avoid merging read-only quotes with write reservations merely because both involve shipping?
- [ ] Do I know which capabilities are shared and which belong to only one provider?
- [ ] Does the port use domain units and concepts instead of forcing consumers to know SDK schemas?
- [ ] Do adapters validate API payloads at runtime instead of blindly casting `unknown`?
- [ ] Did I avoid faking a `0` fee for timeouts, unsupported cases, or missing responses?
- [ ] Are currency and measurement units explicitly defined, converted, and rounded per real contracts?
- [ ] Did I apply interface segregation when consumers need only part of a capability?
- [ ] Did I avoid writing `NotImplementedError` for methods the interface promises to support?
- [ ] Do I have shared contract tests alongside adapter-specific mapping/unit/error tests?
- [ ] Did I test that queries produce no business side effects when required by the contract?
- [ ] Do I treat retry/idempotency differently for queries versus commands?
- [ ] Did I avoid turning the new interface into `AnyProcessor`, `EverythingContext`, or a God Service?
- [ ] Did I avoid forcing inheritance when adapters, composition, or pure functions are clearer?
- [ ] Did I check callers, change history, errors, and data contracts before renaming public APIs?
- [ ] Did I account for historical data, locked fees, and version policies when unifying results?
- [ ] Did I distinguish behavior-preserving refactoring from bug fixes or business policy changes?
- [ ] Do I measure improvement by **responsibility-aligned change scope, contract clarity, and correctness**, not merely shared interface count?

## 29. Conclusion

**Two interfaces should be unified when they represent the same responsibility and can uphold the same behavioral contract for consumers.** Method names, parameter counts, or both making HTTP calls are not enough. Two carriers may have different APIs and schemas yet both provide **estimated rate quotes**, so a shared port and adapters decouple checkout from partner details. Conversely, quoting and reserving are distinct promises even though both belong to shipping; sending email and transferring money are not the same responsibility just because both have a `send` method.

Verify purpose, pre/post-conditions, errors, side effects, permissions, versioning, and substitutability before choosing Rename Method, Extract Interface, Adapter, Strategy, or Split Interface. **Unifying truly shared responsibilities while preserving meaningful differences**, backed by contract tests and consumer checks, reduces coupling and change-induced bugs without creating an abstraction that "looks neat on a diagram yet fails in reality."

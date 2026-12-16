# Splitting Interfaces or Adapters to Isolate Differences That Must Be Preserved

A team is integrating two shipping carriers. Carrier A returns the fee and delivery days immediately when the API is called. Carrier B only accepts the request, returns a tracking ticket, and sends the fee later via callback. To make both carriers share "the same interface", legacy code forces both to implement `quote(): Promise<ShippingQuote>`. Carrier B's adapter returns `feeVnd = 0` and `etaDays = 0` before a result exists, misleading checkout into thinking the order already has a free quote.

This is an example of **Inconsistent Interfaces**, yet the problem is not simply forcing every method to have the same name. There are two kinds of differences: **representational differences** such as `weight_g` vs. `weight_kg` can be **isolated with an Adapter**; **semantic differences** such as *returning a price immediately* vs. *only acknowledging receipt of a request* must be **kept explicit in the contract**, either by **splitting interfaces** or by using a result type that distinguishes states.

This lesson belongs to the **Inconsistent Interfaces** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains you to recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify responsibility and maintainability risks using context, tests, and metrics, and choose refactorings instead of mechanical edits. This lesson focuses on **splitting interfaces or adapters to isolate differences that must be preserved**: standardizing what is truly equivalent, exposing what is not equivalent, and protecting consumers from ambiguity.

## Learning Objectives

After this lesson, you can:

1. Recognize inconsistent interfaces across names, parameters, types, ordering, states, and error conditions.
2. Distinguish **syntactic/representational differences** from **differences in capability and completion timing** that cannot be honestly normalized away.
3. Choose among **Rename/Align Methods, Adapter, Interface Segregation, Facade, and Anti-corruption Layer** based on responsibility boundaries.
4. Design ports with **accurate contracts**: returning a ready quote differs from returning a pending request reference.
5. Use **state-discriminated result types** instead of `null`, `0`, or fake exceptions to hide an unavailable capability.
6. Write tests for unit mappings, contracts, errors, compatibility, callbacks, and asynchronous states.
7. Execute safe interface migrations, preserving legacy APIs when needed and versioning only when observable semantics actually change.

## 1. Consistency Means Consistency in Meaning, Not Just Signatures

Two methods can look different yet fulfill **the same contract**:

~~~typescript
// API A (illustrative): weight in grams.
carrierA.quote({ zone_code: "L", weight_g: 1250 });

// API B (illustrative): weight in decimal kilograms.
carrierB.requestRate({
  region: "near",
  weight_kg: "1.250",
  client_request_id: "quote-17"
});
~~~

They differ in **field names, units, and timing model**. The first two differences can be mapped if you know the exact semantics, value domains, and precision. The third difference must be preserved: the first call can return `feeVnd`; the second call only confirms **the request was accepted**.

A good interface clearly answers:

- **What do inputs represent?** Delivery zone, weight, units, IDs, and trusted sources.
- **What do outputs promise?** Final price, temporary estimate, pending request, or error?
- **When does the operation complete?** After the HTTP response or after an event/webhook?
- **Which errors can occur?** Invalid input, provider rejection, timeout, duplicate request, state not ready.
- **Who owns the lifecycle?** Use case, domain object, external adapter, or async workflow?

Giving methods the same name while making different promises is **false consistency**. Conversely, two methods having different names because they carry **different meanings** can be good design.

### 1.1. Signals Worth Investigating

| Symptom | Risk | What to Verify |
| --- | --- | --- |
| Same business task, one place uses `calculateFee`, another uses `getCost` | Consumers must memorize each class's API | Do they truly share one responsibility and semantics? |
| Parameters are grams in one place, kilograms or reversed order in another | Passing wrong units and data | Can an adapter or value object normalize them? |
| `0` means both free shipping and "price not yet available" | Wrong billing or wrong reporting | Is a separate `PENDING` state needed? |
| One implementation throws `NotSupported` for half the interface | Interface is too wide for real capabilities | Should ports be split by capability? |
| Every controller has `if (provider === ...)` to parse JSON | Vendor knowledge leaking into core | At which boundary should an adapter live? |
| API V1 and V2 differ in field names/`null` | Legacy consumers break when domain changes | Are versioned serializers needed? |
| Method returns `Promise<void>` for one provider and a receipt for another | Callers cannot tell how far the operation completed | Should the contract/lifecycle be redefined? |
| Same interface, yet one adapter retries and another does not | Side effects and idempotency differ | Who owns retry policies and transaction boundaries? |

Do not conclude every difference is a smell. **Intentional differences with explicit contracts** may need to stay so business behavior is not distorted.

## 2. Two Kinds of Differences: Representation vs. Semantics

### 2.1. Differences That Can Be Normalized

A translation makes sense when two representations express **the same entity or value**:

| Inside Core | At External Boundary | Isolation Mechanism |
| --- | --- | --- |
| `zone: "LOCAL"` | `zone_code: "L"` | Verified enum mapping |
| `weightGrams: 1250` | `weight_kg: "1.250"` | Lossless supported unit conversion |
| `feeVnd: 45000` | `total_vnd: 45000` | Field rename, integer and unit validation |
| `etaDays: 3` | `eta_days: 3` | Contract-backed field translation |
| Vendor error `BAD_ZONE` | Domain error `UnsupportedDeliveryZone` | Policy-table error mapping |

An adapter can hide these differences from core if the mapping is **complete, transparent, and data-preserving**. A mapping that drops units, precision, or states is no longer a pure refactoring.

### 2.2. Differences That Must Be Kept Because They Are Not Equivalent

| Difference | Why It Cannot Be Forced with a Simple Rename | Design Direction |
| --- | --- | --- |
| A returns quote immediately; B returns a callback ticket | A ticket is **not** a price | Separate ports or `READY/PENDING` outcome |
| One carrier creates labels; another only quotes fees | Real capabilities differ | Split interfaces by capability |
| One API returns *estimated fee*; another returns *committed fee* | Different commitment levels | Types and method names expose semantics |
| One operation is idempotent; another repeats side effects | Retries can write duplicates | Separate operation / idempotency policy |
| One supports cancellation; another does not | `cancel()` cannot be implemented honestly | Extract `Cancellable` or declare capabilities clearly |
| One is transactionally synchronous; another is eventual | Different data observation ordering | Separate state and event contracts |

**Principle:** Adapters should only create *genuine equivalence*. When data or behavior is not equivalent, **express the difference in types, methods, states, or boundaries** rather than hiding it in fallbacks.

## 3. Pre-Refactoring Diagnosis: One Interface Equating Two Promises

Suppose the application requests shipping quotes by `LOCAL/REMOTE` zone and integer weight in grams. Carrier A returns `total_vnd` and `eta_days` in the response. Carrier B returns a `ticket` to deliver the result later via callback.

~~~typescript
type Zone = "LOCAL" | "REMOTE";

type QuoteInput = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

// Legacy design: forces every provider to return a price immediately.
interface UniversalQuoteProvider {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}
~~~

This is a **false promise interface** when a provider only supports asynchronous requests. A suspicious piece of code:

~~~typescript
class BetaFakeQuoteAdapter implements UniversalQuoteProvider {
  constructor(private readonly beta: BetaCarrierSdk) {}

  async quote(input: QuoteInput): Promise<ShippingQuote> {
    await this.beta.requestRate({
      region: input.zone === "LOCAL" ? "near" : "far",
      weight_kg: String(input.weightGrams / 1000),
      client_request_id: "temp"
    });

    // Wrong: no price exists yet, yet fabricates a valid-looking price.
    return { feeVnd: 0, etaDays: 0 };
  }
}
~~~

`BetaCarrierSdk` will be defined in the later example. This snippet is **intentionally an anti-example and must never be used in production**. Besides equating `PENDING` with free shipping, it reuses `client_request_id: "temp"` across calls, breaking provider idempotency and correlation semantics.

A caller might write:

~~~typescript
const quote = await provider.quote(input);
if (quote.feeVnd === 0) {
  showFreeShippingBadge();
}
~~~

For A, `0` can be a genuine fee. For B, the fake `0` makes the UI falsely claim **a free shipping price is already available**. This is not a naming bug; this is a **contract bug** that can corrupt checkout outcomes.

### 3.1. Map of Difference Leakage

~~~mermaid
flowchart TD
  OLD["UniversalQuoteProvider.quote() → ShippingQuote"] --> A["Carrier A: has fee + ETA"]
  OLD --> B["Carrier B: only has ticket"]
  B --> FAKE["Adapter fakes fee=0, ETA=0"]
  FAKE --> WRONG["Checkout misunderstands: price already ready"]
~~~

Identify **which information does not yet exist** before choosing a return type. You cannot "normalize" a fee the provider has not calculated yet.

## 4. Target Design: Split Into Two Ports by Real Capability

If a use case has two business paths—getting an immediate quote versus submitting a deferred request—express them as **two small contracts**.

~~~typescript
type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

type QuoteInput = Readonly<{
  zone: "LOCAL" | "REMOTE";
  weightGrams: number;
}>;

// Promises a ready quote when the Promise resolves.
interface InstantRatePort {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}

// Promises only that the provider accepted the request.
type PendingReceipt = Readonly<{
  providerReference: string; // internal only, not returned directly to clients
}>;

interface DeferredRatePort {
  submit(
    input: QuoteInput,
    correlationId: string
  ): Promise<PendingReceipt>;
}
~~~

Neither interface tries to carry every capability. `InstantRatePort` **does not require** `submit()`, and `DeferredRatePort` **does not promise** `quote()` returns a price when the provider only issues tickets.

### 4.1. Flow After Splitting

~~~mermaid
flowchart LR
  UI["API / Use case"] --> SELECT{"Select rate source"}
  SELECT -->|A| INSTANT["InstantRatePort"]
  SELECT -->|B| DEFER["DeferredRatePort"]
  INSTANT --> AADAPTER["AlphaAdapter"]
  DEFER --> BADAPTER["BetaAdapter"]
  AADAPTER --> AEXT["Carrier A API"]
  BADAPTER --> BEXT["Carrier B API"]
  INSTANT --> READY["READY: fee + ETA"]
  DEFER --> PENDING["PENDING: quoteId"]
  BEXT -.-> WEBHOOK["Webhook verified"]
  WEBHOOK --> STORE["Quote state / completion"]
~~~

Carrier selection should be made by the application using **verified routing, config, and permissions**, rather than letting clients send arbitrary provider names to reach external contracts. Both ports face the core; adapters are where vendor-specific dialects are understood.

### 4.2. You Can Still Return One Union When Consumers Need a Unified Output

Splitting ports at the integration layer does not prevent the application service from returning **one state-explicit outcome**:

~~~typescript
type QuoteOutcome =
  | Readonly<{
      kind: "READY";
      quote: ShippingQuote;
    }>
  | Readonly<{
      kind: "PENDING";
      quoteId: string;
    }>;
~~~

Using `kind` forces callers to **handle both states** via TypeScript narrowing. `PENDING` **contains no fake zero fee or fake ETA**. Using a union does not turn an async provider into a sync one; it simply clarifies observable state at the application boundary.

## 5. Keep Domain Types and Validation in Core, Vendor Details in Adapters

To connect all examples cleanly, consider the types of this illustrative system. Several snippets repeat `QuoteInput`, `ShippingQuote`, and port names so each section reads standalone; **in a real project, declare shared types once** and import them into adapters, use cases, and tests:

~~~typescript
type Zone = "LOCAL" | "REMOTE";

type QuoteInput = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

function assertQuoteInput(input: QuoteInput): void {
  if (input.zone !== "LOCAL" && input.zone !== "REMOTE") {
    throw new Error("Unsupported delivery zone");
  }
  if (
    typeof input.weightGrams !== "number" ||
    !Number.isSafeInteger(input.weightGrams) ||
    input.weightGrams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
}

function assertShippingQuote(quote: ShippingQuote): void {
  if (
    !Number.isSafeInteger(quote.feeVnd) ||
    quote.feeVnd < 0 ||
    !Number.isSafeInteger(quote.etaDays) ||
    quote.etaDays < 0
  ) {
    throw new Error("Invalid shipping quote");
  }
}
~~~

This is the **lesson specification**: weight must be a positive safe integer in grams; VND fee is a non-negative integer; ETA is a non-negative integer number of days. In a real application, clarify whether ETA means **calendar days, business days, or an estimate**, whether it can be `null`, and whether the price includes VAT or surcharges. Do not equate two fields merely because both are named `etaDays`.

### 5.1. Runtime Types Differ from Static TypeScript Types

`type QuoteInput` does not validate JSON arriving over the network. A request might send `{zone:"LOCAL",weightGrams:"1250"}` without a compiler error at an `unknown` boundary. API adapters should parse runtime data before invoking the use case.

~~~typescript
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (!isRecord(raw)) throw new Error("Invalid request");
  const zone = raw.zone;
  const weightGrams = raw.weight_grams;

  if (zone !== "LOCAL" && zone !== "REMOTE") {
    throw new Error("Invalid request zone");
  }
  if (
    typeof weightGrams !== "number" ||
    !Number.isSafeInteger(weightGrams) ||
    weightGrams <= 0
  ) {
    throw new Error("Invalid request weight");
  }
  return { zone, weightGrams };
}
~~~

The parser accepts `weight_grams` per the **illustrative API request** and converts it to core's `weightGrams`. If an older API accepted numeric strings or kilograms, tightening this rule **changes behavior** and requires a compatibility review first. For instance, do not silently introduce stricter validation into a live system.

## 6. Adapter A: Normalize Representation When Semantics Already Match

Fictional carrier Alpha accepts `zone_code`, `weight_g` and returns an immediate quote:

~~~typescript
type AlphaRateRequest = Readonly<{
  zone_code: "L" | "R";
  weight_g: number;
}>;

interface AlphaCarrierSdk {
  quote(request: AlphaRateRequest): Promise<unknown>;
}

class ProviderProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ProviderProtocolError";
  }
}

function parseAlphaQuote(raw: unknown): ShippingQuote {
  if (
    !isRecord(raw) ||
    typeof raw.total_vnd !== "number" ||
    typeof raw.eta_days !== "number"
  ) {
    throw new ProviderProtocolError("Invalid Alpha quote response");
  }

  const quote: ShippingQuote = {
    feeVnd: raw.total_vnd,
    etaDays: raw.eta_days
  };

  try {
    assertShippingQuote(quote);
  } catch {
    throw new ProviderProtocolError("Invalid Alpha quote value");
  }
  return quote;
}

class AlphaRateAdapter implements InstantRatePort {
  constructor(private readonly sdk: AlphaCarrierSdk) {}

  async quote(input: QuoteInput): Promise<ShippingQuote> {
    assertQuoteInput(input);
    const raw = await this.sdk.quote({
      zone_code: input.zone === "LOCAL" ? "L" : "R",
      weight_g: input.weightGrams
    });
    return parseAlphaQuote(raw);
  }
}
~~~

Vendor classes and protocols here are **fictional for learning**, not documentation of a real carrier SDK. The adapter is responsible for **field/enum mapping, response validation, and isolating protocol errors**. Core receives a semantically stable `ShippingQuote` without knowing Alpha calls remote zones `"R"`.

### 6.1. Why Is the Response Still Treated as `unknown`?

Even when an SDK declares its TypeScript response as `{total_vnd:number}`, runtime data can deviate due to version drift, downtime, schema drift, or invalid values. Across an external boundary, **runtime validation** inside the adapter is safer than blindly casting `as ShippingQuote`.

`ProviderProtocolError` in this example illustrates classifying **contract-violating responses**; in production, distinguish timeouts, rejections, rate limits, and protocol errors per retry and circuit-breaker policies instead of catching everything and returning `0`.

### 6.2. Translating Names Is Not Translating Meaning

If `Alpha.eta_days` is actually **business days** while core `etaDays` means **calendar days**, the one-to-one mapping above is wrong. Before standardizing, check with the provider to verify how ETA is calculated and which fields are guaranteed. Matching names do not create equivalence.

## 7. Adapter B: Convert Units, Yet Preserve Pending State

Fictional carrier Beta takes kilograms as a **decimal string with exactly three decimal places** and a per-request correlation ID. It returns only a pending ticket.

~~~typescript
type BetaRateRequest = Readonly<{
  region: "near" | "far";
  weight_kg: string;
  client_request_id: string;
}>;

interface BetaCarrierSdk {
  requestRate(request: BetaRateRequest): Promise<unknown>;
}

function gramsToKgDecimalString(grams: number): string {
  if (
    !Number.isSafeInteger(grams) ||
    grams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
  const whole = Math.floor(grams / 1000);
  const fraction = String(grams % 1000).padStart(3, "0");
  return whole + "." + fraction;
}

function parseBetaAcceptance(raw: unknown): PendingReceipt {
  if (
    !isRecord(raw) ||
    typeof raw.ticket !== "string" ||
    raw.ticket.length === 0
  ) {
    throw new ProviderProtocolError("Invalid Beta ticket");
  }
  return { providerReference: raw.ticket };
}

class BetaRateAdapter implements DeferredRatePort {
  constructor(private readonly sdk: BetaCarrierSdk) {}

  async submit(
    input: QuoteInput,
    correlationId: string
  ): Promise<PendingReceipt> {
    assertQuoteInput(input);
    if (correlationId.length === 0) {
      throw new Error("Missing correlation id");
    }
    const raw = await this.sdk.requestRate({
      region: input.zone === "LOCAL" ? "near" : "far",
      weight_kg: gramsToKgDecimalString(input.weightGrams),
      client_request_id: correlationId
    });
    return parseBetaAcceptance(raw);
  }
}
~~~

For `1250` grams, the adapter sends `"1.250"` kg. Building a **decimal string** preserves the three fractional digits required by the example contract; `String(grams / 1000)` produces `"1.25"`, which is mathematically equal yet **violates the promised format**. If a real API uses floats, different rounding/precision, or volumetric weight, write the mapper to match that exact contract.

**Key point:** `BetaRateAdapter.submit()` returns `PendingReceipt`, not `ShippingQuote`. The ticket only proves the provider **accepted the request**—not that a fee was calculated, not that a price was locked, and not that the order was approved for payment.

### 7.1. Bind the Correlation ID to the Right Lifecycle

`client_request_id` must not be hardcoded across users. It must tie to **a defined business request** with idempotency semantics matching the vendor API. Retrying **the same operation** usually reuses the same idempotency key if that matches the provider contract; a brand-new quote needs a distinct ID. You cannot choose a retry strategy from a field name alone.

`providerReference` is **internal** data for callback reconciliation. The public API should return a system-managed `quoteId`, without necessarily exposing internal vendor ticket codes.

## 8. Application Service Coordinating Two Capabilities Without Lying to Callers

The use case can pick Alpha or Beta and return a `QuoteOutcome`:

~~~typescript
type QuoteProvider = "ALPHA" | "BETA";

type QuoteOutcome =
  | Readonly<{ kind: "READY"; quote: ShippingQuote }>
  | Readonly<{ kind: "PENDING"; quoteId: string }>;

interface QuoteProgressStore {
  markPending(
    quoteId: string,
    providerReference: string
  ): Promise<void>;
}

function assertNever(value: never): never {
  throw new Error("Unsupported provider: " + String(value));
}

class RequestShippingQuote {
  constructor(
    private readonly instant: InstantRatePort,
    private readonly deferred: DeferredRatePort,
    private readonly progress: QuoteProgressStore
  ) {}

  async execute(
    provider: QuoteProvider,
    input: QuoteInput,
    quoteId: string
  ): Promise<QuoteOutcome> {
    assertQuoteInput(input);
    if (quoteId.length === 0) {
      throw new Error("Missing quote id");
    }

    switch (provider) {
      case "ALPHA":
        return {
          kind: "READY",
          quote: await this.instant.quote(input)
        };
      case "BETA": {
        const accepted = await this.deferred.submit(input, quoteId);
        await this.progress.markPending(
          quoteId,
          accepted.providerReference
        );
        return { kind: "PENDING", quoteId };
      }
      default:
        return assertNever(provider);
    }
  }
}
~~~

The use case distinguishes states while each adapter handles carrier details. Consumers must check `outcome.kind`; nowhere does `PENDING` default to `feeVnd = 0`.

**Important limitation of illustrative code:** `submit()` and `markPending()` cross **two systems** without a shared transaction. If the provider accepts the request yet the database fails to save the ticket, an **orphaned quote** can occur. Production requires **persisting a durable intent record before calling the provider, idempotency, retries/reconciliation, and handling early callbacks** per the real API. The snippet above shows responsibility separation, **not a complete crash- or network-safe pattern**.

### 8.1. Observable State Table

| Outcome | What Does the System Know for Sure? | What Should UI/Checkout Do? |
| --- | --- | --- |
| `READY` | Fee and ETA are valid under source contract | Display quote; still requires validity/locking policy |
| `PENDING` | Request was accepted with `quoteId` | Display processing state; do not treat as free |
| `FAILED` in stored state, if any | Quote failed under defined rules | Let user retry or choose another provider per contract |
| `EXPIRED` in stored state, if any | Result is no longer valid | Do not use stale result for payment |

`FAILED` and `EXPIRED` are **workflow design possibilities** not yet declared in the simplified `QuoteOutcome` above. A full system needs a persisted progress model with a state machine, timeouts, and idempotency—never fold workflow states into a fake `ShippingQuote`.

## 9. Asynchronous Callbacks Are a Separate Contract

With Carrier Beta, the callback can arrive **seconds later, multiple times, out of order, or after the client request has finished**. Parsing callbacks belongs to the **adapter/webhook boundary**, not an immediate `quote()` method.

~~~mermaid
sequenceDiagram
  participant Client
  participant App as Shipping Use Case
  participant Beta as Carrier Beta
  participant Store as Quote Store
  Client->>App: Request quote (quoteId)
  App->>Beta: submit(input, correlationId)
  Beta-->>App: accepted(ticket)
  App->>Store: markPending(quoteId, ticket)
  App-->>Client: PENDING(quoteId)
  Beta-->>App: verified callback(ticket, result)
  App->>Store: idempotent transition to READY
  Client->>App: getQuote(quoteId)
  App-->>Client: READY(fee, ETA) once completed
~~~

This diagram shows the **happy-path flow**; it does not imply callbacks always arrive after `markPending` finishes. Real implementations must handle **early callbacks, duplicate callbacks, delayed events, retries, and failover**.

### 9.1. Validation and Safety at the Webhook Boundary

A sound boundary must:

1. **Authenticate the callback source** via signature/secret or vendor-specified verification, never trusting an arbitrary `ticket` string.
2. Parse the `unknown` runtime body, checking fields, units, and value ranges.
3. Look up the internal quote via safely managed ticket/correlation mappings.
4. Verify tenant/request ownership, version, and allowed state transitions.
5. Record the result **idempotently**: duplicate callbacks must not double-charge or emit duplicate events.
6. Never overwrite a finalized `READY` quote on a late callback without an explicit versioning policy.
7. Log and record metrics enough for reconciliation without leaking sensitive data.

If the provider callback sends `fee_cents` or `eta_business_days`, the adapter must resolve **semantic differences** before creating `ShippingQuote`. If exact conversion is impossible, preserve the data in an appropriate type rather than **forcing it into integer VND or calendar-day ETA**.

### 9.2. Do Not Treat Callbacks Like Stateless "Real-Time" Values

A `GET /quote/{id}` endpoint can return `PENDING` or `READY`. Even if `getQuote()` returns a union, states still need proper persistence and reconciliation. Do not rely on a module-level `currentQuote` variable, because concurrent requests and processes will overwrite state; if quotes matter, use properly scoped persistence/state storage.

## 10. Interface Segregation: Do Not Force Every Provider to Support Every Operation

An overly broad interface typically breeds fake implementations:

~~~typescript
interface ShippingEverything {
  quote(input: QuoteInput): Promise<ShippingQuote>;
  createLabel(orderId: string): Promise<string>;
  cancelShipment(shipmentId: string): Promise<void>;
  track(shipmentId: string): Promise<string>;
}

class QuoteOnlyCarrier implements ShippingEverything {
  async quote(_input: QuoteInput): Promise<ShippingQuote> {
    return { feeVnd: 50_000, etaDays: 3 };
  }
  async createLabel(_orderId: string): Promise<string> {
    throw new Error("Not supported");
  }
  async cancelShipment(_id: string): Promise<void> {
    throw new Error("Not supported");
  }
  async track(_id: string): Promise<string> {
    throw new Error("Not supported");
  }
}
~~~

This is an **Interface Segregation Principle (ISP)** smell: callers only needing quotes depend on a contract covering label creation, cancellation, and tracking, while the provider cannot implement the rest.

### 10.1. Split by Client Needs

~~~typescript
interface InstantRatePort {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}

interface LabelCreationPort {
  createLabel(orderId: string): Promise<{
    labelId: string;
  }>;
}

interface ShipmentTrackingPort {
  track(shipmentId: string): Promise<{
    status: "IN_TRANSIT" | "DELIVERED";
  }>;
}

// Each use case receives only the port it actually needs.
class ShowShippingPrice {
  constructor(private readonly rates: InstantRatePort) {}

  quote(input: QuoteInput): Promise<ShippingQuote> {
    return this.rates.quote(input);
  }
}
~~~

This illustrates **capability separation**—it does not claim every carrier shares identical tracking/status semantics. If a carrier has `UNKNOWN`, `RETURNED`, or async tracking, model and adapt accurately. One provider supporting all three can implement multiple interfaces; a quote-only provider is never forced to implement nonexistent operations.

### 10.2. Are Optional Methods the Solution?

~~~typescript
interface CarrierMaybe {
  quote?(input: QuoteInput): Promise<ShippingQuote>;
  createLabel?(orderId: string): Promise<string>;
}
~~~

Optional methods can make sense in a **dynamic capability-discovery registry**. However, if every caller must write `if (carrier.quote)` and guess fallback logic, conditionals spread across modules (**Repeated Conditionals/Shotgun Surgery**). If a use case **strictly requires** an immediate quote, inject `InstantRatePort` directly instead of letting the compiler accept a provider without `quote()`.

### 10.3. What Counts as "Splitting Too Much"?

You do not need one interface per method when operations genuinely share **one contract and lifecycle**. For example, an `OrderRepository` with `load()` and `save()` for the same aggregate can make sense. ISP is not "one method per interface"; the goal is **not forcing consumers to depend on capabilities they do not use or providers cannot honestly supply**.

## 11. How Adapter, Facade, Policy, and Strategy Differ

| Technique | Main Problem It Solves | What It Does Not Solve Alone |
| --- | --- | --- |
| **Adapter** | Translates between core's contract and an external system's dialect | Providers having fundamentally different business capabilities |
| **Anti-corruption Layer** | Isolates external models/terminology from the domain, possibly via multiple adapters | Inventing data the provider never produced |
| **Interface Segregation** | Splits contracts by caller need and implementation capability | Converting vendor-specific JSON or units |
| **Facade** | Provides a stable front end to a subsystem | Guaranteeing all subsystems share semantics |
| **Strategy/Polymorphism** | Swaps implementations of **the same behavior** under a contract | Substituting non-equivalent behaviors |
| **Domain Policy** | Encapsulates a business rule with clear owner and version | Translating vendor protocols |
| **Mapper/Serializer** | Translates domain ↔ API/DB schemas | Isolating async workflows or transactions |
| **Versioned API** | Manages public contract evolution | Substituting for choosing the right internal abstraction |

A thin Adapter can be highly valuable even if it only maps a few fields: it keeps vendor naming out of core. A Facade may forward many methods while shielding a public API; do not delete it as a Middle Man if real consumers rely on it. Conversely, a `UniversalCarrierStrategy` riddled with `throw NotSupported` is usually a **forced abstraction**, not good polymorphism.

### 11.1. When Only Method Naming Needs Alignment

If two internal classes share **the same actual contract**, the same owner, and differ only in `getTotal()`/`calculateTotal()`, a **Rename Method** or **Align Signatures** refactoring may suffice. Avoid building Adapters, interface hierarchies, or factories when no real boundary exists.

### 11.2. When Public Differences Must Be Preserved

If consumers already call `getTotal()` on API V1, renaming it immediately can break SDKs. You can add the new method, keep the old method **forwarding as a compatibility adapter**, and deprecate on a schedule. A forwarding method with a **valid public contract** is not automatically a Middle Man to delete.

## 12. Contract Testing: Proving Adapters Do Not Lose Information

Every Adapter needs tests for **core input → vendor request**, **vendor response → core output**, and error/invalid-data paths.

### 12.1. Alpha Adapter Tests

Vitest example; assumes types and classes are imported from earlier sections:

~~~typescript
import { describe, expect, it, vi } from "vitest";

describe("AlphaRateAdapter", () => {
  it("converts Zone and grams and receives accurate VND fee", async () => {
    const sdk: AlphaCarrierSdk = {
      quote: vi.fn(async (_request: AlphaRateRequest) => ({
        total_vnd: 45_000,
        eta_days: 3
      }))
    };
    const adapter = new AlphaRateAdapter(sdk);

    await expect(adapter.quote({
      zone: "LOCAL", weightGrams: 1250
    })).resolves.toEqual({
      feeVnd: 45_000,
      etaDays: 3
    });

    expect(sdk.quote).toHaveBeenCalledWith({
      zone_code: "L",
      weight_g: 1250
    });
  });

  it("rejects wrong type or negative fee", async () => {
    const sdk: AlphaCarrierSdk = {
      quote: async () => ({
        total_vnd: "-100", eta_days: 3
      })
    };
    await expect(new AlphaRateAdapter(sdk).quote({
      zone: "REMOTE", weightGrams: 1250
    })).rejects.toThrow(ProviderProtocolError);
  });
});
~~~

Expected values in tests come from **the illustrative contract**, not by running the same adapter twice. The test checks `ProviderProtocolError` for malformed response shapes; real runtime testing also needs timeouts, rate limits, network failures, and vendor error codes.

### 12.2. Beta Adapter and Unit Conversion Tests

~~~typescript
describe("BetaRateAdapter", () => {
  it("preserves 3 decimal digits for kg and returns only receipt", async () => {
    const requestRate = vi.fn(
      async (_request: BetaRateRequest) => ({
        ticket: "beta-ticket-17"
      })
    );
    const adapter = new BetaRateAdapter({ requestRate });

    await expect(adapter.submit(
      { zone: "REMOTE", weightGrams: 1250 },
      "quote-17"
    )).resolves.toEqual({
      providerReference: "beta-ticket-17"
    });

    expect(requestRate).toHaveBeenCalledWith({
      region: "far",
      weight_kg: "1.250",
      client_request_id: "quote-17"
    });
  });

  it("rejects empty ticket", async () => {
    const adapter = new BetaRateAdapter({
      requestRate: async () => ({ ticket: "" })
    });

    await expect(adapter.submit(
      { zone: "LOCAL", weightGrams: 1000 },
      "quote-18"
    )).rejects.toThrow(ProviderProtocolError);
  });
});
~~~

Adapter B **has no fee test** because the `submit` API **does not return a fee yet**. When a completion callback arrives, the parser and state-transition handler need dedicated tests for fee, ETA, signature verification, duplicate deliveries, and idempotency. Never write a test forcing `submit()` to return `0` and treat that as the contract.

### 12.3. State-Boundary Tests at the Use Case

~~~typescript
describe("RequestShippingQuote", () => {
  it("keeps PENDING without fabricating a 0 fee", async () => {
    const progress = {
      markPending: vi.fn(async (
        _id: string,
        _reference: string
      ) => {})
    };
    const instant: InstantRatePort = {
      quote: async () => ({ feeVnd: 0, etaDays: 0 })
    };
    const deferred: DeferredRatePort = {
      submit: async () => ({
        providerReference: "beta-ticket-17"
      })
    };

    const useCase = new RequestShippingQuote(
      instant, deferred, progress
    );
    const outcome = await useCase.execute(
      "BETA",
      { zone: "REMOTE", weightGrams: 1250 },
      "quote-17"
    );

    expect(outcome).toEqual({
      kind: "PENDING",
      quoteId: "quote-17"
    });
    expect("quote" in outcome).toBe(false);
    expect(progress.markPending).toHaveBeenCalledWith(
      "quote-17", "beta-ticket-17"
    );
  });
});
~~~

In this test `instant.quote` is an uncalled fake; the fake returning `0` **does not mean real Carrier A is always free**. What is protected is that Beta's flow never fabricates a `ShippingQuote` and `providerReference` stays in internal persistence.

To protect the opposite direction, verify that a **genuine available 0 VND price** still returns `READY`, rather than being misread as `PENDING`:

~~~typescript
it("ALPHA with genuine 0 fee still returns READY", async () => {
  const quote = vi.fn(async (_input: QuoteInput) => ({
    feeVnd: 0,
    etaDays: 0
  }));
  const instant: InstantRatePort = { quote };
  const deferred: DeferredRatePort = {
    submit: async () => {
      throw new Error("Deferred provider was not selected");
    }
  };
  const progress = {
    markPending: vi.fn(async (
      _id: string,
      _reference: string
    ) => {})
  };

  const outcome = await new RequestShippingQuote(
    instant, deferred, progress
  ).execute(
    "ALPHA",
    { zone: "LOCAL", weightGrams: 1250 },
    "quote-free-1"
  );

  expect(outcome).toEqual({
    kind: "READY",
    quote: { feeVnd: 0, etaDays: 0 }
  });
  expect(quote).toHaveBeenCalledOnce();
  expect(progress.markPending).not.toHaveBeenCalled();
});
~~~

### 12.4. Protecting Public API/Response Contracts

If the public API supports both states, it can define a V2 response like:

~~~typescript
type QuoteResponseV2 =
  | Readonly<{
      state: "ready";
      fee_vnd: number;
      eta_days: number;
    }>
  | Readonly<{
      state: "pending";
      quote_id: string;
    }>;

function toQuoteResponseV2(
  outcome: QuoteOutcome
): QuoteResponseV2 {
  if (outcome.kind === "READY") {
    return {
      state: "ready",
      fee_vnd: outcome.quote.feeVnd,
      eta_days: outcome.quote.etaDays
    };
  }
  return {
    state: "pending",
    quote_id: outcome.quoteId
  };
}
~~~

If API V1 previously **only returned ready quotes**, adding `state:"pending"` to the same response is a **change in observable semantics**. Never silently alter V1; use versioning or a verified compatibility path. Calling either port under a unified name does not make external APIs automatically accept a new union.

## 13. Safe Interface Migration: expand → migrate → contract

An Inconsistent Interfaces refactoring can touch **APIs, plugins, SDKs, DI registrations, and stored data**. Sequence changes so consumers do not break.

### 13.1. Expand: Introduce New Contracts Alongside Existing Ones

1. Define `InstantRatePort`, `DeferredRatePort`, and `QuoteOutcome`.
2. Build Adapters A and B with validation and error mapping.
3. Preserve existing V1 facades/APIs for previously promised legacy flows.
4. Add V2 or a dedicated endpoint for asynchronous quote requests if V1 lacks those semantics.
5. Add per-version consumer and contract tests.

### 13.2. Migrate: Move Callers in Controlled Steps

| Consumer Group | Before | Move To | What Must Be Verified |
| --- | --- | --- | --- |
| Instant quotes via Alpha | Calls universal `quote()` | `InstantRatePort.quote()` | Fee/ETA, errors, and units unchanged |
| Quotes via Beta | Uses fake `0` price | `DeferredRatePort.submit()` and `PENDING` state | No checkout payment while price is unavailable |
| External API V1 | Expects fee always present | Preserve V1 behavior or versioned rollout | No schema-breaking fields/states added |
| API V2 | Did not exist | Typed `READY`/`PENDING` | Clients handle both states |
| Callback processing job | Uses vendor ticket directly | `ticket ↔ quoteId` mapping, verified events | Idempotency, tenant, reconciliation |
| Reports and stored data | May treat `fee=0` as free | Distinguish pending vs. free shipping | Legacy data migration per spec |

### 13.3. Contract: Remove Legacy Interfaces When Dependencies Are Gone

Remove `UniversalQuoteProvider` or old facades only after:

- No internal callers, plugins, SDKs, or external consumers still require that contract.
- Historical data is classified: real `0` fees vs. past fake `0` fees **cannot be inferred from the amount alone**.
- DI, configs, and feature flags are migrated with appropriate runtime tests.
- Telemetry and correlation can reconcile pending quotes and errors.
- A rollback plan exists that does not lose state or spawn duplicate quotes.

Never migrate every `fee_vnd=0` row to `PENDING` blindly: some orders **genuinely had free shipping**. Provenance or extra data is needed to classify them.

## 14. When Splitting Interfaces Is Not the Solution

### 14.1. Only Internal Naming Differs

Two functions `priceFor()` and `getPrice()` have identical inputs/outputs, the same owner, and no external consumers. A unified rename with tests suffices; adding an Adapter only creates a new Middle Man layer.

### 14.2. Two Policies with Different Owners Coincidentally Share Code

`MembershipDiscount` and `EmployeeBenefit` both return 10% today yet are owned and evolved independently by different teams. Forcing them into a `CommonDiscountStrategy` can cause **inappropriate coupling**. Similar names do not demand shared implementations.

### 14.3. The Domain Should Not Know About Vendors

Sometimes people design `Order.quoteViaAlpha()` and `Order.quoteViaBeta()` just to avoid adapters. That makes the domain entity depend on vendor names instead of letting the application layer choose ports. Domain entities should hold order invariants; adapters handle vendor dialects and use cases orchestrate.

### 14.4. An Interface Has Multiple Methods Belonging to One Lifecycle

Do not split `beginTransaction`, `commit`, and `rollback` into separate interfaces if they belong to one **Unit of Work** with clear invariants and lifecycle. Splitting methods mechanically can make it harder for callers to preserve the required sequence.

### 14.5. A Boundary Already Protects Against a Framework

A thin `RepositoryPort` with only `load/save` can keep the domain decoupled from an ORM. Removing it and letting controllers or entities call the ORM directly yields fewer files at the cost of worse layer dependencies. **Thinness does not prove redundancy.**

## 15. Typical Traps When "Unifying" Interfaces

### Trap A — Normalizing Nonexistent Data

Returning `feeVnd=0` or `etaDays=0` for a pending provider. Use `PENDING` and compute a price only after a verified completion event arrives.

### Trap B — Using Ambiguous `null` Instead of Explicit States

`feeVnd: null` could mean unknown, not applicable, or error. When cases behave differently, use a discriminated union or explicit state rather than forcing callers to guess.

### Trap C — Overly Wide Interfaces with Dummy `NotSupported` Methods

Having every carrier implement `quote/createLabel/cancel/track` when only a subset is supported. Split by **real capabilities**; never make a quote-only use case depend on missing methods.

### Trap D — Mapping Numbers While Dropping Units

Reading `1.250` kg as `1.250` grams, or VND as cents. Use unit-explicit field names/types or value objects and test boundaries and round-trip conversions where appropriate.

### Trap E — Losing Precision When Changing Representations

`Number(bigintValue)` or decimal → floating-point conversions can lose precision. Adapters must respect vendor value ranges and monetary contracts instead of silencing the compiler with `as number`.

### Trap F — Collapsing All Errors into One Fallback

Timeouts, invalid schemas, and provider rejections have **different retry semantics**. Returning `0` for all errors prevents callers from distinguishing them and can cause billing mistakes.

### Trap G — Cramming Callback Logic into an Immediate-Return Method

A webhook arriving later cannot be treated as the response of the original HTTP call without an explicitly designed wait/guarantee mechanism. Use workflow state, correlation, and proper consumer updates.

### Trap H — Returning Raw Vendor Tickets in Public APIs

Vendor references may be unstable, leak sensitive information, or change format. Return an internal `quoteId` and store the mapping in persistence.

### Trap I — Building a Universal Service with Endless Flags

`quote(provider, waitForCallback, allowCancel, useKg, isV2, ...)` stuffed with Booleans obscures semantics. When callers have different needs, explicit ports/commands are easier to test.

### Trap J — Versioning Internal APIs When Only an Adapter Is Needed

If only `zone_code` changes to `zone` at a vendor boundary while public responses stay unchanged, do not break API V1. Use an Adapter to keep core stable.

### Trap K — Ignoring Plugin and DI Consumers

An interface that looks internal may be implemented by plugins or resolved by a DI container. Changing signatures without migration causes build/runtime failures in external consumers.

### Trap L — Splitting Every Method into a Pointless Abstraction

ISP protects clients from unneeded capabilities; it does not require an interface per getter. Too many indirection layers become **Speculative Generality/Middle Man**.

### Trap M — Holding Request State in Shared Mutable Singletons

Adapters or strategies can be singletons if stateless; never store mutable `currentTenantId`, `currentZone`, or `pendingTicket` on a shared instance. Per-call data belongs to the request/command or proper scope.

### Trap N — Treating Compilation Tests as Sufficient

Two adapters implementing the same interface and compiling cleanly can still map zones wrongly, swap units, or confuse `PENDING` with `READY`. Test **runtime contracts and observable behavior**.

## 16. Relationship to Other Code Smells in the Module

| Smell | Relationship to Inconsistent Interfaces | What to Distinguish |
| --- | --- | --- |
| **Duplicate Code** | Multiple places manually map `LOCAL ↔ near` or handle vendor errors | Is there a single shared translation rule belonging in an adapter? |
| **Shotgun Surgery** | Vendor API changes force edits across controllers, use cases, and reports | Does an adapter boundary reduce edit sites? |
| **Feature Envy** | Core digs deep into `carrier.response.payload.fee` | Does parsing belong in an adapter, or is this a valid projection? |
| **Long Method** | One huge function contains branches for every provider | Can adapters and state transitions be extracted? |
| **Large Class** | `UniversalGateway` packs quote, label, track, cancel, and webhook handling | Are there multiple reasons to change or unrelated capabilities? |
| **Middle Man** | Adding a pointless Adapter that just renames an internal interface | Does the adapter protect a real boundary or conversion? |
| **Inappropriate Intimacy** | Use cases know dialect details of each SDK | Can ports/adapters reduce coupling? |
| **Primitive Obsession** | Weight/fee passed as unitless `number` | Which semantic value object/validation fits? |
| **Repeated Conditionals** | Every caller switches on provider and translates behavior manually | Can capability selection be centralized while exposing real differences? |
| **Speculative Generality** | A plugin framework built for a hypothetical future provider | Is real extensibility demand enough to justify the cost? |

Code smells can appear together yet **do not prove one another automatically**. A thin adapter can still protect an important vendor contract; a multi-method interface is not automatically too broad if all methods share one lifecycle and callers need them all.

## 17. Decision Practice: Split Interfaces, Write Adapters, or Keep Differences?

For each scenario, identify **(1) whether the difference is representational or semantic, (2) who owns the contract, (3) the smallest appropriate option, and (4) mandatory tests**.

### Scenario A — Two SDKs Both Return Immediate Quotes

SDK A accepts `grams`; SDK B accepts `kg`, and both return **the same kind of locked VND fee** with matching ETA definitions. Only names and units differ.

**Hint:** One shared `InstantRatePort` with **two Adapters** may suffice, provided units/precision, errors, and ETAs are verified equivalent. Test mappings, boundaries, and runtime responses.

### Scenario B — Carrier B Returns Only a Ticket

Core forces B to implement `quote(): Promise<ShippingQuote>`. The adapter returns `feeVnd=0` to satisfy the type.

**Hint:** Wrong contract. Split **DeferredRatePort** or return a state-explicit outcome; never fabricate a price. Test `PENDING`, correlation, callbacks, idempotency, and preventing checkout payment without a fee.

### Scenario C — One Carrier Creates Labels, Another Does Not

`ShippingGateway` mandates `createLabel()`, and a quote-only provider always throws `NotSupported`.

**Hint:** Check ISP: extract `LabelCreationPort` and inject it only into label-creation use cases. Capability discovery can be kept if genuinely dynamic. Test that callers do not probe missing methods.

### Scenario D — Two API Versions with Different `null` Semantics

V1 always outputs `"delivery_eta": null` when unknown; V2 omits the field and sets `state: "pending"`.

**Hint:** Do not merge into an arbitrary shared DTO shape. Maintain **per-version serializers and contract tests**; share only identical pure conversions. Verify whether V1 consumers accept "pending" or require versioning.

### Scenario E — Domain Knows Too Much About Vendors

`OrderService` has `if (provider=="ALPHA")` parsing `zone_code`, `total_vnd`, while the Beta branch handles `ticket` and `weight_kg`.

**Hint:** Extract adapters for dialects, and let the application service handle capability selection and state. Keep domain entities free of SDK imports and carrier names. Test error mapping and boundaries.

### Scenario F — Same Method Name, Two ETA Meanings

Alpha returns calendar days; Beta returns business days. Adapters both map into an undocumented `etaDays`.

**Hint:** Not equivalent. Ask product which ETA type is wanted; preserve distinct types/fields or convert using a defined operational calendar (with timezone and holidays) if conversion is actually feasible. Test weekend/holiday cases.

### Scenario G — Carrier Returns Fee as a Decimal String

The provider sends `"15000.50"` in another currency, yet the adapter calls `Number(...)` and assigns it to `feeVnd`.

**Hint:** Wrong unit and precision risk. Require currency/minor-unit/rounding contracts and reliable conversion; if exchange rate or policy cannot be determined, it cannot be normalized into integer VND via casting.

### Scenario H — Differing Only in Two Internal Method Names

Two classes in the same module have `getTotal()` and `total()` with identical meaning, no external dependencies, and no plugins.

**Hint:** Rename/Align Method suffices. Avoid adding an empty Adapter or interface solely to rename.

### Scenario I — Stable Interface for External Plugins

Partner plugins implement `PaymentPortV1`; the team wants to change parameters and return types to "stay consistent" with a new module.

**Hint:** Evaluate **public contracts and migration**; consider adding V2 alongside a compatibility adapter, contract tests, and deprecation. Do not silently break external consumers' signatures.

### Scenario J — Two Domain Policies Sharing Today's Value

VIP customer discount and employee discount are both 10%, yet have different owners and effective schedules.

**Hint:** Do not force a shared policy/interface merely because current values match. Keep independent boundaries; a shared `Percentage` value object is fine if their value domains genuinely match.

### Scenario K — Pending Request Saved After Calling Provider

Beta accepted the request, then the database failed before `markPending()`. The webhook arrives and the system cannot find the quote.

**Hint:** This is a **distributed workflow** risk, not just an interface bug. You need durable intent, idempotency, reconciliation, early-callback handling, and failure/retry tests. Never rely on SQL transactions to roll back external requests.

### Scenario L — Thin Adapter Only Renaming and Converting Units

`ShippingCarrierAdapter` has 20 lines mapping `weightGrams ↔ weight_kg` and `feeVnd ↔ total_vnd`. A reviewer wants to remove it as "too thin".

**Hint:** An adapter has **contract-protection/anti-corruption value** at a real vendor boundary. Do not label it a Middle Man just for being short. Test mappings, type errors, precision, and vendor upgrades.

## 18. Execution Workflow in Real Projects

To isolate differences without losing business meaning:

1. **List consumers and use cases.** Who needs immediate results, who accepts waiting, and who needs labels/cancellations/tracking?
2. **Capture existing contracts.** Signatures, API/JSON, enums, units, errors, retries, idempotency, and timestamps; identify external consumers.
3. **Classify each difference.** Can naming/representation be mapped, or are capabilities/lifecycles non-equivalent?
4. **Assign ownership.** Core owns `QuoteInput`/state, adapters own vendor dialects, and application services own routing and workflows.
5. **Write characterization/contract tests.** Include genuine free shipping, `PENDING`, invalid responses, conversion precision, errors, and callbacks.
6. **Split small capability-based ports.** `InstantRatePort`, `DeferredRatePort`; avoid meaningless `NotSupported` methods.
7. **Build explicit adapters.** Parse runtime input/output, units, statuses, and errors; keep vendor SDK/JSON out of domain.
8. **Return meaningful outcomes to callers.** `READY/PENDING` or workflow states; controllers/APIs map per version contract.
9. **Design durable state.** Quote IDs, idempotency, correlation, webhook verification, retries/reconciliation, and duplicate-update guards.
10. **Migrate consumers on a plan.** Expand–migrate–contract, keeping V1 adapters and plugin tests if needed.
11. **Check dependencies and scope.** Never store mutable request/tenant state in singletons, and never let domain import SDKs.
12. **Measure actual benefit.** Does a vendor API change touch only one adapter? Do consumers still need to know `ticket`/kg/vendor errors? Did state-confusion bugs drop?

### 18.1. Review Decision Template

~~~text
Candidate:
- UniversalQuoteProvider.quote(): Promise<ShippingQuote>

Observations:
- Carrier A returns feeVnd and ETA immediately.
- Carrier B only returns a ticket; result arrives via callback.
- Adapter B currently returns a fake feeVnd=0.

Differences:
- Zone/weight are representational differences -> mappable by Adapter.
- READY and PENDING are semantic differences -> must not be hidden.

Decision:
- InstantRatePort for A.
- DeferredRatePort for B.
- Use case returns QuoteOutcome = READY | PENDING.
- Callback/persistence completes Quote B.

Verification:
- Test input mapping and gram ↔ kg units.
- Test invalid vendor responses and genuine 0 fee.
- Test PENDING contains no fake feeVnd.
- Versioned API contract tests covering auth/tenant/idempotency.
- Failure test: provider accepted while database save failed.

Exit criteria:
- No caller forces a deferred provider to return an immediate quote.
- No consumer treats a vendor ticket as a price.
- Legacy public interfaces preserved or migrated with verification.
~~~

## 19. End-of-Lesson Checklist

- [ ] Did I describe the **contract semantics** of each method instead of only comparing names and parameters?
- [ ] Is every difference classified as **representation** or **semantic/capability/lifecycle**?
- [ ] Was anything turned into `0`, `null`, or a fake default just to satisfy an interface?
- [ ] Are clients forced to depend on methods they **do not use or providers do not support**?
- [ ] Are ports split by **real capabilities and needs** instead of one interface per method arbitrarily?
- [ ] Do adapters isolate vendor enums, field names, units, precision, errors, and runtime schemas?
- [ ] Do prices and ETAs share the same **units, commitment level, and time semantics** before mapping?
- [ ] Do callbacks/async outcomes have clear state, correlation, idempotency, and transitions?
- [ ] Are **genuine free shipping** and **PENDING quotes** distinguished in APIs, DB, and reports?
- [ ] Do public V1 APIs/SDKs/plugins depend on legacy contracts requiring compatibility adapters or versioning?
- [ ] Do consumers receiving `READY/PENDING` have thorough handling tests?
- [ ] Do tests guard **valid zero values, unknown inputs, invalid provider responses, and boundary conversions**?
- [ ] Are security boundaries, tenant ownership, webhook signatures, and error mappings protected?
- [ ] Do adapters/strategies avoid holding mutable request state in singletons or leaking vendor models into core?
- [ ] Did the refactoring reduce **Shotgun Surgery/Feature Envy/Duplicate Code** without creating new **Middle Man/Speculative Generality**?
- [ ] When a provider changes its API, is there one clear edit point while the core contract stays verifiable?

**Remember:** Resolving **Inconsistent Interfaces** does not mean forcing everything into identical signatures. **Representational differences** can be isolated via Adapters, mappers, and unit-aware value objects; **differences in capability or completion timing** must be exposed through fitting ports and explicit states. Standardize only when both sides **genuinely share the same promise**. Keep APIs/consumers stable where needed, test failure and async paths, and pick the smallest interface or adapter that lets core understand the business accurately without knowing vendor details.

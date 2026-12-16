# Recognizing Pattern Implementations That Only Change Form While Keeping Implicit Assumptions

## Learning Objectives

After this lesson, you can:

- Distinguish applying a design pattern's true intent from merely reshaping code structure.
- Recognize implicit assumptions about state, ordering, lifecycles, errors, data, and ownership that survive after applying a pattern.
- Analyze why Adapter, Strategy, Observer, Factory, or Composition can still retain high coupling.
- Turn implicit assumptions into observable, verifiable contracts.
- Use change scenarios to evaluate whether a design pattern actually isolates a volatile decision.

## 1. Design Patterns Change Structure, but the Goal Is Changing Dependencies

Design patterns provide ways to organize objects and responsibilities to address recurring problems. Adapter can translate between two interfaces; Strategy lets algorithms vary; Observer separates publishers from subscribers; Factory centralizes object creation; Composition assembles behavior from collaborators.

However, **code that looks like a design pattern does not automatically produce loose coupling**. A team can replace conditional branches with Strategy classes, replace inheritance with a delegate object, or wrap an SDK in an Adapter, while components still rely on the exact same old assumptions:

- Every strategy reads the same global variable or shared mutable state.
- Callers must invoke methods in an undocumented order.
- The adapter still leaks provider error codes, pagination details, or proprietary data types.
- The factory still picks concrete classes via hardcoded configuration scattered in multiple places.
- Subscribers still depend on event ordering and emission timing even though they no longer call the publisher directly.

In those cases, code shape changed, but decision ownership and collaboration contracts did not. Coupling was merely relocated into an intermediary layer or an informal convention.

Evaluate a pattern by asking: **if an implementation decision changes, which components still have to know or change?** If the blast radius stays just as wide as before, the pattern has not built the boundary the system needs.

## 2. Distinguishing Form, Intent, and Design Outcome

When reviewing a pattern-based solution, inspect three levels:

| Evaluation Level | Question | Example |
|---|---|---|
| Form | Which pattern does the code resemble structurally? | There is a `PaymentStrategy` interface and several implementing classes. |
| Intent | Which decision was the pattern intended to separate? | Swapping payment algorithms without modifying the use case. |
| Outcome | Is that decision genuinely isolated? | The use case does not depend on SDKs, global state, or provider-specific call ordering. |

Recognizing form alone is insufficient. Two designs both using Strategy can exhibit vastly different coupling levels. One design has many classes and interfaces where every class reads the same global variable, whereas a simpler design may have completely isolated the varying decision.

Patterns are tools for achieving design goals. They do not replace answering:

- Who owns the data and rules?
- Which capability does the consumer need?
- What behavior does the contract guarantee?
- Which decisions can vary independently?
- Which component is responsible for translating between two models?
- When errors occur, who handles them and how can state recover?

## 3. Types of Implicit Assumptions That Survive Pattern Application

An implicit assumption is something code or collaborators rely on that the contract never states clearly. Assumptions can hide in variable names, call order, default configuration, error handling, or developer habits.

### 3.1. State Assumptions

Examples:

- A strategy assumes `currentUser` has already been set elsewhere.
- An adapter assumes the request body has not yet been read or consumed.
- A factory assumes a global cache has already been initialized.
- A subscriber assumes an event always arrives after related data has committed.

If one component must know internal state managed by another component, the boundary remains unclear.

### 3.2. Ordering and Timing Assumptions

Examples:

- `initialize()` must be called before `execute()`.
- `OrderCreated` always arrives before `PaymentAuthorized`.
- An adapter must be configured before being resolved.
- Callbacks are assumed to execute synchronously during `publish()`.

When ordering is part of business semantics, it must be explicitly stated. Otherwise, changing schedulers, queues, or initialization order can break the system.

### 3.3. Data and Semantic Assumptions

Examples:

- Monetary amounts are always in VND even though the contract only declares `number`.
- Timestamps are always UTC even though the payload specifies no time zone.
- `null` and missing fields are treated as equivalent.
- The next page can always be computed as `offset + limit`.
- Provider status codes are used as internal business enums.

Matching data types do not mean both sides share the same meaning. Adapters or mappers must translate semantics, not merely rename fields.

### 3.4. Error and Retryability Assumptions

Examples:

- Every error is retryable.
- A timeout means the provider did not perform the operation.
- Resending a command creates no duplicate side effects.
- If a subscriber fails, the publisher automatically retries.
- The adapter turns every SDK error into the same generic error type.

These assumptions directly affect correctness. They must be expressed in contracts or error-handling policies.

### 3.5. Lifecycle and Ownership Assumptions

Examples:

- A delegate always lives as long as the object holding it.
- A factory returns a fresh instance on every call.
- The caller is responsible for disposing a container-created client.
- A subscriber will never be invoked again after unsubscribing.
- A scoped dependency is safe to retain inside a singleton.

When ownership is unclear, patterns can add extra classes while keeping lifecycle bugs intact.

### 3.6. Concurrency and Consistency Assumptions

Examples:

- A strategy is invoked sequentially.
- A cache inside an adapter will not be written concurrently by multiple requests.
- An event handler finishes before the next event is processed.
- Data read from a provider is always up to date.
- One instance can be safely shared across multiple threads.

Contracts must state the guarantees consumers may rely on, or usage restrictions if implementations do not support concurrency.

## 4. Example 1: Converting Conditionals into Strategy While Keeping Hidden State

Suppose an application calculates delivery fees by zone. Initially, logic lives in a conditional branch:

~~~ts
function calculateDeliveryFee(zone: string, weight: number): number {
  if (zone === "urban") return weight * 1200;
  if (zone === "suburban") return weight * 1800;
  return weight * 2500;
}
~~~

The team switches to Strategy:

~~~ts
interface DeliveryFeeStrategy {
  calculate(weight: number): number;
}

class UrbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(weight: number): number {
    return weight * globalPricing.currentUrbanRate;
  }
}

class SuburbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(weight: number): number {
    return weight * globalPricing.currentSuburbanRate;
  }
}
~~~

The code now has an interface and separate implementations. However, every strategy still reads a global variable `globalPricing`. The remaining implicit assumption is that configuration has already been loaded, will not change mid-calculation, and always belongs to the current tenant or request.

When multiple requests for different tenants run concurrently, updating global pricing can affect an in-flight calculation. Strategy separated the algorithm but failed to separate the data source and configuration ownership.

### 4.1. Clarify the Contract and Pass Required Data

~~~ts
type DeliveryContext = {
  weightGrams: number;
  ratePerKilogram: bigint;
  currency: string;
};

interface DeliveryFeeStrategy {
  calculate(context: DeliveryContext): Money;
}

class UrbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(context: DeliveryContext): Money {
    const feeMinorUnits =
      BigInt(context.weightGrams) * context.ratePerKilogram / 1000n;
    return Money.create(feeMinorUnits, context.currency);
  }
}

class DeliveryFeeService {
  constructor(private readonly strategy: DeliveryFeeStrategy) {}

  calculate(context: DeliveryContext): Money {
    return this.strategy.calculate(context);
  }
}
~~~

In this design, the configuration source belongs to the component preparing `DeliveryContext`. Strategy receives explicit data through the contract. The example uses integers to illustrate units and avoid floating-point money calculations; real systems must define explicit rounding rules and currency units.

A strategy may still need its own collaborator to read policies, in which case the contract must specify lookup semantics, tenant scope, effective time, and consistency requirements. Never let strategies silently pull state from elsewhere.

## 5. Example 2: An Adapter That Wraps an API Without Translating the Contract

Suppose a system uses an external file storage service. An adapter is created to hide the SDK:

~~~ts
interface FileStorage {
  upload(file: ProviderFile): Promise<ProviderUploadResult>;
}

class StorageAdapter implements FileStorage {
  constructor(private readonly sdk: VendorStorageSdk) {}

  upload(file: ProviderFile): Promise<ProviderUploadResult> {
    return this.sdk.upload(file);
  }
}
~~~

The class is named `Adapter`, yet its signature still uses `ProviderFile` and `ProviderUploadResult`. Consumers still must know SDK structures, error codes, bucket naming rules, and how the provider represents results. Switching providers can force widespread edits across consumers.

This is a pass-through wrapper, not a boundary protecting against change.

### 5.1. An Adapter Must Translate Both Data and Semantics

~~~ts
type UploadDocument = {
  documentId: string;
  content: Uint8Array;
  mediaType: string;
};

type StoredDocument = {
  documentId: string;
  storageReference: string;
};

interface DocumentStore {
  save(document: UploadDocument): Promise<StoredDocument>;
}

class VendorDocumentStore implements DocumentStore {
  constructor(
    private readonly sdk: VendorStorageSdk,
    private readonly bucket: string,
  ) {}

  async save(document: UploadDocument): Promise<StoredDocument> {
    try {
      const result = await this.sdk.upload({
        bucket: this.bucket,
        key: document.documentId,
        body: document.content,
        contentType: document.mediaType,
      });

      return {
        documentId: document.documentId,
        storageReference: result.objectUrl,
      };
    } catch (error) {
      throw mapStorageError(error);
    }
  }
}
~~~

Consumers work with `DocumentStore` and application-owned data types. The adapter translates provider requests, responses, and errors. When the provider renames fields or alters SDK structures, the change can stay inside the adapter as long as public semantics hold.

The adapter must still clarify timeouts, retries, idempotency, and when an upload counts as complete. If any of those differences affect consumers, they must be surfaced in the contract.

## 6. Example 3: Replacing Inheritance with Composition While Shifting Assumptions to the Delegate

Composition is often used to reduce coupling to a superclass. Yet if the consumer still has to invoke collaborator methods in an implicit order, coupling simply shifts from an inheritance hierarchy to an object graph.

Example:

~~~ts
interface ReportWriter {
  initialize(): void;
  write(row: ReportRow): void;
  finish(): string;
}

class ReportExporter {
  constructor(private readonly writer: ReportWriter) {}

  export(rows: readonly ReportRow[]): string {
    this.writer.initialize();
    for (const row of rows) {
      this.writer.write(row);
    }
    return this.writer.finish();
  }
}
~~~

The consumer must know the sequence: `initialize()`, multiple `write()` calls, then `finish()`. Calling `write()` before `initialize()`, or calling `finish()` twice, may break the implementation. The contract fails to express the state machine and session-closing responsibility.

### 6.1. Move Sequencing to the Workflow Owner

~~~ts
interface ReportEncoder {
  encode(rows: readonly ReportRow[]): Promise<Uint8Array>;
}

class ReportExporter {
  constructor(private readonly encoder: ReportEncoder) {}

  async export(rows: readonly ReportRow[]): Promise<Uint8Array> {
    return this.encoder.encode(rows);
  }
}
~~~

If the encoder needs to initialize a stream, write rows, and close resources, it owns that sequence inside `encode()`. The consumer sees one complete operation with a clear outcome. If data is too large to hold in memory, the contract can use a stream or sink abstraction with clearly defined backpressure and disposal rules.

It is not always necessary to collapse everything into one method. If consumers genuinely must drive a multi-step session, model the lifecycle using distinct types and valid states, or supply a callback/context ensuring cleanup.

## 7. Example 4: Observer Decouples Direct Calls While Keeping Event-Order Assumptions

Observer lets publishers emit notifications to subscribers without knowing concrete subscribers. However, subscribers may still depend on implicit assumptions:

- Are events delivered synchronously or asynchronously?
- Is event ordering guaranteed?
- Can events be delivered more than once?
- Does a failing subscriber cause the publisher to fail?
- Is event data a snapshot or just an ID to re-query?
- Are events emitted before or after the transaction commits?

For instance, a subscriber receives `OrderCreated` and reads a payment record assuming the payment was already created. If the publisher emits the event before the transaction containing the payment commits, the subscriber may fail to find the data.

Simply switching from `orderService.notify()` to `eventBus.publish()` does not fix this. The event contract must specify emission timing and data meaning. For events that must reflect committed state, a transactional outbox can record events in the same business transaction and publish them afterward.

If messages can be delivered multiple times, subscribers must handle them idempotently or deduplicate them. If ordering matters, define ordering keys and broker guarantee boundaries. These are part of the collaboration contract, not details to ignore just because Observer or an event bus is in use.

## 8. Example 5: Factory Hides `new` While Still Hardcoding Decisions

A Factory can centralize object creation:

~~~ts
class PaymentGatewayFactory {
  create(): PaymentGateway {
    return new AcmePaymentGateway(process.env.PAYMENT_API_KEY!);
  }
}
~~~

Consumers do not call `new AcmePaymentGateway()` directly, yet the factory still hardcodes the provider and reads global configuration. When running tests, switching providers per tenant, or using a sandbox, the factory can turn into a hub of assumptions and conditional branches.

A cleaner design lets the composition root choose the implementation and supply dependencies:

~~~ts
interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<Authorization>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}
}

// Composition root:
const gateway = configuration.paymentProvider === "acme"
  ? new AcmePaymentGateway(configuration.acmeCredentials)
  : new ContosoPaymentGateway(configuration.contosoCredentials);

const checkout = new CheckoutService(gateway);
~~~

This illustrates the wiring point. In production code, use validated configuration and an appropriate factory or DI container. If provider selection depends on tenant or request, pass explicit context and define how credentials, lifetimes, caching, and concurrency are managed.

A factory is valuable when it encapsulates complex construction or protects initialization invariants. If it merely forwards `new` while keeping selection scattered or relying on global state, its coupling benefits remain limited.

## 9. Signs That a Pattern Only Changed Form

When reviewing a solution, watch for these signs:

| Sign | Remaining Assumption | Verification Question |
|---|---|---|
| New interface whose signatures use SDK types | Consumer still depends on provider model. | Can types be replaced with consumer-owned data? |
| Multiple Strategies reading global state | State and config lack a clear owner. | Can required data be passed via context or collaborator? |
| Adapter merely forwards calls | Provider semantics and errors leak outward. | Does the adapter translate data, errors, and guarantees? |
| Composition requires calling multiple steps in order | Lifecycle remains an implicit convention. | Can a single complete operation or explicit stateful contract be exposed? |
| Observer lacks ordering/delivery definitions | Subscribers rely on event timing and delivery count. | Can events arrive late, duplicated, or out of order? |
| Factory selects implementations via global config | Implementation choice remains hidden and hard to swap. | Who owns selection and where is configuration passed from? |
| Mock tests only assert internal calls | Tests lock onto structure rather than behavior. | Can the consumer be tested through contract outcomes? |
| Implementations share signatures but differ in semantics | Contract only standardizes syntax. | Do implementations share guarantees, errors, and side effects? |

A single sign does not prove a design is wrong. It points out where to ask questions about ownership, contracts, and scope of change.

## 10. How to Systematically Uncover Implicit Assumptions

### 10.1. Trace a Change Scenario

Pick a realistic change, such as:

- Switching storage providers.
- Adding a pricing strategy.
- Switching an event bus from synchronous to asynchronous delivery.
- Changing internal data structures.
- Running multiple instances instead of a single process.
- Reprocessing messages after a timeout.

Then trace:

1. Which files or modules must change?
2. Which consumers must know the new implementation's name?
3. What global configuration or shared state must change?
4. Which tests break solely because internal structure changed?
5. Which assumptions about ordering, lifecycle, or errors leak to consumers?

If an implementation change forces many consumers to change even when the business contract stays unchanged, the abstraction may not be isolating the right decision.

### 10.2. Ask "What Must Always Be True?"

For each boundary, write down invariants and guarantees:

- What inputs are valid?
- When is an operation considered complete?
- Can data mutate during use?
- Is ordering guaranteed or not?
- Which errors are retryable?
- Who owns and releases resources?
- Can calls happen concurrently?
- Are consumers allowed to cache results or retain references?

Anything left unwritten in the contract tends to become an assumption tied to a single concrete implementation.

### 10.3. Separate Business Requirements from Implementation Conventions

For example, a business requirement might be: "every issued invoice must have a retrievable archive copy." Implementation conventions might be:

- Store as JSON.
- Format object keys by year/month.
- Use provider X's bucket.
- Retry three times.

The consumer contract needs to express storing and retrieving invoices along with required durability semantics. The adapter can own JSON formatting, buckets, and object keys. Retries only belong in the contract if they affect timing, outcomes, or errors observed by the consumer.

### 10.4. Inspect the Real Dependency Graph

Draw modules and import directions, then add dependencies that do not show up as imports:

- Global state and environment variables.
- Shared database tables.
- Event ordering and message schemas.
- Cache keys and invalidation rules.
- Lifecycles and disposal.
- Runtime configuration and feature flags.

A diagram showing only interfaces and classes can miss data, temporal, and operational dependencies. Add them to see real boundaries.

## 11. Turning Implicit Assumptions into Verifiable Contracts

Once an assumption is identified, you do not always need another interface. Choose an appropriate representation:

| Assumption | How to Make Explicit |
|---|---|
| Currency unit | Value object or `Money` type containing amount and currency. |
| Event ordering | Document ordering key and ordering scope in the message contract. |
| Events may redeliver | Define an event ID and require idempotent consumer handling. |
| Operation completion | State commit timing or accepted/completed statuses explicitly. |
| A session must be closed | Use `using`, `close()`, or scopes with clear ownership. |
| Provider-specific errors | Adapter maps them to stable error categories tailored to consumer needs. |
| Concurrent access | Specify thread safety, synchronization, or single-writer ownership. |
| Data may be stale | Publish consistency/freshness guarantees or timestamps/versions. |

A contract does not need to specify every detail. It must specify what consumers need to know to use it safely and what providers must guarantee so implementations remain substitutable.

## 12. Testing to Separate Behavior from Internal Details

### 12.1. Consumer Tests

Test consumers through public contracts or ports. Use fakes to supply meaningful results and errors, then verify consumer behavior. Avoid requiring tests to know concrete classes or private helper call sequences unless those are contractual guarantees.

### 12.2. Contract Tests for Multiple Implementations

If multiple Strategies, Adapters, or providers implement the same contract, run a shared contract test suite against each implementation. The suite should verify:

- Results for representative inputs and boundary cases.
- Error rules and retryability.
- Units, time zones, nullability, and sorting rules.
- Idempotency or ordering if required by contract.
- Behavior on empty data, provider timeouts, or unavailable resources.

### 12.3. Integration Tests at External Boundaries

Fakes do not prove a real SDK or broker behaves properly. Use integration tests to verify serialization, authentication, transactions, retries, event delivery, or resource lifecycles against real systems or compatible environments.

### 12.4. Change-Oriented Tests

Write a test or run an experiment swapping implementations. For example, run the same `DocumentStore` tests against adapters for two providers. If consumer tests break merely because a provider renamed an internal field, provider data types may have leaked across the boundary.

There is no need to mock every collaborator. Over-mocking can replicate the exact internal structure you want freedom to change. Favor checking observable outcomes and guarantees.

## 13. Process for Reviewing a Pattern Before Accepting It

1. **State the initial problem:** which decision or dependency is causing ripple effects?
2. **State the pattern's goal:** what is the pattern chosen to isolate?
3. **Identify consumers and owners:** who uses the capability, and who owns the data and rules?
4. **List implicit assumptions:** state, ordering, errors, lifecycle, concurrency, and data semantics.
5. **Inspect the contract:** are critical assumptions expressed explicitly?
6. **Test a change scenario:** swap the provider, algorithm, or event delivery mechanism and record edit scope.
7. **Verify substitutability:** do alternate implementations preserve identical semantics?
8. **Choose abstraction level:** keep the pattern, narrow the interface, add an adapter, use composition, or simplify if current structure already suffices.
9. **Test both sides:** test consumers against the contract and adapters/implementations at the boundary.
10. **Evaluate cost:** do the new classes, interfaces, and configuration deliver clear value over maintenance cost?

## 14. Common Mistakes

**Counting patterns to judge quality.** Many patterns do not equate to low coupling. Measure blast radius when a decision changes.

**Renaming a wrapper to Adapter.** If provider data types, errors, and semantics pass straight through, the wrapper is not protecting consumers.

**Creating interfaces while keeping global state.** Dependency inversion exists on paper, while data and configuration still create hidden coupling.

**Converting inheritance to composition while keeping implicit lifecycles.** Consumers still have to call in the right order or track delegate state. Define lifecycles or encapsulate the sequence.

**Using events to avoid direct calls while ignoring delivery semantics.** Subscribers may still depend on ordering, duplicates, and transaction timing.

**Using Factory to hide hardcoded choices.** Centralizing creation brings little value if provider selection still relies on global config or remains scattered.

**Writing tests mirroring class diagrams.** Tests break during refactoring even when behavior is unchanged. Test contracts and observable outcomes.

**Creating an abstraction for every assumption.** Not every assumption needs a new interface. Sometimes clear data types, contract documentation, invariants, or a lifecycle rule are enough.

## 15. Review Checklist

- Which specific dependency problem was the pattern chosen to solve?
- Do consumers still need to know concrete implementations or SDKs?
- Does data or configuration flow through global state or hidden environment variables?
- Are call ordering, event timing, and lifecycles explicitly defined?
- Do units, time zones, nullability, and schemas share the same meaning on both sides?
- Are errors, timeouts, retries, and idempotency expressed in the contract where needed?
- Are implementations safe under concurrency within their intended scope?
- Does the adapter translate semantics rather than merely forwarding calls?
- Does the factory own creation and configuration decisions at one clear point?
- Do interchangeable implementations pass the same contract tests?
- Does a change scenario confine edits to the originally targeted scope?
- Does the new pattern structure provide greater value than its maintenance cost?

Applying a design pattern is meaningful when it clarifies responsibilities, contracts, and dependency direction. If code only changes shape while preserving global state, undocumented call ordering, provider data types, or unstated lifecycle assumptions, coupling remains intact. Validate the design against a concrete change scenario, make consumer-relied assumptions explicit, and test observable guarantees. Only then does the pattern genuinely contain the impact of change.

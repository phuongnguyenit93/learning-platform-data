# Replacing Inappropriate Inheritance with Object Composition

A team builds a document storage system. Initially, `CloudStorage` contains logic for calling a cloud provider. Later, the product needs data encryption, file compression, result caching, and audit logging. The team successively creates `EncryptedCloudStorage`, `CompressedCloudStorage`, `CachedCloudStorage`, and `AuditedCloudStorage` via inheritance. When a customer needs both encryption and compression, the team adds `EncryptedCompressedCloudStorage`. When caching is also needed, yet another class is added. Subclasses start overriding `put`/`get`, calling `super` in varying orders, and depending on protected fields in the parent class.

The issue is not that inheritance is always bad. The issue is using an "is-a" relationship to model **independently composable capabilities**. Encryption, compression, caching, and auditing are composable responsibilities. An inheritance tree handles combinations poorly and makes parent-class changes ripple across many subclasses.

This lesson belongs to the **Scenarios and Practice** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to spot risks in responsibilities and maintainability; learners verify with context, tests, and metrics before selecting appropriate refactorings instead of mechanical edits. The focus here is determining when inheritance violates substitution contracts or creates tight coupling, then migrating to object composition and delegation while preserving observable behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish true subtype relationships from using inheritance merely for code reuse.
2. Verify substitutability against contracts, invariants, and observable behavior.
3. Recognize overrides that weaken contracts, rely on protected state, or inherit unneeded behavior.
4. Distinguish independent axes of variation from meaningful domain subtypes.
5. Design capability-based interfaces and assemble implementations via composition.
6. Use delegation, Strategy, and Decorator where they fit the need.
7. Migrate an inheritance hierarchy to composition step by step protected by tests.
8. Evaluate trade-offs in object count, configuration, wrapper ordering, lifecycle, and observability.
9. Know when to keep inheritance because a subtype relationship is stable with a clear contract.

## 2. Inheritance and Composition Solve Two Different Problems

**Inheritance** models a subtype relationship: an instance of the subclass can be used wherever the parent class is expected while honoring the parent's contract.

**Composition** builds an object's behavior by holding and coordinating other objects. Internal collaborators can be swapped or combined as needed.

| Question | Inheritance | Composition |
| --- | --- | --- |
| Primary relationship | "Is a kind of" | "Has a" or "uses a" |
| Reuse mechanism | Inherits implementation and contract | Delegates to collaborator |
| Extension | Subclass and override | Swap/assemble collaborator or decorator |
| Combining multiple capabilities | Easily causes combinatorial subclasses | Can compose independent capabilities |
| Coupling | Tight to base class and its lifecycle | Tight to collaborator interface/contract |
| Runtime variation | Typically via subtype | Can swap collaborators via config/runtime |

Composition is not automatically superior. It can also create too many objects, interfaces, and wiring. Choose based on domain relationships and expected kinds of change.

## 3. When Is Inheritance Appropriate?

Inheritance fits when the subclass is genuinely a subtype of the parent class and can substitute for the parent in every context permitted by the contract.

Check:

- Does the subclass preserve all parent invariants?
- Can the subclass perform every operation published by the parent?
- Does the subclass require stronger preconditions?
- Does the subclass return results or produce side effects violating caller expectations?
- Must the subclass override many methods just to disable unwanted behavior?
- Is the subtype relationship stable in the domain, or merely a shortcut for reusing current code?

### 3.1. Example of a Sound Subtype

A `Shape` interface can publish `area()`, and both `Circle` and `Rectangle` provide area under that contract. Without conflicting setters or invariants, both implementations substitute cleanly wherever `Shape` is required.

~~~ts
interface Shape {
  area(): number;
}

class Circle implements Shape {
  constructor(private readonly radius: number) {}

  area(): number {
    return Math.PI * this.radius * this.radius;
  }
}

class Rectangle implements Shape {
  constructor(
    private readonly width: number,
    private readonly height: number
  ) {}

  area(): number {
    return this.width * this.height;
  }
}
~~~

Here the interface describes a shared capability without forcing a shape to support operations unsuitable for it.

### 3.2. Do Not Treat "Sharing a Few Fields" as Proof of Subtyping

Two classes sharing `id`, `createdAt`, and `name` do not make one a subtype of the other. They might simply share a value object or small interface. Inheriting implementation just to share a few fields introduces unnecessary coupling to the parent's lifecycle and behavior.

## 4. Liskov Substitution Principle and Substitution Contracts

The Liskov Substitution Principle (LSP) states that subtype objects must be substitutable for base-type objects without breaking properties or behaviors callers rely on.

A practical approach is inspecting the contract in three parts:

1. **Precondition:** conditions callers must satisfy before calling.
2. **Postcondition:** guarantees the implementation fulfills after succeeding.
3. **Invariant:** conditions that must always hold for the object's state.

A subtype must not demand stronger preconditions than the base type, nor weaken guarantees promised by the base type. All base-type invariants must continue to hold.

### 4.1. Example: `Square` Inheriting `MutableRectangle`

~~~ts
class MutableRectangle {
  constructor(
    protected width: number,
    protected height: number
  ) {}

  setWidth(width: number): void {
    this.width = width;
  }

  setHeight(height: number): void {
    this.height = height;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends MutableRectangle {
  override setWidth(width: number): void {
    this.width = width;
    this.height = width;
  }

  override setHeight(height: number): void {
    this.width = height;
    this.height = height;
  }
}
~~~

A caller relying on the `MutableRectangle` contract:

~~~ts
function resizeForLayout(rectangle: MutableRectangle): void {
  rectangle.setWidth(5);
  rectangle.setHeight(4);
}

const rectangle = new MutableRectangle(1, 1);
resizeForLayout(rectangle);
console.log(rectangle.area()); // 20

const square = new Square(1, 1);
resizeForLayout(square);
console.log(square.area()); // 16
~~~

`Square` maintains its equal-sides invariant yet breaks the postcondition callers expect after two independent setter calls. The flaw lies in `MutableRectangle`'s contract allowing independent width and height changes, which `Square` cannot satisfy.

### 4.2. Fix the Contract Instead of Forcing a Subtype

If callers only need a shape with an area, use `Shape.area()` as shown earlier. If callers need independent two-dimensional resizing, `Square` is not a suitable subtype of that contract. Do not force every shape into one mutable hierarchy.

### 4.3. LSP Does Not Mean All Methods Must Be Identical

Subtypes may have different internal algorithms and internal side effects. What matters is upholding public guarantees and semantics. For instance, `CloudBlobStore` and `InMemoryBlobStore` have different implementations while adhering to the same storage/retrieval contract.

## 5. Signs of Inappropriate Inheritance

| Signal | Potential Risk | Verification Question |
| --- | --- | --- |
| Subclass overrides a method to throw or no-op | Fails to uphold base contract | Are callers justified in calling that method on all subtypes? |
| Subclass inherits only to reuse a few fields/helpers | Coupling to unrelated implementation | Can a collaborator or value object be used instead? |
| Override calls `super` and tweaks the result | Fragile dependence on base ordering and internals | Does the base class have stable extension points? |
| Subclass accesses many `protected` fields | Base class is hard to change safely | Should that state be encapsulated behind an interface? |
| Adding a capability requires combinatorial subclasses | Class explosion | Can capabilities be composed independently? |
| Base constructor takes many unrelated parameters | Subclasses must configure features they do not use | Can collaborators be injected per capability? |
| Base class has many hooks/flags for subclasses | Fragile base class | Are multiple responsibilities crammed into the base? |
| Callers repeatedly check concrete subtypes | Polymorphism fails to hide variants | Is the shared contract the right abstraction? |
| Subclass cannot be passed wherever base is accepted | Violates substitutability | Which precondition, postcondition, or invariant breaks? |

A single sign alone is inconclusive. For example, an override may be an intentional extension point. Inspect contracts, callers, and change history.

## 6. Main Scenario: Storage Hierarchy Ballooning by Capability

Suppose an application stores blobs in the cloud. Minimal contract:

~~~ts
interface BlobStore {
  put(key: string, data: Uint8Array): Promise<void>;
  get(key: string): Promise<Uint8Array | null>;
  delete(key: string): Promise<void>;
}
~~~

The team starts with a base class:

~~~ts
interface CloudClient {
  upload(key: string, data: Uint8Array): Promise<void>;
  download(key: string): Promise<Uint8Array | null>;
  remove(key: string): Promise<void>;
}

abstract class BaseCloudStore implements BlobStore {
  protected constructor(protected readonly client: CloudClient) {}

  put(key: string, data: Uint8Array): Promise<void> {
    return this.client.upload(key, data);
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.client.download(key);
  }

  delete(key: string): Promise<void> {
    return this.client.remove(key);
  }
}
~~~

Then encryption is added via inheritance:

~~~ts
interface CryptoCodec {
  encrypt(data: Uint8Array): Promise<Uint8Array>;
  decrypt(data: Uint8Array): Promise<Uint8Array>;
}

class EncryptedCloudStore extends BaseCloudStore {
  constructor(
    client: CloudClient,
    private readonly crypto: CryptoCodec
  ) {
    super(client);
  }

  override async put(key: string, data: Uint8Array): Promise<void> {
    await super.put(key, await this.crypto.encrypt(data));
  }

  override async get(key: string): Promise<Uint8Array | null> {
    const encrypted = await super.get(key);
    return encrypted === null ? null : this.crypto.decrypt(encrypted);
  }
}
~~~

### 6.1. Problems Emerge as More Capabilities Are Added

The product keeps adding requirements:

- Compression to save space.
- Caching to reduce cloud calls.
- Auditing to record who read/deleted data.
- Metrics to measure latency.

If each feature is a subclass and they combine independently, combinations grow fast. With four binary capabilities, potential configurations already reach 2^4 = 16, before even counting different storage backends.

The team may end up with `EncryptedCompressedCloudStore`, `CachedEncryptedCloudStore`, `AuditedCompressedCloudStore`, and `CachedEncryptedCompressedAuditedCloudStore`. Each new class has to choose `super` call ordering, know whether its parent encrypts before or after writing, and override the right methods. A change in `BaseCloudStore` can break them all.

### 6.2. Fragile Base Class

`BaseCloudStore` may accumulate protected hooks like `beforePut`, `afterPut`, `transformInput`, `transformOutput`, and an `enableAudit` flag. Subclasses rely on hook ordering and internal assumptions. When the base class alters hook order, subclasses still compile while behavior silently shifts.

### 6.3. Why Is This a Responsibility Problem?

Cloud access, encryption, compression, caching, and auditing have different reasons to change. They are capabilities collaborating in a pipeline, not necessarily distinct domain kinds of storage. Check whether callers simply need a `BlobStore` with a stable contract while capabilities are assembled underneath.

## 7. Moving from Inheritance to Composition

The idea is keeping the `BlobStore` contract and creating objects implementing that contract, each wrapping an inner `BlobStore` and delegating.

### 7.1. Cloud Adapter as the Base Implementation

~~~ts
class CloudBlobStore implements BlobStore {
  constructor(private readonly client: CloudClient) {}

  put(key: string, data: Uint8Array): Promise<void> {
    return this.client.upload(key, data);
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.client.download(key);
  }

  delete(key: string): Promise<void> {
    return this.client.remove(key);
  }
}
~~~

`CloudBlobStore` only translates the `BlobStore` contract to `CloudClient`. It needs no awareness of encryption, compression, or auditing.

### 7.2. `EncodedBlobStore` Combining Compression and Encryption

Instead of two separate subclasses, encoding/decoding can be expressed as a single capability:

~~~ts
interface DataCodec {
  encode(plain: Uint8Array): Promise<Uint8Array>;
  decode(stored: Uint8Array): Promise<Uint8Array>;
}

class EncodedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly codec: DataCodec
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, await this.codec.encode(data));
  }

  async get(key: string): Promise<Uint8Array | null> {
    const stored = await this.inner.get(key);
    return stored === null ? null : this.codec.decode(stored);
  }

  delete(key: string): Promise<void> {
    return this.inner.delete(key);
  }
}
~~~

The codec can compress then encrypt on `encode`, and decrypt then decompress in reverse order on `decode`. This contract frees `EncodedBlobStore` from knowing specific algorithms.

### 7.3. `CachedBlobStore` Wrapping Another Store

~~~ts
interface BlobCache {
  get(key: string): Promise<Uint8Array | null>;
  set(key: string, value: Uint8Array): Promise<void>;
  delete(key: string): Promise<void>;
}

class CachedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly cache: BlobCache
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, data);
    await this.cache.set(key, data);
  }

  async get(key: string): Promise<Uint8Array | null> {
    const cached = await this.cache.get(key);
    if (cached !== null) return cached;

    const stored = await this.inner.get(key);
    if (stored !== null) await this.cache.set(key, stored);
    return stored;
  }

  async delete(key: string): Promise<void> {
    await this.inner.delete(key);
    await this.cache.delete(key);
  }
}
~~~

This example prioritizes readability. Production systems must address cache invalidation, `cache.set` failure handling, TTLs, consistency, and copying `Uint8Array` buffers so callers cannot mutate cached bytes.

### 7.4. `AuditedBlobStore` Adding Auditing Without Inheritance

~~~ts
interface AuditSink {
  record(event: {
    action: "put" | "get" | "delete";
    key: string;
  }): Promise<void>;
}

class AuditedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly audit: AuditSink
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, data);
    await this.audit.record({ action: "put", key });
  }

  async get(key: string): Promise<Uint8Array | null> {
    const result = await this.inner.get(key);
    await this.audit.record({ action: "get", key });
    return result;
  }

  async delete(key: string): Promise<void> {
    await this.inner.delete(key);
    await this.audit.record({ action: "delete", key });
  }
}
~~~

This assumes auditing occurs after the storage operation. If auditing must be written atomically with data mutations, a separate `AuditSink` called after `put` is insufficient; you need a transactional outbox or suitable synchronization mechanism. Side-effect contracts must state whether an audit failure fails the primary operation.

## 8. Assembling Objects at the Composition Root

Wrappers can be wired by configuration:

~~~ts
const cloud = new CloudBlobStore(cloudClient);
const cached = new CachedBlobStore(cloud, cache);
const encoded = new EncodedBlobStore(cached, codec);
const store: BlobStore = new AuditedBlobStore(encoded, auditSink);
~~~

Callers only see `BlobStore`:

~~~ts
async function saveDocument(
  store: BlobStore,
  key: string,
  content: Uint8Array
): Promise<void> {
  await store.put(key, content);
}
~~~

The composition root is where implementations and configuration are wired together. Domain/application code need not instantiate cloud clients, caches, or codecs itself. In large applications, a dependency injection container can manage this, provided configuration stays readable and tested.

### 8.1. Call Flow Through the Wrappers

~~~mermaid
flowchart LR
    C["Caller"] --> A["AuditedBlobStore"]
    A --> E["EncodedBlobStore"]
    E --> K["CachedBlobStore"]
    K --> S["CloudBlobStore"]
    S --> P["Cloud provider"]
    A -. "audit" .-> L["AuditSink"]
    E -. "encode/decode" .-> X["DataCodec"]
    K -. "cache" .-> M["BlobCache"]
~~~

Each wrapper holds one responsibility, adheres to the same contract, and delegates to its inner object.

## 9. Composition Ordering Matters

Composition does not eliminate all trade-offs. Wrapper order changes semantics:

- A cache outside `EncodedBlobStore` caches plaintext.
- A cache inside `EncodedBlobStore` caches ciphertext/compressed bytes.
- Auditing on the outside records logical caller operations.
- Auditing on the inside records physical storage calls, capturing cache misses rather than cache hits.

### 9.1. Place Cache Outside or Inside Encryption?

If the cache holds plaintext, cache reads are fast, yet sensitive data sits unencrypted in memory/cache. If the cache holds ciphertext, the cache never sees plaintext, yet codec/key availability must still be ensured on read. That is a security and performance decision, not merely class ordering.

### 9.2. Audit Logical Operations or Physical Accesses?

If the audit requirement is "user read document," auditing should wrap the outermost store so cache hits are recorded. If the requirement is "cloud provider was accessed," auditing sits near the adapter and records only actual backend requests.

### 9.3. Make Composition Explicit in Configuration

~~~ts
function buildDocumentStore(deps: {
  cloud: CloudClient;
  cache: BlobCache;
  codec: DataCodec;
  audit: AuditSink;
}): BlobStore {
  const cloudStore = new CloudBlobStore(deps.cloud);
  const cacheLayer = new CachedBlobStore(cloudStore, deps.cache);
  const encodingLayer = new EncodedBlobStore(cacheLayer, deps.codec);
  return new AuditedBlobStore(encodingLayer, deps.audit);
}
~~~

The factory is also the place to verify required configuration and choose implementations per environment.

## 10. Composition Is Not Only Decorator

Decorator is one use of composition: wrapping an object sharing the same interface to add behavior before/after delegation. Composition also takes other forms.

| Form of Composition | Purpose | Example |
| --- | --- | --- |
| Delegation | Hand off a responsibility to a collaborator | `OrderService` calling `RefundPort` |
| Strategy | Swap policies or algorithms | Country-specific `TaxPolicy` |
| Decorator | Layer additional behavior around an object | `AuditedBlobStore`, `CachedBlobStore` |
| Adapter | Translate contracts between two APIs | `CloudBlobStore` adapting `BlobStore` to `CloudClient` |
| Facade | Provide a clean API over multiple collaborators | `CheckoutFacade` coordinating quote and inventory |
| Composite | Treat multiple objects uniformly as a single structure | Validation rule group |

Pick the form fitting the change you need to support. Do not label every collaborator a Strategy or Decorator.

## 11. Using Strategy When Algorithms Vary Independently

When multiple shipping policies share one contract yet differ in calculation logic, Strategy lets you select policies without subclassing all of `OrderService`.

~~~ts
type ShippingContext = Readonly<{
  destinationZone: "local" | "remote";
  weightGrams: number;
  subtotalCents: number;
}>;

interface ShippingPolicy {
  quote(context: ShippingContext): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(context: ShippingContext): number {
    return context.destinationZone === "remote" ? 40_000 : 20_000;
  }
}

class FreeShippingForLargeOrders implements ShippingPolicy {
  constructor(private readonly thresholdCents: number) {}

  quote(context: ShippingContext): number {
    if (context.subtotalCents >= this.thresholdCents) return 0;
    return context.destinationZone === "remote" ? 40_000 : 20_000;
  }
}

class ShippingQuoteService {
  constructor(private readonly policy: ShippingPolicy) {}

  quote(context: ShippingContext): number {
    return this.policy.quote(context);
  }
}
~~~

`ShippingQuoteService` does not need subclasses for different order types. Policies can be chosen by tenant, region, or config at the composition root.

### 11.1. When Strategy Is Unnecessary

If there is only one stable algorithm with no need for substitution, a pure function is simpler. Do not create interfaces and classes for every small calculation.

## 12. Splitting Capabilities Instead of Creating Subclasses That "Cannot Do That"

A fat base interface can force subtypes to implement unsupported operations. For instance, `ReadOnlyBlobStore` cannot delete, yet implements `BlobStore` and throws in `delete()`.

~~~ts
interface ReadWriteBlobStore {
  put(key: string, data: Uint8Array): Promise<void>;
  get(key: string): Promise<Uint8Array | null>;
  delete(key: string): Promise<void>;
}

class ReadOnlyBlobStore implements ReadWriteBlobStore {
  constructor(private readonly reader: BlobReader) {}

  async put(_key: string, _data: Uint8Array): Promise<void> {
    throw new Error("READ_ONLY");
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.reader.get(key);
  }

  async delete(_key: string): Promise<void> {
    throw new Error("READ_ONLY");
  }
}
~~~

If callers only need reading, the contract should be:

~~~ts
interface BlobReader {
  get(key: string): Promise<Uint8Array | null>;
}

interface BlobWriter {
  put(key: string, data: Uint8Array): Promise<void>;
  delete(key: string): Promise<void>;
}

interface BlobStore extends BlobReader, BlobWriter {}
~~~

A read-only implementation only needs `BlobReader`. Callers needing writes accept `BlobWriter` or `BlobStore`. This splits capabilities by consumer need rather than creating subtypes incapable of honoring the contract.

## 13. Composition and Dependency Injection

Composition needs a place to assemble parts. Dependency injection passes collaborators in instead of having classes construct them internally.

### 13.1. Constructor Injection

~~~ts
interface PaymentCapturePort {
  capture(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void>;
}

interface Clock {
  now(): Date;
}

class RefundUseCase {
  constructor(
    private readonly payments: PaymentCapturePort,
    private readonly clock: Clock,
    private readonly audit: AuditSink
  ) {}
}
~~~

Dependencies are immediately visible in the constructor. Reviewers see what the use case needs and tests can swap implementations.

### 13.2. Avoid Service Locators Hiding Dependencies

~~~ts
declare const GlobalContainer: {
  resolve<T>(token: string): T;
};

class RefundUseCase {
  async execute(paymentId: string): Promise<void> {
    const payments = GlobalContainer.resolve<PaymentCapturePort>("payments");
    await payments.capture(paymentId, 1000, "key");
  }
}
~~~

A Service Locator buries dependencies inside methods, obscuring what an object requires and hindering test isolation. You can use a container at the composition root while still injecting explicit dependencies into the objects that use them.

### 13.3. Do Not Inject Too Many Unrelated Collaborators

If a constructor takes ten dependencies because the class carries too many responsibilities, composition alone will not solve the problem. Consider splitting use cases or policies by owner instead of turning one large class into a large class with a long constructor.

## 14. Risks and Trade-Offs of Composition

Composition cuts base-class coupling yet adds configuration and object graphs. Weigh both sides:

| Benefit | Cost / Risk |
| --- | --- |
| Capabilities compose independently | Assembly order can change semantics |
| Swap collaborators at runtime | More complex configuration and lifecycles |
| Unit tests can use fakes | Too many interfaces make tests tedious |
| No reliance on protected state | Long delegation chains can be hard to trace |
| Clear responsibility per wrapper | Errors can originate across multiple layers |
| Avoids class explosion | Must manage identity/state across wrappers |

### 14.1. Overly Long Delegation Chains

If a request passes through 12 wrappers just to store one object, stack traces and latency suffer. Only create wrappers for meaningful behavior; consolidate pure steps into a single codec or policy when appropriate.

### 14.2. Lifecycle and Resource Ownership

If a collaborator opens connections, timers, or background workers, define who creates it, who disposes it, and whether wrappers own or merely borrow the inner object. Never let multiple wrappers close the same resource or leave no one closing it.

### 14.3. Identity and Equality

Wrappers can change object identity. If callers compare objects by reference, cache keys, or registries, inspect the contract. Never assume a wrapper shares reference identity with its inner object.

### 14.4. Configuration Drift

Two call sites may assemble the same store in different orders. Use a centralized factory/configuration and test wiring so one environment does not accidentally omit encryption or auditing.

## 15. Plan for Refactoring from Inheritance to Composition

You do not need to rewrite the whole hierarchy at once. Migrate incrementally:

1. **List public contracts:** which methods do callers invoke and which guarantees must remain?
2. **Inventory subclasses and overrides:** does each subclass add a capability, alter semantics, or merely reuse code?
3. **Identify independent capabilities:** do encryption, compression, caching, and auditing have separate contracts?
4. **Create minimal interfaces:** expose only the operations callers need.
5. **Create an adapter for the base implementation:** translate contracts to the cloud client or SDK.
6. **Build decorators/collaborators:** each object adds one responsibility and delegates cleanly.
7. **Wire composition in one place:** factory or composition root.
8. **Migrate callers in batches:** keep legacy adapters temporarily if compatibility is required.
9. **Compare behavior and side effects:** stored bytes, read results, audits, caches, and errors.
10. **Delete the old hierarchy once no consumers remain:** avoid maintaining two behavior paths long term.

## 16. Testing Before and After Replacing a Hierarchy

Tests must protect the contract, not lock whether inheritance or composition is used underneath.

### 16.1. Contract Tests for `BlobStore`

One contract test suite can run against `CloudBlobStore`, `InMemoryBlobStore`, and the full composition:

~~~ts
async function verifyBlobStoreContract(store: BlobStore): Promise<void> {
  const key = "contract-test";
  const value = new Uint8Array([1, 2, 3, 4]);

  await store.put(key, value);
  const loaded = await store.get(key);

  if (loaded === null) throw new Error("EXPECTED_BLOB");
  if (loaded.length !== value.length) throw new Error("LENGTH_MISMATCH");
  if (loaded.some((byte, index) => byte !== value[index])) {
    throw new Error("CONTENT_MISMATCH");
  }

  await store.delete(key);
  const deleted = await store.get(key);
  if (deleted !== null) throw new Error("EXPECTED_DELETED_BLOB");
}
~~~

Running the same contract test across multiple implementations verifies substitutability. For stores with caching or auditing, also test failure semantics and consistency.

### 16.2. Unit Tests for Codecs

~~~ts
async function verifyCodec(codec: DataCodec): Promise<void> {
  const input = new Uint8Array([10, 20, 30]);
  const encoded = await codec.encode(input);
  const decoded = await codec.decode(encoded);

  if (decoded.length !== input.length) {
    throw new Error("DECODE_LENGTH_MISMATCH");
  }
  if (decoded.some((byte, index) => byte !== input[index])) {
    throw new Error("DECODE_CONTENT_MISMATCH");
  }
}
~~~

Codecs must round-trip valid data. With encryption using random nonces, do not assert that encoded bytes match across runs; assert that decoding restores the exact plaintext and required metadata is stored alongside the payload.

### 16.3. Testing Wrapper Ordering

If auditing must record cache hits too, test the composition with a warmed cache and verify `AuditSink` still receives events. If auditing measures only cloud accesses, place the wrapper near the adapter boundary and verify no event is emitted on cache hits. Tests must reflect the chosen semantics.

### 16.4. Failure Tests

- Cache `set` fails after cloud `put`: is the main operation considered successful or failed?
- Audit fails after `put`: the data is already written; can callers safely retry?
- Codec `decrypt` fails: return a corruption error or `null`?
- Cloud timeout after upload: is there idempotency or operation lookup?
- `delete` succeeds while cache invalidation fails: could stale data be returned?

These are contract decisions to finalize before merging.

## 17. Keep Inheritance When It Expresses a True Subtype

You do not need to replace every `extends` with constructor injection. Keep inheritance when:

- Subclasses can substitute for the parent under the contract.
- The parent is a stable domain abstraction, not merely a helper bag.
- Subclasses add reasonable specialization without disabling behavior.
- Invariants and lifecycles align between base and subtype.
- Variants and extension axes do not produce unmanageable combinations.

For example, `Circle` and `Rectangle` implementing `Shape.area()` is a sound capability relationship. A `PremiumCustomer` can be a subtype of `Customer` if every site accepting `Customer` behaves properly and premium only extends behavior within the contract. Yet if "premium" is merely a toggleable benefit, a `LoyaltyPolicy` or capability set may fit better.

## 18. Cases Where Composition Does Not Solve the Problem

### 18.1. Broken Invariants Stay Broken Even Under Composition

If an injected `RefundPolicy` fails to check the already-refunded amount, composition merely moves the bug to another object. Invariant tests are still mandatory.

### 18.2. Interfaces Split Too Finely

Creating an interface per method forces callers to inject too many objects and obscures the overall contract. Group capabilities by consumer and reason to change.

### 18.3. Wrappers That Only Forward

A wrapper adding no policy, validation, mapping, observability, or boundary may be a Middle Man. Consider inlining it.

### 18.4. Uncontrolled Object Graph Configuration

If each module assembles codec/cache/audit in its own order, behavior becomes inconsistent. Use centralized factories and test the composition root.

### 18.5. Using Composition Just to Avoid Inheritance Despite Clear Domain Subtyping

When a subtype contract is stable, building multiple collaborators merely to simulate a simple subtype relationship adds unnecessary complexity.

## 19. Reviewing Related Code Smells

| Smell | Signal in a Hierarchy | Investigation Direction |
| --- | --- | --- |
| **Large Class** | Base class holds hooks, flags, and helpers for many subtypes | Identify independent capability groups / reasons to change |
| **Long Method** | Long overrides calling `super` and tweaking many steps | Determine which behaviors have distinct contracts |
| **Duplicate Code** | Multiple subclasses copy the same setup or processing | Compare semantics; consider shared collaborator |
| **Feature Envy** | Subclass reads extensive protected state from base or other objects | Identify invariant ownership |
| **Shotgun Surgery** | Adding a capability forces edits across many subclasses | Identify independent axes of variation |
| **Inappropriate Inheritance** | Subclass disables methods or strengthens preconditions | Check substitutability / LSP |
| **Middle Man** | Wrapper only forwards without its own contract | Inline or merge if adding no value |

Do not conclude from class count or override count alone. Inspect callers, contracts, and change history to assess risk.

## 20. Review Scenario: Choosing Between Keeping or Replacing Inheritance

When reviewing a hierarchy, ask:

1. Can the subclass substitute for the parent in all valid callers?
2. Are any methods overridden to throw, return dummy values, or no-op?
3. Do subclasses rely on protected fields or special `super` call ordering?
4. Do subclasses differ because of domain subtyping or because of composable capabilities?
5. Does adding a new capability require creating combinatorial subclasses?
6. Can behavior be expressed with small interfaces and collaborators?
7. Does composition order alter semantics?
8. Who owns inner object lifecycles and resource cleanup?
9. Can contract tests run across multiple implementations?
10. Can callers migrate step by step while preserving compatibility?

### 20.1. Sample Review Comment

> `EncryptedCloudStore` currently extends `BaseCloudStore` and overrides both `put` and `get` for encryption. Once caching and compression are added, every combination will require a new subclass or additional hooks. Can these capabilities vary independently from the cloud backend? If so, a `BlobStore` contract with decorators/codecs wired at the composition root can avoid class explosion. Be sure to preserve round-trip contracts and clarify whether caching stores plaintext or ciphertext.

This comment states the location, predicted impact, hypothesis, and what needs verification instead of vaguely demanding "switch to composition."

## 21. Scenario Exercises and Hint Solutions

### Exercise 1. Subclass Disables a Method

`ReadOnlyBlobStore` extends `BlobStore` yet overrides `delete()` to throw `READ_ONLY`.

**Hint:** If the `BlobStore` contract promises `delete` works, the subtype is not substitutable. Separate `BlobReader` and `BlobWriter` capabilities; read-only callers accept `BlobReader`.

### Exercise 2. Subclass Only Reuses a Helper

`InvoiceService` extends `BaseRepository` just to call `parseCurrency()`, yet must invoke the parent constructor and inherit unrelated database methods.

**Hint:** Extract `parseCurrency` into a function, value object, or small collaborator. Never inherit a repository just to borrow a helper.

### Exercise 3. Adding Encryption Creates Combinatorial Classes

The system has `CloudStore`, `LocalStore`, `EncryptedCloudStore`, `EncryptedLocalStore`, `CachedCloudStore`, and `CachedEncryptedCloudStore`.

**Hint:** Recognize storage backends and encryption/caching as independent axes. Use a `BlobStore` contract, backend adapters, and decorators/codecs; test composition order and cache semantics.

### Exercise 4. `Square` Inherits `MutableRectangle`

Callers set width then height; `Square` syncs both sides and changes the expected area.

**Hint:** The mutable rectangle contract permits two independent dimensions. Use a `Shape` capability or immutable geometry instead of a subtype that breaks postconditions.

### Exercise 5. Base Class Has Many Protected Hooks

Subclasses depend on the order of `beforeSave`, `transform`, and `afterSave`. A change in the base causes one subclass to skip auditing.

**Hint:** This is a fragile base class. Identify independent capabilities, turn transform/audit into collaborators with explicit contracts, and wire them explicitly. Keep tests for side-effect ordering.

### Exercise 6. Composition Has Too Many Wrappers

A request traverses ten wrappers, many of which only forward.

**Hint:** Review each wrapper to see whether it adds policy, contract, side effects, or observability. Inline Middle Men; consolidate cohesive pure steps into a single codec/policy.

### Exercise 7. Strategy for a Single Algorithm

A stable fee-calculation function is wrapped in an interface and class solely to make it mockable.

**Hint:** Use a pure function when there are no real variants or boundaries. Test inputs/outputs directly; avoid artificial interfaces.

### Exercise 8. Auditing and Storage Do Not Share a Transaction

Cloud `put` succeeds, yet the audit sink times out. The caller retries and writes the blob again.

**Hint:** Decide whether auditing is best-effort or mandatory. If mandatory and atomic semantics are required, use a durable outbox/log or idempotent operations; do not assume two external systems share a transaction.

### Exercise 9. Cache Storing Plaintext

`EncodedBlobStore` wraps `CachedBlobStore`, so does the cache receive encrypted bytes or plaintext?

**Hint:** Analyze the exact wrapper order: `EncodedBlobStore` encodes before calling the inner `CachedBlobStore`, so the cache stores the encoded representation. Reversing the order makes the cache hold plaintext. Evaluate security, latency, and invalidation.

### Exercise 10. Inheritance Models a Stable Subtype

`Circle` and `Rectangle` implement `Shape.area()`; callers only need area and never call setters.

**Hint:** Keeping the interface/subtype makes sense because the contract is small and substitutability holds. Do not replace it with composition just to obey a "composition over inheritance" slogan.

## 22. Checklist Before Replacing Inheritance

**Contracts and Subtyping**

1. Does the subclass preserve the base class's preconditions, postconditions, and invariants?
2. Are any methods overridden to throw, no-op, or strengthen input requirements?
3. Must callers inspect concrete subtypes to use them properly?

**Responsibilities and Variation**

4. Does inheritance express a domain relationship or merely code reuse?
5. Which capabilities vary independently?
6. Does adding a new variant multiply class combinations?
7. Does the base class have protected state/hooks coupling subclasses to implementation details?

**Composition**

8. Is there a compact contract that callers actually need?
9. Does each collaborator/decorator hold a distinct responsibility?
10. Does wrapper ordering alter security, auditing, caching, or error semantics?
11. Who owns inner object lifecycles and resource cleanup?
12. Is the composition root centralized and easy to verify?

**Verification and Migration**

13. Do contract tests run on both old and new implementations?
14. Are failure paths, side effects, and call-order tests in place?
15. Can callers migrate step by step with safe rollback?
16. When will the old hierarchy be deleted, and how will we confirm no consumers remain?

## 23. Summary

Replace inappropriate inheritance with composition when the subtype relationship breaks its contract, when subclasses exist solely for implementation reuse, or when independent capabilities combine into a combinatorial class tree. Start with contracts, invariants, and callers; determine whether a subtype genuinely substitutes for its base type, and whether axes of variation belong to distinct responsibilities.

Composition lets you assemble capabilities via interfaces, delegation, Strategy, Decorator, and Adapter. It lowers dependence on protected state and avoids class explosion, while requiring discipline around wrapper ordering, lifecycles, configuration, error semantics, and delegation depth. Do not build abstractions that merely forward; do not dismantle inheritance when a domain subtype has a stable contract.

A good refactoring preserves committed behavior, clarifies ownership, and allows one capability to change without touching unrelated capabilities. Verify with contract tests, side-effect tests, and change history; migrate every caller before removing the legacy hierarchy. **Composition is a reasoned design choice, not a rule to abolish all inheritance.**

# Using Immutable Data When Appropriate

When two modules hold references to the same mutable object, one side can accidentally alter data that the other side is relying on. Bugs often do not appear at the mutation site: one consumer modifies a field of the object, another consumer reads it later and receives a different result from what it assumed. Such dependencies through shared state make behavior unpredictable and cause implementation changes to trigger cascading effects.

**Immutable data** is data that is not modified in place after creation. When a new state is needed, the program creates a new value or structure representing that state. Multiple components can safely read the same immutable value without worrying that another consumer will silently alter its contents.

In loosely coupled design, immutable data is especially useful at module boundaries, in messages, and in shared snapshots. It reduces dependence on access order, limits side effects, and clarifies what data a consumer receives. However, not all state needs to be immutable. Business state still needs to change; what matters is placing mutation authority in the right owning component and publishing new state through clear contracts.

## 1. What Does Immutable Mean?

An immutable value retains its contents after creation. When an update is needed, the program creates a new value instead of mutating the old one.

For example, with a two-dimensional point:

~~~ts
type Point = Readonly<{
  x: number;
  y: number;
}>;

const start: Point = { x: 2, y: 5 };

const moved: Point = {
  x: start.x + 3,
  y: start.y + 1
};
~~~

After creating `moved`, `start` still retains its original coordinates. Both values can coexist and be used independently.

With mutable data, updates typically occur directly on the same object:

~~~ts
type MutablePoint = {
  x: number;
  y: number;
};

const point: MutablePoint = { x: 2, y: 5 };
point.x += 3;
point.y += 1;
~~~

A mutable style is not automatically wrong. It fits when a single component owns the state and controls every change. Risk rises when multiple components hold mutable references to the same object without clear ownership rules.

Distinguish two ideas:

- **Immutable data:** a value or snapshot that is not modified after publication.
- **Business state:** can change over time through valid actions.

An order can transition from pending confirmation to confirmed and then delivered. Using immutable data does not prevent those transitions; each transition produces a new state or a new event according to rules owned by `Order`.

## 2. Why Does Shared Mutable Data Create Coupling?

Suppose Inventory gives Checkout a product information object. Both hold a reference to the same object:

~~~ts
type ProductInfo = {
  productId: string;
  name: string;
  availableQuantity: number;
};

const product: ProductInfo = {
  productId: "P-100",
  name: "Keyboard",
  availableQuantity: 8
};

const inventoryView = product;
const checkoutView = product;

checkoutView.availableQuantity = 0;
~~~

After the final line, `inventoryView` also sees `availableQuantity` equal to `0` because both variables point to the same object. Checkout has mutated data that Inventory may treat as its own state.

This creates several forms of coupling:

- **Alias coupling:** multiple variables or modules reference the same object.
- **Order coupling:** outcomes depend on which consumer mutates the data first.
- **Side-effect coupling:** a call that appears read-only or preparatory mutates state elsewhere.
- **Temporal coupling:** a consumer holds a reference and observes data changing at an unexpected time.
- **Ownership coupling:** it is unclear which component is permitted to modify which fields.
- **Testing difficulty:** tests can interfere with each other by sharing mutable objects or fixtures.

A module may unintentionally rely on another consumer not mutating an object. That assumption is rarely expressed in the API signature. Adding a new consumer or changing how data is cached can introduce bugs even when the interface has not changed.

Immutable data removes part of this risk: if a consumer receives a value it cannot mutate, it can read and compute without altering source state.

## 3. Sharing Immutable Snapshots Across Module Boundaries

A useful organization lets the data-owning module decide how updates occur while other modules receive read-only snapshots.

For example, `Order` owns order state. Consumers can receive an `OrderSnapshot`:

~~~ts
type OrderLineSnapshot = Readonly<{
  productId: string;
  quantity: number;
  unitPrice: number;
}>;

type OrderSnapshot = Readonly<{
  id: string;
  status: "draft" | "confirmed" | "cancelled";
  lines: readonly OrderLineSnapshot[];
  total: number;
  version: number;
}>;

interface OrderQueries {
  getById(orderId: string): Promise<OrderSnapshot | null>;
}
~~~

The snapshot provides the information consumers need. Fields and lists are declared read-only at the type level. Consumers can display, calculate, or generate reports without accessing `Order`'s internal aggregate directly.

When a consumer wants to modify the order, it sends a request with business intent:

~~~ts
type AddOrderLine = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
  expectedVersion: number;
}>;

interface OrderCommands {
  addLine(command: AddOrderLine): Promise<OrderSnapshot>;
  cancel(orderId: string, reason: string): Promise<OrderSnapshot>;
}
~~~

`Order` validates the request, checks authorization, preserves invariants, and decides the new state. Consumers do not directly assign `status` or edit `total`. Thus, update authority remains with the owner; immutable data serves as a safe exchange format between components.

This combines encapsulation with immutable data:

- The owner holds the authoritative state and state-transition logic.
- Consumers receive immutable snapshots tailored to read needs.
- Changes flow through commands or public APIs.
- The owner returns a new snapshot or emits events describing the change.

## 4. Creating New State Instead of Mutating in Place

In an immutable style, update operations typically return a new structure. For example, adding a line item to a snapshot:

~~~ts
type Line = Readonly<{
  productId: string;
  quantity: number;
  unitPrice: number;
}>;

type Cart = Readonly<{
  lines: readonly Line[];
  total: number;
}>;

function addLine(cart: Cart, line: Line): Cart {
  const nextLines = [...cart.lines, line];

  return {
    lines: nextLines,
    total: nextLines.reduce(
      (sum, item) => sum + item.quantity * item.unitPrice,
      0
    )
  };
}
~~~

`addLine` does not mutate `cart`. It builds a new list and returns a new `Cart`. The old value remains available for comparison, history tracking, or serving a consumer still processing the earlier snapshot.

This style also makes functions easier to test: identical inputs produce identical outputs provided the function does not depend on external state or randomness. That is a core property of a **pure function**.

A pure function typically has two properties:
- Its result depends solely on the passed-in inputs.
- Calling the function does not alter external state or produce observable side effects.

Not every business operation can be pure. Charging money, writing to a database, or publishing messages all have side effects. However, decision-making calculations can be separated into pure functions, leaving the owner to execute side effects after verifying the result.

## 5. Shallow Immutability vs. Deep Immutability

A common source of confusion is assuming that marking an object `readonly` makes all nested data immutable as well.

Example:

~~~ts
type OrderView = Readonly<{
  id: string;
  address: {
    city: string;
  };
}>;

const view: OrderView = {
  id: "O-100",
  address: { city: "Hanoi" }
};

view.address.city = "Da Nang";
~~~

In TypeScript, `Readonly` above only prevents reassigning top-level properties such as `id` or `address`. The nested `address` object can still be mutated. This is **shallow immutability**.

To express deeper immutability in types, nested layers must also be declared read-only:

~~~ts
type AddressView = Readonly<{
  city: string;
}>;

type OrderView = Readonly<{
  id: string;
  address: AddressView;
}>;
~~~

For arrays, use a read-only array type, and elements must also be read-only when they are objects:

~~~ts
type OrderLine = Readonly<{
  productId: string;
  quantity: number;
}>;

type OrderView = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;
~~~

Note that TypeScript's `readonly` is primarily a compile-time check. It does not automatically freeze objects at runtime. Another mutable reference can still mutate the object if held elsewhere.

In JavaScript, `Object.freeze` prevents runtime property modification on the frozen object itself, but by default it only freezes shallowly. Nested objects must be frozen separately if deep freezing is desired; types like `Map`, `Set`, `Date`, or objects with custom behavior also need careful handling. Therefore, do not treat a single freeze call as a deep immutability guarantee for arbitrary structures.

## 6. Using Immutable DTOs and Value Objects at Boundaries

Components frequently exchange data across APIs, messages, or internal interfaces. Passing mutable entities or ORM-managed objects directly across boundaries can cause consumers to inadvertently depend on lazy loading, change tracking, internal associations, or persistence-layer write behavior.

One option is to map data into DTOs or value objects with clear semantics that disallow mutation:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: string;
}>;

type ProductSummary = Readonly<{
  id: string;
  displayName: string;
  price: Money;
}>;

interface CatalogQueries {
  getProduct(productId: string): Promise<ProductSummary | null>;
}
~~~

Here `Money` represents an amount in the currency's minor unit—such as cents—along with the currency code. This avoids forcing consumers to guess the unit of a bare `number`. Catalog's owner can change tables or its ORM without exposing storage details.

Immutable DTOs fit well when:
- Multiple consumers need to read the same information.
- Consumers do not need to modify source state.
- Data is sent across processes or over the network.
- You want to avoid sharing mutable entities or objects with complex lifecycles.
- Snapshots must be retained for auditing, reporting, or deferred processing.

Avoid turning every DTO into a full replica of the domain model. Include only fields the consumer needs and that have clear meaning in the contract. Extra fields widen the contract and couple consumers to unnecessary details.

## 7. Immutable Data in Messages and Events

Messages are often delivered to multiple consumers that may process them at different times or in different processes. If a payload is mutated after publishing, one subscriber may receive different contents than another, or logged data may no longer match what was emitted.

Accordingly, an event payload should be treated as an immutable snapshot at the moment of emission:

~~~ts
type OrderPlaced = Readonly<{
  eventId: string;
  orderId: string;
  occurredAt: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
  totalMinor: number;
  currency: string;
}>;
~~~

An event describes something that has already occurred. Consumers read the payload and build their own state. Consumers do not edit events to modify source data; if a business adjustment is needed, they send a command to the owner.

Useful guidelines:

- Build payloads from confirmed data rather than directly sharing a mutable entity currently being updated.
- Use stable types and formats for timestamps, monetary amounts, and identifiers.
- Omit internal fields consumers do not need.
- Attach `eventId` or an equivalent identifier for deduplication when required.
- Specify schema versioning and how consumers handle new fields or new statuses.
- Never mutate an old event to reflect current state; emit a new event or provide a fresh snapshot.

Payload immutability does not mean an event is processed only once. Messaging systems can still redeliver messages. Consumers need idempotency and duplicate-handling rules as specified by the delivery contract.

## 8. Immutability and Shared State in Concurrent Systems

When multiple threads or processes access a mutable object concurrently, race conditions can arise. One thread reads stale state, another updates it, and the first thread overwrites the new result. Immutable data reduces the risk of a reference being unexpectedly mutated mid-read.

For example, two consumers both receive a snapshot showing available stock of 1. Both can compute that they are allowed to reserve one unit. Having an immutable snapshot prevents them from corrupting each other's local view, yet by itself it does not resolve update conflicts at the owner.

The owner still needs mechanisms guaranteeing atomic operations, such as:
- Transactions and appropriate locks.
- Optimistic concurrency with versions or ETags.
- Conditional updates based on current state.
- Idempotency keys for retryable requests.
- Queues or per-resource serializers when required.

Versioning example:

~~~ts
type InventorySnapshot = Readonly<{
  productId: string;
  available: number;
  version: number;
}>;

type ReserveCommand = Readonly<{
  productId: string;
  quantity: number;
  expectedVersion: number;
}>;

interface Inventory {
  getSnapshot(productId: string): Promise<InventorySnapshot>;
  reserve(command: ReserveCommand): Promise<InventorySnapshot>;
}
~~~

The consumer sends `expectedVersion` with its request. The owner accepts the update only if the current version still matches and business rules are satisfied. If another consumer updated first, the owner can return a conflict so the consumer reads a fresh snapshot and decides again.

Thus, data immutability reduces side effects from shared references; transactions or concurrency controls remain essential to protect the correctness of competing updates.

## 9. Combining Immutable Data with Encapsulated Mutable State

You should not force immutable structures everywhere. A component may need to manage frequently changing state while optimizing memory or performance. What matters is keeping mutable state inside the owner, routing all changes through controlled behavior, and exposing only immutable data to consumers at the boundary.

For example, an `Order` aggregate can maintain mutable internal fields to carry out state transitions within a single business unit of work. When publishing externally, it constructs a snapshot:

~~~ts
type OrderLine = {
  productId: string;
  quantity: number;
  unitPrice: number;
};

class OrderAggregate {
  private status: "draft" | "confirmed" | "cancelled" = "draft";
  private readonly lines: OrderLine[] = [];

  constructor(private readonly id: string) {}

  addLine(line: OrderLine): void {
    this.lines.push({ ...line });
  }

  confirm(): void {
    if (this.lines.length === 0) {
      throw new Error("An empty order cannot be confirmed");
    }
    this.status = "confirmed";
  }

  toSnapshot(version: number): OrderSnapshot {
    return {
      id: this.id,
      status: this.status,
      lines: this.lines.map(line => ({
        productId: line.productId,
        quantity: line.quantity,
        unitPrice: line.unitPrice
      })),
      total: this.calculateTotal(),
      version
    };
  }

  private calculateTotal(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0
    );
  }
}
~~~

This illustrates encapsulating mutable state inside an aggregate and generating snapshots for consumers. In a real implementation, ensure `OrderLine` and `OrderSnapshot` types are declared consistently, data is copied deeply enough, and persisting state along with its version happens inside an appropriate transaction.

This model balances two needs:
- The owner can organize internal updates in a way suited to business logic and performance.
- Consumers receive stable values without permission to directly mutate the owner's state.

## 10. When Should You Use Immutable Data?

Immutable data is particularly valuable wherever multiple consumers or processing flows read the same value.

| Scenario | Suitability | Rationale |
|---|---|---|
| DTOs returned from APIs or other modules | Highly suitable | Consumers primarily read and should not mutate source data |
| Event or message payloads | Highly suitable | Contents must remain unchanged after emission |
| Snapshots for reporting or auditing | Highly suitable | Must reflect data at a specific point in time |
| Application configuration after loading | Suitable | Prevents one component from accidentally altering another's configuration |
| Value objects like `Money`, `DateRange`, `Coordinates` | Suitable | Values are defined by their contents and rarely need in-place mutation |
| Internal aggregate state | Design-dependent | Can be mutable if the owner encapsulates and controls all transitions |
| Large buffers or high-performance binary data | Requires trade-offs | Copying can be memory-intensive; requires explicit ownership management |
| Sockets, streams, transactions, file handles | Unsuitable as immutable values | These are lifecycle resources with operational state |

Immutable data delivers the clearest benefits when values are widely shared, retained, or processed independently. For lifecycle-bound resources such as connections, streams, or transactions, manage resource state and ownership instead of applying immutability mechanically.

## 11. Costs and Limitations to Consider

Creating new copies on updates can increase memory and CPU overhead, especially with large structures or high update frequencies. Copying an entire object tree on every change can degrade performance.

Techniques to reduce overhead:

**Structural sharing.** Recreate only the modified portion of a structure and reuse unchanged immutable branches. This cuts down the amount of data copied, provided shared portions are truly never mutated.

**Copy-on-write.** Create a copy only when modification is needed. This can fit large structures, though copy timing and ownership must be clearly understood.

**On-demand snapshots.** Create DTOs containing only the fields a consumer needs rather than copying entire entities or aggregates.

**Scope immutability carefully.** Use immutability at boundaries and for shared data; keep mutable state encapsulated inside the owner when performance or domain modeling justifies it.

Also keep in mind:
- Immutability does not validate data by itself. Invalid values can still be constructed if inputs are not checked.
- Immutability does not guarantee cross-service consistency.
- Immutability does not replace transactions, locks, or concurrency control.
- Compile-time `readonly` does not prevent runtime mutation.
- Shallow copying can still expose mutable nested objects.
- Overly complex immutable structures can make APIs awkward to read and use.

Choose the degree of immutability based on state-sharing risks, consumer needs, and runtime costs.

## 12. Testing to Protect Immutable Data

Tests should verify that old data is not unexpectedly mutated and that consumers cannot corrupt the owner's state.

Useful test categories:

**Pure function tests:** identical inputs yield identical outputs and the original input remains untouched.

**Snapshot tests:** after creating a snapshot, subsequent internal state changes do not alter the older snapshot's contents.

**Boundary tests:** DTOs or events do not leak mutable references to internal entities.

**Deep immutability tests:** verify nested objects, arrays, and collections—not only top-level properties.

**Concurrency tests:** multiple requests updating the same resource still preserve invariants at the owner.

**Versioning tests:** updates carrying a stale `expectedVersion` are detected and handled per contract.

Example with a pure function:

~~~ts
it("creates a new cart without changing the original", () => {
  const original: Cart = {
    lines: [{ productId: "P-1", quantity: 1, unitPrice: 100 }],
    total: 100
  };

  const next = addLine(original, {
    productId: "P-2",
    quantity: 2,
    unitPrice: 50
  });

  expect(original.lines).toHaveLength(1);
  expect(original.total).toBe(100);
  expect(next.lines).toHaveLength(2);
  expect(next.total).toBe(200);
});
~~~

This test verifies that the operation returns a new state and leaves the input untouched. Additional tests are still required to verify that the owner persists the new state properly and consumers receive snapshots matching the contract.

## 13. Process for Adopting Immutability in an Existing System

When shared state is found to be causing coupling, you can improve it in steps:

1. **Locate shared data:** identify objects, collections, entities, or payloads referenced by multiple modules.
2. **Identify the owner:** clarify the authoritative component and the invariants that must be protected.
3. **Classify usage:** do consumers only read, need a snapshot, or genuinely require business changes?
4. **Design read contracts:** create read-only DTOs, value objects, or snapshots with clear fields and semantics.
5. **Route updates through the owner:** replace direct object edits or direct writes with authoritative commands or APIs.
6. **Choose immutability depth:** decide between shallow or deep immutability, copying strategy, and how collections or nested objects are handled.
7. **Test behavior:** protect inputs, old snapshots, invariants, concurrency, and substitutability.
8. **Measure costs:** observe memory, CPU, payload sizes, and latency to tune copying or structural sharing.

Avoid converting an entire mutable model to immutable just to reduce coupling. Start at boundaries with many consumers, where state is shared, or where side-effect bugs are hard to trace.

## 14. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming TypeScript `readonly` enforces runtime safety | Objects can still be mutated via other mutable references | Control aliases, copy data, and use runtime protection when needed |
| Freezing only the top-level object | Nested data can still change | Consider deep immutability or read-only structured DTOs |
| Consumers receiving the owner's mutable entities | State can be mutated bypassing business rules | Return snapshots or read-only DTOs |
| Using immutability as a substitute for concurrency control | Competing updates can still overwrite or read stale versions | Use transactions, versions, and conditional updates |
| Treating immutable events as delivered exactly once | Messages can still be redelivered | Design idempotency in consumers |
| Deep-copying all data on every update | High memory and CPU cost | Use structural sharing or on-demand snapshots |
| Making every resource immutable | Hard to manage sockets, streams, and transactions | Distinguish value data from lifecycle resources |
| Letting consumers construct new state and write directly to the source | The owner loses control over invariants | Consumers send commands; the owner decides the new state |

## 15. Checklist for Choosing Immutable Data

Before publishing a data structure to another module, verify:

- [ ] Do multiple consumers hold or read the same reference?
- [ ] Do consumers actually need to modify the source data?
- [ ] Have the owner and update authority been clearly defined?
- [ ] Does the snapshot or DTO contain only the fields consumers need?
- [ ] Are nested types and collections protected from unintended mutation?
- [ ] Is copying, runtime freezing, or only a compile-time read-only contract needed?
- [ ] Does old state need to be preserved for auditing, comparison, or async processing?
- [ ] Do concurrent updates require versioning, transactions, or idempotency?
- [ ] Are the memory and CPU costs of creating new values acceptable?
- [ ] Are there tests confirming snapshots remain unchanged and the owner still protects invariants?

## Conclusion

Immutable data lets multiple components read the same value without worrying that another consumer will mutate it in place. This approach works well for DTOs, snapshots, events, configuration, and value objects at module boundaries. Business state can still change, but update authority should belong to the owner and proceed through meaningful commands or APIs. Distinguish shallow from deep immutability, compile-time `readonly` from runtime protection, and data immutability from concurrency control. Selective application—combined with encapsulation and contract testing—reduces side effects from shared state and makes collaborating components less dependent on implementation details.

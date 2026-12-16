# Analyzing Indirect Changes When Multiple Components Mutate the Same Object

## Lesson Objectives

In a system, multiple components can receive a reference to the same object and read or mutate that object. When one component modifies state, other components can observe the result even though they never called the modifying component. A small change can therefore produce indirect effects through aliases, nested objects, derived data, or execution order.

Loosely coupled design needs to clarify who owns state, who is permitted to change it, and which parties are affected. After this lesson, you will be able to:

- Identify mutable objects referenced by multiple components.
- Trace write, read, and indirect change paths through nested objects.
- Analyze the impact of multiple writers on the same state and derived data.
- Detect dependencies on call order, timing, and asynchronous operations.
- Build a writer/reader map to estimate the blast radius.
- Choose risk-reduction approaches using state ownership, commands, snapshots, immutable data, and appropriate tests.

## 1. Indirect Changes from Shared Objects

A shared object arises when multiple variables or components hold a reference to the same mutable region of state. In JavaScript/TypeScript, object assignment usually copies the reference rather than copying the entire object:

```typescript
const order = { status: "PENDING" };
const checkoutView = order;
const supportView = order;

checkoutView.status = "PAID";

console.log(supportView.status); // "PAID"
```

`checkoutView` and `supportView` are two different names for the same object. `supportView` sees the new state even though it did not call `checkoutView`. This is an indirect change caused by aliasing (multiple references pointing to one object).

An **indirect change** is a change observed by one component whose cause originates in another component, through shared state or an intermediary collaboration mechanism. It can occur without a direct call between the two components at the time of the change.

### 1.1. Direct Aliasing

```typescript
const shared = { enabled: true };
const featureA = shared;
const featureB = shared;

featureA.enabled = false;
// featureB.enabled is also false
```

If `featureA` and `featureB` belong to two different modules, both modules have the ability to alter state that the other relies on. Separate variable names do not create separate ownership.

### 1.2. Aliasing Through Nested Objects

Even when two components do not share the root object, they can still reference the same child object:

```typescript
const address = { city: "Da Nang" };
const order = { shippingAddress: address };
const customer = { defaultAddress: address };

order.shippingAddress.city = "Hue";

console.log(customer.defaultAddress.city); // "Hue"
```

Structurally, `order` and `customer` appear to be two independent objects. However, `shippingAddress` and `defaultAddress` point to the same `address`. A change in the order flow mutates the customer profile.

### 1.3. Mutation Through Methods or Collections

Not every mutation takes the form of a direct field assignment. The following operations also modify shared state:

```typescript
order.items.push(newItem);
order.items.splice(0, 1);
order.items.sort(compareItems);
cache.set(order.id, order);
sharedMap.delete(key);
```

Methods such as `add`, `remove`, `update`, `reset`, `clear`, `set`, or custom setters can also mutate internal data. You must trace mutations on child objects and collections, not just search for `=`.

## 2. Why Do Multiple Writers Create Tight Coupling?

When multiple components mutate the same object, they depend on the same structure and state, and must understand the effects of operations performed by other parties.

| Risk | Mechanism | Consequence |
|---|---|---|
| Unintended side effects | One writer modifies a field used by another reader. | The reader's behavior changes even though its code did not change. |
| Mutual overwrites | Multiple writers update the same field or replace the whole object. | A valid update is lost or overwritten. |
| Invalid intermediate state | One writer updates part of the object before another writer finishes. | Readers observe an inconsistent combination of fields. |
| Order dependency | Writer B assumes writer A has already run first. | Reordering calls or adding a branch produces incorrect results. |
| Stale derived data | Aggregate fields are not recalculated after source data changes. | Totals, quantities, or statuses do not match the underlying data. |
| Hard to trace | Multiple places have permission to mutate the same state. | Difficult to determine which change caused a bug and who is responsible. |
| Fragile tests | Tests must construct the entire object graph and mutation sequence. | Tests break easily when structure or call flow changes. |

Risk increases when the object has a long lifetime, many aliases, multiple writers, asynchronous operations, or multiple fields linked by invariants.

## 3. Example: Multiple Components Mutating an Order Draft

Suppose the checkout flow shares an `OrderDraft`. Pricing updates the discount, Shipping updates the shipping fee, Tax calculates taxes, and the preview screen reads the total.

```typescript
type OrderDraft = {
  items: Item[];
  subtotal: number;
  discount: number;
  shippingFee: number;
  tax: number;
  total: number;
  shippingAddress: {
    city: string;
    postalCode: string;
  };
};
```

The components receive the object and mutate fields directly:

```typescript
const draft: OrderDraft = loadDraft();

pricingService.applyDiscount(draft);
shippingService.updateFee(draft);
taxService.recalculate(draft);
previewService.render(draft);
```

A simplified version of the writers:

```typescript
class PricingService {
  applyDiscount(draft: OrderDraft): void {
    draft.discount = calculateDiscount(draft.subtotal);
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}

class ShippingService {
  updateFee(draft: OrderDraft): void {
    draft.shippingFee = feeFor(draft.shippingAddress.city);
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}

class TaxService {
  recalculate(draft: OrderDraft): void {
    draft.tax = taxFor(
      draft.subtotal - draft.discount + draft.shippingFee,
    );
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}
```

Each service may behave correctly under its own local assumptions, yet the overall object has multiple writers. If `PreviewService` reads `total` after Shipping updates it but before Tax recalculates, it sees an interim total. If one branch forgets to call `TaxService`, the final state is also wrong. If a writer updates `shippingAddress.city`, shipping fee and tax may need recalculation even though those two services were not called directly.

The core issue is that `OrderDraft` state is controlled from multiple places and its fields are interrelated. A reader must know the entire chain of writers and the order in which they run just to understand the value of `total`.

### 3.1. Writer/Reader Matrix

Record which component reads and which component writes each part of the object:

| Component | Reads | Writes |
|---|---|---|
| `PricingService` | `subtotal`, `shippingFee`, `tax` | `discount`, `total` |
| `ShippingService` | `shippingAddress.city`, `subtotal`, `discount`, `tax` | `shippingFee`, `total` |
| `TaxService` | `subtotal`, `discount`, `shippingFee` | `tax`, `total` |
| `PreviewService` | `discount`, `shippingFee`, `tax`, `total` | None |
| `AddressEditor` | `shippingAddress` | `shippingAddress.city`, `shippingAddress.postalCode` |

The matrix shows that `total` has three writers and multiple readers. The shipping address has one direct writer but can indirectly affect shipping fee, tax, and total. If you only search for assignments to `total`, you may miss impact paths starting from `AddressEditor`.

### 3.2. Change Flow Diagram

```mermaid
flowchart TD
    A[AddressEditor] -->|writes city| D[(OrderDraft.shippingAddress)]
    D -->|affects fee| S[ShippingService]
    S -->|writes shippingFee and total| O[(OrderDraft)]
    P[PricingService] -->|writes discount and total| O
    T[TaxService] -->|writes tax and total| O
    O -->|reads state| V[PreviewService]
```

The diagram shows that a propagation path can begin from a nested field. `AddressEditor` does not need to know about `PreviewService`, yet its change can still alter preview data after the fee-calculation rules rerun.

## 4. Analyzing Indirect Changes by Impact Path

To understand a change, do not only ask "who calls this writer?"—also ask "who holds or reads the state that this writer modifies?". Analyze along the following paths.

### 4.1. Reference Path (Alias Path)

Trace from where the object is created to every place that receives a reference:

1. Where is the object created and who holds the initial reference?
2. Through which constructors, parameters, return values, collections, or containers is the reference passed?
3. Are any child objects returned or stored separately in another module?
4. Is the reference cached, registered as a listener, or held in a singleton?
5. Is there a true copy, or merely an alias to the same object?

For example, `const copy = original` only creates an alias. A shallow spread such as `{ ...original }` creates a new outer object, but nested child objects can still be shared:

```typescript
const original = {
  customer: { city: "Da Nang" },
};

const shallowCopy = { ...original };
shallowCopy.customer.city = "Hue";

console.log(original.customer.city); // "Hue"
```

Therefore, when evaluating an "object copy," verify the copy depth and any nested references.

### 4.2. Mutation Path (Write Path)

List all operations that can modify the object:

- Direct assignment to a field or nested property.
- Calling a setter or state-mutating method.
- Adding, deleting, sorting, or replacing collection elements.
- Calling a function that takes a mutable object and has permission to mutate it.
- Modifications via a Proxy, ORM change tracking, observer, or callback.
- Loading new data into the same object reference via merge, assign, or deserialization operations.

Do not search only for `object.field =`. A function like `normalize(order)` or `refresh(order)` can mutate multiple internal fields without its signature making that obvious.

### 4.3. Observation Path (Read Path)

Find readers that depend on the modified field. A reader may:

- read directly immediately after the call;
- read later from a cache or singleton;
- react when an observer/listener receives a notification;
- use that field to compute a derived value;
- serialize the object to send over an API or log it;
- use the object in a pending asynchronous request.

A component might not read the field directly yet still depend on it through another function. For example, `createInvoice(order)` reads `order.total` internally; the caller does not see this dependency in the function signature.

### 4.4. Derived Impact Path

A mutation can affect values computed from it. For example:

```text
shippingAddress.city
        ↓
shippingFee
        ↓
taxableAmount
        ↓
tax
        ↓
total
        ↓
paymentRequest / invoice / preview
```

This is a data dependency chain. When a source field changes, determine which derived values must be recalculated, invalidated, or notified. If a derived value is stored without an update mechanism, it can become stale data.

## 5. Dependencies on Order and Timing

Multiple writers on the same object often create temporal coupling: a correct result depends on operations executing in a specific order or at a specific time.

### 5.1. Call Order

Suppose `TaxService` computes tax based on shipping fee and discount. If it runs before those values are updated, the tax result is based on stale data. If the UI reads the object between two steps, it may display an incomplete state.

Define clearly:

- Which sequence is required by the business rules?
- Can any steps run in parallel?
- When a step fails, what state is the object left in?
- Can the object be read while a workflow is updating it?
- Who is responsible for marking the draft complete and publishing the new state?

If order is part of the contract, it must be coordinated in one explicit place and tested. If there is no business reason to depend on order, design independent calculations or group updates into a single transaction.

### 5.2. Asynchronous Updates and Race Conditions

Two tasks can read the same stale state and write back results based on that state:

```typescript
async function addItem(draft: OrderDraft, item: Item) {
  const currentTotal = draft.total;
  await loadProductPrice(item.sku);
  draft.items.push(item);
  draft.total = currentTotal + item.price;
}
```

If two `addItem` calls run concurrently, both can read the same `currentTotal`. On write, the later update can overwrite the earlier one. This is a lost update. Additionally, `items` may contain both items while `total` reflects only one item.

For state stored in a database, consider transactions, optimistic concurrency/versioning, locks, or atomic updates. For in-process objects, serialize operations or use a single owner to coordinate mutations. Do not assume `async/await` makes update operations atomic.

### 5.3. Side Effects via Observers, Setters, and ORMs

A single change can trigger additional behavior:

- A setter updates another field or emits an event.
- An observer notifies a cache, UI, or another service.
- An ORM hook updates timestamps, audit records, or related associations.
- A Proxy records the mutation and triggers callbacks.
- An event handler updates a projection or sends a notification.

When tracing a bug, distinguish the initial assignment from the side effects triggered afterward. If side effects are not advertised or controlled, a single line of code can trigger an unpredictable chain of changes.

## 6. Distinguishing In-Memory Shared Objects from Infrastructure-Shared State

Not every case where multiple components mutate "an object" involves sharing a single JavaScript reference.

| Context | Sharing Mechanism | Risks to Consider |
|---|---|---|
| Same process | Multiple variables hold the same object reference. | Aliasing, nested mutations, races in async tasks. |
| Singleton/container | Multiple requests share the same stateful instance. | Cross-request data leakage, update contention. |
| Cache | Multiple modules read/write the same key or cached object. | Stale cache, overwrites, incorrect invalidation. |
| Database | Multiple transactions read/write the same record or table. | Lost updates, dirty reads depending on isolation, conflicts, and schema coupling. |
| Message/event | Multiple consumers receive copies of the payload. | Shared dependency on schema/semantics; duplicate handling, out-of-order delivery, or diverged derived state. |
| Shared memory | Multiple processes/threads access a shared memory region. | Race conditions, synchronization, and visibility. |

When data is serialized over the network, in-memory references are not shared directly. Still, services can mutate the same remote state source or depend on the same data contract. Describe the exact type of sharing in order to choose the right solution.

## 7. Process for Analyzing Indirect Impact

When an object is mutated by multiple components, follow this process to determine the blast radius before refactoring.

### Step 1: Select the Object and Change Under Investigation

Record the object name, creation site, lifetime, and the changing field. For example: `OrderDraft.total` becomes wrong after the shipping address is edited. A concrete question bounds the trace.

### Step 2: Find All Aliases and Where References Escape

Trace where the object is passed, returned, stored in containers or caches, or bound to callbacks. Identify which places receive the same reference and which receive shallow or deep copies.

### Step 3: List All Writers

Record every operation that can mutate the object, including nested field mutations, collections, setters, and side effects. For each writer, note the owning component, mutated fields, and invocation conditions.

### Step 4: List Readers and Derived Data

Find where the modified fields are read, which functions compute results from them, and which consumers read derived values. Distinguish direct readers from indirect readers.

### Step 5: Identify Order and Concurrency

Inspect call sequences, callbacks, queues, promises, concurrent requests, and transactions. Look for implicit assumptions such as "shipping fee is always calculated before tax" or "only one request edits the object at a time."

### Step 6: Draw the Change Graph

Draw edges from writers to the state they mutate, from state to readers, and from source data to derived values. Label edge types as `write`, `read`, `derive`, `notify`, or `persist` to distinguish impact paths.

### Step 7: Assess Scope and Risk Level

Prioritize objects with many writers, many readers, many aliases, long lifetimes, many interdependent fields, or asynchronous updates. Having many readers is not inherently a bug; many readers over an immutable snapshot generally carry far less risk than many writers over a mutable object.

### Step 8: Choose Modification Boundaries and Verify

Choose an owner for the state, narrow write access, extract pure calculations, or publish snapshots. Add tests for invariants, ordering, concurrency, and side effects before removing the old mutation paths.

## 8. Complete Analysis Example: Shared Customer Profile

Suppose a customer profile object is used across multiple flows:

```typescript
type CustomerProfile = {
  id: string;
  address: {
    city: string;
    postalCode: string;
  };
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  deliveryEligible: boolean;
};
```

Components perform the following actions:

```typescript
// SupportService
profile.address.city = requestedCity;

// RiskReviewService
profile.riskLevel = evaluateRisk(profile);

// DeliveryService
profile.deliveryEligible = isServiceable(profile.address);

// CheckoutService
if (profile.deliveryEligible && profile.riskLevel !== "HIGH") {
  createOrder();
}
```

Support only intends to update the address. However, an address change can invalidate delivery eligibility. If `DeliveryService` has not rerun yet, `deliveryEligible` may still hold the result from the old address. Checkout reads a mixed state combining the new address with the stale flag, producing an inconsistent decision.

Read/write matrix:

| Component | Reads | Writes |
|---|---|---|
| `SupportService` | `id` | `address.city` |
| `RiskReviewService` | `address`, risk data | `riskLevel` |
| `DeliveryService` | `address` | `deliveryEligible` |
| `CheckoutService` | `deliveryEligible`, `riskLevel` | Does not write profile |

Impact paths to trace:

```mermaid
flowchart TD
    S[SupportService] -->|write city| A[(CustomerProfile.address)]
    A -->|input| D[DeliveryService]
    D -->|write flag| E[(deliveryEligible)]
    A -->|input| R[RiskReviewService]
    R -->|write risk| L[(riskLevel)]
    E --> C[CheckoutService]
    L --> C
```

A design with clearer responsibilities lets the customer module own address updates and emit an outcome requiring re-evaluation. The delivery module computes eligibility from the new address, and checkout uses a versioned or confirmed result within a single use case. Do not let `SupportService` mutate part of an object directly and expect derived flags elsewhere to update themselves.

Example command and result contract:

```typescript
type ChangeCustomerAddress = Readonly<{
  customerId: string;
  city: string;
  postalCode: string;
}>;

type AddressChangeResult = Readonly<{
  customerId: string;
  profileVersion: number;
  address: Readonly<{ city: string; postalCode: string }>;
}>;

const result = await customerService.changeAddress(command);
const eligibility = await deliveryPolicy.evaluate(result.address);
await customerService.recordDeliveryEligibility({
  customerId: result.customerId,
  profileVersion: result.profileVersion,
  eligible: eligibility.eligible,
});
```

This snippet illustrates an explicit contract. In a real system, updating the address and eligibility may require a workflow or a "pending evaluation" state to handle failures between steps. The version identifies which address version an evaluation result belongs to, preventing stale evaluation results from overwriting a profile that has since changed again.

## 9. How to Reduce Risk from Multiple Writers

### 9.1. Identify One Owner for Business State

Choose a module or aggregate responsible for protecting invariants and changing state. Other components send commands or call the owner's API. The owner checks preconditions and applies changes according to the rules.

Having one owner does not mean all logic must live in one large class. It means authority to change state is coordinated through a boundary with clear accountability.

### 9.2. Expose Commands Instead of Mutable References

Instead of returning an internal object for callers to mutate:

```typescript
const profile = await profiles.get(customerId);
profile.address.city = city;
await profiles.save(profile);
```

Expose meaningful actions:

```typescript
await customers.changeAddress({ customerId, city, postalCode });
```

The owner can validate, bump the version, write an audit record, and emit events once the state is valid.

### 9.3. Use Immutable Snapshots or DTOs for Readers

Readers usually only need to observe data. Providing a snapshot instead of a mutable object reduces the chance of accidental state mutation:

```typescript
type CustomerSummary = Readonly<{
  customerId: string;
  city: string;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  version: number;
}>;
```

Snapshots need clear semantics: what point in time they reflect and how stale they may be. `Readonly` in TypeScript is primarily a compile-time constraint; if runtime protection is needed, avoid leaking mutable references or copy/freeze appropriately.

### 9.4. Separate Pure Calculations from Mutations

Pure calculations accept inputs and return new results without mutating inputs:

```typescript
type PricingInput = Readonly<{
  subtotal: number;
  discount: number;
  shippingFee: number;
}>;

type PricingResult = Readonly<{
  taxableAmount: number;
  tax: number;
  total: number;
}>;

function calculatePricing(input: PricingInput): PricingResult {
  const taxableAmount = input.subtotal - input.discount + input.shippingFee;
  const tax = taxableAmount * 0.1;

  return {
    taxableAmount,
    tax,
    total: taxableAmount + tax,
  };
}
```

Pure functions are easy to test and create no side effects on objects passed in by callers. An owner can receive the result and decide to update state in a controlled step.

### 9.5. Manage Concurrency and Versioning

When multiple requests can update the same state, use mechanisms suited to the storage layer:

- transactions to group updates that must be atomic;
- optimistic concurrency with versions to detect changed data;
- locks or atomic updates when protecting read-modify-write operations;
- idempotency keys so retries do not duplicate effects;
- explicit conflict handling instead of silent overwrites.

No single synchronization mechanism fits every system. Determine the required consistency, lock duration, retry capability, and behavior when a step fails.

## 10. Testing Indirect Changes

Tests need to prove that mutations do not corrupt readers, invariants, or derived data.

| Test Type | Question to Answer | Example |
|---|---|---|
| Writer unit test | Does the writer modify only the permitted state and preserve invariants? | `changeAddress` does not alter risk level. |
| Reader unit test | Does the reader handle published snapshots or states properly? | Checkout rejects an unevaluated address. |
| Mutation isolation test | Does mutating a returned object change the owner's state? | Mutating the caller's DTO does not mutate the aggregate. |
| Order-of-operations test | Do steps yield the right result in the prescribed sequence? | Changing address recalculates fees and eligibility. |
| Concurrency test | Do concurrent updates cause lost updates or break invariants? | Two requests reserve the last remaining item simultaneously. |
| Integration test | Do transactions, versioning, and persistence work properly? | An update with a stale version is rejected. |

Example test verifying a snapshot does not share references:

```typescript
const summary = customer.toSummary();
const originalCity = customer.city;

// Consumer mutates only the copy it received.
const consumerCopy = { ...summary };
consumerCopy.city = "Hue";

expect(customer.city).toBe(originalCity);
```

If a snapshot has nested objects, tests must also mutate nested fields to confirm no mutable reference leaks out. A shallow copy may not be enough.

Tests must also verify that derived values are updated or invalidated after a source mutation. For example, when the address changes, the old eligibility must be marked unverified until recalculated.

## 11. Common Mistakes

- **Searching only for direct field assignments:** missing setters, methods, collection mutations, ORM hooks, and callbacks.
- **Assuming objects passed as parameters are copies:** in many reference-based languages, caller and callee can access the same object.
- **Confusing shallow copy with deep copy:** child objects can still be shared through aliases.
- **Granting write access to multiple modules because they all need the data:** read access does not imply write access.
- **Updating one field while forgetting derived data:** changing an address without recalculating fees or eligibility.
- **Relying on undocumented call order:** another flow may invoke writers in a different order or read the object in an intermediate state.
- **Assuming `async/await` guarantees concurrency safety:** tasks can still interleave between reads and writes.
- **Using locks without defining scope:** can create deadlocks, reduce throughput, or fail to protect data outside the lock's scope.
- **Using snapshots while still returning nested references:** callers can still mutate the owner's state through child objects.
- **Moving all mutations into one giant class:** clear ownership does not mean cramming every responsibility into a single low-cohesion class.

## 12. Checklist for Analyzing Multi-Writer Objects

- [ ] Have the object's creation site and lifetime been identified?
- [ ] Which components hold the same reference or references to child objects?
- [ ] Does anything return a mutable object externally or store it in a cache or singleton?
- [ ] Have direct assignments, setters, collection mutations, hooks, and callbacks all been checked?
- [ ] Which fields have multiple writers, and which writer holds primary responsibility?
- [ ] Which direct and indirect readers depend on those fields?
- [ ] Is there derived data requiring recalculation or invalidation after a mutation?
- [ ] Are there assumptions about order, timing, or asynchronous operations?
- [ ] Is there a risk of race conditions, lost updates, or invalid intermediate states?
- [ ] Can write access be restricted through an owner/command with immutable snapshots provided to readers?
- [ ] Do unit, mutation isolation, order-of-operations, concurrency, and integration tests cover critical boundaries?

When multiple components mutate the same object, a change's impact does not stop where the assignment occurs. It can propagate through aliases, child objects, readers, derived data, and subsequent operations. Trace references, build a writer/reader map, establish ownership, and verify ordering assumptions. A sound boundary restricts where state can be changed and publishes the data that other components need to observe.

# Distinguishing Value Sharing from Structure and State Sharing

## Lesson Objectives

Components in a system need to exchange information to collaborate. However, how they share data determines their level of mutual coupling. Two modules that exchange an immutable value are usually less tightly coupled than two modules that mutate a shared object or depend on the same internal data structure.

In Loose Coupling design, it is important to clearly identify three things that can be shared:

- **Value:** information that is passed or copied, such as an order ID, a monetary amount, or an immutable value object.
- **Structure:** how information is organized and represented, such as field names, data types, object structures, table schemas, or event formats.
- **State:** data that can change over time and is observed or updated by multiple parties, such as a mutable object, cache, global variable, or shared record.

These three aspects can appear at the same time, yet they create different types of dependencies. After this lesson, you will be able to distinguish between them, identify the risks of sharing, and choose appropriate data boundaries.

## 1. Three Forms of Data Sharing

### 1.1. Value Sharing

Value sharing is exchanging a defined result or meaningful piece of data. For example:

```typescript
const orderId = "ORD-2048";
const total = 1250000;
const currency = "VND";

paymentService.authorize({ orderId, total, currency });
```

The receiver needs to understand the meaning of `orderId`, `total`, and `currency`. It does not need to know where the original object is stored, what child objects it contains, or who calculated the value. With primitive types or immutable value objects, passing values usually creates a relatively clear boundary.

Value sharing can still create dependencies on **meaning**. If `total` changes from pre-tax amount to post-tax amount without clarifying the name and contract, the receiver may miscalculate. Therefore, values need clear semantics, units, and validation rules.

### 1.2. Structure Sharing

Structure sharing occurs when multiple components depend on how data is organized. For example:

```typescript
type CustomerRecord = {
  id: string;
  fullName: string;
  address: {
    street: string;
    city: string;
    postalCode: string;
  };
};
```

If multiple modules import `CustomerRecord`, they all know the field names, nested structure, and data types. When `address` is split into `shippingAddress` and `billingAddress`, many consuming modules may have to change.

Structural dependencies commonly appear through:

- DTOs or JSON payloads shared across services;
- ORM entities or database schemas imported directly;
- Event schemas, message contracts, or interchange files;
- Internal objects returned externally instead of a dedicated published result type.

Structure sharing does not necessarily mean sharing mutable state. Two parties may receive two identical JSON copies, yet still depend on the same structure and field semantics.

### 1.3. State Sharing

State sharing occurs when multiple components can observe the same mutable data or update it together. For example:

```typescript
const currentOrder = {
  status: "PENDING",
  items: [{ sku: "A-10", quantity: 1 }],
};

checkoutService.process(currentOrder);
reportingService.inspect(currentOrder);
```

If two services receive the same reference, one side can modify `status` or `items` and the other side sees that change. The outcome of an operation depends on the timing and order in which the parties read/write.

Shared state can reside in:

- Mutable objects passed across multiple modules;
- Singletons or global variables;
- Shared caches;
- Database tables or records read and written by multiple services;
- Sessions, shared memory, or in-process data structures;
- An aggregate held by reference and mutated by multiple threads/flows.

State sharing raises questions about ownership, synchronization, operation ordering, consistency, and error handling. This is usually the hardest form of dependency to control without clear rules.

## 2. Comparing the Three Forms of Sharing

| Aspect | Value Sharing | Structure Sharing | State Sharing |
|---|---|---|---|
| What parties mutually know | Meaning of the value | How data is represented | Current data and its mutability |
| Examples | `OrderId`, `Money`, status code | DTO, JSON schema, ORM entity | Mutable object, cache, shared record |
| Main risks | Wrong semantics, units, or conventions | Changes to fields, types, nesting, or schema break consumers | Race conditions, unintended updates, order dependencies |
| Ways to reduce coupling | Meaningful, immutable value objects | Dedicated DTO/contract, mappers, versioning | Clear ownership, command/query, snapshots, intentional synchronization |
| Question to answer | What does the value mean? | Which parts of the structure does the consumer depend on? | Who is allowed to read/write and when? |

These three aspects are not mutually exclusive. A mutable object shared by reference can expose both structure and state. An immutable event can share structure without sharing live state. An immutable `Money` value shares both data and contract type, but does not allow the receiver to mutate the sender's state.

## 3. Value Sharing Is Safer When Values Have Clear Semantics

### 3.1. Avoid Passing Hard-to-Understand Values

A standalone number may not convey what it represents:

```typescript
payment.authorize(order.id, 1250000, 1);
```

Readers have to remember whether the second parameter is an amount or a quantity, and whether the third parameter is a currency code or a payment mode. A named contract clarifies this:

```typescript
type Money = Readonly<{
  amount: number;
  currency: "VND" | "USD";
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
}>;

payment.authorize({
  orderId: order.id,
  amount: { amount: 1250000, currency: "VND" },
});
```

The `Money` value indicates that the currency unit accompanies the amount. In a real financial system, precision, rounding rules, limits, and decimal representation also need to be specified; do not rely on the implicit rules of the `number` type if it does not meet requirements.

### 3.2. Prefer Immutable Value Objects

A value object represents a concept by its value, such as `Money`, `EmailAddress`, `DateRange`, or `OrderId`. If it is immutable, the receiver can hold a reference without being able to change the content that the sender relies on.

```typescript
class OrderId {
  constructor(readonly value: string) {
    if (!value.trim()) throw new Error("OrderId is required");
    Object.freeze(this);
  }
}

const id = new OrderId("ORD-2048");
auditService.recordOrder(id);
```

`Object.freeze` in this example only shallowly freezes the object. For nested objects, you must ensure child components are also immutable or appropriately copied. A better approach is usually to design value objects that only hold immutable values and provide no mutating operations.

It is not always necessary to create a dedicated class. A named data type that is validated and used under an immutability convention can also express a value object well.

## 4. Structure Sharing Creates Dependencies on Data Contracts

When two components share a schema, structural changes can propagate to every consumer. The risk lies not only in adding or removing fields, but also in changing field meaning, format, ordering, default values, or nullability rules.

### 4.1. Example of an Overly Deeply Shared Schema

Suppose an application shares a single ORM entity:

```typescript
// shared/customer-entity.ts
export class CustomerEntity {
  id!: string;
  fullName!: string;
  addressLine1!: string;
  city!: string;
  postalCode!: string;
  internalRiskScore!: number;
}
```

Controllers, reporting, email services, and the billing module all import this entity. When the customer module splits the address or changes ORMs, consumers may be pulled into changes even though they only need a few fields.

One design approach is to keep the entity in the module that owns persistence, and publish contracts tailored to needs:

```typescript
export type CustomerContact = Readonly<{
  customerId: string;
  displayName: string;
  email: string;
}>;

export type DeliveryRecipient = Readonly<{
  recipientName: string;
  street: string;
  city: string;
  postalCode: string;
}>;
```

The customer module converts the internal entity into published types:

```typescript
function toCustomerContact(entity: CustomerEntity): CustomerContact {
  return {
    customerId: entity.id,
    displayName: entity.fullName,
    email: entity.email,
  };
}
```

Consumers only depend on the data their use case needs. Changing the ORM or adding internal fields does not necessarily change external contracts.

### 4.2. Mappers and Anti-Corruption Layers

A mapper converts between an internal model and an interchange model. For external integrations, an anti-corruption layer also protects the domain model from the terminology, formats, and proprietary rules of partner systems.

For example, a payment provider returns `payer_full_name`, `txn_ref`, and `settled_flag`. The payment module can transform this into an internal result:

```typescript
type PaymentResult = Readonly<{
  paymentReference: string;
  payerName: string;
  settled: boolean;
}>;

function mapProviderResponse(raw: ProviderPaymentResponse): PaymentResult {
  return {
    paymentReference: raw.txn_ref,
    payerName: raw.payer_full_name,
    settled: raw.settled_flag === "Y",
  };
}
```

When the provider renames fields or changes how flags are represented, the mapper is where updates are made. Internal consumers continue using `PaymentResult` with stable meaning.

### 4.3. Versioning and Compatibility

If a contract is used by multiple consumers, changes need a compatibility policy:

- Adding an optional field can be compatible if old consumers ignore unknown fields and producers provide reasonable defaults.
- Removing a field, changing its type, or changing its meaning is usually a breaking contract change.
- Event schema changes must account for lagging consumers or replaying old events.
- For public APIs, versioning, transition periods, or parallel releases of old/new schemas may be needed.

Not every schema needs a version in the URL. What matters is knowing who consumes the contract, how incompatible changes are detected, and how consumers are migrated safely.

## 5. State Sharing Creates Temporal Dependencies

Unlike an immutable value, mutable state can change after being passed. When multiple parties hold the same reference, each party can affect what the other observes.

### 5.1. Aliasing: Multiple Names, One Object

```typescript
const order = { status: "PENDING" };
const forCheckout = order;
const forReporting = order;

forCheckout.status = "PAID";

console.log(forReporting.status); // "PAID"
```

`forCheckout` and `forReporting` are two variables pointing to the same object. This is aliasing. Readers may think each module has its own copy of the data when in reality they are sharing the same state.

If reporting only needs to know the state at the time of receipt, an immutable snapshot can be passed:

```typescript
type OrderSnapshot = Readonly<{
  orderId: string;
  status: "PENDING" | "PAID" | "CANCELLED";
}>;

const snapshot: OrderSnapshot = {
  orderId: order.id,
  status: order.status,
};

reportingService.inspect(snapshot);
```

The consumer receives the value at a point in time. Subsequent changes to the aggregate do not silently alter the snapshot.

### 5.2. Shared Mutable State and Race Conditions

When multiple concurrent operations read and then write the same state, the outcome can depend on interleaving order:

```typescript
// Simple illustration: two requests concurrently read and update quantity.
const inventory = { available: 1 };

async function reserveOne() {
  if (inventory.available > 0) {
    await simulateNetworkDelay();
    inventory.available -= 1;
    return true;
  }
  return false;
}
```

Both requests can read `available === 1` before either writes back. Both return success and inventory can become negative. The issue is that the check-and-update operation is not protected as an atomic unit.

The solution must fit where the state is stored:

- Within a single process, use synchronization mechanisms or thread-safe data structures when needed.
- In a database, use transactions, locks, constraints, or conditional updates/optimistic concurrency.
- Between services, use data ownership, idempotent commands, versions, or appropriate coordination mechanisms.

Simply adding locks does not solve every problem. You must consider lock scope, hold duration, deadlock potential, and how failures during processing are handled.

### 5.3. Sharing a Database Is Also Sharing State and Structure

Two services accessing the same table usually share all of the following:

- **State:** record values can be updated by the other service.
- **Structure:** column names, data types, relationships, and schema rules.
- **Semantics:** meaning of statuses, update timing, and business rules.

For example, `OrderService` writes to the `orders` table while `ReportingService` reads directly from that table. When `OrderService` changes the schema or status rules, reporting can be affected even without calling `OrderService`'s API.

One way to reduce coupling is to publish a read model or data API with a clear contract, or emit domain events so consumers maintain their own projections. These approaches carry synchronization and latency costs, so choose based on consistency requirements and data volume.

## 6. Distinguishing the Three Forms of Sharing in One Scenario

Suppose `CheckoutService` sends data to `PaymentService`:

```typescript
type PaymentRequest = {
  order: OrderEntity;
  customer: CustomerEntity;
  amount: number;
};
```

This contract creates multiple dependencies:

1. `amount` is a value, but does not express currency or pre-tax/post-tax meaning.
2. `OrderEntity` and `CustomerEntity` expose the persistence structure of the sales module.
3. If both entities are mutable objects passed by reference in-process, `PaymentService` can see or mutate the sales module's state.
4. If the payload is serialized over the network, references are no longer shared directly, but data structure and semantics are still shared.

A cleaner contract might be:

```typescript
type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  payer: Readonly<{
    displayName: string;
    email: string;
  }>;
}>;
```

The new contract shares the values needed for the use case. It does not grant access to internal entities and does not require the payment side to understand the order storage schema.

```mermaid
flowchart LR
    O[Order module] -->|maps values| P[PaymentRequest contract]
    P -->|consumed by| S[Payment service]
    O -.->|avoided dependency| E[(Internal ORM entities)]
```

The diagram shows the sales module converting internal data into an interchange contract. The payment service depends on `PaymentRequest`, while the ORM model remains owned by the sales module.

## 7. Choosing the Appropriate Sharing Approach

There is no need to eliminate all shared data. Choose the sharing approach based on collaboration needs and how frequently the data changes.

| Need | Usually Suitable Approach | What Needs to Be Defined |
|---|---|---|
| Receiver only needs an identifier or metric | Pass value or immutable value object | Semantics, units, valid value domain |
| Multiple parties need to read a description | Immutable DTO/snapshot | Which fields belong to the contract, version, and compatibility rules |
| Receiver needs to request a data change | Command via owner's API or port | Who has write permission, validation, errors, and idempotency |
| Multiple consumers need to react to changes | Immutable event or message contract | Ordering, versioning, retries, duplicates, and eventual consistency |
| Multiple modules need to query large datasets | Governed read model, query API, or data product | Data freshness, access permissions, and schema responsibility |
| Multiple flows update the same state | Transaction or appropriate concurrency mechanism | Atomicity, conflicts, and retry strategy |

### State Ownership

A helpful principle is to identify a single component primarily responsible for changing business state. Other components request changes through published commands or APIs instead of directly mutating internal objects or tables.

Ownership does not necessarily mean a separate process or physical database. It is a contract of responsibility: who is allowed to write, who protects invariants, who publishes changes, and who handles compatibility.

## 8. Ways to Reduce Coupling When Sharing Data

### 8.1. Pass Snapshots Instead of Mutable References

If a consumer only needs to observe data at a point in time, create a clearly structured, immutable copy. Avoid directly passing aggregates or objects that can be modified externally.

### 8.2. Use Commands to Change State

Instead of returning an object for the consumer to mutate:

```typescript
const order = await orders.get(orderId);
order.status = "CANCELLED";
await orders.save(order);
```

The consumer sends a meaningful request:

```typescript
await orders.cancel({ orderId, reason: "CUSTOMER_REQUEST" });
```

The module owning orders checks cancellation conditions, updates state, and produces the result. If needed, the API can return the new state or an immutable result.

### 8.3. Transform at the Boundary

Keep entities, persistence schemas, and provider types on the adapter side. Use mappers to convert to module contract types. As a result, ORM or provider changes have minimal impact on consumers.

### 8.4. Design Immutable Events

Events should describe something that happened, carrying an identifier, timestamp, and data needed by consumers. Do not send mutable references or large object graphs. Consumers need to understand that an event is a past occurrence; current state may have changed since the event was emitted.

### 8.5. Define a Consistency Policy

When data is replicated to read models or other consumers, define acceptable latency, duplicate event handling, ordering, retries, and replay capabilities. Sharing less direct state can increase synchronization needs; that is a trade-off that must be documented in the contract.

## 9. Testing Data Boundaries

Testing must verify the exact types of dependencies the contract allows.

| Test Type | Purpose | Example |
|---|---|---|
| Value unit test | Verify semantics and rules of value objects. | `Money` does not add two different currencies. |
| Structure contract test | Consumer and producer agree on the same schema, types, and field meanings. | `PaymentRequest` has `amount` with a required currency. |
| Serialization test | Data serializes to JSON/events and deserializes back matching the contract. | `OrderPaid` event is compatible with consumers. |
| State ownership test | Only the owning module's API can change business state according to rules. | Do not allow cancelling a delivered order. |
| Concurrency test | Concurrent updates do not break invariants. | Only one request reserves the last item in stock. |
| Integration test | Transactions, constraints, and adapters work properly with infrastructure. | Two competing transactions do not produce negative inventory. |

Tests should also catch consumers accidentally depending on internal fields. For example, a contract test can verify that the API only publishes `CustomerContact`, while persistence adapter tests verify the mapper handles `CustomerEntity` properly.

## 10. Misconceptions to Avoid

- **Assuming copying data eliminates dependencies:** a copy can still carry structure and semantics that consumers depend on.
- **Assuming same schema means same state:** two copies with the same structure do not necessarily share a reference or update simultaneously.
- **Assuming sending over a network removes state sharing:** references are not shared directly, but two parties can still depend on a remote state source or write to the same record.
- **Returning entire entities for convenience:** consumers may depend on internal fields, ORM behavior, and persistence lifecycle.
- **Using overly broad DTOs:** a DTO containing every entity field merely renames the class while keeping structural coupling.
- **Shallow freezing and treating an object as immutable:** child objects can still be mutable if unprotected.
- **Using events as copies of current state:** an event describes what happened at a point in time; do not assume it always reflects the latest state.
- **Splitting databases without considering consistency:** read models or data replicas need synchronization, retry, and divergence-handling mechanisms.
- **Forbidding all sharing:** components need to exchange values and contracts. The goal is to clarify what is shared and restrict mutation rights.

## 11. Checklist for Evaluating a Data Boundary

- [ ] Is the shared data a value, structure, state, or a combination of all three?
- [ ] Do values have clear names, units, and meanings?
- [ ] Is the structure a managed and appropriately versioned public contract?
- [ ] Are consumers importing the producer's internal entities or schemas?
- [ ] Which party owns the state and has permission to update it?
- [ ] Are any mutable references being shared unintentionally?
- [ ] Can snapshots, value objects, DTOs, or immutable events be used for read needs?
- [ ] Do state changes go through commands/APIs that protect invariants?
- [ ] Are concurrency, transaction, retry, and idempotency mechanisms defined when needed?
- [ ] Do contract tests and integration tests cover critical boundaries?

Distinguishing value, structure, and state sharing helps teams accurately identify existing dependencies. Publish values with clear semantics, limit shared structure to necessary contracts, and assign state mutation rights to the owning component. When these boundaries are clear, implementation changes create fewer cascading effects and testing individual components becomes easier to control.

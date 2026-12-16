# Distinguishing Syntactic Contracts from Behavioral Contracts

An interface can compile successfully while two components still fail to collaborate properly. For example, a stock reservation method may accept the expected parameters and return the right result type, yet allow two orders to reserve the same last unit in stock. Syntactically, the provider satisfies the interface; behaviorally, it violates what the consumer needs.

In loosely coupled design, a collaboration contract needs to describe both the **form of communication** and the **guarantees regarding outcomes, state, and processing behavior**. A syntactic contract specifies what structure a party can use to invoke operations or exchange data. A behavioral contract specifies what the provider must do when used properly, under what conditions, and which outcomes the consumer can rely on.

Distinguishing these two layers of contracts helps avoid a common misconception: structurally complete method signatures, schemas, or API documentation are not enough to guarantee stable behavior. To reduce ripple effects when implementations change, both layers of guarantees must be clearly defined and tested at the boundary.

## 1. What Is a Syntactic Contract?

A **syntactic contract** describes the form that components must follow in order to communicate with one another. It defines operation names, data types, parameters, return values, message structures, endpoints, or exchange formats.

In a statically typed language, an interface is a familiar example:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}
~~~

This contract states that the consumer can invoke two operations:

- Call **save** with an `Order` object and receive a `Promise` with no result value.
- Call **findById** with an identifier and receive an `Order` or `null`.

The compiler can verify whether an implementing class declares the right method names, parameter types, and return types. It also helps the consumer catch many errors, such as passing the wrong data type or calling a nonexistent method.

A syntactic contract typically includes:

| Element | What Is Specified | Example |
|---|---|---|
| Names and operations | Callable capabilities | save, findById |
| Parameters | Count, order, names, and types | id: string |
| Results | Return type and data structure | Promise<Order \| null> |
| Schema | Fields, types, required or optional | orderId, amount, currency |
| Protocol | How data is sent and received | HTTP method, endpoint, content type |
| Format | How data is represented | JSON, Avro, Protobuf |
| Version | Version of the interface or schema | /v1/orders |

In an HTTP API, an OpenAPI specification or JSON Schema can describe many parts of the syntactic contract. They show which endpoints exist, what fields a request has, what structure a response has, and which data types are accepted.

However, syntax only describes form. It does not by itself guarantee that the provider executes the business logic correctly or that the consumer interprets the results in the same way.

## 2. What Is a Behavioral Contract?

A **behavioral contract** describes the guarantees about how a component behaves when the consumer uses it under the specified conditions. It clarifies the meaning of operations, before-and-after states, success conditions, possible errors, and the properties the consumer is allowed to rely on.

A behavioral contract may include:

- **Preconditions:** input or state conditions that must hold before an operation is called.
- **Postconditions:** what must hold after the operation completes.
- **Invariants:** conditions that must always be maintained for valid state.
- **Result semantics:** what accepted, rejected, not found, or processing means.
- **Side effects:** what data is created or modified, and what events or outbound messages are emitted.
- **Ordering and timing:** whether the operation completes synchronously or asynchronously, and when the result takes effect.
- **Errors and recoverability:** which errors can occur, whether they are retryable, and how the consumer should handle them.
- **Idempotency and concurrency:** whether repeating a call creates duplicate side effects, and how competing requests are handled.

For example, the syntactic contract for a stock reservation operation might be:

~~~ts
type ReserveRequest = {
  orderId: string;
  productId: string;
  quantity: number;
};

type ReserveResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "insufficient-stock" };

interface Inventory {
  reserve(request: ReserveRequest): Promise<ReserveResult>;
}
~~~

The behavioral contract needs to clarify further:

1. **quantity** must be a positive integer.
2. The provider only accepts a reservation when the available quantity is sufficient at the time of decision.
3. If **accepted: true** is returned, the provider has persisted a reservation with an identifier and that quantity is held according to the published policy.
4. If **accepted: false** is returned, no new reservation is created.
5. The total reserved and allocated quantity must not exceed the allocatable quantity.
6. Two concurrent requests must not both succeed in reserving more than the actual available stock.
7. The consumer can release or confirm the reservation using the operations published by the contract.

These conditions are not fully expressed in the TypeScript signature. They must be written into the contract documentation, reflected through the data model, and tested.

## 3. Same Syntax but Different Behavior

Suppose there are two implementations that both satisfy the `Inventory` interface:

~~~ts
class InventoryA implements Inventory {
  async reserve(request: ReserveRequest): Promise<ReserveResult> {
    // Check quantity and reserve stock in a single atomic operation.
    return { accepted: true, reservationId: "r-101" };
  }
}

class InventoryB implements Inventory {
  async reserve(request: ReserveRequest): Promise<ReserveResult> {
    // Read quantity first, then update it in a separate operation.
    return { accepted: true, reservationId: "r-102" };
  }
}
~~~

Both can compile because they declare the method with the same types. However, if `InventoryB` performs the check and update separately without a lock, transaction, or suitable synchronization mechanism, two concurrent requests could both read one remaining unit in stock and both return success.

Thus:

- The syntactic contract is satisfied.
- The behavioral contract is violated.
- The consumer may receive two success results while the system does not have enough stock to fulfill both.

Another example is a `save` method that returns `Promise<void>`. One implementation resolves the `Promise` after the data has been durably persisted; another resolves as soon as the data is placed in an in-memory buffer. The signatures are identical, but the meaning of "saved" differs. If the consumer requires data to survive a process restart, the two implementations are not behaviorally equivalent.

The behavioral contract needs to state clearly at what point the `Promise` resolves, whether the data has been confirmed durable or only accepted, and whether errors can surface after the result is returned.

## 4. Same Desired Behavior but Different Syntax

Two APIs can provide the same business capability while using different communication forms.

~~~ts
interface EmailSender {
  send(to: string, subject: string, body: string): Promise<void>;
}
~~~

Another API might use an object:

~~~ts
type EmailMessage = {
  recipient: string;
  subject: string;
  content: string;
};

interface EmailDelivery {
  deliver(message: EmailMessage): Promise<DeliveryReceipt>;
}
~~~

The two interfaces differ in method names, parameter structures, and result types. They are not directly syntactically compatible. However, if both guarantee delivery of the message to the recipient under the same agreed policy, they can express an equivalent behavioral capability.

An adapter can translate between the two forms:

~~~ts
class EmailSenderAdapter implements EmailSender {
  constructor(private readonly delivery: EmailDelivery) {}

  async send(
    to: string,
    subject: string,
    body: string
  ): Promise<void> {
    await this.delivery.deliver({
      recipient: to,
      subject,
      content: body
    });
  }
}
~~~

The adapter keeps the contract used by the consumer stable while adapting to a provider with different syntax. However, the adapter is only correct if it preserves semantics: for instance, if `deliver` returns a rejected status instead of throwing an error, the adapter needs to map that result according to the guarantees of `EmailSender`.

This example shows that syntax and behavior are related but not identical. A syntactic change may require an adapter or consumer update even when the business meaning is unchanged. A behavioral change can break consumers without changing a single line of code.

## 5. Layers of Guarantees in an API Contract

For an HTTP API, the syntactic contract is typically expressed through the method, path, headers, request schema, and response schema. The behavioral contract adds the business meaning and how the API behaves in specific situations.

For example:

~~~http
POST /v1/inventory/reservations
Content-Type: application/json

{
  "orderId": "O-123",
  "productId": "P-456",
  "quantity": 2
}
~~~

Success response:

~~~http
201 Created
Content-Type: application/json

{
  "reservationId": "R-789",
  "status": "accepted"
}
~~~

Rejection response:

~~~http
409 Conflict
Content-Type: application/json

{
  "code": "INSUFFICIENT_STOCK",
  "message": "Not enough available quantity"
}
~~~

The syntactic part specifies the endpoint, HTTP method, request fields, response fields, and status codes used. The behavioral contract needs to clarify:

- When is a request valid?
- When does the provider return 201 and is the reservation genuinely in effect?
- Does 409 guarantee that no reservation was created?
- If the client times out after the server has processed the request successfully, will resending the request create a second reservation?
- When does the reservation expire?
- In which states can the consumer cancel or confirm the reservation?
- Can the state be read immediately after creation, or is synchronization delay expected?

If the API supports an idempotency key, the contract must specify the key's scope and retention period, how duplicate requests are handled, and whether reusing the same key with a different payload is rejected. Merely adding an **Idempotency-Key** header is not enough for the consumer to know the actual guarantee.

## 6. Behavioral Guarantees That Are Commonly Overlooked

### Meaning of Success

A method returning success can be interpreted in multiple ways. "Accepted," "processed," "durably saved," and "business-completed" are different states.

If the provider only enqueues a message, the consumer should not assume the task has finished. The contract should explicitly state what status is returned and which event or mechanism notifies the final outcome.

### Error Semantics

A generic exception or HTTP 500 does not tell the consumer whether to retry or ask the user to fix the input. The contract should distinguish input errors, business errors, transient errors, and unknown outcomes.

For example, an "insufficient stock" error should generally not be retried indefinitely right away. A timeout when calling the provider can leave the outcome unknown: the request may have been processed while the response was lost. The consumer needs a way to query the status or safely resend according to an idempotency policy.

### Ordering and Timing

An asynchronous API may return before the work completes. The contract needs to specify which tracking ID the consumer receives, how to query status, and any guarantees on processing order.

With events, the publisher might guarantee that the event is written to an outbox within the same business transaction, while delivery to subscribers occurs later. The consumer needs to know whether events can arrive late, duplicated, or out of order.

### Consistency and Read-After-Write Visibility

A write operation may complete before all reads reflect the new data. If the consumer relies on read-after-write consistency, that is part of the behavioral contract.

Consumers should not accidentally rely on an incidental property of a specific implementation, such as the current database having low replication lag. Publish the level of consistency that the provider genuinely guarantees.

### Concurrency and Atomicity

A stock reservation or funds transfer operation often needs to guarantee that two competing requests cannot both pass a check. The contract may require the operation to take effect atomically for a specific business key or resource.

A method signature cannot fully express this. The scope of synchronization, the outcome on conflict, and how consumers should handle contention need to be described.

## 7. Behavioral Contracts and the Liskov Substitution Principle

The Liskov Substitution Principle (LSP) states that an implementation or subtype must be substitutable for its base type without breaking the correctness expected by consumers.

A practical way to understand LSP is: a substitute implementation must uphold the behavioral guarantees of the abstraction.

For example, a `Repository` interface specifies that `save` completes once data has been durably persisted. An implementation that only writes to temporary memory and returns success cannot replace the real implementation if consumers rely on that durability guarantee.

A substitute implementation must not:

- Require stricter preconditions than the contract allows.
- Weaken postconditions that consumers rely on.
- Violate published invariants.
- Change the meaning of results or errors in an incompatible way.
- Produce side effects or execution ordering that contradicts the contract.

For instance, if the contract allows calling `release` multiple times and guarantees that repeated calls are harmless, an implementation cannot arbitrarily throw an error when a reservation has already been released if the consumer is permitted to retry.

LSP does not require every implementation to have the same internal mechanism. They can use different databases, files, memory, or external APIs. What must be preserved is the observable behavior defined by the contract.

## 8. Documenting Behavioral Contracts Explicitly

Not every project needs a lengthy document for every method. However, for important boundaries—especially public APIs, cross-service events, or operations with side effects—the guarantees that consumers rely on should be documented clearly.

A documentation template:

| Item | Question | Example for the reserve Operation |
|---|---|---|
| Syntax | What data is used in the call? | orderId, productId, quantity |
| Preconditions | What must be true before calling? | quantity is a positive integer |
| Success postconditions | What is true if it succeeds? | reservation is created and stock quantity is held |
| Rejection postconditions | What is true if not accepted? | no reservation is created |
| Invariants | What must always be maintained? | never reserve more than available quantity |
| Errors | Which failure cases can occur? | invalid input, conflict, timeout |
| Idempotency | Is resending the same request safe? | same idempotency key returns the same outcome |
| Timing | When does the result take effect? | once the operation is confirmed |
| Observability | How does the consumer track state? | reservationId and status query API |

Part of the contract can be written directly in the interface or API documentation:

~~~ts
interface Inventory {
  /**
   * Creates a reservation for the requested quantity.
   *
   * Preconditions:
   * - quantity is a positive integer.
   *
   * Behavior:
   * - A successful result represents a persisted reservation.
   * - Concurrent requests must not reserve more than available stock.
   * - A rejected result does not create a reservation.
   * - Repeating a request with the same idempotency key returns
   *   the original outcome within the documented retention period.
   */
  reserve(
    request: ReserveRequest,
    idempotencyKey: string
  ): Promise<ReserveResult>;
}
~~~

Documentation must match actual behavior and be testable. A comment describing guarantees that the implementation does not uphold creates a misleading contract. Contracts should be treated as part of design and release, with clear ownership and an update process.

## 9. Testing Syntactic and Behavioral Contracts

The two layers of contracts require different kinds of testing, even though some tools can support both.

### Syntactic Testing

The goal is to detect structural mismatches and communication failures:

- Type checking confirms that implementations satisfy the interface.
- Schema validation confirms that requests and responses match the expected structure.
- API specification validation confirms endpoints, methods, and data types.
- Serialization tests confirm that data is encoded and decoded properly.
- Compatibility checks confirm whether schema changes break existing consumers.

These tests are useful for catching errors before business logic runs, but they do not prove that the provider fulfills its behavioral guarantees.

### Behavioral Testing

The goal is to verify that results and state conform to the contract:

- Valid inputs produce the promised postconditions.
- Invalid inputs are rejected according to the rules.
- Errors and timeouts are represented accurately.
- Side effects occur only in the documented cases.
- Invariants hold when multiple requests run concurrently.
- Repeated operations adhere to the idempotency policy.
- Different implementations exhibit equivalent observable behavior.

Example behavioral test for `Inventory`:

~~~ts
it("does not reserve more than available stock", async () => {
  const inventory = createInventory({ productId: "P-1", available: 1 });

  const results = await Promise.all([
    inventory.reserve({ orderId: "O-1", productId: "P-1", quantity: 1 }),
    inventory.reserve({ orderId: "O-2", productId: "P-1", quantity: 1 })
  ]);

  expect(results.filter(result => result.accepted)).toHaveLength(1);
});
~~~

This test verifies a behavioral guarantee under contention. It does not merely check that the function can be called and returns the right type.

### Contract Tests Between Consumer and Provider

Consumer-driven contract tests capture the parts of the contract that a consumer actually uses. The provider runs tests or verifications to prove that it still satisfies those expectations.

A good contract test suite should check both structure and important semantics. For example, checking that a response has a `reservationId` field of the right type is a syntactic check; checking that the `reservationId` represents a persisted reservation as promised is a behavioral check.

Do not turn contract tests into a mirror of the implementation. Test observable behavior and public guarantees so the provider can change its internal structure without forcing consumers to rewrite tests.

## 10. Changing Contracts Without Causing Ripple Effects

When a contract changes, first determine whether the change belongs to the syntactic layer or the behavioral layer.

| Change Type | Example | Risk to Consumers |
|---|---|---|
| Breaking syntactic change | Renaming a method, removing a required field, changing a type | Consumers may fail to compile or fail to parse |
| Additive compatible syntactic change | Adding an optional field with a default | Existing consumers can keep working if the schema allows it |
| Breaking behavioral change | Changing the meaning of success, changing retry policy, reducing durability | Consumers still run but process business logic incorrectly |
| Additive compatible behavioral change | Adding a new result or status that consumers can safely ignore | Consumers need verification on how they handle new values |
| Internal implementation change | Changing database or algorithm while keeping guarantees intact | Consumers do not need to know if the contract is upheld |

A syntactic change can be bridged using an adapter or a new API version. A behavioral change requires assessing which guarantees consumers rely on, even when signatures and schemas remain unchanged.

Handling process:

1. Identify the contract and the provider that owns it.
2. List direct consumers and external integrations that might not be immediately visible.
3. Explicitly note which syntactic parts and which behavioral parts are changing.
4. Check compatibility against how each consumer uses the contract.
5. If needed, support versions in parallel or bridge via an adapter.
6. Run syntactic, behavioral, and contract tests.
7. Remove old guarantees or versions only after confirming consumers have migrated.

For example, changing the `quantity` field type from a number to a string can break syntax. However, keeping the numeric type while changing its meaning from "requested quantity" to "confirmed quantity" breaks behavior. Both must be managed as contract changes.

## 11. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Assuming successful compilation means the contract is correct | Misses semantic mismatches and invariant violations | Test behavior and document postconditions |
| Documenting only parameter names and types | Consumers do not know the meaning of success, errors, or timing | Explicitly state semantics, side effects, and conditions |
| Relying on incidental implementation behavior | Changing technology breaks consumers | Publish guaranteed behavior; do not rely on accidental details |
| Overly detailed mocks | Tests become locked to internal structure | Test observable outcomes and contracts |
| Adding fields or states without checking consumers | Consumers may fail to handle new values | Assess compatibility and test consumers |
| Treating timeouts as guaranteed failures | May retry an already-succeeded operation and cause duplicate side effects | Define idempotency and status query mechanisms |
| Using comments instead of tests | Guarantees can drift from real behavior | Automate tests for critical contracts |

## 12. Practical Workflow

When designing or reviewing a collaboration contract, follow these steps:

1. **Describe the capability:** what does the consumer need the provider to do?
2. **Define the syntax:** which operations, schemas, data types, endpoints, and versions are published?
3. **Define the behavior:** what are the preconditions, postconditions, invariants, errors, side effects, and timing when effects take hold?
4. **Identify consumers:** which components depend on which structures or semantics?
5. **Assess substitutability:** can a different implementation satisfy the same guarantees?
6. **Choose appropriate tests:** type checking and schema validation for syntax; unit, integration, and contract tests for behavior.
7. **Manage changes:** evaluate syntactic and behavioral changes separately, and plan compatibility for consumers.

## Conclusion

A syntactic contract defines how components communicate: operation names, data types, schemas, endpoints, and formats. A behavioral contract defines the meaning of collaboration: conditions, outcomes, invariants, errors, side effects, ordering, and timing. Two implementations can share the same syntax while differing in behavior; two APIs can differ in syntax while providing equivalent behavioral capability through an adapter. To preserve loose coupling, both layers of guarantees must be described and tested so that consumers depend on published behavior rather than assumptions about implementation details.

# Message-Based Coupling and Interaction Contracts

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Coupling Types** chapter. The module focuses on how to design loosely coupled components to limit ripple effects when implementations change while maintaining clear collaboration contracts. This lesson examines how components exchange information through messages, how to describe interaction contracts, and how to test so that parties can evolve independently.

## 1. What Is Message-Based Coupling?

When two components directly call each other's methods, the caller typically needs to know the class or interface name, data types, method signatures, object construction, and sometimes the lifecycle of the called object. That knowledge creates source-code-level coupling and can bring deployment coupling along with it: when one side changes its API, the other must update, recompile, or redeploy.

Message-based coupling organizes collaboration by having one side send a message according to an agreed contract, while the other side receives and processes that message. A message is typically serializable data such as JSON, Avro, or Protobuf. It describes a request, a query, or an event using data and semantics understood by all parties.

For example, after an order is confirmed, the sales service emits a `sales.order-placed` message. The inventory service receives the message to reserve stock; the notification service receives the same event to send confirmation to the customer. The sales service does not need to call internal classes of the inventory or notification service directly, and does not need to know which language or framework those two services are written in.

```mermaid
flowchart LR
    A[Order Service] -->|OrderPlaced message| B[(Message Broker)]
    B -->|OrderPlaced message| C[Inventory Service]
    B -->|OrderPlaced message| D[Notification Service]
    C --> E[(Inventory Store)]
    D --> F[Email Provider]
```

Messages establish a collaboration boundary based on data and meaning. Parties still depend on the message contract, but do not need to depend directly on each other's classes, objects, or internal implementations.

## 2. Messages Reduce Some Dependencies, Yet Still Create a Contract

A message broker or event bus can decouple sender from receiver in network address and execution timing. The sender publishes messages to a topic or queue; infrastructure routes messages to one or more consumers. The sender typically does not need to know which exact instance will process them.

Still, a broker does not automatically make a system loosely coupled. Parties must still agree on:

- The name and purpose of the message.
- Data structure, types, units of measure, required fields, and optional fields.
- Business meaning of each field and when the event occurs.
- How to handle duplicate, malformed, or unprocessable messages.
- Processing order, deadlines, completion timing, and retry behavior.
- Security rules, access permissions, and data permitted for transmission.

If producer and consumer share a dependency on an internal domain class or an arbitrarily changing schema, dependency has merely shifted from method calls to message structure. Loose coupling emerges when contracts are designed to be stable, have clear owners, and follow explicit evolution rules.

Three forms of dependency can be distinguished:

| Dependency Form | What the Sender Needs to Know | Risk on Change |
| --- | --- | --- |
| Direct call | API, object types, address, or lifecycle of the receiver | Caller may have to recompile and redeploy alongside the callee |
| Sending messages by contract | Message schema and semantics | Schema-incompatible changes can break consumers even without direct calls |
| Sending messages with a stable contract | Published fields and behaviors; processing details sit on the consumer side | Many implementation changes are isolated behind the message boundary |

The goal is to reduce knowledge of implementation details and limit the scope of change, not to eliminate all agreements between components.

## 3. Distinguishing Command, Event, and Query

Message names and semantics must accurately express intent. Three common types are command, event, and query.

| Type | Meaning | Example | Relationship to Receiver |
| --- | --- | --- | --- |
| Command | Requests an action to be performed | `ReserveInventory` | Typically directed at a single handler or a clearly responsible processing group |
| Event | Announces something that has happened | `OrderPlaced` | May have multiple independent interested consumers |
| Query | Requests information to read | `GetOrderStatus` | Needs a responder; typically paired with request-response |

A command expresses a wish or request, so it can be rejected if business conditions are not met. An event expresses a fact that has already happened; consumers decide how to react to that fact. Avoid naming events as imperatives, since `OrderPlaced` means the order has been placed, whereas `PlaceOrder` is a request to place an order.

Queries over a message broker can be useful when routing or protocol decoupling is needed, yet they still require a reply mechanism, timeouts, and request correlation. If a caller needs an immediate answer to continue a transaction, a synchronous API may be more appropriate. Do not choose messaging simply because the technology is already available.

## 4. Synchronous and Asynchronous Communication

Messages can be used in both synchronous and asynchronous interactions. The main difference lies in when the sender waits for a result and how strongly it depends on the receiver's availability.

### 4.1. Synchronous Request-Response

In request-response, the caller sends a request and waits for a response within the same processing flow. Communication can go over HTTP, RPC, or a request/reply channel. The contract must define request, response, errors, and timeouts.

The advantage is an easy-to-follow business flow when a result is needed immediately. In return, the caller still depends on the receiver's responsiveness and is often affected by latency, timeouts, or outages of the remote service. Using a message as the payload does not erase this temporal dependency.

### 4.2. Asynchronous Messaging

In asynchronous communication, the sender publishes a message and continues its work once infrastructure has accepted the message as promised. Consumers can process later, even when the producer is no longer running. The sender does not wait for each consumer's business outcome.

This model reduces temporal coupling and allows consumers to scale or deploy independently. It also introduces concerns that require explicit design: processing delay, eventual consistency, duplicate messages, ordering, retries, and tracing processing flows across multiple services.

| Criterion | Request-Response | Asynchronous Messaging |
| --- | --- | --- |
| Result | Response arrives within the current request | Result may arrive later or via another message |
| Temporal dependency | Receiver generally must be available at call time | Producer can continue when consumer is temporarily unavailable |
| Latency | Caller absorbs response time | Processing can be delayed by queues and consumer schedules |
| Consistency | Usually easier to express immediate outcomes in-flow | May require accepting eventual consistency |
| Error handling | Timeouts, HTTP/RPC errors, and controlled retries | Retries, dead-lettering, deduplication, and message observability |

Choose the communication style based on business needs. If a user must know immediately whether a payment was declined or accepted, a synchronous response may be necessary. If other systems need to know an order was created to update reports or send notifications, asynchronous events are usually more suitable.

## 5. Designing a Clear Message Contract

A message contract is an agreement on structure and semantics published by the producer and used by consumers. A good contract lets parties share the same understanding without reading each other's internal source code.

### 5.1. Separate Integration Contracts from Internal Models

Avoid serializing domain entities, ORM objects, or SDK data types directly as public messages. Those models often contain details private to one service and can change during refactoring. Instead, the producer maps needed data to an integration DTO or schema designed for consumers.

For example, the sales service may use an `Order` aggregate with many methods, relationships, and internal states. Consumers only need to know the order ID, customer, and confirmed total. The contract publishes that portion of data, not the entire `Order` object graph.

```ts
export type OrderPlacedV1 = {
  orderId: string;
  customerId: string;
  total: {
    amount: number;
    currency: string;
  };
};

export type MessageEnvelope<T> = {
  messageId: string;
  messageType: string;
  schemaVersion: number;
  occurredAt: string;
  correlationId?: string;
  causationId?: string;
  payload: T;
};
```

`OrderPlacedV1` is the integration data. `MessageEnvelope` holds common metadata for identifying, routing, and tracing messages. `occurredAt` should use an agreed timestamp format, such as ISO 8601 UTC. Monetary amounts must carry a currency unit; sending a number without a unit creates differing interpretations among consumers.

Example of a serialized message:

```json
{
  "messageId": "msg-8f31",
  "messageType": "sales.order-placed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T02:00:00Z",
  "correlationId": "checkout-71a2",
  "payload": {
    "orderId": "ord-1042",
    "customerId": "cus-208",
    "total": {
      "amount": 125000,
      "currency": "VND"
    }
  }
}
```

Identifier values in the example merely illustrate structure. Real systems must specify the uniqueness scope of `messageId`, ID format, and data retention policies.

### 5.2. Specify Semantics, Not Just Data Types

A schema shows that `amount` is a number, yet does not say whether it is pre-tax or post-tax, whether it can be negative, what rounding rule applies, or which currency it belongs to. Contracts must state semantics explicitly, for example:

- `total.amount` is the payable total after discounts and taxes.
- `total.currency` is an ISO 4217 currency code.
- `occurredAt` is the business occurrence timestamp in UTC, not when the consumer receives the message.
- `orderId` identifies the order within the sales system.
- The event is emitted only after the order-creation transaction is confirmed.

Define required fields, optional fields, nullable fields, defaults, units, value ranges, and sensitive-data rules. `null` and an omitted field often carry different meanings; contracts must state how to interpret them.

### 5.3. Specify Interaction Behavior

A complete contract also needs to describe:

- Which consumers are permitted to subscribe to or receive the message.
- Whether a message is delivered once or may be redelivered.
- When the consumer must acknowledge processing.
- Whether ordering is guaranteed across the whole topic, per partition, or by a business key.
- How many times retries occur, with what intervals, and which errors are retryable.
- Where expired or unprocessable messages are routed.
- Whether the producer guarantees emission timing and the consumer guarantees processing timing.
- How traces, correlation IDs, access permissions, and personal data are propagated.

A contract containing only a JSON schema without behavioral rules can still cause producers and consumers to interpret the same message differently.

## 6. Producers and Consumers Depend on Abstractions

To keep boundaries clear, producers should depend on a message-publishing abstraction instead of calling a broker SDK directly. This structure applies Dependency Inversion: business policy knows its publishing need via a contract, while infrastructure adapters know how to connect to Kafka, RabbitMQ, a cloud service, or another system.

```ts
interface MessagePublisher {
  publish<T>(topic: string, message: MessageEnvelope<T>): Promise<void>;
}

class OrderApplicationService {
  constructor(private readonly publisher: MessagePublisher) {}

  async publishOrderPlaced(order: Order): Promise<void> {
    const event: MessageEnvelope<OrderPlacedV1> = {
      messageId: createMessageId(),
      messageType: "sales.order-placed",
      schemaVersion: 1,
      occurredAt: order.placedAt.toISOString(),
      payload: {
        orderId: order.id,
        customerId: order.customerId,
        total: {
          amount: order.totalAmount,
          currency: order.currency,
        },
      },
    };

    await this.publisher.publish("sales.order-events", event);
  }
}
```

`OrderApplicationService` constructs the message according to the application contract and calls `MessagePublisher`. A concrete adapter handles serialization, schema validation, sending to the broker, and translating SDK errors into application-appropriate representations. The composition root supplies the implementation via dependency injection.

Consumers should also separate business handlers from message-receiving details. An adapter reads from the broker, decodes and validates the schema, then invokes the handler with validated data types. The handler executes business rules; it does not need to know offsets, channels, or concrete broker libraries.

This separation makes it possible to swap brokers or transport libraries with minimal impact on business policy. However, abstractions should not hide operational characteristics the application needs to control, such as acks, retries, partition keys, or transaction boundaries. Those behaviors must be explicitly surfaced at the adapter layer and operational contract.

## 7. Handling Duplicates, Ordering, and Errors

In distributed systems, a producer may resend a message when it fails to receive an acknowledgment even though the consumer processed it successfully. A consumer can receive the same message multiple times. Therefore, design must treat duplicates as a possible scenario unless infrastructure and contracts prove stronger guarantees.

### 7.1. Idempotency and Duplicate Prevention

An idempotent operation can be executed multiple times with the same input while the observable outcome remains equivalent to executing it once. Consumers typically use `messageId` or a business key to detect already-processed messages.

For example, upon receiving `OrderPlaced`, a consumer stores `messageId` in an inbox table alongside its business update within a single transaction. If that message arrives again, the consumer recognizes the existing ID and skips duplicate side effects. Marking as processed and updating business data should be coordinated atomically; marking first and crashing before updating business data can skip the message even though work was never completed. Some platforms offer exactly-once modes within a specific broker or transaction scope, yet that does not automatically guarantee side effects in another database or external API happen only once.

Idempotency does not mean every message with identical content is a duplicate. Two different orders may have nearly identical payloads. Deduplication keys must reflect the identity of the operation or message as defined by the contract.

### 7.2. Message Ordering

Do not assume messages arrive in the business order they were emitted. Some brokers guarantee order only within a partition or key group. If update order matters for an order, the producer can use `orderId` as the partition key, and the consumer can check the aggregate's version or sequence number.

The contract must state whether consumers can receive older messages after newer ones and how to handle them. For example, `OrderShipped` arriving after `OrderCancelled` may indicate an ordering error or a business situation needing reconciliation. Do not silently overwrite newer state with an older event.

### 7.3. Retries and Dead-Lettering

Transient errors such as lost database connections can be retried with backoff. Errors that retries cannot resolve, such as malformed schemas or invalid order IDs, must be classified and handled under a separate policy. If a message fails repeatedly, it can be routed to a dead-letter queue for investigation, data repair, or controlled replay.

Retries must be bounded to avoid infinite loops or overloading a struggling system. Before replaying a dead-letter message, determine whether prior side effects already occurred and whether the consumer is idempotent.

### 7.4. Transactions Between Persistence and Publishing

A common mistake is updating an order in the database and then publishing an event in two independent operations. If the process stops between the two operations, order data may be committed while the event is never sent, or the event may be sent while the business transaction rolls back.

The Outbox pattern closes this gap by writing both the business change and the outbound message record inside the same database transaction. A separate process reads the outbox, sends the message to the broker, and marks it published. Consumers still need idempotency because the relay process may send duplicates if a failure happens after the broker accepts the message but before the outbox is marked complete.

## 8. Evolving Schemas Without Ripple Effects

Producers and consumers may be deployed at different times. Schema changes must therefore account for concurrently running versions.

Several principles help preserve compatibility:

- Adding optional fields with defaults or clear handling rules is usually more compatible than adding required fields.
- Consumers should ignore unrecognized fields when format and libraries allow, rather than rejecting any message with new fields.
- Do not rename or remove fields still used by consumers without a migration plan.
- Do not change a field's meaning, measurement unit, or value range while keeping the same name and version.
- Do not reuse an old enum value with a new meaning.
- When making breaking changes, publish a new version or new contract and provide a parallel support window.

For example, version 1 has a `customerId` field. If a later version needs `customerEmail`, you can add it as an optional field during an expansion phase, update consumers to accept messages with or without email, and only then update the producer. Changing `total.amount` from VND to thousands of VND while keeping the same schema can cause consumers to miscalculate severely; changing units is a semantic change and requires an explicit contract/version.

A common evolution workflow is **expand – migrate – contract**:

1. Expand the schema to support both old and new forms.
2. Deploy consumers capable of reading both forms.
3. Switch producers to emit the new form and monitor consumers.
4. Once no consumer depends on the old form, remove the old field or version according to published policy.

A schema registry or automated compatibility checker can assist schema management, but does not replace agreeing on semantics and behavior. Tools can only check rules that are formally declared.

## 9. Testing Interaction Contracts

Boundary tests verify that producers and consumers understand the contract properly without depending on the entire running system.

### 9.1. Producer Tests

Producer tests verify that generated messages conform to the schema and semantics. For example, when an order is confirmed, the producer emits `sales.order-placed` with the right `orderId`, `customerId`, total amount, currency, and occurrence timestamp. Tests should verify both required fields and meaningful business rules, not merely that JSON parses.

### 9.2. Consumer Tests

Consumers should be tested with valid messages, messages missing required fields, omitted optional fields, older versions, invalid data, and duplicate messages. Tests verify that the handler produces the right side effects, rejects or quarantines bad data, and does not execute business logic twice on duplicates.

### 9.3. Consumer-Driven Contract Tests

In consumer-driven contract testing, consumers describe the parts of the contract they actually need and the behaviors they expect. Producers run checks to prove the messages they emit still satisfy those expectations. This approach catches consumer-breaking changes before deployment.

Consumer-driven contracts do not mean producers must unconditionally keep every detail a consumer ever used. Expectations must be reviewed, owned, and reflect the public contract. If a consumer no longer uses a field, the contract and tests can be updated through a controlled change process.

### 9.4. Adapter and Integration Tests

Adapters need tests to verify broker configuration, serialization/deserialization, acks, retries, and proper error translation. Integration tests against a real broker or compatible environment uncover issues with routing, permissions, partitions, and retention policies. Not every test needs to run the entire system; pick test levels matching boundary risks.

## 10. Observability and Operation of Message Flows

When a request traverses multiple services, individual component logs may not suffice to diagnose failures. Contracts and envelopes should support end-to-end tracing:

- `messageId` identifies a specific message.
- `correlationId` links messages and operations belonging to the same business flow.
- `causationId` indicates which message or operation produced the current message.
- Trace context can connect spans across producer, broker, and consumer.
- Metrics should track queue depth, message age, processing duration, retry rate, and dead-letter counts.

Avoid logging full payloads if payloads contain personal data, payment details, or secrets. Limit logged data, apply masking, and define retention periods. Tracing IDs are usually sufficient to correlate logs with securely stored data elsewhere.

## 11. Common Mistakes

**Assuming a broker equals loose coupling:** brokers reduce address and timing coupling, yet producers and consumers still depend on schemas, semantics, routing, and operational rules. Unclear contracts make bugs harder to detect because parties do not call each other directly.

**Sharing domain models across services:** sharing a library containing internal entities locks services into the same structure and release cadence. Share purposeful integration schemas instead, with minimal required data.

**Turning events into commands:** events describe something that happened. If a message instructs a specific consumer to execute an action, model it as a command and identify the handler clearly.

**Putting too much data into one message:** oversized payloads increase transmission cost, storage cost, and data-exposure risk. Send only data needed by consumers; if more retrieval is required, provide stable identifiers and an appropriate read contract.

**Assuming messages are processed only once:** retries and acknowledgments can produce duplicates. Consumers need idempotency and error-handling workflows.

**Changing schemas without considering running consumers:** adding required fields, removing fields, or shifting semantics can break older consumers. Manage versions and roll out in phases.

**Using async for every interaction:** if an operation needs an immediate answer and gains no clear benefit from a queue, messaging can overcomplicate the flow. Choose mechanisms based on timing requirements, fault tolerance, and business consistency.

## 12. Process for Designing a Message-Based Interaction

When creating a new collaboration flow, you can follow these steps:

1. Identify the business event, command, or query components need to exchange.
2. Choose command, event, query, or request-response based on semantics and response needs.
3. Identify producer, consumers, contract owner, and responsibility boundaries.
4. Design a small integration schema with clear field names, types, units, optionality, and semantics.
5. Specify delivery, acks, retries, ordering, idempotency, timeouts, and dead-lettering.
6. Use adapters and dependency injection to isolate transport SDKs from business policy.
7. Write schema, producer, consumer, and contract tests; add integration tests for broker characteristics.
8. Plan versioning, observability, and migration when contracts change.

Before going live, try answering: if a consumer's broker, programming language, or storage changes, does the producer need to change? If yes, determine whether that is a genuinely necessary contract dependency or an implementation detail leaking across the boundary.

## 13. Self-Evaluation Criteria

A message-based interaction design is high quality when:

- Producers and consumers communicate via clear, owned, versioned integration schemas.
- Messages express accurate business meaning; commands, events, and queries are not mixed up.
- Payloads contain only needed data and do not expose internal domain models or technologies.
- The contract specifies timing, errors, delivery, duplicates, ordering, and security rules.
- Consumers handle duplicate messages and have mechanisms for invalid data.
- Schema changes undergo compatibility checks and phased rollouts.
- Producers and consumers are tested independently against the contract; adapters are tested against transport infrastructure.
- A message flow can be traced across components without logging sensitive data.

Message-based coupling lets components collaborate through agreed data and semantics, reducing knowledge of each other's classes and implementation details. Stable interaction contracts, schema evolution rules, and boundary tests are what sustain that independence as the system changes.

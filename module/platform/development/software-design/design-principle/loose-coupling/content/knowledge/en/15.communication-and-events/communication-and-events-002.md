# Designing Events That Express What Happened in the Business Domain

## Objectives

In a system with multiple components, one component often needs to notify others that business state has changed. If the publisher must directly call each receiver, it ends up knowing too much about the system topology, availability windows, and implementation details of consumers. A change in the list of consumers can force the publisher to be modified and redeployed.

A business event provides a different communication contract: it expresses **something that has happened** in the business domain. The publisher emits the event according to a meaningful contract; interested consumers can receive it and react independently. For example, `OrderPlaced` states that an order has been successfully placed. It does not command a specific consumer to do anything.

This phrasing matters. An event describes a fact that has occurred, whereas a command describes an intent or request to be fulfilled. Maintaining that boundary allows components to collaborate through clear business information without depending directly on one another.

This lesson explains how to name events, choose payloads, determine ownership, publish reliably, and evolve events over time. The focus is on designing events as stable contracts with clear semantics that reduce coupling between publishers and consumers.

After this lesson, you will be able to:

- Distinguish events, commands, queries, and current state.
- Name events as business facts that have occurred.
- Choose payloads sufficient for consumers to understand the event without exposing the entire internal model.
- Distinguish domain events from integration events.
- Determine emission timing, identifiers, ordering, and required metadata.
- Design consumers that handle duplicate, delayed, or out-of-order events.
- Keep event contracts compatible as schemas and business rules evolve.

## 1. Events Express Facts That Have Occurred

An event answers the question: **What happened in the business?** It describes a fact that the publisher can confirm at a point in time.

Examples:

- `OrderPlaced`: an order has been placed.
- `PaymentAuthorized`: a payment has been authorized.
- `StockReserved`: stock has been reserved.
- `InvoiceIssued`: an invoice has been issued.
- `ShipmentDispatched`: a shipment has been dispatched.
- `CustomerAddressChanged`: a customer's address has changed.

Event names usually use past tense or phrasing indicating a completed outcome. This helps readers understand that the event is a business fact, not a request to perform an action.

For instance, `OrderPlaced` states that an order was placed. Consumers can use that event to send a confirmation email, update a read model, record analytics, or start another workflow. The publisher does not need to know which consumer will do what.

An event should have meaning independent of a specific technology. The name `KafkaMessageReceived` describes transport mechanics; `OrderPlaced` describes a business fact. You can swap brokers or protocols without changing the meaning of the event.

## 2. Distinguishing Event, Command, Query, and State

These four concepts often appear together but serve different purposes:

| Concept | Question Answered | Example | Meaning |
|---|---|---|---|
| Command | What do we want the system to do? | `PlaceOrder` | A request or intent to be processed |
| Event | What happened? | `OrderPlaced` | A confirmed fact |
| Query | What do we want to know? | `GetOrderSummary` | A request to read information |
| State | What state is the object currently in? | `OrderStatus=PLACED` | Representation of state at a point in time |

Simple flow:

~~~mermaid
flowchart LR
    C[PlaceOrder command] --> H[Order handler]
    H --> V[Validate and save order]
    V --> E[OrderPlaced event]
    E --> N[Notification consumer]
    E --> R[Read model consumer]
    E --> A[Analytics consumer]
~~~

A command can be rejected. If stock validation fails, `PlaceOrder` does not produce the fact `OrderPlaced`. Instead, the system may return a rejection or publish a different event if the domain needs to record the rejection.

Do not publish `OrderPlaced` immediately upon receiving the command. The event should only be published after business conditions have been satisfied and the corresponding state has been confirmed per the contract.

A query asks for current data; it does not command a change. State describes currently stored status. An event describes a change or fact that occurred. An event can be used to update a consumer's state, but the event itself is not a full snapshot of the object.

## 3. Naming Events After Business Facts, Not Technical Operations

Event names should describe a meaningful domain outcome. Examples:

| Unclear or Imperative Name | Clearer Event Name | Why |
|---|---|---|
| `CreateOrder` | `OrderCreated` or `OrderPlaced` | Distinguishes a requested action from an occurred outcome |
| `SendEmail` | `WelcomeEmailRequested` or `CustomerRegistered` | Sending email is a consumer action; registration is the business fact |
| `UpdateStatus` | `OrderStatusChanged` | Specifies what changed |
| `ProcessPayment` | `PaymentAuthorized` or `PaymentCaptured` | Distinguishes payment stages |
| `HandleShipment` | `ShipmentDispatched` | Expresses the shipping outcome |
| `DataChanged` | `CustomerAddressChanged` | Identifies the specific subject and change |

Not every event needs a `Created` or `Changed` suffix. Choose familiar domain terminology. For example, `OrderPlaced` may be more accurate than `OrderCreated` if "placing an order" is a distinct business event after cart confirmation.

Avoid overly generic names like `SomethingHappened`, `DataUpdated`, or `ProcessCompleted`. Consumers would have to inspect many fields or rely on out-of-band knowledge to understand what the event means.

Also avoid consumer-coupled names like `SendWarehouseEmail`. An event should reflect what happened in the domain, while consumers decide how to react. When adding a new consumer, the publisher should not need to rename or create an event solely for that consumer.

## 4. An Event Should Represent a Confirmable Fact

A good event has a clear scope. It does not bundle multiple independent facts just because they often occur together.

For example, when an order is placed, the system may publish `OrderPlaced`. Later, payment is authorized and stock is reserved. If these steps can succeed or fail independently, their outcomes should be represented separately:

- `OrderPlaced`
- `PaymentAuthorized`
- `StockReserved`

Do not emit `OrderFullyProcessed` if it lacks a precise business definition or is emitted before all conditions are complete. Overly broad names make it hard for consumers to know what has actually been confirmed.

Conversely, do not create events for every minor technical mutation. Renaming a variable, refreshing a cache, or updating a database index is usually not a business fact that needs publishing.

Ask:

1. Can someone who understands the business explain this event without knowing the architecture?
2. Does the event have a clear condition determining when it becomes true?
3. Can consumers react independently without guessing its meaning?
4. If part of the workflow fails, is this event still true?
5. Can the event be replayed or read months later and still be understood?

## 5. Designing Meaningful and Stable Payloads

The payload is the data carried by the event. It must be sufficient for consumers to understand the fact and carry out their responsibilities, without copying the entire internal aggregate or entity.

For example, `OrderPlaced` might contain:

~~~java
public record OrderPlaced(
    UUID eventId,
    OrderId orderId,
    CustomerId customerId,
    Money total,
    Instant occurredAt,
    int orderVersion
) {}
~~~

These fields provide the order identifier, customer, total amount, event timestamp, and relevant version. A notification consumer can use the identifier to look up additional details if the contract permits; an analytics consumer can use the total and timestamp.

A payload should be evaluated against these questions:

- What data do consumers need to process accurately?
- What data can be safely looked up via the owner's API?
- What data must be a snapshot because current values might differ from when the event occurred?
- Are any fields internal implementation details that should not be published?
- Is there personal or sensitive data that should be removed or minimized?
- Are units, currencies, time zones, and null rules clearly defined?

For example, if an event records that a payment was captured, the captured amount and currency at that moment may need to be in the payload. If a consumer only queries the order's current total, it might receive a value modified later and misread history.

### 5.1. Avoid Sending Entire Entities or Aggregates

A design prone to tight coupling is serializing the entire entity:

~~~java
record OrderPlaced(OrderEntity order) {}
~~~

Consumers may then end up depending on internal structures, lazy relationships, ORM annotations, private fields, or the publisher's serialization rules. When the aggregate changes, many consumers can break even if they only needed a few fields.

Instead, define a dedicated event payload:

~~~java
record OrderPlaced(
    UUID eventId,
    String orderNumber,
    CustomerId customerId,
    Money total,
    Instant occurredAt
) {}
~~~

An event payload is an interchange contract. It should be stable in business semantics and managed independently of storage structures.

### 5.2. Avoid Overly Minimal Payloads

A payload containing only an ID can force consumers to call back to the source API for every event. While this is sometimes suitable for protecting sensitive data or avoiding duplication, it can also create temporal coupling: consumers can only process when the source API is available and before the data has changed.

Distinguish data needed to understand the event at emission time from detailed data that can be queried later. A meaningful payload typically carries key values representing the historical fact, while large or sensitive details can be fetched through a separate read contract.

## 6. Distinguishing Domain Events and Integration Events

Domain events and integration events are related, though not necessarily the same data type.

A **domain event** expresses a fact within the domain model, typically used inside the boundary of a domain or bounded context. It may contain domain types and terminology tailored to the internal model.

An **integration event** is a contract published to other systems or bounded contexts. It must be stable, versioned, and avoid exposing the publisher's internal structure.

Example:

~~~java
// Internal domain event
record OrderSubmitted(
    OrderId id,
    CustomerId customer,
    Money total
) {}

// Externally published integration event
record OrderPlacedV1(
    String eventId,
    String orderReference,
    String customerReference,
    long totalMinorUnits,
    String currency,
    Instant occurredAt
) {}
~~~

An application handler can translate a domain event into an integration event. This mapping allows the internal domain to rename types, change aggregate structure, or adjust rules without forcing external consumers to change.

Not every system needs two event layers. For a small application, a single contract may suffice. When there are multiple bounded contexts or independent consumers, separating internal events from published events improves schema and ownership control.

## 7. Determining Who Owns and May Publish an Event

An event needs a clear owner. Typically, the component owning the business state is also the one confirming and publishing events about changes to that state.

For example, the Order service owns order state. It has authority to confirm that an order was placed and publish `OrderPlaced`. The Notification service should not publish `OrderPlaced` simply because it successfully sent an email. The email is a consumer outcome, not the source of truth for order placement.

Clear ownership helps answer:

- Which component has authority to confirm the event?
- What business conditions must hold before publishing?
- Which component is responsible for the schema and documentation?
- Who decides whether a change is compatible?
- When an event is wrong or needs correction, who publishes the corrective event?

A consumer may publish its own events about outcomes it owns. For example, after receiving `OrderPlaced` and sending an email, the Notification service may publish `NotificationDelivered` if notification delivery is a fact other components need to know.

Avoid having multiple components publish an event with the same meaning without authorization rules. Multiple publishers make it hard for consumers to determine the authoritative source and can create duplicate or conflicting records.

## 8. Publishing at the Right Time and Avoiding Unsaved Facts

An important concern is the timing of event publication relative to state persistence. If the system publishes an event before the data write succeeds, consumers may act on a fact the source never persisted.

Example:

1. The Order service creates an order.
2. It publishes `OrderPlaced` to the broker.
3. The database transaction fails.
4. A consumer has already sent a confirmation email even though the order does not exist.

To avoid this, a Transactional Outbox can be used:

~~~mermaid
flowchart TD
    C[PlaceOrder command] --> T[Database transaction]
    T --> O[Save order]
    T --> B[Save outbox event]
    O --> COMMIT[Commit transaction]
    B --> COMMIT
    COMMIT --> P[Outbox publisher]
    P --> MQ[Message broker]
    MQ --> N[Consumers]
~~~

Within the same database transaction, the system saves both the business state and an outbox record. After commit, the publisher reads the outbox and sends the event to the broker. Thus, state and publishing intent are stored atomically in the same transactional source.

An outbox publisher might resend an event if uncertain whether the broker received it. Therefore, consumers still need idempotency. The outbox reduces the risk of losing events between commit and publish, but it does not guarantee each consumer receives the event exactly once.

If a different mechanism is used, the contract must still answer: if the write fails, is there an event? If publishing fails, where is the event stored? How are retries and replays handled?

## 9. Identity, Timestamps, and Ordering

Events typically need metadata so consumers can identify, order, and trace them.

An event envelope may include:

~~~java
record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    Instant publishedAt,
    String aggregateId,
    long aggregateVersion,
    String correlationId,
    String causationId,
    T payload
) {}
~~~

Meaning:

- `eventId`: unique identifier for the event emission, supporting duplicate detection.
- `eventType`: event type, e.g., `OrderPlaced`.
- `schemaVersion`: version of the contract structure.
- `occurredAt`: when the business fact occurred.
- `publishedAt`: when the event was sent to the transport system.
- `aggregateId`: identifier of the related entity or aggregate.
- `aggregateVersion`: source state version after the change.
- `correlationId`: links messages belonging to the same workflow.
- `causationId`: identifies the message or event that led to this event.

Not every event needs every field. Choose metadata aligned with consumer processing and observability. Do not use publish time in place of when the business event occurred, as queues can lag or events may be replayed.

### 9.1. Do Not Assume Global Ordering

Many distributed systems only guarantee ordering within a partition or key, not global ordering across all events. A consumer might receive `OrderShipped` before `OrderPlaced` if transport design or multiple producers do not preserve necessary ordering.

If per-order ordering matters:

- Use the order ID as an appropriate partition key.
- Attach the aggregate version to the event.
- Have consumers check the version before applying.
- Define a policy for early or missing events.
- Do not rely solely on timestamps to infer absolute ordering across sources.

If a consumer receives version 8 and then version 7, it should not overwrite the newer projection with older data. The consumer can ignore the older event if logic allows, or route it for reprocessing when needed.

## 10. Consumers React Without Taking Over Source Ownership

Consumers receive events to fulfill their own responsibilities. For example, upon receiving `OrderPlaced`:

- Notification service sends customer confirmation.
- Read model consumer updates the order list.
- Analytics consumer records order metrics.
- Fulfillment service starts item preparation if policy permits.

The publisher does not need to know the list of consumers. It only publishes events according to the agreed contract.

A consumer should not directly modify the producer's internal data. If it needs to change order state, it sends a command to the API or port exposed by the Order service. An event is information about what happened; it does not grant write access to the publisher's data store.

Collaboration flow:

~~~mermaid
flowchart LR
    O[Order service] -->|OrderPlaced| B[Event broker]
    B --> N[Notification service]
    B --> R[Read model]
    B --> F[Fulfillment service]
    F -->|ReserveStock command| I[Inventory service]
    I -->|StockReserved| B
~~~

This organization reduces direct coupling, though it does not eliminate all dependencies. Consumers still depend on event semantics and schemas. Therefore, contracts must be carefully managed and not changed arbitrarily.

## 11. Consumers Must Handle Duplicate Events and Replay

In asynchronous transport systems, a consumer may receive the same event multiple times. For example, a consumer finishes processing but crashes before committing the offset or ack; the broker redelivers the event.

A consumer should be designed to be idempotent: processing the same event multiple times produces no unintended additional business effects.

Common approaches:

- Store processed `eventId` along with update results in the same transaction.
- Use a unique constraint on event ID or consumer/event pair.
- Update projections by aggregate version to skip already-applied versions.
- Use idempotency keys when calling external services.
- Design updates deterministically from target state rather than unchecked increments.

Example processed-events table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Recording the processed event and updating consumer data should happen in the same transaction. Recording the processed marker first and then failing the data update could cause the consumer to skip the event on replay.

Event replay is useful when rebuilding read models or fixing consumer bugs. However, determine whether replay should resend emails, charge payments, or trigger external side effects. Consumers should distinguish replayable projection updates from external actions that need idempotency or a dedicated replay mode.

## 12. Evolving Event Schemas Without Breaking Consumers

Events can be consumed by multiple consumers and stored long-term. Schema changes can affect consumers running older deployed versions.

Helpful guidelines:

- Add new fields compatibly with clear default rules.
- Avoid changing the type, unit, or meaning of existing fields.
- Do not reuse an old field name for a new meaning.
- Define how consumers handle unknown fields.
- Define schema versions and support windows for older versions.
- Use contract tests to verify producer and consumer compatibility.
- If a semantic change is breaking, create a new event version or new event type with a migration plan.

For example, a field `total` originally means post-discount total in VND. Do not change it to pre-discount total while keeping the same name and type. Even though the structural schema has not changed, the semantics changed and consumers may miscalculate.

Adding a `discountAmount` field can be compatible if older consumers ignore unknown fields and the producer preserves the meaning of `total`. However, if consumers must understand `discountAmount` to process correctly, consider a new contract version or coordinated rollout strategy.

## 13. Events Are Data Contracts: Protecting Privacy and Security

Events are often stored in brokers, logs, dead-letter queues, or archives for replay. Published data can persist for a long time and be accessed by multiple systems.

Apply data minimization principles:

- Include only fields consumers genuinely need.
- Avoid passwords, access tokens, authentication secrets, or sensitive payment data.
- Consider reference identifiers instead of copying personal information.
- If a snapshot must contain personal data, define the legal/business basis, retention period, and access controls.
- Classify events by sensitivity and control which consumers may receive them.
- Do not log full payloads merely for debugging convenience.
- Have processes for handling data deletion, anonymization, or regulatory compliance.

Since an event may be received by multiple consumers, access should be restricted by topic, event type, or tenant where architecture requires. Never treat an internal broker as an unconditionally trusted zone.

## 14. Common Mistakes

**Naming events like commands.** `CreateOrder` is a request; `OrderPlaced` is a fact that happened. Use names reflecting outcomes.

**Publishing events before state is confirmed.** Consumers may act on facts that do not exist. Coordinate commit and publish intent with an outbox or equivalent mechanism.

**Sending the entire aggregate.** Consumers become coupled to internal structures and every schema change. Design dedicated contract payloads.

**ID-only payloads for every case.** Consumers may depend on source APIs and read state that has already changed. Carry the minimal snapshot needed for historical facts.

**Letting consumers directly modify producer data.** This violates ownership. Send commands through published contracts.

**Assuming the broker delivers only once.** Consumers can receive events again. Use idempotency and duplicate handling.

**Using timestamps to guarantee global ordering.** Clocks can skew and transports can be partitioned. Use versions and appropriate ordering keys.

**Changing field meaning without changing version.** Consumers may keep running while misinterpreting data. Manage schemas and semantics as contracts.

**Creating events for every technical change.** Too many non-business events burden consumers. Publish only facts that others need to know.

## 15. Process for Designing a Business Event

When you need to publish a change, follow this sequence:

1. **State the fact:** write one past-tense sentence describing what happened.
2. **Identify the owner:** which component has authority to confirm that fact?
3. **Choose the name:** use clear domain terms, avoiding technical or imperative names.
4. **Define emission conditions:** what state has been committed and what invariants are guaranteed?
5. **List consumers:** who needs to know this fact and what will they use it for?
6. **Design the payload:** choose meaningful data, clear units, and no internal model leaks.
7. **Add metadata:** event ID, timestamp, version, and correlation if needed.
8. **Choose the publish mechanism:** ensure the event cannot diverge from the source change.
9. **Specify retries and ordering:** how do consumers handle duplicates, out-of-order delivery, and replay?
10. **Manage evolution:** define compatibility rules, versioning, and contract tests.

A short specification can include:

| Attribute | Example |
|---|---|
| Event type | `OrderPlaced` |
| Owner | Order service |
| Fact | The order has been confirmed and saved successfully |
| Trigger | Order creation transaction commits |
| Payload | Order ID, customer ID, total, currency, occurredAt |
| Identity | Unique eventId |
| Ordering | aggregateVersion per Order ID |
| Delivery | Possibly at-least-once; consumer must be idempotent |
| Evolution | Compatible field additions; semantic changes need new version |
| Consumers | Notification, read model, analytics |

## Conclusion

A business event should express a fact that has happened, confirmed by the component owning the state. Past-tense naming, meaningful and sufficient payloads, appropriate metadata, and clear evolution rules allow consumers to understand events without depending on the producer's internal structure. Combined with safe publishing, idempotency, ordering handling, and contract tests, events become stable collaboration contracts. Producers can publish a fact once; consumers react according to their own responsibilities without the producer needing to know or directly call each consumer.

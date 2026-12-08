# Distinguishing Domain Events From Integration Events

In Domain-Driven Design (DDD), an event records something that has happened and carries business significance. For example, an order has been confirmed, a payment has been captured, or a shipment has been delivered. However, not every event in the domain model should be sent out to other systems.

A **Domain Event** describes a meaningful fact inside a single bounded context. It enables components within the same domain to react to changes without calling each other directly. An **Integration Event** is a message published across bounded context or system boundaries so external consumers can receive an established fact. It is an integration contract, requiring stable design and version management.

Both types of events may originate from the same business fact, yet they differ in purpose, audience, structure, and lifecycle. The application layer typically translates a Domain Event into an appropriate Integration Event before writing it to an outbox and sending it via a message broker. This keeps the internal model independent while allowing contexts to collaborate through clear contracts.

## After This Lesson

You can:

- Explain Domain Events and Integration Events in terms of purpose, scope, and consumers.
- Distinguish events from commands, requests, and current state.
- Determine which events have strictly internal meaning and which need to be published.
- Translate Domain Events into Integration Events using mappings tailored to receiving bounded contexts.
- Design payloads, identifiers, timestamps, correlation, and versions for Integration Events.
- Use a Transactional Outbox to prevent message loss after data has committed.
- Design idempotent consumers and handle ordering, retries, and schema errors.
- Test Domain Events and Integration Events at their proper boundaries.

## 1. Events Are Facts That Happened

An event describes something that has happened in a domain or system. Event names usually use past tense to emphasize that they represent facts, not pending requests waiting to be executed.

Examples:

- `OrderSubmitted`: an order placement request has been submitted.
- `OrderConfirmed`: an order has been confirmed.
- `PaymentCaptured`: a payment has been captured.
- `StockReserved`: stock quantities have been reserved.
- `ShipmentDelivered`: a shipment has been delivered.

An event should help readers understand what became true, which object is involved, and when the event occurred. Names such as `OrderUpdated`, `StatusChanged`, or `ProcessFinished` are usually too generic without additional context.

### Events Differ From Commands

A command is a request to perform an action; an event is a notification of a fact that has happened.

| Command | Events That May Result |
| --- | --- |
| `ConfirmOrder` | `OrderConfirmed` |
| `CapturePayment` | `PaymentCaptured` |
| `ReserveStock` | `StockReserved` or `StockReservationRejected` |
| `DeliverShipment` | `ShipmentDelivered` or `DeliveryAttemptFailed` |

A command can be rejected if conditions are not met. An event is recorded only when the corresponding fact has happened. Sending `ConfirmOrder` does not mean the order is confirmed; consumers should react to `OrderConfirmed` only after confirmation succeeds.

### Events Differ From Current State

The `CONFIRMED` status indicates that the order is currently regarded as confirmed. The `OrderConfirmed` event indicates that the confirmation action happened at a specific point in time. Two orders with the same current status may have gone through different histories.

Events typically carry information about the change and its timing. Current state is usually the outcome of multiple prior events and decisions.

## 2. What Is a Domain Event?

A **Domain Event** is a fact that has occurred with meaning inside the model of a bounded context. It is named in the domain language and is usually created when an entity or aggregate completes a business behavior.

For example, when `Order.confirm()` succeeds, the aggregate can record `OrderConfirmed`. Another component in the same bounded context can handle this event to update an internal projection, create an internal notification, or initiate another business step.

Common characteristics of a Domain Event:

- Belongs to the language and model of the originating bounded context.
- Describes a fact that happened, typically using a past-tense name.
- Can contain domain types such as `OrderId`, `Money`, or `CustomerId`.
- Does not need to know which specific consumers will process it.
- Can be handled in memory, in-process, or forwarded via an internal mechanism.
- Is not by default a public contract for external systems.

### Domain Events Reduce Direct Coupling

If `Order` directly calls `NotificationService`, `LoyaltyService`, and `ShippingService`, the aggregate must know which components react to order confirmation. Whenever a new consumer is added, the domain model has to change.

Instead, `Order` records `OrderConfirmed`. The application layer or an internal dispatcher processes the event and orchestrates follow-up actions. The aggregate only needs to know its own order confirmation rules.

### Domain Events Are Not Event Sourcing

Domain Events can be used in a conventional CRUD application. Creating and handling events does not require the system to store full state history as in Event Sourcing.

In Event Sourcing, events are the authoritative data source used to reconstruct aggregate state. In a conventional DDD application, the database can still persist current state; Domain Events are simply a way to represent and communicate a fact that happened.

## 3. What Is an Integration Event?

An **Integration Event** is a message published so another bounded context or external system learns that a fact has happened. It establishes an exchange contract between producer and consumer.

For example, after Sales confirms an order, the Sales context can publish `OrderConfirmationPublished` or `OrderConfirmedIntegrationEvent`. The Shipping context consumes the message to prepare delivery; the Customer Support context can update information for agents.

Characteristics of an Integration Event:

- Designed for consumers outside the originating bounded context.
- Has a published schema and semantics, independent of internal entity structure.
- Contains sufficient data for consumers to understand the event per contract, or identifiers for consumers to fetch more data through published APIs.
- Includes message ID, timestamp, version, and metadata needed for operations.
- Can be sent asynchronously over a broker or another integration mechanism.
- Requires a compatibility policy when the producer changes the payload.

An Integration Event is part of the integration boundary. Once a consumer depends on the payload, field names, and their meaning, those elements become a managed contract.

### Integration Events Are Not Verbatim Copies of Domain Events

Domain Events reflect the producer's internal model. External consumers have their own language and needs. Publishing domain classes directly accidentally forces consumers to depend on class names, object structures, internal enums, and model changes.

Instead, the producer should translate into an Integration Event designed for recipients. Internal data can be omitted, fields renamed, concepts merged or split, and appropriate metadata added.

### Not Every Domain Event Needs to Be Published

Some Domain Events have only internal meaning. For example, `OrderLinePriceRecalculated` may help an internal handler update totals, while other contexts do not need to know that detail. Publishing every event creates unnecessary contracts and increases coupling.

Publish only facts that other contexts genuinely need to fulfill their responsibilities. Selecting which events become Integration Events is a design decision, not an automatic operation for every event class.

## 4. Comparing Domain Events and Integration Events

| Criterion | Domain Event | Integration Event |
| --- | --- | --- |
| Scope | Inside a single bounded context | Across bounded context or system boundaries |
| Purpose | Expresses facts in the domain model and triggers internal reactions | Publishes facts so external consumers can coordinate |
| Consumers | Internal handlers or components | Other services, contexts, applications, or partners |
| Language | Internal Ubiquitous Language and domain types | Published exchange language (Published Language) |
| Structure | Can use entity IDs, value objects, and internal types | Payload independent of entities/ORM and suited to integration contracts |
| Evolution | Can evolve alongside the internal model | Requires compatibility and version management |
| Transport | Can be handled in memory or in-process | Usually via broker, webhook, or API/message contract |
| Reliability | Depends on internal dispatch mechanism | Requires outbox, retries, deduplication, and operational monitoring when using messaging |
| Ownership | Owned by the originating context | Producer publishes the contract; consumers own how they interpret it in their contexts |

### Example: One Fact, Two Representations

In the Sales context, the Domain Event might be:

```java
public record OrderConfirmed(
    OrderId orderId,
    CustomerId customerId,
    Money total,
    Instant occurredAt
) implements DomainEvent {}
```

The Shipping context might only need to know the order number and finalized delivery address. The Integration Event could be:

```json
{
  "eventId": "evt-8f3a",
  "eventType": "SalesOrderConfirmed",
  "eventVersion": 1,
  "occurredAt": "2026-11-18T08:30:00Z",
  "orderReference": "SO-1042",
  "deliveryReference": "DLV-7781"
}
```

The Domain Event uses `OrderId`, `CustomerId`, and `Money` from the internal model. The Integration Event publishes only the references needed by consumers. Shipping can use `deliveryReference` to fetch delivery details from a published API or its own projection.

The two structures do not have to match, even though both originate from the order being confirmed.

## 5. Where Events Sit in DDD Architecture

Domain Events are usually created in the domain model, whereas Integration Events are usually created at the application/integration boundary. Infrastructure is responsible for storing and sending messages using concrete technologies.

```mermaid
flowchart TD
    A[Command: ConfirmOrder]
    B[Application Handler]
    C[Order Aggregate]
    D[Domain Event: OrderConfirmed]
    E[Domain Event Handler / Translator]
    F[Integration Event]
    G[Transactional Outbox]
    H[Message Broker]
    I[Consumer Bounded Context]
    A --> B --> C
    C --> D --> E --> F --> G --> H --> I
```

The diagram illustrates a common flow. Depending on the architecture, Domain Events can be dispatched after the aggregate changes or after the transaction commits. What matters is never sending messages externally before the corresponding business data commits successfully.

### Aggregate Records Domain Events

The aggregate can hold events raised during the current execution so the application can extract them once domain behavior finishes:

```java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private final List<DomainEvent> pendingEvents = new ArrayList<>();

    public void confirm(Instant now) {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        pendingEvents.add(new OrderConfirmed(
            id, customerId, total(), now
        ));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> result = List.copyOf(pendingEvents);
        pendingEvents.clear();
        return result;
    }
}
```

The example omits constructors, `total()`, and supporting types. `Order` records the event only after confirmation invariants are satisfied. It does not send broker messages, make HTTP calls, or know which consumers will receive the event.

### Application Layer Translates Events

The application layer can receive Domain Events, select which ones to publish, and translate them into Integration Events:

```java
public record SalesOrderConfirmedV1(
    UUID eventId,
    String orderReference,
    String deliveryReference,
    Instant occurredAt
) {}

public final class OrderEventTranslator {
    public Optional<SalesOrderConfirmedV1> toIntegrationEvent(
        DomainEvent event,
        DeliveryReference deliveryReference,
        UUID eventId
    ) {
        if (event instanceof OrderConfirmed confirmed) {
            return Optional.of(new SalesOrderConfirmedV1(
                eventId,
                confirmed.orderId().value().toString(),
                deliveryReference.value(),
                confirmed.occurredAt()
            ));
        }
        return Optional.empty();
    }
}
```

The translator publishes only selected events. The illustrative example omits correlation metadata and mapping error handling. If consumers need more information, add it per an agreed contract or provide a query API; do not send the aggregate's full object graph.

### Infrastructure Sends Integration Events

Infrastructure implements the outbox and publisher. Application does not need to know whether Kafka, RabbitMQ, or a cloud messaging service is used. The publisher reads committed outbox records, sends messages, and marks them sent using an appropriate mechanism.

## 6. Why Is a Transactional Outbox Needed?

Suppose the application performs two operations:

1. Update `Order.status = CONFIRMED` and commit to the database.
2. Send `OrderConfirmed` to the message broker.

If the database commits successfully but the broker is unavailable, consumers miss the notification even though the order is confirmed. If the message is sent first and the database rolls back, consumers may react to a fact that was never committed.

This is the dual-write problem: writing to a database and sending a message are two operations across two different systems and are not automatically atomic.

### Outbox Closes the Gap

Transactional Outbox writes the aggregate change and the Integration Event record into the same database transaction:

```mermaid
sequenceDiagram
    participant App as Application Handler
    participant DB as Database + Outbox
    participant Pub as Outbox Publisher
    participant Broker as Message Broker
    participant Consumer as Consumer
    App->>DB: Save Order = CONFIRMED
    App->>DB: Insert SalesOrderConfirmedV1
    DB-->>App: Commit both
    Pub->>DB: Read unsent outbox
    Pub->>Broker: Publish message
    Broker-->>Pub: Acknowledge
    Pub->>DB: Mark as sent
    Broker->>Consumer: Deliver message
```

If the transaction rolls back, neither the order change nor the outbox record exists. If the broker temporarily fails after commit, the publisher can retry sending from the outbox.

### Outbox Does Not Automatically Provide Exactly-Once Delivery

The publisher can send a message successfully and fail before marking the outbox as sent. On restart, it can resend the same message. Thus, the common model is at-least-once delivery: consumers may receive a message multiple times.

Consumers must be idempotent or have deduplication mechanisms. Never claim an outbox guarantees messages are delivered strictly once.

### What Type of Data Does the Outbox Store?

The outbox usually stores Integration Events formatted according to the contract, including event ID, event type, version, payload, timestamp, and metadata. Some architectures store domain events and translate in the publisher, though that forces the publisher to understand the domain model and risks mapping failures after the transaction has already committed.

A more controllable choice is translating Domain Events to Integration Events inside the application transaction, then writing the Integration Event payload to the outbox alongside the aggregate. Post-commit publishing then becomes purely message transport.

## 7. Designing Integration Event Payloads

Payloads should help consumers understand the published fact without depending on the producer's internals.

An envelope typically includes:

| Field | Meaning |
| --- | --- |
| `eventId` | Unique message identifier for deduplication and tracing. |
| `eventType` | Event name per the published contract. |
| `eventVersion` | Schema/contract version for the event type. |
| `occurredAt` | Timestamp when the business fact occurred. |
| `publishedAt` | Timestamp when the producer published or sent the message, if distinction is needed. |
| `producer` | Context or application emitting the event. |
| `aggregateId` or reference | Identifier of the related object per the publishable contract. |
| `correlationId` | Identifier linking messages within the same workflow. |
| `causationId` | Identifier of the command/event that led to the current message, if any. |
| `payload` | Business data needed by consumers. |

Not every event needs every metadata field. Choose fields based on consumer, tracing, and operational requirements. Avoid adding data simply because the producer happens to have it.

### Publish Facts, Not Entire State

An Integration Event should describe what happened and provide data consumers need to react. Do not send the entire `Order` object with all child entities, internal fields, and personal data merely for serialization convenience.

Overly broad payloads couple consumers to too many details, increase data exposure risk, and make producer changes harder. If consumers need more information, design another event or a published query API.

### Do Not Include Unnecessary Sensitive Data

Send only information that consumers are authorized to receive and genuinely need. Do not put card numbers, authentication credentials, personal data, or internal information into events by default. Message brokers and logs may be retained long-term, replicated, or accessed by multiple components.

If a consumer needs sensitive information, evaluate access controls, encryption, retention periods, and controlled retrieval mechanisms. You may be able to send only a reference instead of the data itself.

## 8. Version Management and Compatibility

Integration Events are contracts between teams. Producers and consumers may be deployed at different times, so schemas must support controlled evolution.

### Compatible Changes

Certain changes are generally easier to keep compatible when consumers are designed appropriately:

- Adding optional fields that old consumers can ignore.
- Adding metadata that does not alter the meaning of existing fields.
- Introducing a new event type that unsubscribed consumers do not need to process.

Changes that risk breaking compatibility:

- Removing or renaming fields currently used by consumers.
- Changing data types or units of measurement.
- Changing a field's meaning while keeping the old name.
- Changing enums or adding states that old consumers cannot handle.
- Changing cardinality, such as from a single reference to a list of references.

### Versioning

Versioning can be managed via an `eventVersion` field, a schema registry, versioned event type names, or an agreed versioning policy. What matters is that consumers know which contract version the payload adheres to.

Do not bump versions solely for internal changes that do not affect the contract. Conversely, if meaning changes, do not keep the same version and expect consumers to guess.

### Consumers Should Be Tolerant Without Guessing Business Rules

Consumers can ignore unknown optional fields or store payloads for later handling. However, when receiving an unrecognized business status, do not automatically map it to a default success or failure state. Use an unknown state, quarantine the message, or request a contract update.

## 9. Idempotency, Ordering, and Duplicate Handling

Message brokers often redeliver messages when consumers fail to acknowledge on time or connections drop. Consumers must be designed so duplicate deliveries do not cause unintended duplicate business effects.

### Idempotency Using Event ID

Consumers can store processed `eventId` values in an Inbox/deduplication store. Within the same transaction, the consumer checks if the event has already been processed, updates the aggregate, and records the event ID. If redelivered, the consumer skips the already-completed effect.

```java
public void handle(SalesOrderConfirmedV1 event) {
    transactions.run(() -> {
        if (inbox.wasProcessed(event.eventId())) {
            return;
        }

        DeliveryPlan plan = deliveryPlans.findFor(event.deliveryReference())
            .orElseThrow(() -> new DeliveryPlanNotFoundException(
                event.deliveryReference()
            ));

        plan.prepareForDispatch();
        deliveryPlans.save(plan);
        inbox.markProcessed(event.eventId());
    });
}
```

This is a simplified example. Recording in the Inbox and updating the aggregate must commit atomically within the same transactional resource. If marked processed before updating the aggregate, a mid-way failure could lose the business effect.

### Message Ordering

Two events related to the same aggregate can arrive late or out of order if the producer publishes concurrently or the broker does not guarantee order within the required scope.

If order matters, contracts can include `aggregateVersion` or `sequenceNumber`. Consumers check versions to detect stale, missing, or out-of-sequence events. Raw timestamps alone are not always sufficient because machine clocks can drift and receipt time is not business order.

### Retries and Dead-Lettering

Transient errors like database timeouts can be retried with exponential backoff and retry caps. Schema errors or invalid data usually do not resolve on repeated retries; messages can be routed to a dead-letter queue for investigation and reprocessing after fixing the consumer or mapping.

Retries must be paired with idempotency. If a consumer applied the effect but failed to acknowledge in time, the message will be redelivered.

## 10. Domain Event Handlers and Integration Event Consumers

These two kinds of handlers also have different boundaries.

| Component | Receives | Scope | Example |
| --- | --- | --- | --- |
| Domain Event handler | Domain Event | Same bounded context or application | On `OrderConfirmed`, update internal projection or create internal task. |
| Integration Event consumer | Integration Event | Integration boundary | Shipping receives `SalesOrderConfirmedV1` and prepares delivery. |

Domain Event handlers can run in-process and share local transactions. If a handler modifies multiple aggregates, clearly define the involved transactions and invariants.

Integration Event consumers must treat messages as external boundary data: validate schema, check identity, handle duplicates, and translate payloads into the receiving context's model. Consumers should not import the producer's domain classes into their own code.

### Consumers Own Interpretation Within Their Own Context

For example, Shipping receives `SalesOrderConfirmedV1`. It can map it to an internal `PrepareDelivery` command and `DeliveryPlan` model. It does not need Sales's `Order` class or to duplicate all order confirmation logic.

This keeps bounded contexts independent. The producer owns the meaning and schema of the published event; the consumer owns how that fact translates into actions within its own model.

## 11. End-to-End Example: Confirming an Order and Preparing Delivery

Suppose the Sales context manages orders, and the Shipping context manages delivery plans. When an order is confirmed, Shipping needs to know so it can prepare delivery, without needing to know the entire internal `Order` model.

### Step 1: Domain Event in Sales

The `Order` aggregate confirms the order after checking state and lines:

```java
public void confirm(Instant now) {
    if (status != OrderStatus.ACCEPTED) {
        throw new OrderCannotBeConfirmedException(id, status);
    }
    if (lines.isEmpty()) {
        throw new EmptyOrderCannotBeConfirmedException(id);
    }

    status = OrderStatus.CONFIRMED;
    pendingEvents.add(new OrderConfirmed(id, now));
}
```

`OrderConfirmed` is Sales's Domain Event. It reflects an internal fact and can be used by handlers within the context.

### Step 2: Application Creates an Integration Event

After pulling Domain Events, the application translates it into a contract for Shipping:

```java
public record SalesOrderConfirmedV1(
    UUID eventId,
    String orderReference,
    String deliveryReference,
    Instant occurredAt,
    int eventVersion
) {}
```

The application does not publish `OrderConfirmed` verbatim. It constructs `SalesOrderConfirmedV1` containing fields Shipping needs with stable contract semantics.

### Step 3: Write Aggregate and Outbox in the Same Transaction

```java
public void handle(ConfirmOrder command) {
    transactions.run(() -> {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        order.confirm(clock.instant());
        orders.save(order);

        for (DomainEvent event : order.pullDomainEvents()) {
            translator.toIntegrationEvent(event, deliveryReferenceFor(order))
                .ifPresent(outbox::append);
        }
    });
}
```

The example omits `eventId` generation and mapping details. `outbox.append(...)` writes the message record in the same database transaction as saving the order. If the transaction rolls back, both order state and outbox record roll back.

### Step 4: Publisher Sends the Message After Commit

The outbox publisher reads committed records, sends `SalesOrderConfirmedV1` to the broker, and updates delivery status. On send failure, it retries per policy. Messages may be delivered more than once, so consumers must be idempotent.

### Step 5: Shipping Consumes the Contract

Shipping's consumer validates the envelope, checks the event ID, translates the payload into an internal command, and invokes the `DeliveryPlan` aggregate. It may raise its own Domain Event such as `DeliveryPreparationStarted` within the Shipping context.

This flow allows both contexts to evolve their own models independently while coordinating around a clearly published fact.

## 12. When Are Integration Events Not Needed?

Not every change needs an external message sent out.

- If only another method on the same aggregate needs to react, call domain behavior directly.
- If a component in the same bounded context needs to know about the event, an internal Domain Event may suffice.
- If a use case only needs to return a result for the current request, an application response may be more suitable than an event.
- If a consumer needs data immediately in the same transaction and same bounded context, an appropriate application/domain call may be simpler.
- If there are no consumers or coordination needs, do not create Integration Events just to feel more "event-driven."

Integration Events introduce contract coupling and operational overhead such as brokers, retries, versioning, and eventual consistency. Use them only when there is a genuine need to communicate across boundaries or decouple execution timing.

## 13. Testing Domain Events and Integration Events

Tests should verify meaning and behavior at each boundary.

### Domain Event Tests

- Valid behavior creates the expected Domain Event.
- Rejected behavior does not create a success event.
- Events carry the right identifiers and required facts.
- Events are recorded only after invariants are protected.
- The domain model has no dependencies on brokers, HTTP, or frameworks.

### Translator/Contract Tests

- Domain Events map accurately to Integration Events.
- Unselected internal events are not published.
- Payload fields, enums, units, and timestamps conform to the contract.
- Schema versions remain compatible with supported consumers.
- No sensitive data or unnecessary internal fields are included.

### Outbox/Publisher Tests

- Aggregate and outbox are written in the same transaction.
- Rollbacks leave no outbox messages.
- The publisher retries when the broker is temporarily unavailable.
- The publisher can resend without losing messages.
- Messages are marked sent after receiving confirmation per the chosen mechanism.

### Consumer Tests

- Valid messages trigger the expected domain behavior in the receiving context.
- Duplicate event IDs do not create duplicate effects.
- Events with wrong versions or malformed payloads are handled cleanly.
- Stale or out-of-order events do not regress state against rules.
- Transient failures are retried; unprocessable failures move to dead-letter or support workflows.

## 14. Common Mistakes

- **Publishing every Domain Event directly:** exposes internal models and creates unnecessary contracts.
- **Using the same class for Domain Event and Integration Event:** couples consumers directly to producer internal data types.
- **Naming events like commands:** `ConfirmOrder` sounds like a request, not a fact that happened.
- **Sending events before transaction commit:** consumers may react to changes that roll back.
- **Dual write without an outbox:** database commits while message is lost, or message is sent even though data rolls back.
- **Assuming outbox guarantees exactly-once:** publishers can still resend; consumers need idempotency.
- **Payloads containing the entire aggregate:** increases coupling, leaks data, and makes schemas hard to evolve.
- **Missing event ID or correlation ID:** makes deduplication, tracing, and linking workflow steps difficult.
- **Changing field meaning without versioning:** old consumers may misprocess silently without errors.
- **Silently ignoring unrecognized events:** important facts may drop out of workflows.
- **Using timestamps as absolute order:** clocks can drift and events can arrive late.
- **Consumers processing messages multiple times:** causes duplicate effects such as preparing delivery or recording payments twice.
- **Confusing Integration Events with Event Sourcing:** publishing events does not imply using events as the sole data source.
- **Putting sensitive data into brokers/logs:** widens data exposure and increases unauthorized access risk.

## 15. Process for Designing an Integration Event

When a bounded context needs to publish a fact to another context, follow these steps:

1. **Identify the fact:** what happened, and which context owns that decision?
2. **Identify consumers:** who needs to know the fact, and what do they use it for?
3. **Choose the Domain Event:** the aggregate or domain service records the internal fact in domain language.
4. **Decide whether to publish:** not every Domain Event needs to become an Integration Event.
5. **Design the contract:** event name, payload, identifiers, timestamps, version, and required metadata.
6. **Map at the boundary:** convert domain types into Published Language without exposing internal entities or DTOs.
7. **Write outbox atomically:** persist the message in the same transaction as business changes.
8. **Send after commit:** publisher delivers the message with bounded retries.
9. **Design consumers:** validate, deduplicate, map into the receiving model, and handle errors.
10. **Manage evolution:** run contract tests, version schemas, and coordinate deployment schedules.
11. **Monitor operations:** track outbox backlog, latency, retries, dead-letter queues, and consumer lag.

## Review Checklist

- [ ] Domain Events describe a fact that happened inside a bounded context.
- [ ] Commands and Events have distinct names and meanings.
- [ ] Domain Events contain only necessary internal facts.
- [ ] Consumers and publishing justification are identified.
- [ ] Only genuinely needed events are translated into Integration Events.
- [ ] Integration Events have schemas independent of producer entities/ORM.
- [ ] Payloads contain no sensitive or redundant data.
- [ ] Appropriate event ID, event type, version, and timestamps are present.
- [ ] Correlation/causation metadata exist when workflows require tracing.
- [ ] Mappings are tested and define rules for unknown values.
- [ ] Aggregate changes and outbox are written in the same transaction.
- [ ] Publishers can retry and consumers are idempotent.
- [ ] Strategies exist for ordering, dead-lettering, and malformed messages.
- [ ] Consumers translate events into the receiving bounded context's own model.
- [ ] Contract tests and versioning processes are in place.

## Conclusion

Domain Events and Integration Events both describe facts that have happened, yet serve two different boundaries. Domain Events belong to the internal model of a bounded context, allowing components to react without direct coupling. Integration Events are contracts published for external consumers, requiring stable payloads, versioning, and reliable delivery mechanisms. The application layer selects which events to publish and translates them into Published Language; Transactional Outbox keeps business changes and messages consistent; consumers handle duplicates, failures, and ordering safely. Keeping these two event types distinct allows the domain model to evolve freely while maintaining controlled integration.

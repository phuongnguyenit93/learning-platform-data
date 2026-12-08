# Event Contents: Identity, Necessary Data, and Immutability

In Domain-Driven Design (DDD), a **domain event** describes a meaningful business occurrence that has happened. For example: an order has been confirmed, a payment has been recorded, or a contract has expired. A good event helps readers understand what happened, which subject was affected, when it took place, and what data is needed to interpret it.

Designing event contents requires balancing multiple requirements. An event must have enough information for recipients to understand it without guessing; at the same time, it should not carry the entire object graph or unnecessary data. An event needs an identifier for tracing and deduplication, appropriate timing and versioning information, and must preserve its meaning once published. If an event has already happened and its data is later edited directly, history ceases to be trustworthy.

This lesson focuses on designing domain event payloads: event and aggregate identities, necessary business data, timing and ordering, tracing metadata, immutability, snapshots versus references, protecting sensitive data, as well as the differences between internal domain events and integration events published to other systems.

## 1. What Questions Should an Event Answer?

When reading an event, recipients need to understand at least:

- **What happened?** The event name must express a specific business occurrence, usually in the past tense.
- **Which object is involved?** It must identify which aggregate or business object originated the event.
- **When did it happen?** Business occurrence time differs from system recording or delivery time.
- **What data clarifies the occurrence?** The payload must contain the information needed to understand and handle the event.
- **How is the event identified and traced?** An event identifier is needed, and correlation, causation, or sequence may be required.
- **Is the payload's meaning stable?** Recipients need to know the schema/version and how to interpret the fields.

For example, `OrderConfirmed` has clearer meaning than `OrderUpdated`. However, the event name alone is not enough. If the event lacks `orderId`, recipients cannot tell which order was confirmed. If the event only has `orderId` while recipients need to know the confirmed total, they might have to query back and potentially read current data that has since changed.

An event typically has two groups of information:

1. **Business content (payload):** facts and values related to what happened.
2. **Metadata:** information for identity, timing, origin, correlation, versioning, and transport.

These two groups can be represented in the same object or separated into an envelope depending on the architecture. What matters is not arbitrarily mixing business data with transport details.

## 2. Naming Events After What Happened

An event name should express a business fact that has happened, usually using past tense or a phrase indicating an achieved state.

| Event Name | Meaning |
| --- | --- |
| `OrderPlaced` | An order has been placed |
| `OrderConfirmed` | An order has been confirmed |
| `OrderCancelled` | An order has been cancelled according to policy |
| `PaymentCaptured` | A payment has been successfully captured/recorded as defined by the context |
| `StockReserved` | Inventory has been reserved for a specific request |
| `ShipmentDispatched` | A shipment has been handed over for delivery |
| `ContractExpired` | A contract has expired due to term or conditions |

Do not use command names like `ConfirmOrder`, `CancelOrder`, or `ReserveStock` as event names. A command expresses intent or a request; an event describes an outcome that occurred. `ConfirmOrder` can be rejected, whereas `OrderConfirmed` is only emitted when the order has actually been confirmed.

### 2.1. Avoid Overly Generic Events

Names like `EntityChanged`, `OrderUpdated`, `StatusChanged`, or `DataSaved` usually do not explain the business occurrence. Recipients must read additional state or compare before/after data to guess the meaning.

If an order transitions from `DRAFT` to `CONFIRMED`, the event `OrderConfirmed` expresses the outcome more clearly than `OrderStatusChanged`. If multiple types of changes genuinely need to be distinguished, create corresponding meaningful events such as `OrderAddressChanged`, `OrderLineRemoved`, or `OrderCancelled`.

### 2.2. Do Not Turn Every Technical Change Into a Domain Event

Not every database save, cache update, or internal field modification is a domain event. A domain event must have meaning for the business or other parts of the model. An `OrderRowUpdated` event may merely be a persistence detail; `OrderConfirmed` is a business event.

## 3. Event Identifier (Event ID)

Every event should have a stable identifier so that exact event can be recognized across storage, transmission, retries, and processing. This identifier is commonly called `eventId`.

An Event ID is useful for:

- Identifying the event in logs, traces, and monitoring tools.
- Detecting when the same event is sent or received multiple times.
- Implementing idempotency mechanisms in consumers.
- Reconciling between the event store, outbox, broker, and receiving systems.
- Referencing the event during incident investigations.

Example:

```text
eventId = 9d1a5a0d-9f6b-4c9c-9c5a-2a4b9b8f1d11
eventType = OrderConfirmed
```

### 3.1. Event ID Differs From Aggregate ID

`eventId` identifies a single event occurrence. `aggregateId` identifies the aggregate to which the event belongs. One aggregate can emit many events over its lifecycle.

| Field | Answers the Question | Example |
| --- | --- | --- |
| `eventId` | Which specific event is this? | `EVT-9001` |
| `aggregateId` | Which aggregate does the event belong to? | `ORD-501` |
| `aggregateType` | What type of aggregate is it? | `Order` |
| `eventType` | What happened? | `OrderConfirmed` |

Do not use `orderId` as `eventId`, because an order can emit `OrderPlaced`, `OrderConfirmed`, `OrderCancelled`, and many other events. If the same ID is used for all of them, consumers cannot distinguish individual events.

### 3.2. Choosing How to Generate Event IDs

Common choices include UUID, ULID, or a system-generated identifier following custom rules. The choice depends on distribution requirements, sortability, uniqueness guarantees, and storage technology.

An Event ID should be generated once for a logical event and preserved when the event is resent. If a retry generates a new Event ID for the same occurrence, consumers cannot easily detect it as a duplicate delivery.

Do not treat the order derived from UUID or ULID as absolute business order. If ordering within an aggregate stream is needed, use an explicit sequence or version.

## 4. Aggregate Identity and Origin

An event usually needs to indicate which aggregate produced it. This information helps trace lifecycles, group events by object, and process them in the right order within an aggregate's scope.

An envelope may contain:

```json
{
  "eventId": "evt-9001",
  "eventType": "OrderConfirmed",
  "aggregateType": "Order",
  "aggregateId": "ORD-501",
  "aggregateVersion": 7
}
```

`aggregateId` should be an identifier belonging to the model that owns the event. When the event is published to another context, this identifier can serve as an external reference in the integration contract. Recipients should not assume that ID is an internal key of their own model.

### 4.1. Aggregate Version and Event Sequence

`aggregateVersion` usually represents the aggregate's version after a change. It is useful for detecting stale events, out-of-order events, or updates based on an outdated snapshot.

However, a single commit can emit multiple events. If two events are emitted from the same aggregate version, using only `aggregateVersion` may not distinguish their order. When unique ordering within a stream is required, `eventSequence` or `streamPosition` can be added.

Example:

| Event | Aggregate ID | Aggregate Version | Event Sequence |
| --- | --- | ---: | ---: |
| `OrderPlaced` | ORD-501 | 1 | 1 |
| `OrderLineAdded` | ORD-501 | 2 | 2 |
| `PromotionApplied` | ORD-501 | 3 | 3 |
| `OrderConfirmed` | ORD-501 | 4 | 4 |

If a change at version 4 emits two events, the sequence numbers might be 5 and 6 while both record version 4, depending on how the system defines version. The team should document the semantics explicitly rather than assuming every system uses version identically.

### 4.2. Source Context and Tenant

In systems with multiple bounded contexts, `source` or `producer` may be needed to indicate which context emitted the event, such as `sales` or `billing`. In multi-tenant systems, `tenantId` may be necessary to scope data and prevent cross-tenant processing.

Add these fields only when they are meaningful for contracts, security, or operations. Do not pass untrusted metadata from clients into events as if it were a trusted origin.

## 5. Business Data in the Payload

The payload should contain the facts and values necessary to understand the event's meaning. There is no fixed field list for every event; data depends on the question the event answers and how consumers need to use it.

For example, `OrderConfirmed` might need:

- `orderId`: which order was confirmed.
- `customerId` or buyer reference: the related party, if needed by consumers.
- `confirmedAt`: business time of confirmation.
- `total`: confirmed total amount, if needed downstream.
- `currency`: currency of the total amount.
- Required order lines or snapshot if consumers must act on the confirmed contents.

Another event like `OrderAddressChanged` might need `orderId`, the new address, and the change timestamp. If auditing is needed, it might include the old address or the requester. However, do not default to making every event contain full before-and-after data.

### 5.1. Payloads Should Be Sufficient to Interpret the Event

Try reading the payload without opening the producer's database. Can recipients understand:

- What happened?
- Which object was affected?
- What values were confirmed at that moment?
- Are there any conditions or context required for processing?

If essential information is missing, consumers may have to query back. Querying back is sometimes reasonable, but carries the risk of reading current state instead of the state at the time the event occurred.

For example, `OrderConfirmed` is emitted at 10:00 with a total of 500,000 VND. At 10:15, the order is adjusted or undergoes another change. A consumer processing the event at 10:20 and querying the current order might receive the new total, not the total confirmed at 10:00. If consumers need the historical figure, the event should carry a snapshot of the total at confirmation time.

### 5.2. Payloads Should Not Be a Copy of the Entire Aggregate

Do not serialize the entire `Order` entity graph into an event just because it is available in memory. Aggregates may contain internal data, lazy relationships, unrelated information, and persistence types. Sending the whole object graph couples the contract to internal structure, so even small changes can break consumers.

Instead, create an intentional payload with fields reflecting the event. A payload is a data contract, not an object dump.

### 5.3. Avoid Payloads That Are Too Sparse

Conversely, an event containing only `orderId` may force every consumer to call back to the producer. If the producer is unavailable or the state has already changed, consumers cannot process the event independently.

Balance between:

- Self-descriptiveness and independent processing capability of consumers.
- Payload size and transmission cost.
- Contract stability.
- Data ownership and security policies.
- Ability to evolve the producer's internal model.

## 6. Snapshot or Reference?

An important decision is whether an event should carry values as of the time of occurrence (snapshot) or only IDs for consumers to look up (reference).

A **snapshot** is a record of relevant values at the time the event occurred. A **reference** is an identifier or key for accessing an object at another source.

| Approach | Advantages | Risks or Costs |
| --- | --- | --- |
| Reference only | Small payload, reduces data duplication, producer retains data ownership | Consumers depend on query availability; may read new state instead of historical state |
| Snapshot | Consumers understand data as of event time; reduces callbacks | Larger payload, potential data duplication, requires schema management |
| Hybrid | Has IDs for tracing and snapshots of critical values | Must clearly define which fields are source of truth and which only serve the event |

For example, `OrderPlaced` may contain `orderId` along with a snapshot of product name, SKU, quantity, unit price, and agreed currency. The product name might later change in the catalog, but invoices or historical reports still need to know which item the customer ordered and at what price at placement time.

Conversely, if consumers only need to know that a customer profile was marked inactive and will subsequently fetch the latest data, an ID may suffice. The decision must be based on event semantics and consumer needs.

### 6.1. A Snapshot Is Not an Arbitrary Copy

Capture only the values needed to explain the event or fulfill the contract. Do not copy entire personal profiles, payment details, or internal data if consumers do not need them.

### 6.2. References Must Clarify Scope

A `customerId` might only make sense within the sales context. If the event is sent to another context, the contract must specify the source or type of ID. You can use `sourceCustomerId`, `buyerReference`, or a namespaced external reference to avoid confusion with the recipient's internal IDs.

## 7. Metadata: Timing, Correlation, and Origin

Metadata provides information for processing, tracing, and operating events. It is usually placed in an envelope outside the business payload.

### 7.1. Distinguishing Timestamps

Do not use a single `timestamp` field for all purposes without definition. You may need to distinguish:

- **`occurredAt`:** time when the business occurrence actually happened per the authoritative source.
- **`recordedAt`:** time when the producer recorded or persisted the event.
- **`publishedAt`:** time when the event was sent to the broker or integration channel.
- **`receivedAt`:** time when the consumer received the event.
- **`processedAt`:** time when the consumer finished processing.

These times can differ due to asynchronous processing, retries, historical data imports, or clock skew across systems. If the business requires precise timing, identify the authoritative time source and time zone rules.

Use a time format with time zone or UTC, such as ISO 8601 with offset or `Instant` in Java. Do not send a date-time string without time zone information and leave consumers to guess.

### 7.2. Correlation ID

`correlationId` links messages or events belonging to the same business flow or high-level request. For example, an order placement request may lead to order confirmation, stock reservation, payment, and shipping events. Correlation ID helps trace the entire chain.

Correlation ID does not have to be an event ID or aggregate ID. One correlation can span multiple aggregates and multiple events.

### 7.3. Causation ID

`causationId` indicates the command or event that directly caused the current event, if the system can determine it. It helps trace causal relationships in a processing chain.

For example, `StockReserved` can have a `causationId` pointing to the `ReserveStock` command or the message that triggered the reservation. If an event originates from a process without a specific message, how causation is recorded should be defined appropriately.

### 7.4. Actor or Initiator

In some domains, it is necessary to know who initiated the action: a customer, an employee, an automated system, or a service account. This information can belong in the payload if it is a critical business fact, or in metadata if it is only for auditing and tracing.

Do not put secret authentication credentials such as access tokens, passwords, or session credentials into events. If the acting principal must be recorded, store only an identifier or minimal role according to policy.

### 7.5. Schema Version and Event Type

`eventType` identifies the kind of event. `schemaVersion` or an equivalent versioning mechanism indicates which version the payload structure follows. Event name and schema version serve different roles: a single event type can evolve its schema across multiple versions if semantics remain compatible.

Do not rely solely on serialized Java class names as a long-term contract. Package or class names can change during refactoring even when business meaning does not change.

## 8. Example of an Event With Payload and Metadata

A JSON envelope can be designed as follows:

```json
{
  "eventId": "evt-9001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "source": "sales",
  "aggregate": {
    "type": "Order",
    "id": "ORD-501",
    "version": 4,
    "sequence": 4
  },
  "occurredAt": "2026-11-18T02:30:00Z",
  "recordedAt": "2026-11-18T02:30:00.120Z",
  "correlationId": "corr-771",
  "causationId": "cmd-441",
  "payload": {
    "orderId": "ORD-501",
    "buyerReference": "BUY-100",
    "confirmedTotal": {
      "amount": "1250000.00",
      "currency": "VND"
    },
    "lines": [
      {
        "sku": "SKU-01",
        "quantity": 2,
        "unitPrice": {
          "amount": "625000.00",
          "currency": "VND"
        }
      }
    ]
  }
}
```

This is an illustrative example. In real systems, the event envelope may be managed by a framework or messaging platform; some metadata may reside in message headers rather than the body. Timestamps, IDs, and payload fields must adhere to the actual contract.

Key points to note:

- `eventId` identifies the specific event.
- `aggregate.id` indicates the originating aggregate.
- `aggregate.version` and `sequence` support version/order checks according to defined semantics.
- `occurredAt` differs from `recordedAt`.
- `correlationId` and `causationId` enable flow tracing.
- `confirmedTotal` is a snapshot of the confirmed value at the time of the event.
- The payload does not contain full buyer details or the entire `Order` aggregate.

## 9. Event Immutability

A domain event describes a fact that has happened. Once recorded or published, event contents should not be modified to reflect a new state. If data needs to be adjusted, the system should record a new event representing the adjustment.

For example:

1. `OrderConfirmed` records that the order was confirmed with a total of 1,250,000 VND.
2. Later, a pricing calculation error is discovered and the business approves an adjustment.
3. The system records `OrderPriceAdjusted` or an appropriate adjustment event.

Do not edit the payload of `OrderConfirmed` to 1,200,000 VND as if the order had originally been confirmed at that price. Doing so falsifies history and prevents consumers that already processed the old event from knowing what changed.

### 9.1. Events Are Facts, Commands Are Requests

Commands can be rejected, modified, or expire before execution. An event is something that has happened. Therefore, an event should not be altered after publication to make it look like a new command.

### 9.2. Immutable Objects in Source Code

In Java, you can use `record` or immutable classes to represent events. Fields should be fully initialized and expose no setters. For collections, create an unmodifiable copy rather than merely declaring a `final` field holding a mutable list.

```java
public record OrderConfirmed(
        EventId eventId,
        OrderId orderId,
        BuyerId buyerId,
        Money confirmedTotal,
        Instant occurredAt,
        long aggregateVersion,
        List<ConfirmedOrderLine> lines
) implements DomainEvent {

    public OrderConfirmed {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(buyerId);
        Objects.requireNonNull(confirmedTotal);
        Objects.requireNonNull(occurredAt);
        lines = List.copyOf(lines);
    }
}

public record ConfirmedOrderLine(
        ProductId productId,
        int quantity,
        Money unitPrice
) {}
```

This is an illustrative example. `List.copyOf` protects the list structure from external modification, but the elements inside must also be immutable or properly copied. If `Money`, `ProductId`, or `ConfirmedOrderLine` were mutable types, the event could still be modified indirectly.

### 9.3. Correcting Mistakes With Compensating or Adjustment Events

Event immutability does not mean the system cannot correct errors. It means not rewriting recorded history. If an earlier fact was wrong or needs adjustment, record a new fact such as `PaymentReversed`, `InvoiceCorrected`, or `OrderPriceAdjusted`, depending on the business language.

Consumers can process the new event to update projections or current state. This preserves a sequence of events explaining why current state holds its value.

## 10. Event Immutability and Event Sourcing Are Not the Same Concept

Domain events are typically designed to be immutable even when the system does not use Event Sourcing.

- In a conventional model, domain events may be emitted after an aggregate changes to notify other parts of the application or contexts.
- In Event Sourcing, the event stream is stored as the primary data source to reconstruct aggregate state.

Therefore, using domain events does not mean the system must store every change in an event store or build the entire application around Event Sourcing. Events may exist only in memory, be saved to an outbox, or be published through a broker depending on requirements.

If Event Sourcing is used, requirements for schema evolution, replay, ordering, backward compatibility, and data protection become even more critical because historical events may be read back years later.

## 11. Internal Domain Events and Integration Events

These two concepts are related but should not be assumed to be identical.

A **domain event** expresses a meaningful occurrence within the model of one bounded context. It can use internal domain types and be handled within the same application.

An **integration event** is a contract published across boundaries for other contexts or systems to consume. It needs to be stable, have a clear schema, and avoid exposing unnecessary internal structure.

| Criterion | Domain Event | Integration Event |
| --- | --- | --- |
| Scope | Inside a domain model / bounded context | Across context or system boundaries |
| Purpose | Expresses business facts for the internal model | Notifies consumers of necessary facts |
| Language | Internal Ubiquitous Language | Agreed published language / contract |
| Structure | Can use internal domain types | Should have an independent, versioned schema |
| Stability | Can evolve alongside the internal model | Must consider consumer compatibility |
| Translation | Not necessarily required | May require mapping or an ACL at the boundary |

For example, the sales context has a domain event `OrderConfirmed`. When publishing to the warehouse, it may produce an integration event `SalesOrderConfirmationPublished` with the fields required by the warehouse contract. The two events are related but do not need the same name or payload.

### 11.1. Do Not Directly Publish Every Domain Event

Some internal events contain details meant for processing within the context that are meaningless or should not be exposed externally. The team should select which facts need to be shared and design separate integration contracts.

### 11.2. Do Not Let Consumers Depend on Internal Classes

External consumers should not have to import Java classes or domain packages from the producer. Contracts should be expressed using an independent schema or message format, with clear versioning rules and examples.

## 12. Choosing Payloads: Minimal Yet Meaningful

A good payload is neither the one with the fewest fields nor the one with the most fields. It is a payload containing enough information for recipients to understand and fulfill their responsibilities without overly depending on the producer's internal state.

Evaluate each field with these questions:

1. Which event does this field help identify or interpret?
2. Which consumers need it and for what purpose?
3. Does the value need to reflect the time of the event or can current state be queried?
4. Can the field change after the event occurs?
5. Can it be deterministically derived from other fields?
6. Does the field contain personal data, secrets, or sensitive information?
7. If this field is omitted, will consumers have to call back to the producer?
8. When the schema changes, how can this field be added, removed, or have its meaning altered?

### 12.1. Do Not Put the Entire Entity Graph Into the Payload

An event should not carry all relationships of an aggregate simply because a serializer can traverse the object graph. Doing so can:

- Create huge payloads.
- Expose unrelated information.
- Cause circular references or serialization errors.
- Couple external contracts to internal structures.
- Cause small entity changes to break consumers.
- Create duplicated data that is hard to keep synchronized.

Create a dedicated DTO/event payload with intentionally selected fields.

### 12.2. Avoid Undefined Fields

Fields like `status`, `type`, `value`, `data`, `timestamp`, or `description` are too generic without an explanatory schema. Use specific names such as `paymentStatus`, `currency`, `occurredAt`, or `cancellationReason`.

If a field has units, currency, or scope, make it explicit. `amount: 100` is insufficient if consumers do not know whether it means 100 VND, 100 USD, whole currency units, or minor units.

### 12.3. Do Not Use Floating-Point Numbers for Money

Money payloads should represent exact decimals or minor units along with currency and clear scaling rules. Avoid floating-point types like `double` for monetary values where rounding errors can occur. For example, `"amount": "1250000.00", "currency": "VND"` or an integer minor unit per an agreed contract.

## 13. Protecting Sensitive Data in Events

Events may be retained long-term and replicated across brokers, logs, data lakes, and multiple consumers. Consequently, data placed into an event can spread much further than data in the original aggregate.

Before adding a field, determine whether consumers genuinely need it. Do not put passwords, access tokens, session secrets, full card details, or authentication secrets into payloads.

For personal data such as email, phone number, address, or name, consider:

- Which consumer actually needs that field?
- Can a reference ID be used instead?
- Can a minimal snapshot be used instead of the full profile?
- How long is the data stored and retained?
- Who has permission to read events and logs?
- When a deletion or anonymization request arrives, how are copies in brokers, event stores, backups, and consumers handled?

If events contain personal data that must remain immutable for auditing, the team must design an appropriate policy from the start. Consider encrypting sensitive fields, storing data in a separate store with references, limiting retention, or implementing key-shredding/anonymization upon verified requests. No single technique solves all storage and data protection obligations.

## 14. Versioning and Event Schema Evolution

Consumers may be deployed independently and not updated simultaneously with producers. Therefore, payload changes must be managed as contract changes.

### 14.1. Typically Compatible Changes

In many schemas, adding an optional field with a clear default can be compatible with old consumers, though this depends on the format and validation rules. Producers also need to know how new consumers handle old events missing that field.

High-risk changes include:

- Renaming or removing a field used by consumers.
- Changing a data type or unit of measurement.
- Changing a field's meaning while keeping the same name.
- Changing enum values or removing old statuses.
- Turning a field from optional to required when historical events lack it.
- Changing event semantics while keeping the same `eventType`.

### 14.2. Adding a Schema Version

You can add `schemaVersion` or include a version in the schema name. The version should describe the payload structure and interpretation rules. Do not bump the version for internal changes that do not affect the contract; conversely, do not keep the old version when meaning changes incompatibly.

### 14.3. Consumers Must Tolerate Old Events

If consumers must read historical events, a strategy for older schemas is required: maintaining multiple readers, transforming via upcasters, migrating data, or preserving compatible contracts. Do not assume every message in a broker or event store was produced using the latest schema.

### 14.4. Event Types Stable With Business Language

Java class names can change packages or be refactored. The published event type should be a stable contract identifier, such as `sales.order-confirmed.v1`, instead of relying on a fully qualified class name. Specific naming conventions depend on the platform, but must follow a consistent rule.

## 15. Ordering, Duplicates, and Event Processing

Events can be delivered multiple times, arrive late, or arrive out of order, especially in distributed systems. Payloads and metadata must help consumers detect those situations.

### 15.1. Event Delivery Does Not Usually Guarantee Exactly-Once at Every Layer

Many brokers and integration systems provide delivery semantics such as at-most-once or at-least-once; some platforms offer near exactly-once mechanisms within certain scopes. However, end-to-end behavior also depends on databases, consumers, and external side effects.

Safe designs usually assume consumers can receive the same event multiple times and require idempotent handling. Consumers can store processed `eventId` values in an inbox or deduplication table within the same transaction that updates projections.

### 15.2. Checking Sequence or Version

If a consumer needs to apply an aggregate's events in order, it can check `aggregateId` along with sequence. An event with a sequence lower than the already-processed state may be a duplicate or late arrival; an event whose sequence jumps ahead may indicate a missing event.

Do not sort all events system-wide by timestamp and assume that represents causal order. Clocks across servers can skew and multiple aggregates operate concurrently. Ordering is typically guaranteed only within a defined stream or partition.

### 15.3. Event ID and Idempotency

Consumers can use `eventId` as a deduplication key. However, if a new business event is re-emitted with a new ID, deduplication by event ID will not recognize it as the same business request. Therefore, distinguish event identity from a command idempotency key or business key.

## 16. Creating and Publishing Events in an Application

In a typical DDD model, an aggregate can record domain events when business behavior succeeds. The application layer collects events and publishes them after the transaction persisting the aggregate commits according to the chosen mechanism.

An overview flow:

```text
Command
  |
  v
Application Service
  |
  v
Load Aggregate
  |
  v
Aggregate Root executes behavior
  |
  +--> validates invariant
  +--> changes state
  +--> records Domain Event
  |
  v
Repository saves aggregate
  |
  v
Commit transaction
  |
  v
Publish event / write Outbox
```

Do not publish events to a broker before business changes are confirmed if that could cause consumers to receive an event whose transaction subsequently rolls back. For systems needing high reliability, Transactional Outbox is commonly used to write aggregate changes and event records in the same database transaction; a separate publisher sends events afterward.

### 16.1. Example of Aggregate Recording Events

```java
public final class Order {
    private final OrderId id;
    private final List<DomainEvent> domainEvents = new ArrayList<>();
    private OrderStatus status;

    public void confirm(Money total, Instant occurredAt) {
        if (status != OrderStatus.SUBMITTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }

        status = OrderStatus.CONFIRMED;
        domainEvents.add(new OrderConfirmed(
                EventId.generate(),
                id,
                total,
                occurredAt
        ));
    }

    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }

    public void clearDomainEvents() {
        domainEvents.clear();
    }
}
```

This is a sketch. In real implementations, `occurredAt` can be supplied via a clock abstraction for testing; the event must snapshot the exact confirmed data; the event collection should only be cleared after the application layer has handled it reliably; and publishing must be coordinated with the transaction/outbox.

## 17. Java Example: Separating Event Payload From Metadata Envelope

One way to organize this is to let domain events contain business data and use an envelope when storing or transmitting events:

```java
public interface DomainEvent {}

public record OrderConfirmed(
        OrderId orderId,
        Money confirmedTotal,
        Instant confirmedAt
) implements DomainEvent {}

public record EventEnvelope<T>(
        EventId eventId,
        String eventType,
        int schemaVersion,
        String source,
        String aggregateType,
        String aggregateId,
        long aggregateVersion,
        String correlationId,
        String causationId,
        Instant recordedAt,
        T payload
) {}
```

Here `OrderConfirmed` expresses the business fact. `EventEnvelope` adds information for identity, tracing, and transport. When the event is translated into an integration event, an adapter can map it to another contract DTO instead of sending domain classes directly.

It is not necessary to create these exact two classes in every project. Some frameworks manage metadata using message headers; some event stores have a separate stream position. Keep the semantic distinctions clear even when storage mechanisms differ.

## 18. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Using aggregate ID as event ID | Cannot distinguish multiple events from the same aggregate | Generate a separate event ID for each logical event |
| Having only an ID without necessary payload | Consumers must query back and may read current state at the wrong point in time | Add snapshots for necessary historical values |
| Serializing the entire aggregate | Data exposure, large payloads, and contracts coupled to internal structure | Design a dedicated payload matching event meaning |
| Using `Updated` or `Changed` names for all events | Consumers do not understand which change occurred | Name events specifically after business facts |
| Modifying old events when data changes | History loses trustworthiness | Record new adjustment or compensating events |
| Using an undefined `timestamp` | Consumers confuse occurrence time with send/receive time | Distinguish `occurredAt`, `recordedAt`, `publishedAt` |
| Using aggregate version as event sequence in all cases | Cannot distinguish multiple events within the same commit | Define sequence/stream position if needed |
| Publishing internal domain events directly to all consumers | External contracts depend on internal model | Create appropriate integration events and schemas |
| Putting unnecessary sensitive data into events | Data spreads to brokers, logs, and many copies | Minimize payloads and define retention/access |
| Not managing schema evolution | Old consumers fail when producer changes payload | Versioning, contract tests, and compatibility strategies |
| Assuming events are delivered strictly once | Side effects are duplicated on retries | Use event ID, inbox/deduplication, and idempotent processing |
| Publishing events before transaction commit | Consumers see facts for rolled-back changes | Use after-commit or transactional outbox |

## 19. Process for Designing Event Payloads

When creating a new domain event, a team can follow these steps.

### Step 1: Identify the Business Fact

Write one sentence describing what happened. Confirm with domain experts that the occurrence is meaningful and has a clear trigger point.

### Step 2: Identify the Source Aggregate

Clarify which aggregate or domain object owns the behavior that creates the event. Identify its type and ID. If the event originates from a process not belonging to a single aggregate, specify the source context and appropriate subject.

### Step 3: Identify Consumers and Purpose

List which parts of the application or other contexts need the event. For each consumer, determine what it needs to know to fulfill its responsibility.

### Step 4: Select Payload Data

Choose fields sufficient to interpret the fact and support consumers. Decide which fields need snapshots, which need only references, and which should not be published.

### Step 5: Add Identity and Metadata

Determine event ID, aggregate ID/type, business time, version or sequence if needed, source, correlation, and causation. Distinguish business metadata from transport metadata.

### Step 6: Ensure Immutability

Use immutable data types, provide no setters, and protect nested collections. When adjustments occur, create a new event instead of editing recorded facts.

### Step 7: Define Domain/Integration Event Boundaries

If the event crosses bounded contexts, define a separate published contract when needed. Do not let external consumers depend on internal classes or object graphs.

### Step 8: Review Security and Retention

Check personal data, secrets, access permissions, storage locations, and retention periods. Add only data needed for the identified purpose.

### Step 9: Manage Schema and Delivery

Define versioning, compatibility, required ordering, idempotency, and reliable publishing mechanisms. Test consumers with old events, duplicate events, and late events if those scenarios can happen.

## 20. Practical Principles

When designing domain event contents, teams should remember:

- **Describe a specific fact.** Event names express what happened, not a request to act.
- **Identify each event individually.** Event ID differs from aggregate ID, command ID, and correlation ID.
- **Specify origin and scope.** Aggregate type/ID and source context help interpret the event within the right model.
- **Choose payloads intentionally.** Enough information to understand the fact without serializing the entire aggregate.
- **Decide between snapshot and reference.** Use snapshots when preserving meaning at occurrence time; use references when querying current state is appropriate.
- **Distinguish timestamps.** `occurredAt` is not synonymous with `recordedAt`, `publishedAt`, or `receivedAt`.
- **Define versions and ordering.** Aggregate version and event sequence can have different semantics.
- **Keep events immutable.** Fix errors with adjustment or compensating events, not by rewriting history.
- **Separate domain events and integration events when needed.** External contracts must be stable and independent of internal structure.
- **Protect sensitive data.** Events can be replicated and retained long-term across many systems.
- **Design idempotent consumers.** Events may be resent or arrive late.
- **Publish after changes are confirmed.** Use after-commit or outbox to avoid emitting facts from rolled-back transactions.

An event payload is part of the model and communication contract. When identity, business data, timing, metadata, and schema are clearly designed, events can be interpreted accurately, traced across components, and handled safely even when systems operate asynchronously. Immutability preserves the meaning of history, while snapshots/references and versioning help balance self-descriptiveness, evolvability, and data ownership.

## 21. Self-Check Questions

1. What questions should a domain event answer so recipients accurately understand what happened?
2. Why is `OrderConfirmed` usually clearer in meaning than `OrderUpdated`?
3. Distinguish `eventId`, `aggregateId`, `commandId`, and `correlationId`.
4. Why might aggregate version not be enough to determine the order of multiple events emitted in the same commit?
5. What data should a payload contain so consumers do not have to query current state at the wrong point in time?
6. When should snapshots be used, and when are references sufficient?
7. Why should you not serialize an entire aggregate into an event?
8. Distinguish `occurredAt`, `recordedAt`, `publishedAt`, and `receivedAt`.
9. What does event immutability mean? How do you record an adjustment without modifying an old event?
10. How does a domain event differ from an integration event in scope and stability requirements?
11. Why are event IDs and idempotent consumers important when messages can be delivered multiple times?
12. Design a payload for `PaymentCaptured`, specifying event ID, aggregate/source identity, timing, correlation, snapshot data, and information that should not be included in the payload.

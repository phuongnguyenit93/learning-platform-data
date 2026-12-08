# Recording Events From Aggregates Without Depending on Transport Mechanisms

In Domain-Driven Design (DDD), a **Domain Event** describes a business occurrence that has happened and is meaningful to the domain model, such as `OrderConfirmed`, `PaymentReceived`, or `InventoryReserved`. An Aggregate is the place that knows whether an action is valid, so it is usually the place where an event is recorded after business behavior succeeds.

However, the Aggregate should not know whether the event will be sent via Kafka, RabbitMQ, HTTP, or another mechanism. It only needs to record the business fact using an immutable event object. Application and Infrastructure are responsible for collecting, storing, and transporting events according to the system's strategy.

This separation keeps the domain model independent, easy to test, and decoupled from message broker vendors. At the same time, the team can choose an event-publishing approach matching consistency requirements: in-process handling, publishing after transaction commit, or using a Transactional Outbox to avoid losing events when the application fails.

## 1. What Is a Domain Event?

A Domain Event is a record of something meaningful in the business that has happened. Event names typically use past tense because they describe a fact, not a request to perform an action.

Examples:

| Command or Requested Action | Domain Event After Success |
| --- | --- |
| `PlaceOrder` | `OrderPlaced` |
| `ConfirmOrder` | `OrderConfirmed` |
| `CancelOrder` | `OrderCancelled` |
| `ReceivePayment` | `PaymentReceived` |
| `ReserveInventory` | `InventoryReserved` |
| `DispatchShipment` | `ShipmentDispatched` |

A command expresses intent: someone wants the system to do something. A Domain Event expresses an outcome: an occurrence has been confirmed as having happened. A command can be rejected, in which case the corresponding success event is not recorded.

### 1.1. Events Must Have Business Meaning

Not every technical change is a Domain Event. For instance, `DatabaseRowUpdated`, `HttpRequestReceived`, or `JpaEntityFlushed` are usually implementation details. Events like `OrderConfirmed` or `CreditApplicationRejected` express outcomes that domain experts care about.

An event can be used to:

- Notify other parts of the same Bounded Context that something happened.
- Trigger a subsequent business process.
- Update read models or reports.
- Record business history.
- Produce integration data to notify other Bounded Contexts or systems.

### 1.2. Domain Events Differ From Messages and Integration Events

These concepts are related but not synonymous:

| Concept | Meaning | Scope |
| --- | --- | --- |
| Domain Event | A business fact that occurred within the domain model. | Inside a Bounded Context. |
| Integration Event | An event contract published for other systems or Bounded Contexts to consume. | Across integration boundaries. |
| Message | A unit of data sent over a messaging mechanism. | Depends on protocol or platform. |
| Command | A request for a party to perform an action. | Sent to the component responsible for handling it. |

A Domain Event can be translated into an Integration Event, though not every internal event needs to be published externally. When integrating, map to a public contract with managed semantics and versioning rather than letting internal Domain structure dictate external protocols.

## 2. Why Should Aggregates Record Events?

The Aggregate Root is responsible for protecting invariants within the Aggregate boundary. It knows the current state, state transition conditions, and when an action truly succeeds. Therefore, it is the right place to record events describing action outcomes.

For example, when `order.confirm()` is called:

1. Order checks whether the order is in a state that allows confirmation.
2. Order checks business conditions such as having valid order lines.
3. If valid, Order transitions to the confirmed state.
4. Order records `OrderConfirmed`.

If conditions are not satisfied, the action is rejected and `OrderConfirmed` is not recorded.

Placing event recording inside the Aggregate ensures events accurately reflect state confirmed by the model. If the Application Service creates events manually before or after calling setters, different flows may forget to emit events or emit them even when changes are invalid.

### 2.1. Aggregates Record Facts, Not Send Events

An Aggregate can instantiate an `OrderConfirmed` object and store it in an internal event list. The Aggregate does not need to know:

- Which broker is used.
- What the topic, queue, or routing key is.
- Whether the event is encoded in JSON, Avro, or another format.
- Server addresses or credentials.
- How retries or dead-lettering are handled.
- Whether events are sent synchronously or asynchronously.

These details belong to Application, Infrastructure, or integration mechanisms. The Aggregate only expresses that a business occurrence has happened.

### 2.2. Record Only After Valid Behavior

Do not record an event before business conditions are checked and state is successfully changed. For example:

~~~java
public void confirm() {
    requireDraft();
    if (lines.isEmpty()) {
        throw new IllegalStateException("An empty order cannot be confirmed");
    }

    status = OrderStatus.CONFIRMED;
    raise(new OrderConfirmed(id, clock.instant()));
}
~~~

In the example, `raise(...)` only adds the event to an internal list. It does not send messages externally. If the action is rejected before changing state, no success event is recorded.

## 3. Transport-Independent Event Model

A Domain Event is typically an immutable object containing sufficient data to express what happened. It does not need to inherit from a message broker class or carry framework annotations.

### 3.1. Defining the Domain Event Contract

You can start with a marker interface:

~~~java
public interface DomainEvent {
}
~~~

Then define a concrete event:

~~~java
import java.time.Instant;
import java.util.Objects;

public record OrderConfirmed(
        OrderId orderId,
        Instant occurredAt
) implements DomainEvent {
    public OrderConfirmed {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

`OrderConfirmed` contains no Kafka key, exchange, queue, JSON envelope, or URL. Those details do not belong to the business fact the event aims to express.

### 3.2. Selecting Event Data

The payload should be sufficient for consumers to understand the occurrence without arbitrarily accessing internal Aggregate state. Commonly needed data:

- Identifier of the related Aggregate.
- Business values confirmed at the time the event occurred.
- Business timestamp if meaningful.
- Identifiers of related objects when needed.

For instance, `OrderConfirmed` might only need `OrderId` and confirmation time if consumers can query additional data through an appropriate contract. If consumers need prices or quantities as of confirmation time, the event can carry a snapshot of those values.

Do not include the entire Aggregate in the payload. Doing so creates tight coupling to internal structure, increases message size, and makes model evolution harder to keep compatible.

### 3.3. Events Should Be Immutable

An event describes a fact that has occurred, so its data should not be modified after creation. Java records are a good fit for many simple payloads. If an event contains collections, create unmodifiable copies:

~~~java
public record OrderPlaced(
        OrderId orderId,
        List<OrderLineSnapshot> lines,
        Instant occurredAt
) implements DomainEvent {
    public OrderPlaced {
        lines = List.copyOf(lines);
    }
}
~~~

Elements inside collections should also be immutable Value Objects. An unmodifiable list holding mutable objects can still allow event contents to change unintentionally.

### 3.4. Distinguishing Business Time From Transport Time

An event can have a business timestamp `occurredAt`; a message envelope when sent can have `publishedAt` or `receivedAt`. These timestamps are different:

- `occurredAt`: when the business occurrence happened.
- `publishedAt`: when the system emitted the message to the transport channel.
- `receivedAt`: when the consumer received the message.

Do not use message send time in place of business time if time-based analysis or event ordering is needed.

## 4. Aggregates Record Events in Memory

A common pattern is for the Aggregate Root to keep a list of newly raised Domain Events while processing a command. This list is temporary state used by the Unit of Work or Application to collect events; it is not long-term business data of the Aggregate.

### 4.1. Base Aggregate Root Class

~~~java
import java.util.ArrayList;
import java.util.List;

public abstract class AggregateRoot {
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    protected final void raise(DomainEvent event) {
        domainEvents.add(event);
    }

    public final List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }

    public final void clearDomainEvents() {
        domainEvents.clear();
    }
}
~~~

The `raise` method is protected so only behavior within the Aggregate or subclasses can record events. `domainEvents()` returns a read-only snapshot, preventing callers from arbitrarily adding or removing events.

`clearDomainEvents()` is a technical operation for the Unit of Work or Application to clear the list after successful handling. Do not call it too early before events are safely persisted or handed over; if the transaction fails, ensure events are not lost from the processing flow.

In a codebase, the clear method can be replaced with a controlled pull-and-clear API. Whichever option is chosen, the lifecycle of the event list must be clearly defined.

### 4.2. Aggregate Raising Events

~~~java
import java.time.Clock;
import java.util.Objects;

public final class Order extends AggregateRoot {
    private final OrderId id;
    private final Clock clock;
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(OrderId id, Clock clock) {
        this.id = Objects.requireNonNull(id);
        this.clock = Objects.requireNonNull(clock);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }

        status = OrderStatus.CONFIRMED;
        raise(new OrderConfirmed(id, clock.instant()));
    }

    public OrderId id() {
        return id;
    }
}
~~~

Clock is injected so behavior can be tested with a fixed time. In a concrete model, obtaining time can be performed in Application and an `Instant` passed into behavior; that approach also keeps Domain from creating global dependencies itself.

The key point is that `Order` only calls `raise`. It does not know who will receive `OrderConfirmed` or where the event will be stored.

### 4.3. When Rehydrating Aggregates

When the Repository restores an Aggregate from current database state, the pending Domain Events list should normally start empty. Reconstructing state from saved data does not mean the business action just happened again.

For example, loading an order already in `CONFIRMED` state must not automatically re-emit `OrderConfirmed`. Events are only recorded when confirmation behavior is actually executed. Pay attention to this in constructors, mappers, and ORM lifecycle callbacks.

## 5. Flow From Aggregate Behavior to Event Consumers

A typical processing flow:

1. Presentation receives a command and calls the Application Service.
2. Application loads the Aggregate via the Repository.
3. Application invokes behavior on the Aggregate.
4. Aggregate checks rules, updates state, and records a Domain Event.
5. Application or Unit of Work collects pending events.
6. Aggregate and event records are saved according to the chosen consistency strategy.
7. After data is committed, a dispatcher or publisher forwards events to handlers or integration channels.

~~~mermaid
sequenceDiagram
    actor User as User
    participant App as Application Service
    participant Repo as Repository
    participant Agg as Aggregate Root
    participant UoW as Unit of Work
    participant Bus as Event Dispatcher
    participant Handler as Event Handler
    User->>App: Command
    App->>Repo: load Aggregate
    Repo-->>App: Aggregate
    App->>Agg: invoke business behavior
    Agg->>Agg: check invariants and change state
    Agg->>Agg: record Domain Event
    App->>UoW: save Aggregate and events
    UoW->>Repo: persist Aggregate
    UoW->>UoW: commit transaction
    UoW-->>Bus: hand over events after commit
    Bus->>Handler: dispatch event
~~~

The diagram illustrates responsibility boundaries. The Aggregate decides which events happened; Application/Unit of Work manages when to collect and save; Dispatcher or Infrastructure decides how to transport.

## 6. Publishing Events After Transaction Commit

A straightforward implementation is to save the Aggregate in a transaction, then dispatch events once the transaction commits successfully. This avoids a consumer receiving `OrderConfirmed` when the transaction saving the Order later rolls back.

Conceptual example:

~~~java
public void confirm(OrderId orderId) {
    transaction.execute(() -> {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFound(orderId));

        order.confirm();
        List<DomainEvent> events = order.domainEvents();
        orders.save(order);

        transaction.afterCommit(() -> {
            eventDispatcher.dispatch(events);
            order.clearDomainEvents();
        });
    });
}
~~~

This is pseudocode because transaction and callback APIs are framework-dependent. It demonstrates the desired order: only dispatch after commit and clear the list after the callback handles it. If the transaction rolls back, the Unit of Work should discard the modified Aggregate instance instead of reusing it as persisted state; the events are not considered committed.

### 6.1. Why Not Publish Before Commit?

If messages are sent before the database commits:

- Consumers may process events while Aggregate data does not yet exist.
- The transaction may roll back even though the message was already sent.
- Other systems may take action based on an occurrence that was never persisted successfully.

Therefore, publishing before commit can create inconsistent state between data and messages.

### 6.2. Publishing After Commit Still Has a Risk Window

Publishing after commit solves sending before data is persisted, yet a time gap still exists between commit and publish:

1. Database commits successfully.
2. Process stops before the publisher sends the message.
3. Aggregate has been saved, but the event is not emitted.

If the event plays a critical role in business workflows or integration, a plain after-commit callback is not enough to guarantee no events are lost.

## 7. Transactional Outbox: Saving Events in the Same Transaction

**Transactional Outbox** is an implementation pattern that synchronizes persisting Aggregate changes with recording outbound messages. Within the same database transaction:

- Repository saves the Aggregate.
- Outbox Repository saves the event record to be published.
- The transaction commits both or rolls back both.

A separate process reads the Outbox, sends messages to the broker or target system, and marks records as processed. As a result, if the application stops after commit, the Outbox record remains so the dispatcher can send it once back online.

~~~mermaid
flowchart TD
    A[Application invokes Aggregate behavior] --> B[Aggregate records Domain Event]
    B --> C[Begin database transaction]
    C --> D[Save Aggregate]
    D --> E[Map Domain Event to Outbox Message]
    E --> F[Save Outbox Message]
    F --> G{Commit succeeded?}
    G -->|No| H[Rollback both Aggregate and Outbox]
    G -->|Yes| I[Outbox Dispatcher reads unsent records]
    I --> J[Publish to broker or endpoint]
    J --> K[Mark as sent]
~~~

### 7.1. Outbox Does Not Belong to the Aggregate

Outbox is an Infrastructure persistence and transport mechanism. Aggregates should not have an `outboxMessages` property or call `outboxRepository.save(...)`. They only record Domain Events. Application/Unit of Work collects events, maps them to Outbox records, and saves them in the same transaction as the Aggregate.

### 7.2. Example Outbox Table

An Outbox record may contain:

| Field | Meaning |
| --- | --- |
| message_id | Unique identifier of the message. |
| event_type | Type of event or Integration Event. |
| aggregate_id | Aggregate that emitted the event. |
| occurred_at | Business time when the occurrence happened. |
| payload | Mapped data to be sent. |
| created_at | Time when the Outbox record was written. |
| published_at | Time when sent successfully, if applicable. |
| status | Pending, processing, or sent status. |

Specific formats depend on infrastructure. Do not put these transport fields into Domain Events if they do not belong to business semantics.

### 7.3. Dispatcher and Redelivery Handling

The dispatcher can:

- Read unsent records in batches.
- Lock or claim ownership to avoid multiple workers unintentionally sending at once.
- Send messages to the broker or endpoint.
- Mark as sent after receiving acknowledgement.
- Retry on transient failures.
- Route persistent failures to a separate handling workflow for operations investigation.

Outbox typically provides at-least-once delivery, not automatic exactly-once guarantees across all systems. If the dispatcher sends successfully but crashes before marking the record, it may resend it. Thus consumers need idempotent handling via message ID or an appropriate business key.

### 7.4. Event Ordering

If event ordering matters, determine the ordering scope, such as by Aggregate ID. Aggregate version or sequence can be used to detect order, combined with partition keys and appropriate Outbox reading strategies. Do not assume a broker or multiple workers will preserve global order unless the system is configured and designed for it.

## 8. Mapping Domain Events to Integration Events

Domain Events reflect the internal model. Integration Events are contracts published to other parties. The two types may carry similar data without having to share the same structure.

Internal example:

~~~java
public record OrderConfirmed(
        OrderId orderId,
        Instant occurredAt,
        Money total
) implements DomainEvent {}
~~~

The integration contract might be:

~~~json
{
  "eventId": "evt-01JABC",
  "eventType": "sales.order-confirmed.v1",
  "aggregateId": "ord-1042",
  "occurredAt": "2026-11-18T03:00:00Z",
  "data": {
    "orderId": "ord-1042",
    "totalAmount": "1250000",
    "currency": "VND"
  }
}
~~~

The JSON example above is an integration envelope, not a type that the Aggregate needs to know about. An adapter maps Domain Events to Integration Events, managing contract names, versions, and serialization.

This separation allows:

- Changing internal structure without forcing consumers to change.
- Publishing only events permitted to be shared.
- Adding or removing fields according to compatibility policies.
- Hiding sensitive data or internal details.
- Managing contract versions independently of Domain code.

Do not publish every Domain Event automatically. Identify which events are meaningful externally and who owns the integration contract.

## 9. Domain Events and Event Sourcing Are Not the Same Concept

Domain Events can be used in an application storing current state with an ORM or relational database. Aggregates record events for other parts to react to; Repositories still persist current Aggregate state.

**Event Sourcing** is a persistence strategy in which the event stream is the primary data source for reconstructing Aggregate state. Every change is persisted as an event in an Event Store, and state is computed by replaying events.

| Criterion | Domain Events in a Conventional Model | Event Sourcing |
| --- | --- | --- |
| Primary data source | Current Aggregate state in database. | Stored stream of events. |
| Purpose of events | Notifying occurrences and supporting coordination. | Source data for reconstructing state. |
| Repository | Loads and saves Aggregate state. | Loads event history and appends new events. |
| Replay | Not necessarily needed to load Aggregate. | Typically replays to reconstruct state. |

Event Sourcing does not need to be adopted merely because the system has Domain Events. Events can be recorded and published from Aggregates within an architecture storing current state.

## 10. Handling Multiple Events and Multiple Aggregates

One business behavior can record multiple Domain Events if multiple occurrences genuinely happened. However, do not raise events merely to reflect individual property assignments.

For example, completing a delivery may generate `ShipmentDelivered`; if business policy simultaneously completes the order, Order can record `OrderCompleted`. The two events belong to two different Aggregates and can be produced within a coordinated workflow.

Application needs to determine:

- Which Aggregate owns each event.
- Which changes reside in the same transaction.
- Which events are written to the Outbox in the same transaction.
- Which consumers process them and what idempotency is needed.
- If a step fails, whether there is a compensating action or pending state.

Do not let one Aggregate directly mutate the internal state of another Aggregate. Each Root protects its own invariants; Application or a Process Manager coordinates steps between them.

## 11. Testing Event Recording

Testing Domain Events at the Aggregate level should verify that events accurately reflect business behavior.

Scenarios to verify:

- Valid behavior updates state and records the expected event.
- Rejected behavior does not record a success event.
- The payload has the right identifiers and business data at occurrence time.
- Events are immutable and the returned collection cannot be modified by callers.
- Reloading an Aggregate from saved state does not re-emit old events.
- Processing a command once does not accidentally collect or emit the same event twice.

Concise JUnit example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void confirmRecordsOrderConfirmed() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-18T03:00:00Z"),
                ZoneOffset.UTC
        );
        Order order = Order.draft(new OrderId("ORD-1"), clock);

        order.addLine(new OrderLine(new ProductId("SKU-1"), 1));
        order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(1, order.domainEvents().size());
        assertInstanceOf(OrderConfirmed.class, order.domainEvents().getFirst());
    }

    @Test
    void invalidConfirmationDoesNotRecordEvent() {
        Clock clock = Clock.systemUTC();
        Order order = Order.draft(new OrderId("ORD-2"), clock);

        assertThrows(IllegalStateException.class, order::confirm);
        assertTrue(order.domainEvents().isEmpty());
    }
}
~~~

This is an illustrative example; types `Order`, `OrderId`, `OrderLine`, `ProductId`, `OrderStatus`, and `OrderConfirmed` are assumed to be defined. `List.getFirst()` requires Java 21 or later; for earlier versions, `get(0)` can be used.

Testing the dispatcher and Outbox belongs to separate infrastructure tests. They should verify that messages are sent after commit, retried on failure, not marked as successful before sending, and that consumers can handle duplicate messages.

## 12. Common Mistakes

### 12.1. Aggregate Calling the Event Bus Directly

If an Entity calls `eventBus.publish(...)`, the domain model depends on the transport mechanism. When switching brokers or wanting to test independently, the team must modify or mock infrastructure inside the Entity. Let Aggregates only record Domain Events.

### 12.2. Application Creating Events Even When Behavior Fails

If Application publishes `OrderConfirmed` before calling `order.confirm()`, the event may be emitted even when the Aggregate rejects the action. Let the Root record events after confirming valid changes.

### 12.3. Publishing Messages Before Transaction Commit

Consumers may see an event whose data changes subsequently roll back. Use after-commit callbacks or an Outbox depending on the required level of guarantee.

### 12.4. Using Only After-Commit Callbacks for Critical Events

The process can crash after commit but before publishing. If event loss is unacceptable, write to an Outbox in the same transaction and use a dispatcher to resend.

### 12.5. Assuming Outbox Guarantees Exactly-Once

The dispatcher can send successfully and then fail before marking the record. Consumers need idempotency and duplicate-detection mechanisms.

### 12.6. Putting the Entire Aggregate in the Payload

Large payloads tightly coupled to internal structure make contracts hard to evolve. Include only the data needed to understand the event or execute the next action.

### 12.7. Using Technical Names Instead of Business Names

`OrderTableUpdated` does not state which business event happened. Use names like `OrderConfirmed` or `OrderCancelled` when that is what was confirmed.

### 12.8. Re-Emitting Events When Rehydrating Aggregates

Mappers or constructors might accidentally invoke business behavior while loading data, causing old events to be recorded again. Rehydration must restore state without simulating a new command.

### 12.9. Confusing Domain Events With Event Sourcing

Having Domain Events does not require storing the entire event history as the primary data source. Choose Event Sourcing when requirements for history, auditability, state reconstruction, and operational complexity truly align.

## 13. Process for Designing and Emitting Events

You can apply the following steps:

1. **Identify the business occurrence:** describe what happened using past-tense language.
2. **Identify the Aggregate owning the behavior:** find the Root responsible for checking conditions and changing state.
3. **Design the payload:** choose identifiers, business data, and needed timestamps.
4. **Record after behavior succeeds:** the Aggregate creates an immutable event object and stores it in a temporary list.
5. **Collect in Application/Unit of Work:** take a snapshot of events recorded during the use case.
6. **Persist changes with a consistency strategy:** use after-commit when a risk window is acceptable; use Outbox when durable guarantees are needed.
7. **Map integration contracts:** publish only events that need to be shared, without exposing internal structure.
8. **Transport and handle:** dispatcher sends messages; consumers process idempotently with appropriate retries.
9. **Test and observe:** test domain behavior, transactions, Outbox, ordering, and delivery failures.

~~~mermaid
flowchart TD
    A[Command arrives at Application] --> B[Application loads Aggregate]
    B --> C[Aggregate executes behavior]
    C --> D{Behavior valid?}
    D -->|No| E[Reject, do not record success event]
    D -->|Yes| F[Aggregate records Domain Event]
    F --> G[Application/Unit of Work collects]
    G --> H[Save Aggregate and Outbox in same transaction]
    H --> I{Commit succeeded?}
    I -->|No| J[Rollback]
    I -->|Yes| K[Dispatcher sends message]
    K --> L[Consumer handles idempotently]
~~~

## 14. Checklist for Transport-Independent Event Recording

- [ ] Events describe a business fact that has happened.
- [ ] Event names use past tense and Bounded Context terminology.
- [ ] The Aggregate owning the behavior records events after valid actions.
- [ ] Aggregates do not depend on Event Bus, broker, HTTP, or serializers.
- [ ] Payloads are immutable and contain only necessary business data.
- [ ] Business time is distinguished from publish/receive time.
- [ ] Temporary event lists have a clear lifecycle.
- [ ] Reloading Aggregates does not re-record old events.
- [ ] Application/Unit of Work collects events after behavior executes.
- [ ] It is decided whether to publish after commit or use a Transactional Outbox.
- [ ] Consumers handle duplicate messages and retries.
- [ ] Domain Events are mapped to Integration Events when sharing externally.
- [ ] Integration contracts are versioned and do not expose internal models.
- [ ] Tests cover success, failure, transactions, and transport.

## 15. Conclusion

Recording events from Aggregates without depending on transport mechanisms keeps the domain model focused on business facts. The Aggregate enforces rules, transitions state, and records immutable Domain Events after behavior succeeds. It does not know which broker sends the event or how it is serialized.

Application and Unit of Work collect events; Infrastructure decides how to store and transport them. After-commit callbacks may suffice when a small risk of message loss is acceptable, whereas Transactional Outbox fits when Aggregate changes and publishing intent must be persisted atomically. Consumers still need idempotency because delivery can repeat. By clearly separating Domain Events, Integration Events, and Messages, the system maintains an independent domain model while supporting reliable coordination across components.

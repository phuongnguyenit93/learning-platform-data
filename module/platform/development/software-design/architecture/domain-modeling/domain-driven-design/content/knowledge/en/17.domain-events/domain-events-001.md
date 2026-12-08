# Domain Event: A Meaningful Event Within a Context

## Why Model Domain Events?

In business operations, certain things happen that other parties need to know about and may have to react to: a customer has placed an order, a payment has been authorized, goods have been dispatched, or a contract has expired. This is not merely changing a column in a database. Each occurrence carries meaning for how the business operates, produces new information, and sometimes triggers a next step.

Domain-Driven Design (DDD) calls such occurrences **Domain Events**. A Domain Event describes something of business significance that has actually happened within a domain or bounded context. Event names are typically in the past tense, such as `OrderPlaced`, `PaymentAuthorized`, or `ShipmentDispatched`, because they record an established fact.

Domain Events help the model express important changes clearly, decouple where an occurrence originates from where reactions are needed, and establish a shared language between domain experts and the development team. When used appropriately, they enable components to collaborate without knowing too much about each other's internal structure.

After this lesson, learners can:

- Explain Domain Events and identify meaningful events within a bounded context.
- Name events according to what has happened, using business language.
- Distinguish Domain Events from commands, queries, integration events, notifications, and audit logs.
- Determine the minimum data required in an event and how to keep events immutable.
- Model where events are raised, collected, and handled within an application.
- Understand when to publish events, transaction boundaries, and the role of the Transactional Outbox.

## What Is a Domain Event?

**A Domain Event is something that has happened that domain experts care about within a specific context.** It expresses a domain fact, usually tied to a state change or an accepted business decision.

Examples in an e-commerce system:

- `OrderPlaced`: an order has been placed.
- `OrderCancelled`: an order has been cancelled.
- `PaymentAuthorized`: a payment has been authorized.
- `InventoryReserved`: inventory has been reserved for a request.
- `ShipmentDispatched`: a shipment has been handed over to the carrier.
- `RefundIssued`: a refund has been issued.

These names do not describe a request to be performed in the future. They assert that the occurrence has completed according to the definition of the originating domain. If a payment request has just been sent out but the payment gateway has not returned a result yet, an appropriate event might be `PaymentAuthorizationRequested` or a command, depending on how it is modeled. `PaymentAuthorized` should not be raised before receiving confirmation that the payment was actually authorized.

### Events Must Have Meaning Within a Context

A word can carry different meanings across bounded contexts. For example:

- In Order Management, `OrderPlaced` may mean the customer has submitted the order and it meets acceptance conditions.
- In Fulfillment, the related event may be `FulfillmentRequested`, meaning the order preparation process has been requested.
- In Payment, `PaymentAuthorized` means an amount has been approved by the payment provider according to their protocol.

Do not use a generic event name like `StatusChanged` for every change if consumers need to understand what happened. Event names should reflect the language and boundary of the originating context. If contexts need to communicate, publish an integration contract that is meaningful to the recipient.

### Events Record Facts, Not Commands

Comparison:

| Expression | Meaning | Example |
|---|---|---|
| Command | Requests an action that can be accepted or rejected | `PlaceOrder`, `AuthorizePayment` |
| Domain Event | Records what has happened | `OrderPlaced`, `PaymentAuthorized` |
| Query | Requests to read data, without intending to change state | `GetOrderDetails`, `FindAvailableStock` |

Commands typically use imperative verbs. Domain Events typically use past tense. Queries express the information to be read. Distinguishing these three types helps avoid having a single message mean "do this" while simultaneously assuming it has already been completed.

## When Is Something Worth Modeling as a Domain Event?

Not every attribute change requires creating an event. A change is usually worth representing as a Domain Event when:

- It marks a business milestone that experts can name and verify.
- It changes meaningful state or rights/obligations.
- It serves as input for a subsequent decision or action.
- Another department or process needs to know that the event occurred.
- The business needs traceability, reconciliation, or an explanation for an outcome.

For example, changing whitespace in an internal notes field probably does not need a Domain Event. A customer changing the shipping address after an order has been confirmed may be an important event because it affects the delivery process and must be validated against policy.

Ask domain experts:

- What happened that we need to name?
- Who cares about it?
- Does the occurrence change state, rights, obligations, or decisions?
- What exactly does another department need to know and when?
- If the event did not happen, would the next process differ?

If the business meaning of an event cannot be explained, it may just be a technical detail or a data change that does not need to be published.

## Characteristics of a Good Domain Event

### Event Names Describe What Happened

Names should be clear, specific, and use the shared language of the context. Typically, the name indicates the subject and the outcome:

- Good: `OrderPlaced`, `InvoiceIssued`, `CustomerRegistered`.
- Vague: `OrderUpdated`, `ProcessCompleted`, `DataChanged`.
- Command-like: `PlaceOrder`, `SendInvoice`, `UpdateCustomer`.

A general name like `OrderUpdated` can still be useful if the domain genuinely cares about any change to an order as a concept. However, if consumers must know whether the order was placed, cancelled, or had its address changed, specialized events express that better.

### Immutable Events

A Domain Event is a record of something that has happened. Once created, the event's data should not be modified to reflect a new state. If information later changes, raise a new event—such as `OrderAddressChanged`—rather than mutating the payload of a previously emitted `OrderPlaced` event.

Immutability helps readers understand history and allows multiple consumers to process the same fact without altering its meaning. In Java, records and immutable value objects are appropriate representations; for collections, make defensive copies rather than retaining mutable references.

### Enough Data to Understand and Process the Event

An event typically needs some of the following information, depending on the use case:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier of the occurrence, supporting traceability and deduplication |
| `occurredAt` | Timestamp when the event occurred according to system convention |
| `aggregateId` | Identifier of the aggregate that raised the event |
| `aggregateVersion` or `sequence` | Order or version of the change, if needed |
| Business data | Values that recipients need to understand the event or process further |
| `correlationId` | Links the event to a larger process or request |
| `causationId` | Indicates which command or event directly led to this event |

Not every Domain Event needs every field. An internal event may only need the aggregate ID, timestamp, and domain data. Metadata for messaging, observability, or tracing can be added in an envelope or at the infrastructure layer. Avoid putting every technical field into the domain model if it carries no meaning for the domain.

### Do Not Send the Entire Aggregate in the Payload

Do not put the entire `Order`, `Customer` object, or object graph into the event payload. Doing so couples recipients to internal structure, may accidentally expose unnecessary data, and causes model changes to break consumers.

Instead, send only the necessary data. For example, `OrderPlaced` might contain `orderId`, `customerId`, placement time, finalized total amount, and order lines as a minimal snapshot if downstream processes need them. If a consumer needs the latest information about the customer or product, it can query by ID through an appropriate contract.

## Example: Modeling OrderPlaced in Java

### Defining the Domain Event Type

You can define a common interface for domain events:

```java
// DomainEvent.java
import java.time.Instant;
import java.util.UUID;

public interface DomainEvent {
    UUID eventId();
    Instant occurredAt();
}
```

This interface provides basic metadata. Each concrete event adds the required domain data.

```java
// OrderPlaced.java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt,
        BigDecimal totalAmount,
        String currency,
        List<PlacedOrderLine> lines
) implements DomainEvent {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(currency, "currency");
        lines = List.copyOf(lines);
    }
}

// PlacedOrderLine.java
public record PlacedOrderLine(
        UUID productId,
        String productName,
        BigDecimal quantity,
        BigDecimal agreedUnitPrice
) {}
```

In Java, each top-level `public` type is placed in its own correspondingly named file. The filename comments in the example indicate how to separate the types when adding them to a project.

`OrderPlaced` contains a minimal snapshot of the order lines so consumers can continue processing without receiving the entire aggregate. In a real system, `Money`, `Quantity`, or types with explicit units should be used in the domain model; the example above uses `BigDecimal` and a separate currency code to keep the illustration concise. Precision, units of measure, and rounding policies must be defined according to the business rules.

Records do not automatically make all nested data immutable. `List.copyOf` creates an unmodifiable list, but the elements inside must also be immutable value objects. If the payload contains a mutable object, anyone holding a reference can still alter the event's contents.

### Aggregate Raises Events When Behavior Succeeds

An aggregate should not send messages to a broker or make HTTP calls itself. It changes state according to business rules and records Domain Events in memory for the orchestration layer to collect afterward.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class Order {
    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines;
    private final List<DomainEvent> domainEvents = new ArrayList<>();
    private OrderStatus status;

    public Order(UUID id, UUID customerId, List<OrderLine> lines) {
        this.id = java.util.Objects.requireNonNull(id, "id");
        this.customerId = java.util.Objects.requireNonNull(customerId, "customerId");
        this.lines = new ArrayList<>(java.util.Objects.requireNonNull(lines, "lines"));
        this.status = OrderStatus.DRAFT;
    }

    public void place(Instant now) {
        java.util.Objects.requireNonNull(now, "now");
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be placed");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order needs at least one line");
        }

        String currency = currencyCode();
        if (lines.stream().anyMatch(line -> !currency.equals(line.currencyCode()))) {
            throw new IllegalStateException("All order lines must use the same currency");
        }
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                id,
                customerId,
                now,
                totalAmount(),
                currency,
                lines.stream().map(OrderLine::toPlacedSnapshot).toList()
        );
        status = OrderStatus.PLACED;
        domainEvents.add(event);
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> pending = List.copyOf(domainEvents);
        domainEvents.clear();
        return pending;
    }

    private java.math.BigDecimal totalAmount() {
        // Calculated according to domain pricing and rounding rules.
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(java.math.BigDecimal.ZERO, java.math.BigDecimal::add);
    }

    private String currencyCode() {
        // Example assumes all order lines use the same currency.
        return lines.get(0).currencyCode();
    }
}
```

This is illustrative code, assuming the order lines are valid and use the same currency. In a real model, `Order` should verify currency compatibility and compute totals using a `Money` value object. A `Clock` can be used in the application layer to supply `Instant`, making time-based testing easier. The `pullDomainEvents()` method should have its access scope restricted architecturally so that only the orchestration layer can retrieve and clear pending events.

The key point is that the event is only added after the behavior passes validation and the domain state has changed. If `place()` fails because the order has no lines, `OrderPlaced` must not be raised. If the order has already been placed, repeated calls must not create another order-placed event outside of a defined idempotency policy.

### Collecting and Handling in the Application Layer

The Application Service orchestrates loading the aggregate, invoking behavior, saving changes, and publishing events. A simple in-process flow can be written as follows:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = orderRepository.get(command.orderId());

    order.place(clock.instant());
    List<DomainEvent> events = order.pullDomainEvents();

    orderRepository.save(order);
    domainEventDispatcher.publishAfterCommit(events);
}
```

`publishAfterCommit` is an illustrative name for a post-commit dispatching mechanism; it is not a standard Spring or Java API. If implemented using a transaction callback, ensure that events are only passed to handlers after the transaction commits successfully. If reliability across process failures is required, use a Transactional Outbox instead of holding callbacks only in memory.

## Domain Events, Integration Events, and Related Concepts

### Domain Events and Integration Events

A Domain Event typically represents an occurrence within the model of a single bounded context. An Integration Event is a contract published so that other contexts or systems can consume it. A Domain Event may be translated into an Integration Event, but the two types do not have to be identical.

For example:

- Internal Domain Event: `OrderPlaced`, containing value objects and detailed data fitting the Order Management model.
- Integration Event: `SalesOrderAcceptedV1`, containing a stable schema that Inventory, Billing, or partners can understand.

Reasons for separation:

- The internal model can change without forcing all consumers to change with it.
- The Integration Event publishes only data allowed to be shared and needed by recipients.
- Internal events can be renamed, restructured, or merged when creating an integration contract.
- Versioning and compatibility are managed at the publishing boundary.

```mermaid
flowchart LR
    A[Order Aggregate] --> B[Domain Event: OrderPlaced]
    B --> C[Domain Event Handler]
    C --> D[Mapping / Contract]
    D --> E[Integration Event: SalesOrderAcceptedV1]
    E --> F[Message Broker]
    F --> G[Inventory Context]
    F --> H[Billing Context]
```

The diagram shows one common implementation approach. Some systems may directly publish a domain event designed as an integration contract; that still requires clear management of boundaries, data, versioning, and ownership.

### Domain Events and Notifications

Notifications are typically messages aimed at users or communication channels, such as an email saying "Your order has been confirmed." A Domain Event is a fact within the domain model, not email content or a UI alert.

A handler can receive `OrderPlaced` and then create a request to send an email or push notification. Notification content can be personalized, localized, or resent according to policy without changing the meaning of the Domain Event.

### Domain Events and Audit Logs

An Audit Log records who performed which action, when, and on what data for traceability or auditing purposes. A Domain Event records a business-significant occurrence. The two may share metadata such as actor and timestamp, but their purpose and schema are not the same.

For example, an employee opening an order details page might generate an audit record for access, without necessarily creating a Domain Event. When an employee cancels an order and the cancellation behavior is accepted, `OrderCancelled` is a Domain Event; the audit log might simultaneously record the employee's account, IP address, or session details per security policy.

### Domain Events and Event Sourcing

Domain Events can be used in an application that stores current state in a relational database. The aggregate changes state, raises events, and the repository persists that state. This usage is not Event Sourcing.

In Event Sourcing, the event stream is the primary data source; current state is reconstructed by applying events in order. Event Sourcing requires managing schemas, versioning, replay, snapshots, projections, and sensitive data policies. Simply needing to notify another part of the system that something happened is not a sufficient reason to choose Event Sourcing.

## Handling Domain Events

### What Does a Handler Do?

A Domain Event Handler reacts to an event and performs follow-up work. For example, `OrderPlaced` may lead to:

- Updating a read model so a list view displays the new order.
- Creating a stock reservation request in Inventory.
- Initiating a payment workflow.
- Recording information needed for reporting or analytics.
- Creating a request to send a customer notification.

Handlers should have narrow, clear responsibilities. If a single handler reserves stock, collects payment, sends emails, updates reports, and calls multiple external systems, error handling and retries become hard to control. You can split them into separate handlers or use a process manager to coordinate long-running workflows.

### Synchronous and Asynchronous Handling

| Processing Style | Characteristics | When Appropriate |
|---|---|---|
| Synchronous in-process | Handler is invoked immediately within the same application flow | Local, fast rules or reactions that need immediate results and share the same transaction boundary |
| Asynchronous via queue/broker | Event is stored/sent for consumers to process later | Cross-context integration, long-running tasks, load decoupling, or when eventual consistency is acceptable |
| Outbox relay | Event is written in the same transaction, then a separate process publishes the message | When avoiding event loss if the application or broker fails |

Do not default to making every handler asynchronous. Synchronous handling can be simple when processing locally and needing the same transaction. However, if a handler calls external systems or has long-running side effects, keeping the transaction open while waiting can cause long locks and increase risk. When splitting asynchronously, you must accept and model the time window during which data is not yet consistent.

### Do Not Let Handlers Arbitrarily Mutate Aggregates in Reverse

A handler can load another aggregate and invoke its behavior through a repository in an appropriate use case. However, you should not use object references or directly update the data of the aggregate that raised the event to bypass ownership boundaries.

For example, an `OrderPlaced` handler can send a `ReserveStock` command to Inventory. The Inventory aggregate checks available stock itself and raises `InventoryReserved` or `StockReservationRejected`. Order Management receives the outcome and updates the order workflow according to policy. This clarifies that placing an order and reserving stock are two decisions belonging to two distinct business responsibilities.

## Publishing Timing: Only Emit Events for Committed Changes

### The Problem With Publishing Before Commit

Suppose the application publishes `OrderPlaced` to a broker and then the transaction saving the order rolls back. A consumer could receive an event stating the order was placed while the order does not exist in the database. Conversely, if saving the order succeeds but the application crashes before sending the event, the state has changed yet consumers are never notified.

Therefore, the relationship between the transaction writing the aggregate and publishing the event must be clearly defined.

### Post-Commit Within the Same Process

For internal handlers and simple requirements, you can register a callback after the transaction commits. This ensures handlers do not run before the transaction succeeds, but in-memory callbacks can be lost if the process stops right after commit. It does not inherently provide durable message delivery guarantees.

### Transactional Outbox

The Transactional Outbox persists an event record in the same transaction as the aggregate change:

1. The application invokes domain behavior; the aggregate creates a Domain Event.
2. The repository saves the aggregate state and the outbox record in the same transaction.
3. The transaction commits; both the state and the outbox record exist together.
4. A relay reads the outbox and sends an Integration Event to the broker.
5. The relay marks it as sent or persists publishing progress, according to system design.

```mermaid
sequenceDiagram
    participant App as Application Service
    participant DB as Database
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    App->>DB: BEGIN
    App->>DB: UPDATE Order
    App->>DB: INSERT Outbox Event
    App->>DB: COMMIT
    Relay->>DB: Read unsent outbox records
    Relay->>Broker: Publish Integration Event
    Broker-->>Relay: Ack
    Relay->>DB: Mark as sent
```

The outbox closes the gap between DB commit and message sending by ensuring the event to be published is durably stored alongside the change. The relay can still send duplicates if the broker received the message but the relay failed before marking it complete. Thus, consumers need idempotency; do not expect messaging systems to always deliver strictly once in an absolute sense.

### Idempotency and Event Ordering

Consumers can receive the same event multiple times due to retries, redelivery, or relay recovery. Use `eventId` or a business key to detect already-processed events. Recording that an event was processed and updating consumer state should occur in the same transaction if they belong to the same data store.

If ordering matters, include `aggregateVersion`, a sequence, or an appropriate partition key to identify the order of changes for the same aggregate. Do not assume messages from multiple producers or partitions always arrive in global order. Consumers must decide how to handle late, duplicate, or out-of-order events.

## Designing Event Payloads and Versioning

### Small, Meaningful Payloads

Payloads should contain only the information necessary for consumer purposes. Consider:

- Using IDs to identify the aggregate or related objects.
- Sending snapshots when consumers need values as of the time the event occurred.
- Not sending personal data or secrets if consumers do not need them.
- Using clear data types and units; avoiding unitless numeric fields or ambiguous values.
- Not exposing Java classes, table names, or internal ORM structures in published contracts.

### Versioning

Once an Integration Event is already used by consumers, schema changes must be managed. Strategies may include:

- Adding optional fields with explicit defaults, ensuring older consumers can ignore them.
- Publishing a new version such as `SalesOrderAcceptedV2` when meaning or structure changes incompatibly.
- Maintaining a mapping between internal Domain Events and Integration Events so the internal model is not locked to the published schema.
- Having a transition period, monitoring consumers, and planning deprecation of old versions.

Do not change the meaning of an existing field while keeping the same name and version. Changing meaning can be more dangerous than changing structure because consumers still parse it successfully but misinterpret it.

## Discovering Domain Events With Event Storming

**Event Storming** is a workshop technique that helps a team explore business processes by placing important events in chronological order. The team starts with the question "What happened?" and writes events using past-tense names. Then the team adds commands, actors, policies, external systems, and related aggregates.

A simple flow might be:

```mermaid
flowchart LR
    Customer[Customer] --> C1[Place Order]
    C1 --> E1((Order Placed))
    E1 --> P1[Policy: request stock reservation]
    P1 --> C2[Reserve Stock]
    C2 --> E2((Inventory Reserved))
    E2 --> C3[Request Payment]
    C3 --> E3((Payment Authorized))
```

This is an illustrative diagram to start discussion. In practice, stock reservation and payment may occur in a different order, may fail, or may require a compensation flow. Add branches such as `StockReservationRejected`, `PaymentDeclined`, and `OrderCancelled`, and identify who is responsible for each decision.

During a workshop, you should:

1. Invite domain experts, operations staff, and developers together.
2. Start with events that happened, not with screens or database tables.
3. Arrange events chronologically and mark points of debate.
4. Ask which command led to the event, who executed it, and what conditions applied.
5. Identify policies that react to events and aggregates responsible for enforcing rules.
6. Note exceptions, late events, integration points, and bounded context boundaries.

Event Storming is a means of discovery and discussion, not proof that every sticky note must become a class or message in the system. The team needs to verify meaning, frequency, and responsibility before designing.

## Common Mistakes

| Mistake | Consequence | How to Correct |
|---|---|---|
| Naming events like commands | Recipients do not know whether the action succeeded | Use past-tense names describing what happened |
| Raising events for every field change | Noise and coupling to technical details | Model only occurrences with business significance |
| Using `StatusChanged` for all cases | Consumers must infer meaning from the payload | Name events after specific business outcomes |
| Sending the entire aggregate in the payload | Exposes data and locks consumers to internal models | Send minimal data and intentional snapshots |
| Modifying payload of an already-emitted event | History is no longer immutable | Emit a new event when subsequent changes happen |
| Publishing before transaction commit | Consumers may process events for rolled-back data | Publish after commit or use an outbox |
| Assuming post-commit callbacks guarantee no event loss | Process may stop after commit before callback runs | Use an outbox when durable publishing is required |
| Assuming the broker delivers only once | Handlers may execute duplicate side effects | Make consumers idempotent by event ID or business key |
| Treating Domain Events and Integration Events as identical | Internal model gets locked into external contracts | Map and manage schemas at the integration boundary |
| Using Event Sourcing just for history | Increases operational and versioning complexity | Use regular events with history/audit tables if sufficient |
| Putting an entire long-running process inside one handler | Hard to retry, observe, and compensate | Split handlers or use a Process Manager/Saga |

## Domain Event Design Checklist

Before introducing an event into the model, verify:

- [ ] The event describes something that has happened and is meaningful to domain experts.
- [ ] The event name uses the language of the bounded context and does not sound like a command.
- [ ] The event is created only after valid domain behavior and actual state change.
- [ ] The payload is sufficient to understand the event without containing the entire aggregate or unnecessary data.
- [ ] Values in the payload are immutable or safely copied.
- [ ] Event ID, timestamp, and metadata needed for tracing are defined.
- [ ] Internal Domain Events are distinguished from published Integration Events.
- [ ] Handlers, responsibilities, and error handling are defined.
- [ ] Publishing timing aligns with transaction boundaries.
- [ ] An outbox is considered when durable event publishing is required.
- [ ] Consumers handle duplicates safely and have an ordering strategy when needed.
- [ ] Integration schemas have versioning and compatibility rules.
- [ ] Events are discovered and verified with real business examples.

## Conclusion

A Domain Event records a meaningful occurrence that has happened within a bounded context. Its name should express a fact in business language; its payload should be immutable, meaningful, and not expose internal structure. Aggregates raise events when valid behavior changes state, while the application layer orchestrates persistence and publishing. When events cross context boundaries, a stable Integration Event contract is needed; when preventing message loss after commit is required, the Transactional Outbox and idempotent consumers make coordination more reliable.

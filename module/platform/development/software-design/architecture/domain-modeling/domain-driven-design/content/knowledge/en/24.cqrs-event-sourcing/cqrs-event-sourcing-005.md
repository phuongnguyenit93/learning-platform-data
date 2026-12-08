# Distinguishing Event Sourcing from Domain Events and Audit Logs

In Domain-Driven Design (DDD), **Domain Event**, **Event Sourcing**, and **Audit Log** can all record what happened, yet they solve different problems. A Domain Event describes a business-meaningful fact; Event Sourcing is a way to persist an object's state as a sequence of immutable events; an Audit Log records an activity trail to answer who did what, when, from where, and with what outcome.

An application can emit Domain Events while still persisting current state in regular CRUD records. An application using Event Sourcing can use business events to rebuild Aggregates, yet still need a separate Audit Log for accesses, administrative actions, and rejected attempts. Do not treat these three concepts as three names for the same mechanism.

## 1. Three Concepts Answer Three Different Questions

| Concept | Primary Question | Role |
| --- | --- | --- |
| Domain Event | What business fact occurred? | Expresses a fact in the domain language and may trigger downstream processing |
| Event Sourcing | Which events formed the current state? | Stores a sequence of events as the primary data source to rebuild state |
| Audit Log | Who performed or attempted what action, when, and with what result? | Traceability, investigation, control, and meeting audit requirements |

Example in an order system:

- Domain Event: the order was confirmed, an order line was added, or the order was cancelled.
- Event Sourcing: sequentially storing the events that mutate the Order Aggregate so the order's state can be reconstructed at a point in time.
- Audit Log: recording which user requested order cancellation, which channel the operation came from, which permissions were checked, and whether the request was accepted or denied.

A business event can be an input to Event Sourcing, yet not every Domain Event has to be stored in an event store. An Audit Log can also record an action related to a Domain Event, though it has a different purpose and structure.

## 2. Domain Events Are Business Facts That Occurred

A Domain Event represents a meaningful occurrence within a Bounded Context. Event names usually express what happened, such as:

- OrderSubmitted
- OrderConfirmed
- PaymentAuthorized
- InventoryReserved
- ShipmentDispatched
- CustomerCreditLimitChanged

Events typically carry the target identifier, necessary business facts, and occurrence timestamp. They can be emitted in a regular CRUD system after a change commits successfully.

For example, an application uses JPA to save Order into an orders table. After a successful update, the application can publish OrderConfirmed so Fulfillment creates a preparation request. That application is using Domain Events and possibly a transactional outbox, yet it is not Event Sourcing if Order state is still stored directly as a current record and is not rebuilt from an event stream.

Domain Events allow parts of a system to react to business facts without directly calling each other. However, published events do not automatically become the authoritative data source to restore the entire Aggregate.

## 3. Event Sourcing Is a Way to Store State

With CRUD storage, an application typically writes the new state into a record:

~~~text
orders
------------------------------------------------
order_id | status     | total_amount | version
O-1001   | CONFIRMED  | 1250000      | 4
~~~

After an update, old values of status or total_amount may be overwritten unless the system stores separate history.

With Event Sourcing, the system stores the events that changed the Aggregate in order:

~~~text
Order stream: O-1001
------------------------------------------------
1  OrderCreated
2  OrderLineAdded
3  OrderLineQuantityChanged
4  OrderConfirmed
~~~

Current state is constructed by applying events sequentially. The event stream is the primary data source; current-state tables or read models, if any, are merely projections that can be recreated from the stream.

The essence of Event Sourcing is not "saving events", but **persisting state changes as events and using them to reconstruct state**.

## 4. Event Sourcing Does Not Mean Emitting Domain Events

The following two implementations differ:

**CRUD Application with Domain Events**

1. Load Order from the table.
2. Invoke confirm behavior.
3. Update the Order record.
4. Save OrderConfirmed in an outbox or publish after commit.
5. Consumers receive the event for follow-up processing.

**Event Sourcing Application**

1. Load events from the Order stream.
2. Reconstruct the current Aggregate by replaying them.
3. Invoke confirm behavior.
4. The Aggregate produces OrderConfirmed if the action is valid.
5. Append the event to the stream with expected version.
6. Update projections or publish the event to consumers.

In a CRUD application, the record's state is the primary data source. In an Event Sourcing application, the event stream is the primary data source and current state is derived from the stream.

Therefore:

- Having Domain Events does not prove a system uses Event Sourcing.
- Using Event Sourcing usually requires events to carry enough information to rebuild state.
- Integration Events published externally can differ from internal events stored in the stream.
- An Event Sourcing system can still produce read models, audit logs, and integration messages separately.

## 5. What Does an Event Store Persist?

An Event Store persists events belonging to an Aggregate's stream or an entity managed by history. An event record typically needs:

| Field | Meaning |
| --- | --- |
| stream_id / aggregate_id | Identifier of the stream or Aggregate |
| stream_version | Position or version of the event in the stream |
| event_id | Unique identifier of the event |
| event_type | Event type |
| event_version | Schema version of the event type |
| payload | Facts needed to apply the event |
| occurred_at | Business timestamp when it occurred |
| recorded_at | Timestamp when the event was written to the store |
| metadata | Correlation, causation, actor, or appropriate tracing information |

Logical structure example:

~~~json
{
  "streamId": "order-O-1001",
  "streamVersion": 4,
  "eventId": "evt-8c91",
  "eventType": "OrderConfirmed",
  "eventVersion": 1,
  "occurredAt": "2026-11-18T03:00:00Z",
  "payload": {
    "orderId": "O-1001",
    "customerId": "C-72",
    "totalAmount": "1250000",
    "currency": "VND"
  },
  "metadata": {
    "correlationId": "cmd-31a0",
    "actorId": "user-42"
  }
}
~~~

This is an illustrative format; concrete event stores may organize payloads, metadata, and indexes differently. Do not put all personal information or sensitive data into events just to make replay convenient.

## 6. Rebuilding an Aggregate via Event Replay

When Order needs to be loaded, the application fetches events in the stream in exact order and applies them to a new Aggregate. Event-application functions must produce deterministic results based on the event and prior state.

Event examples:

~~~java
public sealed interface OrderEvent
    permits OrderCreated, OrderLineAdded, OrderConfirmed {
}

public record OrderCreated(
    OrderId orderId,
    CustomerId customerId
) implements OrderEvent {}

public record OrderLineAdded(
    OrderLineId lineId,
    Sku sku,
    int quantity,
    Money unitPrice
) implements OrderEvent {}

public record OrderConfirmed(
    Instant occurredAt
) implements OrderEvent {}
~~~

The Aggregate can apply them as follows:

~~~java
public final class Order {
    private OrderId id;
    private CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;

    public static Order rehydrate(List<OrderEvent> history) {
        Order order = new Order();
        for (OrderEvent event : history) {
            order.apply(event);
        }
        return order;
    }

    private void apply(OrderEvent event) {
        switch (event) {
            case OrderCreated e -> {
                id = e.orderId();
                customerId = e.customerId();
                status = OrderStatus.DRAFT;
            }
            case OrderLineAdded e ->
                lines.add(new OrderLine(
                    e.lineId(), e.sku(), e.quantity(), e.unitPrice()
                ));
            case OrderConfirmed e ->
                status = OrderStatus.CONFIRMED;
        }
    }
}
~~~

This example uses pattern matching in switch, requiring Java 21 or later. This is a simplified illustration: real code must verify ordering, missing data, unsupported events, and invariants during reconstruction. The apply method used for replay typically only applies already-accepted events; it does not replace business methods such as confirm(), which validate conditions and decide whether to create an event.

The decision process usually has two parts:

1. Business behavior inspects current state and creates new events if valid.
2. The apply function applies created events or events read from the store to update in-memory state.

Separating these two responsibilities prevents replay from accidentally re-running side effects such as sending emails, calling payments, or reading system time.

## 7. Event Streams Have Order and Concurrency Control

Events within the same stream need a deterministic order. Increasing versions identify which state has been recorded and detect two commands concurrently modifying an Aggregate from the same version.

Example:

| Transaction | Version Read | Append Operation | Result |
| --- | ---: | --- | --- |
| A | 7 | Append OrderConfirmed with expected version 7 | Succeeds, new version 8 |
| B | 7 | Append OrderLineAdded with expected version 7 | Conflict because stream is already at version 8 |

Transaction B must reload the stream, reconstruct the Aggregate, and evaluate the command against the new state. Do not append events based on an old snapshot just to avoid conflicts.

Expected version protects order within one stream. It does not automatically establish a global order across different Aggregates. If a workflow depends on multiple streams, correlation/causation metadata and dedicated coordination mechanisms are required.

## 8. Snapshots Speed Up Loading Without Replacing the Event Stream

An Aggregate with hundreds of thousands of events will take time to replay if every load reads from the beginning. A snapshot stores the built state at a given version to reduce the number of events that must be applied.

Example:

~~~text
Stream version 1 ... 5000
          |
          v
Snapshot at version 5000
          |
          v
On reload: read snapshot + replay events 5001 ... current version
~~~

A snapshot is derived data. The event stream remains the primary historical source. If a snapshot is corrupted or incompatible, the system can recreate it from the event stream, provided the events and conversion logic remain available.

Snapshots must record their corresponding version and structural schema version. Do not re-apply events already included in the snapshot, as doing so will double-apply state changes.

## 9. Domain Events, Event-Sourced Events, and Integration Events

These terms can appear similar yet should be distinguished by purpose:

| Type | Goal | Characteristics |
| --- | --- | --- |
| Domain Event | Express a meaningful fact in the domain model | Uses bounded context language; can exist in CRUD systems |
| Event-Sourced Event | Persist changes needed to reconstruct an Aggregate | Primary historical data of a stream; must be replayable |
| Integration Event | Publish information to other contexts or systems | External contract; must be stable and compatible |

An event like OrderConfirmed can be both a Domain Event and an Event-Sourced Event. However, an event store may require internal facts for replay that external consumers should not know. An adapter can translate it into an Integration Event with a smaller, more stable payload.

Do not let consumers access the internal event store directly simply because they want notifications. Publish integration contracts via a broker/API and manage their versions separately.

## 10. Audit Logs Trace Who, Did What, and What Resulted

An Audit Log focuses on traceability and control. It typically answers:

- Who performed the action or submitted the request?
- Which action was requested?
- Which object or resource was affected?
- When and from which channel did the action occur?
- Was the result success, denied, or failed?
- Which permissions or reasons were involved in the decision?

Example audit record:

~~~json
{
  "auditId": "aud-4102",
  "actorId": "employee-17",
  "action": "ORDER_CANCEL_REQUESTED",
  "resourceType": "Order",
  "resourceId": "O-1001",
  "occurredAt": "2026-11-18T03:05:00Z",
  "channel": "ADMIN_PORTAL",
  "outcome": "DENIED",
  "reasonCode": "ORDER_ALREADY_DISPATCHED",
  "correlationId": "req-91c2"
}
~~~

Audit Logs can record denied actions or read-only actions, whereas Domain Events normally record business facts that occurred. For instance, a user attempting to access a customer profile and being denied is an important audit event; it is not necessarily a Domain Event of Customer Management.

Audit Logs can also record who approved a change. The Domain Event PriceAdjustmentApproved describes the business fact; the audit record can capture the approver's identity, role, login session, and authorization check result.

## 11. Event Stores Do Not Automatically Replace Audit Logs

An event stream might contain actorId or correlationId, yet usually does not record every activity requiring auditing. For example:

- A user opens an order view screen without changing the Aggregate.
- An update request is rejected before creating an event.
- An administrator modifies access permissions.
- A sensitive data query is executed.
- A system process runs maintenance or replay operations.

These activities may require audit records even though they do not alter Aggregate state.

Conversely, Event Sourcing must record every meaningful state change to the Aggregate, including changes generated by automated systems or background processes. An Audit Log may lack sufficient facts or an appropriate structure for state replay.

Do not rely on an event store as the sole audit log if auditing requirements call for tracking reads, denied actions, actor identities, or permission changes. Equally, do not use an audit log as the source to rebuild Aggregates if it was not designed for that purpose.

## 12. Comparing Event Stores and Audit Logs

| Criterion | Event Store | Audit Log |
| --- | --- | --- |
| Primary goal | Reconstruct business state | Trace and audit activities |
| Content | Events representing state changes | Actor, action, resource, outcome, reason, and metadata |
| Unit of organization | Streams per Aggregate or entity | Logs by actor, resource, time, or system scope |
| Ordering | Order within a stream is critical | Timestamps and trace chains matter; does not necessarily form a state stream |
| Replay | Can rebuild Aggregates from scratch | Usually not used to rebuild Aggregates |
| Denied actions | Do not necessarily produce state-change events | Usually must be recorded if in audit scope |
| Reading data | Reconstruct state, projections, and domain history | Investigation, queries, and audit reports |
| Protection | Append-only, versioning, and stream controls | Access control, tamper resistance, and policy-based retention |

Both stores can be linked via correlationId or resourceId, yet should keep separate purposes and access permissions.

## 13. Event Sourcing Often Pairs with CQRS, Yet Is Not CQRS

CQRS separates the write model (command model) from the read model (query model). Event Sourcing stores state via event streams. The two architectures can be combined, yet each concept is independent:

- You can use CQRS with a normal CRUD database.
- You can use Event Sourcing and create projections for reading.
- You can use Event Sourcing without deploying two separate services for commands and queries.
- You can use Domain Events in an application with neither CQRS nor Event Sourcing.

When combining CQRS and Event Sourcing, commands execute behaviors on Aggregates built from streams. After appending events, projections update read models. Read models can lag behind the write model, so APIs must reflect eventual consistency if users write and immediately read back.

Do not adopt CQRS or Event Sourcing just because they frequently appear together. Start from the domain's history, query, audit, and changeability needs.

## 14. Projections and Read Models Built from Events

A projection is a model derived from event streams or integration events. For example, OrderSummary can store order code, customer name, total amount, and status for fast list rendering.

Projections can:

- Be built from scratch by replaying events.
- Be updated incrementally as new events arrive.
- Be recreated when read needs or data structures change.
- Have their own version to track processing progress.

Projections are not the primary data source if the event stream is the source of truth. When a projection fails, there must be a way to rebuild and reconcile it. Consumers must handle duplicate events safely because publish/consume mechanisms often deliver at-least-once.

Not every projection has to be built from event sourcing. A CRUD system can also use Domain Events or an outbox to update read models.

## 15. Event Sourcing and History Immutability

Events written to a stream should not be edited or deleted simply to make history look like current state. If a transaction is discovered to be wrong, record a new business-meaningful event to correct or compensate.

Example:

- PaymentCaptured records collected payment.
- PaymentRefunded records refunded payment.
- InvoiceIssued records an issued invoice.
- InvoiceCorrected records an invoice adjustment.

Do not delete PaymentCaptured and replace its payload with PaymentRefunded. History must reflect both the collection and the subsequent refund.

Append-only does not mean data may be kept indefinitely regardless of security or retention requirements. Events may contain personal data; design data minimization, encryption, access control, retention policies, and deletion/anonymization handling aligned with applicable regulations. Some systems use references or tokens instead of direct personal data so sensitive information lifecycles can be managed more independently.

## 16. Event Schema Evolution and Upcasting

Events can survive for many years while the domain model and code change. An old event may lack new fields or use different names/formats than current types.

Common handling approaches:

- Attach eventVersion or schemaVersion to records.
- Keep parsers for older event versions.
- Use upcasters to convert old payloads into current shapes on read.
- Do not change the meaning of old events just to match new code.
- Create new events when business semantics genuinely change.
- Test replay against representative historical data before deployment.

For example, OrderAddressChanged version 1 only has street and city; version 2 adds postalCode and countryCode. An upcaster can supply default values or represent missing fields according to defined rules. Do not invent historical facts absent from the event if doing so alters meaning.

Incompatible schema changes must be rolled out in a controlled manner. If replay fails on an old event, the Aggregate may become unrecoverable; therefore, event contracts and history-handling code are an essential part of operating Event Sourcing.

## 17. Side Effects Must Not Re-Run During Replay

Replay can run across thousands or millions of events to rebuild state or regenerate projections. If the apply function sends emails, charges money, calls APIs, or writes to external systems, replay can repeat side effects and cause severe consequences.

Keep event-application functions deterministic and free of external side effects. Integration actions should be handled via idempotent subscriptions, outboxes, or projection handlers.

Example:

- apply(OrderConfirmed) only mutates Aggregate state in memory.
- An integration handler receives OrderConfirmed and creates a fulfillment preparation command.
- The handler stores processed eventIds or uses an idempotency key so duplicate commands are not created.

If a projection needs rebuilding, build a new projection or use a separate checkpoint; do not re-trigger business side effects as if events were occurring for the first time.

## 18. Event Sourcing and Audit Logs: Different Security Requirements

An event store is typically core operational domain data. If modified or lost, Aggregate state may not be reconstructible. An Audit Log can serve as investigative and audit evidence, so it generally requires separate access controls, integrity protections, and retention.

Measures that can be applied:

- Grant only role-based append/read access; restrict direct edit/delete permissions.
- Log administrative access and configuration changes.
- Encrypt data in transit and at rest.
- Separate sensitive data from event payloads where possible.
- Use hash chains, signatures, or tamper-evident mechanisms if integrity requirements demand them.
- Restrict audit log queries and exports; log accesses to the audit log.
- Define retention, backup, restore, and data-handling workflows per policy.

Not every system needs hash chains or signatures for every event. Select controls based on compliance requirements and risk level. Distinguish application-level append-only rules from infrastructure-level immutability guarantees.

## 19. When Should Event Sourcing Be Used?

Event Sourcing can be suitable when:

- Change history is critical business data and it is necessary to know how state formed.
- Reconstructing state at a point in time or explaining historical decisions is needed.
- Multiple different projections must be built from the same event history.
- Business workflows have clear, meaningfully modeled, and stable events.
- The organization is ready to invest in versioning, replay, concurrency, operations, and event store monitoring.

Suitable examples may include financial accounts, ledgers, orders requiring detailed status history, or contract management systems needing to explain changes over time. Suitability still depends on specific business requirements and regulations.

## 20. When Is Event Sourcing Not Yet Needed?

CRUD is usually simpler and more appropriate when:

- The application mainly stores current state and does not need replay.
- History needs can be satisfied with an audit table or simple change history.
- The domain lacks a stable event language.
- Schema and business rules change rapidly without event-version management capability.
- The team is not yet ready to operate an event store, projections, replay, and error handling.
- Read/write costs and complexity exceed the benefits of storing event streams.

Do not use Event Sourcing merely to "have history". If the requirement is only recording who edited, when, and before/after values, an Audit Log or temporal table can meet it more simply.

## 21. Example Distinguishing Both in One Business Flow

Suppose an employee cancels a confirmed order:

1. The employee sends command CancelOrder.
2. The Order Aggregate checks whether the order is allowed to be cancelled.
3. If valid, the system records OrderCancelled.
4. Fulfillment receives an Integration Event and requests halting processing.
5. Audit Log records actor, role, timestamp, admin channel, and outcome.

If the system uses CRUD:

- The orders record updates status to CANCELLED.
- OrderCancelled is saved in the outbox for publishing.
- An audit record logs the actor and outcome.

If the system uses Event Sourcing:

- OrderCancelled is appended to the Order stream with a new version.
- Order state is rebuilt from the event stream.
- Projections update the order list.
- Integration Events may be produced from internal events.
- Audit records still capture the actor and administrative action.

Both architectures can produce similar information for consumers, yet the primary data source and state-restoration mechanism differ.

## 22. Testing and Operations

With Event Sourcing, testing needs to cover more than checking that a command creates the right event:

- Replaying the full stream produces the expected Aggregate state.
- Event ordering is preserved within each stream.
- Expected version detects concurrent appends.
- Old events are read via upcasters or compatible handlers.
- Snapshots match full replay from the beginning at the same version.
- Projections can rebuild and handle duplicate events.
- Replay produces no external side effects.
- Correction of errors is expressed via compensating events rather than editing history.
- Audit Logs capture denied actions within control scope.
- Event store and audit log access permissions are tested separately.

Operations must monitor stream length, append rate, replay errors, projection lag, consumer lag, unreadable events, dead-letters, and rebuild time. Rehearsed backup/restore procedures are necessary because the event store is the primary data source.

## 23. Common Mistakes

**Calling any application with Domain Events "Event Sourcing".** Domain Events can be emitted in CRUD; Event Sourcing requires the event stream to be the primary state source and replayable.

**Using an Audit Log to rebuild Aggregates.** Audit records may lack facts and domain change ordering. Only use events designed for replay to restore state.

**Using an Event Store as the sole Audit Log.** Event stores usually do not log all reads, denied actions, or permission changes. Maintain auditing as a separate concern.

**Letting consumers read the internal event store directly.** This exposes internal structure and historical schemas. Publish Integration Events or read APIs.

**Running side effects during replay.** This can resend emails, charge money, or create duplicate orders. Apply functions should focus on state updates; handle side effects separately and idempotently.

**Editing old events to fix current state.** This corrupts history. Append meaningful correction or compensation events.

**Not managing event versions.** New code may fail to read old streams. Version schemas, upcast, and test replay.

**Treating snapshots as the primary data source.** Snapshots are optimizations; the event stream remains the reconstructible history.

**Ignoring sensitive data in events.** Immutable events can make data deletion harder. Minimize data, use references/tokens, and design retention early.

## 24. Selection and Implementation Process

1. **Identify history needs:** do you need to replay state or only know who changed data?
2. **Distinguish requirements:** which problem are Domain Events, Event Sourcing, Audit Logs, and Integration Events each solving?
3. **Choose Aggregate/stream boundaries:** determine which streams represent which lifecycles and invariants.
4. **Design event schemas:** names, payloads, versions, metadata, and ordering.
5. **Design command handling:** reconstruct Aggregate, check behavior, produce events, and append with expected version.
6. **Design replay:** deterministic apply functions, no side effects, and historical event handling.
7. **Design snapshots/projections:** add only when performance or queries require them; ensure rebuildability.
8. **Design Integration Events:** map internal events into suitable published contracts.
9. **Design a separate Audit Log:** record actor, action, resource, outcome, and control metadata.
10. **Manage security and lifecycle:** retention, encryption, access control, schema evolution, backup, and restore.
11. **Test and operate:** replay, concurrency, projection lag, duplicates, corrections, and incident recovery.

## 25. Review Checklist

- Does the system truly need to reconstruct state from history?
- Is the event stream the primary data source or only a secondary log?
- Are Domain Events distinguished from commands and state?
- Do events carry enough facts to replay the Aggregate?
- Does the event store support stream version and expected version?
- Is replay deterministic and free of side effects?
- Do snapshots store versions and can they be regenerated?
- Can old event schemas be read via versions/upcasters?
- Are Integration Events separated from internal events when needed?
- Does the Audit Log record actor, action, outcome, and denied attempts as required?
- Do the event store and audit log have appropriate access permissions and retention?
- Is sensitive data minimized in event payloads?
- Can projections be rebuilt and the event store restored after incidents?

## 26. Principles to Remember

A Domain Event is a business-meaningful fact that occurred. Event Sourcing is a way of storing state-change events as the primary data source to reconstruct Aggregates. An Audit Log is a trail of actor, action, resource, timestamp, and outcome for traceability or auditing.

A system can use Domain Events without Event Sourcing; an Event Sourcing system still needs a separate Audit Log for activities that do not change business state. Choose Event Sourcing when history and replayability provide enough value to offset the costs of versioning, projections, concurrency, and operations. Keep clear boundaries between event streams, integration events, and audit trails so business history remains trustworthy, state remains recoverable, and system operations remain controlled.

# Naming Events After What Happened and Business Timing

In Domain-Driven Design (DDD), a **Domain Event** describes a business-significant occurrence that has actually taken place. Event names should therefore express a completed fact, typically using past tense such as `OrderSubmitted`, `PaymentAuthorized`, or `InvoiceIssued`. The name should help readers understand what happened without having to infer it from method names, technical statuses, or error codes.

The timestamp accompanying an event must also reflect its true business meaning. The time a transaction actually occurred may differ from the time the system recorded, published, or processed the event. A price adjustment approved today that takes effect at the beginning of the month is a classic example: the approval date and the effective date are two distinct pieces of information. Combining them into a single timestamp can corrupt history and subsequent calculations.

## 1. A Domain Event Records a Fact That Happened

A Domain Event is a record of an occurrence in the business domain that stakeholders need to know about. An event may alter the state of a workflow, trigger subsequent actions, or produce information that must be kept in history.

Examples in a commerce system:

- `OrderSubmitted`: the customer has submitted an order.
- `QuoteValidated`: the quote has been verified as still valid.
- `InventoryReserved`: inventory has been reserved for the order.
- `PaymentAuthorized`: the payment has been authorized.
- `OrderConfirmed`: the order has been confirmed.
- `ShipmentDispatched`: the shipment has been handed over for delivery.
- `PaymentRefunded`: the amount has been refunded.

What these names have in common is that they describe an outcome or something that has happened. When another component receives `OrderConfirmed`, it can understand that the order was confirmed according to the rules of the context that owns the event.

An event is not a prediction, request, or intention. `ConfirmOrder` expresses a request to confirm; `OrderConfirmed` records that the confirmation succeeded. If the request is rejected, `OrderConfirmed` is not emitted.

## 2. Distinguishing Command, Event, and State

These three concepts often appear in the same flow but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| Command | What do we want the system to do? | `ConfirmOrder` |
| Domain Event | What has happened? | `OrderConfirmed` |
| State | What condition is the object currently in? | `OrderStatus.CONFIRMED` |

A command can be accepted or rejected. An event is only recorded when the corresponding occurrence has happened. State describes the current condition after applying related actions and events.

For example:

1. The customer sends the `SubmitOrder` command.
2. The aggregate checks submission conditions.
3. If valid, the order transitions from `DRAFT` to `PENDING_CONFIRMATION`.
4. The system records `OrderSubmitted`.
5. If the quote has expired, the command is rejected and the `OrderSubmitted` event is not created. If the rejection has business significance worth storing or notifying, a separate event such as `OrderSubmissionRejected` can be recorded.

Do not name an event the same as a command and then treat receiving the command as proof that the action succeeded. For example, receiving `CancelOrder` does not mean the order was cancelled; the outcome could be `OrderCancelled` or a business error if the order has already been delivered.

## 3. Naming Using Business Language

Event names should use terminology agreed upon by domain experts and the development team within the bounded context that owns the event. A good name typically indicates:

- Which object or concept is involved.
- What happened to that object.
- What business outcome or meaning has been completed.

In source code, a common naming convention is `Subject + PastParticiple` or a noun phrase describing an established fact:

| Vague or Imperative Name | Clearer Event Name | Meaning |
| --- | --- | --- |
| `ProcessOrder` | `OrderSubmitted` | The order has been submitted |
| `ConfirmOrder` | `OrderConfirmed` | The order has been confirmed |
| `UpdatePayment` | `PaymentAuthorized` | The payment has been authorized |
| `ChangeInvoice` | `InvoiceIssued` | The invoice has been issued |
| `SendShipment` | `ShipmentDispatched` | The shipment has been dispatched |
| `HandleReturn` | `ReturnApproved` | The return request has been approved |

Not every event has to end in `-ed`. What matters is that the name expresses an occurrence that has happened and carries clear meaning. For example, `PaymentDeclined`, `OrderExpired`, or `DeliveryDelayed` can all be appropriate event names.

### Use Specific Names Instead of Overly Generic Names

Names like `OrderUpdated` or `StatusChanged` can be useful if a generic update itself is what the business cares about. However, if the actual occurrence is that the order was confirmed, cancelled, or delivered, a specific name helps consumers understand the outcome and react more accurately.

For example, `OrderStatusChanged` forces consumers to read an additional `newStatus` field just to know what happened. `OrderCancelled` already conveys the business fact clearly and makes the contract easier to understand.

### Do Not Embed Time or Implementation Details in the Name

Avoid names like `OrderConfirmedAt2026`, `OrderConfirmedFromApi`, or `OrderConfirmedAfterDatabaseUpdate`. Timing, origin source, and implementation details belong in metadata or related data; they should not distort the event name. Event names should remain stable when implementation details change.

## 4. Rejections and Failures Can Also Be Business Facts

Not every Domain Event describes a successful outcome. A rejection decision can be an important business occurrence:

- `CreditApplicationRejected`: a credit application was rejected.
- `OrderSubmissionRejected`: an order submission request was rejected.
- `ReturnRequestDeclined`: a return request was declined.
- `PaymentDeclined`: the payment provider declined the transaction.

Distinguish business outcomes from technical errors. `PaymentDeclined` can be a valid response from a provider; `PaymentGatewayConnectionTimedOut` usually describes a technical condition or an undetermined result. A timeout does not prove that the payment failed: the provider may have processed it while the response was lost.

Only turn a failure into a Domain Event when it has meaning for the business or the workflow lifecycle. There is no need to turn every exception, HTTP 500, or query error into a domain event.

## 5. What Facts Should an Event Record?

An event's payload should contain enough facts for consumers to understand the occurrence and fulfill their responsibilities. Typically needed:

- The identifier of the relevant object or transaction.
- Related identifiers needed to correlate workflows.
- Essential business facts at the time the occurrence happened.
- The business timestamp when it occurred.
- Version or metadata needed to interpret the contract.

Example:

```java
public record OrderConfirmed(
    OrderId orderId,
    CustomerId customerId,
    QuoteId quoteId,
    Instant occurredAt
) implements DomainEvent {}
```

The event records which order was confirmed, which customer it belongs to, which quote it was based on, and when it occurred. It does not need to carry the entire `Order` object graph, nor should it contain references to mutable Entities. Consumers needing additional facts can query through an appropriate contract or receive additional related events.

Do not include excessive data just for the convenience of a current consumer. Large payloads containing many internal fields make it difficult for the producer to evolve its model and create unnecessary coupling. Conversely, payloads with too little data may force consumers to call back to the producer for every piece of information. Choose facts based on the event's meaning and the integration contract.

## 6. Distinguishing Business Time From System Time

An event can pass through multiple timestamps. Do not use a single generic `timestamp` field if the points in time carry different meanings.

| Time Field | Meaning | Example |
| --- | --- | --- |
| `occurredAt` | Time when the business event actually happened according to the authoritative source | Order confirmed at 10:15 |
| `effectiveAt` / `effectiveFrom` | Time when a rule or change takes effect in the business | New price takes effect on the first of the month |
| `recordedAt` | Time when the event was persisted to the event store or durable log | Event recorded at 10:15:02 |
| `publishedAt` | Time when the event was sent to the broker or integration channel | Message published at 10:15:03 |
| `receivedAt` | Time when the consumer received the message | Consumer received at 10:15:05 |
| `processedAt` | Time when the consumer finished processing | Consumer finished processing at 10:15:06 |

These fields do not all have to appear in the Domain Event payload. `occurredAt` and effective dates can belong to the business content; `recordedAt`, `publishedAt`, `receivedAt`, and `processedAt` usually belong to the envelope or infrastructure metadata.

### Example: Approved Today, Effective From an Earlier Date

A price change is approved on April 10 but takes effect from April 1. The event might be `PriceAdjustmentApproved`, with:

- `occurredAt`: April 10 — the time the approval actually took place.
- `effectiveFrom`: April 1 — the date the new price begins to apply.

Do not set `occurredAt` to April 1 merely because the price is effective from that date. Doing so would falsify the approval history. The two timestamps answer two different questions and should be stored separately.

## 7. Choosing the Right Time Type

In Java, the time type should accurately reflect the semantics:

| Type | Use When |
| --- | --- |
| `Instant` | You need an absolute point on the timeline, comparable across systems |
| `LocalDate` | The business cares about a calendar date rather than a specific time of day |
| `LocalDateTime` | You need local date and time where the time zone is managed separately or is irrelevant conceptually |
| `ZonedDateTime` | You need local time tied to a time zone and regional calendar rules |
| `OffsetDateTime` | You need date and time along with the UTC offset at the time of recording |

For `occurredAt` of a transaction in a distributed system, `Instant` is usually the appropriate choice. For display, the application converts to the user's or business location's time zone. For a `BusinessDate` such as an accounting date, sales date, or business day, `LocalDate` may be more appropriate.

Do not store a global point in time as `LocalDateTime` and assume every consumer interprets the same time zone. If local time carries business meaning, also store `ZoneId` or the required regional context. For example, a store's closing time in Ho Chi Minh City depends on the `Asia/Ho_Chi_Minh` time zone, whereas an event exchanged across multiple systems should typically use `Instant` to specify an absolute point in time.

## 8. Providing Time to Events Deterministically

Do not scatter calls to `Instant.now()` inside Entities or Policies. Reading the clock directly makes tests non-deterministic and can produce inconsistent timestamps within the same operation.

A clean approach is to obtain the time from a `Clock` in the application layer and pass it into domain behavior:

```java
public void confirm(Instant occurredAt) {
    requirePendingConfirmation();
    status = OrderStatus.CONFIRMED;
    registerEvent(new OrderConfirmed(id, customerId, quoteId, occurredAt));
}
```

The application service supplies the timestamp:

```java
public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final Clock clock;

    public ConfirmOrderHandler(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.confirm(clock.instant());
        orders.save(order);
    }
}
```

In tests, `Clock.fixed(...)` can be injected to assert that the event carries the exact expected timestamp. This enables testing rules around effective dates, payment deadlines, or reservation expirations without depending on the test runner's real-time clock.

The timestamp should be captured close to when the event is decided and recorded. If a process spans multiple steps, do not use the request start time as `occurredAt` for an event that only happens after conditions are completed.

## 9. Occurrence Time Is Not Causal Order

In distributed systems, timestamps are not always sufficient to determine event order:

- Clocks across machines can drift.
- Two events may share the same timestamp precision.
- An earlier event may be published or received later due to retries, network delays, or queues.
- A consumer may process messages in a different order than they were raised.

Therefore, do not rely solely on `occurredAt` to decide absolute order or infer causality. For events belonging to the same Aggregate, you can use `aggregateVersion` or a monotonically increasing sequence number to establish change order. For workflows spanning multiple contexts, causal or correlation metadata should be added if business rules require it.

Envelope example:

```java
public record EventEnvelope<T extends DomainEvent>(
    UUID eventId,
    String aggregateId,
    long aggregateVersion,
    String correlationId,
    String causationId,
    Instant recordedAt,
    T payload
) {}
```

Where:

- `eventId` identifies a specific event message to support deduplication.
- `aggregateId` indicates which Aggregate emitted the event.
- `aggregateVersion` or sequence indicates the order of changes within that Aggregate.
- `correlationId` links messages belonging to the same workflow.
- `causationId` indicates which command or event led to the current message.
- `recordedAt` is the time the envelope was recorded.

These metadata fields do not replace the event's business content. They support operations, tracing, and message processing.

## 10. Handling Late or Out-of-Order Events

Suppose `OrderConfirmed` occurred at 10:00, but due to broker retries, the consumer did not receive it until 10:05. `occurredAt` remains 10:00; `receivedAt` is 10:05. The consumer should not alter the occurrence time to match the receipt time.

A consumer needs to consider:

- Was the event delivered redundantly? Use `eventId` or a business key for idempotent processing.
- Is the event older than the state the consumer has already processed? Use version or sequence when provided by the contract.
- Is a preceding event missing? Should it wait, reload data, or reconcile?
- Do business rules use occurrence time or processing time? For instance, payment deadlines usually depend on business time, not when the message was consumed.
- If a late event alters reporting results, does the system have a mechanism to update projections?

For events coming from multiple Aggregates or bounded contexts, no reliable global order exists based on timestamps alone. Determine what ordering the business actually needs and use appropriate metadata or orchestration workflows.

## 11. Semantic Scope and Bounded Contexts

An event name must make sense within the bounded context that emits it. `OrderConfirmed` in Order Management may record that the order satisfied that context's confirmation criteria. Fulfillment may receive this event and create an order fulfillment workflow; it should not interpret the event as meaning the goods have already been packed or shipped.

Some guidelines:

- Use the terminology of the context that raises the event.
- Do not name events based on how consumers guess the producer's internal model works.
- When sharing outside the context, design an integration event or contract suited to recipients.
- Do not assume internal events and integration events must share the same payload or name if the published semantics differ.
- If the same word has different meanings in two contexts, clarify the mapping instead of forcing both contexts to share an ambiguous event.

For example, Order Management may raise `OrderConfirmed`; an integration adapter translates it into a `SalesOrderAccepted` message in the partner system's language. This translation lets each side keep its own model and establishes a clear contract.

## 12. Domain Events Differ From Audit Logs and Technical Events

These three types of information may be stored or sent through a message broker together, yet serve different purposes:

| Type | Purpose | Example |
| --- | --- | --- |
| Domain Event | Records a business-significant fact | `InvoiceIssued` |
| Audit Record | Records who performed which action, when, and under what authority | `user-42 updated invoice address` |
| Technical Event | Monitors infrastructure activity or incidents | `DatabaseConnectionPoolExhausted` |

A business action can generate both a Domain Event and an audit record. For example, `CreditLimitChanged` records the business fact; the audit record may capture the approver, IP address, and access reason. Do not stuff all auditing or technical details into a Domain Event payload if they do not belong to the event's semantics.

## 13. Event Immutability and Contract Changes

An event is a historical fact that has happened. Once published or stored, its contents should not be edited to make history look like the current state. If new information arrives or an error is discovered, record a new meaningful event such as `InvoiceCorrectionIssued` or `PaymentReconciliationCompleted` in business language.

An event's name and meaning are also part of its contract. Once consumers depend on `OrderConfirmed`, do not silently rename it or change its meaning. When payload structure must change, consider:

- Adding backward-compatible optional fields if old consumers can ignore them.
- Using schema versions or event versions when structural changes are incompatible.
- Transforming old events into the new read model using an upcaster or adapter when needed.
- Publishing a new event if the business semantics truly differ.

Do not use versioning to disguise that an event changed its meaning. A new version of `OrderConfirmed` must still refer to the same fact; if it shifts from "order accepted" to "order delivered," that is a different event and needs a different name.

## 14. Combined Example: Event Names and Timestamps

An order flow might produce the following events:

| Event | occurredAt | Other Time Facts | Meaning |
| --- | --- | --- | --- |
| `OrderSubmitted` | 09:00 | — | Order has been submitted |
| `InventoryReserved` | 09:00:02 | `reservationExpiresAt` = 09:15 | Inventory reserved until expiration |
| `PaymentAuthorized` | 09:00:05 | — | Payment has been authorized |
| `OrderConfirmed` | 09:00:06 | — | Order has been confirmed |
| `ShipmentDispatched` | 14:30 | `businessDate` = dispatch date | Shipment has been dispatched |

Suppose `PaymentAuthorized` is published at 09:00:07, but the consumer receives it at 09:00:20. The consumer must still understand that the event occurred at 09:00:05. If a report needs to count the number of orders confirmed on a given day, it should rely on the business timestamp or business date per agreed reporting rules, rather than automatically using message receipt time.

An event can be represented in Java as follows:

```java
public record InventoryReserved(
    ReservationId reservationId,
    OrderId orderId,
    Sku sku,
    Quantity quantity,
    Instant occurredAt,
    Instant reservationExpiresAt
) implements DomainEvent {}
```

`occurredAt` indicates when the stock reservation occurred; `reservationExpiresAt` indicates when the reservation expires. The two fields cannot replace each other. If the reservation is extended, the system can record a new event such as `InventoryReservationExtended` with the occurrence time and the new expiration.

## 15. Testing Domain Event Names and Timestamps

Testing events should not only verify that the event class is created, but also check its semantics and timestamps:

- Does the event name reflect what happened?
- Is the event recorded only when the business action succeeds?
- Are rejection events distinguished from rejected commands and technical errors?
- Is `occurredAt` obtained from a deterministic time source?
- Is `effectiveAt` separated from `occurredAt` when rules take retroactive effect?
- Does the consumer distinguish occurrence time from receipt and processing time?
- Are versions/sequences used instead of raw timestamps when ordering within an Aggregate is needed?
- Can the event be processed repeatedly without creating duplicate side effects?
- Does the payload contain sufficient business facts without exposing the internal model?

Example test with a fixed clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-18T03:00:00Z"),
    ZoneOffset.UTC
);

handler.handle(command);

assertEquals(
    Instant.parse("2026-11-18T03:00:00Z"),
    publishedEvent.occurredAt()
);
```

The example assumes the test can observe the recorded or published event. In a system using a transactional outbox, you can verify that the event was saved within the same transaction; publishing to the broker is a separate step and may happen later.

## 16. Common Mistakes With Naming and Timing

**Naming events like commands.** `ConfirmOrder` leaves readers unsure whether it is a request or an outcome. Use `OrderConfirmed` for a fact that has occurred.

**Using generic names for all changes.** `DataUpdated` or `StatusChanged` forces consumers to infer from the payload. Choose names reflecting specific business events whenever possible.

**Emitting events before the action succeeds.** Consumers might execute the next step based on a fact that never happened. Record events only after conditions and changes are confirmed; external publishing requires a mechanism consistent with persistence.

**Using processing time instead of occurrence time.** A late message does not make the event happen later. Keep `occurredAt` and `receivedAt` separate.

**Using one timestamp for both occurrence time and effective time.** A decision approved today may apply from another date. Store `occurredAt` and `effectiveFrom` separately.

**Using LocalDateTime without a time zone for global points in time.** Systems may interpret it differently. Use `Instant` for absolute timestamps and store the time zone when local semantics are required.

**Ordering events solely by timestamp.** Clock skew and out-of-order delivery can yield wrong results. Use sequence/version and causal metadata when appropriate.

**Changing an event's meaning while keeping its name.** Old consumers will misinterpret history. If business meaning differs, create a different event; if only the schema changes, manage compatible versions.

## 17. Workflow for Naming and Designing Event Timing

You can apply the following steps:

1. **Identify the occurrence:** describe in one sentence what actually happened in the business.
2. **Verify completion status:** confirm whether the command has completed or was merely requested/accepted.
3. **Use bounded context terminology:** select nouns and verbs understood consistently by domain experts.
4. **Name it as a fact:** use past tense or a phrase expressing the outcome; avoid imperative names, predictions, or technical details.
5. **Identify facts to publish:** choose identifiers, business facts, and information needed by consumers.
6. **Choose business timing:** determine precisely when the occurrence happened and use `occurredAt` accordingly.
7. **Separate effective timing:** add `effectiveAt`, `effectiveFrom`, or `businessDate` if the business needs it.
8. **Define system metadata:** record storage, publish, receipt, and processing times separately in envelopes or logs.
9. **Define order and causality:** use versions, sequences, correlation IDs, or causation IDs when needed.
10. **Test and manage the contract:** verify events are emitted at the right time, consumers are idempotent, and schema changes do not corrupt historical meaning.

## 18. Domain Event Review Checklist

Before publishing an event, ask:

- Does the event name clearly state what happened?
- Would someone familiar with the domain recognize the meaning of the name in this bounded context?
- Could the event be confused with a command, state, or technical notification?
- Is the event created only after the occurrence has actually completed?
- Does the payload have the identifiers and facts required by consumers?
- Does `occurredAt` reflect business time rather than receipt or processing time?
- Do `effectiveAt`, `businessDate`, or expiration deadlines need to be distinguished?
- Are time zone and time precision clear?
- Is a version/sequence needed to establish change order?
- Can consumers safely handle duplicate or late messages?
- Are the name and schema managed as a stable contract?

## 19. Principles to Remember

A Domain Event name should express a business fact that has happened, using the ubiquitous language within a bounded context and clearly separated from commands or state. The payload should contain enough facts to understand the occurrence; avoid mixing implementation details or all audit information into the event.

Occurrence time, effective time, and system recording or processing time are distinct concepts. Store them separately when the business needs them, choose appropriate time types, and do not rely solely on timestamps to infer causal order. When both naming and timing are accurate, events become a reliable business history enabling contexts to collaborate and explain what happened.

# Distinguishing Request–Response, Command, and Event Interactions

In microservices architecture, the three terms **request–response**, **command**, and **event** frequently appear together, yet they do not belong to the same classification axis. Distinguishing them by technology—such as “HTTP is a request”, “a queue is a command”, or “Kafka is an event”—easily leads to semantic errors, difficult error handling, and accidental tight coupling between services.

The accurate way to understand them is:

- **Request–response** is an **interaction pattern**: one party sends a request and receives an answer correlated with that request.
- **Command** is an **intent**: a request asking an authoritative component to perform an action, after checking business conditions and invariants.
- **Event** is a **fact that has already occurred**: the owning component publishes a recorded change or outcome.

An HTTP POST can carry a command and return a response. A command can travel over a message queue. An event can be delivered via an HTTP webhook. Therefore, when designing, you need to answer two questions at the same time: **What does the message mean?** and **How do the two parties exchange the message?**

This lesson uses an ordering system with Ordering, Inventory, Payments, Shipping, and Notifications as its running example, presenting trade-offs regarding timing, ownership, transactions, failures, and operations.

## 1. Direct Comparison

| Criterion | Request–response | Command | Event |
| --- | --- | --- | --- |
| Nature | Exchange mechanism with a reply | Request to perform an action | Notification of a fact that has occurred |
| Question | “What answer do I get back?” | “Please do X” | “X happened” |
| Example | GET /orders/100 → 200 | PlaceOrder, ReserveStock | OrderPlaced, StockReserved |
| Receiver role | Endpoint/server replies to the request | Owner executes or rejects | One or more subscribers as needed |
| Completeness | Response can be data, an ACK, or a result | Can be accepted, rejected, or completed | Fact must have occurred at the producer; consumers may not have processed it yet |
| Timing | Usually synchronous, though async reply is possible | Synchronous or asynchronous | Usually asynchronous, though not strictly required |
| Duplicate handling | Depends on request semantics | Idempotency is especially critical when side effects exist | Consumers need deduplication/idempotency upon redelivery |
| Coupling | Caller needs the contract and availability to get a result | Caller knows the requested capability/owner | Subscriber knows the event contract; publisher does not need to know each subscriber |

**The most important distinction:** request–response explains *the interaction form*, whereas command/event explains *business meaning and responsibility*. Therefore, they should not be treated as three mutually exclusive choices.

## 2. Two Axes: Communication Mechanism and Semantics

~~~text
                             SEMANTICS
                    Query       Command           Event
MECHANISM
HTTP request/reply   GET price   POST order        Webhook OrderPlaced + ACK
gRPC request/reply   GetPrice    ConfirmOrder      Event callback / stream
Queue async          Query/reply ReserveStock      StockReserved published
Broker pub/sub       rare        inappropriate     OrderPlaced to subscribers
~~~

A query asks for data without intending to change business state. A command requests a change or action. An event announces an outcome. Protocol and method names do not automatically create these properties.

For example: HTTP POST /orders is typically a **request–response carrying the PlaceOrder command**. The server may return 201 Created once the order is created, or 202 Accepted when it has only persisted the processing request. After committing the Order, Ordering may emit the **OrderPlaced event**. Those events may be transported over a broker, or pushed via an HTTP webhook.

You should not infer solely from a technology’s name which semantics, consistency, or durability guarantees a message has achieved.

## 3. Request–Response: Needing a Corresponding Reply

Basic pattern:

~~~text
Client                    Server
  | ------ request ------> |
  |                        | process / query
  | <----- response ------ |
~~~

The caller specifies the recipient and expects a response within a given time. HTTP and gRPC unary naturally express this. Over a broker, request/reply can still be implemented using correlationId, replyTo, and dedicated timeout handling.

Suitable when:

- Data is needed immediately for display, such as prices, order status, or account information.
- A short command completes within a local transaction and can return an immediate result.
- The user needs to know validation or conflict outcomes at the moment of the action.
- Downstream latency and availability fit within the allowed budget.

Query example:

~~~http
GET /api/products/sku-42/quote?currency=VND
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "sku-42",
  "priceMinor": 159900,
  "currency": "VND",
  "quoteVersion": "v218",
  "expiresAt": "2026-11-11T14:00:00Z"
}
~~~

The response is quote data; it does not mean stock has been reserved or the price has been locked for an Order. Ordering needs its own policy to determine when the price is confirmed and which snapshot is stored.

### Levels of success to distinguish

- **Transport success:** the request reaches the destination, and the response is transmitted back.
- **Accepted:** the service has accepted the processing request, which may still be pending.
- **Business completed:** the business action has actually completed according to the contract.
- **Business rejected:** the command is invalid in the current state, e.g., insufficient stock.
- **Technical failure:** timeout, network error, database unavailable, broker error.

HTTP 200 does not automatically guarantee business completed; HTTP 202 Accepted even less means processing has finished. An operation ID or status lookup endpoint is usually required for long-running work.

Report generation example:

~~~http
POST /reports
Content-Type: application/json

{ "dateFrom": "2026-11-01", "dateTo": "2026-11-10" }

HTTP/1.1 202 Accepted
Location: /operations/op-987

{ "operationId": "op-987", "status": "ACCEPTED" }
~~~

Client can call GET /operations/op-987 to track progress. If processing takes several minutes, holding a synchronous HTTP connection open across multiple services is usually unnecessary.

### Characteristic risks of request–response

A chain like Checkout → Ordering → Pricing → Inventory → Payments can increase latency and amplify outages. Each caller needs appropriate timeouts, bounded retries, circuit breakers/bulkheads, and handling for ambiguous outcomes.

The most dangerous failure is a **timeout after a side effect has committed**. The Payment API may have already captured funds while the response was lost; retrying with a new payment can cause double charging. Designing idempotency and checking outcomes by operation ID is mandatory.

## 4. Command: An Authoritative Party Decides

A command describes an intent to affect the business: PlaceOrder, ConfirmOrder, ReserveStock, AuthorizePayment, CancelShipment, SendReceipt.

~~~text
Ordering              Inventory
   | --- ReserveStock --> |
   |                      | check authorization and available quantity
   |                      | update state in local transaction
   | <--- result --------- | (response or event)
~~~

A command has a **logical owner**. Multiple worker instances may share the load of receiving commands, but the action must be decided by the service that holds authority and authoritative data. The sender does not assert the outcome on its own.

Recommended properties:

1. **Intent-expressing name:** ReserveStock instead of StockReserved.
2. **Identified receiver:** Inventory is responsible for deciding stock reservations.
3. **Clear preconditions:** positive quantity, valid order, valid data version, valid permissions.
4. **Clear outcomes:** accepted, rejected, completed, failed, expired per contract.
5. **Idempotency:** processing a repeated command does not duplicate its effect.
6. **Concurrency control:** appropriate optimistic/pessimistic locking, conditional updates, or unique constraints.
7. **Deadlines and retries:** how a command arriving past its deadline is handled must be specified.
8. **Observability:** command ID, correlation ID, operation state, errors, and metrics.

Command payload example:

~~~json
{
  "commandId": "cmd-reserve-771",
  "commandType": "ReserveStock",
  "schemaVersion": 1,
  "orderId": "ord-1001",
  "warehouseId": "wh-hcm",
  "items": [
    { "sku": "sku-42", "quantity": 2 }
  ],
  "requestedAt": "2026-11-11T09:00:00Z",
  "expiresAt": "2026-11-11T09:05:00Z",
  "correlationId": "checkout-1001"
}
~~~

This command does **not** prove that the warehouse has reserved the stock. Inventory must check invariants, race conditions, and availability.

### Commands can be synchronous

~~~text
POST /orders {PlaceOrder}
  -> validate
  -> Order.create()
  -> commit Order + outbox
  <- 201 Created {orderId}
~~~

If creating the order has been committed in a local transaction, 201 Created can be returned. Downstream stock reservation, payment, and shipping are not finished yet; the Order status must reflect that accurately.

### Commands can also be asynchronous

~~~text
POST /orders {PlaceOrder}
  -> persist durable operation
  <- 202 Accepted {operationId}

Worker receives PlaceOrder:
  -> commit Order
  -> write OrderPlaced
  -> operation status = COMPLETED
~~~

A queue broker ACK only confirms transport-level delivery; it cannot be interpreted as “the command has been executed”. A separate contract is needed to deliver the result or query the status.

## 5. Event: A Fact After It Occurs

Events usually have past-tense names: OrderPlaced, StockReserved, PaymentCaptured, ShipmentDispatched, CustomerEmailChanged.

~~~text
Ordering
  | -- OrderPlaced --> Broker
                           |--> Inventory workflow
                           |--> Loyalty projection
                           |--> Analytics
                           |--> Notifications
~~~

An event announces **a fact within a domain owned by the producer**, without requiring every consumer to execute a mandatory action. Consumers can react independently or not subscribe at all. The publisher should not need to know all subscribers in order to commit the transaction that produces the fact.

Event properties:

- **Already occurred:** the event reflects state confirmed within an ownership boundary.
- **Carries no mandatory intent:** unlike the ReserveStock command.
- **Has an authoritative source:** Inventory emits StockReserved, Payments emits PaymentCaptured.
- **Has identity and timestamp:** eventId, occurredAt, aggregateId, version when appropriate.
- **Has a schema lifecycle:** consumers must support compatible changes and late-arriving events.
- **Subject to redelivery:** consumers must handle duplicates/idempotency and recovery workflows.

Example:

~~~json
{
  "eventId": "evt-stock-771",
  "eventType": "StockReserved",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T09:00:15Z",
  "producer": "inventory",
  "aggregateId": "reservation-771",
  "aggregateVersion": 3,
  "correlationId": "checkout-1001",
  "causationId": "cmd-reserve-771",
  "payload": {
    "reservationId": "reservation-771",
    "orderId": "ord-1001",
    "items": [{ "sku": "sku-42", "quantity": 2 }]
  }
}
~~~

In a sound design, Inventory only emits StockReserved after the reservation transaction succeeds; it must not be emitted “to ask a listener to reserve stock”.

### Domain events and integration events

A **domain event** describes a change inside a bounded context and may only be needed internally within the service. An **integration event** is a contract published to other services, requiring a more stable schema and semantics. A domain event may be translated into an integration event, but raw ORM objects with sensitive fields should not be published.

Publishing events to a broker **does not equal event sourcing**. Event sourcing is a model that stores events as the source of truth to reconstruct state; a system using an outbox and integration events can still store canonical state in relational tables.

## 6. Commands and Events Look Similar but Have Different Responsibilities

| Scenario | Command | Event |
| --- | --- | --- |
| Customer clicks place order | PlaceOrder | OrderPlaced |
| Need to reserve stock | ReserveStock | StockReserved / ReservationRejected |
| Need to capture payment | CapturePayment | PaymentCaptured / PaymentDeclined |
| Need to refund payment | RefundPayment | PaymentRefunded |
| Need to send email | SendConfirmationEmail | ConfirmationEmailDispatched |
| Need to create shipment | CreateShipment | ShipmentCreated |
| Need to cancel order | CancelOrder | OrderCancelled |

**ReserveStock** means “please try to reserve stock” and can be rejected. **StockReserved** means “stock has been reserved”; a consumer has no authority to rewrite that fact by rejecting it like a command.

**SendEmail** asks for execution; **EmailDispatched** states that the system handed the message off to the delivery channel at the defined confirmation level. Dispatched does not necessarily mean the recipient received or read it; event names must match the provable business fact.

An event can trigger a new command. For example, upon receiving OrderPlaced, a workflow issues ReserveStock. The OrderPlaced event is not a disguised ReserveStock command; the workflow is responsible for deciding what to do next after that fact.

## 7. An Order Flow Combining All Three Styles

~~~text
Browser             Ordering         Inventory        Payments
  |                    |                 |                |
  |-- GET quote ------>|                 |                |
  |<--- Quote ---------|                 |                |
  |-- POST PlaceOrder ->|                |                |
  |<-- 202 + orderId ---|                |                |
  |                    |-- OrderPlaced event --> Broker   |
  |                    |                                |
  |           OrderSaga receives event                   |
  |                    |-- ReserveStock command --------> Inventory
  |                    |<-- StockReserved event ---------|
  |                    |-- AuthorizePayment command ----------------> Payments
  |                    |<-- PaymentAuthorized event -----------------|
  |                    |-- ConfirmOrder command -------> Ordering
  |                    |-- OrderConfirmed event -------> Broker
  |-- GET order ------->|
  |<-- CONFIRMED -------|
~~~

The diagram shows logical flow, not a mandatory broker or API prescription. Steps may use HTTP, gRPC, or queues depending on latency, load, reliability, and recovery needs. Choices such as reserving stock before payment or vice versa must be decided based on business rules and risk.

Within the same flow:

- GET quote, GET order are queries via **request–response**.
- POST PlaceOrder is a **command transported via request–response**.
- ReserveStock and AuthorizePayment are **commands** with specific owners.
- OrderPlaced, StockReserved, and PaymentAuthorized are **events** reflecting outcomes.
- The Saga is where multi-step progress is tracked, not an aggregate with permission to write directly to every service’s data.

## 8. Distinguishing Coordination by Choreography and Orchestration

**Choreography:** each service subscribes to the events it needs and reacts according to its responsibility:

~~~text
OrderPlaced
   -> Inventory reserves stock -> StockReserved
   -> Payments processes payment -> PaymentAuthorized
   -> Shipping creates shipment -> ShipmentCreated
~~~

Its advantage is reducing the need for a central coordinator in simple flows, letting services react flexibly to facts. Its risk is that overall logic is scattered, making timeouts, compensations, and business variants hard to track.

**Orchestration:** a process manager/saga stores state and sends commands as the workflow progresses:

~~~text
on OrderPlaced:
    send ReserveStock
on StockReserved:
    send AuthorizePayment
on PaymentAuthorized:
    send ConfirmOrder
on ReservationRejected:
    send CancelOrder
on PaymentDeclined:
    send ReleaseReservation
    send CancelOrder
~~~

Its advantage is that workflow completion, timeouts, and compensation responsibilities are more centralized. Its risk is that the orchestrator can become complex and tightly coupled if it absorbs internal logic belonging to individual domains.

**Events do not automatically mean choreography; commands do not automatically mean orchestration.** Both patterns can combine commands and events. Choose based on complexity, observability, recovery, and ownership requirements.

## 9. Preserving Invariants and Transaction Boundaries

A command is executed by its owner within a transaction it controls. For example, to reserve stock, Inventory must ensure that the reserved quantity does not exceed the available quantity of the relevant inventory unit under concurrent requests.

~~~text
ReserveStock(orderId, sku, quantity)
  -> Inventory loads the state it owns
  -> checks invariants
  -> updates reservation / available quantity
  -> writes StockReserved to outbox
  -> commits local transaction
~~~

Ordering should not write directly to Inventory’s stock tables, even if all services share a database. Nor should a “StockMustBeReserved” event replace a command while assuming the outcome is guaranteed.

Eventual consistency means services read/observe state at different times; it **does not mean invariants may be skipped**. Each owner must protect its own local rules. Cross-service workflows need intermediate states, deadlines, retries, compensations, and monitoring.

For example, an Order can be in PENDING_FULFILLMENT while Inventory holds a reservation. When payment fails, the saga issues ReleaseReservation and CancelOrder. Not every step simply reverses a previous transaction; these are compensating business actions with their own logic that can themselves fail and require reconciliation.

## 10. Writing State and Publishing Events Reliably with Outbox

Anti-example:

~~~text
1. UPDATE orders SET status = CONFIRMED
2. COMMIT
3. publish OrderConfirmed
4. Crash between step 2 and 3 => event is lost
~~~

When using two independent storage systems without a coordination mechanism, a successful database commit does not guarantee a successful broker publish. The **Transactional Outbox** solves this by writing the event record and state in the same local transaction:

~~~text
BEGIN
  UPDATE orders ...
  INSERT INTO outbox(eventId, eventType, payload)
COMMIT

Publisher reads outbox:
  -> publish event
  -> mark as published
  -> retry when outcome is unknown
~~~

The outbox worker can send duplicate events (for example, publishing succeeds but the worker crashes before marking it sent). Subscribers must be idempotent. An outbox does not guarantee every consumer has finished processing; when properly implemented, it guarantees the ability to emit events from committed state.

For commands received from a queue, an inbox/processed_messages table can be used to persist side effects in the same transaction:

~~~text
Receive ReserveStock(commandId)
BEGIN
  if commandId already processed -> read prior state, create no additional side effect
  if not:
     check invariants
     save processing result and processed commandId
     write outcome event to outbox
COMMIT
ACK broker
~~~

This must be combined with unique constraints, isolation, and contention control. A plain find-then-insert is not atomic when two workers process the command concurrently; the database must enforce uniqueness of the identifier key.

## 11. How Failures Differ Across Requests, Commands, and Events

### Request timeout

A timeout only tells the client it has not received a response in time. The server may not have received the request, may still be processing it, may have rejected it, or may have committed and lost the response. Therefore, especially with payments, do not retry with a new business key while the prior outcome is unknown.

### Rejected command

ReserveStock rejected due to insufficient stock is a **business outcome**, not an infrastructure failure. Depending on the contract, it may return HTTP 409/422 or emit ReservationRejected. Retrying infinitely when conditions have not changed only causes overload.

### Broker redelivery

A command or event may be delivered multiple times if a consumer crashes after committing but before ACKing. The system must be designed for at-least-once delivery and handle duplicates safely at the point of side effects.

### Late or out-of-order events

StockReleased may arrive before StockReserved if there are multiple threads/partitions or a replay. Consumers must consider aggregateVersion, ordering keys, state machines, and owner-verification mechanisms when receiving stale, duplicate, or out-of-order events.

### Absent consumer

A producer should not wait for Analytics to be online before committing OrderPlaced. Broker retention, outbox, and consumer lag allow subscribers to catch up later within the retention policy. If a queue drops expired data, projections must be bootstrapped/rebuilt from an authoritative source.

Classification table:

| Outcome | Appropriate action |
| --- | --- |
| Validation error | Structured rejection; do not auto-retry |
| Business rejection | Return status/reason; workflow decides next step |
| Version conflict | Reload latest state; bounded retry if still valid |
| 429/503, transient DB error | Backoff, jitter, retry budget |
| Timeout after side effect may have occurred | Look up operation ID, idempotency, reconciliation |
| Duplicate command/event | Deduplication or idempotent handler |
| Unreadable event schema | DLQ/quarantine, alert, fix contract, and replay |
| Late-arriving event | Compare version/state; ignore or reprocess per rules |
| Mid-saga failure | Stateful retry/compensation/manual recovery |
| Ambiguous event publish outcome | Outbox publisher resends; consumer deduplicates |

## 12. Idempotency and Operation Identity

A business command needs a stable **operation identity** whenever retries are possible. For PlaceOrder, the idempotency key can be a checkout session key sent by the client and scoped by tenant/customer. For CapturePayment, a payment operation key is needed so both the gateway and the service recognize repeated requests.

Request example:

~~~http
POST /payments/capture
Idempotency-Key: pay-order-1001-attempt-1

{
  "paymentId": "pay-1001",
  "amountMinor": 159900,
  "currency": "VND"
}
~~~

When receiving the same key with the same business payload, the service can return the stored status. If the key matches but the business payload differs, it must reject with a conflict; do not silently execute a second time.

A messageId is not always identical to a business operation ID. One business operation can emit multiple status events, and an event can be republished while keeping the same eventId. Clearly define scope, key retention duration, and expiration handling.

**End-to-end exactly-once** does not appear automatically just because a broker supports transactions or a specific delivery setting. Whenever processing calls an external payment gateway, updates a database, or sends an email, idempotency must be designed at the point where the business effect occurs.

## 13. Schema and Metadata Design

An integration event may use an envelope:

~~~json
{
  "messageId": "evt-order-1001",
  "messageType": "OrderPlaced",
  "schemaVersion": 2,
  "producer": "ordering",
  "occurredAt": "2026-11-11T09:21:15Z",
  "publishedAt": "2026-11-11T09:21:16Z",
  "aggregateId": "ord-1001",
  "aggregateVersion": 7,
  "correlationId": "checkout-888",
  "causationId": "cmd-place-1001",
  "payload": {
    "orderId": "ord-1001",
    "customerId": "cust-71",
    "total": { "amountMinor": 159900, "currency": "VND" }
  }
}
~~~

Fields must be understood accurately:

- **messageId/eventId:** message identifier for deduplication and investigation.
- **messageType:** a meaningful business name, avoiding generic names like EventUpdated.
- **schemaVersion:** contract version that consumers need to support.
- **occurredAt:** timestamp when the fact was recorded by the owner.
- **publishedAt:** timestamp when the message went to the broker; may be later.
- **aggregateId/version:** supports applying changes in the right order within the same aggregate.
- **correlationId:** links steps belonging to the same request/workflow.
- **causationId:** identifies the command or event that directly led to this message.
- **payload:** sufficient data for consumers, avoiding exposing private data or internal domain objects.

A timestamp alone cannot prove causal ordering because clocks across services can drift. Records need versions/sequences and explicit handling rules when strict ordering is required.

## 14. Backward Compatibility Across Versions

Events and APIs are both contracts, whether transported over a broker or HTTP.

Event v1 example:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ord-1001",
  "totalMinor": 159900,
  "currency": "VND"
}
~~~

If the producer adds an optional discountBreakdown field, old consumers can keep working if their parser tolerates unknown fields. However, changing totalMinor’s type into an object or changing its meaning from “after discount” to “before discount” can cause old consumers to miscalculate money without crashing.

Principles:

1. Prefer adding fields compatibly and defining default values.
2. Never silently change the semantics of an already published field or eventType.
3. Test combinations of old consumer with new producer and vice versa during rolling update windows.
4. Choose a versioning or dual-publish/dual-read strategy for breaking changes.
5. When dual-publishing two formats of the same fact, share an identity so side effects are not executed twice.
6. Account for messages still sitting in queues, retries, and DLQs before retiring an old version.
7. Keep public integration contracts more stable than ORM models or private enums, separating mappings clearly.

**Reducing temporal coupling does not eliminate contract coupling.** An event broker prevents the publisher from waiting on subscribers to finish processing, but schemas and semantics still need an evolution policy to preserve independent deployability.

## 15. Ownership and Message Emission Rules

Example responsibilities:

| Owner | Commands received | Events authorized to publish |
| --- | --- | --- |
| Ordering | PlaceOrder, ConfirmOrder, CancelOrder | OrderPlaced, OrderConfirmed, OrderCancelled |
| Inventory | ReserveStock, ReleaseReservation | StockReserved, ReservationReleased |
| Payments | AuthorizePayment, CapturePayment, RefundPayment | PaymentAuthorized, PaymentCaptured, PaymentRefunded |
| Shipping | CreateShipment, DispatchShipment | ShipmentCreated, ShipmentDispatched |
| Notifications | SendReceiptEmail | ReceiptEmailDispatched |

The Analytics service can consume OrderPlaced and update its reports; it must not emit an OrderConfirmed event because orders belong to Ordering.

If a subscriber wants to trigger a change in another service, it sends a **command to the owner** rather than modifying the owner’s database directly. When a service handles an event and produces a command, it should only perform work within its own responsibility; the owner’s business constraints must still be enforced at the owner.

## 16. Java Snippet Illustrating Semantics

The following records distinguish commands from events without tying them to a specific transport technology:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderItem(String sku, int quantity) {}

public record PlaceOrder(
    UUID commandId,
    UUID orderId,
    UUID customerId,
    List<OrderItem> items
) {}

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    Instant occurredAt,
    long orderVersion
) {}

public record PlaceOrderResult(
    UUID orderId,
    String status
) {}
~~~

Illustrative application service:

~~~java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final Outbox outbox;

    public PlaceOrderHandler(OrderRepository orders, Outbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    // All persistence operations run within a single local transaction.
    public PlaceOrderResult handle(PlaceOrder command) {
        // Authorization, validation, and idempotency are enforced
        // in application/persistence per the designed contract.
        Order order = Order.create(
            command.orderId(), command.customerId(), command.items());

        orders.save(order);
        outbox.add(new OrderPlaced(
            UUID.randomUUID(), order.id(), order.customerId(),
            Instant.now(), order.version()));

        return new PlaceOrderResult(order.id(), order.status().name());
    }
}
~~~

The Order, OrderRepository, and Outbox interfaces and classes are illustrative only; this code is not a standalone full application. A production implementation requires transaction boundaries, unique constraints/idempotency, optimistic lock checks, serialization, transport handlers, and tests.

The key takeaway: a command enters the owner’s handler; the handler applies domain rules and persists state; the integration event is written in the same transaction to be published after success. Do not allow consumers to mutate Order simply because they received OrderPlaced.

## 17. Observing a Distributed Workflow

A single checkout operation can produce multiple messages:

~~~text
traceId: trace-checkout-88
  HTTP POST /orders
    commandId: cmd-place-10
      eventId: evt-order-10
        commandId: cmd-reserve-11
          eventId: evt-stock-11
        commandId: cmd-payment-12
          eventId: evt-payment-12
~~~

Use distributed tracing, message headers, and structured logging where infrastructure supports them. Useful fields include service name, command/event ID, correlation/causation ID, aggregate ID, outcome, latency, retry count, schema version, consumer lag, and outbox age.

Do not log full payment credentials, tokens, or sensitive personal data. Track **business completion time** from accepted to completed in addition to HTTP response latency. When a step gets stuck, you must be able to look up the operation/saga state and any retries or compensations already performed.

Operational metrics may include business rejection rate, technical error rate, DLQ event count, consumer lag duration, deduplicated message count, expired saga count, and command completion rate.

## 18. Common Anti-Patterns

**Using an event as a disguised command.** Ordering emits NeedToChargeCustomer and assumes Payment will charge the customer, without defining who handles it, idempotency, or outcomes. If you want an owner to execute a task, model a CapturePayment command with an explicit contract.

**Using a command as a broadcast event.** CRM sends UpdateCustomerStatus to five services so each updates its copy of “status”. If CRM has already changed state and is announcing a fact, a CustomerStatusChanged event with a clear owner fits better; each consumer decides its own behavior.

**Confusing HTTP 202 with completed.** The client sees 202 and displays “payment succeeded”. Instead, it needs ACCEPTED/PENDING status, a lookup endpoint, and an actual completion event.

**Believing no response means no need to track outcomes.** Fire-and-forget for a critical command can get lost, expire, or be rejected. Design durability, operation state, and retry policies.

**Publishing events before commit.** Consumers see OrderConfirmed even though Order rolled back. Emit events based on committed state, using an outbox when needed.

**Confusing valid schema with correct semantics.** A consumer parses the PAID field, while the owner changed its meaning from captured to authorized. This mismatch can lead to shipping goods when money has not actually been collected.

**Dumping the entire entity onto an event.** ORM column changes couple consumers to internal structures and can leak data. Use a stable integration schema with minimal required data.

**Putting every action on a queue even when immediate data is needed.** Request/reply over a broker increases correlation, timeout, and operational complexity when there is no specific load or durability need.

**Treating an event as proof that consumers processed it.** The OrderPlaced event only confirms Ordering recorded the order; it does not prove Notifications sent the email, Inventory reserved stock, or Payments processed payment.

**Forgetting about replay.** A consumer updates revenue from PaymentCaptured and adds it again when replaying messages. Idempotency and projection rebuilds must be explicit responsibilities.

## 19. Practical Selection Table

| Need | Suitable pattern | Notes |
| --- | --- | --- |
| Look up product details | Query via request–response | Latency, freshness, and caching |
| Create an order quickly with a local transaction | Command via HTTP request–response | Idempotency, 201 after commit |
| Generate a long-running report | Async command via queue | Job ID and completion status |
| Record payment at owning service | CapturePayment command | Transaction, gateway idempotency |
| Notify that payment was captured | PaymentCaptured event | Emitted only by Payments after confirmed fact |
| Reserve stock under inventory contention | ReserveStock command | Locks/conditional updates protect invariants |
| Synchronize a dashboard | Event-driven projection | Eventual consistency and replay |
| Send email for a created order | SendEmail command inside Notifications | Deduplicate by business key |
| Notify that a customer registered | CustomerRegistered event | Subscribers choose their own behavior |
| Coordinate payment and shipment | Saga using commands + events | Timeouts, compensation, reconciliation |
| Check authoritative state | Direct query to owner | Do not force read models to converge instantaneously |
| Public webhook receiving payment events | Event via HTTP + ACK | Verify signature, replay protection |

These are design suggestions, not mandates forcing a single technology. A short command may go through a queue for load smoothing; an event may also be delivered over HTTP.

## 20. Testing by Semantics

### Unit tests

- Command is rejected when invariants are violated, writing no new state.
- Repeating the same commandId does not duplicate side effects.
- Same idempotency key with a different payload is rejected.
- Event handler ignores an already processed event.
- Event with an older version than current state does not overwrite newer outcomes per policy.
- Successful command emits exactly one **logical event** with accurate data; physical publishing may retry.

### Contract tests

- Query responses and command responses preserve committed schemas/semantics.
- New producer events remain readable by old consumers during rollouts if the contract promises compatibility.
- New consumers can handle old-schema events still sitting in queues.
- HTTP 201, 202, 409, and 422 have clear meanings per API.
- Messages include required IDs and versions for deduplication, tracing, and migration.

### Integration tests

- When a transaction rolls back, the outbox record also rolls back.
- Crashing after DB commit but before broker ACK does not cause double effects.
- Two concurrent commands contending on the same aggregate do not break invariants.
- Payment gateway timeout after capture reconciles without charging a second time.
- Out-of-order or late events have verified handling paths.
- Saga can compensate when one step succeeds and a subsequent step fails.

### End-to-end tests

The user creates an Order and the UI shows PENDING while only accepted; it shows CONFIRMED only when business conditions are met. When stock runs out or payment is declined, state and notifications must match without phantom orders or duplicate charges. For async processing, also test outage recovery paths and traceability by operationId.

## 21. Documentation Template per Message

Before building an endpoint or topic, the engineering team can document:

~~~text
Name: ReserveStock
Semantic: COMMAND
Owner: Inventory
Sender: OrderWorkflow
Transport: queue (competing consumers)
Business key: orderId + reservationAttempt
Command ID: cmd-reserve-771
Preconditions: quantity > 0, not expired, inventory slot available
Success: StockReserved (integration event)
Rejection: ReservationRejected (business outcome)
Retryable errors: temporary database/broker error
Idempotency: unique business operation key
Timeout: reservation deadline
Consistency: local Inventory transaction + outbox
Observability: correlationId, causationId, commandId, lag
Schema version: 1
~~~

And the corresponding event:

~~~text
Name: StockReserved
Semantic: INTEGRATION EVENT
Owner/producer: Inventory
Fact: reservation has been committed
Consumers: OrderWorkflow, Analytics if needed
Identity: eventId, reservationId
OccurredAt: recorded by Inventory
Ordering: process by reservation version if needed
Delivery: may be duplicated or delayed
Schema: version 1, with evolution policy
Outbox: written in the same local stock reservation transaction
Consumer responsibility: idempotency, workflow state, retry
~~~

Command/event specification tables must include **owner, semantics, completion state, error contract, and redelivery guarantees**. Do not stop at topic names or broker types.

## 22. Applied Exercise: Paid Appointment Booking

A platform allows booking consultation appointments. Scheduling manages slots, Payments collects funds, and Notifications sends confirmations. Requirements:

1. Customers need to look up available slots within two seconds.
2. Upon confirmation click, the system holds the slot for up to ten minutes.
3. Double-booking the same slot is forbidden.
4. When payment expires, release the slot.
5. If payment was captured but slot holding failed, compensate/refund per policy.
6. Confirmation email is sent once in business terms.

Classify the messages:

| Interaction | Meaning | Suggested mechanism |
| --- | --- | --- |
| GetAvailableSlots | Query | Request–response to Scheduling |
| HoldSlot | Command | HTTP or queue to Scheduling |
| SlotHeld | Event | Published from Scheduling |
| CapturePayment | Command | Handled by Payments, with idempotency |
| PaymentCaptured | Event | Published from Payments |
| ReleaseSlot | Command | Handled by Scheduling |
| HoldExpired | Event | Fact published by Scheduling |
| SendBookingConfirmation | Command | Handled by Notifications via queue |
| ConfirmationDispatched | Event | Fact published by Notifications |

Extension: If HoldSlot is sent twice with the same business key, does Scheduling create two reservations? If PaymentCaptured arrives after HoldExpired, what must the process manager do? If Notifications finishes sending but crashes before ACKing, is the email sent twice? These questions require defining owners, transactions, IDs, states, retries, and compensations—and cannot be answered simply by saying “use Kafka”.

## 23. Decision Checklist

1. Is this an information request, an intent to act, or a notification of a fact?
2. Which service owns the relevant data and invariants?
3. Does the sender need an answer immediately or only need to track processing later?
4. What level of success is promised: transport ACK, accepted, or completed?
5. Can the action complete within a single local transaction?
6. Is there risk of duplicate delivery, retries after timeout, or concurrent processing?
7. How is the idempotency key scoped and how long is it retained?
8. If the producer commits but publishing fails, does an outbox protect against loss?
9. Can event consumers tolerate duplicates, delays, out-of-order delivery, and replays?
10. Are API/message schemas and semantics compatible across skewed deployment versions?
11. Is a state machine/saga needed to track the cross-service workflow?
12. If a step fails, what are the compensating command, deadline, and handling owner?
13. Are operationId, trace/correlation IDs, logs, metrics, and alerts in place?
14. How is sensitive data in requests/events controlled?
15. Are failures, rollbacks, and recovery tested alongside the happy path?

---

**Principle to remember:** **Request–response** describes asking and receiving an answer; **command** asks an owner to perform an action; **event** announces what has happened. These concepts can be combined within a single microservices workflow. Sound design starts from business obligations, state ownership, timing requirements, and recovery mechanisms—and only then decides between HTTP, gRPC, or a message broker.
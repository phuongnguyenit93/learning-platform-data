# Choosing Between Direct Calls, Commands, Queries, and Events Based on Need

Components in an application need to communicate to complete business operations. A component can directly call another component's method, send a **command** requesting an action to be performed, send a **query** to retrieve information, or publish an **event** announcing that something has happened. These communication mechanisms have different characteristics and levels of dependency.

Choosing the wrong communication mechanism can tightly couple the system at runtime, in control flow, or in data structure. For example, a workflow only needs to announce that an order has been confirmed, yet it directly calls the email, analytics, and warehouse services one by one. When an auxiliary service fails, the main workflow can be affected. Conversely, publishing an event for an operation that needs an immediate result can leave the caller not knowing whether the operation succeeded.

Loosely coupled design requires choosing the mechanism based on business needs: who needs to request an action, who needs to read data, who needs to know that something happened, and whether the result is needed immediately or can be processed later. This lesson distinguishes direct calls, commands, queries, and events; identifies the forms of coupling; and guides choosing an appropriate collaboration style.

## 1. Four Common Communication Mechanisms

### Direct Call

A component calls a method or API of another component and usually receives the result immediately within the same execution flow.

~~~java
PaymentResult result = paymentService.charge(orderId, amount);
~~~

The caller knows the object or contract it invokes, knows the operation to perform, and usually has to wait for the call to finish. This mechanism is suitable when the caller needs the result to decide the next step or when the two components belong to the same application boundary.

### Command

A command is a message expressing a request to perform an action. It usually uses an imperative name, such as `ReserveInventory`, `CancelOrder`, or `SendInvoice`.

~~~java
ReserveInventory command =
        new ReserveInventory(orderId, productId, quantity);

inventoryCommandHandler.handle(command);
~~~

A command has a clear intent and usually has a single party responsible for handling it. It can be sent directly to a handler or routed through a queue. Therefore, a command is a way of modeling a request; it does not necessarily mean asynchronous communication.

### Query

A query requests information and does not intentionally change business state.

~~~java
OrderSummary summary =
        orderQueryService.findSummary(orderId);
~~~

A query typically returns a value, a DTO, or search results. Separating queries from commands helps readers know which operations mutate state and which operations only read data.

### Event

An event announces that something has happened, usually using a past-tense name such as `OrderConfirmed`, `PaymentCaptured`, or `InventoryReserved`.

~~~java
eventPublisher.publish(
        new OrderConfirmed(orderId, customerId, total));
~~~

An event describes a fact that has been confirmed in the business domain. The publisher does not necessarily know all subscribers or how they handle it. One or more components can subscribe to the event to perform related work.

| Mechanism | Primary Meaning | Relationship to Receiver | Typical Outcome |
|---|---|---|---|
| Direct call | Invoke a specific operation | Caller knows the invoked contract/object | Return value or immediate error |
| Command | Request to perform an action | Has one responsible handler | Processing result or acceptance acknowledgment |
| Query | Request information | Has a query handler or read source | Requested data |
| Event | Announce that something happened | Can have multiple subscribers; publisher does not need to know each subscriber | Not necessarily a synchronous result for the publisher |

These concepts can be combined. A command can be sent via a direct call or a message broker; a query can directly call a query handler; an event is often published through an event bus or broker. Distinguish **message semantics** from **transport mechanism**.

## 2. Direct Calls When an In-Flow Result Is Needed

A direct call is appropriate when the calling component needs to know the result to continue or stop the current workflow.

For example, when confirming an order, the application needs to know whether the warehouse can reserve enough stock before proceeding:

~~~java
ReservationResult result =
        inventory.reserve(orderId, productId, quantity);

if (result.accepted()) {
    order.markInventoryReserved();
} else {
    order.markWaitingForStock();
}
~~~

Direct calls have these benefits:

- Control flow is easy to trace from caller to callee.
- Results and errors can be handled immediately.
- No broker or messaging infrastructure is needed for a simple interaction.
- Abstractions and dependency injection can be used to swap implementations in tests.

However, direct calls create runtime coupling. The caller usually has to wait for the callee to respond; if the callee is slow or unavailable, the caller's latency and reliability suffer. If a use case calls multiple services sequentially, latencies can accumulate.

A direct call does not necessarily create tight coupling. If the caller depends on a stable port, exchanges only necessary data, and has clearly defined errors, both components can still change implementations independently. Conversely, calling through an interface that leaks internal entities or vendor-specific exceptions can still create significant coupling.

### When Should You Use a Direct Call?

- The caller needs the result to make an immediate decision.
- The work belongs to the same synchronous workflow with clear time bounds.
- The receiver is a stable collaborator with a small contract.
- Adding a queue would introduce unnecessary complexity.
- Errors from the receiver must be reflected directly back to the caller.

If the operation does not need an immediate result and the sender only wants to announce that a change has occurred, an event may be more suitable.

## 3. Using Commands to Express State-Change Requests

A command expresses an intent that may change state or trigger an action. Examples:

- `PlaceOrder`: create an order.
- `ReserveInventory`: reserve an item quantity.
- `CancelSubscription`: cancel a subscription.
- `CapturePayment`: capture a payment.
- `ChangeDeliveryAddress`: change the delivery address.

A command should describe what the caller wants the system to do, rather than internal technical details. It usually contains identifiers and the minimal data needed for the handler to fulfill the request.

~~~java
record ReserveInventory(
        OrderId orderId,
        ProductId productId,
        int quantity,
        String requestId) {
}

final class ReserveInventoryHandler {
    private final InventoryRepository inventory;

    ReserveInventoryHandler(InventoryRepository inventory) {
        this.inventory = inventory;
    }

    ReservationResult handle(ReserveInventory command) {
        InventoryItem item = inventory.get(command.productId());

        return item.reserve(
                command.orderId(),
                command.quantity(),
                command.requestId());
    }
}
~~~

The command handler validates rules and executes the action. The caller does not need to know the inventory storage structure, but it must understand the outcome returned by the command contract.

### Synchronous and Asynchronous Commands

A command can be processed in two ways:

- **Synchronous:** the caller invokes the handler and receives the result immediately. This is close to a direct call, but the command message models intent and decouples the use case API from the caller.
- **Asynchronous:** the caller sends the command to a queue or broker; the handler processes it later. The caller may receive an acceptance token or job identifier instead of the final result.

Do not choose asynchronous processing just because a command is packaged as a message. Determine whether the caller needs the final result immediately, who is responsible for tracking the work, and how to handle duplicate or failed commands.

### Commands Need Idempotency Rules When Retries Are Possible

In asynchronous systems, messages can be redelivered after timeouts or transient failures. A command may reach a handler multiple times. If the action is unprotected, resending `CapturePayment` could charge twice.

A request ID or idempotency key can be used:

~~~java
record CapturePayment(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}
~~~

The handler or service owning the business logic must ensure that repeated delivery of the same request is handled safely according to defined rules. Idempotency is not just storing a key string; you must define uniqueness scope, retention period, the result returned on duplicates, and how to handle concurrent requests with the same key.

## 4. Using Queries to Read Without Side Effects

A query expresses a question the caller needs answered. Examples:

- What status is the order currently in?
- How much stock is available for sale?
- Is a customer eligible for a promotion?
- What is the estimated delivery date?

A query should return data tailored to the reading purpose:

~~~java
record OrderSummary(
        OrderId orderId,
        OrderStatus status,
        Money total,
        Instant createdAt) {
}

interface OrderQueries {
    Optional<OrderSummary> findSummary(OrderId orderId);
}
~~~

Queries should not mutate business state. Separating queries from commands brings these benefits:

- Callers can clearly recognize read-only operations.
- Queries can use read DTOs without exposing entities or storage structures.
- Queries and read models can be optimized independently of writes.
- Tests can easily specify input data and expected outputs.

### Queries Should Not Become Disguised Commands

A method named `getOrder()` that internally modifies state, sends an email, or triggers payment makes the contract confusing. Similarly, a query with a side effect such as updating `lastViewedAt` should be carefully reviewed and clearly documented; if it is a meaningful business action, it can be separated into its own command.

Queries also need to define data freshness. If reading from a read replica or an asynchronously updated projection, results may lag behind the write source. The contract should state the consistency level callers can rely on, especially when a query is used to decide a subsequent action.

## 5. Using Events to Announce What Happened

An event is appropriate when a component has completed or recorded a change and other components may be independently interested.

For example, after an order is confirmed, the system publishes `OrderConfirmed`. Other subscribers may:

- Send a confirmation email.
- Update a search index.
- Submit a fulfillment preparation request.
- Update analytics data.
- Record information for the customer support system.

The publisher does not need to call each of these services directly:

~~~java
record OrderConfirmed(
        OrderId orderId,
        CustomerId customerId,
        Money total,
        Instant occurredAt,
        int schemaVersion) {
}

final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderEventPublisher events;
    private final Clock clock;

    ConfirmOrderService(
            OrderRepository orders,
            OrderEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    void confirm(OrderId orderId) {
        Order order = orders.get(orderId);
        Instant occurredAt = clock.instant();
        order.confirm(occurredAt);
        orders.save(order);

        events.publish(new OrderConfirmed(
                order.id(),
                order.customerId(),
                order.total(),
                occurredAt,
                1));
    }
}
~~~

The publisher announces that the order has been confirmed. It does not require subscribers to perform a specific action for the confirmation itself to be considered successful. Each subscriber decides how to react according to its own responsibility.

Events reduce direct coupling to subscribers, but they do not eliminate all coupling. Publishers and consumers still need to agree on schema, semantics, versioning, identifiers, emission timing, and delivery guarantees. An event contract must be managed like an API.

### How Events Differ from Commands in Meaning

Compare:

~~~text
Command: SendOrderConfirmationEmail
Meaning: Please send the order confirmation email.

Event: OrderConfirmed
Meaning: The order has been confirmed.
~~~

A command asks a party to perform an action. An event announces a fact that has already occurred. If a publisher emits an event named `SendEmail` expecting a specific subscriber to execute the instruction, that may actually be a command sent over a broker rather than a business event.

Proper naming helps receivers understand whether they are responsible for handling a request or merely reacting to an event.

## 6. Domain Events and Integration Events

In domain design, a **domain event** describes an occurrence meaningful within the business domain, such as `OrderConfirmed` or `CreditLimitExceeded`. It can be used inside the same bounded context to decouple reactive rules from where the event originates.

An **integration event** is published across boundaries between modules, services, or systems to notify external parties of a change. It needs a stable contract, self-contained data as required, and a version compatibility policy.

The two event types can be related without needing to be identical. A domain event might contain internal references or data types unsuitable for external publication. An adapter or application layer can translate it into an integration event:

~~~java
record OrderConfirmedDomainEvent(
        OrderId orderId,
        CustomerId customerId,
        Money total) {
}

record OrderConfirmedIntegrationEvent(
        String eventId,
        String orderNumber,
        String customerNumber,
        long totalMinorUnits,
        String currency,
        Instant occurredAt,
        int schemaVersion) {
}
~~~

Integration events should avoid exposing internal entities, classes, or storage structures. Identifiers, currency units, timestamps, and versions must be clearly defined. Consumers should not have to load the publisher's entire entity just to understand the event.

## 7. Comparing Coupling Levels and Operational Characteristics

| Criterion | Direct Call | Command | Query | Event |
|---|---|---|---|---|
| Purpose | Invoke an operation | Request an action | Retrieve information | Announce an occurrence |
| State mutation | Possible | Usually yes | Should not | Publisher has already recorded the change |
| Number of receivers | Usually specific | Usually one responsible handler | Usually one query handler | Potentially multiple subscribers |
| Synchronous result | Usually yes | Yes or no depending on transport | Usually yes | Usually does not return final processing result |
| Temporal coupling | Caller waits for callee | Depends on sync/async | Caller waits for result | Consumers can process later |
| Consistency | Follows the call and associated transaction | Follows command handling | Depends on read source | Usually eventual consistency |
| Primary risks | Latency and availability propagation | Duplicates, rejections, timeouts | Stale data or overly broad queries | Delivery, ordering, duplicates, and schema |

No single mechanism is universally better. Direct calls can be simple and right when an immediate result is needed. Commands clarify action requests. Queries clarify read needs. Events fit notifications and independent reactions. A system can use all four across different boundaries.

## 8. Choosing a Mechanism from Business Questions

You can start with four questions:

1. **Do you need to request an action or merely announce something that happened?** If requesting an action, consider a command; if announcing an occurrence, consider an event.
2. **Do you need data back or a state change?** If you only need information, use a query; if you need to change state, use a command.
3. **Do you need the result immediately within the same workflow?** If yes, a direct call or synchronous command may fit. If not, an asynchronous command or event may fit.
4. **Does the sender need to know specifically who the receiver is?** If a specific collaborator is needed, a direct call/port may be clearer. If multiple parties may be independently interested, an event reduces dependency on the subscriber list.

Suggested mapping:

| Need | Typically Suitable Mechanism | Reason |
|---|---|---|
| Check balance before allowing an operation | Query or direct call via port | Caller needs an answer to decide |
| Request stock reservation | Synchronous or asynchronous command | This is a state-change request |
| Announce that an order has been confirmed | Event | Other components can react independently |
| Calculate shipping cost for display before ordering | Query | Needs a quote without committing a service booking |
| Request carrier to generate a shipping label | Command | A specific action needs to be performed |
| Update search index after a product changes | Event | Search consumer reacts to the change |
| Fetch configuration required to execute a use case | Query or injected dependency | Should not publish an event just to get an immediate answer |

### Example Order Placement Flow

A single flow can combine multiple mechanisms:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant App as Order Use Case
    participant Inv as Inventory Port
    participant DB as Order Repository
    participant Bus as Event Broker
    participant Mail as Email Consumer
    participant Search as Search Consumer

    API->>App: PlaceOrder command
    App->>Inv: ReserveInventory command/call
    Inv-->>App: ReservationResult
    App->>DB: Save confirmed order
    App->>Bus: OrderConfirmed event
    App-->>API: Order result
    Bus-->>Mail: OrderConfirmed
    Bus-->>Search: OrderConfirmed
~~~

In this example, the application needs the stock reservation outcome before determining the order status, so it calls inventory through a contract that returns a result. After saving the change, it publishes `OrderConfirmed` so independent consumers handle email or auxiliary data updates.

This diagram only illustrates the concept. If stock reservation and order creation reside in two services with separate transactions, an appropriate distributed workflow, compensation, or saga must be designed. Do not assume a network call and a database write form an atomic transaction.

## 9. Synchronous Communication: Time Bounds and Cascading Failures

With direct calls or synchronous commands, the caller depends on the callee's response time and availability. Several measures help control the boundary:

- **Timeout:** set wait time limits according to business purpose.
- **Conditional retry:** only retry when the operation is safe or idempotent.
- **Circuit breaker:** temporarily stop calling when the receiver repeatedly fails to avoid exhausting resources.
- **Bulkhead:** limit concurrency per integration so one dependency cannot consume all threads/connections.
- **Meaningful fallback:** use only when the fallback result does not violate business correctness.
- **Structured errors:** distinguish business rejections, transient errors, timeouts, and unknown outcomes.

A timeout does not always mean the operation was not executed. For instance, a payment request may have reached the provider and been processed, while the response was lost. The caller should not automatically resend with a new request. An idempotency key or reconciliation query is needed to determine the outcome.

Do not collapse every error into a generic failure result. The contract should help the caller decide whether to retry, wait, or report an undetermined outcome.

## 10. Asynchronous Communication: Delivery, Duplicates, and Ordering

Events and commands over a broker typically decouple processing time between publisher and consumer. However, asynchronous communication introduces new operational concerns:

### At-Least-Once Delivery and Duplicate Handling

Many brokers and consumer configurations use an *at-least-once* delivery model. A consumer can receive the same message again if processing completes before acknowledgment or fails during acknowledgment.

Consumers should be idempotent: processing the same event again must not produce unintended repeated business effects. You can store processed event IDs, use database unique constraints, or design conditional updates.

### Message Ordering

A broker may guarantee ordering within a partition or key group, but not necessarily global ordering. If two events for the same order must be processed in order, use an appropriate partition key, sequence number, or aggregate version check.

### Retry and Dead-Letter Queue

Messages with transient errors can be retried with limits and backoff. Messages that cannot be processed after the configured number of attempts can be moved to a dead-letter queue for investigation. A replay process after remediation is needed, avoiding silent error dropping.

### Correlation and Tracing

Attaching event IDs, correlation IDs, and causation IDs helps connect processing steps of a workflow across multiple services. This metadata supports observability without forcing consumers to depend directly on the publisher.

## 11. Ensuring Consistent Data Writes and Event Publishing

A common mistake is writing to the database and then publishing an event:

~~~java
orderRepository.save(order);
eventPublisher.publish(new OrderConfirmed(...));
~~~

If the database commit succeeds but the broker does not receive the event, state has changed without subscribers knowing. If the event is published before commit and the database transaction then fails, subscribers may process an event that never actually happened.

A common approach to closing this gap is the **Transactional Outbox**:

1. Within the same database transaction, save the business change and an outbox record.
2. A separate publisher reads unpublished outbox records.
3. The publisher sends the event to the broker.
4. After successful delivery, mark the record as published or save a checkpoint.
5. Consumers must still handle duplicates safely because the publisher may resend when uncertain whether the broker received it.

Diagram:

~~~mermaid
flowchart TD
    UC[Application Use Case] --> TX[Database Transaction]
    TX --> ORD[(Order Table)]
    TX --> OUT[(Outbox Table)]
    OUT --> PUB[Outbox Publisher]
    PUB --> BROKER[(Message Broker)]
    BROKER --> CON[Consumer]
    CON --> IDEM[Idempotent Handler]
~~~

Outbox ensures that saving business changes and recording the intent to publish an event are committed together in one database transaction. It does not by itself create end-to-end exactly-once delivery; publishers and consumers still need to handle redelivery, retries, and error monitoring.

## 12. Designing Command, Query, and Event Contracts

Each message type should have a minimal yet clear contract.

### Command

- Name expresses the action to perform.
- Includes a request identifier or idempotency key when duplicate protection is needed.
- Input contains the data required for the handler to process, without carrying large internal entities or objects.
- Processing result or acceptance acknowledgment is clearly defined.
- Error, retry, and authorization rules are published.

### Query

- Name expresses the question or data to retrieve.
- Returns a DTO or view model tailored to the caller.
- Causes no uncontracted business side effects.
- Defines pagination, sorting, filtering, and access permissions.
- Publishes data freshness if read from a projection or replica.

### Event

- Name describes an occurrence that happened, usually in the past tense.
- Includes event ID, occurrence timestamp, and schema version where appropriate.
- Data is sufficient for consumers to understand the event or look up details per the defined contract.
- Does not expose internal classes, entities, or database structures.
- Has a schema compatibility policy and handling for unknown values.
- Defines ordering, delivery, retry, and duplicate-handling expectations.

Example event contract:

~~~json
{
  "eventId": "evt-8f2c",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T10:00:00Z",
  "correlationId": "corr-91a7",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-204",
    "totalMinorUnits": 4900,
    "currency": "USD"
  }
}
~~~

The example uses UTC timestamps and minor currency units to illustrate the contract. Real systems must precisely define currency rules, precision, timestamp formats, required fields, and schema evolution rules.

## 13. Avoiding Communication Patterns That Leak Internal Details

Whether you choose direct calls, commands, queries, or events, the contract must still limit data coupling.

Warning signs to review:

- Sending entire ORM entities over messages.
- Returning objects that can directly mutate another component's state.
- Using table names, class names, or provider exception names as communication codes.
- Putting unrelated fields into a command simply because the source object already has them.
- Using an event to instruct a specific subscriber to perform an action without defining handling responsibility.
- Having consumers call back to the publisher repeatedly just to fetch needed fields, creating a chain of network dependencies.
- Using a generic event like `DataChanged` without sufficiently clear semantics.

Exchange meaningful business data, use stable DTOs or event contracts, and place conversions at adapters. If a consumer needs additional data, consider providing an appropriate query contract or including the required fields in the event when justified and permitted by data policy.

## 14. Common Mistakes When Choosing Mechanisms

- **Using events for every interaction:** the caller needs an immediate result but has to track a complex asynchronous workflow.
- **Calling every subscriber directly:** the publisher knows the list of auxiliary services and is impacted when one is slow or fails.
- **Using a command to announce a fact that already happened:** the receiver misinterprets the message as a request to perform an action.
- **Using an event to command a single consumer without naming it properly:** the contract obscures command responsibilities and semantics.
- **Using queries with side effects:** callers expect read-only behavior while business state is mutated.
- **Assuming the broker solves reliability on its own:** idempotency, retries, ordering, outbox, and monitoring are still required.
- **Publishing events before transaction commit:** consumers can observe unconfirmed data.
- **Not defining query freshness:** callers may make decisions based on stale projections.
- **Passing overly broad entities or DTOs:** consumers become coupled to the publisher's internal model.
- **Not managing event schemas:** field or enum changes can break older consumers.
- **Ignoring indeterminate timeouts:** retrying unsafe commands can cause duplicate effects.

## 15. Process for Choosing a Communication Style

When designing a boundary between two components, follow these steps:

1. **State the need in one sentence:** does the caller want to request an action, retrieve information, or announce an event that happened?
2. **Identify ownership of action/data:** which component is responsible for the rules and state?
3. **Determine result requirements:** does the caller need the final result immediately, only an acceptance acknowledgment, or no response?
4. **Select the mechanism:** direct call, command, query, or event based on semantics; only then choose synchronous or asynchronous transport.
5. **Design a minimal contract:** inputs, outputs, error codes, version, and required data.
6. **Evaluate temporal coupling:** timeout, retry, availability, ordering, and eventual consistency.
7. **Define delivery mechanics:** idempotency, ack, retry, dead-letter, and outbox if messaging is used.
8. **Test the boundary:** verify behavior, errors, duplicate messages, old/new schemas, and consistency guarantees.
9. **Monitor in production:** latency, queue lag, retries, consumer failures, and data update lag.

## 16. Checklist

- [ ] Does the message express the right intent: requesting an action, querying data, or announcing an occurrence?
- [ ] Are direct calls used only when an in-flow collaborator/result is needed with appropriate timeouts and errors?
- [ ] Does each command have one responsible handler and duplicate-handling rules where needed?
- [ ] Are queries read-only and returning just enough data for the caller?
- [ ] Do events have clear names, schemas, versions, and business data?
- [ ] Is the publisher free from needing to know the subscriber list when emitting events?
- [ ] Was synchronous vs. asynchronous chosen based on result requirements?
- [ ] Are appropriate retry, idempotency, ordering, and dead-letter policies in place?
- [ ] Are database writes and event publishing coordinated with an outbox when post-commit delivery guarantees are required?
- [ ] Is data freshness of query/event projections published?
- [ ] Do contracts avoid exposing internal entities, exceptions, or storage structures?
- [ ] Are there contract tests for providers, handlers, and consumers?

Choosing between direct calls, commands, queries, and events based on need enables components to collaborate with an appropriate level of coupling. Direct calls support decisions requiring immediate results; commands express action requests; queries answer questions without mutating state; events announce occurrences so interested parties can react independently. By choosing the right semantics, designing minimal contracts, and managing delivery, errors, and consistency, a system can reduce coupling between components while keeping business flows clear.

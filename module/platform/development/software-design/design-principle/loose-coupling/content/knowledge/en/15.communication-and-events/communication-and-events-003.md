# Distinguishing Business Events from Implementation Notifications

Components in a system often need to notify one another that something has happened. An order has been confirmed, a payment has been captured, a reservation has expired, or a customer profile has changed. This information helps components collaborate without directly calling each component in a rigid dependency chain.

However, not every notification is a business event. A message might simply state that a worker picked up a job, an HTTP request was sent, a retry occurred, or a row was written to a specific table. If business components depend on these details, changes to frameworks, brokers, databases, or implementation approaches can ripple across the entire system.

**A business event (business/domain event) describes a meaningful fact in the domain that has occurred.** An implementation notification describes an internal operation or technical state of a component. Distinguishing the two helps determine what content should become a collaboration contract, who owns the meaning of a message, and which component is allowed to change how it is published or received.

This lesson explains how to identify business events, distinguish events from commands, logs, metrics, and infrastructure notifications, design payloads using domain language, manage schemas and message lifecycles, and write tests so events keep stable meaning when implementations change.

## 1. What Is a Business Event?

A business event is a record or message describing a fact that is meaningful to the domain and has already occurred. It is usually named in the past tense because it announces something that has completed or been recorded.

Examples:

- OrderPlaced: an order has been placed.
- OrderConfirmed: the order has been confirmed.
- PaymentCaptured: the payment has been captured.
- ReservationExpired: a reservation has expired.
- CustomerAddressChanged: the customer's address has changed.
- ShipmentDispatched: the shipment has been handed over to the carrier.

A good event answers the question: **what happened in the domain?** Receivers can use the event to update read models, start a follow-up workflow, send customer notifications, or record history.

An event is not a request to perform an action. It describes an outcome that has occurred under the owning component's contract.

### 1.1. Example: Placing and Confirming an Order

When Checkout confirms an order, other components may need to know:

- Inventory needs to start the fulfillment process.
- Notification needs to send a confirmation email.
- Reporting needs to update confirmed order metrics.
- Customer Timeline needs to add the activity to customer history.

Checkout can publish OrderConfirmed after the order state has been persisted successfully. Components consume the event according to their own needs without Checkout directly calling each one.

~~~mermaid
flowchart LR
    C["Checkout"]
    E[("OrderConfirmed")]
    I["Fulfillment"]
    N["Notification"]
    R["Reporting"]
    T["Customer Timeline"]
    C --> E
    E --> I
    E --> N
    E --> R
    E --> T
~~~

Checkout does not need to know how many consumers exist or what technology each consumer uses. The event contract represents a fact belonging to the Order domain.

### 1.2. Events Are Not Synonymous with Every Data Change

A SQL statement updating a column does not automatically create a business event. Example:

~~~sql
UPDATE orders
SET updated_at = CURRENT_TIMESTAMP
WHERE order_id = :id;
~~~

This may only be a technical update for auditing or storage housekeeping. If changing `updated_at` has no independent meaning to domain users, there is no need to publish an `OrderUpdated` event merely to mirror a database operation.

Conversely, changing a confirmed shipping address may be a business fact because it affects delivery, invoicing, or customer commitments. In that case, CustomerShippingAddressChanged may be an appropriate event.

### 1.3. Events Have Owners

An event should belong to an authoritative concept or component. Order owns the meaning of OrderConfirmed; Payment owns PaymentCaptured; Inventory owns ReservationExpired.

A consumer can react to an event, but that does not make it the event owner. A consumer should not alter the semantics or re-emit the same event name with different content.

Ownership helps answer:

- who decides what the event means;
- who defines the schema and versions;
- what conditions cause the event to be emitted;
- who is responsible for fixing it when content or semantics change;
- which consumers must be notified when the contract changes.

## 2. Distinguishing Business Events from Implementation Notifications

A technical message can be useful for operations, but it should not automatically become a business contract.

### 2.1. What Is an Implementation Notification?

An implementation notification describes internal activity or technical status of a component. Examples:

- WorkerStarted: a worker started running.
- HttpRequestSent: an HTTP request was sent.
- DatabaseRowInserted: a row was inserted.
- RetryAttempted: the system retried once.
- CacheEntryEvicted: a cache entry was evicted.
- MessageDeserialized: a message was deserialized.
- BatchJobFinished: a technical job finished.

These notifications may serve logging, metrics, tracing, monitoring, or infrastructure coordination. They are usually tied to the current framework, broker, database, or implementation.

### 2.2. Comparison by Meaning

| Criterion | Business Event | Implementation Notification |
|---|---|---|
| Describes | A fact in the domain that occurred | A technical activity or status |
| Audience | Components making related business decisions | Operations, platform, monitoring tools, or workers |
| Language | Domain terminology | Framework, infrastructure, or protocol terminology |
| Lifecycle | Meaningful beyond the current implementation | Usually implementation-dependent |
| Owner | Component owning the business fact | Component or platform generating the notification |
| Compatibility | Must be managed like a collaboration contract | Can change alongside operational tooling |
| Example | PaymentCaptured | ProviderHttpRequestRetried |

### 2.3. One Event Can Trigger Multiple Technical Notifications

When PaymentCaptured happens, the system may:

- write a log;
- increment a successful-transactions metric;
- create a trace span;
- send a message via a broker;
- update a read model;
- send a notification to the customer.

PaymentCaptured is the business fact. Logs, metrics, traces, and message transports are how the system records or distributes that fact.

Do not name a business event after a technical activity just because that activity is currently used to transmit the information.

### 2.4. The Same Occurrence Can Have Two Representations

Sending an email can be described from two perspectives:

- NotificationRequested: the application requests sending a notification to a recipient about a domain event.
- EmailProviderRequestRetried: the email adapter retried the request due to a connection error.

The first notification may be a command or an application event depending on semantics and owner. The second is operational information. Do not use EmailProviderRequestRetried as business proof of whether the customer received the notification.

## 3. Distinguishing Event, Command, Query, Log, and Metric

Different message types may share the same broker or JSON format, yet they serve different purposes.

| Type | Purpose | Example | Can Be Rejected? |
|---|---|---|---|
| Command | Request an action | ConfirmOrder | Yes |
| Event | Announce something happened | OrderConfirmed | Not a request; fact is already recorded |
| Query | Request data | GetOrderStatus | Can error or return not found |
| Log | Record activity for diagnostics | Payment adapter called API | Not a business decision |
| Metric | Measure counts or trends | payment_capture_total | No |
| Trace | Follow a request across components | checkout trace span | No |

### 3.1. Commands and Events

Commands typically use imperative verbs: ConfirmOrder, ReserveStock, RefundPayment. They ask an authoritative component to perform an action. That component may reject the command if conditions are not met.

Events typically use past tense: OrderConfirmed, StockReserved, PaymentRefunded. They announce a fact that has been recorded.

Example:

~~~text
Command:
    ConfirmOrder(order_id, payment_reference)

Order component:
    checks state, permissions, and conditions
    saves CONFIRMED state

Event:
    OrderConfirmed(order_id, confirmed_at, version)
~~~

Do not emit OrderConfirmed right when ConfirmOrder is received. If conditions are invalid or the transaction fails, the confirmation event has not occurred.

### 3.2. Queries and Events

A query asks for current state or data. An event describes a change that occurred.

Examples:

- GetOrderStatus returns current status at query time.
- OrderConfirmed announces that a confirmation transition occurred.

Consumers can use events to update read models, though read models can lag. When authoritative current state is needed right at decision time, query the owning component or use a command with a confirmation result.

### 3.3. Logs and Events

Logs are generally written for humans or operational tools to investigate. Content may change with logger versions, JSON formats, log levels, or platforms.

An event is a contract consumers can rely on. If a consumer parses log output to trigger payment or order confirmation, the system has inadvertently turned logs into an unmanaged API.

### 3.4. Metrics and Events

Metrics usually aggregate data such as successful payments over a time interval. They may omit individual transaction identifiers and are unsuitable for coordinating a specific workflow.

Events can serve as a source for updating metrics, but metrics do not replace events when consumers need to know which specific order or payment changed.

## 4. Identifying Whether a Message Is Truly a Business Event

Not every message needs to be published as an event. Evaluate using these questions:

1. Does the message describe a fact that happened or request an action?
2. Does that fact have meaning in the domain language?
3. Does another component need to know in order to fulfill its business responsibility?
4. Does its meaning remain true if the framework, database, or broker changes?
5. Which component owns the fact and has authority to define the event?
6. What condition guarantees the event is only emitted when the fact truly occurred?

### 4.1. Classification Examples

| Message | Appropriate Classification | Reason |
|---|---|---|
| OrderConfirmed | Business event | Order transitioned to confirmed state |
| PaymentCaptured | Business event | Funds were captured per payment contract |
| ReservationExpired | Business event | Reservation is no longer valid |
| SqlRowUpdated | Implementation notification | Reflects a storage operation |
| WorkerRestarted | Operational notification | Reflects worker lifecycle |
| RetryAttempted | Implementation notification | Reflects retry mechanism |
| CustomerAddressChanged | Business event if address was validly updated | Change is meaningful to other workflows |
| CacheInvalidated | Technical notification | Reflects cache action |
| InvoiceIssued | Business event | Invoice was issued |
| EmailSent | May be a business event or technical notification depending on context | Must distinguish business-meaningful emails from provider delivery status |

### 4.2. The Technology-Replacement Test

Imagine replacing the database, broker, framework, or provider:

- Does OrderConfirmed still make sense?
- Is PaymentCaptured still a fact worth announcing?
- Does SqlRowUpdated still exist?
- Is KafkaConsumerRestarted still a concept the business needs to know?

If meaning disappears when technology changes, the message is likely an implementation detail. This test is helpful, though not the sole criterion; an operational event can be critical for reliability even if it is not a business event.

### 4.3. Do Not Force Technical Events into Business Events

For example, when a worker retries because the broker is temporarily unavailable, do not emit OrderRetryRequested merely to represent the worker's retry count. If the business actually lets customers request retrying an order or payment, that is a separate command or event with its own semantics.

Keeping the two concepts separate prevents consumers from confusing an infrastructure retry with a business decision.

## 5. Naming Events After Occurred Facts

Event names are part of the contract. A good name helps consumers understand the meaning without reading the producer's code.

### 5.1. Use Domain Nouns and Past Tense

Examples:

- OrderPlaced;
- OrderConfirmed;
- PaymentAuthorized;
- PaymentCaptured;
- RefundIssued;
- ReservationReleased;
- ShipmentDispatched.

Names should reflect the outcome that occurred, not just the technical operation invoked.

### 5.2. Avoid Generic Names

Names like Updated, Changed, Processed, Completed, or Success usually lack enough information:

- Updated which object?
- Changed which field?
- Does Processed mean accepted or completed?
- Does Completed mean a technical step or a business workflow finished?

Add the domain concept or change type:

- CustomerEmailChanged;
- OrderConfirmed;
- InvoiceIssued;
- PaymentCaptureFailed if failure is a fact consumers must handle.

### 5.3. Distinguish Success Events and Failure Events

A rejected operation can be a meaningful business outcome, such as PaymentDeclined. However, an adapter failing to connect to a provider is not necessarily PaymentDeclined because it is unknown whether the provider processed it.

Different concepts may be needed:

- PaymentDeclined: the provider or payment rules determined the request was declined.
- PaymentResultUnknown: the system has not yet determined the outcome.
- PaymentIntegrationUnavailable: an integration component is temporarily unresponsive.

Event names must accurately reflect the certainty of the fact. Do not turn a technical error into a misleading business event.

### 5.4. Event Names Are Not Handler Names

Names like SendConfirmationEmail or UpdateSearchIndex describe consumer actions. They fit commands or handler tasks rather than domain events.

OrderConfirmed can trigger multiple actions: sending email, updating search, creating fulfillment. The producer should not name an event after a single consumer if the fact has broader meaning.

## 6. Designing Event Payloads in Domain Language

The payload is part of the contract. It needs to carry data helping consumers understand and process the event, while avoiding exposing storage models or unnecessary internal data.

### 6.1. Include Enough Data to Understand the Event

Example:

~~~json
{
  "event_id": "evt-882",
  "event_type": "OrderConfirmed",
  "occurred_at": "2026-12-11T10:15:00Z",
  "order_id": "ORD-42",
  "customer_id": "CUS-8",
  "total": {
    "amount": "125.50",
    "currency": "USD"
  },
  "version": 8
}
~~~

The payload includes event ID, event type, timestamp, and domain data. Consumers can update read models or send notifications without directly reading Order's internal tables.

### 6.2. Do Not Send Raw Database Rows

A row may contain:

- internal columns for migrations;
- technical flags;
- foreign keys and ORM structures;
- secret fields or unnecessary personal data;
- information meaningful only to a specific query.

Publishing raw rows couples consumers to the storage schema. A change to an index, column, or relationship can become an unintended contract change.

Build payloads from published concepts. Only include fields consumers have a valid reason to use.

### 6.3. Do Not Send Entire Aggregates by Default

Aggregates can be large and hold significant internal state. Events do not need to be full copies of the aggregate after every change.

You can choose:

- delta event: describes only the change that occurred;
- snapshot event: carries a sufficient representation of state after the change;
- reference event: carries identifiers so consumers query more via API.

Each choice has trade-offs:

| Representation | Advantage | Limitation |
|---|---|---|
| Delta | Small, focused on what changed | Consumers need prior state or ordering handling |
| Snapshot | Easy to update read models independently | Larger payload, easier to over-publish fields |
| Reference | Compact payload, can fetch latest data | Consumers depend on API and data may have changed |

Choose based on consumer needs and system guarantees. Do not use reference events if consumers need the exact fact at event time while the API only returns current state.

### 6.4. Define Units and Semantics

A `quantity` field must specify whether it counts items, boxes, or packaging units. An `amount` field needs currency and precision rules. `occurred_at` needs time zone and timestamp semantics defined.

Field names and schemas should clarify:

- units;
- nullable vs. required;
- missing values;
- ordering or version;
- status meanings;
- authoritative source.

### 6.5. Metadata and Correlation

An event envelope can include:

- event_id: unique event identifier;
- event_type: event type name;
- schema_version: structure version;
- occurred_at: when the business fact occurred;
- producer: owning component emitting the event;
- aggregate_id: related object identifier;
- aggregate_version: object version after the transition;
- correlation_id: links messages within the same workflow;
- causation_id: command or event that directly caused the current event;
- tenant_id if tenant scope is part of the contract.

Do not stuff all broker headers, offsets, partitions, or deployment details into the business payload. Transport metadata can be kept in a separate transport envelope.

## 7. Business Events and Integration Events

In a large system, domain events and integration events must be distinguished.

- **Domain event** describes something meaningful in the domain model, usually used inside a bounded context or module.
- **Integration event** is an event published across boundaries for other systems or bounded contexts to consume. It has a managed schema and compatibility policy.

A domain event can be mapped to an integration event, rather than necessarily emitted verbatim.

### 7.1. Why Separate Them?

Domain events may contain types, objects, or details appropriate only inside the module. Integration events must be stable, versioned, and publish only information external consumers are permitted to rely on.

Example:

~~~text
Internal domain event:
    OrderPricingRecalculated
    contains value objects and internal pricing calculation details

Integration event:
    OrderTotalChanged
    order_id, total, currency, version, occurred_at
~~~

External consumers do not need to know each internal step used to recalculate pricing. They need to know that the order total changed.

### 7.2. Mapping at the Boundary

The application layer or an integration adapter can convert a domain event into an integration event:

~~~python
def to_integration_event(event: OrderConfirmed) -> dict:
    return {
        "event_type": "OrderConfirmed",
        "schema_version": 1,
        "order_id": str(event.order_id),
        "confirmed_at": event.confirmed_at.isoformat(),
        "version": event.version,
    }
~~~

This snippet illustrates building a public payload. In practice, schemas should be defined and validated using appropriate tooling or contract tests.

### 7.3. Do Not Publish Every Domain Event

A domain event might exist solely for an internal rule or a handler within the same module. Not every event needs to go onto a broker. Publishing an event adds a contract, consumers, and compatibility responsibilities.

Publish when there is a real cross-boundary collaboration need. Keep internal events internal when they add no value externally.

### 7.4. Do Not Let Integration Events Dictate the Domain Model

A consumer can map integration events into its own model. It should not directly use external schemas as domain entities or make every module depend on a single global event model.

Each bounded context can maintain its own language. Integration events are communication contracts between them, not a shared domain model for everywhere.

## 8. Events Are Not User Notifications

An event can trigger a notification, but the two concepts serve different purposes.

### 8.1. Events Describe Facts; Notifications Deliver Content

Examples:

- OrderConfirmed: business fact about the order.
- EmailConfirmationRequested: request to create an email.
- EmailDeliveryAttempted: an attempt to send the email was made.
- EmailDelivered: provider reported the email was accepted or delivered under the guarantees it provides.

Email delivery states must not be confused with order states. A failed email delivery does not revert an order back to PENDING_PAYMENT.

### 8.2. Notifications Have Their Own Lifecycle

If notification delivery needs tracking, model NotificationDelivery with its own states:

- PENDING;
- SENDING;
- ACCEPTED_BY_PROVIDER;
- DELIVERED if appropriate confirmation exists;
- BOUNCED;
- FAILED;
- CANCELLED.

Do not add EMAIL_SENT, SMS_SENT, or PUSH_SENT to the Order enum if they are independent processes.

### 8.3. Distinguish Sent, Accepted, and Received

An email API returning success may only mean the provider accepted the request. It does not prove the recipient saw the email in their inbox.

Contracts must use accurate states:

- request accepted;
- provider processed;
- delivery confirmed;
- bounced or rejected.

Do not emit EmailDelivered just because an email-sending HTTP request returned 200 if the provider only acknowledged receipt of the request.

## 9. Event Emission Timing and Consistency

An event must reflect a fact that has happened. If emitted too early, consumers may act on uncommitted state.

### 9.1. Do Not Emit Events Before Successful Persistence

An unsafe sequence:

1. emit OrderConfirmed;
2. save Order;
3. save transaction fails.

Consumers received an event inconsistent with authoritative state.

### 9.2. Transactional Outbox

A common approach is saving the domain change and an outbox record in the same transaction:

~~~mermaid
flowchart TD
    A["ConfirmOrder command"]
    B["Database transaction"]
    C["Update Order state"]
    D["Insert OrderConfirmed into outbox"]
    E["Commit"]
    F["Outbox publisher"]
    G["Message broker"]
    H["Consumers"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
~~~

If the transaction commits, both state and outbox record exist. If it rolls back, neither exists. The publisher sends the event after commit.

Outbox typically produces at-least-once delivery: the publisher may send successfully but stop before marking it sent, causing the event to be resent. Consumers still need idempotency.

### 9.3. Event Sourcing Is Not Required to Use Events

A system can store current state in regular tables and publish integration events via an outbox. It does not need to store all events as the primary data source.

Event sourcing is a different architectural choice in which events are the authoritative source for reconstructing state. It adds costs in schema evolution, replay, snapshots, and operations. Do not equate publishing events with event sourcing.

### 9.4. occurred_at and published_at

These two timestamps can differ:

- occurred_at: when the business fact occurred or was recorded;
- published_at: when the publisher sent the event to the broker.

Outbox publishing may lag by seconds or minutes. Consumers should not use message receipt time as business occurrence time if the contract requires when the fact occurred.

If event ordering matters, use aggregate_version or an aggregate-scoped sequence instead of relying solely on timestamps, because clocks across machines can skew and multiple events can share the same timestamp.

## 10. How Consumers Handle Events

Consumers receive events to update models or perform appropriate actions. They must understand the schema, determine relevance, and handle duplicates or out-of-order delivery.

### 10.1. Consumers Depend Only on Public Contracts

Consumers should not:

- directly read the producer's internal tables;
- import the producer's private domain entities or ORM models;
- rely on database column names;
- parse producer logs;
- infer events from a cache change.

Consumers should use the integration event schema and public APIs when additional data is required.

### 10.2. Idempotent Consumers

Message brokers can redeliver an event. Consumers can use `event_id` to avoid applying duplicate side effects:

~~~python
def handle_order_confirmed(event, inbox, reporting):
    if inbox.already_processed(event.event_id):
        return

    with inbox.transaction():
        reporting.mark_order_confirmed(
            order_id=event.order_id,
            version=event.version,
        )
        inbox.record_processed(event.event_id)
~~~

This example assumes the read model update and inbox write share the same transactional unit or an equivalent consistency mechanism. If they reside in separate systems, appropriate duplicate handling and recovery must be designed.

### 10.3. Handling Out-of-Order Events

If a consumer receives version 9 and then version 8, it should not overwrite newer data with an older snapshot. Options include:

- compare aggregate_version;
- ignore older events if the consumer only needs the latest state;
- buffer delta events until ordering is complete;
- query an authoritative snapshot to resynchronize;
- route anomalous events for investigation.

The policy depends on whether events are deltas or snapshots and what level of consistency the consumer needs.

### 10.4. Consumers Must Not Treat Events as Commands

OrderConfirmed announces a fact. The Notification consumer may decide to send an email. However, if email sending fails, it should not ask the producer to re-emit OrderConfirmed as a command. The consumer must manage its own notification lifecycle.

## 11. Event Schemas and Compatibility

Integration events are contracts between components that may be deployed independently. Schemas must be managed like APIs.

### 11.1. Schema Versioning

An event may contain:

~~~json
{
  "event_type": "OrderConfirmed",
  "schema_version": 1,
  "event_id": "evt-882",
  "occurred_at": "2026-12-11T10:15:00Z",
  "order_id": "ORD-42",
  "version": 8
}
~~~

The consumer knows the event type and payload version. Version representation can be a field in the envelope, a subject/version in a schema registry, or another convention. What matters is having a clearly defined version support policy.

### 11.2. Generally Compatible Changes

Adding an optional field can be compatible if:

- older consumers ignore unknown fields;
- the producer does not require older consumers to echo the new field back;
- meanings of existing fields do not change;
- default values or missing-field behavior are defined.

Do not assume every serializer or consumer ignores new fields. Test with the actual technologies in use.

### 11.3. Changes That Can Break Consumers

The following changes usually require a new version or migration path:

- removing or renaming a field;
- changing type or unit;
- changing the meaning of a status;
- turning an optional field into a required one;
- changing event emission timing;
- changing an event from snapshot to delta;
- changing ordering or duplicate guarantees.

Keeping the same JSON shape while changing semantics is still a contract change.

### 11.4. Deprecation and Migration

A rollout path might be:

1. Publish the new event schema or new fields.
2. Have the producer emit per compatibility conventions during transition.
3. Migrate consumers to the new version.
4. Monitor older consumers and confirm none remain in use.
5. Retire the old version per the announced schedule.

Do not remove fields or alter event meaning merely because the producer has been redeployed. Consumers may update on a different schedule.

### 11.5. Schema Registries and Contract Tests

A schema registry can store schemas, versions, and compatibility rules. Contract tests can confirm that the producer emits payloads conforming to the schema and consumers can read supported versions.

A registry does not automatically guarantee business semantics. Teams still need to review whether names, fields, and statuses accurately reflect the facts.

## 12. Security and Privacy in Events

Events can be retained in brokers, dead-letter queues, logs, or analytics systems for long periods. Do not publish data simply because it happens to exist in the aggregate.

### 12.1. Publish Only Necessary Data

For example, OrderConfirmed may only need:

- order_id;
- customer_id if the consumer is authorized and genuinely needs it;
- total amount and currency if needed for reporting;
- timestamp and version.

Avoid sending:

- passwords or tokens;
- payment card data;
- credentials;
- full street addresses or personal data when consumers do not need them;
- stack traces or raw provider responses;
- internal debugging fields.

### 12.2. Consumer Authorization

Not every consumer needs to receive every event or every field. Topics, subscriptions, schemas, or payloads can be separated by purpose and access rights.

If a consumer only needs `order_id` to update an index, there is no need to send the entire customer profile.

### 12.3. Controlled Payload Logging

Do not log raw events if payloads contain sensitive data. Logs can capture `event_id`, `event_type`, `aggregate_id`, and `correlation_id` for tracing, while payloads remain protected under retention and access policies.

### 12.4. Handling Data Subject to Deletion

If events containing personal data are replicated across multiple consumers, define how deletion requests or processing restrictions are carried out under system policy. Immutable events do not mean personal data must be kept forever in every copy.

Designing minimal payloads and using controlled reference identifiers reduces the scope of data that must be managed.

## 13. Testing the Distinction Between Business Events and Implementation Notifications

Testing should confirm that events are emitted at the right time, have stable meaning, and do not depend on implementation details.

| Test Type | What to Verify | Example |
|---|---|---|
| Domain test | Event emits only on valid business transition | OrderConfirmed does not emit if payment is not captured |
| Naming/semantic review | Name describes an occurred fact | PaymentCaptured is not used for timeouts |
| Payload contract test | Payload matches schema and semantics | Money includes currency, timestamp includes time zone |
| Producer contract test | Producer emits published version accurately | OrderConfirmed v1 has all required fields |
| Consumer contract test | Consumer handles supported versions | Consumer ignores new optional fields |
| Idempotency test | Duplicate events do not duplicate side effects | One event_id updates read model only once |
| Ordering test | Older events do not overwrite newer state | Version 8 does not overwrite version 9 |
| Architecture test | Domain does not depend on broker or framework | Order module does not import Kafka client |
| Privacy test | Payload contains no unnecessary sensitive fields | No credentials or card data present |

### 13.1. Testing That Events Emit Only After Transitions

~~~python
def test_order_confirmed_event_is_emitted_after_valid_confirmation():
    order = make_order(status=OrderStatus.PENDING_PAYMENT)
    payment = captured_payment_for(order)

    order.confirm(payment)

    assert order.status is OrderStatus.CONFIRMED
    assert order.pending_events == [
        OrderConfirmed(order_id=order.order_id)
    ]
~~~

For cases where payment has not been captured, tests must confirm the transition is rejected and no OrderConfirmed appears in the event list.

### 13.2. Testing Mapping from Domain Event to Integration Event

~~~python
def test_order_confirmed_maps_to_public_contract():
    event = OrderConfirmed(
        order_id=OrderId("ORD-42"),
        confirmed_at=fixed_time(),
        version=8,
    )

    payload = mapper.to_integration_event(event)

    assert payload["event_type"] == "OrderConfirmed"
    assert payload["schema_version"] == 1
    assert payload["order_id"] == "ORD-42"
    assert payload["version"] == 8
~~~

This test verifies boundary mapping. Public payloads should not depend on internal class names or internal structures unless they are part of the schema.

### 13.3. Testing Against Implementation Leaks

Schemas or payloads can be checked to ensure they do not contain fields such as:

- database_table;
- orm_entity;
- sql_query;
- broker_partition;
- provider_stack_trace;
- internal_retry_counter.

The list should be based on the specific contract. Not all technical metadata is forbidden; `event_id`, `correlation_id`, or `schema_version` can be useful for operations. The goal is separating transport metadata from business content and preventing consumers from depending on implementation details.

## 14. Common Mistakes

### 14.1. Naming Events After Technical Operations

DatabaseRowUpdated or KafkaMessagePublished do not describe business facts. Identify what happened in the domain and name the event accordingly.

### 14.2. Using Events to Request Actions

ConfirmOrder is a command; OrderConfirmed is an event. Using an event as a command leaves consumers unsure whether they received a rejectable request or an occurred fact.

### 14.3. Publishing Events Before Commit

Consumers can act on facts that were never persisted. Use a transactional outbox or appropriate consistency mechanism.

### 14.4. Publishing Raw Database Rows or Aggregates

Consumers will couple to internal schemas and fields. Construct payloads according to a public contract containing only needed data.

### 14.5. Publishing Every Domain Event

Each integration event adds a contract and compatibility cost. Only publish events that have cross-boundary collaboration needs.

### 14.6. Treating Logs as Events

Parsing logs to trigger workflows couples consumers to diagnostic formats. Create dedicated event contracts.

### 14.7. Treating Email Delivery as Order Status

Notification delivery has its own lifecycle. A failed email does not necessarily change an order's state.

### 14.8. Conflating Domain Events and Integration Events

Internal events may carry types and concepts unsuitable for external consumers. Map across a stable integration contract.

### 14.9. Neglecting Schema Evolution

Consumers may deploy slower than producers. Changing types, names, or semantics without a migration path breaks contracts.

### 14.10. Assuming Events Are Delivered Only Once

Brokers and publishers can redeliver. Consumers need idempotency and ordering policies.

### 14.11. Putting Too Much Data in Events

Large payloads with unnecessary data increase security, privacy, and data-coupling risks. Publish only what consumers genuinely need.

## 15. Event Design Process

When you need to announce a change to other components, follow these steps:

1. **Identify the fact:** what happened in the domain?
2. **Identify the owner:** which component has authority to record that fact?
3. **Classify the message:** is this a command, event, query, log, metric, or infrastructure notification?
4. **Identify consumers:** which components need to know, and to make what decisions?
5. **Name it:** use domain terminology expressing what happened.
6. **Design the payload:** include only necessary identifiers, data, and metadata.
7. **Separate internal and public:** translate domain events into integration events if needed.
8. **Choose emission timing:** publish only after the fact is recorded per the contract.
9. **Protect delivery:** outbox, idempotency, ordering, and dead-letter handling where appropriate.
10. **Manage schema:** versioning, compatibility, and deprecation.
11. **Protect data:** minimize payloads and enforce consumer authorization.
12. **Test:** transitions, schemas, mappings, duplicates, ordering, and architecture.

## 16. Review Checklist

Before accepting a message or event, ask:

- [ ] Does the message describe a fact that happened rather than requesting an action?
- [ ] Does it have meaning in the domain language?
- [ ] Is the owner of the fact and schema clear?
- [ ] Can the event name be understood without knowing the framework or broker?
- [ ] Is the event emitted only after a successful transition?
- [ ] Are domain events and integration events distinguished where needed?
- [ ] Does the payload avoid raw database rows, ORM models, or raw provider responses?
- [ ] Are fields, units, statuses, and timestamps semantically clear?
- [ ] Are business metadata and transport metadata separated?
- [ ] Does the event avoid unnecessary sensitive data?
- [ ] Can consumers handle duplicate and out-of-order events?
- [ ] Does the schema have versioning and a compatibility policy?
- [ ] Are logs, metrics, and traces not misused as contracts?
- [ ] Are there contract tests for producers and consumers?

## 17. Key Takeaways

- A business event describes a meaningful fact in the domain that has occurred.
- An implementation notification describes operational activity or technical state of a framework, worker, database, broker, or provider.
- Commands request actions; events announce facts; queries request data; logs, metrics, and traces serve system observability.
- Events need a domain name, an owner, and a contracted payload; do not emit raw database rows or SDK responses.
- Domain events can be mapped to stable integration events at the boundary.
- Events should only be published once the fact has been recorded; transactional outbox coordinates state and message publication.
- Consumers must handle redelivery, out-of-order arrival, and schema evolution.
- Payloads should minimize data and avoid turning transport details into business dependencies.

When events accurately describe domain facts and are separated from implementation notifications, components can collaborate through meaningful contracts. Teams can change brokers, frameworks, logging mechanisms, or operational tooling without forcing business consumers to understand those changes.

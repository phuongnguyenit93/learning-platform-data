# Identifying Publishers, Consumers, and Event Contract Owners

**Chapter:** Communication and Events  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Event-based communication lets components react to what has happened without directly calling each interested component. One module publishes an `OrderConfirmed` event; consumers can update reports, send notifications, or start shipping workflows. The producer does not need to know how many consumers exist, where they run, or what technology implements them.

However, communicating through a message broker does not automatically produce loose coupling. Without clarity on who publishes an event, who consumes it, and who is responsible for its meaning and schema, teams may change payloads without knowing which fields consumers rely on. An event might be misused as a control command, contain unstable internal data, or be emitted multiple times without consumers handling it safely.

Good design must delineate three roles: the **publisher** is responsible for emitting the event and its contract; the **consumer** is responsible for handling the event according to its own needs; and the **event contract owner** is responsible for maintaining its meaning, schema, and compatibility rules. In many systems, the producer team is the contract owner because they own the business fact that occurred, while consumer teams own their handlers and subscriptions. This lesson explains how to define those responsibilities, design stable contracts, and manage the event lifecycle.

## 1. Distinguishing Publisher, Consumer, and Broker

An event flow usually involves three primary components:

- **Publisher:** the component that publishes an event when a business or technical occurrence has happened. The publisher is responsible for emitting the right event with the right semantics and schema.
- **Consumer:** the component that subscribes to the event and performs actions within its own responsibility. The consumer is responsible for message processing, managing its own state, and ensuring safe duplicate handling when needed.
- **Broker or event transport:** the infrastructure that receives, routes, retains, and delivers messages as configured. The broker supports delivery but does not decide the business meaning of an event.

Example when an order is confirmed:

1. Ordering is the publisher of `OrderConfirmed` because it owns the order lifecycle and knows when confirmation has actually occurred.
2. Billing may be a consumer to create an account receivable.
3. Shipping may be a consumer to prepare fulfillment.
4. Notification may be a consumer to send a customer notification.
5. The message broker routes the event to the corresponding subscriptions.

Ordering does not need to directly call Billing, Shipping, and Notification. Each consumer can evolve and deploy independently as long as it continues to understand the `OrderConfirmed` contract.

## 2. Who Owns the Event Contract?

The word "ownership" must be broken down into semantic ownership, processing ownership, and infrastructure responsibility. Without that distinction, teams may assume another team is responsible when a schema changes or a message is mishandled.

### 2.1. The Publisher Owns Event Meaning

The publisher is usually the module owning the business fact. It decides:

- which event occurred and what conditions make it valid;
- when the event is emitted relative to the business transaction;
- the names and meanings of the fields it publishes;
- the schema and compatibility policy;
- how changes are announced, deprecated, and versioned when the contract evolves.

For example, only Ordering has authority to determine that `OrderConfirmed` means the order passed validations and transitioned to a confirmed state. Billing should not emit an event with the same name based on querying `orders.status = 'confirmed'`, because two places would then claim ownership of the same event.

The publisher does not need to know specific consumers or how each consumer handles the event. It maintains a shared contract and announces changes in a controlled manner.

### 2.2. The Consumer Owns How It Uses the Event

The consumer decides:

- whether to subscribe to that event;
- what data to read and persist into its own read model;
- whether to process synchronously or asynchronously;
- how to guarantee idempotency, retries, and error handling;
- how to track progress, offsets, or acknowledgments;
- how to recover and replay when necessary.

Consumers should not ask the publisher to alter event semantics merely to fit the consumer's table structure or internal model. If different data is needed, the consumer can call a published API, use another event, or request an addition with clear justification and compatibility review.

### 2.3. The Platform Team Owns Transport Capability

The platform or operations team may own the broker, topics, clusters, schema registry, access controls, quotas, retention, monitoring, and disaster recovery. They ensure messages are transported per infrastructure commitments.

The broker is not the semantic owner. The fact that a broker stores valid JSON does not prove `OrderConfirmed` has valid business meaning. Schema responsibility and transport responsibility must be documented separately.

### 2.4. Responsibility Matrix

| Activity | Publisher / Contract Owner | Consumer Owner | Platform / Broker Owner |
|---|---|---|---|
| Define event meaning | Primarily responsible | Provides input when needed | Supports shared conventions |
| Define and publish schema | Primarily responsible | Verifies compatibility with needs | Manages registry and technical pipeline if any |
| Emit event at right time | Primarily responsible | Does not decide emission timing | Guarantees transport per configuration |
| Register subscription | Provides required documentation and access | Primarily responsible | Provisions permissions and broker config |
| Handle duplicates and retries | Publishes delivery characteristics | Primarily responsible | Provides acknowledgment, retry, or DLQ capabilities |
| Monitor consumer lag and handler errors | May monitor emission quality | Primarily responsible | Provides infrastructure metrics and alerts |
| Breaking changes | Proposes, announces, and manages versions | Evaluates and upgrades consumer | Supports transition period if needed |

In small organizations, one team may wear multiple hats. Even so, responsibilities should still be stated clearly so there are no gaps during incidents.

## 3. Events Describe What Happened, Not Arbitrary Requests

Event names are usually phrased in the past tense because they announce a fact that occurred: `OrderConfirmed`, `PaymentCaptured`, `ShipmentDispatched`. This helps distinguish events from commands.

| Message Type | Meaning | Example |
|---|---|---|
| Command | Requests a component to perform an action | `ConfirmOrder`, `CapturePayment` |
| Event | Announces that an occurrence has happened | `OrderConfirmed`, `PaymentCaptured` |
| Query | Requests to read information | `GetOrderDetails`, `FindPaymentStatus` |

A command usually has one responsible party that executes it and returns a result or acknowledgment. An event can have multiple independent consumers; the publisher does not dictate what consumers must do. A query requests current data from the data owner or a read model.

Do not name an event `SendEmailNow` if it is really a request instructing Notification to perform an action. Use a command `SendOrderConfirmationEmail` when driving a specific handler, or emit `OrderConfirmed` so consumers independently decide whether to send notifications.

This distinction helps avoid building an event system where the publisher still has to know the exact consumers and their processing order.

## 4. Designing a Stable Event Contract

An event contract must describe the meaning and data consumers are allowed to depend on. Payloads should not be arbitrary copies of a database row or internal object.

### 4.1. Select Information by Business Meaning

For example, `OrderConfirmed` might publish:

```json
{
  "event_id": "evt-01JXYZ",
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "occurred_at": "2026-12-11T09:30:00Z",
  "producer": "ordering",
  "aggregate": {
    "type": "Order",
    "id": "ORD-1042",
    "version": 7
  },
  "data": {
    "order_id": "ORD-1042",
    "customer_id": "CUS-203",
    "total_amount": "1250000.00",
    "currency": "VND",
    "confirmed_at": "2026-12-11T09:29:58Z"
  }
}
```

This is an example of an envelope and payload. Field meanings:

- `event_id` uniquely identifies a logical message so consumers can detect duplicate deliveries.
- `event_type` indicates the event category.
- `event_version` or schema metadata identifies the contract version.
- `occurred_at` is when the event occurred under UTC convention.
- `producer` identifies the emitting source and aids operations.
- `aggregate.id` identifies the related business entity.
- `aggregate.version` can help detect out-of-order events if defined as a monotonically increasing per-aggregate version.
- `data` holds the business data published for consumers.

Not every system needs these exact fields. Agree on a fitting envelope and avoid adding metadata without clear consumers or meaning.

### 4.2. Specify Units, Time Zones, and Null Rules

Data fields must avoid ambiguity:

- Monetary amounts must include a currency code; use decimal strings or a numeric type with precision conventions, avoiding binary floating-point for money.
- Timestamps should specify a time zone and consistent format, typically UTC.
- Missing values should distinguish not-applicable, unknown, and omitted due to schema version.
- Statuses need clear value domains and meanings, without reusing one string across different lifecycles.
- IDs need uniqueness scopes and format rules if consumers create links with them.

A consumer should not have to guess whether `amount=100` means 100 VND or 100.00 currency units, or what local time zone `created_at` uses.

### 4.3. Avoid Exposing Internal Structures

Do not directly send ORM entities, raw database rows, or objects containing internal fields. If Ordering changes how it stores addresses from a single column to a separate table, the event should not force consumers to change if the meaning of the delivery address has not changed.

Payloads should represent the business event, not storage state. Include only data consumers need to react independently. For sensitive data, consider publishing only identifiers and letting authorized consumers retrieve details via controlled APIs.

### 4.4. Distinguish Event Occurrence from Current State

`OrderConfirmed` describes an event at a point in time. It is not necessarily a full snapshot of the order's current state. If the order is later canceled, a consumer receiving the older event must still understand it as an event that happened, not an assertion that the order is currently confirmed.

If a consumer needs to build current state, it must apply the sequence of events in order per state-transition rules, or query the authoritative data source. Never use a single event as a current-state read API unless the contract explicitly declares it a snapshot.

## 5. Defining Publishing and Receiving Boundaries in an Order Example

Suppose the Ordering module owns orders. Upon successful confirmation, it persists state and publishes `OrderConfirmed`.

```mermaid
flowchart LR
    ORDER["Ordering"] -->|"OrderConfirmed"| BROKER["Event broker"]
    BROKER --> BILLING["Billing consumer"]
    BROKER --> SHIPPING["Shipping consumer"]
    BROKER --> NOTICE["Notification consumer"]
    BILLING -->|"PaymentRequested / internal workflow"| PAY["Payment processing"]
```

Ordering is the event owner because it decides when an order is confirmed. Billing, Shipping, and Notification own their own processing. If Billing needs an account receivable, it creates data in the Billing domain; if Shipping needs to prepare delivery, it creates a shipment in the Shipping domain.

Consumers should not write back into the `orders` table to mark their own status. If an order needs to change, they must call an API or send a command to Ordering under the corresponding contract. An event is a notification of a fact; it does not grant write access to the publisher's data.

### 5.1. Who Emits Events in a Multi-Step Process?

Suppose Ordering confirms an order after checking inventory. If confirmation is a decision belonging to Ordering, that module emits `OrderConfirmed` after the order state is saved successfully. Inventory can emit `StockReserved` when it successfully reserves stock; Ordering consumes that event and decides whether to confirm the order.

Do not let Inventory emit `OrderConfirmed` merely because it knows reservation happens to be the final step in the current flow. That shifts semantic ownership of the order to a module that does not own orders.

### 5.2. One Event with Multiple Consumers

Each consumer should process the event according to its own needs and not depend on the execution order of other consumers unless an orchestration contract explicitly states so. For example, Notification should not assume Billing has already finished before sending an email, because the broker can deliver messages to two consumers independently.

If a workflow requires sequential steps, express it through clear events or commands, or use an orchestrator/saga responsible for coordination. Do not rely on subscriber registration order or coincidental processing speeds.

## 6. Schema Ownership and Version Management

The schema is part of the contract. When a publisher alters the payload, consumers can be impacted even if the topic and event name remain unchanged.

### 6.1. Generally Compatible Changes

Some changes are typically compatible if consumers are properly designed:

- adding a new optional field;
- adding metadata that does not alter the meaning of existing fields;
- introducing a new event type that consumers can ignore by policy.

Compatibility also depends on format and schema registry configuration. Consumers can fail if validators enforce an exact set of fields or deserializers reject new fields. Therefore, validate with schema compatibility tools and consumer contract tests.

### 6.2. Changes That Risk Breaking Consumers

- renaming or removing a field in use;
- changing data types or units;
- changing status meanings;
- changing a required field to optional or vice versa;
- changing emission timing semantics or completion guarantees;
- changing the partition key in a way that alters ordering consumers rely on.

A schema change can still parse successfully while altering semantics. For example, changing `total_amount` from pre-tax to post-tax while keeping it a decimal. This is an incompatible contract change even though the structural schema appears unchanged.

### 6.3. Contract Change Process

When changes are needed:

1. The publisher documents the reason and potentially affected consumers.
2. Determine whether the change is structural or semantic and assess compatibility.
3. Where possible, add new fields first, support a transition window, and deprecate old fields after consumers migrate.
4. If semantics change incompatibly, consider a new event type or version instead of silently reusing the old name.
5. Consumer owners test and confirm ability to handle the new version.
6. Monitor consumer lag, deserialization errors, and processing rates before retiring the old version.

The publisher owning the schema does not mean the publisher can change it arbitrarily. They are responsible for coordinating changes and honoring commitments to registered consumers.

## 7. Redelivery, Ordering, and Idempotency

In distributed systems, messages can be redelivered when a consumer finishes processing but its acknowledgment is lost, the consumer restarts, or the broker retries. Design must assume an event can be received multiple times unless the platform and contract guarantee otherwise.

### 7.1. Consumers Need Idempotent Processing

Idempotency means processing the same event multiple times produces no additional side effects beyond the single intended outcome. Consumers can record processed `event_id` values in the same transaction as business changes:

```python
def handle_order_confirmed(event, repository, processed_events):
    if processed_events.contains(event.event_id):
        return

    with repository.transaction():
        if processed_events.contains(event.event_id):
            return

        repository.create_receivable(
            order_id=event.data.order_id,
            amount=event.data.total_amount,
            currency=event.data.currency,
        )
        processed_events.record(event.event_id)
```

Checking and recording `event_id` must be protected by an appropriate transaction or unique constraint so two concurrent executions cannot both produce side effects. The simplified example above assumes the repository provides a transaction spanning both receivables and the processed-events table.

Do not mark an event as processed before the business change commits. If the process crashes after marking processed but before creating the receivable, the consumer might skip the event and lose the side effect.

### 7.2. Event Ordering

Brokers usually guarantee ordering only within a limited scope, such as a partition or message key. If events for the same order must be processed in sequence, the publisher can use `aggregate.id` as the partition key and increment `aggregate.version` on each change.

Consumers must decide how to handle delayed or out-of-sequence versions: ignore older ones, buffer while waiting for preceding ones, reload current state, or route to reconciliation. Do not assume global ordering across all orders or all consumers.

### 7.3. Retries and Dead-Letter Queues

Transient errors can be retried with limits, backoff, and jitter. Schema errors or invalid data typically require different handling: routing to a dead-letter queue, recording the reason, and alerting contract owners to investigate.

Infinite retries can block partitions, increase lag, or repeat unsafe side effects. Operational contracts must define retry policies, maximum attempts, replay procedures, and who handles quarantined messages.

## 8. Ensuring Events Accurately Reflect Business Transactions

A common bug is updating the database and then publishing the event separately:

```python
order_repository.save(order)
event_bus.publish(OrderConfirmed(...))
```

If the database commit succeeds but the process stops before publishing, consumers never receive the event. If publishing succeeds but the database rolls back, consumers receive an event that does not reflect committed state.

Transactional outbox is a common solution: write the business change and the event record in the same database transaction. A background publisher reads the outbox and forwards messages to the broker; once sent successfully, it marks the record as forwarded.

```python
def confirm_order(order_id, repository, outbox):
    with repository.transaction():
        order = repository.get(order_id)
        order.confirm()
        repository.save(order)

        outbox.add(
            event_type="OrderConfirmed",
            aggregate_id=order.id,
            payload={
                "order_id": order.id,
                "customer_id": order.customer_id,
                "total_amount": str(order.total_amount),
                "currency": order.currency,
            },
        )
```

The outbox publisher can resend the same record if it does not know whether the broker received the message before the process crashed. Hence consumers still need idempotency. Outbox reduces divergence between database commits and publishing, but does not provide end-to-end exactly-once delivery across all systems.

## 9. Privacy and Data in Events

Events may be retained, replicated across consumers, replayed, or forwarded to analytics environments. Therefore, publishers must consider what data actually needs to be published.

- Include only data necessary for the event's purpose.
- Avoid sending passwords, tokens, secrets, or unnecessary sensitive data.
- Use reference identifiers if authorized consumers can fetch details through controlled APIs.
- Define retention and access controls for topics, schema registries, logs, and dead-letter queues.
- Consider deletion or restriction requirements for personal data once messages have been replicated across systems.
- Do not log full sensitive payloads merely for debugging convenience.

Consumers are responsible for protecting data after receipt. Publishers are responsible for avoiding over-publication and documenting data classifications in the contract.

## 10. Testing and Observing Event Contracts

An event-driven system needs to verify both payload meaning and delivery behavior.

### 10.1. Publisher Contract Tests

Verify that the publisher:

- emits the right event type when business conditions have occurred;
- does not emit when the business transaction fails;
- produces payloads with required fields, valid types, units, and timestamps;
- assigns a unique event ID per event occurrence;
- produces schemas compatible with supported versions.

### 10.2. Consumer Contract Tests

Verify that the consumer:

- can deserialize the published schema;
- relies only on committed fields and semantics;
- handles duplicate events without duplicate side effects;
- handles older, newer, or out-of-order events per policy;
- distinguishes transient errors from non-retryable errors;
- does not assume another consumer has already processed first.

### 10.3. Schema Compatibility Tests

Run schemas through a registry or verification pipeline to catch breaking changes before consumers are impacted. Schema tests must accompany semantic tests, because a field can keep the same type while changing units or meaning.

### 10.4. Observability

Track key metrics:

- count of events emitted and publish failure rate;
- consumer lag and latency from `occurred_at` to processing time;
- deserialization or schema validation error rate;
- counts of retries, dead-letters, and replays;
- rate of duplicate events detected;
- processing errors by event type and consumer.

Use `event_id`, `correlation_id`, or `causation_id` to link logs and traces across components. Avoid putting sensitive data in correlation fields or logs.

## 11. Common Mistakes in Defining Ownership

| Mistake | Consequence | Remedy |
|---|---|---|
| Consumers redefine event meaning on their own | Consumers interpret events differently | Publisher publishes semantics and canonical examples |
| No owner for the schema | Nobody coordinates changes or handles violations | Document owner and versioning process |
| Publisher knows and calls each consumer | Creates direct coupling and rigid coordination | Emit events for facts that occurred; consumers subscribe independently |
| Events copy full database rows | Internal schemas leak and become hard to change | Publish payloads based on business meaning |
| Using events as arbitrary commands | Publisher still controls consumers and execution order | Distinguish commands, events, and queries |
| Assuming broker delivers exactly once | Side effects duplicate on retries | Idempotent consumers and event ID tracking |
| Changing meaning while keeping schema intact | Consumers still parse but misprocess data | Treat semantic changes as contract changes |
| Sharing one generic topic without conventions | Difficult authorization, versioning, and monitoring | Define clear ownership, naming, and subscriptions |

## 12. Process for Identifying Publishers, Consumers, and Contract Owners

When designing a new event, follow these steps:

1. **Define the business fact.** Write clearly what happened, what conditions make it true, and which module has authority to confirm it.
2. **Choose the publisher.** Assign emission responsibility to the module owning the event and the transaction producing it.
3. **List consumers by need.** What does each consumer need to do when the event happens? Does it truly need this event, or a query/command instead?
4. **Assign a contract owner.** Specify the team responsible for semantics, schemas, versioning, and change notifications.
5. **Design envelope and payload.** Define ID, timestamp, aggregate/version, business data, units, and null rules.
6. **Specify delivery mechanics.** Choose partition key, delivery semantics, retry, idempotency, ordering, retention, and DLQ appropriately.
7. **Ensure consistent emission.** Select outbox or equivalent mechanism if commit and publish must stay synchronized.
8. **Write contract tests.** Test publisher, consumer, and schema compatibility before release.
9. **Publish and observe.** Document owner, registered consumers, operational metrics, and deprecation process.

A minimal ownership record may include: event type, semantic description, publisher/owner, schema location and version, registered consumers, support channel, compatibility policy, retention, and review date. The purpose is so teams know whom to contact before making changes.

## 13. Conclusion

Event-based communication reduces direct-call coupling when publishers and consumers are decoupled through a clear contract. The publisher owns the event and is responsible for its meaning and schema; consumers own their subscriptions, handlers, idempotency, and processing; platform owners are responsible for transport capability. Roles may sit within the same team, yet responsibilities must be explicitly defined.

Name events after occurred facts, publish payloads in business language, specify units and states, manage schemas like APIs, and test compatibility. Combine outbox, bounded retries, idempotent consumers, and operational observability so messages accurately reflect business facts even when distributed systems fail. When ownership and contracts are clear, each producer and consumer can evolve internally with minimal cascading impact.

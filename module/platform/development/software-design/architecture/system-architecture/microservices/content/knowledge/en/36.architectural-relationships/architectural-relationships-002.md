# Microservices and Event-Driven Architecture

**Knowledge Group:** Architectural Relationships in Software Design, System Architecture, and Microservices.

Microservices and Event-Driven Architecture (EDA) are frequently used together, yet they address two distinct architectural dimensions. **Microservices define how a system is partitioned into relatively independent business, data, and deployment units**; **EDA defines how components publish and react to events that have occurred**. A microservices system may communicate primarily via synchronous HTTP/gRPC. A monolithic application may also use internal domain events. Combining the two approaches can reduce temporal coupling between services, while introducing eventual consistency, duplicate delivery, ordering, retries, schema evolution, and cross-system observability requirements.

For example, in e-commerce, Checkout creates an order and emits `OrderCreated`. Inventory reserves stock, Payment processes payment, Fulfillment prepares shipment, and Notification sends alerts. Consumers process at their own pace; Checkout does not need to call and wait for every auxiliary service to finish within the same HTTP request. However, publishing an event does not mean every business step has completed. A process may remain `PENDING`, fail at a later step, and require compensation.

This lesson explains the boundary between microservices and EDA, how to choose sync vs. async, and how to distinguish commands from events, domain events from integration events, queues from pub/sub, EDA from event sourcing, and choreography from orchestration; it then covers transactional outbox, idempotency, ordering, sagas, schema evolution, observability, security, testing, and operations. Examples use Java/Spring Boot and a message broker.

## 1. Two Concepts, Two Architectural Questions

**Microservices** organize a system into services with relatively independent business capabilities, data, contracts, and deployment lifecycles. A service should have:
- A defined bounded context or capability.
- An owner responsible for code, data, and operations.
- Published API/event contracts.
- A database/schema owned by the service.
- Pipelines, SLOs, dashboards, and runbooks.
- The ability to change without requiring all other services to release, provided contracts remain compatible.

**Event-Driven Architecture** organizes communication or triggers work around events representing things that have happened. A producer emits an event; one or more consumers subscribe and process it. Events may travel via queues, pub/sub, an event bus, or a distributed log.

| Question | Microservices | EDA |
|---|---|---|
| How is the system partitioned? | By domain/capability and ownership | Does not define service boundaries by itself |
| Who owns the data? | Service owner | Events publish information across boundaries |
| How do components communicate? | Sync or async | Primarily events/messages |
| How are deployments coordinated? | Per-service contracts | Producer/consumer coexist across schema versions |
| What happens when a consumer is slow? | Sync calls may wait or time out | Broker can buffer; consumer processes later |
| Consistency? | Depends on transaction boundaries | Typically eventual across consumers |
| Observability? | Per service and dependency | Adds publish, delivery, lag, retry, DLQ, and workflows |

**Microservices do not require EDA**, and EDA does not require microservices. A system can use internal domain events inside a modular monolith and publish integration events only when cross-boundary communication is genuinely needed.

## 2. Combining Microservices and EDA

Synchronous flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order
    participant I as Inventory
    participant P as Payment
    participant N as Notification
    C->>O: POST /orders
    O->>I: Reserve stock
    I-->>O: Reserved
    O->>P: Authorize payment
    P-->>O: Authorized
    O->>N: Send confirmation
    N-->>O: Accepted
    O-->>C: Order response
~~~

If all calls sit on the critical path, response time and success depend on Inventory, Payment, and Notification. One slow dependency can stall requests or cause cascading timeouts.

Asynchronous flow:

~~~mermaid
flowchart LR
    C["Client"] --> O["Order Service"]
    O --> DB[("Orders DB + Outbox")]
    DB --> PUB["Outbox Publisher"]
    PUB --> B[("Event Broker")]
    B --> I["Inventory Consumer"]
    B --> P["Payment Consumer"]
    B --> N["Notification Consumer"]
    I --> IDB[("Inventory DB")]
    P --> PDB[("Payment DB")]
    N --> NDB[("Notification state")]
~~~

Order Service writes the order and outbox row in the same local transaction. The publisher forwards events to the broker. Consumers update their own domains and may emit outcome events.

Benefits:
- Producers do not need to know every consumer.
- Consumers can scale and deploy independently if contracts remain compatible.
- The broker buffers messages when consumers pause temporarily.
- Adding new consumers rarely requires modifying the producer.
- Tasks not requiring immediate responses are decoupled from the main request.
- Failure in one consumer does not necessarily fail the order creation request immediately.

Trade-offs:
- Business state is incomplete when the API returns.
- Must handle duplicates, retries, ordering, and poison messages.
- Debugging requires correlating traces across multiple services.
- Users need intermediate states and lookup mechanisms.
- Brokers, schema registries, retention, and on-call duties increase costs.
- Workflows can fail after the initial request was accepted.

EDA reduces synchronous coupling while increasing responsibility for managing state, deadlines, and processing proof.

## 3. Commands vs. Events

A **Command** is a request for a component to perform an action: `ReserveInventory`, `AuthorizePayment`, `CapturePayment`.

An **Event** is a notification that something has happened: `InventoryReserved`, `PaymentAuthorized`, `PaymentCaptured`.

| Characteristic | Command | Event |
|---|---|---|
| Meaning | Request for action | Fact that has occurred |
| Naming | Imperative | Past tense / completed state |
| Recipient | Designated handler | One or more subscribers |
| Outcome | Can succeed or fail | May trigger other events |
| Authority | Receiver decides whether to execute | Producer is accountable for the published fact |

Do not call a command an event merely because it is sent over Kafka. The transport does not change the semantics.

Example:
1. Order Service issues `ReserveStock`.
2. Inventory processes it and emits `InventoryReserved` or `InventoryReservationRejected`.
3. Order Process Manager reacts to the outcome to proceed or cancel the workflow.

`OrderCreated` must mean the order has been created and committed under Order Service's contract, not "please create an order for me". An event should not announce an unexecuted action as though it has already succeeded.

## 4. Domain Events vs. Integration Events

A **Domain event** represents something meaningful inside a bounded context: `OrderPlaced`, `CreditLimitExceeded`, `ShipmentDispatched`.

An **Integration event** is information published across service boundaries for other consumers to react to. It requires a stable contract, schema/versioning, and clear semantics.

Domain events may contain internal details. Do not blindly push raw domain objects onto a broker. A service should map them to integration events tailored to consumer needs.

~~~text
Internal domain event:
  OrderPlaced(orderId, customerId, internalPricingDecision,
              fraudSignals, domainMetadata)

Integration event:
  OrderCreated(eventId, orderId, customerReference,
               currency, totalAmount, occurredAt)
~~~

Do not emit fraud scores, PII, or internal database structures if consumers do not need them. Integration contracts should remain stable around consumption needs rather than mirroring every entity change.

## 5. Event Notification vs. Event-Carried State Transfer

**Event notification** simply signals that a change occurred; consumers call the producer's API if they need details.

~~~json
{
  "eventId": "evt-1001",
  "type": "CustomerAddressChanged",
  "customerId": "cus-42",
  "occurredAt": "2026-11-12T03:00:00Z"
}
~~~

Events are small with minimal data duplication, though consumers depend on API availability and may generate extra synchronous calls.

**Event-carried state transfer** carries the data needed for consumers to update projections without calling back to the producer.

~~~json
{
  "eventId": "evt-1002",
  "type": "ProductPriceChanged",
  "productId": "prd-77",
  "currency": "VND",
  "amountMinor": 125000,
  "version": 18,
  "occurredAt": "2026-11-12T03:05:00Z"
}
~~~

Consumers operate more independently, at the cost of larger payloads and replicated data. Choose based on need:
- Notification when consumers only need to know something changed.
- State transfer when consumers need stable data for offline/independent processing.
- References/tokens when payloads involve sensitive data.
- Version/freshness contracts when consumers cannot rely on stale snapshots.

## 6. Queues, Pub/Sub, and Distributed Logs

**Point-to-point queue:** each message is typically processed successfully by one worker in a group; competing workers increase throughput. Example: email-sending jobs.

**Publish/subscribe:** a producer publishes an event, and multiple independent subscriptions receive the message. Example: `OrderCreated` delivered to Fulfillment and Analytics.

**Distributed append-only log:** events are written by partition and consumers read by offset; consumer groups can replay within retention limits. Example: Kafka.

| Model | Best suited for | What to understand |
|---|---|---|
| Queue | Tasks assigned to workers | Ack, visibility timeout, retries, DLQ |
| Pub/sub | One event with multiple subscribers | Subscriptions, delivery, retention |
| Log/stream | Replay and offset-based processing | Partitions, ordering, offsets |
| Event bus | Routing by type/attributes | Bindings, routing rules, retries |

Brokers do not provide identical guarantees. Managed queues, Kafka, and pub/sub systems have differing semantics. Design around the actual behavior of the product in use; do not assume terms like exactly-once or FIFO mean the same thing across every layer.

## 7. Choosing Synchronous vs. Asynchronous Communication

Do not convert every HTTP call into an event.

| Scenario | Typically Suitable Approach | Reason |
|---|---|---|
| Immediate answer needed | Sync HTTP/gRPC | Clear request/response |
| Small read needing immediate consistency | Sync API | Avoids unnecessary broker overhead |
| Long task, no need to wait | Async command/job | Frees request threads |
| One event with many consumers | Pub/sub event | Producer knows little about consumers |
| Background work that can be retried | Queue/stream | Buffering and retries |
| Building read models | Event-carried state/CDC | Consumers update projections |
| Cross-domain process | Saga/workflow | Tracks state and compensation |

Practical rule: use sync for decisions needing an immediate answer; use async for work that can continue later, fan-out, or temporal decoupling.

If Checkout must verify Inventory reservation before confirming an order, it can call synchronously or issue a command and return a `PENDING` status while the workflow continues asynchronously. The choice reflects UX and business contracts, not technology preference.

## 8. EDA Does Not Mean Event Sourcing

**EDA** means components communicate or trigger processing via events. Primary data can still reside in current-state tables.

**Event sourcing** stores domain changes as a sequence of immutable events; the event store is the historical source of truth. Current state is derived from events, sometimes using snapshots for speed.

| Criterion | Standard EDA | Event Sourcing |
|---|---|---|
| Events | Integration/notification messages | Source of truth for state changes |
| Current state | Current-state DB | Derived from events |
| Replay | Depends on retention/semantics | Core capability |
| Auditing | May need to be added separately | Explicit event history |
| Complexity | Messaging and consistency | Adds event store, replay, upcasters |
| Fit | Decoupling and async workflows | Strong auditing, critical domain history |

You do not need event sourcing just because you use Kafka. A traditional DB + transactional outbox can support EDA without turning the event log into the primary database.

## 9. Event Boundaries and Event Envelopes

Events should be emitted by the service that owns the business fact:
- Orders emits `OrderCreated` when an order is committed.
- Payments emits `PaymentAuthorized` when the provider confirms authorization per contract.
- Inventory emits `StockReserved` when a reservation succeeds.
- Fulfillment emits `ShipmentDispatched` when a shipment is handed over as defined.

Do not let another service read a database table and emit events on the owner's behalf.

An event contract should specify:
- Event type and owner.
- Unique event ID.
- Aggregate ID and version.
- Schema version.
- `occurredAt`/`publishedAt` as needed.
- Correlation/causation IDs.
- Payload and semantics.
- Partition key/ordering expectations.
- PII classification, retention, and compatibility policy.

Example envelope:

~~~json
{
  "eventId": "evt-01JXYZ",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "source": "orders-service",
  "subject": "orders/ord-123",
  "occurredAt": "2026-11-12T03:00:00Z",
  "publishedAt": "2026-11-12T03:00:01Z",
  "correlationId": "corr-789",
  "causationId": "cmd-456",
  "traceparent": "00-...",
  "data": {
    "orderId": "ord-123",
    "customerRef": "cus-42",
    "currency": "VND",
    "totalMinor": 125000
  }
}
~~~

Metadata supports routing, idempotency, tracing, and auditing. Payload carries necessary business data. Do not place secrets, tokens, or raw PII in events unless consumers require them.

## 10. Transactional Outbox: Bridging DB Commits and Publishing

A classic failure:
1. Order Service writes to Orders DB successfully.
2. Process crashes before publishing `OrderCreated`.
3. The order exists, but consumers never receive the event.

If you publish first and then the DB rolls back, consumers may process an event for a nonexistent record. This is the dual-write problem between a database and a broker.

**Transactional outbox** writes business state and the event in the same DB transaction:

~~~mermaid
flowchart TD
    A["Create order"] --> T["One DB transaction"]
    T --> O[("Orders table")]
    T --> X[("Outbox table")]
    X --> P["Outbox publisher"]
    P --> B[("Broker")]
    B --> C["Consumers"]
~~~

Flow:
1. Begin transaction.
2. Write Order.
3. Write event into Outbox.
4. Commit once.
5. Publisher reads unsent rows and publishes.
6. Mark published safely.
7. Consumers process idempotently.

If a crash occurs after publishing but before marking, the event may be sent again. An outbox does not by itself guarantee end-to-end exactly-once delivery; it closes the gap between DB commit and intent to publish. Consumers still need idempotency.

### 10.1. Sample Outbox Table

~~~sql
CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id   VARCHAR(100) NOT NULL,
    event_type     VARCHAR(200) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload        JSONB NOT NULL,
    occurred_at    TIMESTAMPTZ NOT NULL,
    published_at   TIMESTAMPTZ,
    attempts       INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (occurred_at)
    WHERE published_at IS NULL;
~~~

This schema is a PostgreSQL example. Production systems may use leases/claims, row locking, CDC connectors, or log-based publishers to prevent multiple publishers from processing the same row. Retention, partitioning, and cleanup are needed per audit policies.

Publishers should have bounded retries, backoff, stable event IDs, backlog/oldest-age metrics, and poison-row handling so one bad event does not block the entire table.

## 11. Java/Spring Boot: Writing Domain State and Outbox in a Transaction

~~~java
import java.time.Instant;
import java.util.UUID;

record CreateOrderCommand(
    String customerId,
    long totalMinor,
    String currency
) {}

record OrderCreated(
    UUID eventId,
    String orderId,
    String customerId,
    long totalMinor,
    String currency,
    Instant occurredAt
) {}

@Service
class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    OrderApplicationService(
        OrderRepository orders,
        OutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public String create(CreateOrderCommand command) {
        Order order = Order.create(
            command.customerId(),
            command.totalMinor(),
            command.currency()
        );
        orders.save(order);

        var event = new OrderCreated(
            UUID.randomUUID(),
            order.id(),
            command.customerId(),
            command.totalMinor(),
            command.currency(),
            Instant.now()
        );

        outbox.save(OutboxRecord.from(
            event.eventId(),
            "OrderCreated",
            1,
            serialize(event)
        ));

        return order.id();
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Cannot serialize event", e);
        }
    }
}
~~~

This example assumes the repositories share a transaction manager and the same database. If the outbox resides in a different DB, this transaction is not atomic. Timestamps should follow system conventions rather than letting clients arbitrarily dictate business timestamps.

## 12. Consumer Idempotency and Inbox

Brokers can deliver a message multiple times:
- Consumer finishes processing, but the ACK fails.
- Process crashes before committing offsets.
- Publisher times out and resends.
- Outbox publisher crashes after publishing.
- Broker retry policies redeliver the message.

Consumers should be **idempotent**: processing the same event multiple times produces no additional business side effects.

An Inbox table:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same local transaction:
1. Insert the event ID into the Inbox.
2. On unique conflict, the message was already processed; skip.
3. On new insert, apply domain changes.
4. Commit Inbox and state in the same transaction.
5. ACK/commit offset according to broker semantics.

If marking processed and updating the domain occur in separate transactions, a crash between steps can lose work. The Inbox and business update must be atomic in the same data store or have an equivalent recovery protocol.

~~~java
@Service
class InventoryEventHandler {
    private final InboxRepository inbox;
    private final InventoryRepository inventory;

    InventoryEventHandler(
        InboxRepository inbox,
        InventoryRepository inventory
    ) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void handle(InventoryReservationRequested event) {
        boolean firstDelivery = inbox.tryInsert(
            "inventory-reservation",
            event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserve(event.orderId(), event.items());
    }
}
~~~

This is a simplified example. A reservation rejected due to insufficient stock is a business outcome that should be persisted and emitted as an event, not thrown as an exception for infinite retries. If a consumer calls a payment provider, a local Inbox cannot be atomic with the provider; idempotency keys, workflow state, and reconciliation are needed.

## 13. Delivery Semantics

**At-most-once:** messages may be lost but are not redelivered under that mechanism. Suitable only for expendable data.

**At-least-once:** messages are delivered one or more times until acknowledged per policy. Common because it reduces message loss risk, though consumers must handle duplicates.

**Exactly-once:** scope must be specified. A broker may support transactions/idempotent producers within its own boundaries, but it cannot automatically guarantee that databases, payment providers, and emails produce side effects only once.

Business workflows require:
- Stable event IDs.
- Business-level idempotency keys.
- Inbox/outbox.
- Clear transaction boundaries.
- Deduplication and reconciliation.
- Bounded retries.
- Provider idempotency when supported.

Do not rely on an "exactly-once" label to skip controls in systems outside the broker.

## 14. Ordering, Partition Keys, and Versions

Suppose an Order has:
- `OrderCreated` version 1.
- `OrderConfirmed` version 2.
- `OrderCancelled` version 3.

If a consumer receives `Cancelled` before `Confirmed` due to retries or differing partitions, state can become corrupted.

Strategies:
- Partition by aggregate ID so events for the same aggregate land in the same partition.
- Attach monotonically increasing sequences/versions.
- Consumers check the expected version.
- Buffer early events if prior versions are missing.
- Deduplicate and reconcile when gaps occur.
- Do not assume ordering across different aggregates.

Kafka guarantees order within a single partition, not across an entire topic or cluster. A FIFO queue has different semantics and limits. Choose brokers and keys based on the business ordering you need to preserve.

If a projection only needs the latest state, older events may be skipped by version. However, if events are business facts to be recorded in a ledger, dropping older events can lose valid transactions. Distinguish state replication from fact processing.

Do not rely solely on wall-clock timestamps for ordering when multiple producers/regions experience clock skew. Aggregate versions issued by the owner are generally more reliable.

## 15. Retries, Backoff, and Dead-Letter Queues

Not all errors should be retried:
- Transient network timeouts can be retried.
- Rate limits can be retried after a specified delay.
- Unavailable databases can be retried with limits.
- Malformed schema payloads are permanent errors.
- Business rejections like insufficient stock should not retry indefinitely.
- Authorization denials usually require configuration fixes.

Policies should:
1. Classify transient vs. permanent errors.
2. Retry with exponential backoff and jitter.
3. Enforce max attempts or max delivery age.
4. Record attempt/error metadata.
5. Route poison messages to a DLQ/quarantine.
6. Alert on DLQ depth and oldest message age.
7. Inspect, fix data/code, and replay under control.

DLQs may contain PII and transactions; they require encryption, retention policies, and access controls. Do not log full sensitive payloads.

Immediate retries can trigger retry storms. Cap concurrency, use backoff, circuit breakers, and backpressure to protect dependencies. Never infinitely retry a permanent validation error.

## 16. Sagas: Multiple Local Transactions in One Workflow

A transaction spanning multiple microservices generally does not fit within a single shared ACID transaction. A **Saga** splits the process into local transactions; each step emits events/commands and executes business compensation if a failure occurs.

Example:
1. Orders creates a `PENDING` order.
2. Inventory reserves stock.
3. Payments authorizes.
4. Orders confirms.
5. Fulfillment starts.

If Payment is declined, Orders instructs Inventory to release stock and marks `OrderRejected`.

~~~mermaid
sequenceDiagram
    participant O as Order
    participant I as Inventory
    participant P as Payment
    O->>I: ReserveInventory
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment
    P-->>O: PaymentRejected
    O->>I: ReleaseInventory
    I-->>O: InventoryReleased
    O-->>O: OrderRejected
~~~

**Compensation does not turn back time.** If funds were captured, a refund may be needed; if goods shipped, a return process is required. Some side effects cannot be completely reversed.

Every saga needs:
- Saga ID/correlation ID.
- State and current step.
- Timeouts/deadlines.
- Idempotency for commands/events.
- Compensation and retry policies.
- An owner when compensation fails.
- Reconciliation for indeterminate states.

If the Payment provider times out after sending an authorization request, you do not know whether the provider authorized it. Before retrying, query/reconcile using the idempotency key; sending a new request could cause a duplicate authorization.

## 17. Choreography and Orchestration

**Choreography:** each service reacts to events and emits subsequent events with no central coordinator.

Benefits: domain owners retain control of actions; suits fan-out and simple flows. Trade-offs: multi-branch workflows are hard to visualize, event chains are tough to debug, and overall state is scattered.

**Orchestration:** a saga orchestrator/process manager holds state and sends commands to participants.

Benefits: overall flow, timeouts, and compensation are clearer. Trade-offs: an important coordinator needs HA, risks absorbing too much domain logic, and requires workflow versioning.

| Criterion | Choreography | Orchestration |
|---|---|---|
| Coordination | Distributed via events | Workflow owner |
| Best suited for | Simple flows, fan-out | Multi-step/branching flows |
| Observability | Needs correlation/flow views | Centralized workflow state |
| Risks | Tangled event chains | Coordinator becomes a bottleneck |
| Testing | Testing event interactions | Testing a state machine |

When simply fanning out an event to three independent consumers, choreography is natural. When there are multiple steps, compensations, timeouts, and manual interventions, orchestration is usually clearer. An orchestrator should send commands through contracts rather than directly accessing participant databases.

## 18. Eventual Consistency and User Experience

When Order Service commits an order and emits `OrderCreated`, Inventory/Payment process afterward. For a brief window:
- Orders shows `PENDING`.
- Inventory is `RESERVING`.
- Payment has no transaction yet.
- Notification has not been sent.

This is eventual consistency if the system converges to a valid state once events are processed.

Define:
- Which intermediate states do users see?
- How long is normal?
- What is the freshness SLO?
- How are deadline breaches alerted/escalated?
- Are retries/replays supported?
- If a step is rejected, what is the overall status?

Eventual consistency is no excuse for indefinitely inconsistent data. Deadlines, lag tracking, reconciliation, and procedures for non-converging states are mandatory.

If an API returns after saving a `PENDING` order, it can use a response like:

~~~json
{
  "orderId": "ord-123",
  "status": "PENDING",
  "statusUrl": "/orders/ord-123",
  "acceptedAt": "2026-11-12T03:00:00Z"
}
~~~

Clients poll status with backoff, receive webhooks, SSE/WebSockets, or push notifications depending on the use case. The contract must clarify that `202 Accepted` means the request was accepted, not that payment/order fulfillment is complete.

## 19. Idempotency Keys for Requests and Side Effects

A client might time out after the server commits an order and resend the `POST`. Without idempotency, two orders could be created.

The server stores:
- Idempotency key.
- Client/tenant scope.
- Payload hash.
- Outcome/resource ID.
- Processing state.
- Policy-based expiry.

Same key and same payload returns the prior outcome. Same key with a different payload reports a conflict.

Distinguish:
- Command ID prevents reprocessing the same request.
- Event ID prevents duplicate event delivery.
- Business idempotency key prevents duplicate business side effects, such as capturing payment for the same order/attempt.

Keys must remain stable across retries of the same operation; do not generate a new UUID on each client retry.

## 20. Schema Evolution and Versioning

Producers can deploy independently of consumers, so schemas must support multiple coexisting versions.

Principles:
- Adding optional fields with clear defaults/semantics is typically easy to keep compatible.
- Do not change an existing field's meaning while keeping its name.
- Do not reuse deleted Protobuf field numbers.
- Handle unknown enums/fields according to the actual serializer.
- Version events when making semantic or contract-breaking changes.
- Keep fixtures from historical versions still within retention.
- Maintain deprecation policies and consumer inventories.

Passing schema validation does not guarantee semantic compatibility. Changing an amount from major currency units to minor units may still pass as an integer while causing consumers to miscalculate.

A schema registry can enforce backward, forward, full, or transitive compatibility depending on configuration. Know the exact mode and serializer running—do not rely solely on schema registration succeeding.

Options:
- Add compatible fields, keeping the event type.
- Create a new event type when semantics change significantly.
- Use adapters/upcasters when replaying historical events.
- Dual-publish during a migration window only when event identity and consumer policies prevent duplicate side effects.

## 21. Consumer Groups, Scaling, and Backpressure

In Kafka, consumer groups divide partitions among workers:
- Active consumers in a group are capped by the number of partitions.
- Adding more consumers than partitions does not increase parallelism.
- Restarts/rebalances can temporarily pause processing.
- Slow consumers increase lag.
- Key-based ordering within a partition must be preserved if business logic depends on it.

Monitor:
- Consumer lag per partition.
- Oldest unprocessed event age.
- Processing latency.
- Rebalance frequency/duration.
- Errors/retries/DLQs.
- Throughput.
- Offset commits and duplicate behavior.

When producers outpace consumers, backlogs grow. Brokers buffer messages, though capacity is finite. Options include rate-limiting producers, increasing concurrency within capacity, batching, capping in-flight work, pausing partitions, separating priorities, and scaling downstream.

Do not scale workers unboundedly: too many consumers can overwhelm DB pools. Never drop critical events just to reduce lag; use audited replay/reconciliation instead.

## 22. Event Time vs. Processing Time

An event has multiple timestamps:
- Occurred time: when the business fact happened.
- Published time: when it entered the broker.
- Consumed time: when a consumer received it.
- Processed time: when a consumer finished.
- Committed time: when state/offset was confirmed.

These distinctions help separate producer delays, broker delays, and consumer processing delays.

For stream analytics, events may arrive late or out of order. A watermark indicates the point in time by which events are considered relatively complete; it does not automatically resolve late events. Late-event policies must state whether to update results, route to side outputs, or drop.

Do not use client timestamps as the sole source for ordering/auditing if clients can send skewed clocks.

## 23. Cross-Event-Flow Observability

An HTTP request carries trace context; when emitting events, propagate appropriate context so consumers can stitch the flow together.

Metadata should include:
- `traceparent`/tracing context.
- `correlationId` for the workflow.
- `causationId` for the direct parent event/command.
- Unique `eventId`.
- `aggregateId`/version.
- Producer/consumer identity.
- Schema version.

Dashboards should monitor:
- Publish rate/errors.
- Outbox backlog and oldest age.
- Broker availability/throughput.
- Consumer lag and processing duration.
- Retry attempts and DLQ depth.
- Duplicate/dedup counts.
- End-to-end business completion time.
- Event age from `occurredAt` to `processedAt`.
- Sagas/workflows `PENDING` past deadline.

A healthy broker with consumers failing to commit offsets or business state failing to converge is still a business failure. Traces are subject to sampling and retention; critical transactions still require durable business audit records linked to `eventId`/transaction IDs.

## 24. Security and Privacy

A broker is a communication plane holding data consumed by many services. Require:
- Authentication for producers/consumers.
- Authorization by topic/queue/action.
- TLS/mTLS and encryption at rest.
- Key/secret lifecycles.
- Classification of PII/secrets in payloads.
- Data minimization.
- Purpose-bound retention/TTL.
- Auditing of access and ACL changes.
- Schema validation.
- Access controls on DLQ/replay/exports.

A consumer that does not need a full address can receive only a customer reference. If data is needed, it can call an authorized API or receive an appropriate projection.

Published events can be hard to recall because multiple consumers store copies. Deleting a topic does not erase downstream copies, backups, or data lakes. Design minimal payloads and retention before publishing.

## 25. Common Failure Modes

| Failure Mode | Symptom | Control |
|---|---|---|
| DB commits, event lost | Consumers unaware of new record | Transactional outbox/CDC |
| Duplicate event sent | Duplicate side effects | Event ID, Inbox, idempotency |
| Out-of-order events | State regression | Partition keys, versions/sequences |
| Consumer crash | Lag/backlog grows | Retries, restarts, autoscaling, alerts |
| Poison message | One record fails repeatedly | DLQ/quarantine, inspect/replay |
| Schema incompatibility | Consumer fails to parse | Contract tests, schema policies |
| Retry storm | Dependency overloaded | Backoff, jitter, rate limits |
| Lost correlation | Cannot trace workflow | Trace context, correlation/causation |
| Split-brain producer | Conflicting/duplicate events | Single ownership, fencing |
| Event loop | A emits B, B re-emits A | Causal design, loop guards |
| Side effect timeout | Outcome unknown | Provider idempotency, reconciliation |
| Broker outage | Publish/consume stops | Outbox backlog, HA, recovery plan |

Good design assumes a process can crash at any moment: before publishing, after publishing, before DB commit, after a side effect, and before ACK. Each point requires a clear recovery state.

## 26. CDC and Event-Driven Integration

Change Data Capture reads changes from a database transaction log and emits streams. It is useful when integrating legacy systems whose code is hard to modify, syncing read models/search/data platforms, or avoiding direct dual writes.

However, CDC typically emits database changes without inherent business semantics. A row update does not inherently prove `OrderConfirmed` in a business sense.

Distinguish:
- Business event: domain meaning published by the owner.
- CDC record: storage-layer change.
- Integration event: contract designed for other consumers.

CDC can transport an outbox table, preserving business semantics while leveraging the transaction log. Avoid exposing entire internal tables as long-term contracts if schemas are not designed for consumers.

## 27. Replay and Rebuilding Read Models

Replay is useful when a consumer bug is fixed, projections need rebuilding, new consumers are added, or migrating brokers/data stores.

Preparation needed:
- Sufficient retention or archives.
- Readable historical schemas.
- Upcasters/adapters.
- Idempotency/replay mode.
- Replay rate throttling so production is not choked.
- Checkpoints and resume capability.
- Post-replay reconciliation.
- Separating side effects from projection rebuilds.

Replay must never re-send emails, payments, or shipments as newly occurring events. Consumers must separate projection-rebuild mode from side-effect mode; use separate consumer groups/sinks or replay adapters lacking external action permissions.

## 28. Testing Producers and Consumers

A test strategy should span multiple layers:

**Unit tests**
- Domain events are created accurately on valid state transitions.
- No events are emitted when business transactions fail.
- Payloads carry accurate semantics.

**Component tests**
- Outbox rows and domain records commit in the same transaction.
- Publisher claims/retries properly.
- Inbox and business updates are atomic.
- DLQ/invalid payloads are classified correctly.

**Contract tests**
- Producer schemas remain compatible with consumer versions.
- Consumers handle unknown optional fields/enums.
- Semantic fixtures verify currency/status/version values.

**Integration tests**
- Real brokers/serializers/partitions.
- Offset/ack/retry behavior.
- Duplicate delivery and consumer restarts.
- Publisher crash windows.

**End-to-end tests**
- Critical cross-service journeys.
- Saga success and compensation.
- Workflow timeouts/replays.
- Data reconciliation.

Do not test only the happy path. Crashes, retries, and duplicates usually determine whether EDA is safe. With Java, Testcontainers can spin up real PostgreSQL and brokers for integration tests; there is no need to launch that infrastructure for every unit test.

## 29. Choosing Choreography or Orchestration

Ask:
- How many steps and branches are there?
- Are compensation and timeouts complex?
- Is centralized auditability of overall workflow state needed?
- Does a single team own the workflow?
- Can consumers react independently?
- Is there a risk of hard-to-follow event chains or loops?
- Is manual intervention needed?

If simply fanning out one event to three independent consumers, choreography is natural. If there are many steps, compensations, timeouts, and overall state tracking, orchestration can be clearer.

Do not let an orchestrator directly access every service's database. It issues commands through contracts; each domain retains ownership of its transactions and data.

## 30. When Not to Use EDA

EDA may be unsuitable when:
- The application is small with few domains and simple transactions.
- Users need the final outcome within a single short request.
- The team lacks operational capacity for brokers, consumers, and replay.
- Event flows do not genuinely reduce coupling.
- Consumers immediately call back to the producer upon every event.
- Sensitive data cannot easily be distributed across multiple copies.
- Strong multi-step consistency is required without suitable workflow/compensation designs.
- Message volume is low, yet a broker introduces heavy infrastructure and operational work.

You can start with a modular monolith using internal domain events and promote selected events to integration contracts when needed. Do not stand up a broker before defining business flows and semantics.

## 31. Case Study: Event-Driven Checkout

**Context:** Checkout calls Inventory, Payment, and Notification in a single request. Slow Notification causes user timeouts even after the order is created.

Design:
1. Checkout creates a `PENDING` order and an outbox event in one transaction.
2. The API returns the status with the order ID.
3. Inventory consumer receives `ReserveInventory`.
4. Inventory emits `InventoryReserved` or `InventoryRejected`.
5. Saga coordinates Payment authorization.
6. Upon Payment confirmation, Order transitions to `CONFIRMED`.
7. Notification consumer sends alerts independently.
8. If Payment fails, the saga releases inventory and marks the order rejected.
9. Dashboards track order completion time, queue age, payment uncertainty, and DLQs.

Success criteria:
- No events lost after DB commit.
- Duplicates do not create duplicate reservations or payments.
- Orders do not stay `PENDING` indefinitely.
- Provider timeouts are reconciled.
- Users see accurate status.
- Notification failures do not corrupt order state.
- DLQ/replay/compensation runbooks exist.

EDA decouples notifications from the critical transaction without eliminating responsibility for workflow management.

## 32. Case Study: Notification Consumer

Order Service emits `OrderConfirmed`. Notification Service consumes the event and sends emails/push notifications.

Issues to address:
- Duplicate emails: idempotency by event/recipient/template.
- Provider timeout after email sent: reconcile if the provider supplies a delivery ID.
- Template changes: decouple template logic from the event contract.
- Consent changes: check current policies per contract.
- Queue backlog: freshness SLOs and alerts.
- Historical replay: avoid unintended resending of emails.

Notifications can run asynchronously, though business policies and user consent still govern whether to send.

## 33. Case Study: Analytics Consumer and Read Models

`OrderCreated`/`PaymentCaptured` can update analytics dashboards:
- Consumers read events independently.
- Normalize and aggregate data.
- Write to warehouse/read models.
- Tolerate eventual consistency of a few minutes if reporting allows.

If Analytics lags, Checkout must not block. However, broker retention must suffice, pipelines need checkpoints, replays must not double-count revenue, late events must update the proper business time, and dashboards must display freshness.

This is the fan-out benefit: producers do not need to call Analytics synchronously during transactions.

## 34. Migrating Step by Step from Synchronous to EDA

Do not rewrite every flow at once:
1. Inventory synchronous calls and critical paths.
2. Select tasks that do not need immediate results.
3. Define event fact/command semantics.
4. Establish contracts and owners.
5. Add an outbox to the producer.
6. Build an idempotent consumer.
7. Add workflow states and a status API.
8. Measure end-to-end latency, lag, and business completion.
9. Run shadow/comparison tests if applicable.
10. Remove old sync calls once evidence confirms readiness.
11. Drill broker outages, duplicates, replays, and DLQs.

Starting with Notification or Analytics is usually easier than an irreversible financial step. Choose a pilot with a bounded blast radius.

## 35. Costs and Operations

EDA adds brokers/managed messaging, networking, serialization, schema registries, outbox/inbox tables, consumer compute, DLQ/replay tooling, telemetry, and on-call load.

It can reduce synchronous coupling, offload the critical path, and let consumers scale independently. Yet if event volumes are low, consumers are few, and all flows need immediate responses, a broker can be pure overhead.

Measure:
- Cost per event and per completed workflow.
- Broker storage/retention.
- Consumer idle capacity.
- End-to-end processing latency.
- Backlog age.
- Retry/DLQ rates.
- Operational toil and incident impact.

Do not add Kafka just because you have microservices. Managed queues or an outbox + worker may suffice for smaller use cases.

## 36. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Using events for all communication | Hard to debug, unnecessary eventual consistency | Choose sync/async by need |
| Emitting events before DB commit | Consumers see nonexistent state | Transactional outbox |
| DB write then direct publish without outbox | Events lost on crash | Outbox or CDC |
| Non-idempotent consumers | Duplicate side effects | Inbox/idempotency keys |
| Relying on timestamps for ordering | Clock skew/late events | Aggregate versions/sequences |
| One topic for every domain | Hard to manage permissions and contracts | Ownership-aligned topics |
| Events carrying entire entities | Data exposure/schema coupling | Minimal payloads |
| Consumers calling back producer every time | Async degrades into sync dependency | Read models/state transfer |
| Infinite retries | Poison messages/retry storms | Backoff, max attempts, DLQ |
| Not monitoring lag | Business workflows hang | Freshness/business SLOs |
| Equating event sourcing with EDA | Wrong complexity level | Separate source of truth from transport |
| Sagas without compensation | Stuck workflows | State machines/recovery |
| Replay triggering side effects | Duplicate emails/payments/shipments | Replay-safe consumers |
| Treating schema registry pass as enough | Semantic mismatches | Contract tests |
| Overly long choreography chains | Hard-to-understand flows | Orchestrator when appropriate |
| Events without owners | Unexpected breaking changes | Catalog and contract owners |

## 37. Practice Exercises

**Exercise A — Choosing sync or async:** Checkout calls Inventory, Payment, Notification, and Analytics. Classify which steps require an immediate response and which can be event-driven. Explain the UX and SLO impacts.

**Exercise B — Commands/events:** For `ReserveInventory`, `InventoryReserved`, `CapturePayment`, and `PaymentCaptured`, classify each as a command or event and identify the producer/owner.

**Exercise C — Outbox crash:** The DB commits successfully, the publisher sends the event, and then crashes before marking it published. Describe the duplicate delivery and how consumers prevent duplicate side effects.

**Exercise D — Inbox atomicity:** A consumer inserts into `processed_messages` and crashes before updating Inventory. Propose a transaction boundary to avoid losing work.

**Exercise E — Ordering:** `OrderCreated` v1, `OrderConfirmed` v2, and `OrderCancelled` v3 arrive out of order. Design partition keys, aggregate versions, and gap handling.

**Exercise F — Saga:** Payment authorization succeeds, but the response times out; Inventory reservation expires. Build a state machine, reconciliation, and compensation to avoid erroneous captures/refunds.

**Exercise G — Schema evolution:** Producer adds a new `PaymentState` enum value; an older consumer uses a strict deserializer. Propose a contract/versioning and rollout sequence.

**Exercise H — Event sourcing:** Compare Orders using state tables + outbox versus an event-sourced aggregate. Identify audit/replay requirements that justify event sourcing.

**Exercise I — Consumer lag:** Kafka lag grows continuously while the broker remains healthy. Design dashboards, alerts, backpressure, and scaling without overloading the DB.

**Exercise J — Privacy:** An event containing email/address is broadcast to 12 consumers and a data lake. Design data minimization, retention, deletion, and audit policies.

**Exercise K — Replay:** Rebuild an Order Read Model from 30 days of events. Design consumer groups, checkpoints, rate limits, and safeguards to avoid resending emails/payments.

**Exercise L — Choreography:** A process involves 8 events and 5 services. Sketch the dependency graph, highlight observability blind spots, and identify when to switch to an orchestrator.

**Exercise M — Migration:** Move Notification from sync to async. Write a plan covering outbox, idempotency, consent, DLQs, freshness SLOs, and rollback.

**Exercise N — Failure drill:** The broker stops accepting publishes for 10 minutes and recovers. Define outbox backlog behavior, recovery capacity, retries, and return-to-normal criteria.

## 38. EDA Design Checklist for Microservices

1. Clear service boundaries and owners aligned with bounded contexts.
2. Distinguish commands, domain events, and integration events.
3. Define semantics: when events are emitted and what facts they prove.
4. Choose queues/pub-sub/logs based on delivery and replay requirements.
5. Determine sync/async based on UX and business deadlines.
6. Event envelopes include ID, schema version, correlation, and causation.
7. Use outbox/CDC to prevent losing events between DB commit and publish.
8. Consumers are idempotent via Inbox or equivalent mechanisms.
9. Define ordering via aggregate/partition keys and versions.
10. Bounded retries/backoff/DLQs with clear ownership.
11. Sagas/workflows include timeouts, compensation, and reconciliation.
12. Eventual consistency has freshness SLOs and user-facing states.
13. Schema evolution includes compatibility tests and deprecation policies.
14. Safe replay without re-executing external side effects.
15. Cross-workflow observability with traces/correlation and business metrics.
16. Security/privacy: least privilege, data minimization, retention.
17. Capacity/backpressure protecting brokers and downstream systems.
18. Integration tests simulating duplicates, crashes, reordering, and provider timeouts.
19. Runbooks for lag, DLQs, outbox backlogs, and replays.
20. Measure TCO of brokers, storage, telemetry, and operational effort.

## 39. Key Takeaways

- **Microservices partition systems by ownership and deployment boundaries; EDA organizes communication through events.** The two approaches complement each other but are not synonymous.
- **Not every call should become an event.** Sync fits when immediate answers are needed; async fits background tasks, fan-out, and independent processing.
- **Commands request actions; events announce facts that occurred.** Clear semantics prevent consumers from misinterpreting business state.
- **Domain events and integration events serve different purposes.** Do not expose internal structures or sensitive data.
- **Transactional outbox** reduces the risk of lost events after DB commits; **Inbox/idempotency** handles duplicate delivery.
- **At-least-once delivery is common**, so consumers must be idempotent. Exactly-once must be bounded to its practical scope.
- **Ordering is only guaranteed within the broker's defined scope**, typically per partition/key; use aggregate versions to verify business order.
- **Sagas** coordinate multiple local transactions; compensation does not turn back time.
- **Eventual consistency requires deadlines and reconciliation**, not open-ended waiting.
- **Event sourcing differs from EDA**; an event store is not required as the source of truth simply because you use a broker.
- **Schema evolution and replay** are part of the contract.
- **Observability must follow business workflows**, not just broker health.
- **Security and privacy must be designed before events fan out to many consumers.**
- **EDA carries a baseline cost and operational overhead**; use it when it solves real needs.

Combining microservices with event-driven architecture adds value when **each service clearly owns a capability, publishes events with clear business meaning, and consumers process independently within declared consistency boundaries**. Success lies not in the number of topics or brokers, but in the system's ability to withstand delays, duplicates, failures, and version changes while preserving accurate business state and user experience.

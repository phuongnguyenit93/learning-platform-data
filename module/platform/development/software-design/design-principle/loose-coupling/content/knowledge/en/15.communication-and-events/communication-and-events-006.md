# Evaluating Callback Queries and Coupling Created After Receiving Events

In event-driven architecture, one component emits an event to announce that something has happened; consumers receive the event and carry out their own responsibilities. However, after receiving an event, a consumer sometimes calls back to the emitting service to retrieve additional data. For example, `OrderConfirmed` only contains `orderId`, so the email consumer calls `OrderService.getOrder(orderId)` to fetch customer name, line items, and total amount.

Follow-up queries can be the right choice if the consumer needs the latest data or only needs a small piece of sensitive data that should not be broadcast in events. Yet if every event forces consumers to call back to the producer, processing becomes dependent on the producer's API, availability, access controls, and data model again. What looked like an asynchronous architecture can form synchronous runtime coupling right after the event, increasing latency, failure points, and cascading impacts.

Therefore, you need to evaluate **what data the consumer truly needs, at what point in time, and what consistency level is acceptable** before choosing among callback queries, event-carried data, or dedicated projections. After this lesson, you will be able to:

- Distinguish notification events indicating a change from events carrying sufficient data for consumers.
- Recognize coupling introduced when consumers query back to the producer upon receiving an event.
- Evaluate freshness, latency, availability, data ownership, and transport cost.
- Choose among query-on-receive, event-carried state transfer, and projections/read models.
- Design consumers resilient to retries, duplicate events, out-of-order delivery, and temporary producer unavailability.
- Test event contracts and follow-up query behavior at boundaries.

## 1. What Do Callback Queries After an Event Create?

Suppose `OrderService` emits `OrderConfirmed` when an order is confirmed. The `EmailNotificationService` consumer receives the event containing only `orderId`, then calls `OrderService`'s API to retrieve information needed to send the email.

```mermaid
sequenceDiagram
    participant O as OrderService
    participant B as Event Broker
    participant E as EmailNotificationService
    O->>B: Publish OrderConfirmed(orderId)
    B-->>E: Deliver event
    E->>O: GET /orders/{orderId}
    O-->>E: Order details
    E->>E: Compose and send email
```

This flow contains two distinct communications:

- Asynchronous communication from the producer through the broker to the consumer.
- Query communication, usually synchronous, from the consumer back to the producer or an API owned by the producer.

The consumer does not merely depend on the event schema. It also depends on the query endpoint, authentication, permissions, latency, rate limits, API version, and how the producer represents orders. If the API is slow or unavailable, the consumer may fail to process the event even though the broker delivered it successfully.

This is **post-event coupling**. It is not necessarily wrong, but it must be recognized and evaluated as a genuine architectural dependency.

## 2. Distinguishing Notification Events and Data-Carrying Events

Two common event styles serve different purposes.

A **notification event** indicates that an occurrence happened and typically carries identifiers plus minimal metadata. Consumers wanting more details query the authoritative data source.

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "orderId": "ord-204",
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

An **event-carried state transfer** event contains the facts a consumer needs to perform a task or update a read model. Consumers can process the event without calling back to the producer for those fields.

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "schemaVersion": 2,
  "orderId": "ord-204",
  "customer": {
    "displayName": "Nguyen An",
    "email": "an@example.test"
  },
  "confirmedTotal": {
    "amount": "1250000",
    "currency": "VND"
  },
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

Data-carrying events reduce the need for callback queries, but increase responsibilities for schema management, sensitive data handling, payload size, and compatibility. Do not put the entire aggregate into an event just to save consumers from querying. Carry facts that are meaningful and necessary for the publication purpose.

| Criterion | Notification Event | Data-Carrying Event |
|---|---|---|
| Content | ID and minimal metadata | Facts needed by consumers |
| Follow-up query need | Usually yes if consumer needs details | Reduced or eliminated for carried fields |
| Freshness | Query can read current state | Payload reflects a snapshot at event time |
| Coupling | Depends on producer's API/query model if querying | Depends on event schema and semantics |
| Payload and sensitive data | Smaller, less data | Potentially larger; requires careful selection and control |
| Best suited for | Consumers needing latest state or only a trigger | Consumers needing independent processing with published snapshots |

## 3. Starting from Consumer Needs

Do not choose an event style based only on producer preference. Ask what the consumer needs to do after receiving the event and what data is actually required to complete that task.

Example with `OrderConfirmed`:

| Consumer | Task | Data Potentially Needed |
|---|---|---|
| Email notification | Send confirmation reflecting state at confirmation time | Recipient email, display name, order code, confirmed total |
| Analytics | Update metrics as of occurrence time | Order ID, segment, total, currency, timestamp |
| Fulfillment | Begin delivery preparation | Order ID, line items, quantities, required shipping address |
| Customer portal | Display latest status | Might need only order ID and query its own read model |
| Fraud review | Assess risk using permitted data | Necessary risk features per security policy |

Consumers have differing needs. One generic event carrying every field for every consumer can leak data and become hard to evolve. Conversely, sending only an ID forces all consumers to call back to the same API even when many need the exact same snapshot.

You can design a domain event with stable facts, or multiple purpose-built events if consumers need different semantics and access rights. Splitting events should be driven by business semantics and ownership, not merely to optimize one isolated consumer.

## 4. When Are Callback Queries Reasonable?

Callback queries can be appropriate when:

- The consumer needs the latest state at processing time, not a snapshot from when the event was emitted.
- Additional data is large, changes frequently, or is unsuitable for broadcast in events.
- Sensitive data should only be provided to an authenticated and authorized consumer at query time.
- The event is only a trigger; the consumer is responsible for reading an appropriate read model or data source.
- The consumer can tolerate query failures via retries, backoff, or pending states without uncontrolled impact.
- The query API has a stable contract designed for the consumer's access pattern.

For example, `CustomerPortal` receives `OrderStatusChanged` and must show current status, even if multiple updates occurred while the event sat in a queue. Querying the current read model may be better than displaying stale status from an older payload.

However, if the consumer needs exact data from the moment the event happened, a current-state query may return changed data. In that case, the event needs a snapshot or a reference to an immutable readable version.

## 5. When Do Callback Queries Create Unnecessary Coupling?

Reconsider if:

- Consumers always call the same API after every event just to fetch fields the producer already knew at emission time.
- Event processing cannot complete whenever the producer is temporarily unavailable.
- The producer must handle bursts of follow-up queries triggered by consumers after each batch of events.
- Consumers depend on the producer's internal entities or internal APIs instead of a stable read contract.
- One event triggers a synchronous chain of queries across multiple services.
- Consumers have to call back just to infer facts that belonged in the event, such as confirmed total or change type.
- The query API can return newer data, causing processing results to no longer match the received event.

For instance, a `PaymentCaptured` event contains only `paymentId`; the reporting consumer calls the payment API to get `amount`, `currency`, `merchantId`, and `capturedAt`. If these facts were fixed at capture time and reporting needs them to record the transaction, carrying an appropriate snapshot in the event can save a network round-trip and reduce API coupling.

## 6. Comparing Three Data Organization Approaches

Besides query-on-receive and event-carried state transfer, a consumer can maintain its own projection built from received events.

| Approach | How It Works | Benefits | Costs / Risks |
|---|---|---|---|
| Query-on-receive | Receive event then call API/read model for data | Gets current state; small event payload | Runtime coupling, availability dependency, latency, and query load |
| Event-carried state transfer | Event contains snapshot or facts consumer needs | Independent processing; reduces post-event queries | Larger payloads; schema and data must be governed |
| Consumer projection / read model | Consumer maintains its own data from events; queries projection when needed | Optimizes reads for consumer needs; avoids repeatedly calling producer | Must manage eventual consistency, replay, rebuilds, and schema |

No single choice fits every scenario. Weigh freshness, consistency guarantees, consumer count, data size, access permissions, and projection operational overhead.

## 7. Event-Carried State Transfer and Emission-Time Snapshots

When an event carries data, define which point in time that data represents. For example, `OrderConfirmed` may contain `confirmedTotal` and `shippingAddressAtConfirmation`. That is a snapshot when the order was confirmed.

After the event is emitted, the customer might change their default address or the order might be adjusted in another workflow. A consumer processing the older event still needs the exact facts of that event if its task is acting on the original confirmation.

An event should clearly distinguish:

- **Event facts:** what happened and values at that moment.
- **Identifiers:** IDs referencing related aggregates or objects.
- **Metadata:** event ID, event type, schema version, timestamps, correlation/causation IDs.
- **Supplemental lookup data:** information omitted from the snapshot and fetched only if the task requires it.

Do not use events to carry fields without stable semantics or data the consumer is not permitted to know. Also avoid making consumers infer what event happened from current state, since state may already have changed.

## 8. Projections Help Consumers Avoid Repeated Callback Queries

If multiple events supply data required for a view or read workflow, a consumer can build its own projection.

For example, `OrderReadModel` consumes `OrderCreated`, `OrderLineAdded`, `OrderConfirmed`, and `OrderCancelled`, maintaining read state for the customer portal.

```mermaid
flowchart TD
    Producer[Order Service] --> Broker[Event Broker]
    Broker --> Created[OrderCreated]
    Broker --> Confirmed[OrderConfirmed]
    Broker --> Cancelled[OrderCancelled]
    Created --> Projector[Order Projector]
    Confirmed --> Projector
    Cancelled --> Projector
    Projector --> ReadModel[(Order Read Model)]
    Portal[Customer Portal] --> ReadModel
```

The Portal queries the read model managed by the consumer or projection team. It does not need to call back to `OrderService` for each read. In exchange, the read model may lag behind the primary source because events are processed asynchronously.

Projections should support:

- Rebuilding from snapshots or replaying events when needed.
- Idempotent handling of duplicate events.
- Detecting or handling out-of-order events by version/sequence.
- Monitoring update lag and consumer health.
- Evolving schemas without corrupting stored read data.

## 9. Eventual Consistency and Freshness Requirements

Querying immediately upon receiving an event does not guarantee the queried data reflects that event yet. The event might arrive before a read replica or projection updates; the query API may read from a lagging replica; or the producer emitted an event before the data transaction committed if ordering was not safeguarded.

Distinguish:

- **Freshness:** how up-to-date is the data relative to now or to the event?
- **Consistency:** does the data reflect the same logical state and update order?
- **Completeness:** has the consumer received all events needed to construct the state?

For instance, a consumer receives `OrderConfirmed` and calls `GET /orders/{id}`, but the API reads from an unsynchronized read replica. The consumer might get `PENDING` even though the event reported `CONFIRMED`. Immediate retries can smooth over brief lag, but need time bounds and handling if the expected state never arrives.

If the consumer needs an exact snapshot, the event payload or an immutable version is worth considering. If the consumer needs latest state, a query can work, provided the read source, consistency token/version, and handling for not-yet-ready data are defined.

## 10. Runtime Costs and Fault Tolerance of Query-on-Receive

Every callback query adds a runtime dependency. When the broker delivers an event, the consumer needs both the broker and the query service healthy to finish processing.

Consequences to evaluate:

- **Latency:** processing time includes API calls, authentication, network, and parsing.
- **Availability:** the producer/query API becomes a prerequisite for the consumer to complete the event.
- **Load spikes:** many events delivered together can trigger a surge of queries back to the producer.
- **Retry amplification:** consumer retries the event and each retry re-runs the query, adding load while the producer is already degraded.
- **Failure handling:** valid events can end up in retry queues or dead-letter queues solely due to query failures.
- **Timeouts:** consumers may not know whether a failing query ran before or after producer-side work.

If query-on-receive is necessary, use timeouts, bounded retries with exponential backoff and jitter, circuit breakers or bulkheads where fitting, concurrency limits, and dead-letter/recovery workflows. Retries are only safe when query operations cause no side effects or have proper idempotency.

## 11. Avoiding Post-Event Dependency Chains

A consumer might call service A for data, A calls B, and B calls C. What started as an asynchronous event flow becomes a new synchronous call chain.

```mermaid
flowchart LR
    Broker[Broker] --> Consumer[Consumer]
    Consumer --> A[Service A query]
    A --> B[Service B query]
    B --> C[Service C query]
```

This chain multiplies failure points and ties processing time to the entire call path. If one service slows down, consumers hold messages longer, growing backlogs and causing cascading retries.

Ways to reduce coupling:

- Include needed facts in the event where the occurrence is owned.
- Build dedicated projections from events so consumers query locally.
- Provide a read API with a clear contract returning exactly what the consumer needs, rather than letting consumers traverse multiple services.
- If a workflow spans multiple steps, use a process manager/saga or subsequent events to coordinate asynchronously instead of holding a long synchronous query chain.
- Avoid letting consumers directly query the producer's database to bypass the API; that creates schema coupling and violates data ownership.

## 12. Security and Data Minimization

Putting more data in events helps consumers reduce queries, yet events are often stored in brokers, replication streams, logs, or replay archives. Payloads can persist long-term and be accessed by multiple consumers.

Before adding data to an event, ask:

- Which consumers are authorized to receive this field?
- Is the data sensitive or privacy-regulated?
- Do brokers, logs, dead-letter queues, and replicas share the same protection level?
- Can a scoped token/ID be sent instead of sensitive data?
- How long must the data be retained, and in which environments may it be replayed?

Callback queries are not automatically safer either: consumers still need credentials and API permissions. If a query returns a large aggregate, consumers may see more data than their task requires. Whether using event payloads or APIs, apply least privilege and data minimization.

## 13. Event Schemas and Version Compatibility

When multiple consumers depend on an event, schema changes have broad impact. Manage schemas and semantics as public contracts:

- Use meaningful field names and stable data types.
- Distinguish required, optional, and default values.
- Add fields in ways compatible with older consumers whenever possible.
- Do not change a field's meaning while keeping the same name/type, causing consumers to misinterpret it.
- Have schema versions or versioning rules appropriate to the system.
- Contract-test producers and consumers against compatible schemas.
- Avoid leaking internal ORM or SDK types into events.

If a consumer needs a new field, consider whether that fact belongs to the event's semantics or is specific to one consumer. Avoid turning a shared event into a giant DTO containing every special-case request. Dedicated events or projections can be used when ownership and purpose differ.

## 14. Idempotency, Duplicates, and Event Ordering

Brokers can redeliver events, consumers can crash after processing before sending ACK, or follow-up queries can time out even though the request succeeded. Consumers must be designed to be idempotent.

Common techniques:

- Assign a unique `eventId` and record processed events.
- Use an inbox/deduplication table inside the same transaction as projection updates when appropriate.
- Use aggregate version or sequence numbers to detect stale, missing, or out-of-order events.
- Make read-model updates safe to reapply.
- If queries are read-only, still control retry load and ensure the same event does not repeat side effects in notification or payment steps.

For example, if `OrderConfirmed` is delivered twice, the email consumer must decide whether to send two emails. Recording processed `eventId` values or passing an idempotency key to the send operation prevents duplicate side effects. A successful callback query does not solve duplicate delivery on its own.

## 15. Decision Table: Query, Payload, or Projection?

Use these questions to decide:

| Question | If the Answer Is "Yes" | Direction to Consider |
|---|---|---|
| Does the consumer need the latest state at processing time? | Event snapshot may already be stale | Stable query API / read model |
| Does the consumer need exact facts at event occurrence time? | Current query may have already changed | Carry snapshot/facts in the event |
| Do multiple consumers repeat the same query? | Producer suffers repeated load and coupling | Sufficient event payload or projection |
| Is the data large/sensitive and readable by only a few consumers? | Should not broadcast widely | Authorized query or safely scoped reference event |
| Does the consumer need fast, frequent queries over aggregated data? | Query-on-receive can be expensive | Consumer-owned projection / read model |
| Can the consumer not process while the producer is paused? | Significant availability coupling exists | Carry required data or projection |
| Is the event only a trigger and the consumer needs no content? | Detailed payload unnecessary | Minimal notification event |

A strong solution often combines approaches: events carry immutable facts; consumers query a small subset of sensitive or latest-needed data; projections store fields tailored for frequent reads.

## 16. Comprehensive Example: Handling `OrderConfirmed`

Suppose the fulfillment consumer needs to prepare shipping. It needs the order code, item list, and the shipping address confirmed by the customer. The address might later change in the customer's profile, so the consumer needs the exact address at order confirmation time.

If the event contained only `orderId`, fulfillment would have to call `OrderService` to fetch the order. The query might return a newer address, or fail while OrderService is under maintenance. The consumer would also depend on the order-details API.

A more suitable event can carry the needed snapshot:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "evt-801",
  "schemaVersion": 2,
  "aggregateId": "ord-204",
  "aggregateVersion": 7,
  "orderNumber": "SO-204",
  "items": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-22", "quantity": 1 }
  ],
  "shippingAddress": {
    "recipient": "Nguyen An",
    "street": "12 Example Street",
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  },
  "occurredAt": "2026-12-11T09:30:00Z"
}
```

The consumer can begin preparing the order from the snapshot without querying back. If it needs other frequently changing details such as product descriptions or warehouse instructions, it can use its own catalog/read model. Choosing which data lives in the event balances point-in-time snapshots, payload size, security, and data ownership.

## 17. Evaluation Process Before Adding Callback Queries

Before writing a consumer that calls an API after receiving an event, follow these steps:

1. **Describe the consumer's task.** What result or side effect must it produce upon receiving the event?
2. **List the data actually needed.** Distinguish facts at event time from data needed in its latest form.
3. **Identify authoritative sources.** Which module owns each field and who is allowed to read it?
4. **Assess freshness and consistency.** Could the query return newer data or data not yet updated relative to the event?
5. **Count runtime dependencies.** How many services, APIs, and network hops does the query require; how are partial failures handled?
6. **Compare payload vs. projection.** Can a minimal snapshot be placed in the event or a separate read model maintained?
7. **Check security and versioning.** Would payload/query leak unneeded data or couple the consumer to volatile schemas?
8. **Design retries and idempotency.** How are duplicates, timeouts, stale events, and transient errors handled?
9. **Measure and observe.** Track processing latency, generated query volume, retry rates, backlogs, and producer errors.
10. **Write contract/integration tests.** Verify that event, query, and processing outcomes uphold commitments.

If a callback query remains the right choice, document the rationale and API commitments. If querying solely because the event omitted stable facts known at emission time, consider adjusting the payload or building a projection before scaling the pattern.

## 18. Testing and Observing Post-Event Coupling

Testing should include:

| Test Type | What to Verify | Example |
|---|---|---|
| Event contract test | Event schema and semantics are accurate | `OrderConfirmed` has event ID, order ID, version, and required snapshot |
| Consumer unit test | Consumer handles payload per its task | Email consumer composes content from snapshot without producer entities |
| Query contract test | API/read model returns data and consistency per commitments | Querying by order ID returns expected version or state |
| Retry/idempotency test | Event redelivery does not duplicate side effects | Already-processed event ID does not send email twice |
| Integration test | Broker, consumer, and query source coordinate properly | Producer emits event; consumer recovers when query transiently fails |
| Projection replay test | Rebuilding yields equivalent state | Replaying events reconstructs expected read model state |

In production, monitor at least:

- Time from `occurredAt` until consumer completion.
- Queries generated per event and query response times.
- Rates of timeouts, retries, dead-letters, and skipped stale versions.
- Projection backlog and lag.
- Error rates by producer, consumer, and schema version.

If a consumer begins generating heavy query traffic or rising retry rates, that signals runtime coupling may be turning into a bottleneck. Observability metrics help decide whether to shift toward richer event payloads or projections.

## Key Takeaways

After receiving an event, querying back to the producer can be necessary to fetch latest state, large payloads, or access-controlled data. Yet it also adds runtime dependencies on the producer's API, availability, latency, load, and schema. Distinguish notification events from snapshot-carrying events, start from consumer data and timing needs, and compare query-on-receive against event-carried state transfer and projections. Ensure clear freshness, consistency, security, versioning, retries, and idempotency. Keep callback queries only when they provide concrete value with clear operational commitments; if consumers only need stable facts already known at emission time, consider carrying minimal data in the event to reduce post-event coupling.

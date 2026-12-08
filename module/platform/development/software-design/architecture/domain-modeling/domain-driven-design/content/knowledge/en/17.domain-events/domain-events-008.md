# Ordering, Versioning, and Idempotency Based on Practical Needs

Domain Events record business facts that have happened, such as an order being confirmed or a payment being refunded. When events are transmitted across a message broker or processed asynchronously, systems face three common challenges: events can arrive out of order, event structures can change over time, and the same event can be delivered multiple times.

These three issues are related but require separate mechanisms. Ordering needs a clearly scoped ordering rule; versioning needs a contract evolution strategy; duplicate handling needs idempotency at the consumer and at the point where effects are recorded. No single broker setting solves all three completely.

This lesson explains how to design event metadata, establish ordering within an Aggregate's scope, evolve schemas while still supporting older consumers, and handle duplicate or late messages. Examples use an order workflow for illustration.

## Learning Objectives

After this lesson, you can:

- Distinguish business order, occurrence time, and message receipt order.
- Identify the scope where ordering must be guaranteed, typically per Aggregate.
- Distinguish Aggregate Version, Event Sequence, and Schema Version.
- Design envelopes containing identity, version, and tracing metadata.
- Choose schema changes compatible with running producers and consumers.
- Explain why message brokers commonly deliver at-least-once and why consumers must be idempotent.
- Design Inbox, Outbox, and suitable deduplication mechanisms.
- Handle duplicate, late, out-of-order, missing, and repeatedly failing events.
- Write tests for ordering, schema compatibility, and idempotency.

## 1. Why Do Ordering, Versioning, and Idempotency Matter?

Suppose Sales emits two events for the same order:

- OrderPlaced: the customer has placed the order.
- OrderConfirmed: the order has been confirmed.

A consumer building an order status view receives OrderConfirmed before OrderPlaced. If the consumer applies events in arrival order without checking, the status could be overwritten back to "placed" after already being confirmed.

Another scenario occurs when the producer sends an event without receiving acknowledgement from the broker. The producer resends the same event. The consumer receives two copies and might send two emails, add revenue twice, or create two reservations.

Over time, schemas also evolve. Initially OrderPlaced contains only orderId and customerId. Later, the business needs currency or salesChannel. An older consumer may not understand the new fields; a newer consumer must read both events produced under previous versions.

| Issue | Scenario | Design Question |
| --- | --- | --- |
| Ordering | OrderConfirmed arrives before OrderPlaced | Which event must be processed first, and within what scope? |
| Versioning | Payload fields are added or modified | Can producers and consumers on different versions still communicate? |
| Redelivery | Broker delivers the same event multiple times | Does the consumer produce duplicate business effects? |
| Late arrival | Old event arrives after newer state | How can it be detected and ignored or recovered? |
| Missing event | Consumer detects a gap in sequence | Should it wait, replay, or raise an exception? |

Do not assume every event across the entire system needs a global order. Most rules requiring ordering sit within the lifecycle of a single Aggregate or a specific workflow.

## 2. Distinguishing Time and Version Concepts

A clear event design must distinguish values that are often mistakenly used interchangeably.

### Occurrence Time (occurredAt)

occurredAt is when the business event happened according to a defined time source. It is useful for auditing, reporting, and display. However, timestamps are not always reliable for ordering:

- Two events can share the same timestamp within clock resolution.
- Clocks across machines can drift.
- An earlier event can be published or received later.
- Retries can cause an old event to arrive late.

Therefore, do not sort events solely by timestamp and treat that as absolute business order.

### Aggregate Version

Aggregate Version is the version of an Aggregate's state after a persisted change. It normally increments whenever the Aggregate updates successfully and can be used for optimistic concurrency control.

For example, an Order has version 7 before confirmation and version 8 after confirmation. If two commands concurrently try to update version 7, only one can save successfully; the other must reload and re-evaluate conditions.

A single Aggregate change can emit multiple Domain Events. Hence, Aggregate Version is not necessarily a unique sequence number for each individual event.

### Event Sequence

Event Sequence is an incrementing number for each event within a defined stream, typically the stream of one Aggregate. It tells which event came before another in that stream.

Example:

| Event | Aggregate Version | Event Sequence |
| --- | ---: | ---: |
| OrderPlaced | 1 | 1 |
| OrderLineAdded | 2 | 2 |
| DiscountApplied | 3 | 3 |
| OrderConfirmed | 4 | 4 |
| OrderPaymentRequested | 4 | 5 |

In this example, the last two events belong to the same Aggregate version 4 change, yet have distinct sequence numbers. Sequence assignment must be done consistently when recording changes and events.

If every change emits exactly one event, Aggregate Version can simultaneously act as the sequence. When a commit emits multiple events, an event index or a separate event sequence number is required.

### Schema Version

Schema Version describes the structural and contract version of the event payload. It is neither the Aggregate state version nor the event order.

For example, OrderPlacedV1 has customerId; OrderPlacedV2 adds currency. Both payloads can represent the same position in an order's lifecycle while having different schemas.

| Value | Purpose | Increments per Event? |
| --- | --- | --- |
| occurredAt | Time the event happened | Not guaranteed |
| aggregateVersion | Aggregate state version | Usually increments per state write |
| eventSequence | Event order in a stream | Yes, per sequence assignment policy |
| schemaVersion | Payload structure version | Increments only when the contract changes |

Do not use a single generic version field for all purposes. Field names and semantics must be defined in the event contract.

## 3. Choosing the Ordering Guarantee Scope

Global ordering across all events of all Aggregates is expensive and usually unnecessary. One order can be processed independently of another. What is usually needed is for events of the same Order to be processed in the proper order.

### Per-Aggregate Ordering

Using Aggregate ID as a partition key or ordering key is a common choice. Events sharing the same Aggregate ID go into the same partition or sequential processing stream according to the broker's capabilities.

For example:

- Order A: OrderPlaced → OrderConfirmed → OrderCancelled.
- Order B: OrderPlaced → OrderConfirmed.

There is no need to determine whether Order A is processed before or after Order B. For Order A, however, if business logic depends on sequence, consumers need to recognize sequence numbers.

Specific ordering capabilities depend on the broker and configuration. In Kafka, messages with the same key typically go to the same partition and order is preserved within that partition; different partitions have no overall order. On other brokers, check their corresponding ordering keys, message groups, or FIFO scopes.

### Receipt Order Does Not Mean Processing Order

A partition may deliver messages in order, yet a consumer can still process them concurrently and finish out of order. For example, the handler for the first event calls a slow service while the handler for the second event finishes first.

If order matters, consumers must process sequentially by Aggregate key, use suitable partition/queue groups, or apply sequence checks before writing state. Broker configuration alone is insufficient if the application introduces concurrency that reorders execution.

### Guarantee Ordering Only Where the Business Needs It

Not every consumer requires the same level of ordering guarantee:

- Notification emails can tolerate independent processing if content does not corrupt state.
- Projections showing order status must prevent older events from overwriting newer ones.
- Financial ledgers need stricter recording order and reconciliation.
- Analytics can accept late-arriving data and recompute results.

Determine the impact if two events are swapped, then select the matching mechanism. Avoid forcing a system-wide sequential queue when only specific flows require it.

## 4. Designing Event Envelopes and Metadata

An event usually needs a payload describing the business fact and an envelope holding metadata for identity, ordering, versioning, and tracing.

Commonly useful fields:

| Field | Meaning |
| --- | --- |
| eventId | Unique identifier of the event publication |
| eventType | Event type name, usually past tense |
| schemaVersion | Payload structure version |
| aggregateId | Aggregate that emitted the event |
| aggregateVersion | Version of the related Aggregate state |
| eventSequence | Sequence number of the event in the defined stream |
| occurredAt | Time the business event occurred |
| publishedAt | Time the event was published, if needed |
| correlationId | Links messages belonging to the same journey |
| causationId | Identifier of the command or event that caused the current event |
| payload | Business data of the event |

Not every system needs all fields. Select based on requirements for ordering, replay, tracing, auditing, and integration contracts.

Envelope example in Java:

```java
public record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    UUID aggregateId,
    long aggregateVersion,
    long eventSequence,
    Instant occurredAt,
    String correlationId,
    String causationId,
    T payload
) {}

public record OrderConfirmedV1(
    String orderNumber,
    String customerId,
    BigDecimal totalAmount,
    String currency
) {}
```

Event payloads should remain immutable once recorded. If additional information is needed, publish a new schema version or create a new event matching the business meaning; do not modify an already-published old event as if it had never occurred.

### Event ID and Aggregate ID Serve Different Purposes

eventId identifies a specific event and is commonly used for deduplication. aggregateId identifies the domain object that raised the event and is commonly used as an ordering key.

Do not use aggregateId as the sole idempotency key because one Aggregate can emit multiple events. Also do not use eventId to infer business order because random UUIDs carry no ordering semantics.

## 5. Handling Out-of-Order Events

Suppose a consumer has applied OrderPlaced with sequence 1 and expects sequence 2. It receives OrderConfirmed with sequence 3 before OrderLineAdded with sequence 2.

Several strategies exist:

### Wait or Buffer When Detecting a Gap

If the consumer knows it needs every event in the stream and receives sequence 3 while waiting for 2, it can temporarily hold event 3, request a retry, or wait for the missing event. Once sequence 2 arrives, the consumer applies 2 and then 3.

Buffers need size and time limits. If an event is permanently lost or the producer will never resend it, the consumer needs a recovery procedure instead of waiting indefinitely.

### Reject and Retry

The consumer can raise a transient error when detecting a sequence gap so the message is retried later. This works when the broker supports controlled retries and preserves per-key ordering during retries.

Be careful that retry topics or dead-letter queues do not let later events overtake the failed event. If sequence 2 moves to a DLQ while sequence 3 continues processing, stream order is broken. For keys needing strict ordering, you may need to pause the key/partition or fix and replay before continuing.

### Ignore Stale Events Already Applied

If the consumer has already processed sequence 5 and receives sequence 4 again, event 4 may be a late duplicate. The consumer can ignore it when projection state confirms sequence 4 was already applied or superseded according to policy.

However, a strict sequence guard only makes sense when the consumer receives a stream following compatible sequence rules. If a consumer subscribes only to certain event types and skips others, sequence numbers can legitimately have gaps. In that case, you cannot demand consecutive sequences; use a subscription-specific cursor, consume the full stream and filter, or apply version rules matching the projection type.

### Using Version to Prevent Stale Overwrites

For projections needing only the latest state, a consumer can apply updates only when the incoming version exceeds the stored version. For example, if OrderSummary is already at version 8, a late version 7 event will not overwrite state.

This fits projections rebuildable from snapshots or latest state. It does not replace handling every event when each event carries distinct side effects, such as ledger entries, notifications, or reservations.

## 6. Schema Versioning and Contract Evolution

Events may be consumed by multiple services deployed at different times. Producers and consumers do not necessarily upgrade simultaneously. Hence, schema changes must be managed like integration contract changes.

### Generally Compatible Changes

The following changes usually have high compatibility if serializers and consumers support them properly:

- Adding optional fields that old consumers can ignore.
- Adding new fields with clear defaults in new consumers when reading old events.
- Adding metadata without changing the meaning of existing fields.
- Adding a new event type that unsubscribed consumers can safely ignore.

Compatibility also depends on data format and schema registry rules. Never assume every serializer automatically ignores unknown fields or every consumer handles missing fields.

### Changes That Risk Breaking Contracts

- Removing fields required by consumers.
- Renaming fields without a transition period.
- Changing data types, such as integer to string.
- Changing units or value meanings while keeping the same field name.
- Renaming an event type subscribed to by consumers.
- Switching a field from required to optional or vice versa without handling rules.

For instance, changing an `amount` field from whole currency units to thousands of units without renaming or bumping the version is a dangerous semantic change. The schema may still parse cleanly while consumers calculate wrong values.

### Backward and Forward Compatibility

Both concepts are defined from the reader's perspective:

- **Backward compatibility:** new-version consumers can read data created under old schemas.
- **Forward compatibility:** old-version consumers can read data created under new schemas.

In practice, compatibility depends on how missing fields, unknown fields, new enums, data types, and serializer settings are handled. A change can be backward-compatible without being forward-compatible.

For example, adding an optional field typically lets old consumers continue reading if they ignore unknown fields. New consumers must provide defaults or appropriate logic when that field is absent in old events.

### Schema Change Strategy

A safe rollout process might be:

1. Add the new field in a compatible manner.
2. Deploy new consumers capable of reading both old and new payloads.
3. Verify critical consumers support the new field.
4. Switch producers to emit the new field or new schema version.
5. Monitor consumer parse errors and processing rates.
6. Deprecate the old field only after no consumers need it and contracts permit.

For incompatible changes, publish a new event type, use a new topic/version, or execute a phased migration. Never change schemas abruptly and expect all consumers to upgrade at the exact same time.

## 7. Schema Version Differs From Event Version and Event Sourcing

Schema Version addresses only payload structure. Aggregate Version or Event Sequence addresses state progression and stream order.

For example:

- OrderConfirmed schema version 1 has orderId and confirmedAt.
- OrderConfirmed schema version 2 adds confirmationChannel.
- Both can represent the event at sequence 12 of an Aggregate if they represent that same recorded event under the corresponding contract.

If Event Sourcing is used, the event store retains the event sequence as the data source for reconstructing state. When schemas evolve, historical events remain; the system can use upcasters to transform old payloads into forms current code understands.

If the system only uses Domain Events to notify across services, it does not need to store every event as the source of truth. Even so, published contracts still need management because consumers may store, replay, or reprocess messages.

Do not call every system that emits messages Event Sourcing. Using events for integration and using events as the primary data source are two separate architectural decisions.

## 8. Why Do Consumers Need Idempotency?

Many message brokers provide at-least-once delivery semantics: a message may be redelivered if the broker does not receive an acknowledgement or the consumer fails before confirming. This avoids losing messages in some scenarios, meaning consumers must tolerate duplicate deliveries.

Idempotency is the property that performing the same operation multiple times yields an outcome equivalent to performing it once within a defined scope.

For example:

- Updating a projection status to CONFIRMED can be idempotent if it only writes the final state and checks version.
- Adding 100,000 VND to total revenue on every event receipt is not idempotent without deduplication.
- Sending a confirmation email twice is a duplicate side effect, even if Order data does not change.
- Creating a new reservation each time OrderConfirmed is processed can reserve stock multiple times.

You cannot assume the broker guarantees end-to-end exactly-once across all external effects. A broker-level exactly-once feature does not automatically cover databases, emails, payment providers, and other APIs. Idempotency must be designed where effects are produced.

### Idempotency Key

A stable eventId can serve as an idempotency key. When a consumer processes an event the first time, it records that eventId was processed. If the event is redelivered, the consumer sees the key already exists and skips applying the effect again.

If an event can be routed to multiple handler types with independent effects, deduplication scope must include consumer/handler identity or use separate inboxes per subscription.

## 9. Inbox Pattern: Recording Processed Events

An Inbox is where consumers persist received or processed eventIds. An Inbox table usually has a unique constraint on `(consumerName, eventId)` or an equivalent key.

A typical processing flow:

1. Consumer receives the event.
2. Start a transaction in the consumer's database.
3. Attempt to record eventId in the Inbox.
4. If eventId already exists, skip business effects.
5. If it does not exist, update the projection or business data.
6. Commit the transaction.
7. Acknowledge the message to the broker afterward.

Recording the Inbox entry and updating data must share the same transaction if both reside in the same database. If the consumer records the Inbox entry successfully but the projection update fails in a separate transaction, redeliveries may be treated as already processed even though the effect never completed.

Illustrative example:

```java
@Transactional
public void handle(EventEnvelope<OrderConfirmedV1> event) {
    boolean firstDelivery = inbox.tryRecord(
        "order-summary-projector",
        event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    orderSummary.apply(
        event.aggregateId(),
        event.aggregateVersion(),
        event.payload()
    );
}
```

tryRecord must be implemented using an insert protected by a unique constraint to prevent two consumers from concurrently processing the same event. Do not merely check `exists` and then `insert` as two unprotected operations, because two transactions can both observe the event missing.

Acknowledgement should be sent after the transaction commits successfully. If the consumer acknowledges first and the database rolls back, the event may be lost from processing.

### Idempotency Is Not Just Storing eventId

If a handler calls an external service, writing an Inbox row in the local database cannot create an atomic transaction spanning the external API.

For example, a consumer writes the Inbox row and then calls a payment provider. If the provider executes the payment but the connection times out before the consumer gets a response, the consumer does not know whether the operation succeeded. On retry, it could charge a second time.

In such cases, pass a stable idempotency key to the provider if the API supports it, persist request state, and reconcile outcomes. Idempotency must be designed at every boundary with effects that cannot be arbitrarily repeated.

## 10. Outbox Pattern: Publishing Events Consistently With Data Changes

A producer-side issue is succeeding on database updates while failing to publish events, or publishing events successfully while the database transaction rolls back. This is the dual-write problem.

Transactional Outbox solves this by writing Aggregate changes and an Outbox record in the same database transaction. A separate publisher reads the Outbox and sends messages to the broker.

Basic flow:

1. Application Service instructs the Aggregate to change.
2. Repository persists Aggregate state.
3. Domain Event is converted into an Integration Event or publishable payload.
4. Outbox record is written in the same transaction.
5. After commit, the publisher fetches unsent records and publishes them.
6. Publisher marks them as sent or persists retry state.

```mermaid
sequenceDiagram
    participant App as Application Service
    participant DB as Database
    participant Outbox as Outbox Publisher
    participant Broker as Message Broker
    App->>DB: Update Aggregate + Insert Outbox
    DB-->>App: Commit
    Outbox->>DB: Read unpublished records
    Outbox->>Broker: Publish event
    Broker-->>Outbox: Acknowledge
    Outbox->>DB: Mark published
```

The publisher can publish successfully and fail before marking the record sent. Next time, it will republish the same event. Thus, Outbox guarantees events are not lost between commit and publish, without eliminating redeliveries. Consumers still need idempotency.

Outbox records should have a stable eventId, aggregateId, sequence, event type, schema version, payload, and publish status. If per-Aggregate order is needed, the publisher must publish in sequence order or ensure the broker receives messages with the same key in order. Multiple concurrent publishers must avoid publishing sequence 2 before sequence 1 for the same Aggregate.

## 11. Combining Ordering and Idempotency

Ordering and idempotency solve two distinct problems:

- Idempotency prevents an already-processed event from producing duplicate effects.
- Ordering prevents a newer event from being applied before an older event when sequence matters.
- Version/sequence detects stale events, duplicates, and gaps.
- Retry/replay recovers when an event cannot yet be processed.

A consumer can combine Inbox with a sequence check:

```java
@Transactional
public void handle(EventEnvelope<OrderConfirmedV1> event) {
    if (!inbox.tryRecord(CONSUMER_NAME, event.eventId())) {
        return;
    }

    long lastSequence = projection.lastEventSequence(event.aggregateId());

    if (event.eventSequence() <= lastSequence) {
        // Stale event or already applied via another replay.
        return;
    }

    if (event.eventSequence() != lastSequence + 1) {
        // Throw to roll back the transaction, including the Inbox record.
        throw new EventSequenceGap(
            event.aggregateId(),
            lastSequence + 1,
            event.eventSequence()
        );
    }

    projection.apply(event);
    projection.updateLastEventSequence(
        event.aggregateId(),
        event.eventSequence()
    );
}
```

This is illustrative pseudocode. The transaction must roll back the Inbox record as well when a gap is detected so the event can be retried after the missing event is recovered. In production, handle unique constraints, optimistic locking, and races across multiple consumers.

Specifically, the `lastSequence + 1` rule applies only when the consumer receives every event in the stream carrying that sequence. If the consumer filters to receive only OrderConfirmed and OrderCancelled, skipped events create legitimate gaps. In that case, use a dedicated sequence for the integration stream or a checkpoint with matching semantics.

### Avoiding Double Application

If Inbox records the event and the projection updates in the same transaction, redeliveries will be blocked by the Inbox. The sequence check serves as an additional safeguard detecting out-of-order deliveries or inconsistent replays; it does not replace eventId deduplication.

If an old event arrives with a different eventId yet a sequence lower than lastSequence, the consumer must decide whether to treat it as stale or raise an error. The choice depends on projection type and data rebuildability.

## 12. Retries, Dead Letter Queues, and Recovery

Not every error should be retried indefinitely.

Errors can be categorized:

| Error Type | Example | Common Handling |
| --- | --- | --- |
| Transient error | Database timeout, temporary broker disconnect | Retry with backoff and limit |
| External dependency error | Provider rate limit or unavailable | Retry per policy, respecting Retry-After if present |
| Data error | Malformed payload, missing required field | Route to DLQ or quarantine for investigation |
| Ordering error | Missing prior event sequence | Buffer, retry, or request replay |
| Business error | State does not permit action | Record rejection result or route to appropriate workflow |

A Dead Letter Queue (DLQ) isolates messages that cannot be processed after a set number of retries. However, for streams requiring ordering, moving one failed event to a DLQ while continuing to process subsequent events can produce invalid state.

A recovery procedure needs:

- Preserving original eventId and metadata when moving messages.
- Recording failure reason, attempt count, and timestamp.
- Tooling to replay after fixing the root cause.
- Checking sequence before resuming the stream.
- Never silently editing historical payloads.
- Monitoring oldest message age and pending event count.

Skipping an event is a business decision impacting the correctness of projections or workflows. Document the decision and have appropriate rebuild/reconcile mechanisms.

## 13. Schema Versioning in Practice

Suppose OrderPlaced V1 has payload:

```json
{
  "orderId": "ORD-100",
  "customerId": "CUS-10"
}
```

Version V2 needs to add currency and salesChannel:

```json
{
  "orderId": "ORD-100",
  "customerId": "CUS-10",
  "currency": "VND",
  "salesChannel": "WEB"
}
```

If old consumers ignore unknown fields, they can continue reading V2. New consumers must handle V1 when currency and salesChannel are absent, such as meaningful defaults or looking up historical info per contract. Never assign an arbitrary default if it alters business outcomes.

When schemas change incompatibly, use a new event type like OrderPlacedV2 or increment schemaVersion in the envelope. Pick one convention and apply it consistently. Avoid renaming the event, switching topics, and changing payloads all at once without a migration plan.

### Upcasting Historical Data

In Event Sourcing systems, an upcaster transforms old event schemas into representations current code understands when reading. Upcasters do not necessarily overwrite original events in the event store.

For instance, V1 lacks currency. If the business guarantees all orders during that period used a fixed currency, an upcaster can fill in the value based on a verified historical rule. If no deterministic basis exists, preserve the absence explicitly or run a controlled migration; never guess data.

For Integration Events, consumers can use adapters to map old payload versions into stable internal commands or DTOs. This prevents internal models from carrying every variation of external contracts.

## 14. Testing Ordering, Versioning, and Deduplication

A useful test suite should cover more than the happy path:

### Ordering Tests

- Receive sequence 1 then sequence 2: both apply in order.
- Receive sequence 2 before sequence 1: consumer waits, retries, or reports gap per policy.
- Receive old sequence after new sequence: newer state is not overwritten.
- Two different Aggregates can be processed concurrently if independent.
- Consumers filtering events have sequence rules suited to the subset of events received.

### Schema Tests

- New consumer reads old payload.
- Old consumer reads new payload if the contract requires forward compatibility.
- Missing optional fields use valid defaults.
- Unknown enums or event types are handled per policy.
- Event version does not inadvertently alter aggregateVersion or eventSequence.

### Idempotency and Recovery Tests

- Delivering the same eventId twice produces only one effect.
- Two workers receiving the same event concurrently do not both succeed.
- Transaction rollback leaves no bogus Inbox record.
- Consumer crash after commit but before acknowledgement produces no duplicate effects.
- Outbox publisher resending an event after timeout retains the same eventId.
- Failed events move to DLQ and replay in a controlled manner.
- External APIs receive an idempotency key to prevent duplicate effects.

Concurrency and transaction tests should use real databases/brokers or suitable integration environments. Pure mocks may miss race conditions caused by unique constraints or transaction isolation.

## 15. Common Mistakes

- **Using timestamps as the only order:** clock skew and delayed publishing can invert sequence.
- **Using Aggregate Version as Event Sequence in all cases:** one commit can emit multiple events.
- **Demanding global ordering:** independent Aggregates do not need to wait on each other.
- **Assuming broker ordering is enough:** consumer concurrency or retries can reorder processing.
- **Assuming messages arrive only once:** at-least-once requires consumers to tolerate duplicates.
- **Writing Inbox in a separate transaction from effects:** may mark processed even though projection failed to update.
- **Calling external APIs without an idempotency key:** timeouts can lead to duplicate effects.
- **Making breaking schema changes:** old consumers may stop reading messages.
- **Using one version field for all purposes:** schema version, aggregate version, and sequence have different semantics.
- **Retrying infinitely or dropping failed events:** can clog streams or corrupt projections.
- **Claiming end-to-end exactly-once:** broker guarantees do not automatically span databases and external services.
- **Treating Domain Events and Event Sourcing as the same:** publishing integration events does not mean an event store is the primary data source.

## 16. Design and Operations Process

When a Bounded Context needs to emit and handle Domain Events, follow this sequence:

1. **Define event semantics.** Events must express a fact that happened and carry a clear name.
2. **Identify the emitting Aggregate.** Choose aggregateId and required ordering scope.
3. **Select versioning metadata.** Distinguish aggregateVersion, eventSequence, and schemaVersion.
4. **Design envelope and payload.** Include eventId, occurredAt, and required correlation metadata.
5. **Choose delivery semantics.** Identify whether the broker can redeliver, where order is guaranteed, and consumer concurrency.
6. **Design Outbox if dual-write safety is needed.** Persist Aggregate changes and Outbox in the same transaction.
7. **Design Inbox and idempotency.** Record eventId alongside consumer effects in the appropriate transaction.
8. **Define schema compatibility.** Specify how fields are added, changed, removed, and how old consumers are supported.
9. **Design retries, DLQ, and replay.** Define transient errors, data errors, gaps, and recovery procedures.
10. **Test abnormal cases.** Duplicates, out-of-order, gaps, timeouts, crashes, old schemas, and new schemas.
11. **Monitor in production.** Track lag, event age, retry count, DLQ, sequence gaps, and parse errors.

Review checklist:

- [ ] Does the event have a stable, unique eventId?
- [ ] Does aggregateId correctly identify the ordering key?
- [ ] Is occurredAt kept separate from eventSequence?
- [ ] Are aggregateVersion, eventSequence, and schemaVersion distinguished?
- [ ] Does the ordering scope match business needs?
- [ ] Does consumer concurrency preserve required order?
- [ ] Is the consumer idempotent when receiving the same event multiple times?
- [ ] Do Inbox and data updates share the same transaction?
- [ ] Does the producer use Outbox when dual-write safety is needed?
- [ ] Do schema changes have backward/forward compatibility policies?
- [ ] Do retries and DLQ avoid silently breaking stream order?
- [ ] Are replay, reconciliation, and error monitoring mechanisms in place?

## Conclusion

Ordering, versioning, and duplicate handling are three distinct aspects of the Domain Event lifecycle. Ordering should be guaranteed within the scope required by the business, usually per Aggregate. Aggregate Version describes state version; Event Sequence establishes event order; Schema Version describes payload structure. occurredAt is useful for auditing but does not replace sequence.

With at-least-once delivery, consumers need idempotency using eventId, Inbox, or idempotency keys at external services. Outbox persists Aggregate changes and events in the same transaction, yet publishers can still redeliver. Schemas must evolve deliberately so producers and consumers on different versions remain compatible. Combining ordering keys, sequence checks, versioning, Inbox/Outbox, retries, and replays according to practical needs enables reliable event processing without requiring unrealistic global ordering or end-to-end exactly-once guarantees.

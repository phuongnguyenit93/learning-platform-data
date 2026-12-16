# Managing Ordering, Duplicates, and Reprocessing

In systems communicating via messages or events, a message can arrive late, arrive multiple times, arrive out of order, or fail to reach a consumer on the first attempt. A consumer might finish business processing yet lose connection before acknowledging the message; the broker therefore redelivers it. A producer might persist data successfully yet fail while publishing; when retrying, the same event may be emitted again. A worker might stop mid-flight and another worker takes over the same work.

These are normal situations in distributed systems. Loosely coupled design must clarify the communication contract and how the system handles **ordering**, **duplicates**, and **retries**. Consumers must know what a message represents, which messages can be safely reprocessed, which ordering truly matters, and which errors should be retried or routed to manual handling.

Do not rely on the assumption that every message arrives only once and in the exact order the producer sent it. Instead, design idempotent handlers, use identifiers and sequence numbers where needed, record processing markers consistently, classify errors, and make retries observable.

## 1. Why Can Messages Be Duplicated or Out of Order?

A communication flow typically spans several steps: producer creates event, persists data, publishes, broker stores, consumer receives, executes business logic, and acknowledges. A failure can happen between any two steps.

Example:

1. Consumer receives a PaymentCaptured message.
2. Consumer records the successful payment in the database.
3. Consumer sends an ACK, but the connection drops before the broker receives the ACK.
4. Broker does not know the consumer finished, so it redelivers the message.
5. Consumer receives the same message a second time.

If the handler credits funds or grants entitlements again, data becomes corrupted. If the consumer records the outcome under a unique event ID and protects the operation with a transaction, redelivery can become a safe no-op.

Common sources of duplicates and out-of-order delivery:

- **At-least-once delivery:** broker redelivers messages when no ACK arrives or the consumer errors.
- **Producer-side retries:** producer does not know whether the previous publish succeeded, so it resends.
- **Ambiguous timeouts:** remote call times out even though the receiving side may have completed the operation.
- **Multiple consumers:** messages are processed concurrently and finish in a different order than received.
- **Multiple partitions or queues:** ordering is guaranteed only within a bounded scope.
- **Replay and redrive:** old messages are replayed from logs or dead-letter queues.
- **Asynchronous tasks:** a worker runs longer than expected, gets terminated, or work shifts to another instance.

Consequently, "sent," "received," "processed," and "acknowledged" are distinct states. Contracts must define system responsibilities at each step.

## 2. Distinguishing Receive Order, Processing Order, and Completion Order

These three concepts are not synonymous:

- **Receive order:** the order in which a consumer receives messages.
- **Processing start order:** the order in which handlers begin executing.
- **Completion order:** the order in which business effects are committed.

Even if a broker delivers A before B, a consumer might dispatch A and B to two different workers. B finishes before A. If both update the same aggregate, the final state may fail to reflect the intended business sequence.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant W1 as Worker 1
    participant W2 as Worker 2
    P->>B: Event A
    P->>B: Event B
    B->>C: Deliver A
    B->>C: Deliver B
    C->>W1: Process A
    C->>W2: Process B
    W2-->>C: B completes first
    W1-->>C: A completes later
~~~

If A and B are independent, out-of-order completion may be acceptable. If B requires state created by A, the consumer must protect business ordering.

Before demanding ordering, determine its scope:

- System-wide?
- Per customer?
- Per order or aggregate?
- Per account or partition key?
- Only among certain event types?

Global ordering usually reduces scalability and increases latency. Many business flows only require ordering per key, such as applying all events for the same OrderId in sequence.

## 3. Using Identifiers and Sequences to Identify Messages

An event should carry stable identifiers and metadata sufficient for consumers to identify its origin, order, and version. Example:

~~~json
{
  "eventId": "evt-7f21",
  "eventType": "PaymentCaptured",
  "aggregateId": "order-2048",
  "sequence": 12,
  "occurredAt": "2026-12-11T03:15:00Z",
  "schemaVersion": 2,
  "correlationId": "corr-91a2",
  "causationId": "cmd-48d1",
  "payload": {
    "orderId": "order-2048",
    "amountMinor": 12500000,
    "currency": "VND"
  }
}
~~~

Fields serve distinct purposes:

| Field | Purpose |
| --- | --- |
| eventId | Unique identifier of a logical event, preserved across republishing |
| eventType | Event type and business meaning |
| aggregateId | Partitioning key or target object affected by the event |
| sequence | Position of the event in the aggregate's history |
| occurredAt | Business occurrence time as defined by producer |
| schemaVersion | Payload structure version |
| correlationId | Links multiple steps across the same processing flow |
| causationId | Indicates the command or event that caused the current event |

Do not use timestamps as sequences when exact ordering matters. Two events can share the same timestamp; clocks across instances can skew; events can be published later than when the business fact occurred. A per-aggregate sequence or monotonically increasing version is usually more suitable.

The Event ID must represent the same logical event across all delivery attempts. If a producer generates a new ID on every retry, consumers cannot detect duplicates by ID. Conversely, two distinct business events must never share an ID just because their payloads match.

## 4. Idempotency: Processing the Same Request Multiple Times Without Repeating Effects

An operation is **idempotent** if executing it multiple times with the same identifier or conditions produces no observable change after the first execution. For example, "set order status to PAID" can be idempotent if repeated updates cause no extra side effects. "Add 100,000 VND to balance" is not idempotent if each call adds again.

Idempotency is critical when systems use at-least-once delivery or retry remote calls. Consumers should have a way to recognize an already-processed operation and avoid reapplying its business effect.

A common approach is storing processed event IDs:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The primary key prevents the same consumer from recording the same event ID multiple times. The consumer can use a transaction:

~~~text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, event_id)
  if key already exists:
      skip business effect
  if insert succeeds:
      apply business change
      write next event to outbox if needed
COMMIT
ACK message
~~~

The crucial point is that the processing marker and the business effect must commit within the same transaction boundary when they share the same database. Recording the processed marker first and crashing before the business update can cause redelivered messages to be skipped despite unfinished work. Updating business state first and recording the marker in a separate transaction can cause duplicate effects if a crash happens in between.

Java pseudocode example:

~~~java
public void handle(PaymentCaptured event) {
    transaction.execute(() -> {
        boolean firstDelivery = inbox.tryRecord(
                "order-projection",
                event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        orderProjection.applyPaymentCaptured(event);
    });
}
~~~

In this example, `tryRecord` must perform an insert backed by a unique constraint or an equivalent concurrency-safe operation across concurrent consumers. Simply checking "does it exist" and then inserting in two separate statements without a unique constraint is insufficient; two workers could both see it absent simultaneously.

ACK should be sent after the transaction commits. If commit succeeds but ACK fails, the broker can redeliver; the inbox recognizes the event was already handled and the handler skips repeating the effect.

## 5. Idempotency Keys for Commands and APIs

Idempotency is not only for event consumers. A client may resend a payment creation request after not receiving a response, even though the server already executed the transaction. An idempotency key lets the server recognize retries of the same intent.

Example request:

~~~http
POST /payments
Idempotency-Key: order-2048-payment-attempt-1
Content-Type: application/json
~~~

The server stores the key, caller scope, request fingerprint, and result. When receiving the key again:

- If the key already completed and the request matches, return the stored result.
- If the key is currently in progress, return an in-progress status or wait per contract.
- If the same key arrives with a different payload, reject it because one key must not represent two different intents.
- If the first attempt failed transiently, apply the defined retry policy; do not arbitrarily create a new transaction.

Keys should have a clear scope, such as tenant, operation, or account. Do not use short strings that could collide across users. Key retention must exceed the window during which clients or brokers might retry, while also considering audit needs and protection against late duplicates.

## 6. Enforcing Per-Aggregate Ordering

When ordering matters, producers should assign monotonically increasing sequences per aggregate. Consumers keep the last applied sequence and compare incoming events against it.

Suppose an order emits:

| Sequence | Event | Meaning |
| --- | --- | --- |
| 10 | OrderCreated | Order was created |
| 11 | PaymentAuthorized | Payment was authorized |
| 12 | PaymentCaptured | Funds were captured |
| 13 | OrderShipped | Order was handed to carrier |

If a consumer receives sequence 12 before sequence 11, it can:

- **Buffer:** hold event 12 in a staging store and wait for event 11.
- **Bounded retry:** delay event 12 to wait for the missing part.
- **Rebuild state:** fetch a snapshot or history from the authoritative source and apply applicable events.
- **Reject and alert:** if out-of-order arrival is an unrecoverable contract violation.

Do not automatically apply event 12 and drop 11 if order affects state. Nor should you retry indefinitely without a mechanism to detect missing sequences.

~~~java
public ApplyResult apply(OrderEvent event) {
    long lastSequence = projection.lastSequence(event.aggregateId());

    if (event.sequence() <= lastSequence) {
        return ApplyResult.alreadyApplied();
    }

    if (event.sequence() > lastSequence + 1) {
        pendingEvents.store(event);
        return ApplyResult.waitingForEarlierEvent();
    }

    projection.apply(event);
    projection.updateSequence(event.aggregateId(), event.sequence());
    return ApplyResult.applied();
}
~~~

This snippet illustrates the logic; in implementation, updating the projection and `lastSequence` must happen within the same transaction, using locking or optimistic concurrency to prevent two workers from applying simultaneously. After applying an event, the worker can check the pending store to process subsequent contiguous sequences.

Sequences must have a clear scope. If each aggregate has its own sequence, never compare sequences across two different aggregates. If producers can emit events from multiple independent sources, an arbiter or authoritative versioning mechanism is needed instead of stitching incompatible sequence numbers together.

## 7. Broker Ordering and Partition Keys

Many brokers only guarantee ordering within a partition, queue, or session, not globally across all messages.

To keep events for the same aggregate on one ordered stream, producers commonly use the aggregate ID as the partition key:

~~~text
partitionKey = aggregateId
~~~

That routes events for the same order to the same partition. However, consumers must still watch for:

- A partition can be consumed sequentially at receive time while asynchronous handlers still complete out of order.
- Increasing partition counts can change how keys hash when configuration or partitioning algorithms change.
- Multiple producers writing to the same aggregate must coordinate sequences or ownership to avoid conflicts.
- Retries or redrives can route older messages onto different streams and break ordering.
- Consumer group rebalancing can reassign partition ownership across workers; processing state must be durable.

Read the exact ordering guarantees of the broker in use. Do not infer global ordering simply because a simple test happened to deliver messages in order.

## 8. Outbox to Prevent Losing Events Between Database and Broker

A common problem occurs when an application updates its database and publishes an event:

1. Save the order as PAID in the database.
2. Publish OrderPaid to the broker.

If the database commits successfully but publishing fails, consumers never learn the order was paid. If publishing succeeds but the database rolls back, the event describes a change that does not exist.

Transactional Outbox closes this gap by persisting business data and an outbox record in the same transaction:

~~~mermaid
flowchart TB
    A[Application Service] --> TX[Database Transaction]
    TX --> O[(Update Order)]
    TX --> E[(Insert Outbox Event)]
    E --> R[Outbox Relay]
    R --> B[Message Broker]
    B --> C[Consumer]
~~~

The outbox relay reads unpublished records and sends them to the broker. If the relay crashes after the broker receives the event but before marking the outbox record sent, the relay may resend it. Hence, outbox reduces lost events without eliminating duplicate deliveries. Consumers still need idempotency.

An outbox record should carry a stable event ID, aggregate ID, sequence, event type, payload, creation timestamp, and publish status. If per-aggregate ordering is needed, the relay must avoid sending a later sequence before an earlier unpublished event of the same aggregate. Partition keys, per-aggregate claiming, or appropriate serialization mechanisms can be used.

Do not mark an event sent before the broker confirms receipt according to the protocol in use. Also establish policies for persistently failing records, retries, alerting, and cleanup of published records.

## 9. Inbox for Safely Handling Duplicate Messages

Inbox is a consumer-side pattern. The consumer records received/processed messages in a durable store. When a message is redelivered, the inbox lets the consumer recognize the event already completed.

A typical workflow:

1. Receive message and validate envelope.
2. Start transaction.
3. Attempt to insert a unique inbox key combining consumer and event ID.
4. If the key already exists, skip business effects; finish transaction.
5. If the key is new, apply business changes.
6. Write follow-up events to outbox if needed.
7. Commit transaction.
8. ACK message.

Inbox and outbox can reside in the consumer's database so processing markers, projection updates, and outgoing events commit consistently.

If side effects occur outside the database—such as calling a payment API or sending an email—a local database transaction cannot automatically roll them back. In that case, use an idempotency key on the target system, an explicit state workflow, or reconciliation. Marking the inbox before calling the external API risks losing the effect on crash; marking after calling risks duplicates if crashing before writing the marker. No simple two-step ordering solves this boundary if the external side does not support idempotency or outcome queries.

## 10. Classifying Errors Before Retrying

Not every error should be retried. Retrying a permanent data error only adds load and delays spotting the real issue.

| Error Category | Examples | Typically Appropriate Action |
| --- | --- | --- |
| Transient | Timeout, connection reset, rate limit, temporary service unavailability | Retry with backoff and limits |
| Invalid data | Missing required field, bad schema, unsupported enum code | Do not retry indefinitely; quarantine and investigate |
| Business violation | Order already canceled, payment declined | Record business outcome; do not technically retry absent a new policy |
| Concurrency conflict | Optimistic lock conflict, earlier sequence not yet arrived | Conditional retry or wait for prior event |
| Configuration/auth error | Expired credentials, revoked permissions | Pause or slow retry after fixing configuration; alert operations |
| Unknown outcome | Consumer crash or unclear external call result | Query status, use idempotency, and retry safely |

Handlers must distinguish message-processing failures from business outcomes. A declined payment can be a valid outcome, not an error requiring the broker to redeliver endlessly.

## 11. Backoff, Jitter, and Retry Limits

Continuous immediate retries can overload an already struggling system. Exponential backoff increases wait intervals with attempt count:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n)
\]

Jitter adds random variation so multiple consumers do not retry simultaneously:

\[
actualDelay_n = random(0,\ delay_n)
\]

This is one illustrative form of full jitter; systems may use other formulas as needed. Essentials include:

- Maximum attempt count or overall deadline.
- Upper bound on backoff.
- Jitter to avoid synchronized retry storms.
- Classification of retryable errors.
- Per-attempt timeouts.
- Metrics and logs for retry counts, wait times, and outcomes.

Do not stack uncoordinated retries across layers. For instance, an HTTP client retrying three times, an adapter retrying three times, and a message consumer retrying three times can multiply actual calls far beyond expectations. Define which layer owns retries for each error class.

## 12. Dead-Letter Queues and Controlled Reprocessing

When a message exceeds retry limits or cannot be processed automatically, it can be moved to a dead-letter queue (DLQ) or quarantine. DLQs preserve messages and error details for investigation instead of blocking a partition or queue indefinitely.

A DLQ record should retain:

- Payload or reference to original payload.
- Event ID, event type, aggregate ID, and sequence.
- Failed consumer or subscription.
- Attempt count and timestamp of most recent attempt.
- Error code, error category, and correlation ID.
- Handler/schema version if available.
- Source metadata and original message creation time.

Redrive process:

1. Verify whether the root cause has been fixed.
2. Check whether the message is still valid against current state.
3. Check event ID and inbox markers to determine whether effects already occurred.
4. Choose between replaying the original message or issuing a new corrective command.
5. Preserve correlation and provenance for traceability.
6. Monitor redrive outcomes and remaining backlog.

Do not blindly replay an entire DLQ into production without analysis. Older messages may no longer fit current state; out-of-order replay can overwrite data or duplicate effects.

## 13. Replaying Events and Rebuilding State

An event log can be replayed to rebuild a projection or recover a consumer. Replay is an intentional operation and differs from retrying a failed message.

When replaying:

- Identify which consumer or projection is being rebuilt.
- Use dedicated checkpoints/offsets for the replay run.
- Isolate external side effects such as emails, payments, or notifications so they are not accidentally resent.
- Preserve original event IDs and sequences.
- Verify schema versions and compatibility.
- Ensure projections can be rebuilt from snapshots or event history by design.

A consumer building a read model can replay safely if projection updates are deterministic and events are applied in proper order. A consumer charging payments or sending emails cannot replay arbitrarily because external side effects may be irreversible.

If a business action needs to be run again, issue a new command with a clear identifier and reason rather than pretending it was the original message delivery.

## 14. Event Versioning and Compatibility

When events are retained long-term or replayed, consumers may encounter older schemas. Producers and consumers need a compatibility policy:

- Add optional fields with meaningful defaults where suitable.
- Do not change the meaning of existing fields without changing version or event type.
- Do not remove fields that older consumers still require.
- Maintain versioned mappers when multiple schemas coexist.
- Split into a new event if business semantics change substantially.
- Test sample payloads across supported versions.

Do not include a `schemaVersion` field without a handling policy. Consumers must know which versions are supported, which can be upcast/converted, and which must be quarantined.

If a new event changes semantics, do not silently map it onto old state just to keep a consumer running. Make the contract and migration path explicit.

## 15. Observing Ordering, Duplicates, and Retries in Production

To operate reliably, the system must record:

- Counts of messages received, succeeded, duplicated, and rejected.
- Retry counts, time from initial attempt to success, and DLQ counts.
- Latency from `occurredAt` to consumer processing time.
- Sequence gaps or out-of-order events per aggregate.
- Pending job counts, age of oldest message, and backlog duration.
- Error rates by event type, consumer, schema version, and provider.

Logs should include event ID, aggregate ID, sequence, correlation ID, and consumer name. Avoid logging sensitive payload fields or secrets. Use metrics to spot trends and traces to connect steps across producer, broker, and consumer.

Useful alerts can fire when sequence gaps climb, DLQs fail to drain, oldest-message age exceeds thresholds, or retries spike abnormally. Distinguish normal traffic backlogs from stuck handlers.

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming messages arrive only once | Business effects can repeat | Idempotency keys and inbox |
| Generating a new event ID on publish retry | Cannot recognize duplicates | Keep the event ID of the logical occurrence |
| Sending ACK before business commit | Message can be lost even if effect never saved | Commit first, ACK after |
| Recording processed marker in a separate transaction from effect | Crash can cause marker and data to diverge | Record in the same transaction when possible |
| Relying on timestamps for absolute ordering | Clock skew and equal timestamps cause errors | Per-aggregate sequence numbers |
| Assuming the broker preserves global order | Consumers apply out of order | Understand ordering scope, partition keys, and sequences |
| Retrying every error indefinitely | Load spikes and poison messages block streams | Classify errors, limit retries, use DLQ |
| Replaying events that trigger external side effects | Duplicate emails or duplicate charges | Separate projection replay from side effects |
| Publishing events after commit without outbox | Events can be lost when publishing fails | Transactional Outbox |
| Redriving DLQ without checking current state | Stale events corrupt current state | Analyze, verify idempotency and ordering |

## 17. Safe Message-Processing Design Process

When designing a consumer or event flow, follow these steps:

1. **Clarify message semantics.** Is this an occurred event or an action command? Who owns the contract?
2. **Choose delivery semantics.** Can the system redeliver? How must the consumer tolerate at-least-once delivery?
3. **Stabilize message identity.** Are event ID, aggregate ID, sequence, schema version, and correlation ID appropriate?
4. **Define ordering scope.** Is global ordering truly needed or only per aggregate/partition?
5. **Design idempotency.** Use inbox, unique constraints, idempotency keys, or deterministic updates.
6. **Define transaction boundaries.** Are processing markers, business updates, and outbox committed consistently?
7. **Classify errors.** Which errors retry, which quarantine, and which are valid business outcomes?
8. **Establish retry policy.** Are backoff, jitter, deadlines, limits, and retry ownership defined?
9. **Design DLQ and redrive.** Who investigates, what conditions allow replay, and how is provenance preserved?
10. **Test failure scenarios.** Duplicates, out-of-order delivery, crash after commit before ACK, ambiguous timeouts, replay, and concurrent retries.
11. **Monitor operations.** Are metrics, logs, and alerts tracking backlogs, duplicates, sequence gaps, and DLQs?

Review checklist:

- Does the message keep a stable logical identifier across republishes?
- Is the consumer safe when receiving the same message multiple times?
- Are processing markers and business changes committed atomically?
- Does ACK occur only after effects are durably stored?
- Is ordering scoped accurately to business needs?
- What policy handles sequence gaps and stale events?
- Do retries include error classification, backoff, jitter, and limits?
- Does the DLQ have clear investigation and redrive procedures?
- Does replay prevent unintended side effects?
- Can an event be traced end-to-end across producer, broker, and consumer?

## 18. Conclusion

Messaging and event-driven systems must assume messages can be redelivered, delayed, or out of order. Safe management requires stable identifiers, business-scoped sequences, idempotent consumers, proper transaction boundaries, and controlled retries.

Outbox synchronizes database changes with event-publishing intent; inbox lets consumers recognize already-processed messages; partition keys and sequences support ordering; backoff, DLQs, and redrive support error recovery. These mechanisms work together without replacing one another. Clarify broker guarantees, transaction boundaries, and external side effects to design flows that reprocess safely, stay observable, and avoid depending on accidental execution order.

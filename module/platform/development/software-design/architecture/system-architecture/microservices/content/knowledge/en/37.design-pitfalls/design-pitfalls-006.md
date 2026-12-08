# Assuming Going Asynchronous Automatically Solves Consistency

> **Topic:** Software Design Architecture → System Architecture → Microservices → Design Pitfalls.
>
> **Key message:** Turning a synchronous call into a message or event can reduce temporal coupling between producer and consumer, absorb traffic spikes, and let components keep operating when a consumer is temporarily unavailable. However, **asynchrony does not automatically make data consistent, eliminate race conditions, guarantee ordering, prevent duplicates, or turn multiple databases into an atomic transaction**. It changes how the system coordinates; therefore, you must explicitly design semantics, intermediate states, delivery guarantees, idempotency, ordering, reconciliation, and user experience.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish synchronous request/response, asynchronous commands, domain events, message queues, event streams, and background jobs.
2. Explain why asynchronous communication often introduces or exposes eventual consistency, without automatically guaranteeing business consistency.
3. Distinguish consistency, atomicity, isolation, durability, ordering, delivery semantics, and freshness.
4. Identify duplicate delivery, out-of-order events, lost updates, stale reads, concurrent writes, and partial failures.
5. Design idempotent and version-aware consumers to handle repeated or late messages.
6. Use transactional outbox/inbox to close failure gaps between database commits and event publishing/consuming.
7. Choose partition keys, aggregate versions, sequences, and concurrency controls aligned with business invariants.
8. Design sagas/orchestration/choreography and compensating actions for multi-service workflows.
9. Define read-your-writes, monotonic reads, freshness SLOs, and `PENDING`/`UNKNOWN`/`COMPLETED` states for products.
10. Know when request/response is required, when events/queues fit, and when to combine both.
11. Verify correctness using fault injection, replay, concurrency tests, reconciliation, and telemetry.
12. Avoid inaccurate claims such as "Kafka guarantees system-wide exactly-once" or "publishing an event means all services are updated."

Code snippets, durations, thresholds, and numbers in this lesson are examples. Actual delivery semantics depend on your broker, database, connectors, configuration, and how the application uses them.

## 2. The Pitfall: Thinking a Message Queue Makes Data Consistent on Its Own

Consider an order placement flow:

~~~text
Order Service
   │
   ├── write Order DB
   │
   └── publish OrderCreated
              │
              ▼
           Broker
              │
              ▼
       Inventory Consumer
              │
              ▼
         Inventory DB
~~~

The team replaces a direct HTTP call from Order to Inventory with an `OrderCreated` event. The Order API responds faster, the producer does not wait for Inventory, and the broker buffers messages when the consumer is offline.

Yet new questions arise:

- What if the Order DB commit succeeds, but publishing the event fails?
- If the broker delivers the event twice, does Inventory reserve stock twice?
- If Order version 8 arrives after version 9, how does the consumer handle it?
- What if Inventory finishes processing and crashes before sending an ack?
- If Order reported success to the user while reservation is incomplete, what does the UI display?
- If two concurrent checkouts buy the last SKU, who decides availability?
- If consumer lag hits 20 minutes, is on-screen inventory data considered current?
- If an event lands in a dead-letter queue, does the workflow complete by itself?

**Asynchrony partially solves temporal coupling.** It does not automatically answer questions of correctness and business state.

## 3. Distinguishing Easily Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Synchronous | Caller waits for response within the same interaction | Order calls Payment API |
| Asynchronous | Caller dispatches work/message and proceeds; outcome arrives later or is queried | Order emits `OrderCreated` |
| Atomicity | A group of changes all succeed or all fail within a transaction boundary | Update Order + insert Outbox |
| Consistency | Before/after state obeys defined invariants and rules | Never sell beyond stock |
| Isolation | Concurrent operations do not produce invalid states per isolation rules | Two checkouts racing for the last SKU |
| Durability | Committed changes survive per storage guarantees | Committed DB transaction |
| Delivery guarantee | Semantics under which broker/consumer may receive and process messages | At-least-once |
| Ordering | Which messages have guaranteed order and within what scope | Per partition/key |
| Idempotency | Repeating the same operation produces no extra business effect | Same payment idempotency key |
| Freshness | How up to date a replica is compared to the source | Projection lagging 3 seconds |
| Reconciliation | Comparing and repairing discrepancies against the authoritative source | Matching Payment against Order |

A system can deliver a message once within one technical scope and still end up with corrupted business data. Conversely, a system that delivers messages multiple times can maintain accurate business outcomes if consumers are idempotent.

## 4. Synchronous Does Not Guarantee Consistency Either

Another misconception is that synchronous calls are always consistent while only asynchronous calls bring eventual consistency.

Example:

~~~text
Order ──HTTP──► Payment
   │                │
   │                └── Payment DB commit
   │
   └── timeout before receiving response
~~~

Payment may have authorized successfully while the response was lost on the network. Order does not know whether the transaction succeeded. Retrying without idempotency can create a second authorization.

A successful HTTP response does not guarantee Order DB and Payment DB committed atomically either. If Payment returns 200 and Order crashes before saving state, the two systems still diverge.

**Synchronous calls give the caller immediate feedback**, yet they do not create a distributed transaction or atomic commit across services. Correctness depends on transaction boundaries, idempotency, state machines, and recovery.

## 5. What Does Eventual Consistency Actually Mean?

**Eventual consistency** is a model in which replicas may temporarily differ after a change, yet if no new changes arrive and propagation/application continues successfully, they converge to an appropriate state.

Example:

~~~text
t0: Customer DB: email = old@example.test
t1: Customer changes email to new@example.test
t2: Event is published
t3: Notification receives event
t4: Notification projection updates to new email
~~~

Between `t1` and `t4`:

- Customer API returns the new email.
- Notification's projection may still hold the old email.
- Search or Analytics may update at different times.

This is an acceptable designed state if consumers know data can be stale and business behavior accounts for it.

### 5.1. "Eventually" requires conditions and bounds

You cannot simply say "data will become consistent eventually." Specify:

- Does the producer emit events durably?
- Does the broker retain messages long enough?
- Will the consumer recover and resume?
- Can poison messages get stuck in retries/DLQ?
- Are schemas still compatible?
- Can the consumer apply the event successfully?
- Could events be skipped due to bad offsets/checkpoints?
- Could something else overwrite with stale data?
- Is there a replay/reconciliation process?

If a message sits in a dead-letter queue forever with nobody acting on it, data **never converges automatically**.

### 5.2. Defining convergence by business semantics

Not every replica must match byte-for-byte. Order's price snapshot at checkout legitimately differs from Catalog's current price. A Customer projection might store only a contact reference while the source holds the full profile.

Convergence means replicas reflect the agreed semantics, versions, and freshness.

## 6. What Do Message Brokers Guarantee?

Brokers typically provide:

- Message buffering when consumers are slow or temporarily offline.
- Acknowledgements and offsets.
- Configurable retries or redelivery.
- Persistence and replication per durability settings.
- Partitioning and ordering within defined scopes.
- Consumer groups or subscriptions.
- Dead-letter handling depending on product/configuration.
- Retention and replay for event streaming.

Brokers do not automatically guarantee:

- That the producer committed its database alongside publishing.
- That consumers execute business logic successfully.
- That consumers avoid duplicate side effects.
- Atomic commits across multiple databases.
- Global ordering across all events.
- That consumers apply the newest event.
- That projections remain business-accurate.
- That every message finishes within desired deadlines.

### 6.1. Acknowledgement differs from business completion

A consumer might acknowledge a message after putting it into a local processing queue before the business action finishes. Define the exact boundary for acknowledgement and what constitutes processed state.

### 6.2. Producer confirmation differs from consumer completion

A publisher confirm indicates the broker received/persisted the message per broker guarantees. It does not mean Notification, Inventory, or Analytics have finished processing it.

### 6.3. Broker durability requires proper configuration

Replication factors, acknowledgements, persistence, quorums, retention, disk capacity, and failure recovery all matter. Never claim "we use Kafka/RabbitMQ so messages cannot be lost" while ignoring configuration and failure modes.

## 7. Delivery Semantics: At-Most-Once, At-Least-Once, and Exactly-Once

### 7.1. At-most-once

A message is processed at most one time, but can be lost if failures strike in certain windows.

Advantage: avoids duplicates under the chosen semantics. Drawback: work can be dropped.

Suitable for non-critical telemetry/notifications or regenerable data where the business accepts loss.

### 7.2. At-least-once

Messages are retried/redelivered until acknowledged per policy, meaning consumers may receive them more than once.

Advantage: reduces message loss on transient failures. Drawback: requires idempotency/deduplication.

This is the typical model in real-world distributed systems.

### 7.3. Exactly-once

"Exactly-once" is meaningful only when stating the **scope**: broker processing, transactional consume-produce within one ecosystem, or business side effects across databases and external providers.

For example, a broker offering transactional consume-and-produce within its own cluster does not make a charge call to an external payment provider execute only once. You still need idempotency keys and provider-side contracts.

### 7.4. Comparison table

| Guarantee | Can lose messages? | Can duplicate? | Consumer requirement |
| --- | --- | --- | --- |
| At-most-once | Yes, depending on failure windows | No redelivery per semantics | Tolerate loss or have rebuild source |
| At-least-once | Minimized via retries, depending on retention/config | Yes | Idempotency/deduplication |
| Broker-scoped exactly-once | Subject to specific transaction/durability guarantees | No duplicates within that scope | Follow transaction/offset protocol |
| End-to-end business exactly-once | Cannot be inferred solely from the broker | Cannot be inferred solely | Domain idempotency, durable state, reconciliation |

## 8. Duplicate Delivery and Idempotency

A common scenario:

~~~text
1. Consumer receives PaymentAuthorized
2. Consumer updates Order DB to PAID
3. Consumer crashes before ACK
4. Broker redelivers PaymentAuthorized
5. Consumer processes again
~~~

If the second run sends another email, generates a second invoice, or deducts stock again, the system produces duplicate side effects.

### 8.1. Idempotent operations

An idempotent operation yields an equivalent business result when repeated with the same identity/input per contract.

Examples:

- `setOrderPaymentState(PAID, paymentId)` can be idempotent if checking version and payment reference.
- `incrementStockReservedBy(1)` is not idempotent if executed again.
- `reserve(orderId, sku, qty)` can be idempotent if the owner enforces a unique reservation key.

### 8.2. Using event IDs for deduplication

Example inbox table:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

The consumer records processed message IDs. The unique constraint stops two concurrent workers from treating the same message as new, provided **the dedup record and business update commit atomically**.

### 8.3. Local transaction for dedup and side effects

~~~text
BEGIN
  INSERT processed_messages(consumer, message_id)
    -- unique key rejects duplicate
  UPDATE order_projection ...
  INSERT notification_outbox ...
COMMIT
ACK message
~~~

If the transaction rolls back, the message can be redelivered and reprocessed. If the transaction commits and the ack fails, the next delivery gets deduplicated. The outbox decouples emitting downstream side effects from the local transaction.

### 8.4. Dedup retention

Do not purge `processed_messages` records too early if the broker can replay older messages. Retention must align with message retention, replay windows, business idempotency, and storage cost.

### 8.5. Idempotency keys at the domain owner

For a Payment API, the caller sends a stable idempotency key for a business attempt. Payment Service stores the key and outcome; retries with the same key return the stored result instead of creating a new charge.

Keys must have clear scope, retention, and conflict semantics. Never generate a fresh key on each retry.

## 9. Ordering: Later Arrival Does Not Mean Newer Data

Suppose a Customer changes state:

~~~text
Version 7: email = old@example.test
Version 8: email = new@example.test
Version 9: emailVerified = true
~~~

A consumer receives them in order `9, 8, 7` due to retries or multiple partitions. Applying them blindly reverts the projection to the old email.

### 9.1. No global ordering by default

Brokers usually guarantee order only within a scope such as a partition or queue, depending on configuration and consumer concurrency. Multiple partitions process in parallel with no global order across all keys.

### 9.2. Partition keys

If per-aggregate ordering is needed, use the aggregate ID as the partition key so events for that aggregate land in the same partition (broker permitting). You still must check producer concurrency, retries, and consumer processing order.

### 9.3. Aggregate versions

Events carry monotonically increasing versions:

~~~json
{
  "eventId": "evt-9002",
  "aggregateId": "customer-123",
  "aggregateVersion": 9,
  "eventType": "CustomerVerificationChanged"
}
~~~

Consumers can:

- Apply if version exceeds current version and semantics permit.
- Ignore duplicates/older versions.
- Buffer or retry if an earlier version is missing and the business requires every transition.
- Query the owner API or rebuild the projection when detecting a gap.

Not every projection needs every transition; some only need latest state. Make that an explicit decision.

### 9.4. Versions do not replace concurrency control

Two commands both reading version 7 and attempting to write version 8 can race. The owner needs optimistic locking, compare-and-set, serializable transactions, or appropriate locks.

## 10. Lost Updates and Concurrent Writes

Two consumers handle the same entity:

~~~text
Consumer A reads balance = 100
Consumer B reads balance = 100
Consumer A writes balance = 90
Consumer B writes balance = 80
~~~

Because B calculated on stale data, A's update is overwritten. Asynchrony often increases concurrency since many messages execute in parallel.

### 10.1. Optimistic concurrency

Use a version check:

~~~sql
UPDATE accounts
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :id
  AND version = :expected_version;
~~~

If zero rows updated, the data changed; re-read and re-apply the business rule or reject the command.

### 10.2. Pessimistic locking

Rows/aggregates can be locked inside short transactions when invariants require serialization. Avoid holding locks across remote calls or message waits, as this creates contention and deadlocks.

### 10.3. Atomic conditional updates

Some invariants can be enforced directly in the DB:

~~~sql
UPDATE inventory
SET available = available - :qty
WHERE sku = :sku
  AND available >= :qty;
~~~

Inspect the updated row count to determine whether the reservation succeeded. The DB transaction decides authoritative quantity; events merely announce the outcome after commit.

### 10.4. Serialize per aggregate

A partition/queue per key or actor-style processing can serialize updates for the same aggregate. Balance throughput against hot keys; partitioning never replaces business validation.

## 11. Transactional Outbox: Never Separate DB Commits from Publishing

Classic bug:

~~~text
Application:
  1. UPDATE orders
  2. COMMIT DB
  3. Publish OrderConfirmed
~~~

If step 2 succeeds and step 3 fails, the database holds new state unknown to consumers. If publishing happens first and the DB rolls back, consumers see an event for a change that never committed.

### 11.1. Outbox pattern

Inside one local DB transaction:

~~~text
BEGIN
  UPDATE orders SET status = 'CONFIRMED'
  INSERT INTO outbox(event_id, aggregate_id, type, payload)
COMMIT
~~~

Then a publisher reads the outbox and dispatches messages:

~~~text
Order DB + Outbox
       │
       ▼
Outbox Publisher
       │
       ▼
Broker
       │
       ▼
Consumers
~~~

### 11.2. What the outbox solves

- Business state and intent-to-publish commit atomically inside one database.
- If the publisher is offline, the outbox retains events to send later.
- Publishing can be retried safely.
- Provides an audit/recovery path for unsent events.

### 11.3. What the outbox does not solve

- The publisher can emit duplicates if it crashes after sending and before marking published.
- Consumers can fail or misprocess events.
- Broker/consumer ordering is not solved automatically.
- Multiple databases still lack a single shared transaction.
- Event payloads can still carry flawed semantics.

Consumers still need idempotency; the outbox needs monitoring for backlog, retries, and retention.

### 11.4. Outbox publisher

The publisher can poll in batches or use CDC. If multiple publisher instances read the outbox, use proper claiming/locking or leases. Avoid holding database transactions or row locks open during network sends.

### 11.5. Outbox cleanup

Delete or archive outbox rows only after policy guarantees publishing succeeded and retention/replay needs are met. Handle poison events and publisher offsets explicitly.

## 12. Inbox Pattern: Clarifying Message Processing Boundaries

A consumer inbox records received/applied message IDs inside a local transaction.

~~~text
Broker
  │
  ▼
Consumer
  │
  ▼
BEGIN
  ├── insert inbox record
  ├── validate aggregate version
  ├── update local projection/state
  └── write local outbox if needed
COMMIT
  │
  ▼
ACK
~~~

The inbox deduplicates messages and binds recording processed status with local state changes. If the consumer calls an external provider, that side effect still sits outside the local DB transaction; pair with idempotency keys or an outbox plus provider contract.

### 12.1. An inbox does not replace business idempotency

Two different event IDs can represent the same business action—for example, a producer re-emitting the same intent under a fresh event ID. Enforce domain/idempotency keys per operation, not solely per message ID.

## 13. Sagas: Multi-Service Workflows Do Not Become Atomic Automatically

Suppose checkout spans Order, Inventory, and Payment:

~~~text
Order: create PENDING
   │
   ▼
Inventory: reserve
   │
   ▼
Payment: authorize
   │
   ▼
Order: confirm
~~~

Each service commits a local transaction. Intermediate states are normal during execution. If a step fails, the saga executes compensating actions or transitions to a state needing resolution.

### 13.1. Compensation

If Payment is declined after Inventory reserved stock:

- Inventory releases the reservation.
- Order transitions to `PAYMENT_FAILED` or `CANCELLED`.
- Notification sends an appropriate message.

If Payment times out with an unknown outcome, do not blindly release stock or create a fresh payment immediately. Query/reconcile Payment using the idempotency key first.

### 13.2. Compensation is not a database rollback

Rolling back a local transaction applies only before commit. Compensation is a new business action that can fail and require retries.

For example, a refund is a new transaction; it never erases the history of the capture.

### 13.3. Orchestration

A coordinator stores workflow state, sends commands, and handles responses/timeouts. Advantage: process state is easy to inspect and policy is centralized. Risk: the coordinator can become a bottleneck or absorb too much domain logic.

### 13.4. Choreography

Services emit and consume domain events. Advantage: producers know little about consumers. Risk: workflows disperse across services, making cycles and stuck states harder to trace.

### 13.5. Sagas require durable state

A long-running saga must persist:

- Saga ID and business correlation.
- Current step/state.
- Command/event IDs.
- Deadlines/timeouts.
- Retry counts.
- Compensation state.
- Last error and owner.
- Manual intervention status.

Never keep an entire workflow solely in one process's memory.

## 14. The `UNKNOWN` State and Timeouts

A request timeout does not prove an operation failed. For example, the Payment provider may have processed the charge while the response was dropped.

A practical state machine:

~~~text
CREATED
   │
   ▼
SUBMITTED
   │
   ├── approved ──► SUCCEEDED
   ├── declined ──► FAILED
   └── timeout ───► UNKNOWN
                       │
                       ├── reconcile approved ─► SUCCEEDED
                       ├── reconcile declined ─► FAILED
                       └── still unknown ───────► PENDING_REVIEW
~~~

### 14.1. Do not turn `UNKNOWN` into `FAILED` prematurely

If Order marks payment failed and retries with a new key, it may double-charge. Hold `UNKNOWN`/`PENDING` until evidence arrives or policy/deadlines resolve it.

### 14.2. Status queries

Owner services should expose a lookup endpoint/operation by idempotency key or payment reference. This resolves ambiguity after timeouts without assuming the caller always receives the first response.

### 14.3. Reconciliation jobs

A job can cross-check Payment Service against provider settlement/status APIs, find transactions stuck in `UNKNOWN` too long, and update state per owner contract. Jobs must be idempotent, audited, and alert when reconciliation fails.

## 15. Read-Your-Writes and User Experience

After a user updates their profile, they refresh the page before the projection updates. Seeing old data, they assume the update failed.

Define consistency expectations:

### 15.1. Read-your-writes

After a user write succeeds, subsequent reads in the same session can be guaranteed to reflect that write. Achieve this by:

- Returning the authoritative result from the owner in the response.
- Returning a version/ETag and querying projections gated on that minimum version.
- Reading directly from the owner for a brief window.
- Updating local UI optimistically with an explicit pending status.

### 15.2. Monotonic reads

Users should not see a newer version and then revert to an older version when requests route across replicas/projections. Version tokens or session consistency help prevent this.

### 15.3. Eventual consistency with clear UX

Examples:

- "Order created; awaiting payment confirmation."
- "Update request is being processed."
- "Details may take a few seconds to appear in reports."
- "Payment is being verified; please do not resubmit."

Never report "fully completed" when only a message enqueue succeeded and the business operation is still underway.

### 15.4. Optimistic UI

UI can show temporary state before the backend workflow finishes. Provide reconciliation, visual rollback, or failure notices. Optimistic UI never replaces transaction guarantees.

## 16. Defining Consistency and Freshness SLOs

Never leave "eventually" unbounded.

Example for a Customer projection:

> 99% of `CustomerUpdated` events are applied to the Notification projection within 30 seconds; 99.9% within 5 minutes.

These targets are illustrative; choose them based on product requirements.

### 16.1. Useful metrics

- Event publish latency.
- Broker enqueue-to-consume lag.
- Oldest message age.
- Consumer processing duration.
- Retry/DLQ rates.
- Projection applied version.
- Source-to-projection freshness.
- Reconciliation mismatch count/age.
- Workflow completion time.
- `UNKNOWN`/`PENDING` state age.

### 16.2. Measure the right boundary

If broker lag is low yet the consumer updates its projection slowly due to DB locks, watching broker lag alone misses the delay. Measure from source event occurred/committed time to projection application time.

### 16.3. Do not let averages hide tail lag

A 1-second p50 lag can coexist with a 30-minute p99 lag. SLOs need percentiles or the percentage of records meeting deadlines, depending on semantics.

### 16.4. Freshness differs from correctness

A projection can update within 1 second while applying wrong mappings. Run quality checks/reconciliation to measure correctness separately.

## 17. Event Schemas and Semantic Versioning

Consumers cannot process events accurately if semantics are unclear.

Example:

~~~json
{
  "eventId": "evt-123",
  "eventType": "InventoryReserved",
  "schemaVersion": 2,
  "aggregateId": "reservation-456",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-12T03:20:00Z",
  "correlationId": "checkout-789",
  "data": {
    "orderId": "order-100",
    "sku": "SKU-1",
    "quantity": 2,
    "reservationStatus": "CONFIRMED"
  }
}
~~~

### 17.1. Distinguish event facts from commands

- **Command:** requests something to happen, e.g., `ReserveInventory`.
- **Event:** announces something has happened, e.g., `InventoryReserved`.

Commands can be rejected. Events should reflect committed facts per the owner's semantics. Confusing names cause consumers to assume a request succeeded when it has not.

### 17.2. Minimal event payloads

Include only fields needed by consumers. Avoid raw PII/secrets or dumping entire aggregates unnecessarily. Reference IDs allow authorized consumers to query the owner API if needed.

### 17.3. Schema compatibility

Adding optional fields is not always safe for strict consumers. New enums can break parsers. Changing units or field meanings silently corrupts data without raising exceptions.

Maintain a schema registry/contract tests, compatibility modes, deprecation windows, and plans for replaying old events.

### 17.4. Event identity differs from aggregate identity

- `eventId`: identifies a specific message/fact.
- `aggregateId`: identifies the entity/aggregate.
- `aggregateVersion`: state sequence of the aggregate.
- `correlationId`: links steps across a workflow.
- `causationId`: identifies the command/event that triggered this event.

Never overload one ID for all purposes.

## 18. Choosing Partition Keys and Consumer Concurrency

An event stream can be partitioned for parallel processing, but partitioning shapes ordering and load.

### 18.1. Key by aggregate

Use `orderId`/`customerId`/`reservationId` when ordering per aggregate matters. Events sharing a key route to the same partition on brokers supporting key-based partitioning.

### 18.2. Hot partitions

If one key generates heavy traffic or keys distribute unevenly, one consumer can bottleneck. Adding consumers will not help when strict per-key ordering requires sequential processing.

### 18.3. Parallel processing

Many aggregates can process in parallel while serializing within each aggregate. Still enforce optimistic versions or unique constraints on DB writes to guard against races.

### 18.4. Partition count changes

Increasing partition counts can remap key→partition assignments in some systems, complicating ordering between old and new events. Check semantics before altering partition counts during migrations.

## 19. Retries, Backoff, and Poison Messages

Consumers can fail due to:

- Transient network glitches.
- DB unavailability.
- Provider rate limits.
- Incompatible schemas.
- Malformed payloads.
- Business validation rejections.
- Deterministic bugs.

Not all failures should be retried identically.

### 19.1. Error classification

| Error | Typical action to consider |
| --- | --- |
| Transient network timeout | Bounded retry with backoff/jitter |
| DB transient failure | Retry local transaction |
| Provider 429 | Honor `Retry-After`, rate limit |
| Invalid schema/payload | Quarantine/DLQ and alert |
| Business rule rejection | Record rejected outcome; do not blindly retry |
| Stale aggregate version | Reload/reconcile or drop stale event per contract |
| Permission denied | Stop retrying quickly, alert config/security |
| Missing prerequisite | Bounded retry or wait for prerequisite event per workflow |

### 19.2. Exponential backoff and jitter

Aggressive retries overwhelm an already struggling dependency. Increasing backoff with jitter spreads attempts out. Enforce maximum attempts, maximum age, and deadlines.

### 19.3. A DLQ is not a trash bin

A dead-letter queue holds messages that cannot be processed under policy. Require:

- An owner.
- Alerts when count/age crosses thresholds.
- Error reason and correlation metadata.
- Controlled inspection/replay tooling.
- Procedures to fix schemas/data before replay.
- Auditing and idempotency.
- Retention policies.

A message entering a DLQ usually means an incomplete workflow; reflect that in business state.

## 20. Out-of-Order Events and How to Handle Them

Suppose Inventory emits:

~~~text
v10: ReservationCreated
v11: ReservationConfirmed
v12: ReservationReleased
~~~

The consumer receives `v12` before `v11`. Strategies:

1. **Latest-state projection:** apply the highest version if payloads are full snapshots and intermediate transitions are unneeded.
2. **Transition processing:** require exact sequential versions; buffer/retry or fetch state from the owner if a version is missing.
3. **Event sourcing:** preserve sequences and replay all facts per contract.
4. **Timestamp last-write-wins:** use only if business semantics allow it and clock/ordering assumptions are controlled; never default to this for finance or inventory.

### 20.1. Version gaps

If current version is 10 and version 12 arrives, the consumer can:

- Hold off applying and request version 11.
- Call the owner API for the current snapshot and update.
- Route the message to a retry/deferred queue.
- Emit a gap metric and alert.

Choose based on whether the consumer needs every transition or only current state.

### 20.2. Event time vs. processing time

`occurredAt` is when the business event occurred; processing time is when the consumer handles it. The two diverge under backlog or retries. Never use processing time to infer business order.

## 21. Concurrency and Invariants Must Be Protected at the Owner

Suppose inventory has 1 unit left and two concurrent checkouts send `ReserveInventory`.

If two consumer workers both read `available=1` and then write reservations, two reservations may be created for the same single unit. A queue does not prevent this if messages process concurrently or across different partitions.

### 21.1. The owner decides

Inventory Service must enforce invariants at its transaction boundary:

- Conditional updates.
- Row locks or serializable transactions.
- Unique reservation constraints.
- Atomic compare-and-set.
- Per-SKU serialization where appropriate.

Events announce `InventoryReserved` or `ReservationRejected` only after the outcome commits.

### 21.2. Never delegate invariants to projections

Order or Search may cache stock snapshots for display, but must never rely on stale copies to make final reservation decisions.

### 21.3. Overselling and business policy

Some businesses permit controlled overselling/backorders. That is a business policy that must be modeled explicitly, not an accidental side effect of eventual consistency.

## 22. Saga State and Intermediate States

A checkout may pass through:

~~~text
PENDING
  │
  ▼
INVENTORY_RESERVED
  │
  ▼
PAYMENT_PENDING
  │
  ├──► PAYMENT_AUTHORIZED ──► CONFIRMED
  │
  ├──► PAYMENT_DECLINED ────► RELEASE_INVENTORY ─► FAILED
  │
  └──► PAYMENT_UNKNOWN ─────► RECONCILIATION
~~~

Each state needs:

- Entry and exit conditions.
- Authoritative owner.
- Deadlines.
- Retry/compensation rules.
- User-visible meaning.
- Audit events.
- Recovery actions.

Do not set a premature `success=true` boolean for multi-step workflows.

### 22.1. Durable workflows

Persist saga state in a database or durable workflow engine. After a restart, the coordinator must know the last step, dispatched commands, and pending compensations.

### 22.2. Timeouts do not mean immediate compensation

If a Payment request times out, the provider may have already processed it. Query/reconcile before voiding or retrying. Wrong compensation can double-refund or release stock for a paid order.

## 23. CQRS and Read Models Do Not Automatically Guarantee Consistency

CQRS separates command models from query models. Query models usually update asynchronously:

~~~text
Command → Order Service → Order DB
                         │
                         ▼
                       Outbox
                         │
                         ▼
                       Broker
                         │
                         ▼
                   Order Read Model
                         │
                         ▼
                         UI
~~~

This optimizes queries and reduces coupling, yet read models can be stale or encounter projection bugs.

### 23.1. Watermarks/versions are needed

The read model can return `appliedVersion=42`. Clients can request a minimum version or display an updating indicator.

### 23.2. Rebuilding projections

If a projector bug misapplied events, you must know how to rebuild from authoritative sources/event history while handling tombstones and avoiding re-emitting side effects.

### 23.3. Projections are not sources of truth

Never handle business commands by directly mutating a read model. Commands go to the domain owner; projections serve queries only.

## 24. When to Use Synchronous Communication

Use request/response when the caller needs an immediate result to decide next steps and the dependency fits within latency budgets:

- Authorization checks.
- Confirming whether a reservation succeeded or was rejected.
- Price calculation requiring confirmation before locking an order.
- Looking up current state when stale copies are unacceptable.
- Operations with short, clear response contracts.

Design timeouts, deadlines, bulkheads, retry policies, idempotency, and fallbacks.

### 24.1. Never hold requests open for long workflows

If an operation can span minutes or involve human/external steps, returning `202 Accepted` with an operation ID and status endpoint/event subscription is often more suitable.

### 24.2. Synchronous does not mean cross-service transactions

A `200` response from Payment does not atomically commit Order DB and Payment DB. Sagas/state machines are still necessary when multiple domains change.

## 25. When to Use Asynchronous Communication

Async fits when:

- The producer does not need to wait for the consumer.
- Consumers can process later.
- Fan-out to multiple consumers is needed.
- Traffic bursts require buffering.
- Workloads are long-running or rely on slow providers.
- Consumers need replay/reprocessing.
- Workflows have explicit states and deadlines.

Examples: sending emails, updating analytics, building search projections, CRM syncing, document processing, or webhooks.

### 25.1. Do not use async to mask a weak API contract

If a consumer needs data immediately to confirm a business operation, firing an event and assuming success creates ambiguous state. Define a command response or explicit pending workflow.

### 25.2. Async still requires availability and capacity

Brokers can fill disks, hit quotas, lose partitions, or face consumer lag. Producers need backpressure/queue limits and policies for enqueue failures.

## 26. Hybrid Workflows: Synchronous Commands, Asynchronous Events

Checkout example:

~~~text
Client
  │ POST /checkout (idempotency key)
  ▼
Order API
  │ validate request
  │ create PENDING order + outbox
  ▼
202 Accepted + orderId
  │
  ▼
Workflow / consumers
  ├── Inventory.reserve
  ├── Payment.authorize
  └── Order state transitions
           │
           ▼
       OrderConfirmed event
           │
           ├──► Notification
           ├──► Fulfillment
           └──► Analytics
~~~

The API acknowledges receipt and creates a durable operation. The workflow proceeds asynchronously. Users can poll order status or receive updates. If the business requires immediate payment confirmation before responding, handle that synchronously and emit events for post-processing.

## 27. Consistency Models and Choices by Use Case

| Use case | Consistency expectation | Suitable design |
| --- | --- | --- |
| Account balance/ledger | Strict invariants, no double spend | Owner transactions, concurrency control, idempotency |
| Inventory reservations | Never exceed capacity rules | Atomic conditional updates/locking in Inventory |
| Product search index | Short lag acceptable | Event projections + freshness SLO |
| Email notifications | Can send later | Queue + retry + DLQ + idempotency |
| Analytics dashboard | Published batch/lag acceptable | Warehouse pipeline + watermarks |
| Order status UI | Can show pending, never regress versions | Owner status + version-aware projection |
| Payment provider outcome | Timeouts can be unknown | Idempotency + query/reconciliation |
| Customer profile | Read-your-writes desired | Owner reads or version-aware projection |

Not every replica needs strong consistency. Enforce **strong guarantees where invariants require them**, and establish clear freshness/consistency contracts everywhere else.

## 28. Example: Payment and Order Out of Sync

### 28.1. Scenario

1. Order creates `PENDING`.
2. Payment receives authorization and commits `AUTHORIZED`.
3. Payment publishes `PaymentAuthorized`.
4. Broker receives the event.
5. Order's consumer fails due to a schema parsing error.
6. Order remains `PENDING`.

Asynchrony decoupled timing, yet failed to complete the workflow automatically.

### 28.2. Investigation steps

- Does Payment's source of truth hold an authorization?
- Did the outbox/publisher emit the event?
- What are broker offsets/retention and consumer lag?
- Is the failed event in the DLQ?
- Are schema versions compatible?
- Did the Order consumer commit its inbox/order update?
- Was the event duplicated or out of order?
- Does a status reconciliation job exist?

### 28.3. Recovery

- Fix consumer/schema compatibility.
- Replay the message idempotently.
- Query the Payment owner to confirm state.
- Execute valid state transitions in Order.
- Verify invoice/notification/fulfillment side effects.
- Reconcile payment references against order states.

Never patch Order DB with direct SQL to mask symptoms if state machines, audit records, or downstream events would be bypassed.

## 29. Example: Old Event Overwrites a Newer Projection

### 29.1. Scenario

- `CustomerUpdated v12` is processed first.
- `CustomerUpdated v11` retries and arrives later.
- Projection applies `v11`, regressing the data.

### 29.2. Mitigations

- Store `aggregateVersion` inside the projection.
- Apply only when incoming version exceeds current version for full-snapshot events.
- For delta events, detect gaps and enforce sequential ordering.
- Partition by aggregate key when per-entity ordering is needed.
- Support replay/rebuild if a projector already corrupted data.
- Emit metrics for `stale-event dropped` and `version gaps`.

Do not rely on timestamps alone when clock skew or concurrent updates can scramble ordering.

## 30. Example: Consumer Finishes Work, Then ACK Fails

### 30.1. Scenario

Notification sends an email successfully. The process crashes before acknowledging the message. The broker redelivers and the email is sent a second time.

### 30.2. Resolution

- Derive a stable notification operation ID from the business event, recipient, and template purpose.
- Persist send state and provider references.
- Use provider idempotency where available.
- If the provider lacks idempotency, design best-effort deduplication and reconciliation while acknowledging/mitigating residual duplicate risk.
- Acknowledge only after local processing state is durable per protocol.

Adding an inbox table alone cannot guarantee an external side effect executes exactly once when the email provider does not participate in your transaction.

## 31. Example: Async Inventory Causes Overselling

### 31.1. Scenario

Order emits `ReserveRequested` for a SKU with 1 item left. Two consumer workers pull two requests concurrently. Both read `available=1` before writing reservations.

### 31.2. Design flaw

The team assumed a queue enforces sequentiality, ignoring multiple partitions or worker concurrency, and omitted atomic conditions in Inventory DB.

### 31.3. Fix

The Inventory owner enforces transactions/conditional updates or per-SKU serialization, unique reservation keys, and emits `InventoryReserved` or `ReservationRejected` post-commit. Order waits for the outcome and shows `pending`.

## 32. Backpressure and Queue Growth

Asynchrony can hide backlogs behind a broker, making producer APIs look healthy while workflows fall further behind.

For example, producers emit 1,000 messages/second while consumers process 700 messages/second. Under simple conditions, the backlog grows by ~300 messages/second.

Monitor:

- Queue depth.
- Oldest message age.
- Consumer throughput.
- Processing duration.
- Retry rate.
- DLQ count/age.
- Provider quotas/429s.
- Storage capacity and retention.

### 32.1. Scaling consumers is not always the answer

If consumers are bottlenecked by DB locks or external API quotas, adding workers can overload the dependency. Identify the bottleneck before scaling.

### 32.2. Queue limits and admission control

If queues saturate or message age exceeds deadlines, apply policy: reject, defer, degrade, shed load, or transition state. You cannot accept unbounded work and assume it will finish.

### 32.3. Deadline propagation

Every business operation has a deadline. Consumers must check whether a message is still relevant. Transactional emails may expire after minutes; stale recommendation refreshes can be dropped if a newer version exists.

## 33. Retry Amplification and Poison Messages

Multi-tier retries amplify load:

~~~text
Gateway retries Order
    ↓
Order retries Payment
    ↓
Payment retries Provider
~~~

One user request can spawn many attempts at each tier. Enforce an overall retry budget/deadline, backoff/jitter, and idempotency.

Poison messages can trap a consumer in endless retries on a partition or stall progress depending on broker/consumer models. Classify errors, bound retries, route to DLQ, and establish repair/replay workflows.

## 34. Reconciliation Is Part of the Design

Event delivery does not replace reconciliation for critical domains.

Example reconciling Order and Payment:

~~~text
Order records
   │
   ├── paymentId / expected amount / state
   ▼
Reconciliation job
   ▲
   ├── Payment authoritative records
   │
   └── Provider settlement/status
~~~

Detect:

- Orders stuck `PENDING` past deadline when Payment is `AUTHORIZED`.
- `CAPTURED` payments lacking valid Order references.
- Amount/currency mismatches.
- Duplicate authorizations.
- Settled refunds not yet reflected on Orders.
- Dropped events/consumer DLQs.

### 34.1. Reconciliation must not write recklessly

Jobs detect mismatches and invoke owner APIs/commands or create review items. Every correction requires auditing, idempotency, and business rules.

### 34.2. Frequency matched to risk

Payment/ledgers may require frequent reconciliation; search indexes can rebuild on demand. Do not apply the same cadence to every dataset.

### 34.3. Reconciliation SLOs

Define the maximum allowed time to detect and resolve critical mismatches, plus acceptable mismatch counts/ages. This is part of business correctness.

## 35. Observability for Async Workflows

Track from producer through business completion:

- Event ID, correlation ID, causation ID.
- Aggregate ID/version.
- Producer commit/publish timestamps.
- Broker enqueue/consume times.
- Consumer start/end/ack.
- Retry attempts and error classes.
- Projection applied version.
- Workflow/saga state.
- Completion deadlines and final outcomes.

### 35.1. Trace context

Propagate W3C Trace Context or equivalent in message headers. Consumers start spans linked to producer traces; long workflows may use span links rather than keeping one giant trace open.

### 35.2. Avoid high-cardinality IDs in metrics

Never put `eventId`, `orderId`, or `customerId` into metric labels. Use controlled logs/traces for correlation; keep metric labels bounded (service, operation, topic, outcome, region).

### 35.3. Business-outcome dashboards

A green queue dashboard does not mean checkouts are finishing. Measure the percentage of orders moving `PENDING`→`CONFIRMED` within deadlines alongside Payment/Inventory consistency.

## 36. Testing to Prove Correctness

### 36.1. Unit/domain tests

- State transitions.
- Idempotency behavior.
- Version checks.
- Compensation rules.
- Invalid/duplicate command handling.
- Business invariants.

### 36.2. Integration tests

- DB transaction + outbox atomicity.
- Inbox deduplication and concurrent delivery.
- Broker redelivery.
- Schema compatibility.
- Retries/DLQs.
- Consumer restarts.
- Offset/checkpoint behavior.

### 36.3. Concurrency tests

- Two reservations racing for the last SKU.
- Two updates targeting the same aggregate version.
- Consumers processing duplicate deliveries concurrently.
- Producer retries during timeouts.
- Out-of-order events and version gaps.

### 36.4. Failure injection

Simulate:

1. DB commit succeeds, then publisher is killed.
2. Broker persists event, then response drops.
3. Consumer commits DB, then ack fails.
4. Provider returns 429/503/timeout.
5. Messages arrive out of order.
6. Consumer halts long enough to build queue backlog.
7. Producer schema changes ahead of consumers.
8. DLQ replay after fixes.
9. Database restores to an older checkpoint.
10. Duplicate webhooks from providers.

### 36.5. End-to-end verification

Verify business invariants and user-facing SLIs after every fault. A test asserting only `HTTP 202` or broker enqueue never proves workflow completion.

## 37. Questions When Designing an Async Flow

Before publishing an event or command, answer:

1. Is the message a command or a fact?
2. Who is the authoritative owner of state?
3. How are producer commits and publishing tied together?
4. What is the actual delivery guarantee?
5. Where can duplicates arise?
6. What is the consumer's idempotency key?
7. What ordering scope is required: global, partition, aggregate, or none?
8. Where are concurrent writes on the same aggregate guarded?
9. How are event versions and schema compatibility handled?
10. How are `timeout`/`unknown`/`pending` states modeled?
11. Who owns retries, backoff, DLQ, and replay?
12. What are freshness and completion deadlines?
13. What status do users see while waiting?
14. Is reconciliation in place for critical mismatches?
15. How do you rebuild projections and recover from disasters?
16. What PII/secrets travel in payloads, and what is retention?
17. Who gets alerted on consumer lag or stuck workflows?
18. Are there tests proving duplicate, out-of-order, and partial-failure behavior?

## 38. Common Anti-Patterns

**1. Publishing after commit without an outbox.**  
DB can commit while the event is never published.

**2. Publishing before commit.**  
Consumers may act on facts from a transaction that later rolls back.

**3. Assuming broker receipt means business completion.**  
Producer acknowledgement and consumer completion are separate milestones.

**4. Non-idempotent consumers.**  
Redeliveries create duplicate payments, reservations, or emails.

**5. Using timestamps for absolute ordering.**  
Clock skew, retries, and concurrent writes scramble order.

**6. Using one global partition/queue to assume global ordering.**  
Creates throughput and hot-key bottlenecks; ordering still requires explicit semantics.

**7. Infinite retries.**  
A failing dependency causes unbounded backlogs and load.

**8. Unowned DLQs.**  
Forgotten messages prevent data from ever converging.

**9. Turning every API into an event.**  
Callers needing immediate answers only receive an enqueue confirmation.

**10. Treating `202` as business success.**  
Request acceptance does not mean the workflow succeeded.

**11. Lacking an `UNKNOWN` state.**  
Timeouts get misclassified as failures, causing duplicate side effects.

**12. Using projections as sources of truth.**  
Stale copies drive critical transactions.

**13. Treating snapshot and delta events identically.**  
Snapshots can skip older versions; deltas require handling full sequence/gaps.

**14. Testing only the happy path.**  
Misses commit/ack crashes, duplicates, lag, and schema mismatches.

**15. Omitting reconciliation.**  
Rare mismatches persist indefinitely.

**16. Assuming async always improves reliability.**  
Brokers, consumers, and workflow state introduce new dependencies.

**17. Pushing consistency complexity to the frontend.**  
UIs should not guess business state from uncontracted replicas.

**18. Leaving retention/replay undefined.**  
Expired messages or unexpected replays leave missing or corrupted data.

## 39. Async Flow Implementation Checklist

### Semantics and ownership

- [ ] Distinguish commands from domain events.
- [ ] Assign an authoritative owner for every business state.
- [ ] Define `PENDING`/`UNKNOWN`/`COMPLETED`/`FAILED` states for long workflows.
- [ ] Establish freshness and completion deadline contracts.
- [ ] Keep snapshots/projections distinct from sources of truth.

### Producer

- [ ] State changes and outbox records commit atomically.
- [ ] Event ID, aggregate ID/version, correlation/causation are explicit.
- [ ] Payloads are minimal and schemas are versioned.
- [ ] Publish retries/confirms and retention follow policy.
- [ ] Facts are never published before business changes are durable.

### Broker

- [ ] Delivery guarantees and durability settings are understood.
- [ ] Partition/key strategies match ordering needs.
- [ ] Retention, capacity, quotas, and HA are designed.
- [ ] DLQ and replay have owners and runbooks.
- [ ] Backpressure and admission control have policies.

### Consumer

- [ ] Idempotency/deduplication enforced at appropriate boundaries.
- [ ] Inbox and state updates are atomic where required.
- [ ] Versions, ordering, and gaps are handled per contract.
- [ ] Retries are bounded with backoff/jitter and error classification.
- [ ] Poison messages are quarantined and alerted.
- [ ] External side effects use idempotency and reconciliation.

### Workflow and UX

- [ ] Long-running saga state is durable.
- [ ] Compensations and `UNKNOWN` handling are explicit.
- [ ] UI reflects actual state without claiming premature completion.
- [ ] Read-your-writes and freshness expectations are defined.
- [ ] Business SLIs measure end-to-end completion.

### Operations and verification

- [ ] Monitor outbox age, consumer lag, oldest message age, retries, and DLQ.
- [ ] Propagate trace context across messages.
- [ ] Reconciliation covers critical data.
- [ ] Tests cover duplicates, out-of-order delivery, concurrency, and crash windows.
- [ ] Replay, rebuild, and restore procedures exist.
- [ ] Security, PII, retention, and auditing are enforced.

## 40. Scenario Exercises

### Exercise A — Event published successfully, yet data has not changed

Order DB committed `PENDING`; broker acknowledged `OrderCreated`; Inventory has not reserved yet.

**Question:** is this immediately a consistency bug?

**Hint:** this may be a valid intermediate state. Check workflow deadlines, consumer lag, completion SLIs, and Order state. If deadlines are breached or the message landed in DLQ, investigate/reconcile.

### Exercise B — Consumer receives a message twice

Consumer sends an email, commits local state, and crashes before ack. The broker redelivers.

**Question:** how do you reduce duplicate emails?

**Hint:** stable notification operation key, inbox/dedup, and provider idempotency if supported. A local DB transaction cannot span atomically across an external email provider.

### Exercise C — Out-of-order Customer events

Projection receives version 12, then version 11.

**Question:** should version 11 be applied?

**Hint:** if payloads are full snapshots and the projection only needs latest state, discard the stale version. If events are deltas needing every transition, detect the gap and fetch/replay per contract.

### Exercise D — Two checkouts racing for the last item

Two `ReserveRequested` messages run concurrently on separate workers.

**Question:** does a queue prevent overselling?

**Hint:** no. The Inventory owner must enforce atomic reservations/concurrency control at the DB/domain boundary using idempotency keys.

### Exercise E — Payment timeout

Order calls Payment and times out; Payment already authorized, yet the response was lost.

**Question:** should Order retry with a new key?

**Hint:** no. Keep `UNKNOWN`/`PENDING`, reuse the same idempotency key, and query/reconcile with the Payment owner before initiating any new attempt.

### Exercise F — Queue lag grows while API stays healthy

Producer returns `202`, while consumers process at 50% of the publish rate.

**Question:** can the system be declared healthy because HTTP 5xx is low?

**Hint:** no. Measure oldest message age, workflow completion SLOs, and backlog; scale only if downstream capacity allows.

### Exercise G — DLQ contains new schema events

Producer adds `PARTIALLY_REFUNDED`; old consumers fail parsing.

**Question:** how should this be handled?

**Hint:** stop infinite retries, check contract compatibility, upgrade consumers or adapters, replay idempotently, and verify projections and business outcomes.

### Exercise H — Old event overwrites new data

Consumer applies an older snapshot after receiving a newer snapshot.

**Question:** what metadata is required?

**Hint:** aggregate version/sequence, event ID, and snapshot/delta semantics; consumers apply strictly by version policy.

### Exercise I — Async does not solve transactions

Order, Payment, and Inventory must all succeed or all fail together.

**Question:** can you simply emit three events?

**Hint:** you need a saga/state machine and compensation. If invariants truly require atomic transactions, revisit domain boundaries and data ownership before distributing.

### Exercise J — User sees stale state after updating

Customer API returns the new email, yet the profile page reads a stale projection.

**Question:** what are the options?

**Hint:** read-your-writes via owner reads or version tokens, or pending/optimistic UI updates; define a projection freshness SLO.

### Exercise K — Broker claims exactly-once

Payment consumer processes events inside a broker transaction yet calls an external payment provider.

**Question:** what can still be duplicated?

**Hint:** external side effects sit outside the broker transaction. You need idempotency keys/provider lookups and reconciliation.

### Exercise L — Database restore after an incident

Order DB is restored to an older snapshot while consumer offsets remain at newer positions.

**Question:** can consumption simply resume from current offsets?

**Hint:** not by default. Realign checkpoints/state, replay or rebuild projections, deduplicate, and reconcile so required events are not lost.

## 41. Runbook: Stuck Async Workflow

1. Identify the business operation ID, event ID, aggregate ID, and start time.
2. Check the user-facing status and workflow deadline.
3. Inspect what state the authoritative source committed.
4. Check outbox/publisher status.
5. Check broker enqueue, partition, retention, and offsets.
6. Check consumer lag, retries, DLQ, and error classes.
7. Inspect consumer DB transactions, inbox records, and projection versions.
8. Check downstream provider/DB capacity and rate limits.
9. Determine whether the message can be safely replayed and which idempotency key applies.
10. If side-effect status is unclear, query/reconcile the owner before retrying.
11. Execute repairs/replays per runbook and log audits.
12. Verify final business state, freshness SLOs, and user experience.

## 42. Runbook: Detecting Inconsistent Data

1. Identify the two diverging replicas and each one's semantics.
2. Identify the authoritative owner and version/watermark.
3. Inspect event history, outbox/inbox, broker offsets, and DLQs.
4. Classify the cause: duplicate, missing, stale, out-of-order, transformation bug, or concurrent update.
5. Identify other consumers that may be affected.
6. Apply corrections/replays via owner-controlled commands.
7. Never patch projections directly before understanding root causes and replay impacts.
8. Run reconciliation against business invariants.
9. Verify downstream projections and external side effects.
10. Update alerts, runbooks, and tests to prevent recurrence.

## 43. Questions for Architecture Reviews

1. What specific coupling is asynchrony solving?
2. At what milestone is the business operation considered complete?
3. Who owns authoritative state?
4. Are producer commits and publishing atomic?
5. Can consumers receive duplicates?
6. What ordering scope is needed?
7. Are there concurrent writes to the same aggregate?
8. Can timeouts create `UNKNOWN` results?
9. Are retries bounded with deadlines?
10. Who monitors the DLQ and authorizes replays?
11. What is the projection freshness SLO?
12. Is there a read-your-writes requirement?
13. Are external side effects idempotent?
14. Is reconciliation in place when events drop or consumers fail?
15. How do broker/consumer outages affect user journeys?
16. Are crash windows between commit, publish, consume, and ack tested?
17. Is there a replay/rebuild plan after restores?
18. Do payloads carry PII/secrets, and is retention appropriate?

## 44. Summary

Moving to asynchronous processing lets producers and consumers operate independently in time, absorb bursts, fan out, and handle long-running work. Yet message queues are only one piece of a distributed system. **Consistency must be engineered across business states, transaction boundaries, event semantics, concurrency controls, and recovery processes.**

A reliable design requires:

1. **Clear ownership:** which domain decides authoritative values and who may write.
2. **Reliable publishing:** outbox or mechanisms binding commits to events.
3. **Safe consumers:** idempotency, inbox/deduplication, and version/order handling.
4. **Stateful workflows:** sagas, pending/unknown states, deadlines, and compensation.
5. **Contracted replicas:** freshness, read-your-writes, rebuilds, and retention.
6. **Discrepancy detection:** metrics, tracing, DLQs, reconciliation, and runbooks.
7. **Failure verification:** testing duplicates, out-of-order events, concurrent writes, timeouts, and crash windows.

Use synchronous calls when callers need immediate results to decide next steps, asynchronous flows when work can finish later to decouple timing, or combine both step by step. **Never delegate correctness to the transport layer**: brokers move messages; domain owners and consumers must enforce the rules that keep final business state accurate.

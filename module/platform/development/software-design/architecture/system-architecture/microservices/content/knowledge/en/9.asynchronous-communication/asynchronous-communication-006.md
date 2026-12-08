# Acknowledgments, Redelivery, and Read Position Management

## 1. Objectives of Acknowledgments and Read Positions in Asynchronous Communication

In Microservices architecture, services can exchange messages via a message broker or event log instead of synchronous HTTP calls. For example, Order Service emits **OrderPlaced**, Inventory Service reserves stock, Payment Service receives **PaymentRequested**, and other systems build read projections or send notifications. This decouples producer and consumer uptime, yet introduces a critical question:

**When a consumer receives a message, how do we know it was processed safely and where reading should resume after a failure?**

Three concepts must be distinguished:

- **Acknowledgment (ACK):** a signal that the consumer has fulfilled its defined obligation for a message delivery, letting the broker or coordinator know the message can be considered handled at a stage.
- **Redelivery/Retry:** a message not yet acknowledged, whose completion cannot be confirmed, or needing reprocessing is sent to a consumer again.
- **Read position (offset, cursor, checkpoint):** state indicating how far a consumer has processed in a log/stream or where it will resume after a restart.

These mechanisms manifest differently depending on the broker. RabbitMQ uses channel-scoped ACK/NACK per delivery; queues with visibility timeouts often require deleting messages after processing; Kafka primarily stores **committed offsets** per consumer group rather than offering traditional per-message queue ACKs.

The common ground is not the API syntax, but the operational commitment:

> **Never mark work as completed before the required business effects are durably persisted; when the outcome is uncertain, ensure a way to retry or reconcile without duplicating side effects.**

In distributed systems, producers, brokers, and consumers can fail independently. An ACK or offset commit only proves a milestone within a specific protocol; **it does not prove the entire cross-service business workflow succeeded**.

### 1.1. Running Example Context

Suppose Order Service records an order and emits an event:

~~~json
{
  "eventId": "evt-order-1001-placed",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-11T10:00:00Z",
  "orderId": "ORD-1001",
  "customerId": "CUS-001",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
~~~

Inventory Consumer receives the event to create a matching stock reservation. The message may be delivered once, multiple times, or late depending on configuration and failure modes. If the consumer creates the reservation successfully yet crashes before acknowledging to the broker, the broker may deliver **OrderPlaced** again. The correct behavior is detecting that the reservation for the same intent already exists and returning/retrieving the existing business result—not reserving two more units a second time.

Therefore, ACKs, retries, and offsets must be designed together with **idempotency, data transactions, ordering, and recovery mechanisms**.

## 2. Lifecycle of a Message from Emission to Completion

A typical asynchronous flow:

~~~text
Producer
   |
   | publish event / command
   v
Message broker / durable log
   |
   | deliver / poll
   v
Consumer
   |
   +--> validate schema, identity, business conditions
   |
   +--> process: write data or emit follow-up commands/events
   |
   +--> durably persist outcome
   |
   +--> ACK / delete message / commit offset
   |
   v
Work recorded as completed on the consumer side
~~~

Failures can arise at **every segment**, with different recovery behaviors.

| Failure Point | What May Have Happened | What the Consumer Must Anticipate |
| --- | --- | --- |
| Before producer sends | Unclear whether broker has message | Producer needs retry/outbox strategy |
| Broker receives, producer ACK lost | Message may be stored even though producer timed out | Producer republish may create duplicate messages |
| Broker delivers, consumer crashes before processing | No side effect yet | Message can be redelivered |
| Consumer persists data, before ACK | Side effect may already be complete | Redelivery must not repeat business effects |
| ACK sent, consumer misses result | Unclear whether broker recorded ACK | Must tolerate message still being redelivered |
| Offset committed before data persisted | Broker thinks it is done while business logic never ran | Risk of lost processing; must be avoided |
| Consumer processes too slowly | Lease expires or rebalance triggers | Overlapping processing can occur unless controlled |

Processing can succeed at the consumer while failing at the ACK step. Hence **ACKs must never serve as the sole unique guard for business effects**.

### 2.1. Three Common Types of Confirmations

Multiple checkpoints can exist across the same pipeline:

1. **Producer acknowledgment:** broker confirms receipt/persistence of the message per configured durability level.
2. **Consumer acknowledgment:** consumer reports completing receipt/processing according to broker protocol.
3. **Business acknowledgment/result:** the business operation actually reached an outcome, e.g., inventory reserved, payment completed, or shipment accepted.

These are three distinct concepts. Broker ACK to the producer does not mean consumers processed it. Consumer ACK does not prove a payment processor actually transferred funds if the consumer merely forwarded a request externally.

## 3. Semantics of Message Delivery

Systems commonly describe delivery via three models: at-most-once, at-least-once, and exactly-once. They are **commitments about a defined delivery/write/processing scope**, always read alongside broker, client library, and side-effect limits.

### 3.1. At-Most-Once

Each message is delivered **at most once** within the guarantee scope. If the consumer loses connection or fails after receipt, the message can lose its chance to be processed.

~~~text
Broker delivers message
      |
      v
Mark consumed / advance offset
      |
      v
Business processing
      |
      +--- crash ---> message is not redelivered
~~~

At-most-once is typically suitable only if losing some messages is acceptable or another data source can rebuild state, such as non-critical telemetry. Do not default to it for payment charges, inventory reservations, or critical order updates.

### 3.2. At-Least-Once

The broker/consumer strives to ensure messages are processed **at least once**, provided durability, retention, and recovery assumptions hold. In exchange, **messages may be processed multiple times**.

~~~text
Receive -> process -> durable persist -> ACK/commit
                         |
                         +--- crash before ACK
                                |
                                v
                           Receive message again
~~~

This configuration is very common because it supports recovery from failures. Consumers must ensure business effects are idempotent or deduplicated.

### 3.3. Exactly-Once and Practical Limits

"Exactly-once" must not be taken to mean **every side effect in the world occurs once**, regardless of failures. A platform can provide exactly-once processing for reading/transforming/writing **within a specific transaction or log boundary**.

For example, Kafka supports transactional producers and processing tying offsets to records written to other Kafka topics when properly configured. That **does not automatically make an atomic transaction with an external database, HTTP call, or payment gateway**. If a consumer calls a Payment Provider successfully then crashes before committing its offset, replay can call the provider again; business logic still needs idempotency keys, status lookups, and reconciliation.

Pragmatic phrasing:

- **Delivery semantics:** how can messages be redelivered?
- **Processing semantics:** does the consumer recognize whether it already handled the same event?
- **Business effect semantics:** can outcomes on target systems repeat?
- **End-to-end guarantee:** which scope shares one transaction or recovery mechanism?

Designs must state these scopes explicitly rather than stamping "exactly once."

## 4. ACK and NACK: Meaning and Timing

**ACK** signals completion of a delivery per broker rules. **NACK** or reject usually signals the consumer could not accept that delivery; the broker may return the message to the queue, dead-letter it, or apply another policy.

### 4.1. Automatic ACK vs. Manual ACK

With **auto ACK**, the broker/client may mark a message received without waiting for business logic to finish. This reduces boilerplate yet risks losing messages if the consumer dies mid-processing.

With **manual ACK**, the consumer explicitly confirms after finishing steps requiring durability:

~~~text
1. Receive message
2. Validate schema and validity
3. Start business transaction
4. Write result and processed marker to DB
5. Commit transaction
6. ACK to broker
~~~

Ordering **DB commit before ACK** avoids having the broker discard a message before DB writes land. Yet the window "DB committed, ACK not yet received by broker" remains; upon redelivery, the consumer must recognize the event was already applied.

### 4.2. ACK Does Not Replace Idempotency

Suppose a consumer runs:

~~~sql
UPDATE inventory
SET available = available - 2
WHERE sku = 'SKU-01';
~~~

If the same message arrives twice and the consumer executes this statement twice, stock is deducted twice. Simply ACKing after commit **does not solve this scenario**.

A safer design uses a **business reservation ID** with a unique constraint and transaction:

~~~text
Transaction:
  - Check whether reservationId / eventId was already processed
  - If processed: return existing result, do not deduct stock again
  - If new: verify availability, update stock,
           write reservation and processed-event marker
Commit
ACK message
~~~

Database unique constraints or conditional writes must protect against two consumers processing duplicates **concurrently**. Checking "does it exist?" in a separate query before writing without a transaction/constraint still suffers from race conditions.

### 4.3. NACK, Reject, and Requeue

A consumer may decline a message when:

- A transient dependency is unavailable: network errors, DB timeouts, overloaded downstream services.
- The message has a malformed structure or unsupported version.
- Business data violates rules unfixable by retries.
- Processing outcome cannot be determined because a response was lost.

Do not **NACK and requeue immediately forever** for every error. A poison message can loop continuously, burning CPU, occupying prefetch slots, and stalling the whole queue.

Policies typically combine error classification, bounded retries with backoff, delayed retry queues/timers, dead-lettering when appropriate, recording failure reasons, and replay procedures. Choosing between NACK, ACKing after persisting failure, or routing to DLQ depends on broker semantics and system design.

### 4.4. Single-Message ACK vs. Cumulative/Batch ACK

Some brokers support ACKing individual messages; some mechanisms allow batch or highest-position commits. When batching, you must know **which messages actually completed**.

If messages 10 and 12 succeeded yet message 11 failed, do not commit a checkpoint covering 11 without a matching error-handling strategy. ACKing "up to the highest position" can implicitly mark earlier messages completed, depending on the broker.

Note that **ACK semantics differ across RabbitMQ, Kafka, SQS, and other streaming systems**.

## 5. Read Position: Offset, Cursor, and Checkpoint

In an ordered message log such as a Kafka partition, each record carries an **offset** so consumers track how far they have read. An offset is not a business identifier, timestamp, or `eventId`.

### 5.1. Concepts to Distinguish

- **Current position:** where the consumer will next read/poll in the active session.
- **Last processed offset:** the latest record completed per application definition.
- **Committed offset/checkpoint:** durably persisted position allowing a consumer group to recover after restart/rebalance.
- **High watermark / log end:** broker marker showing available log data per its mechanics.
- **Consumer lag:** distance between readable data and read/committed position, depending on tooling definitions.

In Kafka, the **committed offset** is normally the **offset of the next record to be read** upon recovery, not the offset of the record just processed. After safely processing records at offsets **40, 41, and 42**, a consumer commits **43** for that partition.

~~~text
Partition 0:
... [40] [41] [42] [43] [44] [45] ...
             ^   ^    ^
             processed up to 42

Checkpoint after 42 completes: offset = 43
Resumes from 43
~~~

Mistakenly committing 42 can re-read 42; mistakenly committing 44 can skip 43 if unprocessed. Under at-least-once, re-reading an already-processed record is usually safer than skipping an unprocessed one, **provided idempotency holds**.

### 5.2. Offset Is Not an Event ID

An event with **`eventId = evt-001`** might appear at offset 42 in a partition. If data is replayed, moved across topics, republished, or sent to a DLQ, its offset can change while the business `eventId` retains the same meaning.

Use:

- **Offset/cursor** to track position in a log/stream.
- **Event ID** to identify a processed business event or intent.
- **Aggregate ID/key** to group related events of one entity and preserve per-partition order.
- **Correlation/causation ID** to trace workflows across services.

Do not use offsets as system-wide idempotency keys, since offsets only have meaning within their specific log/partition.

### 5.3. Who Owns Checkpoints?

With consumer groups, checkpoints typically belong to **group + topic + partition** or an equivalent scope. Two different consumer groups can read the same log at independent paces. Inside one group, each partition has one coordinated owner at a time, though ownership shifts on rebalance.

Example:

~~~text
Topic order-events
  Partition 0 -> Group inventory-projector: next=140
  Partition 1 -> Group inventory-projector: next=99

  Partition 0 -> Group analytics: next=500
  Partition 1 -> Group analytics: next=480
~~~

Even on the same topic, Inventory and Analytics sit at different positions per their own needs. Never share a group ID when two capabilities **both need every event**; sharing a group splits partitions across them so neither sees the full stream.

### 5.4. Read Position Does Not Imply Outcomes Are Saved

A consumer can pre-poll many messages, process some without committing results, and crash. The current position is merely how far the client iterator advanced; it proves nothing about finished side effects. Checkpoints must align with successful processing.

## 6. Kafka: Poll, Offset Commit, and Rebalance

Kafka uses logs structured by topic/partition. Consumer groups coordinate partition division, and each group keeps committed offsets. Kafka does not require per-record ACKs like RabbitMQ-style queues.

### 6.1. Auto Commit

When auto-commit is enabled, the client periodically commits polled positions per client rules. If processing takes long, runs asynchronously, or offloads to separate threads, auto-commit can advance checkpoints **before it is business-safe** if uncontrolled.

Example:

~~~text
poll() receives offsets 100..109
       |
       +--> dispatched to worker pool
       |
       +--> consumer commits offset 110
       |
       +--> worker processing 105
                 |
                 +--> crash
~~~

Restarting from 110 skips record 105 past the checkpoint even though business work never completed. Thus, for side effects requiring durability, explicitly manage commits once results are confirmed.

### 6.2. Manual Commit

Pseudocode for a sequentially processed partition:

~~~text
loop:
    records = poll()

    for each record in order:
        process_idempotently_in_db_transaction(record)

    after all records are durable:
        commit(next_offset_after_last_success)
~~~

If a batch spans multiple partitions, commit **the safe offset per partition**. Never use partition A's highest offset to commit partition B.

Distinguish client APIs:

- **`commitSync`:** blocks waiting for commit response, often easier to reason about at critical checkpoints; still requires error/timeout handling and expecting replays.
- **`commitAsync`:** non-blocking, but requires handling callbacks and completion ordering; a late retry of an older async commit can regress checkpoints unless carefully designed.
- **Commit on close/rebalance:** commit only completed records in revoked partitions; never commit for tasks still running.

### 6.3. Record-by-Record vs. Batch Processing

Two common strategies:

**Per record:** process, commit DB, then update checkpoint safely. Easy to reason about, though committing Kafka offsets on every record adds overhead. You can coalesce commits over small batches while preserving safe bounds.

**Per batch:** process a group of records and commit only after all required batch items finish. Increases throughput, yet a crash replays the whole batch, requiring idempotency.

If offset 100 succeeded, 101 failed, and 102 succeeded concurrently, the **safe contiguous checkpoint** is **101** (the offset after 100). Never commit 103, as that skips 101. Options:

- retain 102 as processed in the dedup table, wait for 101 to retry, then advance checkpoint;
- pause partition processing at 101;
- durably route 101 to a DLQ per policy before counting 101 as handled for pipeline progress.

Be explicit: **does "completed" mean business logic applied, or safely handed off to an owned error flow?**

### 6.4. Rebalances and Partition Assignment

Rebalances occur when consumers join/leave a group, membership shifts, or coordination events happen. Partitions in mid-processing can move to another consumer.

Example:

~~~text
Consumer A processes partition 2, offset 501
    |
    | rebalance
    v
Consumer A loses ownership of partition 2
Consumer B receives partition 2, starts from committed offset
~~~

If A leaves background tasks writing to the DB after B starts processing the same records, duplicate work or inverted business ordering can happen. Ensure:

1. Stop accepting new work for revoked partitions.
2. Gracefully drain or cancel unfinished tasks.
3. Commit only truly durable progress while still holding valid ownership.
4. Block duplicate side effects via idempotency, versions, or fencing where needed.
5. Manage poll/heartbeat intervals and timeouts to avoid rebalances caused by slow processing.

For heavy work, `pause`/`resume` helps stop memory backlogs from growing, or offload to workers while keeping ownership and checkpoints consistent.

### 6.5. When Offsets Are No Longer Valid

If a consumer stays down too long, needed records may be deleted by retention, or the topic recreated. Settings like **`auto.offset.reset=earliest/latest`** are technical fallbacks when no valid checkpoint exists; they **cannot restore expired data**.

- **Earliest:** start from the oldest record still remaining in the log.
- **Latest:** start from new records; can skip critical missed history if misused.
- **Fail/none:** refuse to start so humans decide recovery when no valid offset exists.

For critical business pipelines, lost offsets or expired retention may require **snapshots, event archives, projection re-bootstrapping, or reconciliation workflows**. Never casually set `latest` just to make an app "look green" while older transactions go unprocessed.

## 7. RabbitMQ: Delivery-Scoped Acknowledgments

In RabbitMQ's queue model, consumers receive deliveries and use channel-scoped delivery tags to ACK, NACK, or reject. Unacked messages can be redelivered when a channel/connection closes according to broker semantics.

### 7.1. Manual ACK

Typical flow:

~~~text
RabbitMQ queue
   |
   +-- deliver message tag=18 --> Consumer
                                    |
                                    +-- validate/process
                                    +-- commit DB
                                    +-- basicAck(tag=18)
~~~

**Delivery tag** is not `eventId`, is not stable across redeliveries, and is scoped to a channel. Consumers must never use delivery tags as business dedup keys.

ACK can confirm a single delivery or **multiple** deliveries as supported by the broker. When using `multiple`, verify every delivery up to that mark finished safely.

### 7.2. NACK with Requeue

Policy illustration:

~~~text
If processing succeeds:
    commit DB
    ACK

If transient infrastructure failure:
    NACK / route to delayed retry queue
    record retry metric

If message cannot be processed:
    reject / NACK without requeue per policy
    broker dead-letters or quarantines
~~~

**Immediate infinite requeue** creates hot loops, especially when multiple consumers keep hitting the same broken message. Use retry queues, dead-letter exchanges, or supported delay mechanisms; verify features, parameters, and behavior against your exact broker version/config.

### 7.3. Prefetch and Unacknowledged Messages

Prefetch caps how many unacknowledged deliveries a broker sends to a consumer within the configured scope. Overly high prefetch lets one slow consumer hoard too many unfinished messages, increasing memory usage, starving other consumers, and causing huge replays on crash.

Overly small prefetch can reduce throughput when per-message latency is high. Tune based on processing time, concurrency, load, and ordering needs rather than treating one magic number as optimal for every queue.

### 7.4. Publisher Confirms Are Not Consumer ACKs

RabbitMQ provides **publisher confirms** so publishers receive broker signals regarding publish acceptance under configured modes. This is a **broker ingress mechanism**, saying nothing about consumer processing or result persistence. For durability, also configure queue/message durability, publish-failure handling, and timely consumer ACKs.

## 8. Queues with Visibility Timeouts: Receive, Hide, Delete

Some queue systems like Amazon SQS express mechanics differently from ACK/NACK:

1. Consumer **receives** a message.
2. Broker temporarily **hides** the message from other consumers for the visibility timeout.
3. Consumer processes and **deletes** the message via its receipt handle upon completion.
4. If not deleted before visibility expires, the message reappears for another delivery.

~~~text
Receive -> Invisible (lease)
              |
              +-- processed, Delete -> complete
              |
              +-- timeout / consumer crash
                        |
                        v
                    Visible again -> redelivery
~~~

### 8.1. Visibility Timeout Must Match the Workload

If a task routinely takes 2 minutes while the visibility timeout is 30 seconds, the message reappears while the first consumer is still working, causing concurrent duplicate execution. You can **extend visibility/lease** via system APIs, yet idempotency remains necessary since network errors and expirations cannot be eliminated entirely.

Conversely, an overly long timeout delays redelivery of unfinished messages after a consumer crashes. Balance completion time, retry capability, and recovery targets.

### 8.2. Receipt Handles vs. Message IDs

A receipt handle identifies a single receive attempt; it is not a stable business identifier. Across redeliveries, handles change. Prevent duplicates using `eventId` or durable business keys.

### 8.3. Queues Differ from Stream Logs

Queues may remove messages after ACK/delete; stream logs typically keep records per retention while consumers advance checkpoints. Thus "historical replay" is straightforward on a retained log, whereas deleted queue messages require another historical store.

Never design an entire recovery workflow around one broker model's features and apply it unchanged to another.

## 9. Retries: Classify Errors Before Resending

Not every failure should be retried. Retries only help when the cause is likely to clear or when fixes/remediation occur beforehand.

### 9.1. Error and Handling Matrix

| Error Type | Example | Typically Appropriate Handling |
| --- | --- | --- |
| Transient infrastructure | DB connection timeout, service unavailable | Bounded retries, backoff, jitter |
| Overload | Rate limits, broker/DB throttling | Signal-driven backoff, concurrency limits |
| Unknown outcome timeout | Payment command sent, no response received | Look up result, retry with idempotency key |
| Unsupported schema | Unknown event version, unparseable payload | Quarantine, DLQ, and investigate |
| Invalid business data | Non-existent order, forbidden transition | Business rejection; no blind retries |
| Missing dependency data | Out-of-order delivery, projection lag | Delayed retry, wait state, or ordering coordination |
| Deterministic code bug | NullPointerException on valid payload | Alert, fix code, DLQ then replay after fix |
| Security error | Unauthorized, invalid signature | Reject and investigate; no unbounded retries |

Consumers must distinguish **bad messages** from **unhealthy dependencies**. If every message fails because the database is down, dumping everything into a DLQ may be counterproductive; pausing consumption or throttling concurrency avoids compounding overload.

### 9.2. Backoff and Jitter

Illustrative progressive retry delays:

~~~text
Attempt 1: immediately after classified failure
Attempt 2: after ~1 second
Attempt 3: after ~2 seconds
Attempt 4: after ~4 seconds
Attempt 5: after ~8 seconds
After limit: DLQ or designated handling flow
~~~

Intervals are illustrative. Add **jitter** to prevent thousands of consumers retrying simultaneously when infrastructure recovers. Total retries must obey **time and attempt budgets** aligned with business deadlines.

If every layer retries independently, one event can multiply downstream requests exponentially. Assign clear retry ownership: where broker/consumer retries happen, where downstream retries happen, and what the overall deadline is.

### 9.3. In-Place Retries, Retry Queues, and Delayed Processing

**In-place retry:** consumer waits briefly and retries within the same delivery. Simple, yet holds the partition/worker idle during waits and lowers throughput.

**Delayed retry queue:** publishes a failed work record/message to a retry lane and acknowledges the original after **durable handoff**. Ensure zero message loss between the two steps and account for ordering implications.

**Delayed processing/scheduler:** persists the job and next retry timestamp in storage, suited for long workflows or extended waits. Needs a source of truth and confirmation that scheduled runs executed.

**Dead-letter queue (DLQ):** isolates messages failing retry policies or schema checks; DLQs require owners, retention, monitoring, and runbooks. A DLQ is not a self-healing fix.

Do not force the same policy on every event. Financial flows require accuracy and reconcilability; notifications may accept different retry windows and latency bounds.

## 10. Dead-Letter Queues and "Poison Messages"

A **poison message** causes consumers to fail deterministically and repeatedly, or cannot be handled under current code/schemas/conditions.

Examples:

- Event lacks a mandatory field in its payload.
- A newer event version was published before consumers could read it.
- Edge-case data triggers a mapping crash.
- Referenced business entity does not exist and policy offers no recovery.
- Record is corrupted or un-deserializable.

### 10.1. Minimum Data to Retain

A DLQ entry typically needs or links to:

- Original payload and content type/schema version where permitted.
- **Event ID**, aggregate ID, producer, and timestamps.
- Source topic/queue, partition, offset, or relevant delivery metadata.
- **Failure category** and stable error code.
- Attempt counts and retry timestamps.
- Trace/correlation IDs for investigation.
- Quarantine timestamp and accountable owner.

Never store raw secrets, credentials, or restricted sensitive data improperly; apply access controls, encryption, and retention limits.

### 10.2. When Can the Original Message Be Marked Done?

If policy states "moving to DLQ completes the primary consumer's duty," the minimum precondition is that **the failed message was durably written to the DLQ or confirmed in a tracking store**. Async-publishing to DLQ and ACKing the original before confirmation risks losing messages if the DLQ publish fails.

In Kafka, transactional producer/offset commits can coordinate moving a record across topics within supported boundaries. With other brokers or external DBs, use an appropriate outbox/inbox/handoff strategy.

### 10.3. Replaying from a DLQ

Replays must be deliberately governed:

1. Analyze root cause and fix code, config, or input data.
2. Verify the event remains valid given current business state.
3. Select the exact subset to replay rather than dumping everything at once.
4. Keep business identities stable so unintended new intents are not created.
5. Throttle replay rate to protect downstream from traffic spikes.
6. Monitor outcomes, triage remaining errors, and reconcile prior side effects.
7. Audit who executed the replay, why, and from where.

You cannot always re-run an old event as if time stood still. For example, an expired reservation request should follow current rules and potential compensation rather than blindly reserving stock anew.

## 11. Idempotency and the Inbox Pattern

At-least-once requires consumers to guard against applying the same intent multiple times. The **Inbox pattern** records processed message markers inside the same business transaction.

### 11.1. Illustrative Table Schema

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The key may also need tenant or business scope to ensure uniqueness in multi-tenant contexts. `consumer_name` represents a stable logical subscriber name, never a transient hostname/instance ID.

### 11.2. Safe Processing Sequence

~~~text
Begin transaction
  Insert processed-message key (unique)
      |
      +-- Duplicate key:
      |       confirm prior processing finished
      |       apply no further side effects
      |
      +-- Insert succeeded:
              validate business rules
              apply conditional updates
              save reservation / result
Commit transaction

ACK / commit offset
~~~

Beware failed business validations: do not commit a "successfully processed" marker if the contracted side effect did not complete. If a workflow records **valid rejection** as a terminal outcome, persist that rejection durably before confirming the message; status tables and semantics must be unambiguous.

### 11.3. Record Marker Within the Same Transaction

If you insert and commit the marker separately, then crash before writing business state, redelivery sees the marker and **skips an unapplied message**. Keep the marker and DB side effects in the same transaction, or use equivalent durable workflow state.

If the side effect is an HTTP call to another system, a local DB transaction cannot make that HTTP call atomic. Combine:

- An idempotency key honored by the target service.
- A job/state table tracking **`PENDING → CONFIRMED/FAILED`**.
- Outbox for follow-up commands/events.
- Status lookups at the target after timeouts before retrying.
- Periodic reconciliation for unresolved states.

### 11.4. Choose Idempotency Keys by Business Semantics

`eventId` works when the broker redelivers the same event. However, if a producer can emit **two different event IDs representing the same business command**, `eventId` deduplication alone fails.

Example two reservation requests:

~~~text
eventId = evt-a, orderId = ORD-1001, reservationRequestId = RQ-001
eventId = evt-b, orderId = ORD-1001, reservationRequestId = RQ-001
~~~

Two distinct event IDs sharing `reservationRequestId` represent **one reservation intent**. Consumers must enforce **business invariants** using business keys or unique constraints so stock is never deducted twice.

## 12. Outbox Pattern and Its Connection to ACK

Outbox solves a producer-side problem: if a DB update commits yet publishing the event fails, other services miss the notification. It also ties directly to consumers whose processing emits new events.

### 12.1. Diagram

~~~text
Consumer receives OrderPlaced
       |
       v
Database transaction:
  - write reservation
  - write processed_message marker
  - write outbox event InventoryReserved
       |
       v
Commit transaction
       |
       +--> ACK / commit source message
       |
       +--> Outbox publisher sends InventoryReserved
                         |
                         +--> broker ACKs producer
                         +--> mark outbox published
~~~

If the publisher crashes before marking the outbox row sent, the event may be published again. Therefore, consumers of **InventoryReserved** also need idempotency.

Outbox does not turn the whole world into an exactly-once transaction; it guarantees **publish intent is never lost once the data transaction commits**, while accepting potential duplicate publishes.

### 12.2. What Belongs in One Transaction?

Within a single DB, **inbox marker + business state + outbox** can share one transaction so a consumer safely transitions a message into new state and follow-up events. ACK the input only after commit.

Across multiple databases or external systems, redefine transaction boundaries and compensation flows rather than expecting one local transaction to govern everything.

## 13. Managing Message Order Across Retries and Replays

Delivery order and processing order are distinct. Brokers preserve order within defined scopes, yet concurrency, retry queues, and redeliveries can alter **business application order**.

### 13.1. Ordering by Kafka Partition

Kafka preserves record order **within a partition**. If events for one Order must run in order, producers can set the partition key to **`orderId`** so the same order lands in one partition. That provides no global order across different Orders or topics.

Example:

~~~text
Partition 0:
  101 OrderPlaced(ORD-1001)
  102 OrderConfirmed(ORD-1001)
  103 OrderCancelled(ORD-1001)
~~~

If offset 102 finishes on another worker before 101 completes, business state can corrupt even though the log is ordered. Choose:

- sequential processing per partition;
- per-aggregate-key serialization;
- or sequence/version guards checking valid state transitions.

### 13.2. Out-of-Band Retries Can Break Ordering

Suppose offset 101 fails and moves to a retry topic, while the consumer continues and processes 102. When 101 returns, application order becomes 102 before 101.

Handling depends on domain rules:

1. If events are independent, tolerate out-of-order arrivals via conditional handlers.
2. If order is mandatory, pause the partition/key, wait for retry, or use a sequence gate.
3. With a state machine, check expected versions and wait/reconcile on missing predecessors.
4. When moving to DLQ, clarify whether the consumer may advance while an important earlier event remains unapplied.

No single rule fits every case; some workflows favor availability over strict order, while money and inventory rules demand tighter sequencing.

### 13.3. Consumers Must Not Infer Global Time from Offsets Across Partitions

Offset 500 in partition A and offset 400 in partition B do not establish global chronological order. Timestamps also do not guarantee causal order due to publish delays and clock skew. If causal ordering is needed, rely on message IDs, aggregate sequences, or domain mechanisms.

## 14. Consumer Crashes: Three Critical Windows

Consider Inventory Consumer writing a reservation to DB and then committing a Kafka offset.

### 14.1. Crash Before DB Commit

~~~text
poll(offset=50)
   |
   v
begin transaction
   |
   X crash
~~~

No durable DB changes happened. Upon restarting from the prior committed offset, offset 50 is re-read and retried. This is usually the desired recovery path.

### 14.2. Crash After DB Commit, Before Offset Commit

~~~text
poll(offset=50)
   |
   v
DB commit succeeds
   |
   X crash before commit(offset=51)
~~~

Kafka may still hand offset 50 to a new consumer. **Inbox/unique business keys** must recognize it was already processed so the consumer can safely commit offset 51. Treat redelivery as normal under an at-least-once design.

### 14.3. Crash After Offset Commit, Before DB Commit

~~~text
poll(offset=50)
   |
   v
commit(offset=51)
   |
   X crash before DB commit
~~~

Restarting from 51 skips offset 50, risking lost business work. Avoid this ordering whenever offset commits signify completion.

### 14.4. You Cannot Eliminate Every Window Simply by Reordering Two Calls

As long as DB commit and offset commit are two independent operations, a gap exists between them. **Commit DB first, then commit offset + idempotency** is preferred because duplicate-producing failure windows are deduplicable, whereas loss-producing windows are far harder to recover from.

For stricter cases, examine platform-supported transactions, outbox/inbox, or authoritative sources and replay mechanisms.

## 15. Parallel Processing and Contiguous Checkpoints

When a consumer processes multiple events concurrently, completion order can differ from offset order.

Example:

| Offset | Status |
| --- | --- |
| 200 | DONE |
| 201 | DONE |
| 202 | PROCESSING |
| 203 | DONE |
| 204 | DONE |

The **safe checkpoint** here is **202** (the next incomplete offset), not 205. Committing 205 risks losing replay capability for record 202 after a crash.

One tracking approach:

~~~text
completedOffsets = set of offsets with durable side effects
nextCommit = lowest offset not yet contiguously completed

while nextCommit in completedOffsets:
    nextCommit = nextCommit + 1

commit nextCommit
~~~

This illustrates the concept; real systems need per-partition tracking, bounded pending sets, rebalance handling, and race protection between finishing tasks and partition revocation.

### 15.1. Across Multiple Partitions

Do not merge offsets into one shared counter. Checkpoints look like:

~~~text
topic=order-events
partition=0  nextCommit=205
partition=1  nextCommit=88
partition=2  nextCommit=1012
~~~

When one partition fails, other partitions can keep advancing if independent and properly coordinated. If aggregate keys or invariants span multiple partitions, enforce ordering at the business layer rather than expecting the broker to maintain global order.

### 15.2. Bounded In-Flight Work

Consumers must cap polled-but-unfinished messages. Otherwise, when downstream slows down, thousands of messages accumulate in memory, stall commits, spike latency, and prolong partition revocations.

Controls:

- Cap in-flight items per partition/aggregate key.
- Pause/resume consumer when internal queues hit thresholds.
- Bounded worker pools.
- Backpressure toward producers where architecture allows.
- Timeouts and circuit breakers for dependencies.
- Track age of unfinished messages against business deadlines.

## 16. Replay: Deliberate Re-Reading of Data

**Replay** means having consumers re-read previously seen messages, usually to rebuild projections, fix logic bugs, or recover corrupted data. Replay differs from automatic redelivery caused by missing ACKs.

### 16.1. When Is Replay Needed?

- Rebuilding read models from an event log.
- Fixing a bug that corrupted projection calculations.
- Recovering after extended consumer downtime.
- Backfilling historical data for a new consumer group.
- Resyncing after migrations or rebuilding search indexes.
- Reprocessing messages quarantined in a DLQ.

Replay requires retained/archived history, schema compatibility or upcasting, and safeguards against unwanted side effects.

### 16.2. Replay Does Not Mean Repeating Business Actions

For Analytics Projections, replay can usually rebuild tables in staging or a new DB and cut over. For Payment Consumers, replaying old events **must not automatically charge customers again**.

Separate handler roles:

- **Projection/rebuild handler:** reconstructs derived state from events.
- **Business command handler:** triggers real side effects; requires idempotency and authorization.
- **Notification handler:** must track prior sends so historical emails/SMS are not accidentally re-sent.

When replaying an existing stream, explicitly define mode, scope, and which side effects are suppressed or guarded.

### 16.3. Restoring Offsets

Suppose a consumer group is at offset 1000 and must rebuild projections from 200. Never reset offsets arbitrarily while multiple live instances run. Use a **dedicated consumer group** to rebuild into a fresh store, or stop the group and perform controlled resets per platform tooling/version.

Record:

- Reason and scope of replay.
- Topic, partitions, start/end offsets or business event milestones.
- Consumer group used.
- Snapshot/schema versions.
- Reconciliation results.
- Operator and rollback plan.

If needed records have already aged out of retention, bootstrap from snapshots/archives or other authoritative stores; offsets cannot resurrect deleted data.

## 17. Reconciliation: When ACK Does Not Prove External Outcomes

Some operations call out to external systems, such as:

- Payment Service sending charge commands to a payment gateway.
- Shipping Service requesting waybill creation.
- Notification Service sending SMS/emails.
- Inventory issuing commands to a physical warehouse system.

If a request times out, the consumer does not know whether the target executed it. Retrying blindly can duplicate effects, while ACKing as succeeded can drop work.

Structured solution:

1. Persist an **operation ID / business request ID** before or alongside the business step.
2. Send requests with a stable idempotency key if supported by the partner.
3. On definitive response, save final status and ACK/commit.
4. On timeout or uncertain result, persist **`PENDING_RECONCILIATION`**.
5. Query status from the partner or await verified callbacks.
6. Issue a new command only when rules confirm it is safe; avoid creating a second financial transaction.
7. Run scheduled jobs and alerts for operations stuck past thresholds.

This decouples **broker message delivery** from **external transaction completion**. A consumer may ACK once a **durable reconciliation task** is saved, even before the external outcome arrives, provided the pipeline clearly assigns continuation ownership.

## 18. Relationship Between Message Retention and Read Position

A consumer with an accurate checkpoint still cannot recover if the broker already deleted the records it needs to read. Thus retention, lag, and recovery form one coupled problem.

### 18.1. Retention Is Not ACK

In Kafka-style logs, committing an offset does not delete records from the log; retention and compaction govern data lifetime. A slow group can fall behind the oldest available data.

In classic queues, ACK/delete removes messages from the queue. Replaying afterward requires another durable source such as an event store, audit log, outbox archive, or policy-governed DLQ.

### 18.2. Designing Retention Around Needs

Questions to answer:

- What is the maximum consumer outage duration that must still catch up from the log?
- Beyond that window, do snapshots/archives exist for recovery?
- How long are DLQs retained and who clears them before expiration?
- How are messages containing sensitive data stored, encrypted, and deleted per policy?
- Might projections need rebuilding months later after schema changes?
- With log compaction, do remaining state records and tombstones suffice to rebuild models?

Do not pick retention purely by disk space; factor in **RPO/RTO, operability, data regulations, and recovery behavior**.

## 19. Monitoring: Knowing Whether Consumers Are Progressing or Stuck

ACKs and committed offsets offer only partial technical evidence. Observe multiple layers to verify overall health.

| Metric Group | Examples | Meaning |
| --- | --- | --- |
| Consumer lag | Records behind committed offset, time lag | Is the consumer keeping up with producers? |
| Throughput | Records received/s, succeeded/s | Load and processing capacity |
| Processing latency | Duration from receive to DB commit/ACK | Per-handler performance |
| End-to-end age | Time from `occurredAt` to business completion | True business latency |
| Retries | Retry count, wait time, exhausted count | Unstable dependency vs. poison message? |
| DLQ | New messages, oldest message age | Backlog awaiting investigation |
| Duplicates | Dedup rate via inbox/business keys | Redelivery level and dedup effectiveness |
| Ack/commit errors | ACK failures, commit timeouts, failed requeues | Risk of replays / lost checkpoints |
| Rebalances | Rebalance count, time without assignment | Consumer instability? |
| In-flight | Polled but incomplete messages | Memory pressure and latency |
| Reconciliation | Count of unresolved `PENDING` states | External business risk |

### 19.1. Consumer Lag Is Not the Whole Truth

Zero lag only shows the consumer's cursor caught up per its measurement; it **does not guarantee accurate side effects**, especially if auto-commit ran ahead of processing or messages were mass-dumped to a DLQ.

A pipeline can have zero lag yet hold 1,000 payment transactions stuck awaiting reconciliation. Conversely, high lag in a batch analytics pipeline may be fine if SLAs remain met.

### 19.2. Separate Technical Metrics from Business Outcomes

For Inventory:

- **Technical:** consumer lag, ACK/commit rates, retries, DLQs, DB timeouts.
- **Business:** reservations created, valid rejections, duplicate attempts caught, negative stock incidents, expired reservations.

If ACKs climb while successful reservations drop unexpectedly, investigate. Measuring "messages processed" by ACK counts alone hides logic bugs or misconfigured filters skipping events.

### 19.3. Actionable Alerts

Practical alerts:

- Lag exceeds threshold and grows continuously over a sustained window.
- Age of oldest unprocessed message nears business deadlines.
- New DLQ entries appear for critical event types.
- Retry rates or DB errors climb continuously.
- Consumers rebalance repeatedly without holding partitions steadily.
- Reconciliation backlog exceeds allowed duration.
- Zero messages processed while upstream keeps publishing steadily.

Avoid paging on every single retry; retries are normal in a properly built at-least-once system.

## 20. Symptom-Based Troubleshooting Guide

### 20.1. Consumer Stalled, Lag Growing

Check in sensible order:

1. Is the consumer still in the group or subscribed to the queue?
2. Is the broker holding or actually delivering messages?
3. Is the handler stuck on DB locks, deadlocks, network calls, or slow tasks?
4. Is a poison message blocking the head of a partition/queue?
5. Are continuous rebalances, expired leases, or missed heartbeats occurring?
6. Is backpressure, prefetch, concurrency limit, or an unresumed `pause` holding it back?
7. What is the latest checkpoint; are tasks stuck mid-flight?
8. Can parallelism scale across partitions/keys, and what ordering risks apply?

Do not blindly add instances when partitions are fewer than consumers or everything fails on a downed shared database.

### 20.2. Message Processed Twice

Check:

- Did the producer republish after a timeout?
- Did the consumer crash after DB commit before ACK?
- Did visibility timeout expire while the handler was still running?
- Did a Kafka rebalance leave an older task still writing?
- Did a retry queue mint a new message with an unstable `eventId`?
- Is the inbox/dedup key scoped properly?
- Do unique constraints protect under concurrency?

Fixes must address both the root cause of excess duplicates and **idempotency**, since redelivery windows cannot be eliminated in all cases.

### 20.3. New Messages Arriving Yet Business Records Missing

Investigate:

1. Did the consumer ACK/commit before the DB transaction?
2. Did a filter skip events due to schema/handler versions?
3. Did messages move to a DLQ without alerting?
4. Was an offset reset to `latest` or assigned to the wrong group ID?
5. Did events expire from retention while the consumer was down?
6. Did a transaction roll back after a marker was persisted?
7. Were IDs/tenants mis-mapped, or did a state machine reject without saving an outcome?

Once missing messages are confirmed, assess affected records and run safe replay/reconciliation. Never just rewind offsets and replay if handlers could repeat side effects.

### 20.4. Rapid DLQ Growth

Group by failure category, schema version, producer, and latest deployments. A breaking rollout can cause every new message to fail identically. If transient infrastructure is the root cause, fix the dependency and tune retries before replaying. If data is poisoned, fix the handler or edge-case mapping.

Never clear a DLQ just to reset dashboards to zero without resolving and reconciling impacted business operations.

## 21. Step-by-Step Implementation Example: Inventory Consumer

Suppose Inventory Service consumes **OrderPlaced** and creates one reservation per order.

### 21.1. Minimal Data Model

~~~text
inventory_stock
  sku
  available_quantity
  version

reservation
  reservation_id
  order_id
  status
  created_at

processed_event
  consumer_name
  event_id
  processed_at

outbox
  event_id
  event_type
  payload
  published_at
~~~

**Key constraint:** a reservation for the same order/intent must not be created twice. Stock deduction must preserve available-quantity invariants even under concurrent requests.

### 21.2. Processing Sequence with Kafka

~~~text
Kafka: poll OrderPlaced(offset=105, partition=2)
   |
   v
Validate event schema + id + tenant
   |
   v
BEGIN DB TRANSACTION
   |
   +--> If business reservation already exists:
   |         use recorded status, do not deduct stock
   |
   +--> If new:
   |         attempt conditional stock deduction
   |         insert reservation RESERVED / REJECTED
   |
   +--> insert processed_event marker
   +--> insert outbox result event
   |
   v
COMMIT DB
   |
   v
mark offset 105 DONE
   |
   v
when all prior offsets in partition are DONE:
    commit Kafka next offset=106
~~~

If the DB times out before commit, record 105 is not marked DONE and will retry per policy. If DB commits yet offset commit fails, the record replays and dedup prevents deducting stock a second time.

### 21.3. Conditional Stock Update

Illustrative SQL concept:

~~~sql
UPDATE inventory_stock
SET available_quantity = available_quantity - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_quantity >= :quantity;
~~~

The application checks affected row count to verify reservation success inside a transaction enforcing idempotency. For multi-SKU orders, design transactions/locking and full rollbacks so partial reservations do not linger when all-or-nothing is required.

### 21.4. Business Outcome on Insufficient Stock

**Insufficient stock** can be a valid rejection outcome rather than an infrastructure error. The consumer can durably save **`ReservationRejected`**, write an outbox event notifying Ordering, and ACK/commit the source event. Do not infinitely retry a valid business rejection unless business rules explicitly call for backorder waiting.

### 21.5. Receiving Old Events Much Later

If the Order is already canceled or the reservation expired, the consumer must not resurrect stock reservations merely because an old event replayed. Data and state machines must distinguish replayed events, known terminal states, and reconciliation cases.

## 22. Practical Java/Spring Principles

Java stacks may use Spring for Apache Kafka, RabbitMQ client / Spring AMQP, or other libraries. Exact configs and APIs depend on library versions; the aim here is understanding **where to place transactions, ACKs, and error handling**, not copy-pasting configuration assuming automatic exactly-once.

### 22.1. Pseudocode for a Database-Backed Consumer

~~~java
void onMessage(OrderPlaced event, BrokerDelivery delivery) {
    try {
        // Inside one DB transaction:
        // 1. write processed-event marker with unique key
        // 2. check and apply idempotent reservation
        // 3. write outbox result event
        inventoryApplication.handleInTransaction(event);

        // Only ACK once transaction persisted durably.
        delivery.acknowledge();
    } catch (TransientInfrastructureException ex) {
        // Do not ACK as succeeded.
        // Apply bounded retries, delays, or broker mechanism.
        delivery.retryLater(ex);
    } catch (UnsupportedEventException ex) {
        // Durably quarantine payload before completing
        // primary consumer responsibility per policy.
        delivery.quarantine(ex);
    }
}
~~~

This is **flow pseudocode**, not literal Java API for every broker. In Kafka, the interface binds processing to per-partition offset commits rather than RabbitMQ-style per-delivery ACKs.

### 22.2. Spring `@Transactional` Does Not Automatically Span Broker and DB

A `@Transactional` method typically binds to a specific transaction manager. If it updates a DB and then commits a broker offset, the two operations still may **not share one transaction**. Verify transaction coordination in your stack, failure windows, and idempotency needs.

Implementation questions:

- Does the handler return success only after DB commit, or right after submitting to an executor?
- If the listener ACKs immediately after queuing into an in-memory queue, can work be lost on process crash?
- Which offset does the consumer commit when a batch partially succeeds?
- During rebalances, does the listener wait for workers and keep checkpoints accurate?
- When downstream times out, does state track result lookups before retrying?
- If DLQ publishing fails, could the source message be ACKed and lost?

### 22.3. Never ACK Immediately Upon Enqueuing in Memory

Risky example:

~~~text
onMessage:
    localExecutor.submit(() -> updateDatabase(message))
    ACK(message)
~~~

If the process crashes after ACK yet before the worker writes to DB, the message disappears from the queue/replay with no side effect applied. An in-memory queue **is not durable storage**.

To ACK early, you must hit a defined durable handoff point—such as persisting the task to a DB/job store in a transaction—with another worker resuming it and monitoring catching stuck tasks.

### 22.4. Threading and Partition Control

If a Kafka client restricts `poll`/`commit` to the consumer thread or enforces thread-safety rules, never share the consumer instance across worker threads. Process on the poll thread, or use worker pools reporting completion back to a single offset/assignment coordinator.

Consumers can parallelize across partitions, yet when per-aggregate order matters, records sharing a key must not apply out of order.

## 23. Essential Test Scenarios

Strong tests deliberately exercise failure windows seen in production.

### 23.1. Foundational Scenarios

| Scenario | Behavior to Prove |
| --- | --- |
| Valid message arrives once | Correct side effect, ACK/checkpoint advances after commit |
| Message redelivered with same `eventId` | Zero duplicate side effects |
| Two deliveries with same business key concurrently | Unique constraint/invariant still holds |
| Consumer crashes before DB commit | Message retries, zero lost business work |
| Crash after DB commit before ACK | Redelivery does not apply effect twice |
| Broker/offset commit fails | Unfinished messages are not skipped |
| DB temporarily unavailable | Bounded retry/backoff, no premature ACK |
| Malformed schema payload | Quarantined/DLQ with reason recorded, no infinite requeue |
| Out-of-order message arrival | State machine / sequence gate handles per contract |
| Rebalance while worker running | Never commits unfinished offsets or creates dangerous duplicate writes |
| Old event replay | Does not re-invoke unintended external transactions |
| DLQ full or publish fails | Never discards original message without durable handoff |
| Consumer down past retention | Alerts trigger and bootstrap/reconciliation workflow exists |

Avoid unit tests that merely assert a mock method called `ack()`; tests should trigger **realistic failures** and verify persisted data and checkpoints end up right.

### 23.2. Example Crash-Window Test

Set up a test consumer with an intentional fault hook:

1. Receive reservation event with stable `eventId`.
2. Commit reservation successfully.
3. Deliberately kill the process before ACK/offset commit.
4. Restart the consumer.
5. Verify the event is redelivered per configuration.
6. Verify total reservations, stock deducted, and outbox results reflect **one business execution**.
7. Verify final checkpoint advances after safe processing.

That validates the real value of at-least-once + idempotency.

## 24. Production Consumer Recovery Runbook

During an incident on a critical consumer, follow a structured runbook:

**Step 1 — Scope the incident:** topic/queue, group, partitions, consumer version, event types, start time, and affected volume.

**Step 2 — Classify failures:** code bug, schema mismatch, DB connectivity, broker, downstream outage, permissions, duplicates, stuck transactions, or offset issues.

**Step 3 — Contain blast radius:** reduce concurrency, pause, or stop consumers appropriately, avoiding ACKing messages lacking durable persistence.

**Step 4 — Capture evidence:** committed offsets, log end offsets, lag, DLQs, in-flight tasks, transaction states, event IDs, DB processed markers, and downstream status.

**Step 5 — Choose recovery path:** retry after infra fix, replay from offset, triage DLQ, rebuild projection from snapshot, or business reconciliation.

**Step 6 — Control side effects:** verify idempotent handlers, separate read-model replay from live transactions, and plan for expired events.

**Step 7 — Recover gradually:** restart with capped concurrency/throughput while tracking data discrepancies and error/retry rates.

**Step 8 — Verify end-to-end:** actual business completions match, zero critical duplicates, checkpoints advance steadily, and lag drains sustainably.

**Step 9 — Document root cause:** failure windows, ACK/checkpoint logic, consumer assignments, data reconciliation, and code/runbook improvements.

Never set **`auto.offset.reset=latest`** or purge queues/DLQs merely to silence alerts without understanding and accepting business data loss.

## 25. Common Mistakes

### 25.1. "ACK immediately for higher throughput"

ACKing before DB commit loses work on crashes. Improve throughput through batching, tuned concurrency, transactions, and safe checkpoints—never by dropping durability.

### 25.2. "The broker guarantees exactly-once so no idempotency is needed"

Exactly-once holds only within a specific mechanism's boundary. HTTP calls, external databases, or payment gateways can still receive duplicate requests. Protect business effects.

### 25.3. "Retry until it succeeds"

Poison messages, invalid inputs, and invalid business states will not fix themselves after thousands of retries. Such loops burn resources and block healthy traffic.

### 25.4. "Highest completed offset means all prior offsets are done"

False under concurrent processing. Commit only the **safe contiguous position**, not the maximum offset reported by any worker.

### 25.5. "Delivery tags or offsets are business message IDs"

Delivery tags change per attempt; offsets belong only to a partition/log. Use `eventId` and business keys for dedup, keeping offsets for checkpoints.

### 25.6. "DLQ means the business step succeeded"

DLQs are isolation zones for investigation/later handling. ACKing after durable handoff keeps the pipeline moving, yet the business outcome stays incomplete and requires owner follow-up.

### 25.7. "Zero consumer lag means everything is healthy"

A consumer might commit early, silently skip events, or dump everything to a DLQ. Monitor business completions and reconciliation backlogs too.

### 25.8. "Event replay can run just like normal production"

Replay can re-send emails, re-issue refunds, recreate shipments, or re-reserve stock unless handlers guard side effects. Enforce replay modes, idempotency, scoping, and outcome checks.

### 25.9. "Every consumer group can share one ID"

Independent responsibilities need independent read positions. Sharing a group ID splits messages across them instead of letting each group see the full stream.

### 25.10. "No need to think about retention once offsets are committed"

Checkpoints are just positions; if records expire past retention, consumers cannot re-read them. Maintain archives/snapshots and alerts aligned with recovery needs.

## 26. Exercise: Designing a Payment Processing Consumer

Suppose Payment Consumer reads **`PaymentRequested`** from Kafka. Each event carries `eventId`, `paymentRequestId`, `orderId`, `amount`, `currency`, and creation timestamp. The consumer sends a charge call to a payment provider and updates transaction status in its DB.

Requirements:

1. **Choose delivery semantics:** explain why at-least-once fits and which side effects need deduplication.
2. **Design identifiers:** distinguish Kafka offset, `eventId`, `paymentRequestId`, and provider transaction ID. Which key handles dedup and which handles reconciliation?
3. **Describe transactions:** what must persist before calling externally; when status updates; when offsets commit?
4. **Analyze crash windows:** handle crashes after provider charges successfully yet before DB commit or offset commit. Prevent calling charge again without checking status first.
5. **Design retries:** distinguish invalid-card rejections from network timeouts or HTTP 503s. Define retry limits and transitions to reconciliation.
6. **Design checkpoints:** if offsets 100 and 102 finish while 101 awaits the provider, how far can you commit?
7. **Design rebalances:** consumer A holds a partition with slow provider calls; consumer B receives the partition. How do you block duplicate charges?
8. **Design DLQ:** when messages move to DLQ, what metadata is saved, who triages them, and when can they replay?
9. **Define metrics:** lag, `PENDING` age, retry counts, duplicate rate, items needing reconciliation, and verified captured totals.
10. **Verify:** describe a test simulating a crash right after provider success to prove double charging never happens.

A complete design must explain **what happened in the DB, what happened at the provider, and from which state a redelivery resumes**. Merely writing "NACK on error" is insufficient.

## 27. Summary of Core Principles

| Question | Principle |
| --- | --- |
| When to ACK/commit? | After business state or durable handoff finishes per contract |
| Why do redeliveries occur? | Unconfirmed consumer/broker outcome, errors, expired leases, or unadvanced checkpoints |
| If side effects happened before ACK? | Allow replay, protected by idempotency and reconciliation |
| What does an offset represent? | Position in a log/partition, not a business identifier |
| Which offset to commit in Kafka? | The next offset following the contiguously completed sequence |
| Why do Kafka and RabbitMQ differ? | Kafka commits group/partition offsets; RabbitMQ ACKs/NACKs per delivery |
| What does visibility timeout do? | Temporarily hides in-flight messages; expiration allows redelivery |
| Should all errors be retried? | No; classify transient/permanent/unknown and cap retries |
| What does a DLQ solve? | Isolates unprocessable work, preserves evidence, enables controlled replay |
| Is exactly-once guaranteed for external APIs? | Not automatically; requires idempotency, matching transactions, and reconciliation |
| When to replay? | With sufficient history, clear scope, side-effect guards, and reconciliation |
| What metrics measure health? | Lag, retries, DLQs, checkpoints, duplicates, age, and end-to-end business outcomes |

**Core message:** In asynchronous communication, acknowledgments and checkpoints are **progress-tracking mechanisms**, while retries/redeliveries are **recovery mechanisms under uncertainty**. To achieve reliability, design them alongside data transactions, idempotency, ordering, retention, reconciliation, and observability. The ultimate goal is not "the broker says read," but **correct, provable, and recoverable business outcomes**.
# Preserving Ordering of Updates Belonging to the Same Notification

A Slack alert often consists of more than one message. An incident might start with a detection notice, followed by assignment updates, investigation findings, mitigation status, and a resolution notice. If updates are sent concurrently or retried improperly, recipients might see the recovery notice before the detection notice, or see a stale status appear after a newer one.

To preserve ordering, the application must treat updates belonging to the same notification as an ordered **notification stream**. Each update receives a durably allocated sequence number; workers only send the next update after the previous one is confirmed or resolved via an audited skip decision. Independent streams can still execute in parallel.

## 1. Why can delivery order be reversed?

Business event emission order does not automatically translate into Slack display order. Common causes include:

- Multiple workers pick up messages for the same incident and send concurrently.
- An earlier request is slow or retried while a later request succeeds first.
- A broker distributes messages across multiple consumers without preserving the same partition key.
- An event arrives late or is reprocessed after a timeout.
- An old worker is still sending after its lease expires while a new worker starts processing the same stream.
- The application uses request receipt time as ordering, even though source events can arrive out of order.

For example, incident **INC-4821** has three updates:

| Business order | Content | If sent out of order |
|---:|---|---|
| 1 | Error rate spike detected | May arrive after investigation findings |
| 2 | Root cause identified | May arrive after mitigation notice |
| 3 | Service recovered | Readers may mistakenly think the incident is still ongoing |

If worker A is sending update 1 slowly, worker B must not send update 2 ahead of it. Within a single stream, Slack calls and delivery states must be serialized.

## 2. Defining the scope of a notification stream

Before assigning sequence numbers, define which messages must maintain relative order. A stream is the set of updates belonging to the same logical notification and the same recipient thread/flow.

Example stream keys:

- Updates for an incident in a Slack thread: **workspaceId + channelId + incidentId**.
- Statuses of a support request sent privately to one person: **workspaceId + recipientId + supportRequestId**.
- Updates for a deployment in a release channel: **workspaceId + channelId + deploymentId**.

Do not use a single global lock for the entire Slack module when ordering is only needed per incident. Overly broad keys force independent notifications to wait on one another. Overly narrow keys split updates of the same notification across multiple workers and break ordering.

| Requirement | Appropriate stream key |
|---|---|
| Same thread of an incident | Workspace + channel + incident ID |
| Private DM about a ticket | Workspace + Slack user ID + ticket ID |
| A deployment update stream | Workspace + channel + deployment ID |
| Every message in a channel must be globally ordered | Workspace + channel ID |

Choose channel-wide global ordering only when business rules strictly require it. Ordinarily, independent threads in the same channel do not need to block one another.

## 3. Distinguishing business order from arrival time

Do not use host timestamps as sequence numbers. Clocks across hosts can skew, events can traverse brokers with varying latencies, and retries can make an older event arrive after a newer one.

Prefer one of these ordering sources:

1. **Version or sequence from the business aggregate:** e.g., an incident or ticket version incremented on every state change.
2. **Sequence allocated in the outbox creation transaction:** the application locks the stream row, increments a counter, and writes the event in the same transaction.
3. **Broker partition offset:** usable when the partition key is chosen properly and the broker guarantees in-partition ordering.

The **occurredAt** timestamp remains useful for display to recipients and investigation, but should not be the sole mechanism determining send order. If the source already supplies a version, use that version to detect late or missing events.

Example:

| Event | occurredAt | sequence | Meaning |
|---|---|---:|---|
| Incident detected | 10:00:02 | 1 | First update |
| Assigned | 10:00:05 | 2 | Next update |
| Root cause identified | 10:00:04 | 3 | Arrived later yet had an earlier business timestamp |

In the illustration above, sequence is the order confirmed by the business system. If event 3 truly belonged before event 2, the source must issue versions reflecting that order. Workers cannot infer true business order solely from event receipt timestamps.

## 4. Persisting sequences durably with the outbox

For multiple workers to operate without allocating duplicate sequences, persist the stream counter in the database. Incrementing the sequence and inserting the outbox record must occur in the same transaction.

A reference data model:

| Table | Key fields | Role |
|---|---|---|
| **notification_stream** | stream_key, next_sequence, last_sent_sequence, root_ts, lease_owner, lease_until, lease_version | Holds stream counter, state, and processing ownership |
| **notification_outbox** | stream_key, sequence_no, event_id, payload, status, available_at, attempts, slack_ts | Holds each ordered update |

Create unique constraints:

- **UNIQUE(stream_key, sequence_no)** so no two messages occupy the same position in a stream.
- **UNIQUE(event_id)** or an appropriate idempotency key so the same event is not enqueued twice.

Sequences must be allocated atomically. Do not run **SELECT MAX(sequence_no) + 1** without locking or conditional updates; two concurrent transactions can read the same maximum value and produce duplicate sequence numbers.

A transaction can logically follow these steps:

1. Lock the corresponding **notification_stream** record.
2. Increment **next_sequence**.
3. Insert the outbox event with the allocated sequence.
4. Commit both the counter and the outbox together.

Conceptual SQL example:

~~~sql
BEGIN;

UPDATE notification_stream
SET next_sequence = next_sequence + 1
WHERE stream_key = :stream_key
RETURNING next_sequence;

INSERT INTO notification_outbox (
    stream_key, sequence_no, event_id, payload, status
) VALUES (
    :stream_key, :allocated_sequence, :event_id, :payload, 'PENDING'
);

COMMIT;
~~~

This SQL illustrates engines supporting **UPDATE ... RETURNING**. The application captures the returned value as **allocated_sequence** and inserts the outbox row in the same transaction. On other databases, use the equivalent mechanism to return the updated value. Handle the case where the stream does not yet exist using properly locked insert/upsert logic. Never hold this transaction open while calling Slack.

## 5. Using sequences to block out-of-order updates

A worker may only send the next consecutive sequence of the stream. If **last_sent_sequence = 4**, the next eligible sequence is 5. Even if sequence 6 is already ready while sequence 5 is awaiting retry, the worker must wait.

Rules:

- **sequence_no = last_sent_sequence + 1:** eligible to process if status and retry schedule allow.
- **sequence_no > last_sent_sequence + 1:** gap detected; pause the stream and look for the missing event.
- **sequence_no <= last_sent_sequence:** stale or already processed event; check idempotency and do not resend as a new update.

Never skip a missing sequence automatically just to send newer messages. If business rules decide to skip an update, record a skip state with reason and audit trail before advancing the stream cursor.

## 6. Serializing workers per stream

There are several ways to ensure a stream has at most one sending worker at a time:

| Approach | How order is preserved | Best suited when |
|---|---|---|
| Database lease per stream | Worker claims stream via atomic update and lease | Using a database/outbox |
| Broker partition key | Events in the same stream route to one partition and process sequentially | Using Kafka or a partition-ordered broker |
| Keyed serial executor | One key runs at most one task at a time inside a JVM | Short-term coordination after reading from a durable queue |
| Distributed lock | One worker holds a lock on the stream while processing | Shared lock infrastructure and proper fencing exist |

In multi-instance Spring Boot deployments, an in-memory lock inside one JVM is not enough. You need cluster-wide leases or partitioning. If using a keyed executor, each stream must map to a serial lane with bounded capacity.

### Claim the stream, not arbitrary individual messages

A straightforward implementation has the worker claim the stream first, then fetch the exact next message for that stream. This prevents two different workers from picking up sequences 5 and 6 concurrently while sequence 5 is unfinished.

~~~mermaid
flowchart TD
    A["Worker claims stream K"] --> B["Read last_sent_sequence + 1"]
    B --> C{"Next message exists?"}
    C -->|No| D["Release lease / wait"]
    C -->|Yes| E["Send exactly one message"]
    E --> F{"Slack confirms ok?"}
    F -->|Yes| G["Save slack_ts and increment last_sent_sequence"]
    G --> B
    F -->|Transient error| H["Schedule retry; keep stream blocked"]
    F -->|Config error| I["Escalate for handling; do not advance sequence"]
~~~

Workers can process many different streams in parallel. The condition is that each stream has at most one valid owner at a time and sends only its next sequence.

## 7. Do not hold database transactions open during Slack calls

Calling Slack is a network operation with latency and timeout risk. Never hold row locks or database transactions open across the request duration.

Appropriate processing flow:

1. Short transaction claims the stream, grants a lease, and commits.
2. Read the next message and required data.
3. Call Slack outside any transaction.
4. After receiving the response, open a short transaction to update outcome and sequence.
5. Continue to the next message if the outcome allows.

When updating the outcome, verify **lease_owner** and **lease_version** still belong to the current worker. If the lease transferred to another worker, the old worker must not overwrite the newer state.

Leases must exceed the maximum request timeout plus a safety margin, or be renewed via heartbeats. If a worker can stay in a send call longer than the lease duration, a new worker could start the same stream while the old request is still running.

## 8. Sending the root message before thread replies

When a notification stream uses a Slack thread, the root message must be created and its timestamp persisted before sending subsequent updates.

Standard flow:

1. Sequence 1 sends the root message via **chat.postMessage**.
2. Slack returns a success response with **ts**.
3. The application persists **channel_id**, **root_ts**, and the sent sequence.
4. Subsequent sequences set **thread_ts = root_ts**.
5. Wait for Slack confirmation on each reply before sending the next sequence.

Example:

~~~java
ChatPostMessageResponse root = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Incident INC-4821 detected. Subsequent updates are in this thread.")
);

if (!root.isOk() || root.getTs() == null) {
    throw new SlackDeliveryException("Failed to create root message");
}

String rootTs = root.getTs();
// Persist rootTs before allowing workers to send the next sequence.

ChatPostMessageResponse update = methods.chatPostMessage(request ->
    request.channel(channelId)
        .threadTs(rootTs)
        .text("Root cause identified and mitigation is underway.")
);
~~~

This example illustrates two successful requests. In a real system, persisting **rootTs** must commit before workers process replies. Never pass the timestamp of the latest reply as **thread_ts**; every reply in the same stream points to the root message's timestamp.

If the root message was created via an Incoming Webhook, standard webhook success responses do not return the new message's timestamp. The application must obtain **root_ts** via the Web API, a verified event, or an appropriately authorized history lookup before sending replies.

## 9. Retrying an earlier message must block later messages

Suppose sequence 7 hits HTTP 429 and Slack requires waiting per **Retry-After**. Sequence 8 must not be sent while sequence 7 remains unfinished, even if sequence 8's payload is ready.

Per-stream policy:

- **429:** keep the current sequence in `retry_wait` and set **available_at** per **Retry-After**.
- **HTTP 5xx or network errors:** bounded retry with backoff and jitter.
- **Payload or missing-scope errors:** mark for remediation, halting the stream at the failing sequence.
- **Ambiguous timeout:** mark **UNKNOWN**; reconcile before deciding to resend.
- **Attempts exhausted:** move to dead-letter or require intervention; never silently let later sequences overtake it.

This is intentional head-of-line blocking: a failing update pauses newer updates within the same stream to preserve order. Other streams continue processing normally.

If a message fails permanently and business rules allow skipping it, the skip action requires an authorized user or rule, a reason, a timestamp, and the skipped sequence logged. Only then may the cursor advance to the next message.

## 10. Handling timeouts and duplicate risks

A timeout does not prove Slack did not receive the message. Slack may have created the message while the response was lost in transit. If the worker retries immediately, recipients may see two messages for the same sequence.

Mitigations:

- Embed **event_id** and sequence number in content or appropriate metadata so readers recognize the update.
- Persist attempt ID, dispatch time, and **UNKNOWN** state.
- Where possible, inspect messages in the target channel/thread to reconcile before resending.
- Only increment **last_sent_sequence** once message delivery is confirmed or an audited skip decision exists.
- Do not treat an outbox unique constraint as a guarantee that Slack displays only one message.

Enqueue idempotency prevents the same event from creating two jobs. It does not create exactly-once delivery between the database and Slack. Describe the real guarantee accurately as ordered by sequence with retry/reconciliation, acknowledging potential duplicates when request outcomes are unknown.

## 11. When events arrive late or sequences are missing

If a worker sees sequence 12 while sequence 11 has not appeared yet, do not send 12 right away. Event 11 might be in transit, delayed, or lost.

Procedure:

1. Put sequence 12 in a waiting state.
2. Check the outbox/broker to see if sequence 11 was recorded or published.
3. If sequence 11 exists, wait for it to become eligible and send.
4. If absent past a reasonable deadline, raise a gap alert for operations.
5. Resume only after the missing event is recovered or a documented skip decision is recorded.

If the business source supplies versions, stale events arriving after newer events can be detected. For example, version 9 was sent and version 8 arrives later; do not display version 8 as the current state. Route it to late-event handling: ignore if it is merely a stale state snapshot, or store in a separate audit trail if it represents a required historical event.

## 12. Preserving order with Kafka or other brokers

With Kafka, set the record key to the stream key so events for the same stream land in the same partition. Kafka preserves record order within a partition. Consumer groups generally assign each partition to one consumer at a time.

However, broker ordering only governs receipt and consumer dispatch order. The application still must:

- Assign accurate sequences from the business source.
- Never commit offsets before Slack delivery and related state are handled per policy.
- When retrying a record, never let later records in the same stream overtake the failing record.
- Handle rebalances and consumer restarts without losing delivery state.
- Use idempotent producers/transactions as needed for publishing, without mistaking them for Slack API exactly-once guarantees.

If a consumer processes multiple records in a partition asynchronously and finishes out of order, Kafka's ordering no longer guarantees Slack ordering. To preserve order, process sequentially per partition or use a keyed dispatcher that advances offsets only after preceding records finish.

With RabbitMQ or other brokers, carefully verify ordering guarantees, prefetch settings, acknowledgements, redelivery behavior, and multi-consumer behavior. Never assume all brokers follow Kafka's partitioning model.

## 13. Running multiple streams concurrently while preserving intra-stream order

The goal is not to serialize the entire system. Independent notifications should keep running concurrently:

~~~mermaid
flowchart LR
    Q["Durable queue"] --> A["Stream A: INC-4821"]
    Q --> B["Stream B: INC-4900"]
    Q --> C["Stream C: Ticket SUP-204"]
    A --> A1["Seq 1"] --> A2["Seq 2"] --> A3["Seq 3"]
    B --> B1["Seq 1"] --> B2["Seq 2"]
    C --> C1["Seq 1"] --> C2["Seq 2"]
~~~

A worker pool can process streams A, B, and C simultaneously. Within each stream, sequences proceed one by one. This balances ordering correctness with throughput.

When backlog grows, scale workers or partition counts by stream key. Never scale by letting multiple workers claim arbitrary messages within the same stream. Monitor both active stream counts and the duration of the longest-blocked stream.

## 14. Coalescing status updates when appropriate

Not every update needs to become a separate message. For instance, a dashboard emitting progress snapshots every few seconds would flood a thread with replies. When business rules permit, intermediate status snapshots can be coalesced so only the latest state is sent.

Coalesce only when:

- Updates are mutually replaceable state snapshots.
- No audit event, decision, or action requiring recipient visibility is dropped.
- Explicit rules define which sequences are superseded.
- The final message still indicates the time span or number of aggregated updates if that matters.

Never coalesce events such as "approved", "revoked", "refunded", or "incident closed" when each action requires an individual record. When coalescing, record superseded sequences in internal state so no unexplained sequence gaps appear.

## 15. Example stream model and sequential worker in Spring

Delivery data models can represent both streams and individual updates:

~~~java
public record NotificationUpdate(
    String streamKey,
    long sequence,
    String eventId,
    String text,
    String channelId
) {}

public record NotificationStreamState(
    String streamKey,
    long lastSentSequence,
    String rootTs,
    long leaseVersion
) {}
~~~

Worker processing each stream sequentially:

~~~java
public void processStream(String streamKey, String workerId) {
    StreamLease lease = streamRepository.claim(streamKey, workerId);
    if (lease == null) {
        return;
    }

    try {
        while (lease.isOwnedBy(workerId)) {
            long expected = streamRepository.lastSentSequence(streamKey) + 1;
            NotificationUpdate update =
                outboxRepository.findReady(streamKey, expected);

            if (update == null) {
                return; // Next sequence not present; wait for next poll.
            }

            SlackSendResult result = slackTransport.sendInOrder(
                update,
                streamRepository.rootTs(streamKey)
            );

            streamRepository.markSent(
                streamKey,
                expected,
                result.messageTs(),
                lease.version()
            );
        }
    } finally {
        streamRepository.releaseIfOwned(streamKey, workerId, lease.version());
    }
}
~~~

This pseudocode shows control flow; the repository must perform claims, sequence updates, and lease checks via atomic transactions or compare-and-set. Never hold a transaction open around **slackTransport.sendInOrder**. If the update is the first sequence and **rootTs** is absent, the transport sends the root message, captures the timestamp, and persists it before the loop fetches the next sequence.

If sending fails, the transport throws a classified exception. The worker must save the retry timestamp or remediation state for that exact sequence and stop the stream. Never catch the error and continue the loop with a newer sequence.

## 16. Observing slow or out-of-order streams

Track metrics by stream and workspace, not just aggregate message counts:

| Metric | Meaning |
|---|---|
| **notification_stream_pending** | Number of streams with unsent updates |
| **notification_stream_oldest_age** | Age of the oldest unsent update |
| **notification_sequence_gap** | Missing sequence detected ahead of expected next sequence |
| **notification_stream_blocked** | Stream currently paused due to retry or remediation-needed error |
| **notification_send_out_of_order** | Attempt detected with out-of-order sequence |
| **notification_unknown_delivery** | Request timed out with uncertain Slack acceptance |
| **notification_stream_lease_expired** | Lease expired while stream was still processing |

In structured logs, record a sanitized **stream_key**, event ID, sequence, attempt ID, worker ID, destination key, and error code. Never log bot tokens, webhook URLs, or sensitive content. Avoid using high-cardinality stream keys as metric labels; put per-stream details in logs/traces and aggregate metrics by workspace/destination.

Emit operational alerts when sequence gaps persist too long, blocked streams exceed thresholds, leases repeatedly expire, or **UNKNOWN** counts climb. This surfaces ordering stalls before recipients complain.

## 17. Testing ordering and concurrency scenarios

Test using database/broker tests and a mock Slack transport before testing in a sandbox workspace:

1. Two updates in the same stream enqueued concurrently receive distinct, non-duplicate sequence numbers.
2. Worker sends sequence 1 before sequence 2 even if sequence 2 becomes ready earlier.
3. Sequence 2 is not sent while sequence 1 is awaiting retry.
4. HTTP 429 on sequence 1 pauses the stream per **Retry-After**.
5. Permanent failure on sequence 1 blocks subsequent sequences until an explicit resolution decision occurs.
6. A missing sequence halts the stream and triggers gap detection.
7. Duplicate event ID does not create a second update.
8. Worker crashes after claiming; lease expiration allows another worker to resume.
9. Stale worker cannot update state after lease version has changed.
10. Root message is sent and **root_ts** is saved before the first reply.
11. All replies in the same stream use the exact **thread_ts** of the root message.
12. Timeout after Slack may have received the message creates `UNKNOWN` for reconciliation.
13. Two different streams still run concurrently.
14. Out-of-order late events do not overwrite newer state with older state.
15. Coalescing applies only to update types allowed by policy.

A valuable concurrency test has two workers attempt to claim the same stream simultaneously. Only one worker may send the next sequence. Then halt the lease-holding worker, wait for the lease to expire, and verify the new worker resumes from the exact unfinished sequence.

## 18. Checklist for preserving update ordering

- [ ] Notification stream and stream identifier key are defined.
- [ ] Sequences reflect business order, not merely event receipt timestamps.
- [ ] Sequences are allocated atomically alongside outbox records.
- [ ] Unique constraints cover stream key + sequence number and event ID.
- [ ] Workers claim only the next consecutive sequence of the stream.
- [ ] A stream has at most one valid owner worker at any time.
- [ ] Independent streams still execute in parallel.
- [ ] Database transactions are never held open during Slack calls.
- [ ] Retries or unknown outcomes block newer sequences within the same stream.
- [ ] An authorized, audited skip workflow exists if a sequence must be skipped.
- [ ] Root message and root timestamp are saved before sending replies.
- [ ] Every reply uses the root timestamp of the same thread.
- [ ] Leases/fencing prevent stale workers from overwriting newer state.
- [ ] Gaps, retries, timeouts, restarts, and dual-worker contention have been tested.

Preserving update order does not mean running a single global worker for the whole system. Allocate sequences per notification stream, serialize sending within each stream, and allow independent streams to execute concurrently. That way, recipients see the progression of each incident or request in accurate order while the system still scales across multiple workers.

# Transactional Outbox to Record Notifications with Data Transactions

When a business operation both updates data in a database and needs to send a Slack notification, the two operations cannot be guaranteed atomic using a standard database transaction alone. If saving a ticket succeeds but Slack never receives the notification, on-call staff may miss an incident. If Slack succeeds but the database transaction saving the ticket rolls back, the channel displays an alert for data that does not exist. The transactional outbox solves this gap by recording the event to be sent within the same transaction as the business change, after which a separate worker reads the outbox and delivers to Slack.

This lesson belongs to the **Sender Architecture** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit; covering routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is ensuring notification events are durably recorded alongside business data, decoupling database transactions from Slack network calls, and handling retries, concurrent workers, and uncertain delivery outcomes.

After this lesson, you will be able to:

- Explain the dual-write failure mode when committing to a database and calling Slack simultaneously.
- Design an outbox table and write events in the same transaction as business data.
- Build a publisher/worker that reads the outbox, claims work, and sends to Slack outside any transaction.
- Manage leases, concurrent workers, retries, dead-letters, and delivery states.
- Understand why a transactional outbox typically provides at-least-once rather than exactly-once guarantees with Slack.
- Reconcile timeouts and prevent duplicate sends at the application level.

## 1. The dual-write problem when saving data and sending to Slack

Suppose the support service creates a new ticket. In the same processing flow, the application must:

1. Save the ticket to the database.
2. Send a `ticket_created` notification to the support team's Slack channel.

These two systems have independent commit mechanisms. The database has its ACID transactions; Slack is an external service over HTTP. A JDBC/JPA transaction cannot automatically roll back a message already posted to Slack.

Both direct execution orders carry risks:

| Execution order | Failure scenario | Result |
|---|---|---|
| Commit database then call Slack | Database commits, but Slack times out or rejects | Ticket exists without a notification |
| Call Slack then commit database | Slack posts message, but database rolls back | Slack alerts about a nonexistent ticket |

Keeping the database transaction open while calling Slack does not fully solve the issue either. Network requests can be slow or time out, causing transactions to hold locks for a long time; Slack may still accept the message even if the application never receives the response. Rolling back the database cannot undo a side effect that already happened in Slack.

This is the dual-write problem: a single business operation must write to two independent systems without a shared distributed transaction. A transactional outbox does not turn the database and Slack into a single transaction. Instead, it guarantees that the business change and the intent to notify are recorded atomically in the database; delivery to Slack happens asynchronously and can be retried.

## 2. How does the transactional outbox work?

The outbox is a table in the same database as the business data. When creating or updating data, the application inserts an additional outbox record describing the event to emit. Both operations occur in the same transaction:

- If the transaction commits, both the business data and the outbox event exist together.
- If the transaction rolls back, neither the business data nor the outbox event is saved.

An independent worker/publisher runs periodically or continuously to read unprocessed outbox events. The worker claims a batch of records, commits the claim operation, and then calls Slack outside the transaction. Upon receiving the result, the worker updates the outbox status: sent, needs retry, permanent failure, or needs reconciliation.

```text
HTTP request / Domain event
          |
          v
  Database transaction
   +------------------+
   | Save business row|
   | Insert outbox row |
   +------------------+
          |
        COMMIT
          |
          v
   Outbox publisher
   claim a due record
          |
        COMMIT
          |
          v
   Call Slack Web API
          |
          v
   Persist delivery result
    SENT / RETRY / DEAD
```

The crucial point is that the worker only sends committed events. If the application process stops after committing but before sending, the outbox record remains in the database and the worker can resume after restart.

An outbox event is a record of intent to notify, not a delivered Slack message. `PENDING` status means the work has been recorded; only when Slack confirms successful delivery and the application persists that result is it marked `SENT`.

## 3. Designing the outbox table

In a Slack notification system, each outbox record can represent one delivery to one destination. If a single event must be sent to multiple channels, you can create multiple delivery records referencing one event ID or separate the event table from the delivery table. The straightforward approach below uses one row per event-destination pair.

Example PostgreSQL schema:

```sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    event_id            VARCHAR(120) NOT NULL,
    destination_key     VARCHAR(80) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    schema_version      INTEGER NOT NULL DEFAULT 1,
    payload             JSONB NOT NULL,
    status              VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    max_attempts        INTEGER NOT NULL DEFAULT 8,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until        TIMESTAMPTZ,
    lock_token          UUID,
    last_error_code     VARCHAR(120),
    last_http_status    INTEGER,
    slack_channel_id    VARCHAR(80),
    slack_message_ts    VARCHAR(40),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at             TIMESTAMPTZ,
    CONSTRAINT uq_outbox_event_destination
        UNIQUE (event_id, destination_key),
    CONSTRAINT ck_outbox_status
        CHECK (status IN (
            'PENDING', 'PROCESSING', 'RETRY', 'SENT',
            'DEAD', 'UNKNOWN'
        )),
    CONSTRAINT ck_outbox_attempts
        CHECK (attempt_count >= 0 AND max_attempts > 0)
);

CREATE INDEX idx_outbox_ready
    ON notification_outbox (next_attempt_at, created_at)
    WHERE status IN ('PENDING', 'RETRY');

CREATE INDEX idx_outbox_expired_lease
    ON notification_outbox (locked_until)
    WHERE status = 'PROCESSING';
```

Meaning of key columns:

| Column | Role |
|---|---|
| `id` | Unique ID of the delivery record |
| `event_id` | Business event ID for tracing and preventing duplicate delivery records |
| `destination_key` | Route key such as `support-alert` or `security-incident` |
| `event_type` | Event type such as `ticket_created` or `incident_updated` |
| `schema_version` | Payload structure version |
| `payload` | Minimal data snapshot needed to build the notification |
| `status` | Outbox processing status |
| `attempt_count` | Number of times workers have claimed/attempted processing |
| `next_attempt_at` | Earliest time the next attempt is allowed |
| `locked_until` | Lease expiration so another worker can reclaim abandoned jobs |
| `lock_token` | Claim token preventing an old worker from overwriting a newer worker's result |
| `slack_channel_id`, `slack_message_ts` | Message identifiers after successful delivery |
| `last_error_code`, `last_http_status` | Sanitized error info for operations |

Do not store bot tokens, Incoming Webhook URLs, upload URLs, or secrets in the payload. `destination_key` is an internal configuration key; the publisher maps it to an approved conversation ID. If you need to ensure a delivery does not change targets between event creation and send time, you can store a snapshot of the conversation ID or route configuration version with the record. Establish a clear policy: use the latest route at dispatch time or keep the route resolved when the business event occurred. Never let a configuration change silently divert a private alert to a broader channel.

The payload should contain the minimal snapshot needed for the notification, such as ticket ID, severity, status, and verified user ID. As payloads evolve over time, increment `schema_version` and preserve worker compatibility for older versions until all legacy outbox entries are drained.

## 4. Writing to the outbox in the same transaction as business data

Example ticket-creation service using Spring Data JPA. The ticket and outbox event are persisted in the same database transaction:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketApplicationService {
    private final TicketRepository tickets;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public TicketApplicationService(
            TicketRepository tickets,
            NotificationOutboxRepository outbox,
            ObjectMapper objectMapper) {
        this.tickets = tickets;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Ticket createTicket(CreateTicketCommand command) {
        Ticket ticket = tickets.save(Ticket.open(
                command.title(), command.priority(), command.assigneeId()));

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ticket_id", ticket.getId());
        payload.put("title", ticket.getTitle());
        payload.put("priority", ticket.getPriority().name());
        payload.put("status", "OPEN");
        if (ticket.getAssigneeId() != null) {
            payload.put("assignee_id", ticket.getAssigneeId());
        }

        String json;
        try {
            json = objectMapper.writeValueAsString(payload);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException(
                    "Could not serialize notification event", exception);
        }

        outbox.save(NotificationOutbox.pending(
                UUID.randomUUID(),
                "ticket-created:" + ticket.getId(),
                "support-alert",
                "ticket_created",
                1,
                json));

        return ticket;
    }
}
```

`Ticket`, `TicketRepository`, `CreateTicketCommand`, and `NotificationOutboxRepository` are illustrative application types. The decisive requirement is that both repositories share the same datasource and transaction manager. If the outbox resides in a separate database or writes in an independent transaction, the atomicity of the pattern is lost.

If payload serialization fails, throw a runtime exception so the transaction rolls back both the ticket and the outbox record. Do not catch serialization errors and commit the ticket without a notification unless business requirements explicitly allow dropping notifications.

Do not call Slack inside this `@Transactional` method. The transaction only writes business data and the outbox record, then commits. The worker reads the outbox after commit and calls Slack outside any transaction.

## 5. Outbox states and state transitions

A clear state model helps workers and operators know where each delivery stands:

| Status | Meaning | Next action |
|---|---|---|
| `PENDING` | Committed, not yet claimed by a worker | Eligible to claim when due |
| `PROCESSING` | Worker holds a processing lease | Await result or lease expiration |
| `RETRY` | Previous attempt failed transiently | Wait for `next_attempt_at` |
| `SENT` | Slack confirmed the message was posted | Do not resend |
| `DEAD` | Exhausted attempts or unrecoverable error | Await operator intervention |
| `UNKNOWN` | Uncertain whether Slack received the message | Reconcile before deciding to resend |

Common state transitions:

```text
PENDING ----claim----> PROCESSING ----ok:true----> SENT
                           |
                           +----HTTP 429---------> RETRY
                           |
                           +----permanent error--> DEAD
                           |
                           +----timeout/5xx------> UNKNOWN

RETRY ------claim----> PROCESSING
PROCESSING --lease expired--> PROCESSING (new claim token)
UNKNOWN ----reconcile found message-------------> SENT
UNKNOWN ----reconcile confirms absent------------> RETRY or PENDING
```

Do not automatically transition every `UNKNOWN` to `RETRY`. A timeout can happen after Slack has created the message but before the application receives the response. Resending immediately risks creating duplicates.

`attempt_count` can be incremented when a worker claims a job or when it actually initiates the request; choose one consistent definition. In the schema example, it represents the number of times a worker has claimed the row for processing. If a worker crashes before sending the request, the count still increments; that is reasonable for capping total processing attempts, though lease durations and alerts should prevent jobs from landing in `DEAD` solely due to repeated pre-call worker crashes.

## 6. Claiming work safely with multiple workers

If two workers both read `PENDING`, both could send the same notification. An atomic claim operation is needed so each delivery has only one owning worker at a time.

In PostgreSQL, `FOR UPDATE SKIP LOCKED` is a common way for multiple workers to pick distinct rows. Example batch claim:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE attempt_count < max_attempts
      AND (
          (status IN ('PENDING', 'RETRY') AND next_attempt_at <= now())
          OR
          (status = 'PROCESSING' AND locked_until < now())
      )
    ORDER BY next_attempt_at, created_at
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE notification_outbox AS o
SET status = 'PROCESSING',
    attempt_count = o.attempt_count + 1,
    lock_token = gen_random_uuid(),
    locked_until = now() + interval '60 seconds',
    updated_at = now()
FROM candidates AS c
WHERE o.id = c.id
RETURNING o.*;
```

This SQL targets PostgreSQL. `SKIP LOCKED` allows other workers to skip locked rows instead of waiting; `lock_token` acts as a fencing token so only the worker owning the current claim can update the result. For other databases, use the equivalent claim/lease mechanism and verify statement atomicity.

The claim must happen in a short transaction: select and update rows, read the required snapshot, then commit. After committing, the worker calls Slack. Never keep row locks or database transactions open while waiting on HTTP. When persisting the result, the worker must verify that `id`, `status`, and `lock_token` still match its claim.

Example conditional success update:

```sql
UPDATE notification_outbox
SET status = 'SENT',
    slack_channel_id = :channel_id,
    slack_message_ts = :message_ts,
    sent_at = now(),
    locked_until = NULL,
    lock_token = NULL,
    updated_at = now()
WHERE id = :id
  AND status = 'PROCESSING'
  AND lock_token = :claim_token;
```

If 0 rows are updated, the worker no longer owns the current claim. The lease may have expired and another worker reclaimed it. The old worker must not overwrite the newer state.

Example conditional retry update:

```sql
UPDATE notification_outbox
SET status = 'RETRY',
    next_attempt_at = :next_attempt_at,
    last_error_code = :error_code,
    last_http_status = :http_status,
    locked_until = NULL,
    lock_token = NULL,
    updated_at = now()
WHERE id = :id
  AND status = 'PROCESSING'
  AND lock_token = :claim_token;
```

Similarly, on unrecoverable errors, update to `DEAD` and record the error code conditioned on `lock_token`. When the outcome is uncertain, transition to `UNKNOWN` and release the lease; only a reconciliation process should transition that row to `SENT` or `RETRY` once evidence is obtained. Every result-update query must inspect the affected row count.

The lease must exceed normal processing time yet remain bounded. If a request could take longer than the lease, the worker needs conditional lease renewal using `lock_token`, or an HTTP timeout shorter than the lease. Setting the lease too short causes two workers to process the same job; setting it too long delays recovery of abandoned jobs.

## 7. Publisher sends to Slack outside transactions

The publisher can run on a schedule via `@Scheduled` or be triggered by a dedicated polling loop. It calls a claim bean to acquire claimed records in a short transaction, then processes each record outside any transaction.

Example worker skeleton:

```java
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class SlackOutboxPublisher {
    private final OutboxClaimService claims;
    private final OutboxDeliveryProcessor processor;

    public SlackOutboxPublisher(
            OutboxClaimService claims,
            OutboxDeliveryProcessor processor) {
        this.claims = claims;
        this.processor = processor;
    }

    @Scheduled(fixedDelayString = "${slack.outbox.poll-delay:1000}")
    public void publishBatch() {
        List<ClaimedOutboxMessage> batch = claims.claimBatch(50);
        for (ClaimedOutboxMessage message : batch) {
            processor.deliver(message);
        }
    }
}
```

A Spring application must enable scheduling with `@EnableScheduling` on a configuration class when using `@Scheduled`. In multi-replica deployments, every instance can run the poller; the database claim mechanism is the primary safeguard rather than assuming only one scheduler runs.

`claimBatch` should live in a separate Spring bean annotated with `@Transactional` so the transaction proxy is applied when invoked by the publisher. `processor.deliver` calls Slack without a surrounding database transaction. To increase throughput, records can be processed concurrently with bounded parallelism; do not spawn unbounded futures for every row in the table.

Processing flow for a single record:

1. Read payload snapshot, event type, destination key, and claim token.
2. Validate schema version and data required to build the message.
3. Resolve the destination key to an approved conversation ID.
4. Build the Slack request and call `chat.postMessage`.
5. Inspect `ok`, `channel`, `ts`, and HTTP response.
6. Run another short transaction to update `SENT`, `RETRY`, `DEAD`, or `UNKNOWN`, conditioned on the claim token still being valid.

Do not let the worker select arbitrary channels from untrusted payloads. Route keys must be mapped via configuration and policy. If a route does not exist or the bot loses membership, record a configuration/permission error and preserve audience scope; never fall back to a public channel.

## 8. Classifying Slack outcomes

The worker must distinguish retryable errors, permanent errors, and unknown outcomes. Examples:

| Outcome | Outbox handling |
|---|---|
| `ok: true` with `ts` | `SENT`; save channel ID and timestamp |
| `missing_scope` | `DEAD` or awaiting permission fix; do not retry continuously |
| `not_in_channel` | Wait for bot invitation or membership fix; do not alter destination |
| `channel_not_found` | Verify route and workspace; do not retry blindly |
| `invalid_auth` | Stop sending and fix secret/token; never log tokens |
| HTTP 429 | `RETRY`; use `Retry-After` to set `next_attempt_at` |
| Network error/timeout | `UNKNOWN`; reconcile before replaying |
| HTTP 5xx | Usually treated as uncertain outcome requiring reconciliation, especially for `chat.postMessage` |
| Invalid payload | `DEAD` or data error; fix event/schema before replaying |

Slack may return HTTP 200 with `ok: false`; the worker must inspect the response body. Conversely, HTTP 429 is an HTTP status and typically includes `Retry-After`. If using the async Slack Java SDK, understand that the SDK may automatically retry 429s by default; do not layer blind retries on top. With a synchronous client, read the HTTP response/exception and reschedule according to the header.

Backoff for other transient errors can use exponential delay with jitter and a maximum attempt cap. However, for `chat.postMessage`, a timeout or 5xx may occur after Slack has accepted the message; do not treat those identically to confirmed unsent errors. Use the `UNKNOWN` state and route them to reconciliation.

## 9. Why doesn't an outbox guarantee exactly-once delivery to Slack?

Transactional outbox guarantees that the delivery intent is not lost when the business transaction commits. The worker can resend a delivery if the outcome has not been recorded. This is an at-least-once mechanism: an event will be attempted at least once per policy, but may produce multiple messages if an earlier attempt succeeded without the application knowing.

A typical scenario:

1. Worker claims the outbox row.
2. Worker calls `chat.postMessage`.
3. Slack posts the message and returns `ok:true` with `ts`.
4. The application crashes before updating the row to `SENT`.
5. The lease expires; another worker claims the row and sends the message again.

Slack does not provide a universal idempotency key for all `chat.postMessage` calls to automatically deduplicate messages. Nor can a database transaction roll back a Slack message already posted. Therefore, transactional outbox should not be described as exactly-once delivery.

Measures to reduce duplicates:

- Place a stable `event_id` in metadata or message text to enable reconciliation.
- Put a unique constraint on `(event_id, destination_key)` to prevent creating two delivery rows for the same event/destination.
- Use claim tokens and leases to prevent two workers from processing the same row concurrently.
- Persist `channel` and `ts` immediately upon receiving a successful response.
- For `UNKNOWN` states, check message history or follow operational procedures before resending.
- When acceptable to the business, post updates as thread replies once the original message is located rather than posting another standalone alert.

Including `event_id` in metadata or text only provides a correlation key; it does not stop Slack from accepting two requests. To reconcile via `conversations.history`, the bot needs appropriate history scopes and conversation access. If read permission is unavailable, escalate `UNKNOWN` rows to authorized operational handling.

## 10. Retries, backoff, and dead-lettering

Not all errors should be retried. The outbox worker must classify the cause and persist the next attempt time:

- **HTTP 429:** read `Retry-After` and set `next_attempt_at` no earlier than Slack requests.
- **Transient errors before request delivery:** retry with jittered backoff and an attempt cap.
- **`missing_scope`, `invalid_auth`, bad channel ID:** wait for permission/configuration repair; do not retry continuously.
- **`not_in_channel`:** invite the bot to the right channel; keep the same destination key.
- **Timeout or HTTP 5xx after calling `chat.postMessage`:** set `UNKNOWN` for reconciliation, because Slack may have processed it.
- **Invalid payload:** move to `DEAD` or a data-repair state.

Example capped backoff formula:

```text
delay = min(max_delay, base_delay * 2^(attempt_count - 1)) + jitter
next_attempt_at = now + delay
```

This formula applies to transient errors that the application decides are safe to retry. For HTTP 429, Slack's `Retry-After` is the mandatory minimum wait; never substitute a shorter backoff. `max_attempts` and `max_delay` should be configured according to notification criticality and operational capacity.

When attempts are exhausted, transition the row to `DEAD`, save the last error code, and emit an operational metric/alert. Dead-lettering does not mean the event is deleted; it allows authorized operators to inspect, fix configuration or payload, and perform a controlled replay. When replaying, keep the original `event_id` while recording the replay attempt and reason for traceability.

## 11. Ensuring payload and routing stability

An outbox record may be processed seconds or minutes after the transaction commits. During that interval, business data may change. Decide whether the publisher uses the snapshot captured at event time or re-reads the latest state.

For "ticket created" notifications, a snapshot is usually appropriate because it describes an event that happened. For "who is the ticket currently assigned to" notifications, re-reading current data before sending may be necessary to avoid DMing the previous assignee. If re-reading, preserve the `event_id` and event type so original semantics are not lost.

Principles:

- Store an immutable payload with `schema_version`.
- Store only fields needed to render the notification.
- Never store secrets, tokens, webhook URLs, or unnecessary personal data.
- Store `destination_key` and route versioning rules if configuration change tracking is needed.
- Never pass channel names instead of conversation IDs when calling Slack.
- Verify the bot has permission to post to the conversation at send time.
- If delivery to the selected target fails, report an error; never auto-divert to a broader destination.

When one event must go to multiple places, create a separate delivery record per destination. This lets the support channel succeed while the on-call DM retries; never mark the whole event successful just because one target received it.

## 12. Monitoring and operating the outbox

The outbox is a database-backed queue, so both worker health and table backlog must be monitored.

Metrics to observe:

- Count of waiting `PENDING` and `RETRY` rows.
- Age of the oldest unsent row.
- Count of `PROCESSING` rows with expired leases.
- Count of `UNKNOWN` rows awaiting reconciliation.
- Count of `DEAD` rows and common errors.
- Rates of Slack 429s, permission errors, and network errors.
- Time from event creation to successful delivery.
- Average retry count and number of reclaimed leases.

Do not use `event_id`, email, or user ID as high-cardinality metric labels. Use bounded labels such as `destination_key`, `status`, controlled `event_type`, and `error_category`; per-event details belong in logs or the delivery table.

Maintain a cleanup or archival policy for `SENT` rows after an appropriate retention period. Before purging, ensure reconciliation and audit data are retained per requirements. Do not delete `UNKNOWN` or `DEAD` rows just to shrink table size without an operational resolution process.

## 13. Testing transactional outbox

The most important check is verifying atomicity between business data and the outbox.

| Scenario | Expected outcome |
|---|---|
| Ticket creation and outbox insert succeed in same transaction | Both ticket and outbox row commit |
| Outbox insert fails | Transaction rolls back ticket as well |
| Ticket validation fails before commit | Neither ticket nor outbox row exists |
| Transaction rolls back | Worker never sees uncommitted events |
| Two workers claim concurrently | Each row is owned by at most one worker at a time |
| Worker crashes after claiming | Lease expires and row can be reclaimed |
| Slack returns `ok:true` | Row transitions to `SENT` with `channel`/`ts` saved |
| Slack returns HTTP 429 | Row transitions to `RETRY` per `Retry-After` |
| Slack returns `missing_scope` | Row does not retry infinitely; waits for permission fix or moves to `DEAD` |
| Timeout after Slack may have posted message | Row transitions to `UNKNOWN` and enters reconciliation |
| Old worker completes after lease was reassigned | Old claim token cannot overwrite newer worker's result |
| Attempts exhausted | Row moves to `DEAD` with last error details |

Integration tests should use a real database or Testcontainers to verify transactions and `SKIP LOCKED` on the actual database engine. Mocking repositories is insufficient to prove two workers cannot claim the same row. The Slack API should be simulated with an HTTP mock server for `ok:true`, `ok:false`, 429, 5xx, and timeout responses; reserve test workspaces for a small set of end-to-end checks.

One critical crash test: simulate Slack returning success while the worker halts before updating the row. After the lease expires, the system must properly reflect redelivery risk and route the job through reconciliation. This test proves the design does not claim exactly-once delivery where none can be guaranteed.

## 14. Complete flow example for a support alert

When a user creates ticket `SUP-2041`, `TicketApplicationService` saves the ticket and outbox row in the same transaction. If the transaction commits, the publisher observes the `ticket_created` event; if the transaction rolls back, no message is sent.

The worker claims the row using `FOR UPDATE SKIP LOCKED`, sets a lease and `lock_token`, and commits. Next, the worker resolves `support-alert` to the configured conversation ID and calls `chat.postMessage` using a bot token with `chat:write`. If Slack returns `ok:true`, the worker saves the channel ID, `ts`, send timestamp, and transitions the row to `SENT` via a conditional update matching the claim token.

If Slack returns HTTP 429, the worker reads `Retry-After` and sets `RETRY` status and `next_attempt_at`. If the bot is not in the private channel, the worker records a permission error and moves the row to a configuration-fix state or `DEAD`; it never sends the ticket to a public channel. If the request times out after Slack might have processed it, the worker transitions the row to `UNKNOWN`; a reconciliation process searches for the message by `event_id` or escalates to operators before deciding to resend.

When the ticket is updated, the application creates a new event with its own ID. To chain updates onto the prior message in a thread, the payload can carry references to the saved original conversation ID and timestamp. The new delivery record is still managed independently; an error delivering an update does not corrupt the status of the original message.

## References

- [Transactional Outbox pattern — microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)
- [Spring Framework: Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [PostgreSQL: SELECT and `SKIP LOCKED`](https://www.postgresql.org/docs/current/sql-select.html)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)

## Conclusion

The transactional outbox persists notification events in the same transaction as business changes, ensuring the application never loses delivery intent when the database commits while Slack is temporarily unavailable. The publisher claims rows in a short transaction, calls Slack outside transactions, and saves outcomes using a claim token so concurrent workers cannot overwrite each other. This design typically provides at-least-once delivery; timeouts or crashes after Slack posts a message can still cause duplicates upon retry. Classify `SENT`, `RETRY`, `DEAD`, and `UNKNOWN`, respect `Retry-After`, reconcile uncertain outcomes, and monitor the outbox as a real operational queue.

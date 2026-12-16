# Event ID, Retry Headers, and Duplicate Event Handling

Slack's Events API may resend the same event if the application does not acknowledge receipt on time or returns an error. An event can therefore arrive at the endpoint multiple times, even though it represents a single change that occurred once in the workspace. If every delivery triggers business logic, the application may send multiple Slack messages, create duplicate tickets, or perform repeated data updates.

To handle this properly, use `event_id` as the event identification key, save the event into an inbox with a unique constraint before ACKing, and make business processing idempotent. The `x-slack-retry-num` and `x-slack-retry-reason` headers indicate which retry attempt Slack is sending and why the previous attempt failed; they are useful for diagnostics but do not replace the event ID. With Socket Mode, `envelope_id` is used to ACK an envelope, while `event_id` inside the payload remains the event deduplication key.

In the `SUPPORT_NOTIFICATION_SLACK` module, this workflow keeps Java/Spring ingestion via Events API or Socket Mode stable, prevents repeated business execution during Slack retries, and preserves the information needed to monitor and recover failed events.

## 1. Why Can Slack Send the Same Event Multiple Times?

With an HTTP Request URL, Slack requires the application to respond with HTTP 2xx within three seconds. If the endpoint fails to respond in time, returns an error, or Slack cannot connect, Slack treats that delivery as failed and may retry. Common reasons:

- The endpoint runs long business logic synchronously.
- The database, queue, or internal service is slow.
- The application returns HTTP 4xx/5xx.
- DNS, TLS, or network issues prevent Slack from connecting.
- The server receives the request, but the response is lost in transit.
- A pod restarts or is terminated mid-processing.

For example, a member posts a message in a channel. Slack sends the event to the application. The application starts calling an analytics service that takes eight seconds. Slack does not receive HTTP 2xx within three seconds and resends the event. If the first attempt keeps running, two requests may execute the same business operation concurrently.

This is why the event-receiving endpoint should ACK quickly after durably persisting the data to be processed. Time-consuming work is handed off to a background worker.

## 2. `event_id` Identifies an Event, Not a Single Delivery

In an `event_callback` payload, Slack provides several outer-level fields:

| Field | Meaning | Used For |
|---|---|---|
| `event_id` | Unique identifier of a specific event; Slack describes it as unique across all workspaces | Deduplication and idempotency |
| `event_time` | Time the event was dispatched, in Unix epoch seconds | Observing latency and approximate ordering |
| `event_context` | Context used to look up authorizations visible to the event | Handling authorization context |
| `team_id` | Related workspace, if present | Data partitioning and routing |
| `api_app_id` | Slack app receiving the event | Identifying integration configuration |

`event_id` remains unchanged when Slack retries the same event. Therefore, receiving two requests with the same `event_id` represents two deliveries of the same event, and only one is allowed to produce business side effects.

Abbreviated example:

~~~json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev123ABC456",
  "event_time": 1797142800,
  "event": {
    "type": "message",
    "channel": "C0123456789",
    "user": "U0123456789",
    "text": "Deploy completed",
    "ts": "1797142800.000100"
  }
}
~~~

This is an illustrative payload. Do not use `event.ts`, `event_time`, or `event_context` instead of `event_id` for deduplication:

- `event.ts` is usually the timestamp of a message or business object, not the event delivery key.
- `event_time` is the dispatch timestamp, not a unique ID.
- `event_context` describes the authorization context, not an individual event.
- `event_id` is the stable key for that event callback.

Slack describes `event_id` as unique across all workspaces. For a database serving multiple Slack apps, you can define a unique constraint on (`api_app_id`, `event_id`) to scope integrations and avoid mixing data across apps. If a database only stores events for a single app, `event_id` alone also suffices per Slack's contract.

Do not construct keys by concatenating message text, user ID, channel ID, and timestamp. Two valid events can have identical text while still being distinct actions; conversely, a retried event has identical content and must be recognized by its original ID.

## 3. HTTP Events API Retry Headers

When Slack retries an event to a Request URL, the request may include two headers:

| Header | Example | Meaning |
|---|---|---|
| `x-slack-retry-num` | `1`, `2`, `3` | Retry sequence number |
| `x-slack-retry-reason` | `http_timeout` | Reason Slack retried |

Published `x-slack-retry-reason` values include:

| Value | Meaning |
|---|---|
| `http_timeout` | Endpoint took longer than three seconds to respond on the previous delivery |
| `too_many_redirects` | Slack encountered more redirects than allowed |
| `connection_failed` | Slack could not connect to the endpoint, e.g., unreachable DNS or host |
| `ssl_error` | Slack could not verify the SSL/TLS certificate |
| `http_error` | Endpoint returned an HTTP status outside the accepted 2xx group |
| `unknown_error` | A delivery error not belonging to the categorized groups |

Slack's typical retry schedule is described as follows:

1. The first retry is sent almost immediately.
2. The second retry is sent after about one minute.
3. The third and final retry is sent after about five minutes.

`x-slack-retry-num` takes values `1`, `2`, and `3` respectively. This is the number of times Slack has retried the event, not the application's internal processing attempt count.

Retry headers answer the question "why was this request resent?". They do not answer "has this event already been processed?". Only `event_id` combined with the application's inbox state answers the second question.

Do not write logic like `if retry-num > 0 then skip`. If the initial delivery was lost before the application saved the event, the retry may be the first time the application actually sees it. Conversely, a request without retry headers may still be a duplicate due to internal replay or a proxy layer.

## 4. ACK Within Three Seconds and Save Events Before Confirming

An HTTP endpoint should perform the following minimal steps:

1. Read the raw request body and verify the Slack signature.
2. Parse the envelope minimally to identify the payload type and `event_id`.
3. Write the event to a durable inbox using an idempotent insert operation.
4. Write an outbox/job record so a worker can process it after commit.
5. Return HTTP 200 as soon as possible.

Do not call the Slack Web API, send emails, download files, or run heavy business logic before ACKing. Those tasks can be performed afterward by the worker.

This ordering matters. If the application returns 200 before the event is durably saved, the process may crash right after ACK and Slack will not retry because it received confirmation. The event can then be lost from the system.

If the database or durable queue cannot accept the event, do not return a fake 200. Return an appropriate error so Slack can retry according to its policy. Ensure requests are still verified and handled within the three-second time limit.

### Verifying Requests Before Deduplication

In HTTP mode, verify `X-Slack-Signature` using the Signing Secret on the raw body and `X-Slack-Request-Timestamp` before saving the event. Do not trust `event_id` or retry headers from an unauthenticated request.

Slack signatures use HMAC SHA-256 with a base string of the form `v0:{timestamp}:{raw_body}`. Validate the timestamp to limit replay of old requests and compare signatures in constant time. Do not parse and re-serialize JSON before verification because the body bytes may change.

Socket Mode uses a WebSocket connection already authenticated with an app-level token and does not require HTTP signature verification per envelope. Nevertheless, the application must still validate payload structure and enforce data access controls per workspace/installation.

## 5. Designing the Inbox Table with a Unique Constraint

Do not use a "SELECT to check if `event_id` exists, then INSERT if not" workflow. Two concurrent requests can both SELECT, see no row, and both run business logic. That is a race condition.

Let the database enforce uniqueness via a unique constraint:

~~~sql
CREATE TABLE slack_event_inbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    api_app_id VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    team_id VARCHAR(80),
    event_type VARCHAR(120) NOT NULL,
    event_time BIGINT,
    retry_num INTEGER,
    retry_reason VARCHAR(80),
    payload_hash VARCHAR(64) NOT NULL,
    payload_json JSONB NOT NULL,
    status VARCHAR(24) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    UNIQUE (api_app_id, event_id)
);

CREATE INDEX idx_slack_event_inbox_pending
    ON slack_event_inbox (status, received_at);
~~~

`payload_hash` can be the SHA-256 of the raw body to detect cases where the same event ID has different payloads. `payload_json` contains the data to process; apply appropriate retention, access control, and data protection policies.

When receiving a request, perform a conflict-safe insert:

~~~sql
INSERT INTO slack_event_inbox (
    api_app_id,
    event_id,
    team_id,
    event_type,
    event_time,
    retry_num,
    retry_reason,
    payload_hash,
    payload_json,
    status,
    received_at
)
VALUES (
    :api_app_id,
    :event_id,
    :team_id,
    :event_type,
    :event_time,
    :retry_num,
    :retry_reason,
    :payload_hash,
    CAST(:payload_json AS JSONB),
    'RECEIVED',
    CURRENT_TIMESTAMP
)
ON CONFLICT (api_app_id, event_id) DO NOTHING
RETURNING id;
~~~

If the insert returns an ID, this is the first time the inbox has received the event within the app's scope; the application can create an outbox record in the same transaction. If no row is returned, the event already exists and the current request is a duplicate. Do not create an outbox record or run business logic again.

For databases other than PostgreSQL, use equivalent upsert/ignore syntax. What is mandatory is that the unique constraint is enforced in the database, not merely checked in Java.

## 6. Transactional Inbox and Outbox

To prevent the case where the inbox is written but the processing job is never enqueued, write the inbox and outbox within the same database transaction:

~~~sql
CREATE TABLE slack_event_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inbox_id BIGINT NOT NULL REFERENCES slack_event_inbox(id),
    message_type VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (inbox_id, message_type)
);
~~~

Event ingestion flow:

~~~mermaid
sequenceDiagram
    participant Slack
    participant API as Spring endpoint
    participant DB as Database
    participant Worker as Event worker
    participant Biz as Business service

    Slack->>API: event_callback + event_id
    API->>API: Verify signature and parse
    API->>DB: Insert inbox by unique event_id
    alt New event
        API->>DB: Insert outbox in same transaction
    else Duplicate event
        DB-->>API: Unique conflict, existing event
    end
    DB-->>API: Commit
    API-->>Slack: HTTP 200 OK
    Worker->>DB: Claim pending outbox
    Worker->>Biz: Process event idempotently
    Worker->>DB: Mark inbox/outbox processed
~~~

A publisher can read from the outbox and push messages to a broker. If publishing succeeds but the publisher crashes before marking `PUBLISHED`, it may publish again. Thus, downstream workers still need idempotency based on inbox/event ID. The outbox guarantees no work is lost between the event-ingestion transaction and job dispatch; it does not automatically create exactly-once delivery across all systems.

For small systems, workers can poll the `RECEIVED` inbox directly instead of using a broker. Either way, only mark `PROCESSED` after the necessary business changes have committed.

## 7. Spring Boot Example: Receiving HTTP Events and ACKing Fast

The controller example below illustrates the HTTP boundary. `SlackSignatureVerifier` and `SlackEventInboxService` are internal application components:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventInboxService inboxService;
    private final ObjectMapper objectMapper;

    public SlackEventsController(
            SlackSignatureVerifier signatureVerifier,
            SlackEventInboxService inboxService,
            ObjectMapper objectMapper) {
        this.signatureVerifier = signatureVerifier;
        this.inboxService = inboxService;
        this.objectMapper = objectMapper;
    }

    @PostMapping(
            path = "/events",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<?> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader(value = "X-Slack-Retry-Num", required = false)
                    String retryNum,
            @RequestHeader(value = "X-Slack-Retry-Reason", required = false)
                    String retryReason) throws IOException {

        if (!signatureVerifier.isValid(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode root = objectMapper.readTree(rawBody);
        String payloadType = root.path("type").asText();

        if ("url_verification".equals(payloadType)) {
            return ResponseEntity.ok(Map.of(
                    "challenge",
                    root.path("challenge").asText()));
        }

        if (!"event_callback".equals(payloadType)) {
            return ResponseEntity.ok().build();
        }

        String eventId = root.path("event_id").asText();
        if (eventId.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        String appId = root.path("api_app_id").asText();
        String teamId = root.path("team_id").asText();
        String eventType = root.path("event").path("type").asText();
        long eventTime = root.path("event_time").asLong();

        inboxService.accept(
                appId,
                eventId,
                teamId,
                eventType,
                eventTime,
                retryNum,
                retryReason,
                rawBody);

        return ResponseEntity.ok().build();
    }
}
~~~

The controller does not call business handlers directly. `inboxService.accept` should be a `@Transactional` method: insert into the inbox using the unique key and only insert into the outbox if the event is new. If transaction commit fails, the exception translates to HTTP 5xx so Slack can retry. If the event already exists, the service finishes normally and the controller returns 200.

In production code, handle control payloads like `url_verification` separately, enforce body size limits, validate `api_app_id`, check subscribed event types, and guard against parse errors. Never return stack traces or payload contents in the response.

## 8. Event Ingestion Service: Creating Outbox Entries Only for New Events

A repository interface can return the insert result:

~~~java
public interface SlackEventInboxRepository {
    Optional<Long> insertIfAbsent(
            SlackEventRecord event);
}

@Service
public class SlackEventInboxService {
    private final SlackEventInboxRepository inbox;
    private final SlackEventOutboxRepository outbox;
    private final PayloadHasher payloadHasher;

    public SlackEventInboxService(
            SlackEventInboxRepository inbox,
            SlackEventOutboxRepository outbox,
            PayloadHasher payloadHasher) {
        this.inbox = inbox;
        this.outbox = outbox;
        this.payloadHasher = payloadHasher;
    }

    @Transactional
    public void accept(
            String appId,
            String eventId,
            String teamId,
            String eventType,
            long eventTime,
            String retryNum,
            String retryReason,
            byte[] rawBody) {

        SlackEventRecord event = SlackEventRecord.from(
                appId,
                eventId,
                teamId,
                eventType,
                eventTime,
                retryNum,
                retryReason,
                payloadHasher.sha256(rawBody),
                rawBody);

        Optional<Long> insertedId = inbox.insertIfAbsent(event);

        if (insertedId.isPresent()) {
            outbox.insertIfAbsent(insertedId.get(), "PROCESS_SLACK_EVENT");
        }
    }
}
~~~

This illustrates transaction boundaries; record types, JSON mapping, and insert statements must be implemented for the actual database. The unique constraint remains the primary race-prevention mechanism. Do not use `synchronized` in the service to replace a unique key because different pods do not share a monitor.

If an event ID already exists but `payload_hash` differs, do not process the second payload as a new event. Record a safe diagnostic anomaly, keep the original event, and investigate. A stable event ID whose payload changes unexpectedly may indicate a parser bug, mis-scoped data, or an integration issue.

## 9. Workers Must Be Idempotent at the Business Layer

Inbox deduplication only guarantees that one event ID creates one inbox record. It does not by itself guarantee that every side effect of the business handler occurs only once.

For example, a handler receives a `message.channels` event and creates a ticket:

- If the worker creates the ticket and then crashes before marking the inbox `PROCESSED`, the worker will run again.
- If the second run has no unique key for the source ticket, it may create a second ticket.
- If the handler sends `chat.postMessage` and crashes before saving the result, a retry may post a duplicate message.

Therefore, each side effect needs its own idempotency key:

| Side Effect | Suggested Idempotency Key |
|---|---|
| Create ticket from event | (`event_id`, `action_type`) |
| Write audit record | (`event_id`, `audit_kind`) |
| Create notification delivery | (`event_id`, `destination_key`, `notification_type`) |
| Update domain state | `event_id` with version/transition guard |
| Send message to Slack | Internal delivery ID and `UNKNOWN` outcome handling workflow |

If the handler only updates the database, you can write domain changes and mark the inbox processed in the same transaction. If the handler calls an external provider such as Slack, email, or a ticketing system, you cannot combine that side effect into the database transaction; create a separate outbox/delivery record and handle undetermined states.

Idempotency is a property of the business action. `event_id` is a good input for constructing keys, but each action type may need a sub-key to allow the same event to trigger multiple distinct valid effects.

## 10. Do Not Use Retry Headers as Deduplication Keys

A common mistake:

~~~java
if (retryNum != null) {
    return; // Ignore all retry requests
}
~~~

This can drop events. Slack may retry because the previous attempt timed out before writing to the inbox; the retry request is then the first opportunity for the application to persist the event durably.

The right approach:

1. Verify the request.
2. Extract `event_id`.
3. Attempt to insert into the inbox by the unique key.
4. If new, create the outbox entry.
5. If it already exists, do not re-run business logic.
6. Store the retry number/reason as delivery metadata for observability.

Retry headers help measure endpoint health. For example, if most requests have `x-slack-retry-reason=http_timeout`, the endpoint or inbox write step is exceeding the three-second threshold. If the reason is `connection_failed` or `ssl_error`, investigate DNS, firewall, certificates, and endpoint reachability.

Do not use `retry_num` as the worker's `attempt_no`. Slack retrying delivery to the endpoint and the worker retrying internal processing are two independent sequences and may not share the same attempt counts.

## 11. How to ACK Duplicate Events?

If the event ID is already in the inbox and the prior transaction committed, return HTTP 200. Slack only needs to know the application received the event; there is no need to reprocess an already persisted event.

Cases:

| Scenario | Endpoint Action |
|---|---|
| New event, inbox + outbox insert commits successfully | HTTP 200 |
| Event already exists, inbox already saved | HTTP 200, do not create a new outbox entry |
| Database unavailable, cannot save new event | HTTP 5xx so Slack can retry |
| Invalid signature | Reject request, do not write inbox |
| Valid `url_verification` payload | Return challenge per handshake |
| Valid payload but unhandled event type | ACK per policy and log ignored event type |
| Missing event ID in an invalid `event_callback` | Do not fabricate a dedup key; log diagnostic and handle per payload error policy |

Do not return 500 just because a downstream business handler is failing if the inbox/outbox already committed safely. If you return 500, Slack will resend the event even though the application already received it; deduplication still prevents repeated side effects, but it creates unnecessary traffic and retries.

Slack supports sending the `x-slack-no-retry: 1` response header alongside a non-200 response to ask Slack not to redeliver that specific event. Only use it when the application intentionally decides to drop an event with a clear operational rationale. Do not use this header to mask database errors or transient processing failures.

## 12. Socket Mode: Distinguishing `envelope_id` and `event_id`

Socket Mode delivers events over WebSocket instead of an HTTP Request URL. An envelope typically has the structure:

~~~json
{
  "type": "events_api",
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "api_app_id": "A0123456789",
    "event_id": "Ev123ABC456",
    "event": {
      "type": "message",
      "channel": "C0123456789",
      "text": "Deploy completed"
    }
  }
}
~~~

The two IDs serve different purposes:

- `envelope_id`: identifies the current envelope on Socket Mode and is used in the ACK sent back over WebSocket.
- `event_id`: identifies the Events API event inside the payload and is used for business deduplication.

A Socket Mode ACK must contain the exact `envelope_id` received:

~~~java
SocketModeResponse ack = AckResponse.builder()
        .envelopeId(envelope.getEnvelopeId())
        .build();

client.sendSocketModeResponse(ack);
~~~

This example uses Java Slack SDK primitives; exact imports and type names depend on the SDK version. With Socket Mode, ACK within three seconds. If the application does substantial work, persist the event to the inbox/outbox first, then ACK, and let workers process afterward.

Do not use `envelope_id` as the unique key for the inbox. It belongs to the transport protocol; an event may be wrapped in a different envelope when redelivered. The business key remains `payload.event_id`.

Socket Mode can have multiple active WebSocket connections simultaneously and Slack can deliver payloads over any connection. Therefore, if multiple instances connect, the inbox and unique constraint must live in a shared database or store. An in-memory map per pod is not enough to prevent cluster-wide duplicates.

## 13. Retries and Reconnects in Socket Mode

Socket Mode does not use Request URL HTTP status responses to ACK; the application sends a response envelope over WebSocket. If not ACKed, Slack may consider the delivery failed and retry per the Events API mechanism.

Some SDKs expose Socket Mode retry metadata in fields such as `retry_attempt` and `retry_reason`; adapters can translate them into metadata equivalent to HTTP retry headers. Exact accessors depend on the SDK and version used. When metadata is present, store it for diagnostics. If absent, deduplication must still work via the event ID.

When the WebSocket disconnects or a refresh is requested:

- Reconnect using a new URL obtained via `apps.connections.open` per SDK guidance.
- Do not assume only one connection will receive a given event type.
- ACK received envelopes within the required time.
- Persist events before ACKing if you need to ensure workers can process after a restart.
- Use a shared inbox to prevent two connections or two pods from processing the same event.
- Track reconnect counts and disconnect durations.

A reconnect is not a retry of a business event. It is transport recovery. When Slack redelivers events after a connection drop, the same `event_id` must still be deduplicated.

## 14. Delayed Events and Retry Limits

Slack documents three default retries for events not successfully ACKed. The documentation also describes a Delayed Events option under Event Subscriptions: when enabled, Slack may continue hourly delivery attempts for 24 hours after the initial three retries. By default, Slack does not attempt to deliver events delayed by more than two hours; when Delayed Events is enabled, Slack may attempt to deliver delayed events regardless of that delay.

This is a supplementary mechanism on Slack's side, not a replacement for the application's durable inbox:

- Do not assume Delayed Events is enabled for every app.
- Do not delete deduplication records right after the three default retries.
- Retain event ID tombstones long enough to cover the retry window, delayed replay, and internal replays supported by the application.
- If an event is too old for business policy, you can ACK and mark it `IGNORED_EXPIRED` after recording it, rather than executing an outdated action.
- `event_time` can be used to evaluate event age, but never use it as the deduplication key.

The Slack Events API is a best-effort system. Finite retries do not mean exactly-once delivery or guaranteed delivery of every event. Applications need to monitor event gaps and have recovery procedures when business requirements demand it.

## 15. Event Rate Limits and `app_rate_limited`

Slack publishes an event delivery limit of up to 30,000 events per workspace/team, per app in 60 minutes. If an app exceeds this limit, Slack may send an `app_rate_limited` event to notify which workspace and minute were rate-limited.

This is a separate control payload with fields such as `team_id`, `api_app_id`, and `minute_rate_limited`; do not assume it has `event_id` or the `event_callback` structure. Handle it as a separate operational signal, deduplicating by app, workspace, and rate-limited minute if needed.

This is a rate-limit signal for the inbound event stream, distinct from retries of an individual event:

- `x-slack-retry-num` indicates a specific event was retried.
- `app_rate_limited` indicates the app/workspace exceeded the event delivery threshold.
- `Retry-After` in the Web API is an outbound request throttling signal, not how inbound Events API retries work.

When receiving `app_rate_limited`, trim unnecessary subscriptions, clear backlogs, measure throughput, and review event filtering. Subscribe only to events needed for the use case; do not use the Events API to collect every change if the application only needs a small subset of events.

## 16. Ordering and Late-Arriving Events

Deduplicating by event ID does not guarantee event ordering. An older event may arrive after a newer event due to retries, queue backlogs, reconnects, or parallel processing.

If business logic requires ordering:

- Partition workers by workspace + channel, or by business entity.
- Use the object's timestamp/version to reject stale updates overwriting newer data.
- For messages, store `ts` and `thread_ts` as the exact strings Slack provides.
- Do not compare `event_time` as an absolute sequence across all events; it is dispatch time, not domain commit order.
- If an event carries its own business version or sequence, prefer that field.

For example, an older `message_changed` event arriving after a newer one could overwrite newer content if the handler performs an unconditional update. Check the object's version or timestamp before updating. Two events having different event IDs means they are two distinct events, not that they must always be applied in arrival order.

## 17. Storing Payloads and Retry Information Safely

Slack payloads may contain message text, user IDs, channel IDs, file details, or private metadata. Only store fields needed for processing and follow retention policies.

Appropriate data to store:

- `api_app_id`, `event_id`, `team_id`, event type.
- `event_time`, `received_at`, `processed_at`.
- `x-slack-retry-num`, `x-slack-retry-reason` if present.
- Payload hash and processing status.
- Worker correlation ID, attempt count, and sanitized error.

Do not log the Signing Secret, bot token, app-level token, Authorization header, or full payloads if they contain sensitive data. If storing raw JSON for reprocessing, encrypt where needed, restrict read access, and set explicit retention.

Retry headers are input metadata from a verified request. Store the exact values for analysis, but never let them determine access permissions or business action types.

## 18. Testing Deduplication and Retries

Use a real database or Testcontainers to test unique constraints and concurrency. An in-memory fake repository inside a single JVM cannot prove that two pods cannot insert the same event.

| Scenario | Expected Result |
|---|---|
| Receive event for the first time | One inbox record and one outbox record |
| Receive same `event_id` again, retry header = 1 | ACK 200, no second outbox entry created |
| Receive same event concurrently from two requests | Unique constraint permits only one inbox record |
| First request times out before commit | Slack retry can insert event successfully |
| First request commits but response is lost | Retry is deduplicated and ACKed 200 |
| Database unavailable before saving | Do not fake ACK 200; Slack can retry |
| Worker crashes after inbox commit | Another worker picks up from outbox |
| Worker crashes after external side effect but before marking processed | Side effect has its own idempotency/delivery record |
| Same event ID but different payload hash | Do not run second payload; emit anomaly diagnostic |
| HTTP request has invalid signature | Do not save to inbox |
| Request timestamp too old | Reject per anti-replay policy |
| `url_verification` | Return challenge, do not create event inbox entry |
| Socket Mode receives envelope | ACK with `envelope_id`, dedup with `payload.event_id` |
| Out-of-order event arrives | Version/ordering policy prevents stale data overwrite |
| Retry reason is `http_timeout` | Metrics reveal slow endpoint ACK |
| Retry reason is `connection_failed` or `ssl_error` | Investigate infrastructure, DNS, and TLS |
| Delayed Events replays same event | Unique key still prevents duplicate processing |

Test duplicates arriving at different instances as well. Use two independent database connections and a barrier in tests to create a real race; verify that only one transaction creates an outbox entry.

## 19. Implementation Checklist

- [ ] Read `event_id` from the outer layer of `event_callback`.
- [ ] Use `event_id` as the event's idempotency key.
- [ ] Do not use `event.ts`, `event_time`, `event_context`, or retry number instead of event ID.
- [ ] Store `x-slack-retry-num` and `x-slack-retry-reason` as diagnostic metadata.
- [ ] Understand retry reasons: `http_timeout`, `too_many_redirects`, `connection_failed`, `ssl_error`, `http_error`, `unknown_error`.
- [ ] Verify HTTP signatures on the raw body before writing to the inbox.
- [ ] Persist inbox/outbox before ACKing within the three-second limit.
- [ ] Enforce a unique constraint in the database, not just SELECT then INSERT.
- [ ] Committed duplicates are ACKed 200 without re-running side effects.
- [ ] Storage failures before ACK do not return fake 200 responses.
- [ ] Workers execute business logic idempotently with separate internal retries.
- [ ] Outbound side effects have delivery IDs and separate reconciliation mechanisms.
- [ ] Socket Mode ACKs with `envelope_id` but deduplicates with `payload.event_id`.
- [ ] Multiple HTTP instances or Socket Mode connections share a common inbox.
- [ ] Retention aligns with retries and Delayed Events.
- [ ] Metrics exist for duplicates, retry reasons, ACK latency, backlog, and app rate limits.
- [ ] Concurrency, crashes, retries, signatures, Socket Mode, and late events are tested.

`event_id` answers "which event is this?"; retry headers answer "why did Slack resend it?"; inbox/outbox answers "how far has the application persisted and processed it?". When these three concerns are kept separate, a Java/Spring application can ACK fast, handle duplicate events safely, and diagnose both delivery failures and business errors.

## Slack References

- [The Events API](https://docs.slack.dev/apis/events-api/)
- [Using HTTP Request URLs](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Events API guide for the Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/events-api/)

# Acknowledge Early and Offload Long Work to a Durable Queue

Slack's Events API and Socket Mode require the application to confirm receipt of an event within a short window, typically 3 seconds. Meanwhile, business processing may need to query databases, call multiple internal services, generate reports, or send additional Slack notifications; these steps can take seconds or minutes. Holding Slack's request open until all business logic completes causes the application to exceed the deadline, triggering Slack retries and duplicate processing.

The right design is to authenticate the event, persist the work to a durable queue, and ACK Slack immediately once persistence is confirmed. Workers process the long work in the background with separate retries, idempotency, and dead-letter handling. An ACK only means the application has accepted responsibility for processing the event; it does not mean the business logic has finished or follow-up notifications have been sent successfully.

```mermaid
flowchart TD
    A[Slack Event] --> B[HTTP Events API or Socket Mode]
    B --> C[Authenticate and validate envelope]
    C --> D[Deduplicate by event_id]
    D --> E[Persist inbox/outbox or durable publish]
    E --> F{Durably saved?}
    F -->|No| G[Do not ACK success; log ingestion error]
    F -->|Yes| H[ACK HTTP 200 or Socket envelope_id]
    H --> I[Worker pulls job from queue]
    I --> J[Process business logic and call services]
    J --> K{Outcome}
    K -->|Success| L[Mark completed]
    K -->|Transient error| M[Scheduled retry]
    K -->|Permanent error| N[Dead-letter queue]
    M --> I
```

## 1. Why Must You ACK Early?

Slack needs to know that the application received the request to decide whether to continue resending it. With Events API over HTTP, the application must return a successful response within about 3 seconds. With Socket Mode, the application sends an acknowledgement containing `envelope_id` within a similar timeframe. If not confirmed in time, Slack may retry delivery.

Holding the request open while doing long work causes several problems:

- Slow database queries or external service timeouts cause the ACK to miss the deadline.
- Slack retries the same event while the first execution is still running.
- The web server holds request threads, reducing capacity to receive new events.
- A failure when sending downstream notifications can make Slack think the application never received the initial event.
- Processing an event multiple times can create duplicate tickets, send multiple messages, or repeat business actions.

Early ACKing separates two lifecycles: the ingestion lifecycle from Slack and the internal processing lifecycle. The first must stay short with a clear outcome; the second can retry, track progress, and recover after restarts.

## 2. Events API and Socket Mode ACKs Differ

The two event-receiving mechanisms use different confirmation protocols. Do not mix up their ACK protocols.

| Aspect | Events API over HTTP | Socket Mode |
|---|---|---|
| Receiving channel | Slack POSTs to Request URL | WebSocket connection |
| Authentication | Slack request signature over raw HTTP body | App-level token and Socket Mode protocol; handle envelopes via SDK |
| Envelope identifier | `event_id` in event callback | `envelope_id` to ACK envelope; `event_id` in event payload for dedup when present |
| ACK | Return HTTP 2xx, usually HTTP 200 | Send Socket Mode response with matching `envelope_id` |
| ACK deadline | About 3 seconds | About 3 seconds |
| Long work | Put into durable queue before returning 2xx | Put into durable queue before sending ACK |

HTTP 200 is not a user-facing reply message. A Socket Mode ACK likewise only confirms the envelope was received. If the application needs to send a reply in Slack, that is a separate operation via the Web API, `response_url`, or an appropriate mechanism for the interaction type.

With the Events API, Slack may send retry headers such as `X-Slack-Retry-Num` and `X-Slack-Retry-Reason` when delivery is retried. Log these headers for observability, but do not use them as idempotency keys. The same event can be redelivered with different retry details; `event_id` is the proper identifier for event callback deduplication.

## 3. What Should Be Done in the Ingestion Request

The ingestion handler should only perform the steps necessary to decide whether it can accept processing responsibility:

1. Authenticate the request or envelope according to the transport.
2. Validate size, format, and payload type.
3. Handle the URL verification challenge directly at the endpoint when Slack is verifying the Request URL.
4. Extract `event_id`, `team_id`, event type, and minimal metadata.
5. Check whether the event has been ingested previously.
6. Write the event/inbox and required processing work to a durable store.
7. Only after commit or receiving durable publish confirmation should you ACK Slack.

Do not perform the following before ACKing if they might take long:

- Calling `chat.postMessage`, `chat.update`, or multiple other Slack API methods.
- Downloading files, analyzing images, or processing large content.
- Calling payment, CRM, ticketing, or external business systems.
- Running large aggregation queries or generating reports.
- Waiting on a thread pool that might already be full.
- Performing retries/backoff on the request thread.

Parsing the payload and basic permission checks may still be necessary before accepting the event. However, save only what the worker needs; do not turn the handler into a long synchronous business flow.

## 4. Persist First, ACK Later

The most important rule is never to ACK success when the event only resides in process memory. If the application returns HTTP 200 or sends a Socket ACK and then restarts before writing to the queue, the event can be lost permanently because Slack was told delivery succeeded.

There are two common implementation patterns:

| Pattern | Order | When Suitable |
|---|---|---|
| Publish directly to a durable broker | Publish persistent message, receive publisher confirm, then ACK Slack | Broker provides explicit publish confirms and latency is low enough |
| Database inbox/outbox | Write inbox and outbox in one transaction, commit, then ACK Slack; separate publisher moves outbox to broker | Application already has a transactional database and wants strict durable ingestion control |

With a broker, confirmation must indicate the broker accepted the message under the active durability policy. Calling an asynchronous `send()` or `publish()` and ACKing immediately may not suffice; future/publisher confirms can still fail after the handler has returned its response.

With inbox/outbox, the handler writes records to the database. Once the transaction commits, the event has a durable record for workers or publishers to continue. A publisher can forward the outbox to a broker afterward; if the publisher stops, the outbox remains available to send again.

## 5. Inbox/Outbox Avoids the Gap Between Saving and Publishing

If a handler writes an event to the database and then publishes to a broker in two independent operations, two failures can happen:

- Database commit succeeds but publish fails: the event sits in the database, but workers never know to process it.
- Publish succeeds but database transaction rolls back: the worker receives a job without a corresponding ingestion record.

Transactional outbox closes this gap by writing the event/inbox and outbox record in the same transaction. A background publisher reads unpublished outbox entries, publishes to the broker, and marks them published after receiving confirmation. A publisher may emit duplicates if it crashes after publishing but before marking; downstream workers must therefore still be idempotent.

```mermaid
sequenceDiagram
    participant S as Slack
    participant A as Spring Ingress
    participant DB as Database
    participant P as Outbox Publisher
    participant Q as Durable Queue
    participant W as Worker
    S->>A: Event callback
    A->>DB: Insert inbox + outbox (transaction)
    DB-->>A: Commit OK
    A-->>S: HTTP 200 / Socket ACK
    P->>DB: Claim unpublished outbox
    P->>Q: Publish persistent job
    Q-->>P: Publisher confirm
    P->>DB: Mark outbox published
    Q->>W: Deliver job
    W->>DB: Mark processing/completed
```

Do not hold a database transaction open while calling Slack or a broker. The ingestion transaction should only write small records and commit quickly to stay within the ACK deadline.

## 6. Handle URL Verification Challenges Separately

When configuring an Events API Request URL, Slack may send a `url_verification` payload containing `challenge`. This is not a business event to enqueue. The endpoint must authenticate the request per Slack's procedure and immediately return the challenge in Slack's required format.

Example payload:

```json
{
  "token": "legacy-verification-token",
  "challenge": "sample-challenge-value",
  "type": "url_verification"
}
```

With modern configurations, authenticate the request signature with the Signing Secret; do not rely on the legacy `token` in the payload as the primary authentication mechanism. After authentication, return JSON containing `challenge` with HTTP 200. Do not insert the challenge into the outbox as an event callback.

For `event_callback`, perform persistence/deduplication before returning HTTP 200. Branching by `type` prevents mistakenly ACKing a challenge before returning the proper response, or pushing endpoint verification payloads into business workers.

## 7. Authenticate the Events API Before Persisting

With HTTP Events API, verify the signature on the raw body before trusting `team_id`, `event_id`, or event contents. Basic procedure:

1. Read the intact raw request body.
2. Extract `X-Slack-Request-Timestamp` and `X-Slack-Signature`.
3. Build the base string `v0:{timestamp}:{rawBody}`.
4. Compute HMAC-SHA256 using the Signing Secret.
5. Compare signatures using constant-time comparison.
6. Reject stale timestamps per the anti-replay window (typically around 5 minutes).
7. Parse JSON and validate the envelope after the signature is valid.

Do not parse JSON and re-serialize it before computing the signature because body bytes may change. Do not log the Signing Secret, authentication headers, or sensitive raw payloads.

Socket Mode has its own authentication and connection mechanism. The application uses an App-Level Token with the `connections:write` scope to open a Socket Mode connection; bot tokens are still used for Web API methods workers need to call. Do not confuse the App-Level Token with a bot token or Signing Secret. Validate envelopes and payload types per the SDK/protocol used.

## 8. Use `event_id` to Deduplicate Event Callbacks

Slack may retry event deliveries if the endpoint does not ACK in time or encounters an error. Applications must assume events can arrive multiple times. For Events API event callbacks, `event_id` is the proper deduplication key; in multi-workspace systems, also store `team_id` for tracing and scope checks.

Example inbox table:

| Field | Purpose |
|---|---|
| `event_id` | Unique key of the Slack event |
| `team_id` | Workspace sending the event |
| `event_type` | Event callback type |
| `event_time` | Event timestamp per payload |
| `received_at` | Time received by the application |
| `payload_ref` | Reference to securely stored payload |
| `payload_hash` | Hash for content verification |
| `status` | `RECEIVED`, `QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED` |

Place a unique constraint on `event_id` (or the chosen composite key). When an event already exists, do not create another outbox job; still return a successful ACK because the previous record was already accepted. If the first commit succeeded but the ACK was lost, Slack retries and the unique constraint prevents creating a second job.

Do not use `envelope_id` as the business deduplication key in Socket Mode. `envelope_id` is used to return an ACK for a specific envelope; `event_id` inside the event callback payload is the event identifier for deduplicating across deliveries. For Socket Mode payload types lacking `event_id`, design an appropriate idempotency key from that payload type's stable identifier fields.

## 9. Example Internal Event and Job Models

There is no need to pass the entire Slack payload through every application layer. You can split a verified envelope into event metadata and a payload reference:

```java
public record SlackEventEnvelope(
    String eventId,
    String teamId,
    String apiAppId,
    String eventType,
    long eventTime,
    String payloadJson
) {}

public record SlackEventJob(
    String eventId,
    String teamId,
    String eventType,
    String payloadRef,
    java.time.Instant receivedAt
) {}
```

`payloadJson` is kept in memory only briefly during parsing and validation. If persistence is needed, consider encrypting payloads or storing only necessary fields rather than keeping everything. Jobs in the broker can hold `payloadRef` and metadata so workers retrieve content from a durable store.

Do not place bot tokens, app-level tokens, the Signing Secret, or capability URLs into jobs. Secrets are retrieved from a secret manager in the worker using verified workspace/app keys.

## 10. Spring MVC Controller for Events API

The controller must ACK after the ingestion service commits. Separate durable persistence from business processing:

```java
@RestController
public class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventParser parser;
    private final SlackEventIngress ingress;

    public SlackEventsController(
        SlackSignatureVerifier signatureVerifier,
        SlackEventParser parser,
        SlackEventIngress ingress
    ) {
        this.signatureVerifier = signatureVerifier;
        this.parser = parser;
        this.ingress = ingress;
    }

    @PostMapping(
        path = "/slack/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
        @RequestBody String rawBody,
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature
    ) {
        if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        SlackRequest request = parser.parse(rawBody);
        if (request.isUrlVerification()) {
            return ResponseEntity.ok(Map.of("challenge", request.challenge()));
        }

        if (request.isEventCallback()) {
            ingress.persist(request.toEnvelope());
            return ResponseEntity.ok().build();
        }

        return ResponseEntity.badRequest().build();
    }
}
```

`SlackRequest`, `SlackEventParser`, and `SlackEventIngress` are internal abstractions. The controller does not call the Slack Web API or process business events. If another payload type is sent by Slack to the endpoint, add an explicit handling branch; do not return 200 for a request type the application silently ignored.

The key point is that `ingress.persist()` must run through a Spring transactional proxy and only return after the transaction commits. When the controller receives the result, the 200 response is sent. If a method calls another `@Transactional` method on the same object (self-invocation), the transaction proxy may not apply as intended; structure beans so transactions are genuinely managed.

## 11. Transactional Ingress Service

An ingress service can write the inbox and outbox in the same transaction. `insertIfAbsent` must be protected by a database unique constraint, not merely `existsById` followed by insert, because two parallel requests can still pass the check simultaneously.

```java
@Service
public class SlackEventIngress {
    private final SlackEventInboxRepository inbox;
    private final SlackEventOutboxRepository outbox;

    public SlackEventIngress(
        SlackEventInboxRepository inbox,
        SlackEventOutboxRepository outbox
    ) {
        this.inbox = inbox;
        this.outbox = outbox;
    }

    @Transactional
    public void persist(SlackEventEnvelope event) {
        boolean inserted = inbox.insertIfAbsent(
            event.eventId(),
            event.teamId(),
            event.eventType(),
            event.eventTime(),
            event.payloadJson()
        );

        if (!inserted) {
            return; // Duplicate: original record already durably persisted.
        }

        outbox.append(event.eventId(), "PROCESS_SLACK_EVENT");
    }
}
```

This is illustrative code; the repository must implement atomic inserts and handle unique conflicts properly. If `insertIfAbsent` returns false because the event already exists, you can ACK because the prior ingestion already committed. If a database error or commit failure occurs, propagate the exception so the controller does not return a successful ACK.

Do not catch the exception, log it, and still return HTTP 200. That tells Slack the event was received while the data was not saved. Return a 5xx error so Slack retries per the Events API mechanism; with Socket Mode, only send the envelope ACK after persistence succeeds.

## 12. Publishing Directly to a Broker Before ACK

If not using a database outbox, the handler can publish directly to a broker and ACK upon receiving publisher confirm. Messages must be configured as persistent/durable per the broker, and queues/topics must have appropriate durability policies.

Pseudo-code example:

```java
public void receive(SlackEventEnvelope event) {
    if (dedupStore.alreadyAccepted(event.eventId())) {
        return;
    }

    PublishReceipt receipt = durablePublisher.publishAndConfirm(
        new SlackEventJob(
            event.eventId(),
            event.teamId(),
            event.eventType(),
            payloadStore.persist(event.payloadJson()),
            Instant.now()
        )
    );

    if (!receipt.confirmed()) {
        throw new EventAcceptanceException("Durable publish was not confirmed");
    }

    dedupStore.markAccepted(event.eventId());
}
```

The pseudo-code above must be implemented carefully regarding the order of deduplication and publishing. If you mark dedup before publishing and publishing fails, retries may be skipped. If publishing succeeds but the process stops before recording dedup, Slack retries can create duplicates. Workers must still deduplicate by `event_id`; better yet, use transactions/outbox or an appropriate atomic broker/database mechanism to eliminate this gap.

Publisher confirms must genuinely verify that the broker accepted the message under durable configuration. Do not treat placing a message into a client-side buffer as durable acceptance.

## 13. Socket Mode: ACK Envelope After Persisting the Job

Socket Mode sends message envelopes over WebSocket. Envelopes carry `envelope_id` for the application to confirm receipt. For event payloads, `payload` inside contains the event callback and `event_id` if that event type provides this identifier.

Abbreviated envelope example:

```json
{
  "envelope_id": "envelope-123",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "team_id": "T0123456789",
    "api_app_id": "A0123456789",
    "event_id": "Ev0123456789",
    "event": {
      "type": "message",
      "channel": "C0123456789",
      "text": "Need to check payment."
    }
  }
}
```

The application performs:

1. Receive the envelope and extract `envelope_id`.
2. Parse the payload according to `type` and determine the appropriate event ID/dedup key.
3. Persist the event/job to a database or durable broker.
4. Send a Socket Mode ACK containing the exact `envelope_id`.
5. Let a worker handle business logic afterward.

Minimal illustrative ACK payload:

```json
{
  "envelope_id": "envelope-123"
}
```

The ACK must reference the envelope being processed. Do not use `event_id` instead of `envelope_id` in the response. An ACK does not mean the event has finished processing; it only confirms the application received the envelope per the Socket Mode protocol.

Structural listener example (exact API names depend on the Slack Java SDK version):

```java
public void onSocketEnvelope(SocketEnvelope envelope) {
    SlackEventEnvelope event = parser.parseEvent(envelope.payload());

    // Persistence must complete before ACK.
    ingress.persist(event);

    socketModeClient.sendAck(envelope.envelopeId());
}
```

`SocketEnvelope`, `sendAck`, and `SocketModeClient` here represent internal adapters. When using the Slack Java SDK, substitute the listener/response API matching the version. Do not run long business logic inside the WebSocket callback and do not ACK before `ingress.persist` completes.

## 14. What Happens When the Durable Queue Is Unavailable?

If the database, broker, or outbox store cannot be written to, the application cannot durably accept responsibility for processing the event. Do not ACK success and keep the event only in an in-JVM `ArrayBlockingQueue` or `CompletableFuture`.

| Scenario | Ingestion Action |
|---|---|
| Database commit succeeds | ACK Slack; worker/outbox publisher processes later |
| Broker publish confirm succeeds | ACK Slack; worker reads queue |
| Database/broker fails before persisting | Do not ACK success; return HTTP error or withhold Socket ACK so transport can retry per semantics |
| Persistence succeeds but ACK is lost | Slack may resend; unique event ID deduplicates |
| ACK succeeds but worker is paused | Event remains in durable queue/outbox; worker resumes upon recovery |
| Queue is full but database outbox still has capacity | Persist to outbox per policy, publisher forwards later |
| All storage is overloaded | Apply admission control; do not confirm an unpersisted event |

For HTTP Events API, return non-2xx when unable to persist so Slack can retry. For Socket Mode, do not send an envelope ACK if not durably saved; monitor reconnect and retry behavior for your SDK/protocol version. Even when the transport retries, the application still needs idempotency because deliveries may repeat or connection state may be uncertain.

Do not hold callbacks or HTTP requests open too long waiting for storage recovery. Storage/queue design must have sufficiently low latency to complete before the ACK deadline; otherwise, an appropriate admission strategy and capacity headroom are required.

## 15. Workers Processing Long Work in the Background

Workers read jobs from the queue, fetch saved payloads, verify state, and execute business logic. Steps may include:

- Checking that the event has not already finished processing.
- Resolving workspace, channel, and recipients via an internal registry.
- Calling business services or saving database changes.
- Building Block Kit payloads and sending notifications via Slack Web API/Incoming Webhooks.
- Saving `channel`, `ts`, or permalinks if message tracking is needed.
- Marking the inbox/job completed.

Workers need timeouts for all I/O, bounded concurrency, rate limiters, and bounded retries. If Slack returns 429, read `Retry-After`; do not sleep the worker thread using `Thread.sleep`. Return the job to a retry queue with `nextAttemptAt` so the thread can serve other work.

If the worker calls multiple services, break work into small steps and persist progress state. For example, `BUSINESS_ACTION_DONE` alongside `SLACK_NOTIFICATION_PENDING` keeps the worker from repeating business actions when only Slack delivery fails. For multi-step workflows, use a workflow/state machine or per-side-effect outbox rather than a single long function without checkpoints.

## 16. Idempotency in the Worker

Early ACKing and durable queues mean workers may receive the same job again after crashes, broker redeliveries, or publisher retries. Therefore, internal processing must be idempotent.

Measures:

- Place a unique constraint on `event_id` in the inbox.
- Use claim/lease states to prevent two workers from processing the same event concurrently.
- Write business outcomes and event status in the same transaction whenever possible.
- Use separate idempotency keys for internal system side effects.
- For Slack message creation, record `UNKNOWN` state on timeouts after a request may have been sent; do not retry blindly.
- Use `event_id` as a correlation ID in logs/traces, not as a secret.

Do not confuse event deduplication with deduplicating every side effect. One event can trigger several different side effects; each side effect needs its own status or idempotency key. For instance, updating a ticket may succeed while sending a Slack message fails. Retrying the whole handler without checkpoints could update the ticket or create duplicate comments.

## 17. Retries, Poison Events, and Dead-Letter Queues

Classify worker failures:

| Error Category | Examples | Action |
|---|---|---|
| Transient | HTTP 5xx, service timeout, recoverable network errors | Retry with backoff and jitter |
| Rate limit | Slack HTTP 429 | Honor `Retry-After` and apply appropriate cooldown |
| Payload/schema | Missing fields, malformed JSON, invalid Block Kit | Dead-letter or quarantine for remediation |
| Permission/config | Revoked token, missing scope, bot not in channel | Stop continuous retries; alert integration owner |
| Event no longer valid | Resource deleted, state already changed | Suppress or complete per policy |
| Indeterminate outcome | Worker died after triggering side effect but before saving outcome | Reconcile before retrying |

Set limits on retry attempts and maximum job age. When budgets are exhausted, move the job to a DLQ with `event_id`, `team_id`, event type, attempt count, final error, and protected payload reference. Do not place sensitive raw payloads or secrets into logs.

A DLQ is not an infinite retry queue. Replays require explicit conditions: root cause fixed, event still relevant, payload valid, recipient permissions verified, and replay actions audited. Replays must pass back through the same rate-limit/idempotency pipeline.

## 18. Managing Payloads and Sensitive Data

Slack events may include message text, user IDs, channel IDs, file metadata, or business data. Not every worker needs the full payload.

- Store metadata required for routing and deduplication in the inbox.
- If the full payload is required, encrypt at rest or store in an access-controlled data store.
- Pass `payload_ref` in the broker instead of propagating sensitive data across multiple systems.
- Set retention by event type and organizational policy.
- Do not store bot tokens, app-level tokens, Signing Secrets, or response URLs inside event jobs.
- Do not write raw payloads into error logs; log event ID, event type, error code, and hash.
- Restrict who can view payloads and audit access.

If a worker needs to process message text, expose the payload only to the component that needs it. Once finished and retention expires, delete or redact data per policy. Do not keep event payloads indefinitely just because the queue broker retains processed messages.

## 19. Backpressure and ACK Deadlines

A durable queue does not mean infinite capacity. If producers receive events faster than workers process them, a backlog builds up. Handlers must still persist and ACK within time limits; schedulers and consumers throttle downstream work.

Measures:

- Set capacity/retention limits for brokers and outboxes.
- Apply admission control as storage approaches capacity.
- Bound in-flight jobs per worker pool and downstream rate limits.
- Pause consumers when workers or the Slack API are overloaded.
- Coalesce repeated events when semantics allow.
- Set TTLs on events that are no longer useful.
- Alert when queue age, backlog, or outbox lag exceeds SLOs.

Do not delay ACKing Slack just to wait for idle workers. Once an event is durably persisted, you can ACK; backpressure belongs in internal producers, publishers, and workers. Only when persistence fails due to storage overload should you reject ingestion so Slack/callers can retry per protocol.

## 20. Observing Ingestion and Processing Latency

Measure ACK latency and business processing latency separately. Having only a single "event processing duration" metric makes it hard to tell whether Slack timed out at ingress or workers are slow.

Recommended metrics:

- `slack_event_ingress_duration`: time to authenticate and persist before ACK.
- `slack_event_ack_latency`: time from receiving request/envelope to ACK.
- `slack_event_persist_failures`: count of inbox/outbox write or publish failures.
- `slack_event_duplicates_total`: count of deduplicated events.
- `slack_event_queue_depth` and `slack_event_oldest_age`.
- `slack_event_worker_duration`: processing duration in workers.
- `slack_event_retry_total` and `slack_event_dlq_total`.
- `slack_event_unknown_outcomes`: count of side effects with undetermined outcomes.
- Slack API 429/5xx/timeouts and latency by method.

Structured logs should include `event_id`, `team_id` or workspace key, event type, transport, attempt, queue job ID, and status. Do not use `event_id`, user ID, or channel ID as metric labels if cardinality is high. Do not log tokens, Signing Secrets, app-level tokens, response URLs, or sensitive raw payloads.

Example ACK log:

```json
{
  "event": "slack_event_accepted",
  "transport": "events_api_http",
  "eventId": "Ev0123456789",
  "eventType": "message",
  "persisted": true,
  "ackStatus": 200,
  "ingressDurationMs": 84
}
```

Example worker log:

```json
{
  "event": "slack_event_processed",
  "eventId": "Ev0123456789",
  "jobId": "job-8821",
  "status": "COMPLETED",
  "attempt": 1,
  "durationMs": 1430
}
```

The IDs and numbers above are examples. Use correlation IDs to link ingress logs with worker traces without logging entire payloads.

## 21. Testing Fast ACKs and Asynchronous Processing

Tests must prove that ACKing depends on persistence, not on business completion duration.

**Events API tests:**

- Valid request signature and persisted event callback cause endpoint to return HTTP 200.
- Invalid signature is rejected without creating inbox/outbox records.
- `url_verification` returns the challenge directly without enqueuing a business event.
- Slow or failing database commits do not return a successful ACK before commit.
- Sending the same `event_id` twice creates only one processing job.
- Retry headers are logged without altering the deduplication key.

**Socket Mode tests:**

- ACK uses the exact `envelope_id`.
- Event is persisted before sending ACK.
- Persistence failure does not send a successful ACK.
- `event_id` is used for deduplication when present; `envelope_id` is only for ACK.
- WebSocket callback does not execute long business logic.

**Worker tests:**

- Worker processes the job after ingress has returned ACK.
- Worker restarting mid-flight can pick up unfinished jobs.
- Transient errors retry with backoff; permanent errors go to DLQ.
- Slack 429 honors `Retry-After`.
- Completed side effects are not re-executed when the worker retries remaining steps.
- Timeouts after side effects transition to `UNKNOWN` and get reconciled.

**Overload and recovery tests:**

- Growing broker/outbox backlogs do not cause the ACK handler to run long business work.
- Full queues or unavailable storage produce clear admission behavior.
- Consumers pause/resume according to thresholds.
- After storage recovers, events resume processing without creating uncontrolled duplicates.

| Scenario | Expected Result |
|---|---|
| Valid event, persistence succeeds | ACK within deadline; worker processes later |
| Worker takes 30 seconds to process | Ingress still ACKs fast after persistence |
| Duplicate event callback with same `event_id` | ACK duplicate without creating a second job |
| DB/broker cannot persist | Do not ACK success |
| DB commit succeeds, ACK is lost | Retry is deduplicated |
| Socket Mode envelope saved | ACK exact `envelope_id` after persistence |
| URL verification challenge | Return challenge directly |
| Worker receives 429 error | Retry per `Retry-After`, do not block ingress request |
| Worker crashes after side effect | Reconcile/check idempotency before re-running |

## 22. End-to-End Example: Receiving an Event and Creating an Incident Alert

Suppose Slack sends a `message` event over HTTP Events API to Spring Boot. A user posts information in a support channel that the system needs to analyze. The controller receives the raw body, authenticates the Slack signature, parses `event_id` and `team_id`, and calls `SlackEventIngress.persist()`.

The ingress service writes the inbox record and outbox job in the same transaction. The database commit succeeds in tens of milliseconds; the controller returns HTTP 200 before content analysis begins. If Slack misses the response and resends the same event, the unique constraint on `event_id` detects the existing record and the endpoint returns HTTP 200 without creating a second job.

The outbox publisher forwards the job to a durable broker. A worker reads the job, fetches the stored payload, identifies it as a support request, creates an internal ticket, and sends a Block Kit message to the on-call channel via `chat.postMessage`. If the Slack API returns 429, the worker schedules a retry per `Retry-After`; ingress is unaffected. If the payload is invalid, the worker moves the job to the DLQ for investigation.

Running the same flow over Socket Mode, the listener receives the envelope, saves the event by `event_id`, and sends an ACK containing `envelope_id`. Workers use the same queue and the same business handler as HTTP ingress. Changing the transport does not change the long-running processing workflow or idempotency policy.

If the database fails to commit, the handler does not ACK success. Once storage recovers, Slack can retry delivery per the transport's mechanism; if one persistence attempt succeeded while its ACK was lost, deduplication prevents creating a second task. Thus, the application only confirms events that are durably stored, while long work executes independently of Slack's deadline.

The "persist first, ACK later" design is the critical boundary between ingestion and execution. It keeps the Spring endpoint or Socket Mode listener responsive, preserves events across restarts, prevents duplicate execution, and allows workers to apply retries, rate limits, backpressure, and DLQs without extending Slack's initial request.

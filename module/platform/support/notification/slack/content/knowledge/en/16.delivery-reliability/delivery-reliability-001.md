# Distinguishing At-Least-Once Delivery from Duplicate-Free Guarantees

When a Java/Spring application sends alerts to Slack, retrying gives a notification a chance to arrive after network errors or rate limits. However, retries can also create multiple identical messages if Slack already received the previous attempt while the application did not receive the response. Therefore, "at-least-once delivery" and "no duplicate notifications" are two different goals.

For `SUPPORT_NOTIFICATION_SLACK`, it is necessary to distinguish between the guarantee of processing an event in the database and the guarantee of creating a message in Slack. Transactional Outbox and unique keys can prevent the application from creating multiple send intents for the same event; they do not by themselves guarantee that Slack will display only one message. When the outcome of a Slack call is unknown, the system must choose between the risk of losing a notification and the risk of sending a duplicate, or use a reconciliation mechanism to reduce risk.

## 1. Four concepts to distinguish

### At-most-once: deliver at most once

At-most-once means the application does not automatically resend a notification after the first attempt. This approach reduces the risk of duplicates caused by retries, but a notification may be lost if the request does not reach Slack or the process stops before finishing sending.

For example, a worker marks a delivery as attempted before calling Slack, and then does not retry even on a timeout. If the worker crashes right after recording the state and before the request is sent, no message appears. If Slack already received the message but the response is lost, the application also does not resend, so no duplicate is created from a retry.

At-most-once is suitable when a notification is merely informational/convenience, can be missed, and receiving it multiple times causes significant harm. The state should be named `ATTEMPTED` or `NO_RETRY`, and must not be recorded as `SENT` before receiving confirmation of success.

### At-least-once: deliver at least once

At-least-once means the application durably persists the send intent and continues retrying unconfirmed deliveries until success or until the retry policy is exhausted. This approach reduces the likelihood of losing notifications due to transient errors, but can create duplicates.

For example, Slack creates the message, but the response is lost on the way back. The worker only sees a timeout, so it retries. Slack may create a second message because the two requests are two separate sends. The worker cannot know for sure whether the first attempt was processed without a response or a reliable reconciliation mechanism.

At-least-once is usually suitable for critical alerts, provided the content can be identified as a duplicate and recipients know how to handle it. This is a common goal of an Outbox worker: persist the send intent, retry transient errors, record the outcome, and route terminal failures to a dead-letter queue.

### Exactly-once: deliver exactly once

Exactly-once delivery means a business event produces exactly one visible message in Slack, regardless of process restarts, timeouts, retries, or lost responses. This is a much stronger guarantee than simply processing an event once in the database.

The application's database transaction and the operation that creates a message in Slack do not participate in the same distributed transaction. If Slack has already created the message but the application crashes before recording `SENT`, the database does not know for certain that the message exists. When the worker runs again, it must decide whether to resend or skip; both choices can be wrong without a receiver-side idempotency or reconciliation mechanism.

Do not claim exactly-once solely because there is an Outbox, a unique constraint, or a worker lock. This guarantee can only be made if the receiving API has an appropriate idempotency contract, the key is resent stably, and the deduplication scope is guaranteed by the API. If the Slack method being used does not provide such a contract, accurately describe the system as at-least-once with the possibility of duplicates, or at-most-once with the possibility of loss.

### Effectively-once: nearly once within a defined scope

Effectively-once describes a design that combines idempotency, deduplication, and reconciliation so that recipients usually see a single logical outcome. It is useful in practice, but is not synonymous with absolute exactly-once.

For example, the application uses a stable event ID to create only one outbox row, the worker uses a locked claim to avoid concurrent sends, and the message includes a reference code for reconciliation on timeout. This significantly reduces duplicates. However, if Slack has already accepted the message and the process stops before saving the result, you still need to know how to reconcile or accept a residual level of risk.

| Semantics | Retry after unknown outcome | Risk of loss | Risk of duplicate |
|---|---|---|---|
| At-most-once | No retry | Higher | Lower from retries |
| At-least-once | Retry per policy | Lower when transient errors recover | Yes |
| Exactly-once | Safe only when receiver supports contract-compliant idempotency | No loss and no duplicates within guaranteed scope | No, if the contract is satisfied |
| Effectively-once | Retry combined with dedupe/reconciliation | Low | Reduced, though not necessarily zero |

## 2. Why do timeouts produce unknown outcomes?

A Slack send call involves at least two sides: the application sending the request and Slack processing the request. When the application receives a success response, it can persist the `SENT` state. However, if the connection times out, several possibilities exist:

1. The request never reached Slack.
2. The request reached Slack, but Slack has not finished processing it.
3. Slack created the message, but the response has not been sent back yet.
4. Slack created the message and sent the response, but it was lost in transit.

On the application side, these cases can all manifest as a timeout. Retrying recovers case 1, but can create a duplicate in case 3 or 4. Not retrying avoids duplicates in some cases, but can lose the notification in case 1.

~~~mermaid
sequenceDiagram
    participant W as Outbox worker
    participant S as Slack API
    W->>S: chat.postMessage
    S->>S: Create message
    S--xW: Response lost / timeout
    Note over W: Worker only knows outcome is UNKNOWN
    W->>S: Retry chat.postMessage
    S->>S: May create second message
    S-->>W: ok=true, new ts
~~~

Therefore, a timeout is not equivalent to a send failure. A dedicated state such as `UNKNOWN` is needed to distinguish between "Slack confirmed success", "Slack explicitly rejected", and "the application does not know whether Slack processed it".

## 3. What does Transactional Outbox guarantee?

Transactional Outbox writes business data and the notification send intent within the same database transaction. If the transaction commits, the outbox row exists; if it rolls back, both the business data and the outbox row roll back.

Outbox solves the problem of losing events between a database commit and publishing the event to a separate queue. It allows workers to resume processing after an application restart. Outbox does not combine the database transaction with the Slack operation, so it does not by itself guarantee exactly-once delivery.

~~~mermaid
flowchart TD
    A[Business transaction] --> B[Save domain data]
    A --> C[Insert outbox event]
    B --> D[Commit database]
    C --> D
    D --> E[Worker claims event]
    E --> F[Call Slack]
    F --> G{Response}
    G -->|Confirmed success| H[Mark SENT]
    G -->|Definite permanent failure| I[Mark FAILED]
    G -->|Retryable rejection| J[Schedule retry]
    G -->|Timeout / ambiguous| K[Mark UNKNOWN and reconcile]
~~~

A worker typically performs the following steps:

1. Claim a batch of outbox rows in a short transaction.
2. Transition status to `PROCESSING`, save the lease/worker ID, and commit.
3. Call Slack outside the database transaction.
4. If Slack confirms success, record `SENT` and save the message reference if present in the response.
5. If the error is retryable, record `RETRY_WAIT` along with `next_attempt_at`.
6. If the error is permanent, record `FAILED` or move to dead-letter.
7. If a timeout or connection loss leaves the outcome unknown, record `UNKNOWN` to reconcile according to policy.

Do not hold a database lock for the duration of a network call. The worker needs a lease timeout sufficiently longer than the Slack call duration and a fencing/ownership mechanism so another worker does not reclaim a job that is still being legitimately processed. Even so, a lease only prevents concurrent processing; it does not eliminate the crash window after Slack has created the message.

## 4. Using a stable idempotency key for business events

An idempotency key is a key identifying a logical operation. The key must be derived from the business event and remain identical across all retry attempts. Do not generate a new UUID on each worker attempt, because each attempt would be treated as a different notification.

A key can combine:

- Event source or aggregate type.
- Business event ID.
- Notification type.
- Destination key if the same event is sent to multiple targets.

Example logical key:

~~~text
ORDER:ORD-1042:ORDER_CREATED:slack-support
~~~

Place a unique constraint on this key so that two duplicate requests or two duplicate event deliveries do not create two outbox rows for the same logical notification. If an incident needs to be sent to two channels, each destination has its own key because those are two distinct deliveries.

Example schema:

~~~sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    idempotency_key     VARCHAR(250) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    aggregate_id        VARCHAR(150) NOT NULL,
    destination_key     VARCHAR(150) NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(30) NOT NULL,
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMP NULL,
    created_at          TIMESTAMP NOT NULL,
    sent_at             TIMESTAMP NULL,
    last_error_code     VARCHAR(100) NULL,
    UNIQUE (idempotency_key)
);
~~~

JSON types, UUID types, and table creation syntax must be adapted to the database in use. The unique constraint is the final line of defense against race conditions; do not rely solely on performing a `SELECT` existence check followed by an `INSERT`, because two concurrent transactions can both observe no existing record.

### Inbound and outbound idempotency are two different concerns

If the application receives an event from another system, it can use an inbox/deduplication table with a unique key on `source_event_id`. Within the same transaction, insert the inbox key, update domain state, and create the outbox row. Duplicate events will not repeat business changes or create additional outbox intents.

This is application-side idempotency. It prevents an inbound event from being processed multiple times in the database. It does not prevent Slack from creating two messages if the same outbox delivery is resent after a timeout with an unknown outcome.

## 5. Example of idempotent outbox creation in Spring

The pattern below illustrates creating a notification intent with a stable key. `insertIfAbsent` must be implemented using a database unique constraint/atomic insert; it should not be written as a non-atomic check-then-save sequence.

~~~java
@Service
public class OrderNotificationService {
    private final OrderRepository orders;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderNotificationService(
        OrderRepository orders,
        NotificationOutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void createOrderAndNotification(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));

        String key = "ORDER:" + order.getId()
            + ":ORDER_CREATED:slack-support";
        String payload = toJson(new OrderCreatedNotice(
            order.getId(),
            order.getReference()
        ));

        outbox.insertIfAbsent(NotificationOutbox.pending(
            UUID.randomUUID(),
            key,
            "ORDER_CREATED",
            order.getId(),
            "slack-support",
            payload
        ));
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize notification", ex);
        }
    }
}
~~~

In this example, the order and the outbox row are in the same transaction. If the outbox insert fails in a non-ignorable way, the transaction rolls back so an order is not committed without its required notification intent. If the insert returns "already exists", it must be treated as a valid duplicate event while preserving the existing data.

If an intentional resend is needed after content or recipients change, create a new notification generation/version in the idempotency key. Do not delete the old key or swap in a random UUID to bypass deduplication without an explicit business decision.

## 6. Delivery states and retry policy

A state machine helps workers distinguish confirmed states from unknown states:

| State | Meaning | Common transitions |
|---|---|---|
| `PENDING` | Outbox event committed, not yet claimed by a worker | `PROCESSING` |
| `PROCESSING` | A worker holds the processing lease | `SENT`, `RETRY_WAIT`, `FAILED`, `UNKNOWN` |
| `RETRY_WAIT` | Retryable error, retry time not yet reached | `PROCESSING` |
| `SENT` | Slack confirmed acceptance of the request | Successful terminal state |
| `FAILED` | Permanent error or retry policy exhausted | Dead-letter/investigation |
| `UNKNOWN` | Unknown whether Slack created the message | `RECONCILING`, `RETRY_WAIT`, or manual handling |
| `RECONCILING` | Searching for evidence that the message already exists | `SENT` or controlled retry decision |

Error classification:

| Outcome | Action |
|---|---|
| Web API response with `ok=true` | Record `SENT`, store `channel` and `ts` if present |
| Web API response with `ok=false` for permanent errors such as `missing_scope` or `channel_not_found` | Record `FAILED`, fix credentials/permissions/destination |
| HTTP 429 | Honor `Retry-After`, set `RETRY_WAIT` |
| HTTP 5xx or connection error definitely before sending | Bounded retry with backoff and jitter |
| Timeout after the request may have been processed by Slack | Record `UNKNOWN`; reconcile before retrying if duplicates matter |
| Incoming Webhook returns HTTP 200 and body `ok` | Record that Slack accepted the request; response does not provide a standard message timestamp |
| Incoming Webhook timeout | Unknown whether Slack posted the message; do not mark definitively `FAILED` |

Slack Web API can return HTTP 200 with JSON containing `ok=false`; checking the HTTP status alone is insufficient. For Incoming Webhooks, a success response is typically body `ok` without a message object/`ts`. Both mechanisms need a policy for unknown outcomes.

Backoff should increase with the attempt count, include jitter, and bound the total retry duration. When receiving 429, do not retry earlier than `Retry-After`. Do not infinitely retry missing scopes, revoked tokens, wrong channels, or invalid payloads.

## 7. The duplicate window in workers

Suppose a worker performs two operations:

1. Send the message to Slack.
2. Record `status = SENT` in the database.

If the process stops between the two operations, Slack already has the message while the database still shows `PROCESSING` or `UNKNOWN`. When the lease expires, another worker may resend it. Reversing the order and recording `SENT` before calling Slack avoids some duplicates, but introduces the risk of losing the notification if the process stops before the request.

No database write ordering alone eliminates this window:

| Ordering | If process stops in between | Consequence |
|---|---|---|
| Record `SENT` then call Slack | Stops after recording `SENT` | Outbox reports success, but Slack never received the message |
| Call Slack then record `SENT` | Slack created the message, stops before recording `SENT` | Retry may create a duplicate |

This is why exactly-once cannot be inferred from a plain outbox worker alone. You need receiver-side API idempotency, or an explicit delivery semantics choice combined with a reconciliation mechanism.

## 8. Reducing duplicates in Slack through message design

### Use a single status message and update it

If the goal is to display the latest status of an incident, you can create one root message and update it using `chat.update` instead of posting a new message for every change. Once `channel_id` and `ts` are saved, updates use the same message reference and the same bot identity that created the message.

For example:

- Create a message "INC-1042 is under investigation".
- When someone takes ownership, update the message to "Being handled by Alice".
- When recovered, update the message to "Recovered".

This reduces repeated messages in the channel and keeps a single place showing status. However, creating the initial root message can still have an unknown outcome; if Slack created the message but the response was lost before saving `ts`, reconciliation is needed to find the root message. `chat.update` also requires the exact conversation, timestamp, and an identity with permission to update the message.

### Attach a stable correlation code

Include an easily recognizable reference code such as `Notification ID: NTF-2026-0042` or `Incident: INC-1042` in the content, a context block, or appropriate metadata. On timeout, the worker or operator can search for related messages to reconcile.

A correlation code helps identify two messages representing the same event. It does not by itself prevent Slack from creating duplicate messages. Avoid putting secrets or personal data in a correlation ID.

### Reconcile history when the outcome is `UNKNOWN`

If the application has permission to read the conversation, it can query history to find a message containing the correlation ID within an appropriate time window. If a single matching message is found, it can save `channel`/`ts` and mark `SENT`. If not found, that result does not necessarily prove the message does not exist, as there may be latency, pagination, retention limits, or restricted access.

Reconciliation must bound query duration and count, handle multiple matching results, and avoid picking a message merely because it is the most recent one. If sufficient certainty cannot be established, keep the `UNKNOWN` state or escalate to operational handling rather than guessing.

## 9. Choosing semantics by notification type

| Notification type | Appropriate goal | Recommended implementation |
|---|---|---|
| Critical incident alerts | Prioritize no loss; accept identifiable duplicates | Transactional Outbox, at-least-once, stable incident code, retry, and `UNKNOWN` reconciliation |
| Status updates of an open incident | Limit multiple messages in the channel | Single root message updated with `chat.update`, persisting message reference |
| Non-critical informational notifications | Acceptable to lose to avoid resending | At-most-once or best-effort post-commit |
| Regenerable periodic reports | No need to retain every retry | Job with report period key and outbox, allowing rebuild/reconciliation |
| Events from external webhooks that may be redelivered | Do not process business logic twice | Inbox deduplication by source event ID in the same transaction |

No single semantics fits every notification. Choose based on the cost of false negatives (missed notifications) versus false positives (duplicate sends). For P1 alerts, missing one is usually more dangerous than an identifiable duplicate; for notifications that trigger repeated actions, duplicates can have high impact and require tighter control.

## 10. Testing at-least-once delivery and duplicates

Tests should simulate both normal responses and crash points:

1. **Duplicate inbound event:** the same source event ID arrives twice; only one domain update and one outbox intent exist.
2. **Two concurrent transactions:** the unique constraint prevents creating two outbox rows with the same idempotency key.
3. **Slack success:** response `ok=true`; outbox transitions to `SENT` and saves the message reference.
4. **HTTP 429:** worker waits at least `Retry-After` before the next attempt.
5. **Permanent error:** `missing_scope` or `channel_not_found` transitions to `FAILED`, without infinite retries.
6. **Timeout before Slack receives:** outbox transitions to `UNKNOWN` or retries per policy, and can subsequently succeed.
7. **Slack receives but response is lost:** simulate Slack creating the message and then throwing a timeout; verify the worker does not definitively mark `FAILED` and performs reconciliation per design.
8. **Crash after Slack success:** mock Slack confirms message creation, process stops before saving `SENT`; verify the duplicate window is surfaced and handled per policy.
9. **Lease expiration:** a new worker does not claim while the old worker still holds valid ownership; verify lease/fencing.
10. **Single status message:** update events for the same incident reuse the same `channel_id`/`ts` instead of creating a new message each time.
11. **Multiple reconciliation matches:** two messages have the same correlation ID; the system does not arbitrarily pick one.
12. **Secret redaction:** logs do not contain bot tokens, webhook URLs, signing secrets, or sensitive payloads.

Unit tests with a mock client can verify state transitions and call counts, but do not prove Slack has idempotency semantics. Integration tests need to confirm real API behavior in a test workspace; you must still document the limitations of crash/timeout scenarios that a test environment cannot fully reproduce reliably.

## 11. Reliability design checklist

- Clearly define whether the notification needs at-most-once, at-least-once, or effectively-once.
- Do not call at-least-once "exactly-once"; retries can create duplicate messages.
- Generate a stable idempotency key from event ID, notification type, and destination key.
- Use a unique constraint/atomic insert to prevent duplicate outbox intents.
- If there are inbound events, use inbox deduplication in the same transaction as the domain update and outbox insert.
- Record `UNKNOWN` when a timeout or lost response makes it unclear whether Slack processed the request.
- Do not record `SENT` before receiving success confirmation; likewise, do not treat a timeout as a definite failure.
- Use appropriate leases, claims, and fencing to avoid two workers sending the same row concurrently.
- Honor `Retry-After`, use backoff with jitter, and cap retry attempts.
- Reconcile by correlation ID when possible; do not blindly select the newest message.
- Consider updating a single status message rather than creating a new message for every change.
- Monitor pending age, retry count, `UNKNOWN`, duplicate suspicion, and dead-letters.
- Do not store tokens or webhook URLs in outbox payloads or logs.

At-least-once reduces the risk of losing notifications via retries, but can create duplicates when Slack processes a request and the application does not receive the response. Idempotency keys and Outbox prevent duplication on the database side; they do not by themselves prevent duplicates in Slack. To reduce duplicate notifications, combine stable keys, safe worker claims, message references, updating existing messages, and reconciling `UNKNOWN` states. Only promise exactly-once when the receiver provides an explicit idempotency contract for the exact method and the application adheres to that contract.

# Avoiding Loops When an Application Processes Its Own Sent Messages

A Slack application often posts messages to report incidents, deployments, or business status updates. If the application also subscribes to the Events API to read messages in the same channel, Slack may deliver back an event corresponding to the message the application itself just created. If the handler treats that event as a new user message, the application can reply to itself and create a loop.

For example: a user posts "Payment API is failing". The bot posts an alert into the channel. The event for that alert arrives back at the handler, the bot mistakes it for a new request, and posts another alert. The new message triggers the next event. The loop can continue until rate limits, queues, or the channel become overloaded.

To prevent this bug, accurately identify the sender's identity inside the event, filter out messages authored by the app/bot itself before executing business logic, and enforce duplicate-event prevention and proper retry handling. Do not rely on the bot's display name or check only a single field.

This lesson focuses on Events API and Socket Mode in Slack notification systems for Java/Spring—specifically distinguishing user messages from app-authored messages, controlling event echoes, preventing bot-to-bot loops, and testing repeated delivery scenarios.

## 1. How Does a Message Loop Form?

A common flow:

~~~text
User posts message
        |
        v
Slack emits message event
        |
        v
Application receives event
        |
        v
Handler creates notification
        |
        v
Application calls chat.postMessage
        |
        v
Slack posts bot's message
        |
        v
Slack emits new message event
        |
        +------> Handler receives bot's own message back
                         |
                         v
                  Creates next notification
                         |
                         +------> Loop
~~~

The issue is not that Slack sends event echoes; that behavior can naturally occur in the event stream. The issue is that the application fails to distinguish message origin before executing side effects.

A loop can cause:

- Repeated messages flooding the channel.
- Rapid growth in event and notification queues.
- Web API or Incoming Webhooks hitting rate limits.
- Workers wasting CPU, threads, and connections unnecessarily.
- Users being continuously pinged or mentioned.
- Other bots responding to one another.
- Rising operational costs and processing latency.

Loops are not caused solely by a single bot replying to itself. Two or more applications can form cross-app loops if each app replies to messages created by the other.

## 2. Distinguishing the Event-Receiving App from the Message Sender

A Slack event envelope has fields at two different levels. Read the right level before writing filters.

General structure of an event callback:

~~~json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "api_app_id": "A012OURAPP",
  "event_id": "Ev01ABCDEF",
  "event": {
    "type": "message",
    "subtype": "bot_message",
    "bot_id": "B012OURBOT",
    "channel": "C012SUPPORT",
    "ts": "1765600000.000100",
    "text": "Payment API is being handled."
  }
}
~~~

Important fields:

| Field | Location | Meaning |
|---|---|---|
| `api_app_id` | Event envelope | App receiving the subscription/event callback |
| `event_id` | Event envelope | Unique ID of the event for preventing duplicate processing |
| `team_id` | Event envelope | Workspace emitting the event |
| `event.user` | Message event | User ID sending the message; for bots, this may be the bot user |
| `event.bot_id` | Message event | Author's Bot ID if the message was created by a bot |
| `event.app_id` | Message event | App ID that created the message if provided by Slack |
| `event.subtype` | Message event | Message subtype, such as `bot_message`, `message_changed` |
| `event.channel` | Message event | Channel containing the message |
| `event.ts` | Message event | Timestamp of the message |
| `event.thread_ts` | Message event | Timestamp of the parent message if this is a thread reply |

**Do not use the envelope `api_app_id` to identify the message sender.** That field indicates which app received the event. To identify messages created by your application, inspect message event fields such as `app_id`, `bot_id`, and `user`.

A bot-authored message may have subtype `bot_message`; however, subtype alone is not enough to identify the current application's bot. A workspace may have many different bots. Filters must compare event identities against the verified bot identity list of the right app and installation.

Per Slack's schema, a `bot_message` event may lack the `user` field; official examples highlight `bot_id` as the marker identifying integration bots. For apps with granular bot permissions, Slack also notes `bot_profile` alongside `bot_id` as indicators of bot-created messages. Therefore, never require `user` to be present to recognize a bot.

Display names like "Support Bot" are not trustworthy identifiers. Names can change, collide, or be customized; rely on Slack-issued IDs.

## 3. Storing Bot Identities per Workspace/Installation

An app can be installed across multiple workspaces. Bot user IDs and bot IDs can differ per installation. Therefore, do not hard-code a global bot user ID and reuse it across all workspaces.

You can store an identity configuration:

~~~java
public record SlackInstallationIdentity(
    String teamId,
    String appId,
    Set<String> botIds,
    Set<String> botUserIds
) {}
~~~

This model is a fragment; the real class must import `java.util.Set` and ensure identity sets are always initialized, even when empty.

Field meanings:

- `teamId`: workspace the installation belongs to.
- `appId`: the application's Slack app ID.
- `botIds`: bot IDs belonging to the installation or bot identities managed by the application.
- `botUserIds`: corresponding user IDs of the bot.

If the application has only one bot identity per workspace, both sets may contain a single element. If the app manages multiple bot identities or multiple installations, store all verified IDs.

When installing or syncing identities, you can call `bots.info` with a bot ID to retrieve bot metadata; the response includes `app_id` identifying which Slack app owns the bot and may include `user_id` if the bot maps directly to a bot user account. Save verified results in the installation record so event handlers do not call `bots.info` on every message.

Never put bot tokens inside identity objects or event payloads. Tokens live in a secret manager; filters only need non-secret IDs for comparison.

When processing an event:

1. Look up the installation by `team_id`.
2. Verify whether `api_app_id` matches the subscribed app served by this endpoint.
3. Retrieve the verified identity for the installation.
4. Compare `event.app_id`, `event.bot_id`, and `event.user` against the identity.
5. If the message was created by the app itself, record it as self-generated and stop business processing.

Checking `api_app_id` in step 2 verifies the event was delivered to the right application. It does not replace checking the message author.

## 4. Writing a Filter for App-Authored Messages

You can isolate a dedicated policy to recognize messages sent by the app's own bot.

Abbreviated model example:

~~~java
public record SlackEventEnvelope(
    String type,
    String teamId,
    String apiAppId,
    String eventId,
    SlackMessageEvent event
) {}

public record SlackMessageEvent(
    String type,
    String subtype,
    String user,
    String botId,
    String appId,
    String channel,
    String ts,
    String threadTs,
    String text
) {}
~~~

These are application models mapped from Slack JSON; actual properties can use Jackson annotations to map snake_case to camelCase.

Policy:

~~~java
public class OwnMessageFilter {

    public boolean isOwnMessage(
            SlackMessageEvent event,
            SlackInstallationIdentity identity
    ) {
        if (event == null || identity == null) {
            return false;
        }

        if (hasValue(event.appId())
                && identity.appId().equals(event.appId())) {
            return true;
        }

        if (hasValue(event.botId())
                && identity.botIds().contains(event.botId())) {
            return true;
        }

        return hasValue(event.user())
            && identity.botUserIds().contains(event.user());
    }

    private boolean hasValue(String value) {
        return value != null && !value.isBlank();
    }
}
~~~

The policy checks three signals:

- `event.appId` matches the application's Slack app ID.
- `event.botId` belongs to the installation's set of bot IDs.
- `event.user` is a bot user ID of the installation.

A single verified match suffices to flag the message as created by the application. Do not require all three fields to be present because payloads may omit some of them depending on the case.

In practice, `bot_id` is often the most consistent signal for `bot_message`. If an event carries a `bot_id` not yet present in the installation registry, look up or sync `bots.info` via installation management workflows; while the origin remains unverified, apply the unknown-bot policy in the next section instead of treating it as a human message.

In production code, ensure the identity is fetched from the installation bound to the event's `team_id`. Never compare a message from workspace A against bot IDs configured for workspace B.

If an event is not a message, let another specialized handler decide. Never treat every event lacking a `user` field as a bot message.

## 5. Do Not Unconditionally Drop All Bot Messages

A naive approach is to drop all messages with subtype `bot_message`. This can work for a bot handling only human-authored content, but it also drops messages from other integrated applications.

Choose a policy aligned with your purpose:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Drop only the app's own messages | Compare app ID, bot ID, and bot user ID | Bot must read notifications from certain other apps |
| Drop all bot messages | Drop any message with bot identity/bot subtype | Only process human-submitted requests |
| Source bot allowlist | Process only messages from approved bots | Intentional bot-to-bot integration exists |
| Process only mentions | Proceed only when a user invokes the bot | Assistant-style bot inside channels |
| Process only selected event types | Drop edit/delete events or unneeded types | Bot only needs new messages |

If you need to handle another bot's messages, use an allowlist of permitted app/bot IDs. Never follow a rule like "any message that isn't mine is trustworthy".

If the subtype is `bot_message` yet the payload lacks sufficient IDs to verify the author, do not default to treating it as a human message. For human-facing bots, drop unidentified bot messages; for bot-to-bot integrations, proceed only when the origin is on a verified allowlist. When using Incoming Webhooks, test event echoes in a sandbox workspace to see which author fields Slack emits for webhook-created messages.

Also remember that messages from integrated apps may contain untrusted data. Never execute commands, URLs, or message contents as system directives merely because the author is an allowlisted bot.

## 6. Filtering at the Right Stage in the Event Pipeline

The self-message filter must execute before the handler performs side effects such as creating incidents, posting new messages, mentioning users, or dispatching further notifications.

Reference pipeline:

~~~text
Slack Events API / Socket Mode
            |
            v
Verify request / validate envelope
            |
            v
Resolve workspace installation
            |
            v
Check event_id idempotency
            |
            v
Classify event and author
            |
            +--> Own message --> record IGNORED_SELF
            |
            +--> Unsupported subtype --> record IGNORED_POLICY
            |
            v
Persist receipt; enqueue only PROCESS events
            |
            v
Acknowledge Slack promptly
            |
            v
Business handler
            |
            v
Side effect / Slack sender
~~~

Over HTTP Events API, verify the request signature before trusting the payload. After verification, durably persist the event or ignore outcome and return 2xx within Slack's deadline. Do not call slow Slack APIs, query multiple systems, or run long business logic before ACKing.

Slack requires Events API endpoints to respond within roughly 3 seconds. For events requiring processing, write the receipt and outbox/job first and then return 2xx; for self-messages or policy-ignored events, simply record the receipt with an ignored status and ACK without enqueuing a business job. If persistence fails and the application cannot guarantee receipt, return an appropriate error so Slack can retry instead of ACKing and losing the event.

With Socket Mode, acknowledge envelopes via the SDK mechanism within the protocol deadline (typically around 3 seconds) before running long business logic. ACK confirms the application received the envelope; it does not mean a notification was sent or business logic completed.

If processing asynchronously, workers post-ACK must read events from a durable queue or event store. Never ACK and hold events only in memory because process restarts can drop work.

### 6.1. Recording Ignored Events

A self-generated event is still a successfully received event. You can save a receipt with status `IGNORED_SELF` for auditing and metrics.

There is no need to run the full business handler for this event. Store only minimal metadata such as `event_id`, `team_id`, channel, author IDs, subtype, reception timestamp, and reason code.

Do not store raw message bodies unless needed operationally and allowed by retention policies.

## 7. Preventing Duplicate Processing with `event_id`

Slack may retry delivery if the endpoint fails to respond successfully in time or the connection drops. An event may be delivered multiple times.

With HTTP Events API, Slack may attach `X-Slack-Retry-Num` and `X-Slack-Retry-Reason` headers on redeliveries. Log these headers for delivery diagnostics, yet keep using `event_id` as the idempotency key; never generate a new key just because it is a retry.

Use envelope-level `event_id` as the idempotency key for event delivery. Example schema:

~~~sql
CREATE TABLE slack_event_receipt (
    id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL UNIQUE,
    team_id VARCHAR(32) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    channel_id VARCHAR(32),
    author_user_id VARCHAR(32),
    author_bot_id VARCHAR(32),
    processing_status VARCHAR(24) NOT NULL,
    ignore_reason VARCHAR(64),
    received_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ
);
~~~

When receiving an event:

1. Attempt to insert `event_id` into the receipt table.
2. If the unique constraint reports the event already exists, treat it as a duplicate delivery.
3. If the new event is an app-authored message, persist `IGNORED_SELF`.
4. If the event needs processing, record status `RECEIVED` and create the outbox/job in the same transaction.
5. ACK Slack once durably recorded.

Repository logic example:

~~~java
@Transactional
public EventIntakeResult accept(
        SlackEventEnvelope envelope,
        SlackInstallationIdentity identity
) {
    if (receiptRepository.existsByEventId(envelope.eventId())) {
        return EventIntakeResult.duplicate();
    }

    SlackMessageEvent event = envelope.event();

    if (event != null && ownMessageFilter.isOwnMessage(event, identity)) {
        receiptRepository.save(
            EventReceipt.ignoredSelf(envelope, event)
        );
        return EventIntakeResult.ignoredSelf();
    }

    receiptRepository.save(EventReceipt.received(envelope));

    eventOutboxRepository.save(
        EventOutboxJob.from(envelope)
    );

    return EventIntakeResult.accepted();
}
~~~

Illustrative example; under concurrent requests, do not rely purely on `existsByEventId` followed by insert because two transactions can both pass the check. The unique constraint must be the final arbiter. You can use `INSERT ... ON CONFLICT DO NOTHING` on PostgreSQL or catch duplicate-key exceptions in an appropriate separate transaction.

Atomic insert example on PostgreSQL:

~~~sql
INSERT INTO slack_event_receipt (
    event_id, team_id, event_type, processing_status, received_at
)
VALUES (
    :event_id, :team_id, :event_type, 'RECEIVED', CURRENT_TIMESTAMP
)
ON CONFLICT (event_id) DO NOTHING
RETURNING id;
~~~

If the statement returns no rows, the event was already recorded. For a new event, continue author classification and outbox creation within the same transaction; if it is a self-message, update the receipt to `IGNORED_SELF` and skip creating an outbox entry. Using a single transaction avoids races between inserting receipts and enqueuing.

If event receipts and outbox share the same database, write them in one transaction so a `RECEIVED` receipt never exists without its corresponding processing job.

### 7.1. Distinguishing `event_id` and Message Timestamp

`event_id` identifies an event dispatch. `event.ts` identifies a message inside a channel.

Do not use `channel + ts` instead of `event_id` in all cases:

- One message can emit new events when edited.
- Parent messages and replies have different timestamps.
- One message can undergo multiple event types across its lifecycle.
- Slack retries of the same event keep the same event ID.

If business logic only wants to process a message once regardless of edits, you can add a business key by `team_id + channel_id + message_ts + action`. That is business-level deduplication, distinct from delivery deduplication using `event_id`.

## 8. Distinguishing New Messages, Edits, and Deletions

The Events API emits `message` events with different subtypes. Not every event should produce a new notification.

Common cases:

| Event/Subtype | Meaning | Suggested Handling |
|---|---|---|
| New message with no subtype | Regular new message | Process if from an eligible user |
| `bot_message` | Bot-created message | Apply self-filter or bot policy |
| `message_changed` | Message was edited | Process only if business rules need updated content |
| `message_deleted` | Message was deleted | Do not treat as a new request |
| `thread_broadcast` | Reply broadcast to channel | Check author and thread policy |
| `file_share` | Message shared a file | Check file type and dedicated policy |

Do not drop every subtype. If a bot supports updating commands after users edit messages, `message_changed` may need handling. Use separate logic to avoid repeating actions from an edit.

For `message_changed`, the event may contain `message` and `previous_message` objects; the actual author resides inside the appropriate message object. Do not read only an outer `event.user` and assume it is the author of the new content.

For `message_deleted`, the original message may no longer include full text. Handlers should execute deletion/sync actions if required, rather than posting a reply notification as if a user just submitted new content.

## 9. Preventing Loops Across Multiple Bots

Suppose app A and app B both read a channel:

~~~text
Human message
     |
     v
App A replies
     |
     v
App B sees A's message and replies
     |
     v
App A sees B's message and replies
     |
     +----> Loop between apps
~~~

Three ways to control this:

1. **Process only human messages**: drop messages with `bot_id` or `app_id`, suitable when the bot does not need to integrate with other bots.
2. **Source bot allowlist**: process only approved app IDs/bot IDs with explicit event contracts.
3. **Causal markers and hop limits**: when multiple apps intentionally exchange messages, carry event origin and hop count to prevent an event from cycling.

If using application-controlled metadata on messages sent via the Web API and supported by your SDK version, you can attach details such as:

~~~json
{
  "event_type": "support_notification",
  "event_payload": {
    "origin_app": "support-notifier",
    "notification_id": "ntf-01JXYZ123",
    "origin_event_id": "Ev01ABCDEF",
    "schema_version": 1
  }
}
~~~

Metadata is only a supplementary signal. You still need app/bot/user identity and event ID checks. Do not assume metadata is supported or returned identically across every transport; verify real behavior with the Web API, Incoming Webhooks, and your SDK version.

Never put tokens, webhook URLs, personal data, or sensitive contents into metadata. If metadata cannot be propagated across transports, relying on source allowlists and handling only human events is safer.

Never place a plain hop counter inside user-editable text and trust it blindly. Markers must be verified or used strictly as secondary signals, never as an authorization mechanism.

## 10. Handling Socket Mode Properly

Socket Mode delivers events over WebSocket rather than requiring a public HTTP Request URL. Each envelope carries an `envelope_id` for the application to confirm receipt.

Overview flow:

~~~text
Slack Socket Mode
       |
       v
WebSocket envelope
       |
       v
Read envelope_id and payload
       |
       v
Validate app/workspace/event
       |
       v
Persist or classify event
       |
       v
ACK envelope_id promptly
       |
       v
Async event processing
       |
       +--> self-generated --> ignored
       |
       +--> user event --> business handler
~~~

Guidelines:

- ACK the right envelope per your API/SDK.
- Do not wait for handlers to finish before ACKing if handlers might run long.
- Persist events before ACKing if post-restart processing guarantees are needed.
- For duplicate events, ACK without re-executing side effects.
- For app-authored events, ACK and record `IGNORED_SELF`.
- For invalid payloads, log errors and handle per policy instead of leaving envelopes dangling.

Socket Mode ACKs do not replace idempotency. Slack may redeliver or connections may drop at uncertain moments; event receipts still require `event_id`.

Do not write a custom WebSocket protocol when the Java Slack SDK or Bolt SDK already manages connections, envelopes, and ACKs. Use the SDK abstractions while retaining event filters and idempotency at the application layer.

## 11. Authenticating HTTP Events API Before Filtering Messages

With HTTP Events API, the endpoint must verify the Slack signature using the Signing Secret before processing content. Typical procedure:

1. Read the exact intact raw request body.
2. Extract `X-Slack-Request-Timestamp` and `X-Slack-Signature`.
3. Verify the timestamp falls within the allowed window to reduce replay risk.
4. Compute HMAC SHA-256 per Slack's rules.
5. Compare signatures in constant time.
6. Only after verification should you parse and trust the event.
7. Save the receipt or ignore outcome.
8. Return 2xx promptly.

Never use `event.user`, `bot_id`, or `app_id` from an unverified request to make authorization decisions or trigger side effects.

Never log the Signing Secret or full signatures. When a request signature fails, reject the request and emit a safe metric.

When using Slack Bolt for Java, prefer the library's built-in middleware/request verification for your deployed version. Never bypass signature verification just because the endpoint sits behind an API gateway or internal network.

## 12. Java/Spring Handler Example

Separate event classification from business handlers so every event passes through a uniform policy.

Example:

~~~java
public enum EventDisposition {
    PROCESS,
    IGNORE_SELF,
    IGNORE_UNSUPPORTED,
    DUPLICATE
}
~~~

Classifier:

~~~java
public class SlackEventClassifier {
    private final OwnMessageFilter ownMessageFilter;

    public SlackEventClassifier(OwnMessageFilter ownMessageFilter) {
        this.ownMessageFilter = ownMessageFilter;
    }

    public EventDisposition classify(
            SlackEventEnvelope envelope,
            SlackInstallationIdentity identity
    ) {
        if (envelope == null || envelope.event() == null) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        SlackMessageEvent event = envelope.event();

        if (!"message".equals(event.type())) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        if (ownMessageFilter.isOwnMessage(event, identity)) {
            return EventDisposition.IGNORE_SELF;
        }

        if ("message_deleted".equals(event.subtype())) {
            return EventDisposition.IGNORE_UNSUPPORTED;
        }

        return EventDisposition.PROCESS;
    }
}
~~~

The classifier above is a minimal example. For `message_changed`, extract the author and content from the new message object per the event schema; do not apply this abbreviated model directly unless adapters map it accurately.

Ingress service:

~~~java
public EventIntakeResult handleVerifiedEvent(
        SlackEventEnvelope envelope
) {
    SlackInstallationIdentity identity =
        installations.findByTeamId(envelope.teamId())
            .orElseThrow(UnknownInstallationException::new);

    if (!identity.appId().equals(envelope.apiAppId())) {
        throw new InvalidSlackAppException();
    }

    EventDisposition disposition =
        classifier.classify(envelope, identity);

    return eventIntakeService.persistAndRoute(
        envelope,
        disposition
    );
}
~~~

`UnknownInstallationException`, `InvalidSlackAppException`, `EventIntakeService`, and repositories are application-defined components. HTTP signature verification must run before this method; with Socket Mode, validate app/workspace and envelope per SDK rules before calling.

The event persistence service should ensure:

- Unique `event_id`.
- `IGNORE_SELF` is recorded without creating a business job.
- `DUPLICATE` does not re-run handlers.
- `PROCESS` writes the event and outbox job atomically.
- ACK happens only after the event is saved or conclusively identified as duplicate/ignored.

## 13. Preventing Loops at the Business Layer

Own-message filtering stops the bot from replying to messages it authored, yet idempotency is still needed in business handlers.

For instance, a user posts a message requesting "create incident". Slack may retry the same event. Having only a self-filter without event deduplication can cause the handler to create two incidents.

Use idempotency keys:

~~~text
slack-event:{team_id}:{event_id}
~~~

If business rules allow only one action per message:

~~~text
slack-action:{team_id}:{channel_id}:{message_ts}:{action_type}
~~~

The two keys serve different purposes:

- The event key prevents a single event delivery from being processed multiple times.
- The business action key prevents multiple distinct events from triggering the same business action when policy requires.

Do not use an overly broad key such as `channel_id + user_id` because users can post many valid messages in the same channel.

When a handler creates a notification, store `origin_event_id` in the notification job so it can be traced back to its source. When a bot-created message echoes back, the self-filter stops it immediately; origin IDs help audit the processing chain and detect loops spanning multiple services.

## 14. Logging and Metrics to Detect Loops

Not every loop is caught by a single bot ID comparison. There may be identity misconfigurations, intermediary apps, or business loops spanning multiple services.

Suggested metrics:

| Metric | Purpose |
|---|---|
| `slack_events_received_total` | Total events received |
| `slack_events_duplicate_total` | Duplicate event deliveries |
| `slack_events_ignored_self_total` | Messages authored by the app itself |
| `slack_events_ignored_bot_total` | Bot messages dropped per policy |
| `slack_events_processed_total` | Events processed by business logic |
| `slack_events_ack_latency_seconds` | Duration from receipt to ACK |
| `slack_events_retry_total` | Count of Slack delivery retries |
| `slack_event_queue_age_seconds` | Age of events waiting for processing |
| `slack_notification_per_origin_event_total` | Notifications generated from a single source event |

You can alert if a single `origin_event_id` spawns more notifications than a reasonable threshold or if self-message rates spike abnormally.

Safe logs should include:

- `event_id`.
- `team_id`/workspace ID.
- `channel_id`.
- `event.type` and `subtype`.
- `user`, `bot_id`, `app_id` if present.
- `disposition` and reason code.
- `origin_event_id`/`notification_id` if present.
- ACK latency and processing duration.

Do not log bot tokens, the Signing Secret, webhook URLs, or full message bodies if they may contain sensitive data. Use correlation IDs to connect ingress, worker, and sender logs.

## 15. Testing Filters and Event Lifecycles

Test identity policies, idempotency, ingress, and business handlers independently.

| Scenario | Data | Expected Result |
|---|---|---|
| Message sent by current bot | `event.bot_id` belongs to installation | `IGNORE_SELF` |
| Message sent by current app | `event.app_id` matches app ID | `IGNORE_SELF` |
| Message from current bot user | `event.user` in bot user IDs | `IGNORE_SELF` |
| Message sent by human | User ID not in bot identity | Eligible for `PROCESS` |
| Message from another bot | Bot ID does not belong to current app | Follow bot policy/allowlist |
| `api_app_id` matches receiving app | Valid envelope | Do not conclude the message was authored by the app |
| Same `event_id` retried | Receipt already exists | `DUPLICATE`, no side effects run |
| Same message edited | Event subtype `message_changed` | Run edit policy, do not treat as new message |
| Thread message sent by bot | `thread_ts` present, author is current bot | `IGNORE_SELF` |
| Message from another workspace | Team ID differs from installation | Resolve distinct identity or reject |
| Invalid HTTP signature | Signature mismatch | Reject before business handler |
| Duplicate Socket Mode envelope | Event ID already has a receipt | ACK and skip duplicate processing |
| Worker crashes after saving receipt | Event already has outbox/job | Resume processing after restart |
| Multiple bots replying back and forth | Bot ID not in allowlist | Drop or block per policy |

Unit test example:

~~~java
@Test
void ignoresMessageFromOwnBot() {
    SlackMessageEvent event = new SlackMessageEvent(
        "message",
        "bot_message",
        "U012BOTUSER",
        "B012OURBOT",
        "A012OURAPP",
        "C012SUPPORT",
        "1765600000.000100",
        null,
        "Notification sent"
    );

    SlackInstallationIdentity identity =
        new SlackInstallationIdentity(
            "T012ABCDEF",
            "A012OURAPP",
            Set.of("B012OURBOT"),
            Set.of("U012BOTUSER")
        );

    assertThat(filter.isOwnMessage(event, identity)).isTrue();
}
~~~

Another vital test ensures user messages are not dropped simply because the envelope's `api_app_id` is the application's own app:

~~~java
@Test
void apiAppIdDoesNotMeanMessageWasAuthoredByTheApp() {
    SlackMessageEvent event = new SlackMessageEvent(
        "message",
        null,
        "U045HUMAN",
        null,
        null,
        "C012SUPPORT",
        "1765600001.000200",
        null,
        "Please investigate payment-api"
    );

    SlackInstallationIdentity identity =
        new SlackInstallationIdentity(
            "T012ABCDEF",
            "A012OURAPP",
            Set.of("B012OURBOT"),
            Set.of("U012BOTUSER")
        );

    assertThat(filter.isOwnMessage(event, identity)).isFalse();
}
~~~

Model names and test frameworks are examples. Add tests for the actual subtypes the application subscribes to and event payloads captured from a test workspace.

## 16. Common Implementation Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Comparing envelope `api_app_id` to identify author | Wrongly drops user messages | Inspect `event.app_id`, `bot_id`, `user` |
| Relying on bot display name | Name changes or collisions cause misfiltering | Use Slack IDs |
| Dropping all bot-subtype messages | Loses events from valid integrations | Use own identity or allowlist |
| Filtering bot messages in channels but forgetting threads | Bot can reply to itself in threads | Apply filter to all message events |
| ACKing after calling Slack API | Misses ACK deadline, Slack retries | Persist/ignore then ACK fast |
| ACKing before saving event | Event can be lost on process restart | Persist durably before ACK |
| Not deduplicating `event_id` | Retries cause duplicate side effects | Unique constraint and receipt |
| Using `channel + ts` instead of `event_id` for delivery | Confuses edits/replies with retries | Use event ID for delivery dedupe |
| Filtering only self-messages without filtering other bots | Bot-to-bot loops can occur | Bot policy/allowlist/causal markers |
| Relying solely on metadata | Transports or events may not return markers as expected | Combine identity, event ID, and tests |
| Logging entire payloads | Can leak private content or secrets | Log necessary metadata and reason codes |

## 17. Pre-Activation Checklist for Message Event Handlers

- [ ] Distinguished receiving app's `api_app_id` from author's `event.app_id`.
- [ ] Stored bot IDs and bot user IDs per workspace/installation.
- [ ] Filter checks `event.app_id`, `event.bot_id`, and `event.user`.
- [ ] Self-filter runs prior to business side effects.
- [ ] Thread messages also pass through the self-filter.
- [ ] Explicit policy exists for messages from other bots.
- [ ] `message_changed` and `message_deleted` events have dedicated handlers/policies.
- [ ] `event_id` has a unique constraint to prevent duplicate retries.
- [ ] HTTP Events API signatures are verified before processing.
- [ ] HTTP endpoint ACKs on time after persisting/ignoring.
- [ ] Socket Mode ACKs the right envelope per the SDK.
- [ ] Events and outboxes are persisted durably before ACKing when required.
- [ ] Logs include reason codes without credentials or sensitive message bodies.
- [ ] Metrics track self-messages, duplicates, ACK latency, and queue age.
- [ ] Tested with user messages, own bot messages, other bots, and thread replies.

## 18. Implementation Principles

To prevent an application from processing messages it sent itself, determine the author from message event fields—`app_id`, `bot_id`, and `user`—matched against stored identities for the right workspace. Never confuse the envelope's `api_app_id` with the message-authoring app; that field represents the app receiving the event.

Place the self-filter before business handlers, yet still ACK valid events and record `IGNORED_SELF`. Use `event_id` with a unique constraint to guard against duplicate retries; handle new messages, edits, deletions, and thread replies separately. For other bots, adopt an allowlist or human-only message policy as required by the product.

HTTP Events API requires signature verification and fast ACKs; Socket Mode requires envelope ACKs per the SDK. Persist events/outboxes durably before ACKing if processing must survive restarts. Combine identity filtering, idempotency, causal tracking, and metrics to stop both self-reply loops and loops across multiple applications.

## 19. Official References

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [Events API request URLs and retries](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Message event](https://docs.slack.dev/reference/events/message/)
- [bot_message subtype](https://docs.slack.dev/reference/events/message/bot_message/)
- [Slack message object](https://docs.slack.dev/reference/objects/message/)
- [bots.info](https://docs.slack.dev/reference/methods/bots.info/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)

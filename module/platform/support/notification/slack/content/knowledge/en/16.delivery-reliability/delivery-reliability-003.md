# Deduplication Keys by Event, Recipient, and Notification Purpose

In the `SUPPORT_NOTIFICATION_SLACK` module, a business event may be replayed by a message broker, reprocessed after a timeout, or received nearly simultaneously by multiple Java/Spring instances. If each receipt creates a new Slack message, the channel will receive multiple identical alerts. The sender needs a deduplication key to identify the same notification intent and create only one delivery record for that intent.

An appropriate key is typically defined by three components: **event**, **recipient**, and **notification purpose**. The same event sent to two channels represents two valid deliveries; the same event sending one incident-opened notification and one incident-resolved notification also represents two distinct intents. Conversely, a broker redelivering the same event to the same recipient for the same purpose must be treated as a duplicate.

## Why is a deduplication key needed?

An alert source may resend an event for several reasons:

- The message broker redelivers when a consumer fails to ACK or restarts.
- A business API receives duplicate requests due to client retries.
- The Slack sender worker times out without knowing whether Slack received the message.
- Multiple instances process the same event within a short interval.
- An operator replays a record to recover from an incident.

Without a stable key, each reprocessing could create a new notification. Recipients see the same content repeated multiple times and struggle to tell whether it is a new alert or just a redelivery.

A deduplication key helps the application recognize the same **send intent** before creating a notification record. It does not guarantee Slack will display only one message in every scenario: Slack Web API and Incoming Webhooks do not provide a general-purpose idempotency key for all send operations. Therefore, database keys must be combined with delivery state tracking and a policy for handling unknown outcomes after timeouts.

## Constructing the key from three components

| Component | Represents | Example |
| --- | --- | --- |
| Event (`event_id`) | A business state change with a stable identity | `INC-2048:opened:v1`, `DEPLOY-771:completed` |
| Recipient (`recipient`) | Specific workspace and target | Team `T0123` with channel `C0456`; or user ID in a workspace |
| Purpose (`purpose`) | The type of notification the application wants to send | `INCIDENT_OPENED`, `INCIDENT_RESOLVED`, `DEPLOYMENT_FAILED` |

A logical key can be represented as follows:

```text
event_id       = INC-2048:opened:v1
team_id        = T0123456789
recipient_type = CHANNEL
recipient_id   = C0123456789
purpose        = INCIDENT_OPENED
```

If this exact combination appears again, the application treats it as the same send intent. If one of the components changes, it may be a different send intent and should be evaluated according to business rules.

Examples:

| Event | Recipient | Purpose | Deduplication result |
| --- | --- | --- | --- |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_OPENED` | Create one notification |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_OPENED` | Duplicate, do not create a second notification |
| `INC-2048:opened:v1` | `T1/C2` | `INCIDENT_OPENED` | Separate notification for the second channel |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_RESOLVED` | Different purpose, separate notification created |
| `INC-2048:opened:v2` | `T1/C1` | `INCIDENT_OPENED` | Different event version, if business defines it as a new notification |

Do not use message content alone as the key. Two different events can produce identical text; conversely, the same event can be re-rendered with a different timestamp or wording. The key must be based on business identity, not display strings.

## Choosing a stable event identifier

`event_id` must be generated once at the event origin and preserved across all redeliveries. If the message broker provides a stable event ID, use that ID along with the tenant or origin. If the application generates events itself, persist the ID in the same transaction as the business change and outbox.

Do not generate a new UUID every time a consumer receives a redelivered message. Doing so makes each retry look like a completely new event and renders the deduplication key useless.

When the source system has no event ID, derive a stable business key from the object identity and the state transition. For instance, `incident_id + transition_sequence` can identify an incident open or close transition. Do not use the current timestamp as the sole differentiator, because reprocessing the same event would receive a different timestamp.

If an object undergoes multiple transitions of the same type, a sequence or version is required to distinguish them. For example, an incident that is opened, closed, and reopened needs distinct event IDs. Using only `incident_id + INCIDENT_OPENED` would inadvertently block a legitimate reopen.

## Identifying recipients by Slack ID

Recipients must be normalized to a stable identifier within the right workspace:

- For channels: use `team_id` together with `channel_id`.
- For users: use `team_id` together with `user_id`, or the conversation ID if business rules define the target as a specific DM.
- For Incoming Webhooks: use a stable internal recipient key bound to the managed webhook configuration; do not use the webhook URL itself as a key because the URL is a secret.

Do not use channel names like `#alerts`, display names, or emails as primary identifiers. Names can change or are not unique across workspaces. With the Web API, `channel_id` is the value passed to `chat.postMessage`; for DMs, clearly decide whether the application deduplicates by user or by conversation so two different recipient meanings are not mixed.

If a route key `production-critical` maps to a channel ID, decide whether the deduplication key follows the logical route or the actual destination. Typically, using the actual team ID and recipient ID prevents the same channel from receiving duplicates merely because a route alias was renamed. If business rules require two route aliases to be treated as two separate purposes, intentionally include the route key in the purpose or route scope component.

## Notification purpose must use a stable code

`purpose` describes the reason for sending, not the display text. Define a stable enum or business code, for example:

```java
public enum SlackNotificationPurpose {
    INCIDENT_OPENED,
    INCIDENT_UPDATED,
    INCIDENT_RESOLVED,
    DEPLOYMENT_STARTED,
    DEPLOYMENT_COMPLETED,
    DEPLOYMENT_FAILED
}
```

Do not use display titles such as `"Production Alert"` as the purpose. Copy and language may change, while the purpose code needs to stay stable so historical data remains comparable.

If the same notification type needs to be resent intentionally, represent the new issuance with an event version, occurrence number, or an audited resend request ID. Do not append the current timestamp to the key on every send just to bypass deduplication.

## Representing the key as separate database columns

Whenever possible, store each component as a column and place a unique constraint on the combination. This makes querying and conflict inspection easier and avoids bugs from delimiter-based string concatenation.

PostgreSQL example:

```sql
CREATE TABLE slack_notification_intent (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    recipient_type VARCHAR(20) NOT NULL,
    recipient_id VARCHAR(120) NOT NULL,
    purpose VARCHAR(80) NOT NULL,
    event_version VARCHAR(80) NOT NULL DEFAULT '1',
    payload JSONB NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id,
        event_id,
        team_id,
        recipient_type,
        recipient_id,
        purpose,
        event_version
    )
);
```

The columns in the unique constraint identify a single send intent. `tenant_id` prevents two independent tenants with the same event ID from accidentally blocking each other. `event_version` is needed if the same event has separate notification versions; if `event_id` already includes the version, this field can be omitted to avoid storing redundant information.

If you need to produce an `idempotency_key` string to pass between services, serialize the components in a canonical format with well-defined rules and then hash them, e.g., SHA-256. Do not arbitrarily concatenate strings with `:` if components may contain that character. Even when using a hash, still store the original components for investigation and enforce the database unique constraint on the normalized key.

## Atomic notification creation to prevent race conditions

Two instances can receive an event simultaneously and both check that the key does not exist. If both insert without a unique constraint, two notifications will be created. A `check-then-insert` pattern in Java is not safe under concurrency.

Let the database enforce uniqueness via a unique constraint and an atomic insert:

```sql
INSERT INTO slack_notification_intent (
    id, tenant_id, event_id, team_id, recipient_type, recipient_id,
    purpose, event_version, payload, payload_hash, status, created_at
)
VALUES (
    :id, :tenant_id, :event_id, :team_id, :recipient_type, :recipient_id,
    :purpose, :event_version, CAST(:payload AS JSONB), :payload_hash,
    'PENDING', now()
)
ON CONFLICT (
    tenant_id, event_id, team_id, recipient_type, recipient_id,
    purpose, event_version
)
DO NOTHING
RETURNING id;
```

If the statement returns an ID, a new notification was created. If no row is returned, a send intent with the same key already exists. The application can read the existing record to check its state and return a duplicate-handled result to the consumer.

Do not delete the existing record and re-insert it simply because the event was delivered again. If the old record is already `SENT`, re-inserting may create a duplicate message. If the old record is `PENDING` or `FAILED`, apply the state machine and controlled replay workflow rather than bypassing the unique key.

## Combining with transactional outbox

When a notification originates from a business change in the same database, create the intent/outbox in the same transaction:

```java
@Transactional
public void openIncident(Incident incident, String eventId) {
    incidentRepository.save(incident);

    for (SlackRecipient recipient : recipientPolicy.forIncident(incident)) {
        SlackNotificationIntent intent = SlackNotificationIntent.pending(
            incident.getTenantId(),
            eventId,
            recipient.teamId(),
            recipient.type(),
            recipient.id(),
            SlackNotificationPurpose.INCIDENT_OPENED,
            incident.getVersion(),
            incident.toSlackPayload());

        intentRepository.insertIfAbsent(intent);
    }
}
```

`insertIfAbsent` must rely on a unique constraint or `ON CONFLICT DO NOTHING`, not an unlocked two-step check-then-insert. If the same event is redelivered by the broker, the database preserves one intent per recipient and purpose.

The worker then claims the intent, sends via Incoming Webhook or Web API, and updates the state. Retries must use the same intent and the same key. Each Slack call can have its own attempt ID, but the attempt ID must not be included in the idempotency key, as that would turn every retry into a new intent.

## Handling the same key with different payloads

One case to detect is having the same event, recipient, and purpose, but a different payload. This can happen if an event source misuses an ID, business data changes after initial creation, or templates are rendered differently.

Store `payload_hash` or payload version to detect this situation. When the key already exists:

- If the payload hash matches, treat it as a normal redelivery.
- If the payload hash differs, record a conflict and investigate the cause.
- Only update the existing payload if the business explicitly defines a coalesce/latest-wins policy and the notification has not yet been sent.
- If a new update needs to be sent, create a new event version or purpose instead of mutating the history of an old intent.

Do not silently overwrite the payload of a notification that is already `SENT`. If a Slack message needs to be updated instead of creating a new message, use a separate message-update workflow with the sent message's `channel_id` and `ts`, along with appropriate API permissions.

## Distinguishing intent deduplication from post-timeout duplicate sends

Two problems are commonly confused:

1. **Duplicate event/intent:** the same event is processed multiple times by consumers. Database unique keys prevent creating multiple intents.
2. **Duplicate delivery:** Slack may have received the message, but the application timed out before saving `SENT`. If the worker retries, Slack may receive an additional message.

A deduplication key by event, recipient, and purpose solves the first problem well. It does not by itself solve the second problem because Slack does not accept that key as a general idempotency token for `chat.postMessage` or Incoming Webhooks.

To reduce the risk of duplicate deliveries:

- Persist the intent before calling Slack and manage attempts separately.
- On timeout, mark the outcome as unknown instead of assuming definite failure.
- Include a short correlation ID or event reference in the message so operators can recognize duplicates.
- Reconcile messages when possible and permitted by read scopes/permissions.
- Choose an explicit retry policy: prioritize not losing alerts or prioritize limiting duplicates, based on the criticality of the notification type.

Do not claim exactly-once delivery solely because the database has a unique constraint. A unique constraint guarantees one logical intent; it cannot create an atomic distributed transaction between the database and Slack.

## Manual replay and intentional resends

Replay is an operational action that may be needed after fixing a token, scope, or channel. Distinguish replaying an unsuccessful intent from intentionally creating a new notification:

| Scenario | Handling |
| --- | --- |
| Event redelivered by broker | Keep event ID, recipient, and purpose unchanged; do not create a new intent |
| `PENDING` intent retried by worker | Keep key unchanged; create a new attempt under the same intent |
| `FAILED` intent after configuration fix | Use an audited replay operation with explicit state policy |
| Need to resend an already `SENT` notification upon operator request | Create a separate resend request/generation, recording requester and reason |
| Business event undergoes a new state transition | Create a new event ID/version or new purpose per the domain model |

Do not append the current timestamp to the key so every replay automatically bypasses deduplication. That defeats the purpose of the key and can cause a retry loop to generate infinite messages.

## Retention period for keys and deduplication data

If intents or deduplication records are deleted too early, an old event replayed later can create a new notification. Key retention must exceed the window in which the source can replay events, worker retries, dead-letter queue processing time, and operational replay windows.

For systems needing long history, a compact deduplication ledger/tombstone can be kept after archiving payloads. Retain identifier fields and terminal states long enough to block duplicates; delete or redact payloads per a separate data retention policy. If partitioning tables by time, ensure the unique constraint remains enforced across the desired deduplication scope; some partitioning schemes require including the partition key in unique indexes, which can alter deduplication semantics.

Do not set a TTL shorter than the retry horizon merely to save storage. If a key expires before the broker stops replaying, the same event may be treated as new again.

## Testing deduplication keys

Unit tests should verify component normalization and key construction rules. Repository integration tests should run concurrently to verify the unique constraint works in practice.

| Scenario | Expected result |
| --- | --- |
| Same event, recipient, and purpose received twice | Only one intent is created |
| Same event sent to two different channels | Two separate intents are created |
| Same event/recipient but different purpose | Two separate intents are created |
| Same event but different tenant | Does not falsely block across tenants |
| Event redelivered by broker with same ID | Key stays unchanged and no new notification is created |
| Same key, different payload hash | Conflict recorded per policy |
| Two workers insert concurrently | Unique constraint allows only one record |
| Retrying an intent | Idempotency key stays unchanged, new attempt created |
| Intentional resend | Has separate generation/request ID and audit |
| Payload deleted but tombstone kept | Old event is still recognized as duplicate within retention window |
| Channel renamed while ID unchanged | Recipient key does not change |
| Route switched to a new channel ID | Recipient identity changes to actual target; policy explicitly determines if new intent is allowed |

For concurrency tests, launch multiple transactions attempting to insert the same composite key simultaneously and verify only one transaction creates the record. For Slack integration tests, confirm application-layer retries do not create a second intent; timeout tests must be simulated separately because actual delivery outcomes may be unknown.

## Implementation principles

- Build the key from a stable event ID, normalized recipient, and fixed purpose code.
- Include tenant/workspace context to avoid collisions between independent scopes.
- Use team ID along with channel ID or user ID; do not use channel names or webhook URLs as recipient identity.
- Use unique constraints and atomic inserts; do not rely solely on check-then-insert in Java.
- Keep the key unchanged across all retries; attempt ID only identifies a single try.
- Detect same key with different payloads and handle per an explicit policy.
- Retain deduplication records longer than the event replay/retry window.
- Audit replays and intentional resends with a separate generation or request ID.
- Distinguish intent deduplication from post-timeout duplicate deliveries; do not claim exactly-once if Slack does not support that guarantee.

A deduplication key by event, recipient, and purpose establishes a clear definition of "the same notification." When event identity is stable, recipients are normalized by Slack ID, purposes use fixed codes, and the database protects the combination with a unique constraint, a Java/Spring application can handle event replays and multiple workers without creating floods of duplicate notifications. Actual delivery to Slack still requires a state machine, controlled retries, and dedicated handling for ambiguous timeouts.

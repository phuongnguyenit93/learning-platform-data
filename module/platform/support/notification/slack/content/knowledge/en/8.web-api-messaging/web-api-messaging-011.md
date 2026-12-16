# Message Metadata, Business Linking, and Readable Workspace Member Data Scope

A Slack notification may need to carry structured data so other applications can understand and process it without parsing human-readable text. For instance, when a support system creates a ticket, an app can post a readable message for staff and attach metadata containing the ticket ID, priority, assignee, and a link back to the ticketing system. Slack and authorized apps can use this structured data to power Activity feeds, route work, or react via the Events API.

This lesson belongs to the **Web API Messaging** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module guides building a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is designing message metadata, linking messages to business data, and determining the exact scopes when an app needs to read workspace member data.

After this lesson, you will be able to:

- Distinguish human-facing message content from application-facing metadata.
- Design stable `event_type` and `event_payload` structures to link messages with tickets, incidents, or tasks.
- Use `source.ref_id` and `source.ref_url` to reference records in business systems.
- Send metadata via `chat.postMessage`, read metadata via the Web API, or receive metadata events via the Events API.
- Distinguish metadata-reading scopes from scopes for reading member profiles, emails, and profile fields.
- Minimize personal data in metadata and grant permissions following least privilege.

## 1. Metadata Adds Context to Messages

The message body is what humans read in a channel or DM. Metadata is structured data attached to the message so Slack and applications understand the underlying business event behind that message. Slack defines metadata with two main fields:

- `event_type`: name of the event category, such as `ticket_created`, `incident_updated`, or `notification`.
- `event_payload`: JSON object carrying event-related data, such as ticket ID, priority, assignee, or status.

For example, the displayed text might say "Ticket SUP-2041 was just created, high priority." Metadata can contain `event_type: ticket_created`, `ticket_id: SUP-2041`, `priority: high`, and the assignee's Slack user ID. An orchestration app can read the payload to send a DM to the right person or update a dashboard without parsing sentences.

Distinguish the two parts clearly:

| Component | Purpose | Primary consumer |
|---|---|---|
| `text` and `blocks` | Present information, instructions, and actions to human readers | Slack members |
| `metadata.event_type` | Categorize the event type | Slack and integrated apps |
| `metadata.event_payload` | Carry structured business data | Integrated apps and automated workflows |

Metadata does not replace `text` or Block Kit. A message with metadata but vague visible text remains confusing for humans. Conversely, a well-styled Block Kit message without metadata may force other systems to scrape and parse text to extract ticket IDs or statuses.

Metadata is not a place for secrets. Treat data attached to a message as readable by apps that have access to the corresponding conversation or events. Never put bot tokens, passwords, session cookies, credentials, payment details, or unnecessary personal data into `event_payload`.

## 2. Designing Event Types and Payloads

`event_type` should describe a stable event category and must not contain per-record values. Examples:

- `ticket_created`: a new ticket was created.
- `ticket_assigned`: the ticket assignee changed.
- `incident_updated`: incident status changed.
- `deployment_completed`: a deployment finished.

Slack accepts letters, digits, underscores, and hyphens in `event_type`; do not use periods or other punctuation. If `event_type` is invalid, Slack may return an `invalid_metadata_schema` warning and ignore the metadata. Record-specific identifiers like `SUP-2041` belong in `event_payload`, not embedded in the event type name.

Payloads should have a consistent structure. Example for a ticket:

```json
{
  "event_type": "ticket_created",
  "event_payload": {
    "schema_version": 1,
    "ticket_id": "SUP-2041",
    "priority": "high",
    "status": "open",
    "assignee_user_id": "U0123456789",
    "source": {
      "ref_id": "SUP-2041",
      "ref_url": "https://support.example.com/tickets/SUP-2041"
    }
  }
}
```

Design principles:

1. Use consistent field names across messages of the same type.
2. Put the source system record ID in `ref_id` or a stable business ID field.
3. Include `schema_version` when payloads may evolve over time.
4. Use Slack user IDs when referencing members; do not rely on display names because names can change.
5. Only send fields needed by consuming apps; avoid copying entire business records into Slack.
6. Validate input data and recipient permissions before sending.

Do not place dynamic values in `event_type`. To distinguish priority levels, ticket types, or statuses, place them inside the payload so systems can filter and validate by schema.

## 3. Linking Messages with Business Records

A Slack message is typically just a notification for a record stored in another system. `source.ref_id` identifies the source record; `source.ref_url` helps readers or apps open the exact detail page.

For example, when ticket `SUP-2041` is created, the message might display:

```text
New ticket: SUP-2041
Priority: High
Status: Open
Assignee: @linh
Details: https://support.example.com/tickets/SUP-2041
```

The message's metadata carries the same reference:

```json
{
  "event_type": "notification",
  "event_payload": {
    "notification_type": "info",
    "title": "New ticket SUP-2041",
    "source": {
      "ref_id": "SUP-2041",
      "ref_url": "https://support.example.com/tickets/SUP-2041"
    },
    "urgency": "normal",
    "category": "alert"
  }
}
```

Slack provides a standard `notification` metadata schema for notifications requiring user attention without requiring a decision. This metadata can help Slack surface information in Activity feeds. Common fields include `notification_type` (`info`, `warning`, `error`, `success`), `title`, `source.ref_id`, `source.ref_url`, `urgency`, `category`, `expires_at`, and `context`. `title` has a length limit; keep titles short and state the key action or status. For domain-specific notifications, you can use a custom event type such as `ticket_created`.

`ref_url` should link to an authenticated detail page in the source system. Users clicking the link must still log in and pass authorization checks in the business system. Never embed access tokens, session IDs, or secret parameters in the URL. If the path contains personal identifiers, consider using non-sensitive reference IDs instead.

Metadata is correlation data, not proof that a recipient is authorized to view the source record. For example, `assignee_user_id` in the payload only reflects that the source system assigned the task to that user; the app must still verify current assignment and user permissions before sending detailed content via DM.

## 4. Declaring Schemas to Validate Payloads

Apps can send metadata with custom event types without pre-registering event type names. If you want Slack to validate the `event_payload` structure, you can declare the corresponding schema under the `events` section of the app manifest.

Condensed example:

```yaml
settings:
  org_deploy_enabled: true

events:
  ticket_created:
    title: Ticket created
    type: object
    properties:
      schema_version:
        type: number
      ticket_id:
        type: string
      priority:
        type: string
      assignee_user_id:
        type: slack#/types/user_id
    required:
      - ticket_id
```

This is a schema excerpt, not a complete manifest. Declaring `events` in the manifest requires organization-wide deployment settings per Slack requirements. If a payload does not match the declared schema, Slack returns an `invalid_metadata_schema` warning and drops the metadata. Applications should still validate data before calling the API so errors are caught early in the Java/Spring service.

When evolving payloads, maintain backward compatibility with older consumers. Optional fields can be added without breaking existing contracts; if field semantics or types change, increment `schema_version` and migrate consumers on a schedule. Avoid renaming `event_type` simply because a ticket gains a new status.

## 5. Sending Metadata with `chat.postMessage`

Metadata is sent alongside the message via the `chat.postMessage` Web API. The token requires the `chat:write` scope and the bot must have permission to post to the target conversation. Visible content remains in `text` or `blocks`; metadata goes in the `metadata` field.

JSON request example:

```json
{
  "channel": "C0123456789",
  "text": "Ticket SUP-2041 was just created with high priority.",
  "metadata": {
    "event_type": "ticket_created",
    "event_payload": {
      "schema_version": 1,
      "ticket_id": "SUP-2041",
      "priority": "high",
      "status": "open",
      "assignee_user_id": "U0123456789",
      "source": {
        "ref_id": "SUP-2041",
        "ref_url": "https://support.example.com/tickets/SUP-2041"
      }
    }
  }
}
```

The example below uses Spring's `RestClient` to clearly show the JSON sent to the Web API. The token is loaded from a secret manager or environment variable; never store tokens in source code.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
```

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class SlackMetadataPublisher {
    private final RestClient slack;

    public SlackMetadataPublisher(
            RestClient.Builder builder,
            @Value("${slack.bot-token}") String botToken) {
        this.slack = builder
                .baseUrl("https://slack.com/api")
                .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
                .build();
    }

    public String publishTicket(
            String channelId,
            String ticketId,
            String priority,
            String assigneeUserId) {

        Map<String, Object> source = Map.of(
                "ref_id", ticketId,
                "ref_url", "https://support.example.com/tickets/" + ticketId);

        Map<String, Object> eventPayload = Map.of(
                "schema_version", 1,
                "ticket_id", ticketId,
                "priority", priority,
                "status", "open",
                "assignee_user_id", assigneeUserId,
                "source", source);

        Map<String, Object> metadata = Map.of(
                "event_type", "ticket_created",
                "event_payload", eventPayload);

        Map<String, Object> request = Map.of(
                "channel", channelId,
                "text", "Ticket " + ticketId + " was just created.",
                "metadata", metadata);

        SlackPostMessageResponse response = slack.post()
                .uri("/chat.postMessage")
                .contentType(MediaType.APPLICATION_JSON)
                .body(request)
                .retrieve()
                .body(SlackPostMessageResponse.class);

        if (response == null || !response.ok() || response.ts() == null) {
            String error = response == null ? "empty_response" : response.error();
            throw new IllegalStateException("Slack post failed: " + error);
        }

        return response.ts();
    }

    public record SlackPostMessageResponse(
            boolean ok,
            String error,
            String channel,
            String ts) {}
}
```

This example requires Spring Framework with `RestClient` (Spring Framework 6.1 or later). If the project uses an older version, `WebClient` or `RestTemplate` can send the same JSON payload. `channelId` must be a configured, verified conversation ID; `assigneeUserId` must come from trusted assignment data. In a real application, validate formats of `ticketId`, `priority`, and user IDs before building the payload.

Once Slack returns `ok: true`, save `channel` and `ts` alongside the ticket ID or internal `event_id` to reconcile messages. There is no need to persist the entire payload containing member data if only the reference ID and send status are needed.

## 6. Receiving Metadata via the Events API

Apps can subscribe to events to react when metadata is posted, updated, or deleted. Relevant events include:

- `message_metadata_posted`: metadata was posted on a message.
- `message_metadata_updated`: a message's metadata was updated.
- `message_metadata_deleted`: a message's metadata was deleted.

To receive these events, the bot needs the `metadata.message:read` scope. This scope permits reading message metadata in channels to which the bot has been added. It does not grant access to read full member profiles, emails, or the history of every conversation.

Example `event_subscriptions` section in an app manifest:

```yaml
settings:
  event_subscriptions:
    request_url: https://api.example.com/slack/events
    bot_events:
      - message_metadata_posted
      - message_metadata_updated
      - message_metadata_deleted
    metadata_subscriptions:
      - app_id: A0123456789
        event_type: ticket_created
      - app_id: A0123456789
        event_type: incident_updated
```

Each metadata subscription binds to an `app_id` and `event_type` pair. Subscribe only to event types the app actually processes. Slack supports wildcards in certain places, but avoid subscribing to all apps or all event types without a clear requirement; broad subscriptions increase the volume of data the app must ingest and govern.

The Events API endpoint must verify requests using Slack's Signing Secret, handle retries, and prevent duplicate processing using `event_id`. Do not trust event contents merely because a request reached the endpoint. Upon receiving `message_metadata_posted`, verify `team_id`, `api_app_id`, `event_type`, conversation ID, and record ID before triggering business actions.

## 7. Reading Metadata via the Web API

If you need to read back metadata from messages in a conversation, call `conversations.history` with `include_all_metadata=true`. The response will include the `metadata` field on each message that has metadata.

Example request:

```http
GET https://slack.com/api/conversations.history?channel=C0123456789&include_all_metadata=true
Authorization: Bearer ${SLACK_BOT_TOKEN}
```

This operation requires the history scope matching the conversation type:

| Conversation type | History scope |
|---|---|
| Public channel | `channels:history` |
| Private channel | `groups:history` |
| One-to-one DM | `im:history` |
| Group DM | `mpim:history` |

A bot token can only read conversations where the bot is a member, given the corresponding scope. `metadata.message:read` is used for metadata event triggers; it does not substitute for history scopes when the app calls `conversations.history`. Conversely, history scopes do not automatically grant permission to read member profiles or emails.

When reading history, use cursors for pagination and bound the time window or message count fetched. Do not scan the entire workspace history just to find a single ticket if the app already persisted the root message's `channel` and `ts`. Use internal reference IDs to locate data more efficiently and minimize processed messages.

## 8. Scopes Determine Which Workspace Member Data Can Be Read

Metadata may include a Slack user ID to link an event to an assignee, but that does not grant permission to read that person's profile. Each category of member data is governed by its own scope.

| Scope | Data or operation | Related APIs |
|---|---|---|
| `users:read` | View members and basic profile fields returned by APIs | `users.info`, `users.list`, `users.getPresence`, `bots.info` |
| `users:read.email` | Access email addresses and look up users by email | `users.lookupByEmail`; combined with `users:read` when email fields are needed from `users.info` or `users.list` |
| `users.profile:read` | Read detailed profiles, custom profile fields, and custom status | `users.profile.get`, `team.profile.get` |
| `metadata.message:read` | Receive message metadata events in channels the bot joined | `message_metadata_posted`, `message_metadata_updated`, `message_metadata_deleted` |
| `channels:history`, `groups:history`, `im:history`, `mpim:history` | Read message history for the corresponding conversation type | `conversations.history` |

Key points when granting scopes:

- `users.lookupByEmail` requires `users:read.email`. This method returns user profiles matching an email and user ID.
- `users.lookupByEmail` does not support custom bot users; if the app uses that bot type, maintain another managed source of user ID mappings.
- `users.info` and `users.list` use `users:read`. If the `email` field is needed in these user objects, add `users:read.email`.
- `users.profile.get` uses `users.profile:read` to read detailed profiles, including custom fields configured by the workspace. These fields may contain job titles, phone numbers, or other member-supplied info.
- `metadata.message:read` applies only to message metadata events. Do not assume this scope permits reading emails, phone numbers, or custom profile fields.
- History scopes permit reading messages in conversations the token can access; they do not open read access to the entire workspace directory.

Slack has bot scopes and user scopes. Bot scopes allow the app to act under bot identity; user scopes allow acting on behalf of an authorizing user, bounded by what that user can access. When building alerting systems, prefer bot scopes for automated app notifications. Never use user tokens to widen access to personal data beyond approved purposes.

## 9. Evaluating Data Scope Before Requesting Permissions

Before adding scopes, list the exact operations the application genuinely needs:

1. Only sending messages with metadata: `chat:write`.
2. Receiving metadata events: add `metadata.message:read` and subscribe to the exact event types.
3. Reading metadata from conversation history: matching history scope, bot membership, and `include_all_metadata=true`.
4. Looking up someone by email: `users:read.email`.
5. Reading basic profiles or member lists: `users:read`.
6. Reading custom profile fields: `users.profile:read`.

Do not request `users:read`, `users:read.email`, or `users.profile:read` merely because the metadata payload has an `assignee_user_id` field. A user ID is already enough to mention a recipient in some cases; if a display name is needed, consider existing internal data sources or call profile APIs only with approved scopes.

For example, suppose an app only needs to post new tickets to a support channel and let another app handle `ticket_created` events. The needed permissions might be `chat:write` to post messages and `metadata.message:read` to receive metadata events in channels the bot joined. If the app does not read user profiles or emails, do not add profile scopes just to enrich payloads.

If the app needs to display an assignee's name, first check whether the name already exists in the business system and can be displayed per internal policy. If it must be fetched from Slack, `users:read` may suffice for basic user data; if email or custom profile fields are required, evaluate the corresponding scopes separately. Store only necessary fields and set explicit retention limits.

## 10. Privacy and Metadata Quality

Metadata may be consumed by multiple apps. Therefore, apply these principles:

- Never put tokens, passwords, cookies, API keys, or URLs containing credentials in `event_payload`.
- Avoid sending emails, phone numbers, addresses, or HR data when reference IDs and user IDs are enough.
- Do not treat metadata as private storage or an access-control mechanism.
- Subscribe only to necessary event types and app IDs; avoid broad wildcards without specific need.
- Validate that `ref_url` belongs to an allowed business domain; avoid generating arbitrary links from input data.
- Verify user IDs, ticket IDs, and recipient permissions before executing automated actions.
- Do not trust metadata as the single source of truth; for critical business decisions, verify current state in the source system.
- Limit logged data; log `event_id`, `event_type`, processing outcome, and error codes, not entire payloads containing personal data.

Metadata can become stale if a ticket changes assignee or closes after the message was posted. When a consumer receives an event, re-read the source record if decisions depend on current state. Metadata is a point-in-time context snapshot from when the message was sent, not an automatically synchronized replica of the business database.

## 11. Error Handling and Retries

Errors when sending or reading metadata must be classified by stage:

| Error or status | Possible cause | Handling guidance |
|---|---|---|
| `invalid_metadata_schema` warning | Malformed `event_type` or payload violates declared schema | Check event type name, payload version, and manifest schema |
| `missing_scope` | Token lacks `chat:write`, history scope, or `metadata.message:read` for the operation | Identify the exact failing method and grant minimum scope; reinstall app if scopes changed |
| `not_in_channel` or `no_permission` | Bot lacks access to the conversation | Invite bot to the appropriate channel or verify membership; do not reroute sensitive payloads elsewhere |
| `channel_not_found` | Wrong conversation ID, different workspace, or no longer exists | Check destination config and installation/workspace |
| `invalid_auth` | Wrong, revoked, or mismatched-workspace token | Inspect secrets and runtime token; do not log token |
| HTTP `429` | Rate limit exceeded | Honor `Retry-After`, bounded retry |
| HTTP `5xx` or timeout | Transient error or uncertain outcome | Exponential backoff with jitter; record `UNKNOWN` when unsure whether message was created |

The Events API may redeliver an event if the endpoint does not respond successfully in time. Use `event_id` for deduplication. When a consumer creates a ticket or sends a DM, persist processing status by event ID or record ID so duplicate events do not trigger unintended duplicate actions.

When metadata is invalid, do not infinitely retry the same payload. Log the warning or error, fix the schema or source data, and resend via a controlled flow. For HTTP `429`, honor `Retry-After`; for network errors, apply bounded retries and reconcile before resending to avoid duplicate notifications.

## 12. Testing Message Metadata and Member Permissions

Unit tests should verify payloads match the schema, `event_type` is stable, `source.ref_id` matches the business ID, and `source.ref_url` belongs to an allowed domain. JSON serialization can be tested without sending real messages.

Important test cases:

1. `chat.postMessage` sends `text`, `blocks`, and metadata together.
2. `event_type` contains only valid characters and payload includes all required fields.
3. Payload contains no tokens, emails, or unnecessary personal data.
4. Message has `source.ref_id` and `source.ref_url` pointing to the right business record.
5. Metadata events are received only for registered app IDs and event types.
6. A bot not in a channel cannot read metadata from that channel's history.
7. Missing `metadata.message:read` prevents metadata event triggers; do not confuse it with history scopes.
8. `conversations.history` only returns message history per matching history scopes and membership.
9. `users:read.email` is not requested if the app does not need emails; `users.profile:read` is not requested if custom profiles are not read.
10. Duplicate event deliveries do not create duplicate tickets, DMs, or updates.
11. HTTP `429` honors `Retry-After`; transient errors have bounded retries.
12. Logs contain no tokens or full sensitive metadata payloads.

Integration tests should use a sandbox Slack workspace, a bot-dedicated channel, and a mock consumer app or test Events API endpoint. Test both when the bot has been invited and has not been invited to the channel. Never use real employee data or production channels to test metadata and profile reading permissions.

## 13. Application Example in a Support System

When the request management system creates ticket `SUP-2041`, the Spring service sends a message to `#support-alerts`. The `text` states the ticket ID, priority, and required action; metadata attaches `event_type: ticket_created`, `ticket_id`, `priority`, `assignee_user_id`, and `source.ref_url`.

A triage app subscribes to `ticket_created` via the Events API. Upon receiving metadata, it validates `event_id`, `team_id`, app ID, and event type, then re-reads the ticket from the support system to confirm the ticket is still open and the assignee has not changed. If it needs to send a DM, the app verifies the user ID and permission before opening the conversation. If it needs to display the assignee's name, it calls profile APIs only with scopes granted for that purpose.

If a dashboard only needs to read metadata from a channel, it can use `conversations.history` with `include_all_metadata=true` and the appropriate history scope. The bot must be a member of the channel. The dashboard does not need `users.profile:read` if it only displays user IDs; request profile scopes only when actually fetching names, titles, or custom fields from Slack.

This design keeps messages rich with business context, enables other systems to process by event type, and keeps access to member data independently controlled. When a ticket changes, the source system remains the authority for current state; metadata simply helps applications locate the right record and understand the event that occurred.

## References

- [Slack: Using message metadata](https://docs.slack.dev/messaging/message-metadata/)
- [Slack: `metadata.message:read` scope](https://docs.slack.dev/reference/scopes/metadata.message.read/)
- [Slack: `users:read` scope](https://docs.slack.dev/reference/scopes/users.read/)
- [Slack: `users:read.email` scope](https://docs.slack.dev/reference/scopes/users.read.email/)
- [Slack: `users.profile:read` scope](https://docs.slack.dev/reference/scopes/users.profile.read/)
- [Slack: `conversations.history` method](https://docs.slack.dev/reference/methods/conversations.history/)

## Conclusion

Message metadata allows applications to attach structured event types and payloads to messages to link with tickets, incidents, or tasks in business systems. `source.ref_id` and `source.ref_url` provide stable references back to source records; `text` and Block Kit continue handling human-readable content. Use `metadata.message:read` for metadata event triggers, history scopes for reading message history, and `users:read`, `users:read.email`, `users.profile:read` strictly for the member data requiring access. Metadata is neither a security mechanism nor a single source of truth; send only necessary data, verify recipient permissions, and check current state in the source system before taking action.

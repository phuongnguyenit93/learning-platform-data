# Web API with Bot Token for Routing and Message Management

The Slack Web API is suitable when a Java/Spring application needs to select channels per event, post messages into threads, or manage previously created messages. Instead of posting to a fixed webhook URL, the application calls Slack methods using a bot token and explicitly specifies the channel ID in the request. This integration style provides clearer control over recipients and the message lifecycle, but requires configuring OAuth scopes, channel membership permissions, and carefully protecting the token.

In a Slack notification system, the Web API should sit behind a dedicated integration layer. Business code emits events such as `PaymentFailed` or `SupportTicketEscalated`; the notification layer decides the content and logical recipient; the router maps the recipient to a channel ID; and finally the sender calls the Slack Web API and translates the response into an internal result.

```mermaid
flowchart TD
    A[Business Event] --> B[Notification service]
    B --> C[Create NotificationCommand]
    C --> D[Router: recipientKey]
    D --> E[Allowed Channel ID]
    E --> F[Slack Web API]
    F --> G[chat.postMessage]
    G --> H[Slack workspace]
    H --> I[Response: ok, channel, ts]
    I --> J[Persist delivery result]
    J --> K{Success?}
    K -->|Yes| L[Store ts for update or reply]
    K -->|No| M[Classify error and retry if appropriate]
```

## 1. How Do the Web API and Bot Tokens Work?

The Slack Web API is a collection of HTTP methods for applications to interact with a workspace. Each method performs a specific operation. For example:

| Method | Purpose |
|---|---|
| `chat.postMessage` | Create a new message in a channel or thread |
| `chat.update` | Update a message managed by the application |
| `chat.delete` | Delete a message the bot has permission to delete, typically messages created by the bot itself |
| `conversations.info` | Retrieve information about a conversation when its ID and appropriate scopes are available |
| `conversations.list` | List conversations that the token has permission to view |

A bot token typically has the `xoxb-` prefix. The token is issued when the Slack app is installed into a workspace and represents the application's bot user. Each request sends the token in an HTTP header:

```http
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8
```

Example request to create a message:

```http
POST https://slack.com/api/chat.postMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8

{
  "channel": "C0123456789",
  "text": "Payment PAY-1042 failed. Please check the transaction."
}
```

In a real application, never put sample or real tokens into source code. The example above only illustrates the request structure; the token must be loaded from the deployment environment's secret store.

A successful response typically contains `ok: true`, `channel`, and the `ts` of the newly created message. `ts` is the timestamp identifying the message within the conversation and can be used as `thread_ts` or as a parameter when updating or deleting the message. A response with a successful HTTP status can still contain `ok: false` along with an `error` code; therefore, the application must inspect the response body rather than checking only the HTTP status.

## 2. Creating a Slack App and Granting Least-Privilege Permissions

Before calling the API, a Slack app must be installed into the target workspace. The general configuration process includes:

1. Create or select a Slack app in the appropriate workspace.
2. Enable Bot Token Scopes under OAuth & Permissions.
3. Select the exact scopes matching the methods the application actually calls.
4. Install or reinstall the app into the workspace to apply the new scopes.
5. Retrieve the bot token from OAuth Tokens and store it in the runtime environment's secret manager.
6. Invite the bot to the channels that need to receive notifications, especially private channels.

For flows that only post messages, `chat:write` is usually the baseline scope required. If the application needs to list or look up channels, add the corresponding conversation read scopes for the channel types and data accessed. If posting to public channels that the bot has not joined is required, Slack provides the `chat:write.public` scope; grant this scope only when there is a clear reason. For private channels, the bot must be invited to the channel and the token must have appropriate permissions.

Do not grant broad scopes just to avoid future errors. List the operations the application needs to perform, map each operation to a scope, and verify after installing the app. When changing scopes, you may need to reinstall the app for the token to receive the updated permissions. The mere existence of a token does not mean the bot has permission to post to every channel in the workspace.

Bot tokens and user tokens have different permission semantics. For automated alerting systems, a bot token is usually appropriate because actions are performed under the application's bot identity rather than an individual employee's personal account. Avoid using user tokens to bypass bot permission configuration.

## 3. Routing Notifications by Channel ID

`chat.postMessage` accepts a channel ID in the `channel` field. Avoid using display names like `#payments-alerts` as identifiers in delivery configuration because channel names can change and may not be unique across workspace contexts. Channel IDs are more stable identifiers for integration purposes.

The application should maintain a logical recipient key independent of Slack, for example:

| Recipient key | Example configured Channel ID | Notification type |
|---|---|---|
| `payments-on-call` | `C01PAYMENT01` | Payment failures or reconciliation needed |
| `support-on-call` | `C01SUPPORT01` | Support tickets requiring attention |
| `deployments` | `C01DEPLOY001` | Deployment status |
| `engineering-digest` | `C01ENG00001` | Low-urgency summary information |

The IDs in the table are illustrative data only. Actual IDs must be obtained from the organization's workspace and stored in per-environment configuration.

Example configuration:

```yaml
app:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    channels:
      payments-on-call: ${SLACK_CHANNEL_PAYMENTS}
      support-on-call: ${SLACK_CHANNEL_SUPPORT}
      deployments: ${SLACK_CHANNEL_DEPLOYMENTS}
```

When handling an event, the service only passes a `recipientKey` determined by internal policy. The router looks up that key in a configured allowlist to resolve the channel ID. Do not allow external APIs to pass an arbitrary channel ID directly for sending. This control prevents a notification endpoint from being abused to post into unauthorized channels.

Example command model:

```java
public record NotificationCommand(
    String eventId,
    String recipientKey,
    String text,
    String threadTs
) {}
```

The router can use a `Map<String, String>` to map the recipient key to a channel ID. If the key is not found, return a clear configuration error and record the event for handling. Do not automatically fall back to a default channel, as doing so can leak alert content to the wrong group.

With multiple workspaces or tenants, the mapping must be explicitly scoped by workspace. Do not reuse a channel ID from one workspace with the token of another workspace. If the organization has development, staging, and production environments, separate tokens and channel mappings accordingly to prevent test alerts from appearing in live operations channels.

### Channel Access Permissions

The bot must have permission to access the target channel. For public channels, an administrator or member with appropriate permissions can invite the bot. For private channels, the bot can only access them after being invited. Errors such as `channel_not_found` or `not_in_channel` typically indicate issues with the channel ID, workspace, or membership; continuous retries will not resolve this configuration error.

If the application needs automatic channel discovery, use the conversation methods matching the granted read scopes and filter by internal policy. Avoid listing all channels on every notification send. Typically, channel mappings are managed as deployment configuration or synchronized via a separate controlled job.

## 4. Sending Messages with the Slack Java SDK

The Slack Java SDK provides `MethodsClient` to call the Web API and map responses into Java classes. The SDK avoids manually assembling HTTP headers, endpoints, and JSON for each method. Encapsulate the client in a Spring bean and inject it into the notification sender service.

Configuration example using constructor injection:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@ConfigurationProperties(prefix = "app.slack")
public record SlackProperties(
    String botToken,
    java.util.Map<String, String> channels
) {}

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
class SlackConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

In a real application, validate that the token is non-blank and required channel keys are present at startup. Do not log the properties object because it contains the bot token. Depending on project structure, the record and configuration class can reside in separate files.

The message sender service can be implemented as follows:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class SlackMessageSender {
    private final MethodsClient methods;
    private final Map<String, String> channels;

    public SlackMessageSender(
        MethodsClient methods,
        SlackProperties properties
    ) {
        this.methods = methods;
        this.channels = Map.copyOf(properties.channels());
    }

    public SendResult send(NotificationCommand command) throws Exception {
        String channelId = channels.get(command.recipientKey());
        if (channelId == null || channelId.isBlank()) {
            return SendResult.failure("unknown_recipient", "Recipient is not configured");
        }

        ChatPostMessageResponse response = methods.chatPostMessage(request -> {
            request.channel(channelId).text(command.text());
            if (command.threadTs() != null && !command.threadTs().isBlank()) {
                request.threadTs(command.threadTs());
            }
            return request;
        });

        if (!response.isOk()) {
            return SendResult.failure(response.getError(), "Slack rejected the request");
        }

        return SendResult.success(response.getChannel(), response.getTs());
    }
}
```

The internal result model can hold the information needed for subsequent steps:

```java
public record SendResult(
    boolean success,
    String channelId,
    String messageTs,
    String errorCode,
    String errorMessage
) {
    public static SendResult success(String channelId, String messageTs) {
        return new SendResult(true, channelId, messageTs, null, null);
    }

    public static SendResult failure(String code, String message) {
        return new SendResult(false, null, null, code, message);
    }
}
```

This example focuses on the main flow. Verify package names and method signatures against the Slack Java SDK version declared in your project build. In production code, distinguish network exceptions from API responses with `ok: false`, and avoid returning verbatim sensitive details in `errorMessage`.

## 5. Sending Messages to a Thread

Threads help group related updates into the same conversation. When creating a parent message via `chat.postMessage`, Slack returns `ts`. Store this timestamp alongside a business identifier such as `ticketId`, `paymentId`, or `incidentId`.

To reply in a thread, pass `thread_ts` set to the parent message's timestamp:

```json
{
  "channel": "C0123456789",
  "text": "Started reconciliation for transaction PAY-1042.",
  "thread_ts": "1712345678.000100"
}
```

`thread_ts` must belong to the exact conversation being posted to. Therefore, store both the channel ID and the parent message timestamp. Storing only the timestamp without the channel can make it difficult for the application to determine the destination when a business workflow notifies multiple channels.

An internal correlation table might have these columns:

| Field | Meaning |
|---|---|
| `business_key` | Ticket, payment, or incident ID |
| `workspace_key` | Target workspace |
| `channel_id` | Conversation containing the parent message |
| `root_message_ts` | Timestamp of the parent message |
| `created_at` | Time the association was created |
| `status` | Thread status following the business lifecycle |

By default, replies in a thread do not need to be broadcast as a new channel-level message. Enable the broadcast reply option only when channel-level recipients genuinely need to see that specific update. Otherwise, every update will make the main channel noisy and defeat the purpose of grouping conversations.

If no valid timestamp is available, the application must decide whether to create a new parent message or flag a linking error. Do not reuse a timestamp from another business entity. Verify channel access permissions and parent message state before designing replay workflows.

## 6. Updating and Deleting Messages

When an alert's status needs to be updated, `chat.update` can be used with the channel ID, message timestamp, and new content. For example, an initial message saying "In progress" can later be updated to "Resolved". This gives a single alert a clear lifecycle rather than creating multiple separate messages for the same incident.

General payload for `chat.update`:

```json
{
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "text": "Incident PAY-1042 has been resolved."
}
```

`chat.delete` can delete messages that the bot is permitted to delete, typically messages created by the bot itself. Do not assume the bot can edit or delete other users' messages. Persist `channel` and `ts` immediately after a successful send so subsequent lifecycle operations have the necessary identifiers.

Update or delete messages only when governed by explicit business rules. For example, an alert may be updated when an incident is resolved, whereas an audit notification or a message used as operational evidence may need to be retained under retention policies. Update and delete behavior should be tested with actual bot permissions in a test workspace.

## 7. Building Content with Block Kit

`chat.postMessage` supports sending `text` and `blocks`. Block Kit helps present structured alerts, such as headers, identifier fields, root-cause descriptions, and buttons to open a remediation page.

```json
{
  "channel": "C0123456789",
  "text": "Payment PAY-1042 failed in production",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment Failed"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
        { "type": "mrkdwn", "text": "*Order*\nORD-8821" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Severity*\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Payment gateway rejected the request. Check transaction status before retrying."
      }
    }
  ]
}
```

Keep the top-level `text` meaningful as fallback content when blocks cannot be fully rendered. Use `plain_text` for unformatted data; use `mrkdwn` only when formatting is actually needed. Dynamic content must be sanitized and length-limited. Do not concatenate user input directly into mention syntax; if mentions are required, generate them only from an application-allowed list of IDs. Avoid putting tokens, sensitive personal data, or confidential payment details into blocks.

## 8. Handling Responses and Classifying Errors

When calling the Web API, separate at least three result categories:

1. Success: the HTTP request completes and the response has `ok: true`.
2. Business or permission error: the response has `ok: false` and an `error` code.
3. Communication error: timeout, DNS failure, closed connection, or an error HTTP status.

Some common error codes:

| Error code | Common meaning | Handling |
|---|---|---|
| `invalid_auth` | Token is invalid or no longer active | Check secret and app installation status |
| `missing_scope` | Token lacks the OAuth scope for the method | Add the required scope and reinstall the app |
| `channel_not_found` | Channel ID does not exist in the token's workspace or the bot cannot access it | Verify workspace, ID, and channel view permissions |
| `not_in_channel` | Bot has not joined the target channel | Invite the bot to the channel or adjust mapping |
| `ratelimited` | Method rate limit exceeded | Respect `Retry-After` before retrying |
| `msg_too_long` | Content exceeds allowed limits | Shorten content or move details to an application page |
| `restricted_action` | Workspace or admin policy forbids the action | Escalate to an administrator to review policy |

The exact error name and context must be read from the actual response. Do not map every error to "Slack unavailable", as doing so discards the information needed to fix configuration.

Token errors, missing scopes, wrong channels, and invalid payloads generally do not resolve themselves on retry. Mark them as configuration or data errors, log them safely, and notify the owner. Retrying these errors indefinitely only increases load and generates noisy logs.

## 9. Rate Limits and Safe Retries

Slack enforces rate limits per method and per workspace. When a limit is exceeded, the API may return HTTP 429 and a `Retry-After` header indicating how long to wait before resending. Workers must honor this header; do not retry immediately and do not choose a shorter wait interval.

For transient network errors or HTTP 5xx, exponential backoff with jitter can be used. Set limits on the retry count, total retry duration, and concurrent requests. When limits are exhausted, move the record to a needs-attention state or dead-letter queue so it can be investigated and replayed in a controlled manner.

Example policy:

| Situation | Action |
|---|---|
| HTTP 429 | Wait according to `Retry-After`, then retry if within retry budget |
| HTTP 5xx | Increasing backoff, add jitter, and limit retry attempts |
| Timeout before outcome is known | Mark outcome as uncertain; assess duplicate send risk before retrying |
| `invalid_auth` or `missing_scope` | Stop retrying and request permission configuration fix |
| `not_in_channel` or `channel_not_found` | Check membership and channel mapping |
| Invalid payload | Fix formatter or data before resending |

Timeouts must be handled carefully: Slack may have created the message even though the response did not reach the application. Resending immediately could cause recipients to see two identical alerts. Use `eventId` or a unique notification key to deduplicate on the application side, persist the status of each attempt, and have a reconciliation process when outcomes are uncertain. An internal key prevents processing the same event twice; it does not automatically make `chat.postMessage` idempotent on Slack's side.

Rate limiting also needs coordination across multiple workers. If each worker retries independently without sharing state, all of them may resend simultaneously right after a 429 wave. A concurrency-controlled queue or a per-workspace/method coordinator helps mitigate this thundering-herd effect.

## 10. Protecting the Bot Token

A bot token enables performing actions according to the permissions granted to the application. If the token is leaked, others can use those permissions to interact with the workspace. Therefore:

- Store the token in a secret manager or the deployment platform's secret vault.
- Grant secret read permissions only to services that need to call Slack.
- Do not commit tokens to Git, shared config files, Docker images, or deployment scripts.
- Do not log tokens, `Authorization` headers, config objects containing tokens, or debug URLs that could expose secrets.
- Separate tokens by workspace and environment; never share staging tokens with production.
- Grant least-privilege OAuth scopes and periodically audit the Slack app's permissions.
- Establish a procedure to revoke and rotate tokens upon suspected exposure; update the secret and restart or reload services according to your deployment mechanism.

Example of loading the token via an environment variable:

```yaml
app:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
```

Environment variables are merely the mechanism to pass configuration into the process; in production, the value should be injected by a secret manager or secret management platform. Do not write default token values into config files. When a token is invalid, inspect app status, workspace status, and installation procedures rather than printing the token to logs for diagnosis.

## 11. Testing the Web API Integration

Most of the logic can be tested without sending messages to a real workspace.

**Unit tests for the router:** verify that `payments-on-call` maps to the configured channel ID, nonexistent keys are rejected, and there is no code path allowing an arbitrary channel from an external request.

**Unit tests for the sender service:** mock `MethodsClient` to verify requests contain the expected channel ID, text, blocks, and `thread_ts`; verify `ok: true` responses persist `channel` and `ts`; verify `ok: false` translates into an internal error.

**Permission and API error tests:** simulate `invalid_auth`, `missing_scope`, `not_in_channel`, `channel_not_found`, and `ratelimited`. Verify configuration errors are not retried indefinitely and rate limit errors honor the wait time from the response.

**Integration tests:** when verifying that the Slack app actually works end-to-end, use a test workspace, dedicated bot token, and dedicated test channel. Do not use live production channels in automated tests. After testing, verify the message was created in the intended channel and delete or retain it according to workspace policy.

Key scenarios:

| Scenario | Expected Outcome |
|---|---|
| Payment failure event | Sent to configured payments channel |
| Nonexistent recipient key | Returns configuration error, does not post to a default channel |
| Bot has not joined the channel | Records permission error and requests membership fix |
| Initial message sent successfully | Persists channel ID and `ts` |
| Reply with `thread_ts` | Message appears in the correct thread |
| API returns `ok: false` with successful HTTP status | Records API error, does not mark `SENT` |
| API returns 429 | Waits for exact `Retry-After` before retrying |
| Timeout after sending | Marks outcome as uncertain and applies duplicate prevention |

## 12. End-to-End Walkthrough Example

Suppose the support system emits a `SupportTicketEscalated` event with `eventId`, `ticketId`, priority, and remediation URL. The notification service builds a concise message, selects the `support-on-call` recipient key, and passes the command to the sender. The router looks up the channel ID in the production workspace configuration. The Slack Java SDK calls `chat.postMessage` using the bot token loaded from the secret manager.

If the response has `ok: true`, the application stores `channel` and `ts` alongside the ticket ID. When subsequent ticket updates occur, the application uses the stored timestamp as `thread_ts` to reply in the right thread. When the ticket is resolved, depending on policy, the bot can update the original message using `chat.update` to reflect the final status.

If the API returns 429, the worker schedules a retry after the duration specified in `Retry-After`. If the response reports `not_in_channel`, the application records a permission error and requests inviting the bot to the channel. If the token lacks a scope, an administrator updates the OAuth scopes and reinstalls the app per procedure. If a timeout makes it unclear whether Slack received the message, the system marks the status as uncertain and reconciles before resending to limit duplicate alerts.

With this organization, ticket-handling code only emits events and selects a logical recipient. The Slack integration layer takes responsibility for channel mapping, bot token authentication, sending and managing messages, tracking responses, and error handling. When channels change or routing rules are adjusted, the application can update configuration and policies without modifying the event-producing business flows.

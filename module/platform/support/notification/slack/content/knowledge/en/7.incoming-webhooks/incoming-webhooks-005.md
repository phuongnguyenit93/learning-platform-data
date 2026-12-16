# Channel, Username, and Icon Bound to Webhook Configuration and Override Limits

A Slack Incoming Webhook is a pre-configured posting endpoint. When creating a webhook for a Slack app, an administrator selects the target workspace and channel; the display identity of notifications is also tied to the app configuration. Therefore, a request sent to a webhook URL is not a command that can arbitrarily choose a channel, username, or icon per message.

With modern app-based Incoming Webhooks, channel, username, and icon are managed in the Slack app/webhook configuration. You should not send extra fields like `channel`, `username`, `icon_url`, or `icon_emoji` expecting them to override that configuration. If a Java/Spring application needs to select channels dynamically by event type, the Slack Web API with `chat.postMessage` is usually the better choice. If you want to stick with Incoming Webhooks, create and manage a dedicated webhook for each approved destination.

## 1. A Webhook URL Is Bound to One Destination

An Incoming Webhook provides an HTTPS URL for the application to send HTTP POST requests with JSON payloads. The URL is created in the Slack app configuration and linked to a workspace installation and the chosen target channel. When the application calls that URL, Slack receives the payload and posts the message according to the webhook configuration.

You can think of the configuration as a fixed mapping:

```text
Webhook URL A  -> Company Workspace -> #deployments
Webhook URL B  -> Company Workspace -> #support-alerts
Webhook URL C  -> Sandbox Workspace -> #dev-notifications
```

Each URL represents a configured destination. The payload can vary content, blocks, attachments, and certain supported display options, but should not be viewed as a place to change the target channel or sender identity. Having a URL does not mean the application can post to any channel in the workspace.

The webhook URL is also a secret. Anyone possessing the URL can attempt to use it to post content to the configured destination. Store the URL in a secret manager or environment secret store, do not commit it to Git, do not log it, and revoke/regenerate it if exposed.

## 2. Where Are Channel, Username, and Icon Configured?

These three attributes determine where readers see notifications and under what identity.

| Attribute | Role | Where Managed for App-Based Incoming Webhooks | Overridable per Payload? |
|---|---|---|---|
| Channel | Conversation receiving the message | Webhook configuration when connecting the app to the workspace and selecting a channel | No |
| Username/display name | Display name of the app/bot when posting | App/bot identity configuration in Slack | No |
| Icon/avatar | Avatar image displayed next to the message | App/bot icon or avatar configuration in Slack | No |

Exact menu names in the Slack UI may vary by version and administrative permissions. The principle to maintain is configuring destination and identity in Slack, then storing the corresponding webhook URL in the application. Do not build routing logic assuming payloads can alter these three attributes.

### Channel

The channel is selected when creating the webhook. If a team wants deployment notifications in `#deployments` and support alerts in `#support-alerts`, you can create two webhooks for the two channels and map each notification type to its respective URL. The bot/app must be installed in the right workspace and permitted to post in the selected channel according to Slack policies.

The channel name may change, yet the webhook remains bound to the destination configuration managed by Slack. When a channel is archived, permissions change, or the webhook is revoked, delivery may fail. Manage webhook mappings per environment and re-verify whenever channels change.

### Username and Icon

Display name and icon help readers identify the notification source. With app-based Incoming Webhooks, this identity is managed in the app/bot configuration. Outgoing payloads are not a tool for renaming the bot or swapping avatars per event.

If you need to distinguish notification types, convey the event type through content, Block Kit headers, emojis in text, or a clear context field. Do not try to create the impression that messages come from different users or bots by sending unsupported identity-override fields.

## 3. Why Override Fields in the Payload Are Not a Routing Mechanism

Some older examples online or legacy webhook integrations may include fields such as `channel`, `username`, `icon_emoji`, or `icon_url`. For Incoming Webhooks attached to modern Slack apps, do not rely on these fields to override the default channel or identity. The webhook/app configuration dictates the destination and identity.

The following payload example might look like it is requesting a channel and username change:

```json
{
  "channel": "#security-alerts",
  "username": "Security Bot",
  "icon_emoji": ":rotating_light:",
  "text": "Phát hiện một sự kiện cần kiểm tra."
}
```

Do not design applications expecting the first three fields to change the destination or identity of an app-based webhook. They are not a supported interface for overriding configured values. If you need to select channels or alter display identity, update the appropriate Slack configuration or use an API method designed for that requirement.

In particular, never use the payload to redirect a webhook into a private channel. Private channels have distinct membership and access controls; a webhook URL does not grant new access permissions and does not bypass channel policies.

## 4. Creating Multiple Webhooks for Multiple Channels

If an application only needs one-way delivery and the destination set is stable, you can create one webhook per approved channel. For example:

| Notification Type | Environment | Webhook Configured For | Suggested Secret Variable Name |
|---|---|---|---|
| Deployment results | Staging | `#staging-deployments` | `SLACK_STAGING_DEPLOYMENTS_WEBHOOK_URL` |
| Support alerts | Production | `#support-alerts` | `SLACK_PROD_SUPPORT_WEBHOOK_URL` |
| Security alerts | Production | Security team's private channel | `SLACK_PROD_SECURITY_WEBHOOK_URL` |

Channel names are illustrative only. In operational configuration, record the workspace/team ID, channel ID or managed destination identifier, environment, and mapping owner. Do not place live URLs in committed configuration tables.

### Advantages

- Each URL has a fixed destination, reducing the risk of a payload field accidentally changing the recipient.
- Separate secrets can be provisioned for each service group or environment.
- Revoking one webhook has minimal impact on other webhooks.
- App identity stays consistent, while event types are distinguished through message content.

### Limitations

- The number of URLs and configurations to manage grows with the number of destinations.
- Changing channels may require updating or creating a new webhook and replacing the secret in the application.
- Unsuitable if recipients change dynamically based on runtime data or users.
- Webhooks do not provide the full message-management capabilities supported by the Web API.

If the number of channels is large or dynamic routing is required, consider the Slack Web API instead of creating too many webhooks.

## 5. When to Switch to the Slack Web API?

The Slack Web API fits when an application needs to pick channels per request. With `chat.postMessage`, the application passes the channel ID in the request and authenticates with an OAuth token carrying the appropriate scope, typically `chat:write` for sending messages.

| Requirement | Incoming Webhooks | Slack Web API |
|---|---|---|
| One-way delivery to a fixed channel | Suitable | Usable |
| Dynamic channel selection by event type | Requires multiple pre-configured URLs | Pass channel ID in the method call |
| Posting into a thread | Can use `thread_ts` when supported | Can use `thread_ts` with `chat.postMessage` |
| Updating or deleting messages | Limited capability | Dedicated methods, subject to scopes and permissions |
| Managing bot tokens and OAuth scopes | No bot token needed for webhook call, but URL is a secret | Requires token and matching scopes |
| Changing username/icon per request | Not supported with app-based Incoming Webhooks | Use bot/app identity config; do not treat the send API as arbitrary impersonation |

Example with the Slack SDK for Java:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(destinationChannelId)
    .text("Dịch vụ billing vừa vượt ngưỡng cảnh báo."));

if (!response.isOk()) {
    // Classify response.getError(); handle retries by error type.
}
```

`destinationChannelId` should come from an application-controlled router or allowlist, rather than accepting an arbitrary channel ID from an external request. The bot token must belong to the correct workspace installation, and the bot must have access to the channel, especially for private channels.

Choose the Web API when the benefits of dynamic routing outweigh the cost of managing OAuth tokens, scopes, API errors, and rate limits. Choose Incoming Webhooks when destinations are fixed and delivery requirements are simple.

## 6. What Should the Payload Contain When Destination and Identity Are Fixed?

Because the channel and identity do not change per payload, content should help readers understand the event type, severity, and next step. A simple payload can use `text`:

```json
{
  "text": "[STAGING] Bản phát hành billing-service đã hoàn tất. Xem chi tiết: https://internal.example/releases/842"
}
```

For structured content, use Block Kit to organize a title, key details, and links. The example below illustrates basic blocks:

```json
{
  "text": "[PRODUCTION] Cảnh báo từ billing-service",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Cảnh báo thanh toán"
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Môi trường*\nproduction"},
        {"type": "mrkdwn", "text": "*Mức độ*\nHigh"},
        {"type": "mrkdwn", "text": "*Dịch vụ*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Trạng thái*\nĐang điều tra"}
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Tỷ lệ lỗi thanh toán vượt ngưỡng đã cấu hình."
      }
    }
  ]
}
```

The top-level `text` field serves as fallback content and helps push notifications or clients that do not fully render blocks. Block Kit only formats content; it does not change the channel, username, or icon bound to the webhook. Do not put tokens, customer data, or sensitive information into blocks.

### Posting Replies to a Thread

Incoming Webhooks can post a message to a thread by providing `thread_ts` of the root message when that field is supported. `thread_ts` identifies the conversation thread inside the channel bound to the webhook; it does not route the webhook to another channel.

```json
{
  "text": "Đã cập nhật kết quả điều tra.",
  "thread_ts": "1712345678.000200"
}
```

The application must store the root message's timestamp reliably from a response or received event. Do not synthesize `thread_ts` or use a timestamp belonging to another channel. If complex thread management, message lookup, or message updates are required, the Slack Web API is generally more flexible.

## 7. Organizing Webhook Configuration in Java/Spring

Do not configure a single URL and manually add `channel` or `username` to the payload. Explicitly model each webhook as a fixed destination and map notification types to that configuration.

Example `application.yml` containing only environment variable names:

```yaml
slack:
  incoming-webhooks:
    deployment-url: ${SLACK_DEPLOYMENT_WEBHOOK_URL:}
    support-url: ${SLACK_SUPPORT_WEBHOOK_URL:}
    security-url: ${SLACK_SECURITY_WEBHOOK_URL:}
```

Real values are supplied via a secret manager or deployment environment secret mechanism. Do not commit real webhook URLs into repositories, shared `.env` files, or container images.

You can build a simple sender using Spring `RestClient`:

```java
@Service
public class SlackWebhookSender {
    private final RestClient restClient;
    private final SlackWebhookProperties properties;

    public SlackWebhookSender(
            RestClient.Builder builder,
            SlackWebhookProperties properties) {
        this.restClient = builder.build();
        this.properties = properties;
    }

    public void sendDeployment(String text) {
        Map<String, Object> payload = Map.of("text", text);

        restClient.post()
            .uri(properties.deploymentUrl())
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .toBodilessEntity();
    }
}
```

This is an illustrative example; you must declare `SlackWebhookProperties`, validate URLs when the feature is enabled, and handle exceptions according to application policy. Do not log full URIs because URIs contain secrets. Bound timeouts, log logical destination keys such as `deployment` rather than URLs, and inspect response bodies when diagnosing webhook failures.

If there are multiple destinations, create methods or a resolver that selects from predefined properties. Never accept arbitrary URLs from users or external event data, as doing so could turn the sender into an open relay to unapproved endpoints.

## 8. Changing Channel, Username, or Icon After Deployment

When a team wants to move notifications from channel A to channel B, the process requires updating the webhook configuration in Slack and updating the corresponding secret in the deployment environment. Do not merely edit the payload to add `"channel": "#channel-b"`.

Controlled change procedure:

1. Confirm the new channel, workspace, owner, and app/bot permissions.
2. Create or configure a new webhook for the target channel following Slack's workflow.
3. Store the new URL in the secret manager with a clear name and appropriate read permissions.
4. Update the mapping in the application or deployment configuration.
5. Run a smoke test to the newly approved channel.
6. Monitor successful deliveries, then revoke the old webhook if it is no longer used.

When changing username or icon, update the app/bot identity in Slack with administrative permissions. That change may affect other webhooks sharing the same app identity. If two distinct integration identities are required, consider two separate Slack apps instead of assuming each request can swap avatars.

Do not rotate URLs by sending repeated test messages into a production channel. Use a test channel or a controlled verification per operational procedure.

## 9. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Messages still go to the old channel despite a new `channel` in the payload | Incoming Webhook is bound to its configured channel | Create a webhook for the new channel and update the URL mapping |
| `username`/`icon` in the payload does not change identity | App-based webhooks do not support per-request overrides | Update the app/bot identity in Slack |
| Webhook returns an error when the channel is archived | Target destination is no longer available | Pick an active channel, create/configure a new webhook, and update the secret |
| Sent to the wrong workspace | Using a webhook URL from a different installation | Separate URLs per environment and verify the target workspace |
| HTTP request fails or Slack returns an error | Wrong URL, revoked webhook, invalid payload, or policy block | Classify status/body, fix the root cause, and do not infinitely retry config errors |
| Duplicate notifications after timeout | Client retried even though Slack may have accepted the request | Design idempotency/correlation and handle uncertain outcomes |
| Webhook URL appears in logs | Logging full URI or exception | Redact URLs, use logical destination keys, and revoke the URL if exposed |

Incoming Webhooks may return plain-text responses such as `ok` or an error message. Do not assume responses are always JSON. Applications should inspect HTTP status and response content according to Slack documentation while logging safely to distinguish payload, URL, channel, and policy errors.

When encountering transient errors or rate limits, retries must use bounds, backoff, and jitter. Do not infinitely retry invalid URLs, revoked webhooks, inactive channels, or invalid payloads. If a timeout occurs after sending a request, account for the possibility that Slack already received the message to avoid creating duplicate notifications.

## 10. Testing and Operations

Testing must verify both content and actual destination. A successful HTTP request is not enough to prove mapping and identity match expectations.

- **Destination testing:** send a notification prefixed with `[DEV]` or `[STAGING]` and confirm it appears in the exact configured channel.
- **Identity testing:** verify the app/bot name and icon display according to Slack configuration; verify payloads are not relied upon to change identity.
- **Override-limit testing:** send a test payload containing `channel`, `username`, `icon_url`, or `icon_emoji` in a sandbox environment and confirm the design does not depend on those fields.
- **Multi-webhook testing:** each notification type routes to the right URL and channel mapping.
- **Thread testing:** use a valid `thread_ts` in the channel bound to the webhook and verify the reply lands in the right thread.
- **Failure testing:** simulate revoked URLs, malformed payloads, archived channels, timeouts, HTTP 429, or network errors in an appropriate test environment.
- **Secret testing:** verify URLs do not appear in logs, exceptions, traces, artifacts, or CI/CD outputs.
- **Destination-change testing:** swap URLs via secret/config, verify the new mapping, then revoke the old webhook per procedure.

Monitor success/failure counts, notification type, environment, logical destination key, and delivery duration. Do not use webhook URLs or sensitive content as metric labels. If a notification is critical to a business workflow, persist delivery state in the business system or a durable queue instead of relying solely on logs.

## 11. Selection Guidelines

Use Incoming Webhooks when the channel and app identity are predetermined, the delivery flow is primarily one-way, and the number of destinations can be managed with separate URLs. Channel, username, and icon belong to webhook/app configuration; payloads focus on notification content.

Use the Slack Web API when you need dynamic channel selection, message/thread control, or operations Incoming Webhooks do not provide. With the Web API, the application must manage OAuth tokens, scopes, membership permissions, rate limits, and API responses.

In either case, manage destinations by approved workspace and channel, keep secrets out of source code, test in the appropriate environment, and avoid falling back to another channel when lacking permissions. This ensures notifications from Java/Spring systems reach the right recipient groups and preserve a consistent integration identity.

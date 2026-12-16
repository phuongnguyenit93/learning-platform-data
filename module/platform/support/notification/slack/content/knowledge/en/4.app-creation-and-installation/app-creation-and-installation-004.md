# Enabling Incoming Webhooks When Choosing the Webhook Mechanism

## 1. When Should You Choose Incoming Webhooks?

Incoming Webhooks are a way for an application to send an HTTP POST containing JSON to Slack and create a message in the channel linked to the webhook. This mechanism fits Java/Spring applications that need to emit alerts or one-way updates, such as background job completion notifications, operational error reports, or business events sent to a fixed channel.

You should consider Incoming Webhooks when:

- The application mainly needs to post messages, without reading history or managing already-sent messages.
- The destination is relatively stable, for example one webhook for an operations channel and another webhook for a reporting channel.
- You want to send plain text or Block Kit content with a simple HTTP request.
- You want to keep the messaging integration in a small adapter separated from business logic.

The Web API is a better fit when the application needs to choose channels dynamically per event, read Slack data, update or delete messages, manage multiple conversation operations, or require capabilities beyond posting messages. An Incoming Webhook is bound to the channel chosen when creating the webhook; the `channel` field in JSON is not a mechanism to arbitrarily change the destination.

In the `SUPPORT_NOTIFICATION_SLACK` module, Incoming Webhooks are one of the primary integration methods for the Java/Spring notification system. Whether using webhooks or the Web API, the application still needs to route to the right recipients, protect credentials, handle delivery errors, control rate limits, and test against appropriate channels.

## 2. Distinguishing Enabling the Feature from Creating a Webhook

In Slack, there are two related but distinct actions:

1. **Enabling the Incoming Webhooks feature on the Slack app:** allows the app to use the webhook mechanism.
2. **Creating a webhook for a specific workspace and channel:** completing the authorization step, choosing a channel, and receiving a webhook URL for the application to use.

Merely toggling the feature switch does not create a sending URL. Conversely, having a webhook URL means a webhook has been issued for a specific installation and target channel. Both the app configuration and the created webhooks must be managed.

## 3. Enabling Incoming Webhooks in the Slack App

### 3.1. Open or Create a Slack App

Go to the application management page at [Slack API: Your Apps](https://api.slack.com/apps). Select an existing app or create a new app in the development workspace. If the organization manages apps centrally, use an admin-approved app and follow internal procedures.

Verify the right app and workspace before making changes. An app can be installed in multiple workspaces under separate distribution workflows; the webhook URL issued during installation must be bound to the right workspace and channel that the application intends to post to.

### 3.2. Turn On the Incoming Webhooks Toggle

On the Slack app configuration page:

1. Open **Incoming Webhooks** in the app's features section.
2. Toggle **Activate Incoming Webhooks** to **On**.
3. Verify the app has saved the enabled state.

After this step, the app is allowed to use Incoming Webhooks. You still need to add a webhook for a workspace and channel before having a URL to configure in Java/Spring.

### 3.3. Check the OAuth Scope

Incoming Webhooks use the `incoming-webhook` OAuth scope. When creating a webhook via Slack's authorization flow, this scope is requested so Slack issues a webhook URL. On the **OAuth & Permissions** page, check the app's scopes section and corresponding installation flow.

If the app is managed via a manifest, the relevant configuration can be declared as follows:

```yaml
features:
  incoming_webhooks: true

oauth_config:
  scopes:
    bot:
      - incoming-webhook
```

The manifest describes the features and scopes the app requests. It does not select a channel or generate a webhook URL on its own. Installation or permission approval still must be completed through the workspace's OAuth flow.

The `incoming-webhook` scope serves the Incoming Webhooks mechanism. If the application also calls Web API methods such as `chat.postMessage`, evaluate and declare the corresponding Web API scope, such as `chat:write`. Do not add the `chat:write` scope merely because the app sends webhooks; that permission is for a different API mechanism.

## 4. Adding a Webhook to a Workspace and Selecting a Channel

After enabling Incoming Webhooks, reopen **Incoming Webhooks** and look for **Add New Webhook to Workspace**. Slack will redirect to the installation confirmation or authorization flow.

Follow these steps:

1. Select the workspace where the application needs to send notifications.
2. Review the app name and requested permissions.
3. Select the destination channel from the list of channels accessible to the authorizing account.
4. Confirm **Allow** or complete the approval step per the Slack UI.
5. Return to the app's Incoming Webhooks page and verify the new webhook appears in the list.

If the workspace requires admin approval for apps, developers may need to submit an installation request and wait for admin approval. Turning on the toggle inside the app does not bypass workspace governance policies.

After successful authorization, Slack displays the webhook URL bound to the chosen channel. Store the URL in a secret manager or the runtime environment's secret management mechanism. Do not put the URL into source code, committed configuration files, public tickets, screenshots, or logs.

### 4.1. One Channel or Multiple Channels?

A webhook is linked to its destination channel upon creation. If the application needs to send to multiple channels, create a corresponding webhook for each channel and store them as separate configurations. For example:

| Routing key in application | Configured webhook | Notification type |
| --- | --- | --- |
| `platform-operations` | Operations channel webhook secret | Service health alerts, infrastructure errors. |
| `report-operations` | Reporting channel webhook secret | Export or report synchronization job results. |
| `business-alerts` | Business channel webhook secret | Events requiring business team action. |

The names above are application-defined configuration keys. Actual URLs are issued by Slack and must be stored separately per workspace, environment, and channel. Do not use a production URL for staging or for another workspace.

If channels need to be selected dynamically from event data with frequently changing destinations, the Web API is usually more appropriate because `chat.postMessage` accepts a channel ID parameter. With Incoming Webhooks, the router must select the right pre-created URL for the target destination.

## 5. Understanding the Structure and Limitations of a Webhook URL

A webhook URL is a URL-based credential. Anyone with the URL can use it to post messages to the linked destination, within what Slack permits. Therefore, treat this URL with the same sensitivity as a token.

A few characteristics to remember:

- The URL is issued by Slack; the application does not construct URLs from channel names.
- The URL is bound to the workspace and channel selected during authorization.
- The payload cannot change the destination channel by adding a `channel` field.
- Webhooks are primarily for posting messages; reading history, editing, or deleting messages requires appropriate API mechanisms.
- If posting into a thread is needed, the payload can include `thread_ts` of the parent message in the linked channel. The application must have a way to obtain and store that timestamp; the timestamp cannot be inferred from the webhook URL.

Do not place a webhook URL in the frontend or send the URL to a user's browser. Requests must be made from a backend authorized to manage secrets. If URL exposure is suspected, remove or replace the webhook via Slack's app management workflow, update the secret in the deployment environment, and verify the old URL is no longer used.

## 6. Sending a Test Message via HTTP

Incoming Webhooks accept HTTP POST requests with a JSON payload. A minimal text message can look like this:

```json
{
  "text": "Slack connection check from the staging environment."
}
```

You can test with an HTTP client from a developer machine or an API testing tool. The command example below uses an environment variable to reference the URL, avoiding writing the secret directly in a command file:

```bash
curl -X POST \
  -H 'Content-Type: application/json' \
  --data '{"text":"Slack connection check from staging."}' \
  "$SLACK_INCOMING_WEBHOOK_URL"
```

Set `SLACK_INCOMING_WEBHOOK_URL` in the test environment from a secret manager or secure local secret store. Do not replace the variable with the real URL in documentation, shared shell history, or CI logs.

When a request is valid, Slack typically returns HTTP `200` with plain-text body `ok`. If the URL is invalid, the webhook is no longer active, the payload is malformed, or the workspace rejects posting, the response may be an HTTP error or a plain-text error body. The adapter must check both the HTTP status and the response body according to the webhook contract, rather than assuming success simply because no exception occurred at the HTTP client layer.

## 7. Sending Block Kit via Incoming Webhooks

Incoming Webhooks can accept payloads containing Block Kit. This is useful when a notification has multiple fields such as environment, severity, job ID, and a link to a detail page.

Example payload:

```json
{
  "text": "Job EXP-8241 failed in production.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Report export job failed"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Job ID*\nEXP-8241" },
        { "type": "mrkdwn", "text": "*Severity*\nERROR" },
        { "type": "mrkdwn", "text": "*Status*\nFailed" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Processed 8,200 of 10,000 records. Please inspect the error list."
      }
    }
  ]
}
```

The top-level `text` field provides a readable fallback for notifications or clients that do not render blocks fully. Block content should be validated for length and structure before sending. Do not put full stack traces, tokens, webhook URLs, or personal data into blocks.

If you want to post replies into a thread, you can include `thread_ts` with the timestamp of the parent message in the linked channel. Note that a successful Incoming Webhooks response is only `ok` and does not provide the timestamp of the new message. If you need to create a parent message and then post follow-up updates in its thread, the application must obtain the timestamp via another suitable mechanism, such as Slack's event stream or the Web API with corresponding permissions. If thread management is central to the integration, consider the Web API from the start.

## 8. Configuring Incoming Webhooks in Java/Spring

### 8.1. Keeping the URL Out of Source Code

In `application.yml`, reference only an environment variable or protected configuration source:

```yaml
slack:
  incoming-webhook-url: ${SLACK_INCOMING_WEBHOOK_URL}
```

The deployment platform's secret manager supplies the value for `SLACK_INCOMING_WEBHOOK_URL`. You can use `@ConfigurationProperties` to bind configuration to a dedicated class and validate that the URL exists on startup. Do not log the configuration object because it contains secrets.

Minimal configuration class example:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(String incomingWebhookUrl) {}
```

Register properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(SlackProperties.class)` in Spring configuration.

### 8.2. Encapsulating HTTP Operations in an Adapter

The following example illustrates an adapter using Spring `WebClient`. This is the core request logic; real applications must add error handling, timeouts, controlled retries, and environment-specific configuration checks.

```java
@Component
public class SlackWebhookClient {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackWebhookClient(
            WebClient.Builder builder,
            SlackProperties properties) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(properties.incomingWebhookUrl());
    }

    public Mono<Void> send(Map<String, Object> payload) {
        return webClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .retrieve()
            .bodyToMono(String.class)
            .flatMap(body -> {
                if ("ok".equalsIgnoreCase(body.trim())) {
                    return Mono.empty();
                }
                return Mono.error(
                    new IllegalStateException("Slack webhook rejected the message")
                );
            });
    }
}
```

The example assumes `SlackProperties` has already been bound and validated. In a real application, configure HTTP client timeouts and handle exceptions thrown by `WebClient` when Slack returns HTTP error codes. When logging, record only `eventId`, event type, routing key, and delivery status; do not log `webhookUri`, the full request URL, or objects containing secrets.

Business classes should not know the webhook URL. They create structured notification events, a router selects the destination key, a renderer builds the payload, and an adapter sends the payload to the corresponding webhook. If there are multiple channels, inject a registry mapping `recipientKey` to secret URLs; the registry must load values from a secure configuration source.

### 8.3. Do Not Send to Slack Inside a Business Transaction

If a webhook is sent mid-transaction while updating data, a situation can occur where Slack receives the notification but the transaction subsequently rolls back. Conversely, data may commit while the application stops before calling the webhook. For events requiring high reliability, write an Outbox record in the same transaction as the business change, then have a background worker read the Outbox and send the webhook.

An Outbox also helps manage retries and delivery status. However, timeouts can happen after Slack has accepted the message but before the application receives the response. Retrying in this case can create duplicate messages. Attach an `eventId` to the content or internal metadata, persist delivery status, and design replay protection at the application layer; do not assume Incoming Webhooks guarantee idempotency on their own.

## 9. Error Handling, Rate Limits, and Operations

Several situations need explicit handling:

| Situation | Handling approach |
| --- | --- |
| HTTP 200 and body `ok` | Mark the delivery attempt as successful. |
| Invalid payload | Check JSON, Block Kit structure, required fields, and lengths; do not retry the same malformed payload. |
| Invalid URL or inactive webhook | Check secret, workspace, and webhook status; fix configuration and retry. |
| Workspace or channel rejects posting | Check app, selected channel, permissions, and governance policies. |
| HTTP 429 if returned | Respect `Retry-After` when present, pace requests, and cap retry attempts. |
| Timeout or network error | Retry with bounded backoff and jitter; note the request may already have been accepted by Slack. |

Do not retry indefinitely. Requests that exhaust retry attempts should be saved to a dead-letter queue or status table for operators to investigate. For repeated notifications of the same incident, batch or rate-limit them so the channel is not flooded.

Track at least the number of events created, successful deliveries, failed deliveries, delivery latency, retry count, and requests sent to the error queue. Logs should contain `eventId`, `eventType`, `recipientKey`, and status; they must never contain webhook URLs. If a message fails to reach a channel, these details help pinpoint whether the error happened during event creation, routing, or Slack communication.

## 10. Testing Before Deployment

Test in incremental order:

1. Confirm the Incoming Webhooks switch is turned on for the right Slack app.
2. Confirm the webhook has been added to the right test workspace and channel.
3. Load the URL from the test environment's secret and send a short text message.
4. Verify the message appears in the right channel, then test a Block Kit payload.
5. Verify the router selects the right URL when there are multiple `recipientKey` values.
6. Simulate error responses, timeouts, and 429s to verify the retry policy.
7. Verify logs, exceptions, and CI artifacts contain no URLs or secrets.

Unit tests should mock the HTTP client or adapter to verify payloads and routing without calling real Slack. Integration tests should send only to a test workspace/channel using dedicated secrets. Do not use production webhooks in automated tests, documentation, or code examples.

## 11. Checklist When Enabling Incoming Webhooks

- [ ] Selected the right Slack app and workspace.
- [ ] Enabled **Activate Incoming Webhooks**.
- [ ] App has the `incoming-webhook` scope and the workspace completed the authorization step.
- [ ] Created a webhook for the right channel and confirmed the webhook appears in app settings.
- [ ] URL is stored in a secret manager by workspace and environment.
- [ ] Application selects the right webhook by `recipientKey`; does not rely on a `channel` field in the payload to change destinations.
- [ ] Tested text and Block Kit messages in a test channel.
- [ ] Verified delivery error handling, retries, timeouts, and exclusion of secrets from logs.

## 12. Key Principles to Remember

Enabling Incoming Webhooks only unlocks the webhook capability for a Slack app. To actually send messages, you must complete the authorization flow, choose a channel, and obtain the webhook URL issued by Slack. Every URL must be treated as a secret and tied to the right workspace, environment, and destination channel.

Incoming Webhooks fit one-way delivery flows to configured destinations. When routing to multiple channels is needed, manage multiple URLs by routing key; when dynamic channel selection, reading data, or managing messages is needed, use the Web API with the corresponding scopes. In Java/Spring, encapsulate requests in an adapter, check responses, handle bounded retries, and test on a separate channel so notifications reach the right place without leaking credentials or causing noise.

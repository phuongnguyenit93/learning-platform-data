# Distinguishing One-Way Notifications from Conversational Bots or Interactive Apps

When integrating Slack into a Java/Spring application, first determine whether the application only **sends information** or also **receives and processes user actions**. These two goals lead to different architectures, access permissions, and operational models. Choosing the right model ensures notifications reach the right channel or thread while avoiding building a complex bot when the system only needs to emit alerts.

In this article, a "one-way notification" is a flow sending from your application to Slack without requiring Slack to send business events back. A "conversational bot" is a component that receives messages or events from Slack and responds in context. An "interactive app" is a Slack app that receives intentional actions such as button clicks, menu selections, slash commands, or modal submissions. An interactive app may have a bot user, but does not necessarily converse via messages.

## 1. Three Models Solving Three Needs

### One-Way Notifications

The application emits an event, such as a failed order, a completed deployment, or a ticket status transition. The backend builds the content and sends it to Slack. The processing flow typically ends once Slack accepts the delivery request.

This model fits:

- Operational, monitoring, and incident alerts.
- Job status notifications or periodic reports.
- Information recipients only need to read, without requiring an immediate response inside Slack.

Notifications can contain text, links, and Block Kit elements for readability. Having a rich presentation does not mean being interactive: a section or a button that merely opens a URL can still belong to a one-way flow. If a button needs to send an `action_id` back to the backend when clicked, the application already requires interactive handling.

### Conversational Bots

A bot receives content from users or Slack events, parses the request, possibly calls internal services, and then posts a reply. For example, a user asks for an order's status and the bot looks it up in the system and replies in a thread.

A bot typically needs:

- Subscribing to relevant events in the Slack Events API and receiving events on the backend, or using Socket Mode if the deployment architecture chooses that connection model.
- Identifying the user, channel, and conversation context.
- Managing conversation state when a request spans multiple turns.
- Preventing duplicate event processing and replying to the right channel or thread.

A bot might only respond to a few fixed commands; it does not have to use a language model or sustain long conversations. The distinguishing trait is that the bot receives input from Slack and generates responses based on that input.

### Interactive Apps

An interactive app allows users to trigger a structured action directly inside Slack. Examples include clicking an "Acknowledge" button, selecting an item from a menu, opening a modal to enter a reason, or running `/incident create`.

Slack sends an interaction payload to a configured endpoint. The backend verifies the payload, acknowledges receipt within Slack's required timeout, then executes business logic and updates the UI or sends a result notification. The application may not need to read every message in a channel and does not need to maintain free-form conversations.

A Block Kit button with an `action_id` requires configuring Interactivity and an endpoint to receive callbacks. A button with a `url` only navigates the user to a link; it does not automatically generate a business callback to the backend.

## 2. Quick Comparison

| Criterion | One-Way Notification | Conversational Bot | Interactive App |
|---|---|---|---|
| Primary data direction | Backend sends to Slack | Slack sends events, backend replies | User acts, Slack sends payload, backend processes |
| Input from Slack | Not needed for the sending flow | Messages or subscribed events | Buttons, menus, shortcuts, slash commands, modals, or interaction events |
| Conversation state | Usually not needed | May need to track context and conversation turns | Usually per action or workflow |
| Content delivery method | Incoming Webhooks or Web API | Web API, usually replying in threads | Web API to update messages, open modals, or send results |
| Required configuration | Webhook URL or bot token and sending permissions | Event subscriptions, required read scopes, endpoint or Socket Mode | Interactivity, callback endpoint, and required API permissions |
| Example | "Deployment completed" | "Bot, what is the status of this ticket?" | Clicking "Approve" or opening a support request form |

Models can be combined. For example, a conversational bot can also send proactive alerts; a notification can include a button starting an approval workflow. Classify based on the behaviors the product needs to support, not merely by the label "Slack bot".

## 3. Choosing a Sending Method for One-Way Notifications

Two common sending approaches are Incoming Webhooks and the Slack Web API. Both can send plain text or Block Kit content, but differ in routing and control.

### Incoming Webhooks

An Incoming Webhook provides a secret URL bound to a Slack app's delivery configuration, usually a specific channel. The backend sends an HTTP POST with a JSON payload. This is a compact option when a notification stream always goes to a predetermined channel.

Advantages:

- Simple configuration and sending code.
- No need to manage a bot token on every webhook send call.
- Suitable for alerts or updates with a stable destination.

Limitations to consider:

- The webhook URL is a credential granting permission to post messages; anyone with the URL can use it, so it must be protected like a credential.
- The URL is bound to the channel selected during installation. If you need to choose channels dynamically by tenant, environment, or incident type, the Web API is usually more suitable.
- A successful webhook response does not provide complete message metadata such as `ts` and `channel` returned by `chat.postMessage`. If you need to manage messages or continue threads in a controlled way, consider the Web API.

Spring example using `WebClient`:

```java
@Service
public class SlackWebhookNotifier {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookNotifier(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public Mono<Void> send(String message) {
        Map<String, String> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUrl)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(String.class)
                .flatMap(body -> "ok".equalsIgnoreCase(body.trim())
                        ? Mono.empty()
                        : Mono.error(new IllegalStateException(
                                "Slack webhook returned an unexpected response")));
    }
}
```

This example assumes the application already has the Spring WebFlux dependency and `WebClient` configured. `retrieve()` raises an error on non-success HTTP statuses; the calling layer must log the error and apply an appropriate retry policy. Do not hardcode the webhook URL directly in source code or commit configuration files containing real values.

### Slack Web API and Slack SDK

The Web API is appropriate when the backend needs to select channels based on business data, post into threads, update or delete messages, or use other Slack methods. With `chat.postMessage`, the backend passes a channel ID and content; when replying in a thread, it also passes the parent message's `thread_ts`.

Concise example with the Slack Java SDK:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message)
        .threadTs(threadTs)); // Omit threadTs when posting a new channel-level message

if (!response.isOk()) {
    throw new IllegalStateException(
            "Slack chat.postMessage failed: " + response.getError());
}

String postedMessageTs = response.getTs();
```

This snippet illustrates the call pattern; in production code, wrap Slack calls in a dedicated service, handle network exceptions, and inspect the response. When posting a new message, omit `thread_ts`. When replying to a thread, pass the exact timestamp of the parent message. Store `channel` and `ts` from the response when the workflow needs to reference the message later.

The bot token must be granted the minimum corresponding scopes, typically `chat:write` for sending. The bot must have access to the target channel; inviting the bot into the channel is an explicit way to ensure this condition. Use channel IDs obtained from configuration or verified data rather than relying on channel names that can change.

### Using Block Kit for the Right Purpose

Block Kit helps organize content into sections, contexts, dividers, buttons, and other UI elements. For example, a deployment notification can display the environment, version, initiator, and a link to the deployment record.

```json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Deployment succeeded*\nService: `billing-api`\nEnvironment: `staging`"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "View deployment" },
          "url": "https://example.invalid/deployments/123"
        }
      ]
    }
  ]
}
```

The button in the example only opens a link, so the backend does not need to handle an action callback. If changed to a button with an `action_id` so users can acknowledge or claim an issue, Interactivity must be configured and a callback endpoint built. At that point, the system has an interactive flow.

## 4. When Do You Need a Conversational Bot?

Choose a bot when users need to submit requests via messages or when a Slack event is a business input. For example, a user mentions the bot in a channel to look up a ticket. A typical flow looks like this:

```mermaid
sequenceDiagram
    actor User as User
    participant Slack
    participant App as Spring Boot
    participant Service as Internal service
    User->>Slack: Send message or mention bot
    Slack->>App: Event payload
    App->>App: Verify and deduplicate
    App-->>Slack: Acknowledge event receipt
    App->>Service: Look up or execute business logic
    Service-->>App: Result
    App->>Slack: chat.postMessage in thread
    Slack-->>User: Display reply
```

The endpoint receiving the Events API must acknowledge quickly as required by Slack. Do not execute slow queries or long-running tasks directly inside the event-receiving request. Enqueue the work after verifying and recording the event, then process it in a worker. Persist `event_id` or a suitable identifier to detect redelivered events; Slack may retry if it does not receive timely acknowledgment.

Subscribe only to necessary events and request only corresponding read scopes. For example, a bot that only replies when mentioned has a different access scope than a bot that needs to read every message in a channel. Do not request workspace-wide read permissions just to send a simple reply.

## 5. When Do You Need an Interactive App?

Choose Interactivity when users need structured actions rather than typing conversational sentences. Examples include an "Acknowledge" button in an alert, a priority dropdown menu, a modal to enter root cause, or a slash command to create an incident.

Common processing flow:

1. The backend sends a message with Block Kit, or a user invokes a shortcut/slash command.
2. The user interacts inside Slack.
3. Slack sends an interaction payload to the configured Request URL.
4. The backend verifies the signature, checks the user and context, and acknowledges the payload within Slack's required timeout.
5. The backend executes business logic; if it takes a long time, it enqueues the work.
6. The backend updates the message, responds via the mechanism provided by the payload, or sends results using the Web API.

The endpoint must verify `X-Slack-Signature` using the app's Signing Secret and the accompanying timestamp, computed over the raw request body according to Slack's guidelines. Reject timestamps that are too old to reduce replay attack risks. Do not trust JSON payloads merely because the request hit a public endpoint; also verify that `user`, channel, message, and `action_id` are valid for the business operation.

Slack requires applications to acknowledge interactions quickly, typically within about three seconds. Therefore, authenticate and return an ACK first, then handle heavy processing asynchronously. For modals, opening or updating views has separate time constraints; use the `trigger_id` or response mechanism from the payload promptly and do not store them for later use.

## 6. Rules for Choosing a Model

- Only need to push alerts from the system to a stable channel: start with Incoming Webhooks.
- Need dynamic channel selection, posting to threads, storing timestamps, or managing messages: use the Web API, optionally via the Slack Java SDK.
- Need users to ask via messages and receive contextual replies: build a bot receiving Events API events or using Socket Mode.
- Need users to click buttons, choose from menus, open forms, or run commands: configure Interactivity or slash commands.
- Need both alerts and handling actions: send messages with the Web API/Block Kit and receive interaction callbacks. Add a conversational bot only if the product genuinely needs to receive and interpret messages.

Before choosing, answer three questions: who initiates the flow, does the backend need to receive data from Slack, and do recipients need to execute business actions directly inside Slack? These three answers are usually enough to determine the initial model.

## 7. Reliable Operations and Information Protection

### Protecting Credentials and Payloads

- Store webhook URLs, bot tokens, and Signing Secrets in a secret manager or securely managed environment variables. Never commit them to Git, write them to logs, or include them in error messages.
- Apply least-privilege permissions. Separate tokens per environment and revoke or rotate credentials if exposed.
- Limit data sent to Slack. Do not send access tokens, passwords, personal data, or sensitive content if the channel is not authorized to receive it.
- For callbacks, verify the signature over the raw body, validate the timestamp, and authorize the acting user.

### Rate Limits, Retries, and Delivery Errors

Slack rate limits depend on the API method and workspace context. When the Web API returns HTTP `429`, read the `Retry-After` header and wait for the exact specified duration. For transient network errors or server errors, retry using exponential backoff with jitter. Avoid tight retry loops because they increase load and can cause alerts to pile up into duplicates.

Classify errors before retrying:

| Scenario | Recommended Handling |
|---|---|
| HTTP `429` | Honor `Retry-After` and schedule a retry |
| Timeout or transient network error | Bounded retry with backoff and jitter; note the prior attempt outcome may be unknown |
| HTTP `5xx` | Bounded retry and record the failure |
| Invalid token or missing scope | Stop automatic retries, report configuration error, and fix permissions |
| Channel does not exist or bot lacks access | Check channel ID, membership, and routing configuration |
| Invalid payload | Fix data or formatter; do not retry the exact invalid payload |

For systems emitting many alerts, use a queue or transactional outbox to decouple business transactions from Slack delivery. Each notification should have an internal event ID for tracking and preventing duplicate outbound records in the application. Timeouts after sending can occur when Slack accepted the message but the backend did not receive the response; blind retries can create duplicates. Define a clear policy for uncertain outcomes, track attempt counts, and route persistently failing notifications to a dead-letter queue or manual review queue.

Apply rate limits per channel and notification type. You can batch similar events over a time window, use threads for updates belonging to the same incident, or prioritize critical alerts. An operational channel should only receive content that helps on-call engineers determine the next action.

### Tracking Delivery Outcomes

Write structured logs containing the internal event ID, notification type, log-safe destination channel, attempt count, processing duration, and Slack error code if any. Do not log tokens, webhook URLs, Signing Secrets, or full sensitive payloads. Track delivery success rate, retry counts, latency, and messages moved to the error queue.

Distinguish "Slack accepted the delivery request" from "the recipient read the notification". A success response from a webhook or the Web API only confirms request processing on Slack's side; it does not prove a user saw or acted on the notification.

## 8. Testing According to the Model

For one-way notifications, test formatters and routing rules independently of Slack. Use a mock HTTP server or equivalent tool to verify the JSON request, target channel, thread timestamp, and how the application handles success or error responses.

For conversational bots, test event verification, filtering out irrelevant events, deduplication, mention handling, and posting replies into the right thread. Include cases where Slack redelivers events or the backend exceeds the response deadline.

For interactive apps, test valid and invalid signatures, stale timestamps, unsupported `action_id` values, unauthorized users, and redelivered payloads. Test fast ACKs and asynchronous post-ACK processing.

Across all three models, include tests for `429` with `Retry-After`, timeouts, `5xx`, tokens lacking permissions, invalid channels, and malformed payloads. Use separate test credentials and a test workspace; never send test messages to real operational channels. Inspect logs to ensure secrets do not appear in output.

## 9. Pre-Production Checklist

- [ ] Clarified whether the flow is send-only, conversational, or interactive.
- [ ] Selected Incoming Webhooks or Web API based on routing and message management requirements.
- [ ] Channel IDs, thread timestamps, and routing rules are validated before sending.
- [ ] Webhook URLs, bot tokens, and Signing Secrets are stored as secrets.
- [ ] Scopes and channel access permissions follow least privilege.
- [ ] Interactive callbacks verify signatures and check user authorization.
- [ ] Rate limits, `Retry-After`, timeouts, transient errors, and configuration errors are handled.
- [ ] Deduplication, retry limits, and failed-notification tracking are implemented.
- [ ] Logs and Slack content do not leak credentials or sensitive data.
- [ ] Tested success, failure, and Slack redelivery scenarios in a test workspace.

Good design starts with a simple flow that fits the actual need. If the system only needs notifications, a webhook or Web API call is enough. When requirements emerge to receive user questions or actions, add the Events API or Interactivity along with corresponding authentication, asynchronous processing, and testing.

# Comparing Webhook, chat.postMessage, and chat.postEphemeral

In the `SUPPORT_NOTIFICATION_SLACK` system, a Java/Spring application can send notifications via Incoming Webhooks or the Slack Web API. The Slack SDK provides convenient Java APIs to call methods such as `chat.postMessage` and `chat.postEphemeral`. All three delivery methods create content in Slack, but they differ in target destination, routing capability, persistence, and intended use.

Choosing the right method ensures alerts reach the right channel or user, preserves necessary history, and avoids using a temporary notification for work requiring long-term tracking.

## 1. Quick Overview of the Differences

| Criterion | Incoming Webhooks | `chat.postMessage` | `chat.postEphemeral` |
| --- | --- | --- | --- |
| Mechanism | HTTP POST to webhook URL | Call Slack Web API with token | Call Slack Web API with token |
| Destination | Channel bound to the webhook | Specified channel or conversation | A single user in a specified channel |
| Dynamic routing | Limited; webhook is bound to a configured channel | Flexible by channel ID and app permissions | By channel ID and user ID |
| Visibility | Standard message in channel | Standard message in channel or conversation | Visible only to the target user within channel context |
| Persistence | Standard message in channel | Standard message in channel/conversation | Temporary, not durable message history |
| Threads | Can post into a thread with a valid `thread_ts` | Supports threads via `thread_ts` | Should not be chosen for thread replies or incident audit trails |
| Send response | Typically HTTP `200` with body `ok` | Response includes `ok`, `channel`, `ts` on success | API response indicates request result, not a read receipt |
| Best suited for | One-way alerts to a fixed channel | Alerts needing routing, saving `ts`, replies, or tracking | Private, short-lived feedback to one person in a channel |

Key takeaway: Incoming Webhooks and `chat.postMessage` create standard messages that channel members can view in history. `chat.postEphemeral` is meant for content visible to only a single user and cannot replace alert messages that need to be retained.

## 2. Incoming Webhooks: Simple Delivery to a Configured Channel

An Incoming Webhook provides the application with a secret URL. The application sends an HTTP POST with a JSON payload; Slack posts the content to the channel bound to that URL. This is a clean option when an alert type always goes to a fixed channel, such as build alerts to `#ci-alerts` or operational alerts to `#production-alerts`.

### Characteristics

- Webhook configuration is tied to a specific workspace and channel. To route to another channel, you typically need a webhook configured for that channel.
- The payload supports plain text and Block Kit, so you can still present headers, context, data fields, and action links.
- Can post to a thread using the parent message's `thread_ts` when a valid timestamp is already known.
- The send flow only requires an HTTP POST and does not require managing a bot token for each request.
- A successful webhook response is typically HTTP `200 OK` with body `ok`; it does not return the `channel` and `ts` details like `chat.postMessage`.

### Java Example with Spring and HTTP Client

The example below uses Jackson to generate JSON, avoiding manual string concatenation. The webhook URL must be read from a secret store or runtime secret configuration.

```java
Map<String, Object> payload = Map.of(
    "text", "Alert: payment-api service is experiencing errors"
);

String json = objectMapper.writeValueAsString(payload);
HttpRequest request = HttpRequest.newBuilder(URI.create(webhookUrl))
    .header("Content-Type", "application/json; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
    .build();

HttpResponse<String> response = HttpClient.newHttpClient().send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

if (response.statusCode() != 200 || !"ok".equals(response.body())) {
    throw new IllegalStateException("Slack webhook failed: "
        + response.statusCode() + " / " + response.body());
}
```

In a real application, reuse a shared HTTP Client, configure timeouts, classify errors, and log safely. Never log `webhookUrl` because anyone who obtains the URL can use it to post messages.

### When to Use?

Choose Incoming Webhooks when the destination is stable, messages are primarily one-way alerts, and the application does not need `ts` immediately from the response for follow-up actions. If you have to route by tenant, incident type, on-call shift, or owner, managing many webhooks can complicate configuration; in that case, the Web API is usually a better fit.

## 3. `chat.postMessage`: Standard Messages with Flexible Routing

`chat.postMessage` is the Slack Web API method for posting messages to a channel or conversation that the application has permission to access. The application uses a bot token with an appropriate scope, typically `chat:write`, and passes a channel ID as the destination. For public channels, the `chat:write.public` permission may be required if the app wants to post without joining the channel; verify your workspace's actual installation model and permissions.

### Characteristics

- Can select the channel based on business data, such as `#payments`, `#security-alerts`, or an on-call team's channel.
- Supports plain text, Block Kit, and Web API formatting options.
- Can post replies in a thread using the parent message's `thread_ts`.
- A successful response provides `channel` and `ts`, allowing the message identifier to be saved for threading, log correlation, or subsequent operations.
- Can be combined with other Web API methods to update or delete messages when the application has the need and corresponding permissions.

### Java Example with the Slack SDK

Example using the Slack Java SDK. Class names and builders may vary depending on the SDK version; align dependencies and check the API of the version your project uses.

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Alert: payment-api is unable to process transactions")
);

if (!response.isOk()) {
    throw new IllegalStateException("Slack API error: " + response.getError());
}

String postedChannel = response.getChannel();
String messageTs = response.getTs();
notificationRepository.markSlackAccepted(eventId, postedChannel, messageTs);
```

When replying in a thread, use the parent message's timestamp:

```java
ChatPostMessageResponse reply = methods.chatPostMessage(request -> request
    .channel(postedChannel)
    .threadTs(messageTs)
    .text("Alert acknowledged; investigating root cause.")
);

if (!reply.isOk()) {
    // Record the error and handle retry according to application policy.
}
```

Persist the `channel` and `ts` pair of the original message alongside the internal `eventId`. Do not use a timestamp from another channel to create a thread. If the response fails, check the `error` field and HTTP status code; do not treat sending the request as proof that Slack posted the message.

### When to Use?

Choose `chat.postMessage` when you need dynamic routing, delivery to multiple channels, threading, saving timestamps for tracking, or building incident management workflows. This is usually the right choice for operational alerting systems that require traceability from business events to Slack messages and related replies.

## 4. `chat.postEphemeral`: Temporary Feedback for a Single User

`chat.postEphemeral` sends a message visible only to a specific user within a channel. The message appears in the channel context to provide private feedback, while other members do not see that content as a regular channel message.

### Characteristics

- The request requires a channel ID and the recipient's user ID.
- The target user must be a member of the channel. If the user is not in the channel or the app lacks required permissions, the request may fail.
- Can use plain text or Block Kit to display instructions, action outcomes, or user-specific errors.
- Ephemeral content is temporary and is not a durable record in conversation history. Slack does not guarantee that every ephemeral message will be delivered to the user.
- Do not use a successful API response to conclude that the user saw, read, or acted upon the content.

### Java Example with the Slack SDK

```java
ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
    .channel(channelId)
    .user(userId)
    .text("You do not have permission to perform this action.")
);

if (!response.isOk()) {
    log.warn("Could not send ephemeral feedback: {}", response.getError());
}
```

A good example is when a user clicks a button in Block Kit and the application wants to privately confirm the action was received, or explain why the user cannot perform the action. If that feedback needs to be retained as business evidence, record the event in the application's database; do not rely on ephemeral messages as an audit log.

### When to Use?

Choose `chat.postEphemeral` for short-lived guidance or personal feedback inside a channel, such as permission error notices, prompts asking the operator to supply missing data, or temporary operation results. Do not use it as an alerting channel for critical incidents, notifications to the entire on-call team, or messages that need to be searched later.

## 5. Choosing a Method by Scenario

| Business Scenario | Recommended Method | Reason |
| --- | --- | --- |
| All CI alerts always go to `#ci-alerts` | Incoming Webhooks | Fixed destination, simple HTTP integration |
| Payment alerts need routing to channels by severity | `chat.postMessage` | Can select channel ID based on routing rules |
| Alert needs a thread for progress and resolution updates | `chat.postMessage` | Persists `channel` and `ts` to link replies |
| User clicks a button without sufficient permissions | `chat.postEphemeral` | Private feedback strictly to the acting user |
| On-call team needs notifications searchable in history | Incoming Webhooks or `chat.postMessage` | Both create standard messages; choose based on routing and traceability needs |
| Need to record who acknowledged or when handled | `chat.postMessage` combined with interactivity and a database | The message is the entry point; acknowledgment must be recorded separately by the backend |

A practical decision rule:

1. If the content is meant for only one person and has only immediate value, consider `chat.postEphemeral`.
2. If the content needs to persist in the channel, choose Incoming Webhooks or `chat.postMessage`.
3. If the channel is fixed and the send flow is simple, Incoming Webhooks are usually sufficient.
4. If dynamic routing, threads, timestamps, or message management operations are needed, choose `chat.postMessage`.

## 6. Rate Limits, Retries, and Error Handling

All three methods must handle network errors and rate limits. For the Web API, check both the HTTP status code and the `ok` field in the response; an HTTP response may reach the application while the API still reports an error in the JSON body. For webhooks, check the HTTP status code and body according to the webhook contract.

- **HTTP 429**: read the `Retry-After` header, enqueue the request to wait, and retry after the time Slack specifies. Jitter can be added so workers do not resend simultaneously.
- **Authentication or missing scope errors**: verify the bot token, granted scopes, app reinstallation process, and channel membership permissions. Do not retry indefinitely before fixing the configuration.
- **Invalid channel or user**: validate IDs and membership preconditions before sending; log contextual errors so operators can fix configuration.
- **Timeout after sending request**: the outcome may be uncertain. Slack may have posted the message even if the application did not receive the response. Store an `UNKNOWN` state and weigh duplicate-message risks before resending.
- **Ephemeral not displayed**: do not treat this as a reliable delivery channel for critical alerts. If the business process requires a verifiable message, choose a standard message and persist delivery status in the application.

Use a queue or transactional outbox to decouple business events from Slack API calls. Attach a stable `eventId` to each event, and record the delivery method, destination, attempt count, error code, and message identifier when available. Cap retries, use backoff with jitter, and apply per-channel throttling to avoid noise.

## 7. Protecting Tokens and Webhook URLs

An Incoming Webhook URL is a secret capable of posting messages to the configured channel. A bot token is also a credential granting access to the Web APIs the app is authorized to call. You must:

- Store webhook URLs and bot tokens in a secret manager or the deployment platform's secret vault; never commit them to Git, public config files, or code examples.
- Grant only necessary scopes. When changing scopes, perform the reinstall/reauthorization flow required by Slack.
- Do not write tokens, webhook URLs, or sensitive payloads to logs. You may log `eventId`, channel ID, delivery method, and error codes with secrets stripped.
- Establish procedures to revoke and rotate credentials upon exposure; update secrets in the runtime environment and re-verify connectivity.
- Separate message-posting permissions from interaction-handling permissions. If using Block Kit buttons, the backend must verify request signatures from Slack and check user permissions before modifying business state.

## 8. Testing Selection and Delivery Behavior

| Test Case | What to Verify |
| --- | --- |
| Webhook bound to configured channel | Message appears in the intended channel; app handles body `ok` and HTTP errors |
| `chat.postMessage` with different channel IDs | Routing rules pick the right destination; `channel` and `ts` responses are persisted |
| Replying in a thread | `thread_ts` points to the parent message and the reply appears in the right thread |
| `chat.postEphemeral` with a channel member | Only the target user sees the feedback |
| Ephemeral with a non-member user | App handles the error and does not treat the request as received by the user |
| Token missing scope or revoked | Logs clear configuration error, does not retry indefinitely |
| Slack returns HTTP 429 | Honors `Retry-After` and does not enter a tight retry loop |
| Timeout after sending | Transitions to uncertain state and handles duplicate risk per policy |
| Logs on send success or failure | Never exposes bot tokens or webhook URLs |

Use a mock HTTP server or mock Slack SDK in unit tests to verify payloads, response handling, and retries. Reserve integration tests for a test workspace with pre-configured channels and users; avoid sending test data to live operations channels.

## 9. Summary of Choice

Incoming Webhooks fit one-way notifications to a fixed channel. `chat.postMessage` fits when the application needs flexible routing, stored timestamps, threading, and message tracking. `chat.postEphemeral` fits temporary feedback meant strictly for one user in a channel.

For a Java/Spring notification system, these methods can be used together: `chat.postMessage` to post the primary traceable alert, followed by ephemeral messages for private feedback to the acting operator. Whichever approach is chosen, Slack delivery status, user acknowledgments, and business processing outcomes still need to be persisted and managed separately within the application.

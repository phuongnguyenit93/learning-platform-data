# Relationship Between Source Application, Sender, Slack App, and Recipients

## Overall Picture

A Slack notification system typically consists of four components with distinct responsibilities:

1. **Source application** detects an event that requires notification, such as a failed order, a newly created ticket, or a failed background job.
2. **Notification sender** in the Java/Spring application receives the event, decides whether to send, selects the destination, and builds appropriate content.
3. **Slack app** provides identity, access permissions, and integration endpoints so the sender can deliver messages into a Slack workspace.
4. **Recipients** are members or groups of members following the selected channel, direct conversation, or thread.

Basic flow:

```mermaid
flowchart LR
    A[Source application] -->|Business event| B[Notification sender]
    B -->|Select destination and build content| C[Slack app]
    C -->|Post message| D[Channel, DM, or thread]
    D --> E[Recipients]
```

The Slack app is the bridge between your system and the Slack workspace. It does not decide which business events matter; that decision belongs to the source application and sender. Similarly, recipients are usually not an email address passed directly: the message is posted to a Slack destination, and members present in and following that destination see the notification.

## Responsibilities of Each Component

### Source Application: Producing Events

The source application understands the business domain and knows what just happened. For example, the customer support service knows a ticket changed to `URGENT`; the payment service knows a transaction was declined; the scheduler knows a periodic job did not complete.

The source application should emit data describing the event rather than assembling Slack communication details itself. An event can include entity ID, event type, severity, occurrence timestamp, and a link to the handling screen:

```java
public record SupportAlert(
    String ticketId,
    String title,
    String severity,
    Instant occurredAt,
    URI ticketUrl
) {}
```

This event describes what happened. It does not need to contain a bot token, webhook URL, or Block Kit structure. As a result, the same event can be used for Slack, email, or another monitoring system without coupling business logic to a single notification provider.

### Notification Sender: Orchestration and Transformation

The sender sits inside the Java/Spring application between business events and Slack. It typically handles the following:

- Receiving events via Spring events, a message broker, or a service call.
- Applying sending rules: which event types warrant notification, which severities require immediate delivery, and which cases should be ignored.
- Routing: selecting the channel, recipient, or thread based on event type, owning team, or severity.
- Transforming business data into readable text or Block Kit layouts.
- Calling Slack via an Incoming Webhook or Web API/Slack SDK.
- Recording outcomes and handling errors, rate limits, and retries according to policy.

For example, regular tickets might go to `#support-queue`, while critical tickets are routed to `#support-oncall`. Channel selection rules should live in configuration or the application's orchestration layer so changing routing rules does not alter ticket processing logic.

A simple organization pattern in Spring is having a listener receive the event and delegate orchestration to a service:

```java
@Component
public class SupportAlertListener {
    private final SlackNotificationService notifications;

    public SupportAlertListener(SlackNotificationService notifications) {
        this.notifications = notifications;
    }

    @EventListener
    public void on(SupportAlert alert) {
        notifications.send(alert);
    }
}
```

`SlackNotificationService` can select the destination and format content, while a dedicated gateway is responsible for calling Slack. This separation allows testing business rules without sending real messages to a workspace.

### Slack App: Identity and Integration Permissions

A Slack app is created and configured in the Slack API. The app is installed into a workspace and defines what operations an external system is permitted to perform. Depending on the delivery method, the app provides one of two common integration credentials:

| Delivery Method | Authentication Credential | How Destination Is Determined |
|---|---|---|
| Incoming Webhooks | Webhook URL issued by Slack for the app and selected channel | Channel is bound to the webhook URL; applications usually map each URL by sending purpose |
| Web API via bot token | Slack app bot token along with granted OAuth scopes | Sender passes the channel ID in the API call; the bot must have permission to post to that destination |

**Incoming Webhooks** are suitable when the application only needs to send messages to a few preconfigured channels. Each webhook URL is bound to the workspace and channel selected during setup. Multiple webhooks can be created for multiple channels, but each URL must be managed as a secret.

**The Web API** is suitable when more flexible destination control is needed, such as choosing a channel based on ticket data or posting replies into a specific thread. With `chat.postMessage`, the sender provides the channel ID and content. The bot token needs appropriate scopes, usually `chat:write`; the bot also needs to be invited to the target channel. The `chat:write.public` scope can allow a bot to post to public channels without joining them, if the application genuinely needs that permission and workspace policy permits it.

The Slack SDK for Java provides a client for calling the Web API from Java applications. Simplified example:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

In this example, `botToken` is a secret provided by runtime configuration; `channelId` is the destination selected by the sender. Never write tokens or webhook URLs into source code, logs, user-facing error messages, or code repositories. Store them in a secret manager or equivalent secrets mechanism and grant only the minimum required permissions.

A Slack app can also enable Block Kit to deliver structured content such as sections, buttons, contexts, or links. Block Kit governs how a message is displayed; it does not replace authentication mechanisms or transport methods. The same Block Kit content can be sent via the Web API or Incoming Webhooks if the payload and features are supported.

### Recipients: Where the Message Is Seen

Recipients are determined indirectly through the Slack destination chosen by the sender:

- **Channel** is suitable for alerts that a whole team needs to monitor together, such as `#support-queue` or `#incident-alerts`.
- **Direct Message (DM)** is suitable for notifications intended for an individual or small group, when the app has the required permissions and identifiers.
- **Thread** is suitable for ongoing updates on the same ticket or incident, keeping the main channel free of fragmented messages.

When using the Web API, the sender can pass `thread_ts` along with the channel to post a reply to an existing thread. When mentioning a member, Slack content typically uses user IDs in the form `<@USER_ID>`; do not rely on display names because names can change or fail to be unique.

Successful delivery means Slack has accepted the request to post the message. It does not prove that every member has read it, received a push notification, or handled the work. If the business workflow requires confirmation of handling, the application must provide a separate feedback mechanism, such as interactive buttons, ticket status updates, or confirmation in the source system.

## Processing Flow from Event to Recipient

```mermaid
sequenceDiagram
    participant S as Source application
    participant N as Spring sender
    participant A as Slack app / Slack API
    participant C as Channel or thread
    participant U as Recipients
    S->>N: Emit SupportAlert
    N->>N: Evaluate rules and choose destination
    N->>N: Build text or Block Kit
    N->>A: Send webhook or Web API request
    A-->>N: Accepted result or error
    A->>C: Post message
    C-->>U: Displayed to watching members
```

Following this flow, an urgent ticket alert can be processed as follows:

1. The ticket service emits `SupportAlert` when a ticket transitions to urgent priority.
2. The Spring listener forwards the event to `SlackNotificationService`.
3. The service applies rules and selects `#support-oncall`; if this is an update for an open incident, it may select the corresponding thread.
4. The service builds content containing the ticket ID, reason, timestamp, and handling link; if needed, content is formatted using Block Kit.
5. The Slack gateway calls the Incoming Webhook or `chat.postMessage` using the Slack app's credentials.
6. Slack returns a result. The sender logs success or classifies errors for handling; members in the channel or thread see the message according to their access permissions and notification settings.

## Choosing the Right Integration Approach

| Need | Typically Suitable Choice | Reason |
|---|---|---|
| Only sending alerts to a fixed channel | Incoming Webhooks | Simple setup, destination already bound to webhook |
| Selecting channel by event type or owning team | Web API/Slack SDK | Can pass channel ID per send call |
| Posting updates into a ticket or incident thread | Web API/Slack SDK | Can specify `thread_ts` when posting a message |
| Using messages with buttons or rich layouts | Block Kit combined with an appropriate sending method | Separates display structure from transport mechanism |
| Managing multiple Slack operations and API responses | Web API/Slack SDK | Can call other Slack methods according to granted scopes |

There is no need to provision a bot token with many scopes if an Incoming Webhook meets all requirements. Conversely, when the application needs dynamic routing, thread operations, or interactivity with Slack, the Web API usually provides the necessary control. The decision should be based on required behaviors and the minimum permissions the app needs.

## Key Implementation Principles to Maintain

- **Keep responsibility boundaries clear:** the source application emits business events; the sender decides policy and destination; the Slack app authenticates and executes the operation; the channel or thread distributes content to recipients.
- **Do not mix destination config with secrets:** channel IDs can be managed as configuration; bot tokens and webhook URLs must be protected as secrets.
- **Handle errors based on Slack responses:** distinguish authentication or permission errors, invalid channels, network errors, and rate limits. When receiving HTTP 429, honor `Retry-After`/the wait duration Slack returns; do not retry continuously in tight loops.
- **Controlled retries:** retry only transient errors, enforce attempt limits and increasing backoff delays. For important events, consider persisting delivery state or event IDs to avoid creating duplicate notifications when resending.
- **Avoid unintentionally slowing business flows:** if sending to Slack is not a precondition for completing a business transaction, consider asynchronous processing via an appropriate queue or event listener.
- **Test at the right boundaries:** test routing rules and content with a mock gateway; run integration tests separately for authentication, app permissions, channels, and payloads on a test workspace.

When you can trace an event from the source application, through the sender's decisions and Slack app identity, to a specific channel or thread, you have established the notification path. This provides the foundation for configuring permissions, protecting tokens, handling rate limits, and testing notification delivery in subsequent articles.

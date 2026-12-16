# Separating the Business Notification Model from Slack-Specific Payloads

## 1. Why shouldn't business logic build Slack payloads directly?

A business service typically knows what just happened: a report export failed, a transaction needs reconciliation, a processing queue is backed up, or a support request is about to breach its SLA. It should not have to know which `channel`, `text`, `blocks`, or `thread_ts` fields or JSON structure Slack needs to display that event.

If every service builds Slack payloads itself, formatting and delivery rules get duplicated across many places. One service uses `mrkdwn`, another assembles mentions itself, and a third hard-codes channel IDs. When changing a Block Kit layout, adding Incoming Webhooks, switching to the Web API, or updating routing rules, the development team has to modify multiple business flows. Services also easily become coupled to the Slack SDK library and become hard to test without Slack.

The solution is to separate **the meaning of a notification** from **how a provider presents and transports that notification**. The business layer creates a neutral notification model containing a title, content, severity, logical recipient, and necessary data. An adapter in the infrastructure layer converts that model into a Slack payload, selects the channel or thread, calls the Slack API, and handles the response.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to send alerts to the right recipients. This separation keeps business logic independent of Slack while allowing tokens, rate limits, retries, delivery errors, and testing to be controlled at the right layer.

## 2. Responsibility boundaries across layers

An architecture can be divided into four parts:

1. **Domain:** describes events and business rules. The domain has no knowledge of Slack, channel IDs, Block Kit, or tokens.
2. **Application:** decides which events require notification, builds a neutral notification model, writes to the Outbox, and orchestrates delivery.
3. **Port:** defines the contract required by the application, such as `NotificationSender`. The contract uses only application-level data types.
4. **Infrastructure adapter:** implements the port using Slack. The adapter routes recipients, retrieves credentials, renders `text`/`blocks`, calls the Web API or webhook, and maps the result to an internal state.

```mermaid
flowchart TD
    D[Domain event] --> A[Application notification composer]
    A --> O[Outbox / durable queue]
    O --> P[NotificationSender port]
    P --> S[Slack sender adapter]
    S --> R[Resolve tenant, installation and destination]
    R --> V[Slack message renderer]
    V --> T[Slack transport: Web API or Incoming Webhook]
    T --> L[Delivery result and metrics]
    L --> O
```

The domain emits an event such as `ReportExportFailed`. The application understands that this event needs to notify the report operations team and creates a `Notification`. Only the Slack adapter knows which channel ID `recipientKey=report-operations` maps to, which bot token is used, and how Block Kit should be rendered.

The dependency direction is critical: the domain and application depend on the application's own model; the Slack adapter depends on the application port and the Slack SDK. Do not let the domain import `com.slack.api.*` or hold a `ChatPostMessageRequest` object.

## 3. Distinguishing a domain event from a notification model

A domain event records something that happened in the business domain. It may be consumed by multiple components: state updates, auditing, analytics, or notifications. A notification model is a request to communicate a subset of an event's information to a group of recipients.

Example domain event:

```java
public record ReportExportFailed(
    String tenantId,
    String exportId,
    int processedCount,
    int totalCount,
    Instant occurredAt,
    String correlationId
) {}
```

This event does not contain a `channelId`, Slack `userId`, `mrkdwn`, or Block Kit. It describes the failed report export and the business data needed to handle it.

The application translates the event into a notification intent:

```java
public record Notification(
    String notificationId,
    String tenantId,
    String recipientKey,
    NotificationSeverity severity,
    String title,
    String summary,
    Instant occurredAt,
    List<NotificationField> fields,
    List<NotificationLink> links,
    String correlationId
) {}

public enum NotificationSeverity {
    INFO, WARNING, ERROR, CRITICAL
}

public record NotificationField(String label, String value) {}

public record NotificationLink(String label, URI uri) {}
```

This is an example application-level model. It holds neutral data to express the notification without Slack-specific structures. `recipientKey` is a logical key defined by the application, not a channel ID. `NotificationLink` is a link to an authenticated business page; the adapter decides whether to render it as a link in `mrkdwn` or a button in Block Kit.

Do not put an entire domain entity into a notification. Choose the minimal fields the recipient needs to know. Sending a full JPA object can leak data, create coupling to the persistence model, and cause unintended payload changes when the entity is extended.

## 4. Creating notifications in an application service

The application service receives an event or use case result, applies policy, and creates a notification. It decides **whether to send**, **which logical group to send to**, and **what business content to communicate**. It does not decide the Slack channel ID or how to structure JSON blocks.

Example:

```java
@Service
public class ReportNotificationHandler {
    private final NotificationOutbox outbox;

    public ReportNotificationHandler(NotificationOutbox outbox) {
        this.outbox = outbox;
    }

    public void on(ReportExportFailed event) {
        Notification notification = new Notification(
            "report-failed-" + event.exportId(),
            event.tenantId(),
            "report-operations",
            NotificationSeverity.ERROR,
            "Report export job failed",
            "Processed " + event.processedCount() + " of "
                + event.totalCount() + " records.",
            event.occurredAt(),
            List.of(
                new NotificationField("Job ID", event.exportId()),
                new NotificationField("Processed", event.processedCount()
                    + "/" + event.totalCount())
            ),
            List.of(new NotificationLink(
                "Open details",
                URI.create("https://internal.example/exports/" + event.exportId())
            )),
            event.correlationId()
        );

        outbox.append(notification);
    }
}
```

The example uses `NotificationOutbox` to durably record the delivery request. In a real application, the detail URL should be constructed by a trusted link builder with tenant and access-permission checks; do not concatenate untrusted input into arbitrary URLs.

The application service is also where notification policies are applied: which severity levels trigger a message, whether duplicate events are coalesced, whether the on-call group needs a mention or just a channel post, and what content is permitted to be shared. These decisions are based on business semantics and application policy, not Slack syntax.

## 5. Defining a neutral notification sender port

The port is the contract between the application and the delivery infrastructure. The contract should not require callers to pass a `ChatPostMessageRequest`, `LayoutBlock`, Slack token, or webhook URL.

Example of a simple port:

```java
public interface NotificationSender {
    DeliveryResult send(Notification notification);
}

public record DeliveryResult(
    String notificationId,
    DeliveryStatus status,
    String providerReference,
    String errorCode
) {}

public enum DeliveryStatus {
    SENT, RETRYABLE_FAILURE, PERMANENT_FAILURE
}
```

`providerReference` is an adapter-specific technical reference, such as a message timestamp stored as a string. If you want the application to have zero knowledge of provider references, you can replace it with an internal delivery ID and let the adapter store the mapping. Avoid generic field names like `ts` or `thread_ts` in the business model.

The port can be synchronous or asynchronous depending on the system. For high-reliability flows, it is usually better to have a worker read from the Outbox and call the sender, updating delivery state separately. Do not keep a database transaction open while waiting for a Slack response.

## 6. The Slack adapter handles translation

The Slack adapter is the only place that needs to know Slack-specific structures. The adapter receives a `Notification`, and then:

1. Identifies the corresponding tenant and Slack installation.
2. Verifies that the installation is still active and the credential belongs to the expected workspace.
3. Maps `recipientKey` to an approved destination.
4. Selects the bot token or webhook URL from the secret manager.
5. Renders `Notification` into Slack `text`, `blocks`, mentions, or links.
6. Sends via the Web API/Slack SDK or Incoming Webhooks.
7. Checks the response, stores the message reference, and maps errors to an internal delivery result.

Components inside the adapter can be separated further:

| Component | Responsibility |
| --- | --- |
| `SlackInstallationResolver` | Looks up installation and credentials by tenant/workspace. |
| `SlackDestinationResolver` | Maps `recipientKey` to the appropriate channel or thread. |
| `SlackMessageRenderer` | Converts the neutral model into `text` and Block Kit. |
| `SlackTransport` | Calls the Web API or Incoming Webhook. |
| `SlackDeliveryMapper` | Maps Slack responses/errors to internal delivery status. |

These components can be separate classes or submodules depending on scale. The goal is to maintain a clear boundary: only the adapter understands Slack-specific payloads and APIs.

## 7. Renderer converts neutral content into Block Kit

The renderer takes normalized fields and decides the layout. For instance, `NotificationField` can become `section.fields`, `NotificationLink` can become a link in `mrkdwn` or a button accessory, and severity is displayed as a text label.

Sketch of a renderer:

```java
public SlackMessage render(Notification notification) {
    String fallback = "[" + notification.severity() + "] "
        + notification.title() + ": " + notification.summary();

    List<LayoutBlock> blocks = new ArrayList<>();
    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(notification.title())
            .build())
        .fields(notification.fields().stream()
            .map(field -> MarkdownTextObject.builder()
                .text("*" + escape(field.label()) + "*\n" + escape(field.value()))
                .build())
            .toList())
        .build());

    blocks.add(SectionBlock.builder()
        .text(PlainTextObject.builder()
            .text(notification.summary())
            .build())
        .build());

    return new SlackMessage(fallback, blocks);
}
```

This is an architectural example; builders and block types must be checked against the Slack SDK version in use. In a real renderer, you must enforce field count and length limits, handle empty fields, validate URLs, and escape data before inserting into `mrkdwn`. You can use `plain_text` for data that does not require formatting to prevent unintended mentions or markup.

Fallback `text` must convey sufficient meaning when blocks fail to render or are read by assistive technologies. Do not place all critical content inside a single button or purely visual field.

## 8. Choosing Incoming Webhooks or Web API in the adapter

The `Notification` model does not need to know the transport mechanism. The adapter can choose the transport based on configuration and required capabilities:

| Requirement | Appropriate transport | Notes |
| --- | --- | --- |
| Post a message to a channel fixed to a webhook | Incoming Webhooks | The router selects the right webhook URL for the destination. |
| Select channel by `recipientKey` and channel ID | Slack Web API `chat.postMessage` | Uses the installation's bot token and verifies channel permissions. |
| Post in a thread, update messages, or perform other conversation actions | Slack Web API | Requires storing the appropriate `channel` and timestamp. |
| Use Block Kit | Both delivery mechanisms can pass block content as supported by Slack | The renderer builds the payload; the transport only delivers it. |

Do not let the application service decide between `chat.postMessage` and a webhook by inspecting channel names. Transport configuration belongs to the adapter or installation configuration. If a destination only supports a fixed webhook, the adapter can choose the webhook; if thread operations or message management are needed, use the Web API.

## 9. Routing and protecting tenant boundaries

`recipientKey` is a logical key, such as `report-operations` or `platform-oncall`. The adapter maps this key per tenant and installation. Do not accept arbitrary channel IDs or webhook URLs from external requests.

A routing model:

```text
tenantId
  -> active Slack installation
      -> verified workspace/team ID
          -> recipientKey
              -> approved destination
                  -> channel ID or webhook secret reference
```

Before sending, verify:

- `tenantId` is obtained from an authenticated server context and attached to the notification.
- The installation is active and belongs to that tenant.
- The token is verified against the expected workspace; the webhook secret belongs to the right installation and destination.
- The destination is enabled and permitted for that event type/data classification.
- The bot has access to the channel; for private channels, membership must match.
- The content does not contain data exceeding the recipient's permissions.

If the mapping is missing or mismatched, return an investigable routing error. Do not fall back to a system-wide shared channel, as doing so can leak data across tenants.

## 10. Managing retries, rate limits, and delivery state

The adapter should not turn every Slack error into the same generic failure. Classify responses and map them to internal states:

| Slack scenario | Internal classification | Handling approach |
| --- | --- | --- |
| Delivered successfully with a message reference | `SENT` | Store delivery reference and send timestamp. |
| HTTP 429 with `Retry-After` | `RETRYABLE_FAILURE` | Wait per header, apply backoff, and cap retry attempts. |
| Network error/timeout | `RETRYABLE_FAILURE` or unknown outcome | Reconcile before resending to avoid duplicate messages. |
| `invalid_auth`, `missing_scope`, `not_in_channel` | `PERMANENT_FAILURE` for current configuration | Fix credentials/permissions before replaying. |
| Invalid payload | `PERMANENT_FAILURE` | Fix renderer or data; do not retry the old payload. |

With `AsyncMethodsClient`, the Slack Java SDK provides request queuing and throttling mechanisms. That queue does not replace a durable Outbox. The application should persist the notification before sending so work can resume if the process stops. The worker updates the delivery state when the Slack adapter returns a result.

A timeout can occur after Slack has accepted the message but before the application receives the response. Store `notificationId` as a correlation key, keep an `UNKNOWN` status when the outcome is uncertain, and maintain a reconciliation policy. Do not assume retrying a `chat.postMessage` after a timeout is safe, as it may produce duplicate messages.

## 11. Model versioning and payload evolution

The neutral model also needs versioning. If the Outbox holds notifications for an extended period, a worker might read a record created by an older application version. Renaming fields or changing the meaning of `severity` can prevent a newer worker from processing older records.

You can add `schemaVersion` to the storage envelope:

```java
public record NotificationEnvelope(
    int schemaVersion,
    Notification notification,
    Instant createdAt
) {}
```

When changing the schema:

- Prefer backward-compatible changes, such as adding optional fields.
- Define default values when reading older records.
- Do not change the meaning of a severity or recipient key without a migration plan.
- If payloads are persisted long-term, maintain a mapper from older versions to the current model.
- Do not store rendered Slack `blocks` as the primary data source; re-render from the neutral model when resending, unless audit requirements explicitly mandate storing a separate snapshot.

Slack payloads can change with UI design updates without altering the business schema. This is a primary benefit of separating the two models.

## 12. Testing each layer independently

Separating the models enables fast testing without needing a real Slack workspace.

**Domain/application tests:** verify which events produce notifications, and whether severity, recipient key, and content are correct; verify rules that suppress sending when an event is out of notification scope.

**Renderer tests:** supply a fixed `Notification` and assert fallback text, blocks, fields, links, escaping, payload limits, and sensitive data handling. Renderer tests require no tokens or network calls.

**Routing tests:** verify that `tenantId` and `recipientKey` map to the right installation/destination; reject workspace mismatches, revoked installations, and nonexistent recipient keys.

**Transport tests:** mock the Slack SDK or HTTP client to simulate success, `ok: false`, 429, timeouts, and connection errors. Verify the adapter maps errors to the right internal states.

**Integration tests:** use a test workspace and channel with dedicated secrets to verify actual permissions, payloads, and rendering. Never use production tokens in CI.

Example unit test for an application handler:

```java
@Test
void failedExportCreatesBusinessNotification() {
    ReportExportFailed event = new ReportExportFailed(
        "tenant-42", "EXP-8241", 8200, 10000,
        Instant.parse("2026-12-13T09:15:00Z"), "corr-a18d2c"
    );

    handler.on(event);

    ArgumentCaptor<Notification> captor =
        ArgumentCaptor.forClass(Notification.class);
    verify(outbox).append(captor.capture());

    Notification notification = captor.getValue();
    assertEquals("tenant-42", notification.tenantId());
    assertEquals("report-operations", notification.recipientKey());
    assertEquals(NotificationSeverity.ERROR, notification.severity());
    assertTrue(notification.summary().contains("8.200"));
}
```

This test verifies the business semantics of the notification without knowing whether Slack uses `section.fields` or message text. A separate renderer test verifies how that notification is converted into Block Kit.

## 13. Signs that the boundary is breaking down

Review the architecture if you encounter any of the following signs:

- Domain or application code imports `com.slack.api.*`.
- A business service stores a `channelId`, webhook URL, or bot token.
- Business events contain `blocks`, `mrkdwn`, `thread_ts`, or `action_id` fields.
- Multiple services assemble Slack mention syntax or JSON manually.
- Business unit tests need to mock `MethodsClient` or construct Slack request objects.
- Changing message layout forces changes to order/job processing logic.
- Slack retries are executed directly inside a business transaction.
- A routing error causes the application to post to a default channel outside the tenant.

These signs indicate that presentation, transport, or credential logic has leaked across the boundary. Move those responsibilities back to the adapter and keep the application contract neutral.

## 14. Sender architecture design checklist

- [ ] Domain events only describe what happened and contain no Slack-specific fields.
- [ ] Application builds a neutral notification model with severity, content, and logical recipient key.
- [ ] Channel IDs, webhook URLs, tokens, `blocks`, and `thread_ts` are never passed into domain/application layers.
- [ ] The notification sender port uses only internal application data types.
- [ ] The Slack adapter handles installation resolution, routing, rendering, and transport.
- [ ] The renderer provides fallback text, escapes content, and validates Block Kit limits.
- [ ] Transport distinguishes Incoming Webhooks from the Web API based on capability and configuration.
- [ ] Tenant/workspace/destination are validated before sending.
- [ ] An Outbox or durable queue persists the notification before calling Slack.
- [ ] Retry logic classifies 429s, transient errors, configuration errors, and unknown-outcome timeouts.
- [ ] Delivery state records notification ID, installation, destination, and status without storing secrets.
- [ ] Domain, application, renderer, routing, and transport are unit-tested independently.

## 15. Principles to remember

The domain describes events; the application decides which events warrant notification and constructs a neutral notification; the port defines the delivery contract; the Slack adapter translates the notification into channel, `text`, Block Kit, and a Web API or Incoming Webhook request. Only the adapter needs to know about the Slack SDK, tokens, webhook URLs, `channel_id`, `thread_ts`, and payload schemas.

Keep `recipientKey` in the application model and let the adapter map it by tenant and installation. Write notifications to an Outbox when durability is required, verify workspace and permissions before sending, classify errors, and persist delivery state. That way, changing Slack presentation or transport mechanisms never forces changes to business logic, and the Java/Spring system remains easier to test, maintain, and extend.

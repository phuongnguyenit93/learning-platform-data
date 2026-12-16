# ChatPostMessageRequest and API Payload Builders

When using the Java Slack SDK, each Web API call can be described using a strongly typed request model. For posting messages, the key model is **ChatPostMessageRequest**. Builders allow constructing requests field by field, making them readable, easy to validate, and easy to reuse in Java/Spring applications.

Instead of concatenating JSON strings or passing scattered parameters, build a complete request, validate required fields, and pass the request to **MethodsClient.chatPostMessage**. This lets business logic focus on content and routing, while the integration layer handles serializing requests to HTTP and processing responses from Slack.

## 1. Request Models and Response Models

A Web API call typically involves two objects:

- **Request model** describes what the application wants Slack to perform.
- **Response model** holds the outcome returned by Slack, including success status, error code, and data for the created message.

For **chat.postMessage**, the Java Slack SDK provides:

- **ChatPostMessageRequest**: the request sent to Slack.
- **ChatPostMessageResponse**: the response from Slack.
- **MethodsClient**: the client executing the Web API call using the configured token.

~~~mermaid
flowchart LR
    A["Business event"] --> B["Build ChatPostMessageRequest"]
    B --> C["Validate request"]
    C --> D["MethodsClient.chatPostMessage"]
    D --> E["Slack Web API"]
    E --> F["ChatPostMessageResponse"]
    F --> G{"isOk()"}
    G -->|true| H["Store channel and ts"]
    G -->|false| I["Classify error"]
~~~

The request model does not send the message itself. It only holds the data needed for the API call. Actual sending happens when calling **MethodsClient**. Similarly, successfully building a request does not mean Slack accepted the message; the response must be inspected.

## 2. Common Fields of ChatPostMessageRequest

Not every application needs to set all fields. Include in the payload only what serves the notification purpose.

| Request Field | Meaning | When to Use |
|---|---|---|
| **channel** | Channel ID or conversation ID receiving the message | Always specify the destination |
| **text** | Primary text content or fallback text for blocks | Should be present so notifications and screen readers have context |
| **blocks** | List of Block Kit layout blocks | When a structured layout is needed |
| **threadTs** | Timestamp of the parent message | When replying in an existing thread |
| **replyBroadcast** | Allows a thread reply to also appear in the channel | Enable only when channel followers need to see the reply |
| **unfurlLinks** | Enable/disable previews for links | Disable when previews create noise or expose unintended content |
| **unfurlMedia** | Enable/disable previews for media | Disable to keep messages compact |
| **mrkdwn** | Controls mrkdwn syntax parsing in text | When you need to control how Slack formats text |
| **username**, **iconEmoji**, **iconUrl** | Customize message display identity | Only when the app has appropriate customization permissions |

Property names in Java typically use camelCase, such as **threadTs**, **replyBroadcast**, **unfurlLinks**. When inspecting JSON sent over HTTP, the corresponding fields map to Slack API names such as **thread_ts**, **reply_broadcast**, and **unfurl_links**.

**channel** should be an ID retrieved from controlled routing configuration. Do not accept arbitrary channels from public requests. **threadTs** must be the parent message's timestamp in the exact same channel; do not use the timestamp of an earlier reply.

## 3. Adding the Java Slack SDK to the Project

With Maven, add the Slack API client to **pom.xml** and pin a version tested by the team:

~~~xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>YOUR_PINNED_SLACK_SDK_VERSION</version>
</dependency>
~~~

Do not use dynamic versions in production. Manage the version in a single place, such as a Maven property or dependency management, so modules use the same verified set of libraries.

Create **MethodsClient** from a bot token loaded through secure configuration:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
~~~

**SlackProperties** is application configuration bound via **@ConfigurationProperties**. Tokens must come from a secret manager or environment variables, never stored in a committed **application.yml**. If notifications can be disabled per profile, create the client or activate the sender only when the corresponding configuration is enabled and credentials are valid.

For multi-workspace systems, a single **MethodsClient** fixed to one token is insufficient for all tenants. Select the credential based on the verified installation/workspace before making the API call.

## 4. Building Requests with ChatPostMessageRequest.builder()

The straightforward approach is creating the request model with the builder, then passing the request to the client:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageRequest request = ChatPostMessageRequest.builder()
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
            .build();

        ChatPostMessageResponse response = methods.chatPostMessage(request);

        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack rejected message: " + response.getError()
            );
        }

        return response.getTs();
    }
}
~~~

The example assumes **SlackDeliveryException** is an internal runtime exception defined by the application. The request builder produces a request object; **MethodsClient** performs the actual HTTP call.

Unset fields use defaults or are omitted from the payload depending on the model. Do not rely on defaults for options affecting recipients such as channel, thread, or reply broadcasting. Set them explicitly when business logic requires specific behavior.

## 5. Using the Lambda Builder of MethodsClient

The Java Slack SDK also supports building requests inline using a lambda:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Payment service is experiencing errors.")
        .unfurlLinks(false)
        .unfurlMedia(false)
);
~~~

This style is concise when the request is used only once. Use **ChatPostMessageRequest.builder()** when you want to:

- Separate payload construction from the sending step.
- Pass the request across multiple layers or retain it for inspection.
- Write unit tests for request contents without calling Slack.
- Select fields dynamically based on configuration or event type.

Use the lambda builder when:

- The request is simple and used at a single call site.
- There is no need to share the request object between components.
- You want to keep the API call short and easy to read.

Both approaches produce requests for the same API. Pick a consistent convention in the project so maintainers easily recognize how payloads are constructed.

## 6. Building Block Kit with Model Builders

When a message needs a header, description, status, and context section, build **LayoutBlock** instances using the Java Slack SDK builders and attach the list to the **blocks** field.

Example:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.divider;
import static com.slack.api.model.block.Blocks.header;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

List<LayoutBlock> blocks = asBlocks(
    header(h -> h.text(plainText("Payment API needs inspection"))),
    section(s -> s.text(markdownText(
        "*Severity:* High\n*Status:* Investigating\n*Impact:* 18% of transactions failing."
    ))),
    divider(),
    section(s -> s.text(plainText(
        "Incident ID: INC-4821. Check the payment dashboard."
    )))
);
~~~

The static methods **asBlocks**, **header**, **section**, **divider**, **markdownText**, and **plainText** make Java code resemble Block Kit JSON structure. You can use static imports as shown or qualify class names for easier lookup when the team is unfamiliar with the DSL.

Then attach blocks to the request:

~~~java
ChatPostMessageRequest request = ChatPostMessageRequest.builder()
    .channel(channelId)
    .text("[High] Payment API: 18% of transactions failing. Incident INC-4821 is under investigation.")
    .blocks(blocks)
    .build();
~~~

When a message includes blocks, still provide meaningful top-level **text**. This serves as a fallback summary for notifications and assistive technologies. Do not convey severity or required actions solely through images, colors, or visual layout.

## 7. Building Requests for Thread Replies

To send a reply, include **threadTs** with the timestamp of the parent message:

~~~java
ChatPostMessageRequest replyRequest = ChatPostMessageRequest.builder()
    .channel(channelId)
    .threadTs(rootMessageTs)
    .text("Root cause identified and deploying fix.")
    .replyBroadcast(false)
    .build();

ChatPostMessageResponse replyResponse = methods.chatPostMessage(replyRequest);
~~~

Enable **replyBroadcast(true)** only when you want the reply to also appear in the channel. Otherwise, keep replies inside the thread to avoid cluttering the channel. The timestamp must come from the parent message's response or a verified Slack event; never fabricate timestamps and never use an earlier reply's timestamp as the thread root.

When sending the parent message via **chat.postMessage**, store **response.getTs()** along with **channelId**, workspace ID, and event ID. Subsequent updates look up that record to construct reply requests.

## 8. Building Payloads from Internal DTOs

Controllers and business classes should not depend directly on Slack request models. Create an internal DTO representing the application's notification, then convert the DTO to **ChatPostMessageRequest** in the Slack adapter.

Example DTO:

~~~java
public record SlackNotification(
    String eventId,
    String destinationKey,
    String title,
    String summary,
    String severity,
    String threadTs
) {}
~~~

Conversion adapter:

~~~java
public ChatPostMessageRequest toRequest(
        SlackNotification notification,
        String channelId) {

    String text = "[" + notification.severity() + "] "
        + notification.title() + ": " + notification.summary();

    var builder = ChatPostMessageRequest.builder()
        .channel(channelId)
        .text(text)
        .unfurlLinks(false)
        .unfurlMedia(false);

    if (notification.threadTs() != null
            && !notification.threadTs().isBlank()) {
        builder.threadTs(notification.threadTs());
        builder.replyBroadcast(false);
    }

    return builder.build();
}
~~~

Using **var** avoids depending on nested builder class names generated by the model. The key point is that the adapter layer handles mapping the DTO and only adds **threadTs** after verifying the thread belongs to the right channel/workspace.

**destinationKey** is an internal key, such as **payment-alerts**; the router maps it to an allowlisted channel ID. Never use **destinationKey** directly as a channel ID.

## 9. Separating Builders by Notification Type

When there are multiple event types, do not duplicate payload creation logic across multiple services. You can separate request-building methods per notification template:

~~~java
public ChatPostMessageRequest buildPaymentAlert(
        String channelId,
        String summary,
        String eventId) {

    return ChatPostMessageRequest.builder()
        .channel(channelId)
        .text("[High] Payment API: " + summary + " Event: " + eventId)
        .unfurlLinks(false)
        .unfurlMedia(false)
        .build();
}

public ChatPostMessageRequest buildSupportUpdate(
        String channelId,
        String summary,
        String requestId,
        String threadTs) {

    return ChatPostMessageRequest.builder()
        .channel(channelId)
        .threadTs(threadTs)
        .text("Support request update " + requestId + ": " + summary)
        .replyBroadcast(false)
        .build();
}
~~~

Each builder method should do one clear job. Do not create a giant builder with dozens of boolean flags when message types have differing requirements. Split profiles by event type, then share common helpers for channel, fallback text, thread, and unfurl settings where appropriate.

## 10. Validating Data Before Building Requests

Builders make object construction convenient, but they do not replace validation. Before building or sending, verify:

- Channel ID exists in configuration and belongs to the right workspace.
- Text is not null or whitespace-only.
- If blocks are present, fallback text remains meaningful.
- If **threadTs** is set, the timestamp is non-empty and belongs to the right channel.
- Block count and field lengths stay within Slack limits.
- URLs, mentions, and mrkdwn are generated from controlled data.
- Profile username/icon fields are added only when appropriate scopes are held.

Minimal validation example:

~~~java
private void validate(
        String channelId,
        String text,
        String threadTs) {

    if (channelId == null || channelId.isBlank()) {
        throw new IllegalArgumentException("Slack channel ID is required");
    }
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Slack text is required");
    }
    if (threadTs != null && threadTs.isBlank()) {
        throw new IllegalArgumentException("Thread timestamp must not be blank");
    }
}
~~~

If the application supports blocks-only messages, validation rules can allow empty text per API capabilities, though you must still verify how the message is read by screen readers and notifications. For operational alerts, clear fallback text is usually the safer choice.

## 11. Sending Requests and Inspecting Responses

After creating the request, call **MethodsClient.chatPostMessage** and check **isOk()**. The Slack Web API can return HTTP 200 with a body containing **ok: false**, so checking HTTP status alone is insufficient.

~~~java
public ChatPostMessageResponse send(ChatPostMessageRequest request)
        throws IOException, SlackApiException {

    ChatPostMessageResponse response = methods.chatPostMessage(request);

    if (!response.isOk()) {
        throw new SlackDeliveryException(
            "Slack API error: " + response.getError()
        );
    }

    if (response.getTs() == null || response.getTs().isBlank()) {
        throw new SlackDeliveryException(
            "Slack accepted the request without returning a message timestamp"
        );
    }

    return response;
}
~~~

On success, store **channel** and **ts** if later updates need to reply in the thread. Never store tokens or full sensitive payloads in logs. On failure, record the event ID, destination key, sanitized error code, and attempt count for traceability.

## 12. Distinguishing API Errors from Transport Exceptions

Two error categories must be handled separately:

| Category | Examples | Handling |
|---|---|---|
| API error response | **ok: false**, **missing_scope**, **channel_not_found**, **not_in_channel** | Classify by **error** field; fix scopes, channel, or payload |
| Transport error | Timeout, DNS, connection reset, HTTP 5xx | Bounded retry with backoff and jitter |
| Rate limit | HTTP 429 or **ratelimited** error | Honor **Retry-After** |
| Invalid request | Missing channel, malformed blocks, text too long | Fix the request; do not retry the same payload |

**IOException** or **SlackApiException** may occur when calling the API. Do not lump every exception into transient errors. If the response already reports missing scopes or a nonexistent channel, retrying will not fix configuration.

When a timeout occurs after sending, Slack may have received the message even though the application did not receive the response. Resending immediately may create duplicate messages. Attach a stable event ID, persist delivery status, and have a reconciliation process before retrying uncertain cases.

## 13. Testing Builders Without Calling Real Slack

Separate request construction from API invocation so contents can be unit tested. Properties of **ChatPostMessageRequest** can be asserted directly:

~~~java
@Test
void buildsThreadReplyRequest() {
    ChatPostMessageRequest request = ChatPostMessageRequest.builder()
        .channel("C0123456789")
        .threadTs("1712345678.000100")
        .text("Incident acknowledged.")
        .replyBroadcast(false)
        .build();

    assertEquals("C0123456789", request.getChannel());
    assertEquals("1712345678.000100", request.getThreadTs());
    assertEquals("Incident acknowledged.", request.getText());
}
~~~

This unit test verifies request mapping; it does not prove Slack accepted the message. Exact getter names should be verified against the model of the SDK version pinned in your project.

Tests should cover:

1. Basic request has the right channel and text.
2. Request with blocks also includes fallback text.
3. Reply request uses the root timestamp.
4. **replyBroadcast** is enabled only when policy requires it.
5. URL previews are disabled for messages containing sensitive links.
6. Channels outside the allowlist are rejected before calling the client.
7. Oversized payloads or blocks exceeding limits are detected before sending.
8. **ok: false** responses are converted into classified internal errors.
9. HTTP 429 honors **Retry-After**.
10. Timeouts do not cause the application to resend indefinitely.

For integration testing, use a sandbox workspace and test channel. Do not run tests that send messages to production channels in normal build pipelines.

## 14. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Building JSON via string concatenation | Broken escaping with quotes, Unicode, or input data | Use the SDK request models and serializer |
| Builder accepts channel from public requests | Can post to unintended channels | Use destination keys and an allowlist |
| Using **threadTs** without verifying channel | Wrong thread reply or Slack rejection | Store workspace/channel/root timestamp tuples |
| Blocks present without fallback text | Notifications or screen readers lack context | Add an independent summary text |
| Not checking **isOk()** | Missed API errors despite HTTP 200 | Inspect the response model |
| Duplicating builders across services | Inconsistent formatting and sending policies | Create a payload adapter or factory |
| Retrying every exception | Repeated sends and extra load on configuration errors | Classify errors before retrying |
| Logging full requests containing secrets or sensitive data | Exposes tokens and message contents | Log sanitized metadata |

## 15. ChatPostMessageRequest Checklist

- [ ] Slack Java SDK version is pinned in dependency management.
- [ ] **MethodsClient** is created from a secure token for the right workspace.
- [ ] Requests consistently use **ChatPostMessageRequest** or the lambda builder.
- [ ] Channel is selected from an allowlisted destination key.
- [ ] Text provides clear context; blocks have appropriate fallback content.
- [ ] **threadTs** is the root timestamp belonging to the right channel when replying.
- [ ] Unfurl, broadcast, and mrkdwn options are set as needed.
- [ ] Builders do not accept arbitrary control data from external requests.
- [ ] Responses are checked via **isOk()** and errors are classified.
- [ ] Unit tests verify payloads without calling real Slack.
- [ ] Logs contain no tokens or sensitive content.

**ChatPostMessageRequest** and its builders represent Slack payloads in structured Java that is easy to inspect and test. Separate business DTOs from request models, use builders at the integration adapter, validate channels/threads before sending, and always inspect responses to verify whether Slack actually accepted the message.

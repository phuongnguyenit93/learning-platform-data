# `MethodsClient` for Synchronous Web API Calls

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can use the Slack Java SDK to call the Slack Web API instead of manually constructing HTTP requests for each method. `MethodsClient` is the synchronous client: the application calls a method such as `chat.postMessage`, waits for Slack to return a response, and processes the result on the executing thread.

This model suits Spring MVC services, background workers, or scheduled tasks when the Slack call duration fits within the processing budget. Conversely, synchronous calls occupy a thread for the entire network wait. You must configure timeouts, limit concurrent requests, and classify errors before integrating it into business flows.

## What is `MethodsClient`?

The Slack Java SDK provides the `Slack` class as the entry point to clients. Call `Slack.getInstance().methods(botToken)` to obtain a `MethodsClient` bound to a bot token. This client provides strongly typed Java methods for the Web API, for example:

| SDK Method | Slack Web API | Purpose |
| --- | --- | --- |
| `authTest()` | `auth.test` | Verify the token and authentication/workspace info |
| `chatPostMessage(...)` | `chat.postMessage` | Send a new message or reply in a thread |
| `conversationsInfo(...)` | `conversations.info` | Read metadata of a conversation |
| `conversationsReplies(...)` | `conversations.replies` | Read the root message and replies in a thread |
| `chatUpdate(...)` | `chat.update` | Update a message the app has permission to edit |
| `chatDelete(...)` | `chat.delete` | Delete a message according to Slack permissions and policies |

Corresponding response types provide structured access to data, such as `isOk()`, `getError()`, or `getTs()`. The SDK also serializes requests and parses JSON responses. The application still needs to understand scopes, conversation permissions, rate limits, and preconditions for each Web API.

`MethodsClient` is a synchronous client; do not confuse it with `AsyncMethodsClient` or the SDK's asynchronous invocation mechanism. If calling from a processing thread where blocking is unacceptable, use the async client or offload the work to an appropriate worker instead of blocking the event loop.

## Adding the Slack Java SDK and Initializing the Client

Add the `slack-api-client` dependency to your Maven or Gradle project. Maven example (using a team-selected and centrally managed version):

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack.sdk.version}</version>
</dependency>
```

Do not copy an illustrative version from an old article without checking the project's dependency policy. Keep Slack SDK artifacts on compatible versions with each other and upgrade in a controlled manner.

The bot token should come from a secret manager or environment variable. Example Spring configuration referencing only variable names:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    default-channel-id: ${SLACK_DEFAULT_CHANNEL_ID}
```

Configuration can be mapped using `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    String botToken,
    String defaultChannelId
) {}
```

Register the configuration via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Do not commit real token values into YAML, do not print tokens to logs, and do not include tokens in exception messages.

## Initializing `MethodsClient` in Spring

For an application connecting to a single workspace, the client can be created when initializing the service:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.stereotype.Service;

@Service
public class SlackApiClientProvider {
    private final MethodsClient methods;

    public SlackApiClientProvider(SlackProperties properties) {
        this.methods = Slack.getInstance().methods(properties.botToken());
    }

    public MethodsClient methods() {
        return methods;
    }
}
```

This is an example for a single bot token. For multi-tenant applications or multiple Slack installations, do not use one default token for all workspaces. Fetch the token from an installation store keyed by the verified tenant/workspace, then create or manage the corresponding client. Have a caching and eviction policy when an installation is uninstalled or a token is replaced; never use user-submitted data to arbitrarily select a token.

Keeping the token inside the provider prevents business services from receiving tokens as arbitrary parameters. When configuration changes, update credentials through the OAuth/installation workflow and secret store, then refresh the client under a controlled lifecycle.

## Verifying Authentication with `auth.test`

After initialization, you can call `auth.test` to confirm which bot and workspace the token represents. This is a useful step during deployment or configuration diagnostics:

```java
import com.slack.api.methods.response.auth.AuthTestResponse;
import com.slack.api.methods.SlackApiException;
import java.io.IOException;

public void verifyToken(MethodsClient methods)
        throws IOException, SlackApiException {
    AuthTestResponse response = methods.authTest();

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack auth.test failed: " + response.getError());
    }

    log.info("Slack installation verified for team {}", response.getTeamId());
}
```

Log only non-sensitive metadata needed for operations, such as team ID or bot user ID if policy allows. Never log access tokens. `auth.test` confirms that the token is valid and establishes the authentication context; it does not prove the bot has permission to post to every channel or has been granted every required scope.

## Sending Synchronous Messages with `chatPostMessage`

`chatPostMessage` sends a message to the conversation specified by channel ID. Example:

```java
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.SlackApiException;
import java.io.IOException;

public String sendAlert(MethodsClient methods, String channelId, String text)
        throws IOException, SlackApiException {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

`channelId` must be a conversation ID that the token has permission to access. Do not use display names such as `#alerts` as durable identifiers. For private channels, the bot generally must be invited to the channel. The basic posting scope is typically `chat:write`; other conversation types or behaviors may require additional scopes and permissions.

The response contains the `ts` of the newly sent message. If business logic needs to continue the discussion in a thread, store this value as the root timestamp. Never generate timestamps using the application clock.

## Sending Thread Replies

When sending updates within the same thread, use `.threadTs(rootTs)`. `rootTs` is the `ts` of the parent message, not the timestamp of the most recent reply:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Resolved and monitoring the system."));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String replyTs = response.getTs();
threadStore.saveReply(channelId, rootTs, replyTs, incidentId);
```

Each reply has its own `ts`, but all replies in the thread share the `thread_ts` of the parent message. Store timestamps as strings to avoid decimal rounding. When editing or deleting a specific message, use that message's own `ts`.

## Reading Metadata and Thread Contents

`MethodsClient` provides typed methods for conversation APIs. Example reading channel metadata:

```java
ConversationsInfoResponse info = methods.conversationsInfo(request -> request
    .channel(channelId));

if (!info.isOk()) {
    throw new SlackDeliveryException(info.getError());
}

Conversation channel = info.getChannel();
log.info("Slack channel metadata refreshed: {}", channel.getName());
```

Example reading a thread:

```java
ConversationsRepliesResponse replies = methods.conversationsReplies(request -> request
    .channel(channelId)
    .ts(rootTs));

if (!replies.isOk()) {
    throw new SlackDeliveryException(replies.getError());
}

for (Message message : replies.getMessages()) {
    processMessage(message.getTs(), message.getText());
}
```

The examples above illustrate typed responses; import the corresponding models from the package of the SDK version your project uses. `conversations.replies` may return paginated results. For long threads, continue reading via cursor until all pages are retrieved; do not assume the first response contains the entire history. Read APIs also require scopes appropriate for the conversation type and installation permissions.

## Synchronous Means Waiting for the Response on the Same Thread

When calling `MethodsClient`, the Java thread executing the call waits for the network result. If Slack responds slowly, the Spring MVC request thread or calling worker is also held for that duration. This impacts throughput if the application sends many alerts concurrently.

A synchronous send flow typically consists of these steps:

1. Retrieve the installation and `MethodsClient` for the right workspace.
2. Validate the route and content before calling Slack.
3. Call the Web API method synchronously.
4. Wait for the response or an exception.
5. Classify the result, store `ts` on success, and signal an error on failure.

Do not call the synchronous Web API on a WebFlux event loop or inside a callback that must remain non-blocking. Under high load, place alerts into a queue and let workers with bounded concurrency perform the calls. This decouples the application's HTTP response time from Slack processing time.

## Handling Responses, Exceptions, and Slack Errors

There are two categories of outcomes to consider:

- Transport or execution errors, such as timeouts, DNS, TLS, or connection drops; the SDK may throw `IOException`.
- API or permission errors, such as `missing_scope`, `channel_not_found`, `not_in_channel`, or `invalid_auth`; check the response and exception according to your SDK version to obtain the Slack error code.

A service-layer handling pattern:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message));

    if (!response.isOk()) {
        handleSlackError(response.getError());
        return;
    }

    deliveryStore.markSent(eventId, response.getTs());
} catch (SlackApiException e) {
    // Record sanitized error code and response info per SDK version.
    deliveryStore.markFailed(eventId, "SLACK_API_ERROR");
    throw e;
} catch (IOException e) {
    // Transport error; delivery outcome may be unknown on timeout.
    deliveryStore.markUnknown(eventId);
    throw e;
}
```

This is an illustrative skeleton: `handleSlackError` and `deliveryStore` are internal components. Depending on the SDK version, API errors may be surfaced via an unsuccessful response or `SlackApiException`; handle both paths provided by the version in use. Do not assume every exception means Slack definitely did not receive the message.

| Error or Signal | Action |
| --- | --- |
| `missing_scope` | Add the correct OAuth scope and reinstall the app so the installation receives permissions |
| `not_in_channel` | Check channel membership and invite the bot if required by business logic |
| `channel_not_found` | Check channel ID and workspace context; do not auto-substitute channels by name |
| `invalid_auth` / `token_revoked` | Check installation and secret store; stop retrying until credentials are fixed |
| HTTP `429` | Honor `Retry-After` and retry within limits |
| Timeout / network error | Mark outcome as unknown when appropriate; reconcile or use deduplication before replaying |
| HTTP `5xx` | Bounded retry with backoff and jitter |

Do not infinitely retry permission, token, or channel errors. For `429`, wait for the duration specified by Slack. On timeout after sending, Slack may have created the message while the response was lost; store a correlation ID and status to avoid sending duplicate alerts.

## Timeouts, Concurrency, and Rate Limits

Because `MethodsClient` is synchronous, timeouts are part of the design. Configure the HTTP client/Slack SDK according to the capabilities of your SDK version, set sensible connect and read/request timeouts, and bound concurrent requests. Do not use arbitrarily long timeout values on request threads.

Slack enforces rate limits per method and workspace context. When receiving HTTP `429`, honor `Retry-After`. If sending many alerts, use a queue, bound concurrency, batch/group repeated alerts, and apply cooldowns to reduce noise. For other transient errors, use exponential backoff with jitter and a maximum retry count.

Do not sleep directly on request threads to wait for long retries. Schedule retries on a worker or message queue, persist event state, and ensure a single event is not unintentionally dispatched concurrently by multiple workers.

## Testing `MethodsClient` in a Spring Application

Decouple the Slack sending layer from business logic so the client can be mocked in unit tests. Tests should cover:

| Case | Expected Result |
| --- | --- |
| `auth.test` succeeds | Installation and workspace context recorded |
| Invalid token | Initialization/authentication check fails; token is not logged |
| `chat.postMessage` succeeds | Marked as sent and `response.ts` saved |
| API returns `missing_scope` | Permission error recorded; no continuous retries |
| Unreachable channel | Routing error reported and configured destination preserved |
| Sending reply in thread | Request uses the stored root timestamp |
| Reading multi-page thread | Worker continues via cursor until all results are fetched |
| HTTP `429` | Retry delayed according to `Retry-After` |
| Post-request timeout | Status handled as unknown outcome |
| Multiple concurrent alerts | Concurrency is bounded and does not exceed designed rate limits |

Integration tests should run against a test Slack workspace with a minimal-scope token. Verify that messages actually reach the right channel/thread, while confirming that tokens and payloads do not appear in logs. Never use production tokens in unit tests or fixtures.

## Implementation Guidelines

- Use `Slack.getInstance().methods(token)` to create a synchronous `MethodsClient`.
- Manage bot tokens with a secret manager and bind the client to the right installation/workspace.
- Use channel IDs, never display names, as routing keys.
- Check response `isOk()` and handle `SlackApiException`/`IOException` per SDK version.
- Save the `ts` returned when posting the root message; use the root `thread_ts` when sending replies.
- Store timestamps as strings and distinguish each message's timestamp from the root timestamp.
- Set timeouts, bound concurrency, and avoid blocking event loops.
- Honor `Retry-After`, retry within bounds, and prevent duplicate sends after timeouts.
- Test with mocks for error flows and a test workspace for real Slack behavior.

`MethodsClient` enables Java/Spring applications to call the Slack Web API using strongly typed methods and responses. When managing tokens properly per installation, understanding blocking characteristics, and thoroughly inspecting responses, exceptions, timeouts, and rate limits, applications can reliably deliver and manage Slack notifications in synchronous flows.

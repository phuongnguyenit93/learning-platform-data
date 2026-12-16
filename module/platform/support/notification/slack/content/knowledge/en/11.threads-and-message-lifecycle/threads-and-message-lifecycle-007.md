# Using `chat.getPermalink` to Link to Sent Notifications

After an application sends a notification to Slack, recipients often need to open that exact message to view context, discuss in the thread, or inspect handling status. The Slack Web API provides the `chat.getPermalink` method to retrieve a permanent URL pointing to an existing message. The application supplies the channel ID and message timestamp (`ts`); Slack returns a permalink that can be used in logs, admin portals, or another notification.

In a Java/Spring system, save `channel` and `ts` from the `chat.postMessage` response immediately upon a successful send. Then call `chat.getPermalink` with those exact two values. Do not construct URLs manually from channel names or guess Slack's URL structure, because the permalink returned by Slack is the authoritative link for that specific message.

```mermaid
flowchart TD
    A[Business event] --> B[chat.postMessage]
    B --> C{ok true?}
    C -->|No| D[Classify send error]
    C -->|Yes| E[Store channel and ts]
    E --> F[chat.getPermalink]
    F --> G{Permalink retrieved?}
    G -->|Yes| H[Save permalink]
    G -->|No| I[Retry lookup step separately]
    H --> J[Attach link to Block Kit or logs]
```

## 1. What is a permalink?

A permalink is a Slack-generated URL that opens a specific message. When a recipient opens the link, Slack navigates to the workspace and conversation containing that message, provided their account has access. Links help on-call engineers jump directly to the alert instead of searching manually through busy channels.

Permalinks are useful in cases such as:

- Embedding a link to the original alert inside an internal incident page or ticket.
- Storing the Slack link alongside a transaction ID, ticket, or incident.
- Creating an "Open Slack Notification" button in Block Kit.
- Sharing a reference to a specific message among members of the same workspace.
- Directing responders to the parent message before they read or reply in the thread.

A permalink does not grant access permissions. If the message is in a private channel, anyone opening the link must still be signed into the appropriate workspace and have permission to view the channel. The URL does not make private content public.

## 2. Capturing `channel` and `ts` after sending a message

The `chat.postMessage` method returns details of the created message, where the key fields needed to obtain a permalink are:

- `channel`: ID of the conversation containing the message.
- `ts`: timestamp identifying the message within that conversation.

Example response:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "message": {
    "text": "Payment PAY-1042 failed in production."
  }
}
```

Store `ts` as a string. Do not parse it into `float`, `double`, or a decimal number for storage, as type conversion can lose precision and cause the timestamp to stop matching Slack. Also never reconstruct `ts` from the application's system clock.

Example API call using the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatPostMessageResponse send(String channelId, String text) throws Exception {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
```

Only proceed to retrieve the permalink when the response has `isOk() == true` and valid `channel` and `ts` values. If `ok` is `false`, handle the `error` from the send step; never call `chat.getPermalink` with data not yet confirmed by Slack.

## 3. Calling `chat.getPermalink`

The `chat.getPermalink` method accepts two primary parameters:

| Parameter | Meaning |
|---|---|
| `channel` | Channel/conversation ID containing the message |
| `message_ts` | Timestamp of the message to retrieve the link for |

Illustrative JSON request:

```json
{
  "channel": "C0123456789",
  "message_ts": "1712345678.000100"
}
```

A successful response includes the `permalink` field:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "permalink": "https://workspace.slack.com/archives/C0123456789/p1712345678000100"
}
```

The URL above only illustrates the response shape. The application must use the exact `permalink` value returned by Slack rather than manually assembling URLs from the channel ID and timestamp.

With the Slack Java SDK, you can invoke it as follows:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatGetPermalinkResponse;

public class SlackPermalinkClient {
    private final MethodsClient methods;

    public SlackPermalinkClient(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatGetPermalinkResponse get(String channelId, String messageTs)
        throws Exception {
        return methods.chatGetPermalink(request -> request
            .channel(channelId)
            .messageTs(messageTs)
        );
    }
}
```

Verify response class names and SDK signatures against the dependency version used by your project. When the response has `isOk() == true`, retrieve the URL via `getPermalink()`. If `isOk()` is `false`, inspect `getError()` to classify the error. Do not mark the permalink as ready if the URL field is empty or missing.

## 4. Combining message delivery and permalink lookup in Spring

Sending a message and resolving its permalink can reside in one application service, while still keeping their outcomes independent. Sending a message is a write operation creating data in Slack; fetching a permalink is a read lookup for the already created message.

Example service:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public NotificationResult sendAndResolveLink(
        String channelId,
        String text
    ) throws Exception {
        ChatPostMessageResponse sent = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!sent.isOk()) {
            return NotificationResult.sendFailed(sent.getError());
        }

        String actualChannel = sent.getChannel();
        String messageTs = sent.getTs();
        if (actualChannel == null || messageTs == null) {
            return NotificationResult.sentWithoutLink(actualChannel, messageTs);
        }

        var linkResponse = methods.chatGetPermalink(request -> request
            .channel(actualChannel)
            .messageTs(messageTs)
        );

        if (!linkResponse.isOk() || linkResponse.getPermalink() == null) {
            return NotificationResult.sentWithoutLink(
                actualChannel,
                messageTs
            );
        }

        return NotificationResult.sent(
            actualChannel,
            messageTs,
            linkResponse.getPermalink()
        );
    }
}
```

The result model can distinguish a failed send from a successful send whose link could not yet be retrieved:

```java
public record NotificationResult(
    boolean sent,
    String channelId,
    String messageTs,
    String permalink,
    String errorCode
) {
    public static NotificationResult sendFailed(String error) {
        return new NotificationResult(false, null, null, null, error);
    }

    public static NotificationResult sentWithoutLink(
        String channelId,
        String messageTs
    ) {
        return new NotificationResult(true, channelId, messageTs, null, null);
    }

    public static NotificationResult sent(
        String channelId,
        String messageTs,
        String permalink
    ) {
        return new NotificationResult(true, channelId, messageTs, permalink, null);
    }
}
```

This example illustrates the main flow. In production code, retain the error code from the permalink step in a separate field so operations can investigate. Never return `sent = false` solely because the URL lookup step failed: Slack may have already created the message and recipients may already see the alert.

## 5. Persisting message references and permalinks

If the application needs to link back to notifications later, store the Slack reference alongside the business identifier. A record can include:

| Field | Meaning |
|---|---|
| `event_id` | Internal event ID used to prevent duplicate processing |
| `workspace_key` | Workspace where the notification was sent |
| `channel_id` | Conversation containing the message |
| `message_ts` | Timestamp of the message itself |
| `thread_ts` | Parent message timestamp if the record is a thread reply |
| `permalink` | URL returned by Slack from `chat.getPermalink` |
| `send_status` | Message delivery status |
| `permalink_status` | URL retrieval status |
| `created_at` | Timestamp recorded by the application |

Not every record has `thread_ts`. For a channel-level message, `message_ts` is that message's timestamp; if it is a reply, also save the parent message's timestamp to know which thread the reply belongs to.

Persist `channel_id` and `message_ts` immediately after `chat.postMessage` succeeds, before depending on the permalink lookup. You can use a `SENT_LINK_PENDING` state, then update it to `SENT_LINK_READY` once the URL is retrieved. If the permalink API temporarily fails, a worker can retry the lookup without resending the message.

Example persistence flow:

1. Receive the event and verify whether `event_id` has already been processed.
2. Send the message via `chat.postMessage`.
3. If `ok: true`, save `channel`, `ts`, and delivery success status.
4. Call `chat.getPermalink` using those exact saved values.
5. Save the permalink and mark link status as ready.
6. If step 4 fails, schedule a lookup retry using the already persisted data.

This design avoids duplicate posts when the initial send succeeds but the permalink lookup times out. Never re-run the entire `sendAndResolveLink` flow in a way that creates a new message if only the URL lookup failed.

## 6. Linking to root messages and replies in a thread

A Slack thread has a root message and replies. When posting a reply with `chat.postMessage`, the application passes `thread_ts` as the root message's timestamp. The reply response still returns a separate `ts` for that reply.

There are two distinct linking targets:

- To open the root message and the full thread context: use the channel ID and the root message's timestamp when calling `chat.getPermalink`.
- To open a specific reply: use the channel ID and that reply's `ts`.

Example:

```java
String rootTs = "1712345678.000100";

var reply = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("The on-call team has started checking the transaction.")
);

if (reply.isOk()) {
    String replyTs = reply.getTs();
    var rootLink = methods.chatGetPermalink(request -> request
        .channel(reply.getChannel())
        .messageTs(rootTs)
    );
    var replyLink = methods.chatGetPermalink(request -> request
        .channel(reply.getChannel())
        .messageTs(replyTs)
    );
}
```

Calling twice here only illustrates the two link targets. In a real application, only fetch the permalink for the root or reply when needed. Store `rootTs` and `replyTs` as strings; never replace `thread_ts` with a reply's timestamp when continuing replies in the same thread.

If the system posts multiple notifications for the same incident, store separate references for each channel and each root message. A single incident may have multiple independent threads across different channels.

## 7. Embedding permalinks in Block Kit

Once you have a permalink, you can create a URL button in an `actions` block so recipients can open the exact Slack message. For instance, an internal admin page or summary post can display an "Open Original Notification" button pointing to the saved permalink.

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Open Slack Notification"
      },
      "url": "https://workspace.slack.com/archives/C0123456789/p1712345678000100",
      "action_id": "open_slack_message"
    }
  ]
}
```

The URL in this example is illustrative. When creating the button, use the exact permalink returned by Slack. A button with a `url` field performs navigation; it does not require an Interactivity callback just to open the link. If a button needs to trigger a business action, use an appropriate action and verify interactive requests on the backend.

You can also embed a permalink into `mrkdwn` content as a labeled link:

```text
<https://workspace.slack.com/archives/C0123456789/p1712345678000100|Open original notification>
```

Escape dynamic data according to Slack `mrkdwn` rules and never allow external clients to supply arbitrary URLs. Links should come from Slack responses or from a stored and verified reference registry.

## 8. Incoming Webhooks and limitations for retrieving permalinks

Incoming Webhooks are suited for one-way posting to the channel bound to the webhook. The response typically confirms only that the request was accepted, such as an `ok` body; it does not return complete `channel` and `ts` fields like `chat.postMessage`.

Because `chat.getPermalink` requires a channel ID and message timestamp, the application cannot invoke this method solely from a webhook URL or the outgoing payload. If the workflow requires saving a permalink immediately after sending, the Slack Web API with a bot token is generally a better fit because the application receives `channel` and `ts` upon creating the message.

If the system still uses an Incoming Webhook, it needs another mechanism to obtain the message reference, such as a configured Slack event stream capturing the message timestamp, or switching notification types that require permalinks to the Web API. Never assume a webhook URL can be reverse-engineered into a channel ID or timestamp.

## 9. Errors when calling `chat.getPermalink`

Fetching a permalink is a separate API call and can fail even when the message was delivered successfully. Situations to classify include:

| Situation | Possible cause | Handling |
|---|---|---|
| `ok: false` | Slack rejected the lookup request | Inspect `error` and check parameters/permissions |
| Channel not found | Wrong channel ID, token belongs to another workspace, or conversation inaccessible | Reconcile channel ID and sending workspace |
| Message not found | Wrong `message_ts`, message is no longer available, or does not belong to the given channel | Use the raw `ts` from the send response and its matching channel |
| `invalid_auth` | Token is invalid or revoked | Check secrets and Slack app installation |
| HTTP 429 | Rate limit | Respect `Retry-After` |
| Timeout or HTTP 5xx | Network issue or transient service error | Retry only the permalink lookup within limits |
| Successful response missing URL | Incomplete response or SDK/API version mismatch | Log adapter error and inspect actual response |

Exact error codes depend on the Slack method and response. Rely on the actual `error` value rather than assuming all cases share the same code.

Crucially, never resend the notification message just because fetching the permalink failed. Preserve the sent message status, channel ID, and timestamp; then retry `chat.getPermalink` if the failure may be transient. If the error stems from invalid data or missing permissions, fix the root cause before retrying.

## 10. Retries, rate limits, and consistency

`chat.getPermalink` does not create a new message, so it can be retried independently without posting duplicates to the channel. Even so, limit retry attempts and respect rate limits.

- When Slack returns HTTP 429, read the `Retry-After` header and schedule the next request after the requested delay.
- For HTTP 5xx or transient network errors, apply exponential backoff with jitter.
- For channel/message-not-found errors, verify parameters and permissions before retrying.
- Do not repeatedly poll for the same message if the permalink is already saved and still valid.
- Record `event_id`, `channel_id`, `message_ts`, attempt count, and error code for observability.

Do not hold a database transaction open across two network requests. Persist `SENT_LINK_PENDING`, commit, and have a separate worker call `chat.getPermalink` and update the link. This shortens transaction duration and allows recovery if the application stops after Slack has already created the message.

If the initial message send times out and you do not know whether Slack created the message, that is different from a permalink failure. Handle ambiguous send outcomes via event IDs, reconciliation, or deduplication mechanisms; never use permalink retries as a substitute for determining whether a message exists.

## 11. Securing and sharing permalinks

A permalink is not a bot token or webhook secret, yet it can reveal workspace, channel, and references to internal content. Handle links according to your organization's data policies:

- Display them only to users authorized to view the corresponding incident or ticket.
- Do not include sensitive content in query parameters of internal URLs or Slack links.
- Do not treat a permalink as an authentication mechanism or a replacement for application-level authorization checks.
- When sending links to email, tickets, or external systems, verify recipients have access to the workspace and channel.
- Do not log raw message payloads or secrets alongside permalinks.

Users opening a permalink may be prompted to sign into Slack or switch workspaces. If they are not members of a private channel, Slack will not grant access merely because they possess the URL. Internal applications should show an appropriate message when a user cannot access the link.

## 12. Testing permalink retrieval

Most logic can be tested by mocking `MethodsClient` without posting real messages to a workspace.

**Unit tests for the send flow:** when `chat.postMessage` returns `ok: true`, the service passes the exact `channel` and `ts` to `chat.getPermalink`. When `ok: false`, the service does not call the link lookup method.

**Unit tests for permalink responses:** when `chat.getPermalink` returns `ok: true` and a URL, the service saves the permalink. When it returns `ok: false`, the service keeps the message marked as sent while marking the link as pending or errored.

**Retry tests:** simulate HTTP 429 and verify the worker honors `Retry-After`; simulate a timeout in the lookup step and confirm `chat.postMessage` is not called again.

**Thread tests:** confirm root links use the root timestamp, reply links use the reply timestamp, and both requests use the thread's channel ID.

**Permission tests:** simulate inaccessible channels, message-not-found, and invalid tokens; verify errors are classified without producing duplicate messages.

**Integration tests:** send a test message to a private test channel, retrieve the permalink using the app token, open the link with a member account, and confirm it navigates to the exact message. Never use customer content or production data in tests.

Basic test scenarios:

| Scenario | Expected result |
|---|---|
| Send succeeds, permalink succeeds | Persist channel ID, `ts`, and permalink |
| Send fails | Do not call `chat.getPermalink` |
| Send succeeds, permalink times out | Retain sent message status; retry lookup separately |
| Invalid channel ID or `ts` | Record lookup error without sending another message |
| Thread reply | Use reply's or root's `ts` according to the link target |
| Webhook returns no `ts` | Do not assume permalink can be retrieved directly |
| Link to a private channel | Only users with channel access can view the content |

## 13. Comprehensive example: saving links for payment alerts

Suppose the application sends a `PaymentFailed` alert to `payments-on-call` via `chat.postMessage`. Slack returns `channel = C0123456789` and `ts = 1712345678.000100`. The application saves both values with `eventId` and sets status `SENT_LINK_PENDING`.

A worker picks up the pending record and calls `chat.getPermalink` with the saved channel ID and timestamp. When the response has `ok: true`, the worker stores the permalink and transitions status to `SENT_LINK_READY`. The payment details page displays an "Open Slack Notification" button backed by this URL. When an on-call engineer opens the link, Slack navigates directly to the alert if their account has access to the channel.

If Slack returns 429, the worker waits according to `Retry-After` and retries the lookup. If it times out, the worker continues looking up with the same channel and `ts`. The worker never resends the payment alert. When the on-call team replies in the thread, the application saves the reply's timestamp if a direct link to that specific response is needed; if only linking to the parent discussion is required, it uses the parent message's timestamp.

With this approach, permalinks become durable, reusable references for sent messages. Separating message delivery, timestamp persistence, and URL lookup helps Java/Spring systems avoid duplicate notifications, maintain accurate links, and enable operators to jump straight to the right context in Slack.

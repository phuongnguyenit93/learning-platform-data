# Limitations on Updating, Deleting, and Managing Messages When You Only Have a Webhook URL

An Incoming Webhook is a straightforward way for a Java/Spring application to post notifications into a configured Slack channel. However, a webhook URL is a one-way message-posting endpoint: it allows the application to post payloads, but provides no API to read history, search messages, edit, or delete previously posted messages. A webhook's success response also does not return the message's `ts` timestamp for the application to manage its subsequent lifecycle.

This lesson belongs to the **Incoming Webhook** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery errors, and testing. The focus here is understanding message-management limitations when holding only a webhook URL and choosing the Web API when the application needs message lifecycle control.

After this lesson, you will be able to:

- Distinguish posting a message via Incoming Webhook from managing messages via the Web API.
- Explain why a webhook URL alone is insufficient to update, delete, or read back messages.
- Design correction notifications when old messages cannot be edited through a webhook.
- Choose the Web API and persist `channel` and `ts` when editing or deleting messages is needed.
- Safely manage retries, duplicate prevention, threads, and webhook URLs.

## 1. A Webhook URL Is a One-Way Posting Endpoint

An Incoming Webhook provides a URL bound to a Slack app and the channel selected during configuration. The application sends an HTTP POST with a JSON payload to that URL; Slack accepts the payload and posts the message to the corresponding channel.

Webhooks fit notifications with simple lifecycles, such as:

- Reporting once when a service enters a degraded state.
- Announcing that a deployment has completed.
- Sending a periodic summary into an operations channel.
- Posting alerts where the application never needs to edit or delete the old message afterward.

A webhook URL is not a general Web API session. The application cannot pass arbitrary parameters asking the webhook to return history, search messages by content, edit a posted message, or delete a message. The URL is typically bound to a channel when installed; manage each URL as a fixed destination rather than treating it as a router to any channel.

| Need | Using Only an Incoming Webhook URL |
|---|---|
| Post a new message | Yes |
| Post plain text or Block Kit content | Yes |
| Reply in a thread when a valid `thread_ts` is known | Yes, via payload containing `thread_ts` |
| Read history or search messages | No |
| Receive `ts` of the newly posted message from the webhook response | No |
| Edit a posted message via webhook URL | No |
| Delete a posted message via webhook URL | No |
| Arbitrarily change the target channel per request | Should not be assumed; URL is configured for one destination |

Therefore, deciding to use a webhook should be driven by the notification's lifecycle. If a message only needs to be posted and remain static, a webhook usually suffices. If business logic must update status, revise content, delete messages, or query previously sent messages, design the delivery flow around the Web API from the outset.

## 2. Why Webhooks Cannot Update or Delete Messages

A webhook request carries only the payload to post. Slack returns an acknowledgment status—typically HTTP `200` with body `ok`—rather than returning a full message object or `ts` timestamp. The application learns that the request was accepted, but receives no message identifier to pass into management operations.

Nor does a webhook URL expose methods like `chat.update`, `chat.delete`, `conversations.history`, or `conversations.replies`. Those operations belong to the Web API and require an access token with appropriate scopes. Possessing a webhook URL does not grant the application permission to invoke Web API methods.

Design consequences:

1. You cannot store only a webhook URL and expect to retrieve posted messages later.
2. There is no `ts` in the webhook response for the application to use as an update or delete reference.
3. You cannot inspect channel history via a webhook URL to confirm whether a prior message still exists.
4. If incorrect content was sent, the application must post a correction message or follow appropriate Slack administrative procedures; it cannot call the webhook again to modify the old message.
5. If a workflow must manage messages by event ID, use the Web API to post the root message and store the returned identifiers.

Do not confuse a webhook's ability to post a reply into a thread with message-management capabilities. `thread_ts` only tells Slack which thread the new message belongs to. It grants no permission to edit or delete the root message or the reply just posted.

## 3. Posting New Messages and Replying in Threads via Webhook

Webhooks accept payloads containing `text` and `blocks`. When replying to an existing thread inside the channel bound to the webhook, the payload can include the root message's `thread_ts`.

Example payload for posting a new notification:

```json
{
  "text": "payment-api đang gặp lỗi kết nối cơ sở dữ liệu."
}
```

Example payload for replying in a thread:

```json
{
  "text": "Đã xác định nguyên nhân, nhóm vận hành đang khôi phục kết nối.",
  "thread_ts": "1732100000.000100"
}
```

`thread_ts` must be the root message's timestamp in the exact conversation configured for the webhook. If the timestamp belongs to another channel or is invalid, Slack cannot place the message in the desired thread. If the root message was also posted by a webhook, the application did not receive `ts` in the webhook response; another pre-designed and verified identifier source is needed before sending a reply. When no reliable `thread_ts` is available, post a new message rather than guessing a timestamp.

Messages posted as replies via webhook share the same management limitations as root messages: the webhook response does not provide the reply's `ts` for the application to update or delete later. If each update requires independent tracking, persist event IDs and consider the Web API.

## 4. Handling Scenarios Where Sent Content Needs Correction

Because webhooks cannot edit already-posted messages, applications should define a clear correction policy. For example:

- Post a new message starting with a **Correction** label and referencing the prior alert by event ID.
- Explicitly state which information was inaccurate and what the replacement information is.
- If the incident is ongoing, post updates in the thread when a valid `thread_ts` exists.
- Mark the event as corrected in internal systems so subsequent processing uses the accurate data.
- Avoid re-sending the erroneous alert verbatim if doing so confuses readers or adds noise.

Example correction message:

```text
ĐÍNH CHÍNH — INC-2026-0042
Thông báo trước ghi nhận payment-api mất kết nối cơ sở dữ liệu.
Kiểm tra lại cho thấy lỗi nằm ở dịch vụ định tuyến mạng.
Trạng thái hiện tại: đã khôi phục; vui lòng dùng cập nhật này làm thông tin chính xác.
```

A correction is a new message; it does not alter the old content. If the old message contained secrets, personal data, or content sent to the wrong audience, do not merely send a correction message and consider the matter closed. Trigger your data-incident response procedure and ask authorized workspace personnel to handle the old message according to governance policies. The application cannot delete it using a webhook URL.

## 5. When Should You Switch to the Web API?

Use the Web API whenever messages have an application-managed lifecycle. Typical needs include:

- Updating an alert as its status changes from investigating to resolved.
- Deleting a message posted by the application when business rules require retraction and policy permits.
- Storing `ts` so all subsequent updates target the exact root message.
- Reading back or reconciling message history under granted API scopes.
- Dynamically routing across multiple channels or DMs.

With `chat.postMessage`, Slack returns message metadata including `channel` and `ts` on success. The application must persist both values alongside the internal `event_id`. When edits are needed, call `chat.update` with the exact channel and timestamp. When deletion is needed, call `chat.delete` with the same identifiers. Message-management operations require tokens with matching scopes, and the message must belong to an identity the token is authorized to manage—typically messages posted by that bot itself.

Example Web API flow:

```text
chat.postMessage(channel, text)
        |
        v
Save channel + ts + event_id
        |
        +---- status changes --------> chat.update(channel, ts, new_text)
        |
        +---- retraction needed -----> chat.delete(channel, ts)
```

Do not rely on `chat.update` or `chat.delete` to manage messages sent via a webhook. If controlled editing or deletion is required, post the root message via the Web API so the application receives and persists the identifiers at send time.

## 6. Lifecycle Management Example with the Slack Java SDK

The application needs a bot token granted the `chat:write` scope. Load the token from a secret manager or environment variable; never place it directly in source code:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Example service that posts a message and returns the persisted identifier:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

public record SlackMessageRef(String channelId, String ts) {}

@Service
public class ManagedSlackMessageService {
    private final MethodsClient methods;

    public ManagedSlackMessageService(MethodsClient methods) {
        this.methods = methods;
    }

    public SlackMessageRef post(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text(text)
                        .build());

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return new SlackMessageRef(response.getChannel(), response.getTs());
    }
}
```

When `post` succeeds, store `SlackMessageRef` in your data store tied to `event_id`. Do not store `ts` alone, because a timestamp is meaningful only alongside its conversation and workspace. If the application serves multiple workspaces, the storage key should include the workspace or installation ID.

Example of updating a message posted by the application:

```java
import com.slack.api.methods.request.chat.ChatUpdateRequest;
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public void update(SlackMessageRef ref, String newText)
        throws IOException, SlackApiException {
    ChatUpdateResponse response = methods.chatUpdate(
            ChatUpdateRequest.builder()
                    .channel(ref.channelId())
                    .ts(ref.ts())
                    .text(newText)
                    .build());

    if (!response.isOk()) {
        throw new IllegalStateException(
                "Slack could not update message: " + response.getError());
    }
}
```

Example of deleting a message posted by the application:

```java
import com.slack.api.methods.request.chat.ChatDeleteRequest;
import com.slack.api.methods.response.chat.ChatDeleteResponse;

public void delete(SlackMessageRef ref)
        throws IOException, SlackApiException {
    ChatDeleteResponse response = methods.chatDelete(
            ChatDeleteRequest.builder()
                    .channel(ref.channelId())
                    .ts(ref.ts())
                    .build());

    if (!response.isOk()) {
        throw new IllegalStateException(
                "Slack could not delete message: " + response.getError());
    }
}
```

These snippets illustrate the SDK methods; place them in the same service or inject `MethodsClient` per your project's Spring layout. Before calling update/delete, verify that the message record belongs to the right workspace and bot installation. Slack can still reject requests if the message is not owned by the token's identity, the channel is no longer available, or the token lacks required scopes.

## 7. Persisting Identifiers and Delivery Status

When using the Web API, persist a delivery record per message. An illustrative data structure:

```text
event_id: INC-2026-0042
workspace_id: T0123456789
delivery_mode: WEB_API
channel_id: C0123456789
message_ts: 1732100000.000100
status: SENT
```

With webhooks, you can store application-side request status, but there is no `message_ts` from the webhook response:

```text
event_id: INC-2026-0042
delivery_mode: INCOMING_WEBHOOK
destination_key: support-alerts
payload_hash: sha256:example
http_status: 200
response_body: ok
status: ACCEPTED
```

`ACCEPTED` here means the endpoint responded successfully under the webhook protocol; it is not proof that the application can later retrieve or manage the message via API. Never store the full webhook URL in delivery records. Store only a configured destination key such as `support-alerts`, while retrieving the URL from the secret manager at send time.

If using webhooks for one-way notifications, you can embed the event ID in the message text or a Block Kit context element so operators can correlate it with internal records. A correlation ID helps readers and support teams recognize messages, but it does not replace `channel` and `ts` when calling Web API message-management methods.

## 8. Retries and Duplicate Delivery Risks

Webhooks do not return a message timestamp. Therefore, when a request times out after Slack may have already received the payload, the application cannot rely on the response to determine whether the message appeared. Retrying immediately can create a duplicate message.

Delivery design should include:

- A unique `event_id` for the business event.
- An outbox or delivery-state table to prevent multiple workers from sending the same event.
- Clear statuses such as `PENDING`, `SENDING`, `ACCEPTED`, `FAILED`, and `UNKNOWN`.
- Bounded retries and backoff with jitter for transient errors.
- Honoring `Retry-After` when Slack returns HTTP `429`.
- Reconciliation or manual handling workflows for timeouts with uncertain outcomes.

Do not treat every HTTP error as retryable. Payload errors, revoked URLs, or misconfigured destinations require fixing the root cause. On timeout, set status to `UNKNOWN` when you cannot confirm whether Slack accepted the request; retry decisions must weigh duplicate risk against alert criticality.

If the application must be able to confirm the exact message created, edit it, or delete it later, the Web API provides the appropriate management flow: send via `chat.postMessage`, receive `channel` and `ts`, store the identifiers, and perform follow-up operations.

## 9. Protecting and Rotating Webhook URLs

A webhook URL is a bearer-style secret: anyone possessing the URL can attempt to post content to its bound destination. The URL does not grant permission to read channel history, yet if exposed it can be abused for spam or spoofed messages in the channel.

- Store the URL in a secret manager or environment variable, such as `SLACK_INCOMING_WEBHOOK_URL`.
- Never commit URLs to Git, shared config files, logs, tickets, or public documentation.
- Do not expose URLs in exceptions, tracing spans, or error messages.
- Separate webhooks by environment and destination; never use test URLs in production.
- When a URL is exposed, revoke or rotate the webhook in Slack app configuration, update the secret, and verify the new URL works.
- Restrict secret read permissions strictly to services that need to send.

If a webhook URL leaks and unwanted messages are posted, rotating the URL only stops further use of the old URL; it does not automatically remove messages that already appeared. Dealing with previously posted messages requires authorized Slack personnel or a separate governance workflow. Do not confuse credential revocation with retracting sent content.

## 10. Choosing Architecture by Management Needs

| Requirement | Appropriate Implementation | Data to Persist |
|---|---|---|
| Post an alert once to a fixed channel | Incoming Webhook | `event_id`, destination key, HTTP status, and payload hash |
| Post updates into a known thread | Webhook with `thread_ts` or Web API | Verified conversation ID and root timestamp |
| Edit a message as status changes | Web API `chat.postMessage` + `chat.update` | Workspace, channel ID, and message `ts` |
| Delete a message per business rules | Web API `chat.postMessage` + `chat.delete` | Workspace, channel ID, and message `ts` |
| Read back or reconcile messages | Web API with matching read scopes | Message IDs and required access context |
| Select channels or DMs per event | Web API with router | Installation/workspace, conversation ID, recipients, and delivery result |

A system can use both approaches: webhooks for fixed, one-way alerts; the Web API for stateful, managed messages. Keep the two flows clearly separated in configuration and delivery records so management operations are never mistakenly invoked on webhook-only message references.

## 11. Testing Webhook Limits and Web API Management Flows

Testing must confirm the application understands the capabilities of each delivery mechanism.

For Incoming Webhooks:

1. Send a valid payload and assert HTTP status and `ok` response body.
2. Confirm the application does not expect `ts` or a message ID in the webhook response.
3. Confirm configuration disallows choosing an arbitrary channel outside the webhook's bound destination.
4. Send a reply with a valid `thread_ts` in the right channel and verify the message appears inside the thread.
5. Send a payload with an invalid `thread_ts` and verify the error is recorded without infinite retries.
6. Simulate a timeout to verify `UNKNOWN` status and duplicate-prevention policy.
7. Verify logs and exceptions contain no webhook URLs.

For the Web API:

1. Call `chat.postMessage`, verify a successful response, and persist `channel` and `ts`.
2. Call `chat.update` with the right identifier pair and verify the content changes.
3. Call `chat.delete` on a test message posted by the bot and verify the result.
4. Test error handling when using a `ts` belonging to another channel or a message not owned by the bot.
5. Test a token missing required scopes and verify error handling does not leak the token.
6. Verify internal state transitions occur only after Slack returns the corresponding outcome.

Run integration tests in a test workspace and a channel dedicated to testing. Never use production channels to test message deletion. Never use real messages posted by other users to test update/delete permissions.

## 12. Example: Choosing a Mechanism for Operational Alerts

Suppose a support system sends alerts when `payment-api` begins degrading. If the requirement is merely posting an alert to `#support-alerts`, an Incoming Webhook is a simple choice. The application sends the payload once and persists `event_id`, destination key, and HTTP result. When new information arrives, the application posts a follow-up message or replies in a thread if a reliable root timestamp is already available.

If the business requirement specifies a single message whose content updates in place—for example, changing from "Investigating" to "Resolved"—use the Web API. The application posts the root message via `chat.postMessage`, saves `channel` and `ts`, and calls `chat.update` whenever status changes. If an event is canceled and policy permits retracting the message, the application calls `chat.delete` on the bot-managed message.

If the application currently holds only a webhook URL and new product requirements introduce editing or deletion, change the delivery mechanism and provision appropriate Web API permissions. You cannot add message management simply by adding fields to webhook payloads or saving the URL. Clearly identify which messages belong to one-way flows and which require managed lifecycles before implementation.

## Conclusion

An Incoming Webhook URL is suited for posting one-way messages to a configured destination. It does not provide history, message timestamps, or edit/delete operations; `thread_ts` only allows posting replies to a known thread. When message lifecycle management is required, use the Web API to post the root message, persist workspace, channel ID, and `ts`, and invoke `chat.update` or `chat.delete` with an appropriately scoped token. Clearly separating these two delivery patterns, protecting webhook URLs, and controlling retries keep notification systems safe, traceable, and low-noise.

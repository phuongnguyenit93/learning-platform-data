# Limitations on Updating Ephemeral Messages and Messages Sent by Other Identities

Slack distinguishes between standard messages, ephemeral messages, and the identity that created a message. These distinctions determine whether an application can store a reference, update, delete, or continue a thread. A message appearing in the Slack UI does not mean every token belonging to the same app can modify it.

With `SUPPORT_NOTIFICATION_SLACK` on Java/Spring, choose the message type according to your goal. Use ephemeral messages to return private, short-lived feedback to a single person in a conversation; use `chat.postMessage` for alerts that must persist in history, be referenced by timestamp, and continue in threads. When updating or deleting standard messages, use a token representing the exact author that sent that message. `chat.update` is not a tool for editing any message the app can see.

## 1. How do standard messages and ephemeral messages differ?

### Standard messages

`chat.postMessage` posts a message to a conversation such as a channel or DM. The message appears in conversation history according to member access permissions and can be referenced by the `channel` and `ts` pair returned by Slack. The application can store this reference to update the message via `chat.update`, delete it via `chat.delete`, or post replies via `thread_ts`, provided permissions and authorship conditions are met.

This is the right choice for operational alerts, incident notifications, scheduled reports, or information that must remain available for others to review later. If an alert needs to be tracked in a thread, create the root message via `chat.postMessage` and persist `channel_id` and `ts`.

### Ephemeral messages

`chat.postEphemeral` sends a message visible only to the specified user in a conversation. Others in the same channel do not see that ephemeral content. It fits private feedback for an individual's action, such as reporting input validation errors, confirming an action, or reminding the user they lack permission to perform an operation.

Ephemeral messages have important limitations:

- Slack does not guarantee that an ephemeral message is always delivered to the user.
- Ephemeral messages do not persist as standard messages in conversation history and can disappear when the user reloads Slack.
- Do not use ephemeral messages for critical alerts that require retention, auditing, or handoff to another on-call engineer.
- Do not use ephemeral messages as the root message of a thread requiring long-term tracking.
- Ephemeral messages cannot be updated or deleted with `chat.update` or `chat.delete` like standard messages.

The `chat.postEphemeral` response may provide `message_ts` in some cases, but that timestamp does not turn an ephemeral message into a persistent message and does not allow `chat.update` to edit it. Treat sending an ephemeral message as transient feedback, not as a durable message reference with a standard message lifecycle.

| Criterion | `chat.postMessage` | `chat.postEphemeral` |
|---|---|---|
| Who sees it? | Members with access to the conversation | Only the specified user |
| Stored in conversation history? | Yes | Not as a standard message |
| Guaranteed user delivery? | Do not infer the user read it solely from API success | Slack does not guarantee ephemeral delivery |
| Suitable as a persistent thread root? | Suitable | Not suitable |
| `chat.update` / `chat.delete` | Possible with matching author and permissions | Not supported for ephemeral messages |
| Appropriate use cases | Alerts, team notifications, trackable content | Private, short-lived feedback for one person |

## 2. Sending ephemeral messages to the right user and conversation

The `chat.postEphemeral` method must specify both the conversation and the recipient user. `channel` is the conversation ID; `user` is the user ID. These two values are not interchangeable. The target user must belong to the appropriate conversation context and the installation token must have permission to call the method.

Example with the Java Slack SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostEphemeralResponse;

public class SlackEphemeralNotifier {
    private final MethodsClient methods;

    public SlackEphemeralNotifier(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendPrivateFeedback(
        String conversationId,
        String userId,
        String message
    ) throws Exception {
        ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
            .channel(conversationId)
            .user(userId)
            .text(message)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack ephemeral message failed: " + response.getError()
            );
        }
        // API acceptance does not guarantee the user read or received the message.
    }
}
```

`MethodsClient` must be created using the token from the right installation/workspace. Check the `chat:write` scope and conversation access rules per channel type and current method documentation. The target user must be eligible in that conversation; if the user is not in the conversation or the token lacks access, Slack may reject the request.

Never take a user ID from an arbitrary client-supplied field and send immediately. If the user ID comes from a Slack interaction payload, verify the request signature and reconcile `team_id`, installation, and conversation context. If the user ID comes from an internal system, verify the mapping to the Slack user in the right workspace.

## 3. Why cannot ephemeral messages be updated with `chat.update`?

`chat.update` operates on persistent standard messages identified by `channel` and `ts`. Slack treats ephemeral messages as transient responses targeted at a single user without a persistent message lifecycle in the conversation. Thus, even if a response returns `message_ts`, saving it does not permit `chat.update` to replace the ephemeral message's content.

If you need to change private feedback content, choose one of these approaches:

- Send a new ephemeral message explaining the updated status.
- Use the response mechanism tied to an interaction, if the action originated from an interactive payload and is still within its validity window.
- If the status needs long-term tracking, post a standard message via `chat.postMessage` and update that message via `chat.update`.

Do not attempt to call `chat.update` with an ephemeral timestamp and retry upon failure. That is a message-type limitation, not a transient network error.

## 4. Standard messages can only be edited by the exact author

Slack binds a message to the identity that created it. When the backend calls `chat.postMessage`, the author is the bot or user associated with the token authenticating the request. Having multiple tokens under the same Slack app does not merge those identities into one.

Under normal rules, `chat.update` and `chat.delete` only allow the authenticated author to modify messages posted by that same identity. For example:

- A message posted by a bot using a bot token can be updated with the bot token from that same installation, provided the method and permissions remain valid.
- A message posted by a user using a user token belongs to that user's identity; the app's bot token cannot claim authorship to edit it.
- A message sent by another bot or another user cannot be edited simply because the current app can read the conversation.

Therefore, an application holding both a bot token (`xoxb-...`) and user tokens (`xoxp-...`) must track which token identity created each message. Using a different token type or another user's token can trigger errors such as `cant_update_message`, `cant_delete_message`, or equivalent permission errors.

### Updating bot-created messages

When posting a parent message, save `channel` and `ts` from the successful response. Afterward, use that same bot identity to call `chat.update`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public class SlackMessageLifecycle {
    private final MethodsClient methods;

    public SlackMessageLifecycle(MethodsClient methods) {
        this.methods = methods;
    }

    public MessageReference publish(String channelId, String text) throws Exception {
        ChatPostMessageResponse posted = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!posted.isOk() || posted.getTs() == null) {
            throw new IllegalStateException(
                "Slack post failed: " + posted.getError()
            );
        }

        return new MessageReference(posted.getChannel(), posted.getTs());
    }

    public void update(MessageReference message, String newText) throws Exception {
        ChatUpdateResponse updated = methods.chatUpdate(request -> request
            .channel(message.channelId())
            .ts(message.timestamp())
            .text(newText)
        );

        if (!updated.isOk()) {
            throw new IllegalStateException(
                "Slack update failed: " + updated.getError()
            );
        }
    }

    public record MessageReference(String channelId, String timestamp) {}
}
```

This snippet assumes `MethodsClient` was initialized with the bot token that created the message and that the token still belongs to an installation with access to the conversation. If a message was created by a user token or another bot identity, use the author's credentials if the application is permitted and still holds them. Never use a token from a different workspace simply because `channel_id` looks valid.

### Deleting messages shares authorship limits

`chat.delete` follows the same rule: identify the message by `channel` and `ts`, then call it using an identity permitted to delete that message. Do not use deletion as a way to alter content posted by others. If you lack permission to delete, post a reply or update a message owned by the app itself to clarify status.

Workspace administrative policies or specialized admin APIs may provide broader moderation privileges in certain contexts. Those are separate permission flows and should not be inferred from a bot token and `chat:write`; standard notification applications should be designed around message authorship permissions.

## 5. Distinguishing author, recipient, and interacting user

A message can involve several identities, each carrying a distinct meaning:

| Identity | Meaning | Typical fields/contexts |
|---|---|---|
| Author | Bot or user who created the message | `user`, `bot_id`, app/installation, and token used when sending |
| Ephemeral recipient | Single user targeted within the conversation | `user` parameter of `chat.postEphemeral` |
| Interacting user | User clicking a button, selecting a menu option, or submitting a modal | `user` inside the interaction payload |
| Business owner | Person assigned to handle an incident in the internal system | Application data; do not infer solely from Slack authorship |

Example: the bot posts an alert in `#incident-response`; Alice clicks the "Acknowledge" button; the backend records Alice as the assignee and sends a private ephemeral confirmation to Alice. The original message's author is still the bot, the interacting user is Alice, and the ephemeral recipient is Alice. If the bot later wants to update the original message to "In progress by Alice", it uses the bot token that created the original message. If it wants to send a private confirmation, it calls `chat.postEphemeral` with Alice's user ID.

Do not conflate these identity roles in internal data. The `user_id` of whoever clicked a button does not make them the author of the parent message. Likewise, the bot sending an ephemeral message to Alice does not mean the bot updated the parent message in the channel.

## 6. Controlled exception: `response_url` from interactions

An interactive payload can include a `response_url`. This is a callback URL tied to that specific interaction, enabling the application to send a reply or—in Slack-supported cases—replace or delete the original message using fields such as `replace_original` or `delete_original`.

This is a mechanism specific to interaction responses, not a general right to modify arbitrary messages. It exists only when Slack provides a response URL in an interaction payload, and it is constrained by Slack's expiration time and usage-count limits. Applications cannot fabricate this URL or apply it to arbitrary messages.

When using a response URL:

- Use it only for responses belonging to the interaction that generated that URL.
- Check the payload type and whether replacing/deleting the original message is supported per the relevant documentation.
- Do not log it, return it to frontends, or persist it as a long-lived credential.
- Acknowledge within the required deadline; long-running work should execute asynchronously and use the response URL while it remains valid.
- If the response URL expires or hits its usage limit, post a new message via the Web API under standard permissions.

A response URL can be an appropriate way to update an interactive response or an ephemeral response where Slack permits. It does not enable `chat.update` to modify ephemeral messages, nor does it allow an app to edit messages sent by arbitrary identities.

## 7. Storing message references and credential identity

For standard messages that need updates, do not store `ts` alone. An internal reference should hold enough context to choose the right token and conversation:

| Field | Meaning |
|---|---|
| `installationId` | Slack installation that sent the message |
| `teamId` | Workspace containing the conversation |
| `channelId` | Conversation ID |
| `messageTs` | Message timestamp returned by Slack |
| `authorType` | `BOT` or `USER` according to the sending identity |
| `authorId` | Author's bot/user ID if available |
| `credentialRef` | Reference to the secret/token for the exact installation and identity |
| `deliveryType` | `PERSISTENT` or `EPHEMERAL` |

Only create an updatable `MessageReference` record for persistent standard messages owned by the application. For ephemeral messages, you can record an internal delivery attempt with destination, user ID, API outcome, and correlation ID; do not mark it as a persistent message eligible for update/delete. If an ephemeral response returns `message_ts`, store that field only for explicit reconciliation purposes and always keep a message-type flag so `chat.update` is never called on it by mistake.

In multi-workspace systems, credential references must be bound to the installation. The same app can be installed across multiple workspaces; never select a token solely from `authorId` or channel ID. The resolver must verify installation, token type, author, and credential status before invoking the method.

## 8. Choosing the response mechanism by goal

| Goal | Suitable approach | Reason |
|---|---|---|
| Privately tell the button clicker that an action was received | Ephemeral message or interaction response | Only the acting user needs to see the feedback |
| Send a P1 alert to the whole on-call team | `chat.postMessage` | Requires persistent content that multiple people can follow |
| Update status on a bot-posted alert | `chat.update` using the same bot identity | The author has permission to update its own message |
| Reply inside an alert's thread | `chat.postMessage` with `thread_ts` | Keeps discussion inside the existing conversation and thread |
| Edit a message sent by another user | Do not call `chat.update` with a bot token | The app is not the author; post a new reply or use an authorized admin flow if truly required |
| Delete a sent ephemeral message | Do not call `chat.delete` | Ephemeral messages lack a standard update/delete lifecycle |
| Update the original response of an interaction | Use `response_url` if supported by the payload and still valid | This is a scoped response privilege tied to the interaction |

Simple selection rule: if information must persist and be trackable, create a standard message; if you only need private feedback for one user during an interaction, use an ephemeral message or interaction response. When editing a message, determine authorship before selecting a token.

## 9. Common errors and handling

| Error / symptom | Possible cause | Handling |
|---|---|---|
| `cant_update_message` | Current token is not the identity that created the message or message cannot be updated | Check author, token identity, and installation; post a new reply if not owned |
| `cant_delete_message` | Current identity lacks permission to delete the message | Do not retry with the same token; verify authorship and governance policy |
| `message_not_found` | Wrong `channel`/`ts`, message no longer exists, or token cannot access the conversation | Inspect message reference and workspace; do not guess timestamps |
| `user_not_in_channel` | Target user is not in the conversation or fails method conditions | Verify user mapping and membership before sending ephemeral |
| `missing_scope` | Installation was not granted the required scope | Check method requirements, request minimal scopes, and re-authorize via OAuth |
| Ephemeral not visible to user | Slack does not guarantee delivery, invalid user, or wrong conversation context | Never use ephemeral for mandatory alerts; verify user, conversation, and response |
| Ephemeral disappears after reload | Expected behavior of transient messages | Use standard messages if persistence is required |
| Wrong message updated | Missing installation or mismatched channel/ts | Use a message reference with full workspace, channel, `ts`, and author identity |
| HTTP 429 | Exceeded method rate limit | Respect `Retry-After`, apply backoff with jitter, and cap retries |

Do not retry permission or authorship errors as if they were network errors. Retrying a `chat.update` request with the wrong token identity will never grant that token extra permissions. Similarly, resending ephemeral messages does not guarantee delivery and may produce multiple transient notices.

## 10. Testing the message lifecycle

Tests must cover message type, authorship, and target recipients:

1. **Ephemeral audience:** send to user A in a valid conversation; confirm user B cannot see the content.
2. **Ephemeral non-persistence:** verify the message does not appear as a standard message in history and may disappear on reload.
3. **No ephemeral updates:** attempt `chat.update` with a returned timestamp if provided; confirm the application does not treat ephemeral messages as updatable.
4. **Bot-created messages:** post with a bot token, save channel/`ts`, and update using the same bot identity.
5. **Wrong author:** post with a user token or another bot identity and attempt update/delete with a non-author token; confirm errors are classified and not retried infinitely.
6. **Threads:** create a root message via `chat.postMessage`, then reply in the same conversation with a valid `thread_ts`.
7. **Interaction responses:** verify `response_url` is used only within the payload that provided it, for its intended purpose, and before expiration.
8. **Multi-workspace isolation:** a message reference from installation A must never be dispatched using installation B's token.
9. **Token revocation:** a revoked author token must raise an authentication error and trigger re-authorization rather than switching tokens to impersonate.
10. **Retries and duplicates:** test HTTP 429 honoring `Retry-After`; ensure retries do not trigger duplicate business actions or unintended messages.

In unit tests, mock `MethodsClient` to assert `chat.postEphemeral` receives the right `channel` and `user`, while `chat.update` uses the right `channel`, `ts`, and client bound to the author's credentials. In integration tests, use a test workspace and two distinct identities to verify real permission boundaries. Never use production channels to test deleting or editing messages.

## 11. Checklist before updating or deleting a message

- Is the message persistent or ephemeral?
- If ephemeral, are you mistakenly trying to use `chat.update` or `chat.delete`?
- Which installation/workspace was the message sent in?
- Is the author a bot or a user, and which author ID created the message?
- Does the current token represent that exact author?
- Do `channel_id` and `ts` belong to the same message reference?
- Does the token have the required scopes and conversation permissions?
- If using an interaction response, did Slack supply a valid, unexpired `response_url`?
- If update permission is lacking, can a new reply or new message clarify status instead?
- Do logs avoid tokens, response URLs, and sensitive data?

Ephemeral messages are private, transient feedback; standard messages have a lifecycle bound to a conversation and an author. `chat.update` and `chat.delete` require the exact identity that created the message, while `response_url` is a limited exception scoped to a specific interaction. By explicitly persisting message type, workspace, channel, timestamp, and author identity, a Java/Spring application can update notifications accurately, keep threads consistent, and avoid permission mismatches between bots and users.

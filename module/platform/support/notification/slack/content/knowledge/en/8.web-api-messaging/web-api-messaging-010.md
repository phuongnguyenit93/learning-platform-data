# Validating Parameters, Token Types, and Permission Scopes per Method

The Slack Web API does not use a single token type and a single permission set for all operations. Every method has its own contract covering required parameters, accepted token types, OAuth scopes, and resource access conditions. A `chat.postMessage` call can fail even with a valid token if the token lacks `chat:write`, the bot has not joined the channel, or `channel_id` belongs to another workspace.

For the `SUPPORT_NOTIFICATION_SLACK` service on Java/Spring, three layers must be checked before calling the API: whether parameters have the right types and context; whether the token matches the right identity and installation; and whether scopes and resource access permissions are sufficient. After calling, check both HTTP status and the `ok` field in the response. This practice ensures accurate routing to channels or threads, protects tokens, and classifies send failures for controlled retries.

## 1. Three Layers to Verify for Every Method

### Parameters and resource context

Parameters must match the exact names, data types, and Slack objects the method expects. For example:

- `chat.postMessage` accepts `channel` as a conversation ID; `thread_ts` is the timestamp of the root message in that exact conversation.
- `users.info` accepts `user` as a user ID.
- `conversations.open` accepts a list of user IDs in `users` to open or retrieve a DM/group DM.
- `conversations.history` accepts `channel` as the conversation ID whose history is read.

Do not substitute a user ID for a conversation ID, do not use channel names as routing keys when IDs are available, and do not take `thread_ts` from a different conversation. In multi-workspace environments, a valid ID may still be inaccessible using another installation's token.

### Token type

Slack provides several credential types, each serving a specific authentication context:

| Credential type | Purpose | Used for standard Web API methods? |
|---|---|---|
| Bot token (`xoxb-...`) | Calls APIs under an installation's bot identity | Yes, for methods and scopes supporting bot tokens |
| User token (`xoxp-...`) | Calls APIs under an authorizing user's identity | Yes, for methods and scopes supporting user tokens |
| App-level token (`xapp-...`) | Used for app-level features such as opening Socket Mode connections | Not used in place of bot/user tokens for `chat.postMessage` |
| OAuth client secret | Authenticates the application during server-side OAuth flows | Not a bearer token for calling methods |
| Incoming Webhook URL | Posts payloads to the conversation bound to the webhook | Not a Web API token; only used at the webhook endpoint |

For backend notification systems, a bot token is usually the right choice to send under bot identity. Only use user tokens when the use case genuinely requires acting on behalf of a user and the method permits it. An app-level token cannot replace a bot token when calling `chat.postMessage`.

### OAuth scopes and resource access permissions

Scopes define what types of actions the app is permitted to perform. However, holding a scope does not automatically give the bot access to every channel. For example, `chat:write` permits sending messages, yet the bot must still have access to the target conversation. Private channels require the bot to be invited. For public channels, the bot normally needs to join the channel; the `chat:write.public` scope can let the bot post to public channels without joining, but it grants no access to private channels and does not bypass other checks.

Therefore, before calling a method, verify both scopes and resource conditions such as membership, channel state, workspace, and installation.

## 2. Method, Token, and Scope Reference Table

The following table is a design guide for common methods in notification systems. Required scopes can differ by token type, conversation type, app configuration, and API version; always verify against the specific method's documentation before release.

| Method | Primary identifier parameters | Commonly used token | Typically required scopes |
|---|---|---|---|
| `chat.postMessage` | `channel`; optional `thread_ts`, `text`, or `blocks` | Bot token; user token if acting as user | `chat:write`; bot may also need `chat:write.public` to post in public channels without joining |
| `chat.update` | `channel`, `ts`, new content | Bot/user token matching message owner and method rules | `chat:write` |
| `chat.delete` | `channel`, `ts` | Token permitted to delete the message | `chat:write` |
| `chat.postEphemeral` | `channel`, `user`, `text`, or `blocks` | Appropriate bot/user token | `chat:write` and conversation access; recipient user must belong to the conversation per method rules |
| `conversations.open` | `users` (one or more user IDs) | Supported bot or user token | `im:write` for DM; `mpim:write` when opening group DMs |
| `conversations.history` | `channel`, optional `limit`, `cursor`, `oldest`, `latest` | Bot/user token | `channels:history`, `groups:history`, `im:history`, or `mpim:history` by conversation type |
| `conversations.replies` | `channel`, root message `ts` | Bot/user token | History scope matching conversation type |
| `conversations.list` | Optional `types`, `limit`, `cursor` | Bot/user token | `channels:read`, `groups:read`, `im:read`, `mpim:read` by conversation types listed |
| `users.info` | `user` | Bot/user token | `users:read`; requires `users:read.email` when accessing email |
| `reactions.add` | `channel`, `timestamp`, `name` | Appropriate bot/user token | `reactions:write` |
| `files.uploadV2` | File or upload content; optional target channels | Appropriate bot/user token | `files:write` |
| `apps.connections.open` | No channel; opens WebSocket connection | App-level token | `connections:write` |

For Incoming Webhooks, apps typically require the `incoming-webhook` scope during installation to issue a webhook URL. Once issued, the backend POSTs payloads directly to that URL; do not call `chat.postMessage` with a webhook URL and do not use `chat:write` as a substitute for a webhook URL.

Some methods support multiple token types while restricting behavior by resource ownership. For instance, `chat.update` does not allow a bot to arbitrarily edit messages sent by other users. Hence, checking token type and scopes alone is insufficient; read the method's conditions and limitations as well.

## 3. Reading Parameters Against Method Contracts

### `chat.postMessage`

Commonly relevant parameters:

| Parameter | Role | Notes |
|---|---|---|
| `channel` | Target conversation receiving the message | Use a Slack-issued ID belonging to the calling installation |
| `text` | Text content or fallback text | Supply appropriate text even when using blocks for notification/accessibility support |
| `blocks` | Block Kit content | Block structure must be valid and obey Slack limits |
| `thread_ts` | Parent message of thread | Must belong to the same conversation as `channel` |
| `reply_broadcast` | Controls showing the reply in the channel stream per thread behavior | Set only when aligned with desired experience |

When sending a new message, include appropriate content in `text` or `blocks`. When sending a reply, use the conversation ID and `thread_ts` persisted from the root message. Never guess timestamps from the system clock.

### `conversations.open`

This method opens or retrieves a DM/group DM for a set of users. `users` contains user IDs, not conversation IDs. On success, extract `channel.id` from the response to call conversation-scoped methods such as `chat.postMessage`. Opening a DM does not mean the recipient has read any message; it simply provides the conversation context.

### `conversations.history` and `conversations.replies`

These two methods read messages in a conversation. They require history scopes matching the conversation type, and the token must have access permissions. `conversations.replies` also requires the root message's timestamp. When paginating, use `response_metadata.next_cursor` to fetch subsequent pages; never assume a single response returns the entire history or thread.

### `users.info`

`users.info` takes a user ID. If only display name or basic status is needed, request the appropriate user-read scope. If business logic requires email, check the additional `users:read.email` scope and the organization's personal data policies. Do not request email scopes merely to display member names.

## 4. Selecting Tokens by Installation and Workspace

In a single-workspace app, creating one client from a bot token may suffice. However, in multi-workspace or Enterprise Grid applications, each installation can have distinct tokens, scopes, and statuses. Never instantiate one global `MethodsClient` from the first token and reuse it across all workspaces.

An internal installation record may store:

| Field | Meaning |
|---|---|
| `installationId` | Slack installation record key |
| `enterpriseId` | Enterprise organization, if any |
| `teamId` | Workspace bound to the installation, if any |
| `botUserId` | Bot identity within the installation |
| `botTokenSecretRef` | Reference to the bot token in the secret manager |
| `userTokenSecretRef` | Reference to a user token if the app genuinely requires one |
| `botScopes` / `userScopes` | Granted scopes per token type |
| `status` | Installation status, e.g., active or revoked |

Method invocation flow should follow these steps:

1. Resolve the workspace or installation from the event/tenant and destination.
2. Look up the corresponding active installation.
3. Select the bot token or user token matching the identity the method requires.
4. Verify the method is supported with that token type and granted scopes.
5. Fetch the token from the secret manager via reference; create or retrieve a client bound to that token.
6. Invoke the method with resource IDs belonging to the same workspace.
7. Inspect the response and record the result without logging the token.

If the installation cannot be resolved, the token is missing, or the token has been revoked, halt sending and record a configuration/authentication error. Never fall back to a default workspace's token, as that could leak notifications across tenants.

## 5. Java Example: Validating and Calling `chat.postMessage`

The example below assumes the installation layer selected the proper bot token and verified granted scopes. Scope checking is represented by an application guard; this is internal logic, not a Slack method.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Set;

public class SlackMessageService {
    private final MethodsClient methods;
    private final Set<String> grantedScopes;

    public SlackMessageService(MethodsClient methods, Set<String> grantedScopes) {
        this.methods = methods;
        this.grantedScopes = Set.copyOf(grantedScopes);
    }

    public String post(String channelId, String text, String threadTs) throws Exception {
        requireScope("chat:write");

        ChatPostMessageResponse response = methods.chatPostMessage(request -> {
            var builder = request.channel(channelId).text(text);
            if (threadTs != null && !threadTs.isBlank()) {
                builder.threadTs(threadTs);
            }
            return builder;
        });

        if (!response.isOk()) {
            String error = response.getError();
            if ("missing_scope".equals(error)) {
                throw new IllegalStateException("Slack installation lacks a required scope");
            }
            if ("not_in_channel".equals(error)) {
                throw new IllegalStateException("Bot is not a member of the target conversation");
            }
            throw new IllegalStateException("Slack chat.postMessage failed: " + error);
        }

        return response.getTs();
    }

    private void requireScope(String scope) {
        if (!grantedScopes.contains(scope)) {
            throw new IllegalStateException("Installation is missing scope: " + scope);
        }
    }
}
```

This example only illustrates checking scopes recorded on the installation and handling responses. `grantedScopes` must be persisted from trusted OAuth/installation results, never taken from user requests. If the app uses `chat:write.public`, the guard must check that additional scope when the destination is a public channel the bot has not joined. For private channels, still confirm the bot has access.

In production code, separate internal configuration errors from errors returned by Slack. Never expose raw exceptions containing request URLs, tokens, or sensitive payloads to public APIs. Log `team_id`, destination key, method, Slack error code, and correlation ID within permitted bounds.

## 6. Verifying Tokens and Scopes in Operations

### Confirming which installation a token belongs to

The `auth.test` method is useful for verifying that a current token is still recognized by Slack and returns its corresponding context such as user/team. This is an identity and context check; it does not prove the token holds all scopes for every method or access to a specific private channel.

To check scopes, use metadata stored from the OAuth/installation flow and compare against method requirements. During development, `missing_scope` error responses can indicate the needed and currently provided scopes, though you should not wait until production to discover them. Also verify membership, channel status, and bot permissions.

### When adding new scopes

If a new method requires a scope not yet granted, update the Slack app configuration and re-run the installation/authorization flow per Slack guidelines so the token receives the new permission. Editing the scope list in source code or the database alone without corresponding user/admin authorization will not grant actual permissions to the token.

When token rotation is enabled, store access tokens, refresh tokens, and expiration timestamps per installation. On refresh, update the new token consistently so instances do not continue using superseded tokens. Do not confuse refresh tokens with OAuth client secrets or signing secrets.

## 7. Classifying Errors by Cause

The Slack Web API can return HTTP 200 with JSON containing `ok: false`. Hence, checking HTTP status alone is insufficient. With the Slack SDK, inspect `response.isOk()` and read `response.getError()` on failure.

| Error / symptom | Cause category | Handling guidance |
|---|---|---|
| `missing_scope` | Token lacks OAuth scope | Check method, add minimum scope, request approval/reinstall, and update installation |
| `not_authed`, `invalid_auth`, `token_revoked` | Missing, invalid, or revoked token | Check secret reference, installation, and OAuth/refresh flow |
| `not_in_channel` | Bot has not joined conversation | Invite bot to channel or pick valid destination; do not retry continuously |
| `channel_not_found` | Wrong, nonexistent, or inaccessible conversation ID | Verify workspace, installation, ID, and access rights |
| `is_archived` | Channel is archived | Select an active destination or update configuration |
| `invalid_arguments`, `missing_argument` | Missing or malformed parameters | Check request builder, IDs, and payload |
| `cant_update_message`, `message_not_found` | No permission to edit message or message no longer exists | Check message owner, channel, and timestamp |
| HTTP 429 / `ratelimited` | Rate limit exceeded | Honor `Retry-After`, apply backoff with jitter, and bound retries |
| HTTP 5xx or timeout | Transient error or unknown outcome | Bounded retry; for creates with duplicate risk, reconcile before resending |

Do not treat all errors as retryable. Missing scopes, bad parameters, missing channels, or missing bot access generally require fixing configuration or data. Retrying those errors only wastes requests and pollutes logs.

## 8. Method-Level Rate Limits and Retries

Rate limits apply per method and usage context rather than purely as a single global quota for the entire Slack app. A worker sending batches of `chat.postMessage` can encounter different rate limits than a history-reading flow. When receiving HTTP 429, read `Retry-After` and defer the next call for at least the duration Slack specifies.

Queue designs should partition by installation and method/destination under high throughput. Enforce concurrency limits, add jitter so multiple workers do not retry simultaneously, and provide a dead-letter or terminal failure state for undeliverable requests. For creating new messages, timeouts can happen after Slack received the message; do not blindly retry if duplicates carry business impact. Use internal event IDs for application-side idempotency and maintain proper reconciliation.

## 9. Checklist Before Calling a Method

Before implementing a new method, answer these questions:

1. Which resource type does the method operate on, and which identifier parameters are required?
2. Is the passed ID a user ID, conversation ID, message timestamp, or installation ID?
3. Does the method support bot tokens, user tokens, or require an app-level token?
4. Which OAuth scopes are required for the exact token type and conversation type?
5. Which installation/workspace is the token selected from, and does the destination belong to the same context?
6. Is the bot a member of the conversation or authorized to access the resource?
7. Are additional scopes like `chat:write.public` or `users:read.email` needed for the specific use case?
8. Does the response include `ok` and required data like `ts`; does the code check business-level errors?
9. Which errors are retryable, how is `Retry-After` handled, and how are duplicates prevented?
10. Do logs contain sufficient correlation IDs and error codes for operations without exposing tokens or sensitive payloads?

For a Slack notification system, start from the specific method and determine its parameters, token type, scopes, and resource permissions. Store tokens by installation, verify `ok` in responses, classify errors, and retry within method bounds. This discipline keeps Java/Spring sending to the right recipients, right workspace, and right thread without granting broader permissions than actually needed.

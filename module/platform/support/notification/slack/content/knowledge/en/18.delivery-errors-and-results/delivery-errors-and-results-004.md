# Web API `channel_not_found`, `not_in_channel`, and `is_archived`

## Three destination-related errors with different root causes

When a Java/Spring application calls the Slack Web API to post alerts, Slack must resolve the target conversation and verify that the token has permission to perform the operation in that conversation. The three errors `channel_not_found`, `not_in_channel`, and `is_archived` can all prevent `chat.postMessage` from creating a message, yet they indicate different issues.

- `channel_not_found`: Slack cannot find or does not allow the token to access the specified conversation. The cause may lie in the ID, workspace, resource state, or channel visibility.
- `not_in_channel`: the conversation is recognized, but the bot is not yet a member when the operation requires bot participation.
- `is_archived`: the channel has been archived and cannot receive new messages via the invoked operation.

Proper classification helps operations teams fix the right configuration or permission. Retrying the same request will not make a channel appear, invite the bot into the channel, or unarchive an archived channel.

```mermaid
flowchart TD
    A[chat.postMessage] --> B{Slack returns ok?}
    B -->|true| C[Store channel and ts]
    B -->|false| D{error}
    D -->|channel_not_found| E[Check channel ID, workspace, and accessibility]
    D -->|not_in_channel| F[Check bot membership and join permissions]
    D -->|is_archived| G[Confirm channel is archived and choose handling path]
    E --> H[Fix destination or permissions then retry safely]
    F --> H
    G --> H
```

## Understand Slack Web API responses before diagnosing

For many Slack API method-level errors, Slack may return HTTP `200 OK` while the JSON contains `"ok": false` and an `error` field. Therefore, checking the HTTP status alone is not enough to determine whether a message was posted.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

In the Slack SDK for Java, check `response.isOk()` first, and then read `response.getError()` on failure:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    handleSlackError(response.getError(), workspaceId, channelId);
    return;
}

deliveryRepository.markSent(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

Mark `SENT` only when `ok` is `true` and the required result fields have been saved. Never store assumed `channel` or `ts` values when Slack returns `ok: false`.

HTTP `429`, HTTP `5xx` errors, connection failures, and timeouts must be handled at the corresponding transport/API layer. They are not equivalent to the three destination errors covered here. In particular, HTTP `429` requires honoring `Retry-After`; `channel_not_found`, `not_in_channel`, and `is_archived` normally require configuration or permission changes before resending.

## `channel_not_found`: Slack cannot find or the token cannot access the destination

`channel_not_found` indicates Slack cannot resolve the supplied conversation within the request's context. Do not simply interpret this error code as "the channel was deleted." Several causes must be checked.

### Common causes

1. **Wrong or truncated channel ID:** the application passed the wrong ID, used an ID from another environment, or stored an incomplete value.
2. **Token belongs to a different workspace:** the channel ID was taken from workspace A while the token belongs to workspace B's installation.
3. **Channel no longer exists or is unavailable:** the channel was deleted or its state changed.
4. **Private channel invisible to the token:** Slack may avoid revealing the existence of a private channel to a token without access rights. Depending on the API method and context, visibility issues may manifest as `channel_not_found` instead of an explicit membership error.
5. **Destination configured by name rather than stable ID:** channel names can change, collide across workspaces, or fail to resolve as the application expects.

Therefore, verify the channel ID, workspace, and access permissions together. Do not simply look at a name like `#support-oncall` in logs and conclude the channel still exists.

### Diagnostic procedure

**Step 1: Check the channel ID source.** Compare `channel_id` in the delivery record against the configuration approved by a Slack admin. Never construct IDs from channel names or slice strings by pattern.

**Step 2: Check the token's workspace.** Verify the Slack app installation and that credentials were chosen for the right workspace. In multi-workspace systems, credential lookup should be based on the delivery's workspace, never a single default bot token across all tenants.

**Step 3: Verify the channel using an authorized identity.** If the app already has appropriate read scopes, you can use a conversation info API like `conversations.info` to inspect the destination. If the current token cannot see private channels, the API failing to find the channel does not prove the channel was deleted. Ask a Slack admin or authorized member to confirm existence and status.

**Step 4: Check destination configuration after workspace changes.** If the app was reinstalled, environments were switched, or a new workspace was added, verify the stored channel ID belongs to the right workspace. Do not use staging channel IDs in production.

### Safe destination configuration example

Keep internal routing keys separate from Slack IDs:

```yaml
notifications:
  slack:
    destinations:
      support-oncall:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_SUPPORT_ONCALL_CHANNEL_ID}
```

`support-oncall` is an application-managed logical name; `channel-id` is the configured Slack ID. Before sending, verify the installation is active and the destination's workspace ID matches the token's workspace ID. Never pass a `channel-id` supplied by an end-user request directly to a Slack call without validating it through a registry and routing policy.

### Remediation steps

- If the ID is wrong, fix the registry or deployment config, then retry pending deliveries.
- If the token belongs to another workspace, fix installation/credential selection.
- If the channel was deleted or replaced, ask the owner/admin for the new destination and approve the audience.
- If a private channel is not visible to the bot, verify membership and policies before deciding to invite the bot.
- If you cannot yet determine whether the channel exists, hold the delivery in an intervention-needed state; never fall back automatically to `#general` or a public channel.

## `not_in_channel`: bot has not joined the conversation

`not_in_channel` usually means a bot token invoked an operation requiring the bot to be a member of the channel, yet the bot has not joined that channel. Unlike `channel_not_found`, Slack recognized the conversation in the request context, but the membership requirement is not met.

### Why the bot needs to join the channel

For `chat.postMessage`, the bot typically needs to be a member of the target channel to post messages. Having the app installed in the workspace or holding `chat:write` does not automatically add the bot to every channel.

Three concepts must be kept distinct:

- `chat:write` allows a bot token to invoke message-posting operations within permissions granted by Slack.
- Membership indicates whether the bot participates in the conversation.
- Workspace policies govern who may install apps, invite bots, and allow integrations to operate where.

A bot with `chat:write` that has not been invited to a private channel can still be denied. Adding scopes does not turn a bot into a member.

### Public channels and `chat:write.public`

Slack provides the `chat:write.public` scope for bot tokens to post into public channels the bot has not joined, where Slack supports it. This is an additional permission that must be approved and granted through the appropriate OAuth installation workflow.

This scope has limitations:

- Applies only to public channels.
- Does not allow the bot to access or post into private channels it has not joined.
- Does not grant history read permissions or make the bot a channel member.
- Does not override workspace administrative policies.

If business logic requires the bot to join public channels, you can use an invitation workflow or public-channel join API with appropriate scopes per current Slack documentation. If the channel is private, an authorized member must invite the bot. Do not treat `chat:write.public` as a fix for `not_in_channel` on private channels.

### Procedure for handling `not_in_channel`

1. Verify the exact `channel_id` and target workspace.
2. Verify the token is the bot token of the right app installation.
3. Determine whether the channel is public or private via configuration or information from an authorized admin.
4. For private channels, ask an authorized member to invite the bot per workspace procedures.
5. For public channels, decide between normal membership or `chat:write.public` based on actual requirements and admin approval.
6. After permissions change, test sending a safe message in a staging channel or per approved procedure.
7. Only re-queue failed deliveries after membership/scope has been verified.

Do not automatically call a channel-join API for every failure. Self-joining can expand the bot's presence beyond approved boundaries. Let routing configuration and organizational policy determine whether the bot is permitted to join that channel.

## `is_archived`: channel has been archived

`is_archived` indicates the target channel has been archived. An archived channel is not a valid destination for posting new notifications via the invoked operation.

Channels may be archived when a team finishes a project, closes an incident, or changes operational structure. If the application still holds the old channel ID in its registry, new deliveries may continue targeting an inactive destination.

### Distinguishing archive status from membership errors

`is_archived` indicates channel state; `not_in_channel` indicates bot participation status. Inviting a bot into an archived channel does not resolve its archived state. Likewise, unarchiving a channel does not automatically guarantee the bot has joined or the token has the required scope.

A channel may simultaneously have multiple configuration or permission issues. Address each response individually and verify the actual state, rather than assuming only one attribute needs fixing.

### Remediation steps

- Confirm the channel is archived with the owner/admin or via a conversation info API if the token has access scopes.
- Determine whether archiving was intentional or accidental.
- If the channel must continue receiving alerts, ask the owner/admin to unarchive it per Slack and organizational policies.
- If the channel has reached end-of-life, update the destination registry to an approved replacement channel.
- If the notification only has historical value, mark the delivery as no longer needed rather than redirecting it to another destination.

Never automatically unarchive channels or route to a similarly named channel. Switching destinations can expose information to an unintended audience. In particular, never fall back to `#general` when an on-call destination is archived.

## Quick comparison of the three errors

| Error | What Slack is reporting | What to check first | Typical remediation |
|---|---|---|---|
| `channel_not_found` | Conversation not found or inaccessible to the token | Channel ID, token's workspace, status, and visibility | Fix ID/installation or verify channel visibility |
| `not_in_channel` | Bot is not a member while operation requires membership | Bot identity, channel type, membership | Invite bot to channel; for public channels, evaluate `chat:write.public` |
| `is_archived` | Channel is archived | Archive status and channel owner | Unarchive upon approval or switch to an approved new destination |

Error codes are diagnostic signals, not complete proof of the entire workspace state. For private channels, Slack may restrict information visible to unauthorized tokens. If results remain ambiguous, ask an admin to verify instead of arbitrarily trying different tokens or scopes.

## Designing an error classifier in Java/Spring

Map Slack errors to internal categories so retry schedulers and operational dashboards know what to do.

Example enum:

```java
public enum SlackDeliveryFailure {
    DESTINATION_UNKNOWN,
    BOT_NOT_IN_CHANNEL,
    CHANNEL_ARCHIVED,
    AUTH_OR_SCOPE,
    RATE_LIMITED,
    TRANSIENT_API_FAILURE,
    INVALID_PAYLOAD,
    UNKNOWN
}
```

Response classification function:

```java
public SlackDeliveryFailure classifySlackError(String error) {
    if (error == null) {
        return SlackDeliveryFailure.UNKNOWN;
    }

    return switch (error) {
        case "channel_not_found" -> SlackDeliveryFailure.DESTINATION_UNKNOWN;
        case "not_in_channel" -> SlackDeliveryFailure.BOT_NOT_IN_CHANNEL;
        case "is_archived" -> SlackDeliveryFailure.CHANNEL_ARCHIVED;
        case "missing_scope", "invalid_auth", "token_revoked" ->
            SlackDeliveryFailure.AUTH_OR_SCOPE;
        case "invalid_blocks", "msg_too_long", "no_text" ->
            SlackDeliveryFailure.INVALID_PAYLOAD;
        default -> SlackDeliveryFailure.UNKNOWN;
    };
}
```

HTTP `429` is normally classified from HTTP status and headers at the SDK/transport layer rather than relying on this JSON `error` switch. Similarly, `5xx`, `IOException`, and timeouts need separate handling branches. The error codes in this example are not exhaustive; add codes per the Slack methods in use.

### Do not retry destination errors as transient errors

A simple policy:

| Internal category | Suggested delivery state | Auto-retry? |
|---|---|---|
| `DESTINATION_UNKNOWN` | `FAILED_CONFIGURATION` or `NEEDS_ADMIN` | No, wait for destination/installation fix |
| `BOT_NOT_IN_CHANNEL` | `BLOCKED_PERMISSION` | No, wait for approved membership or scope |
| `CHANNEL_ARCHIVED` | `BLOCKED_DESTINATION` | No, wait for unarchive confirmation or replacement destination |
| `AUTH_OR_SCOPE` | `BLOCKED_CREDENTIAL` | No, wait for credential/authorization fix |
| `RATE_LIMITED` | `RETRY_WAIT` | Yes, after `Retry-After` |
| `TRANSIENT_API_FAILURE` | `RETRY_WAIT` or `UNKNOWN` | Bounded, with reconciliation when outcome is unclear |
| `INVALID_PAYLOAD` | `FAILED_PERMANENT` | Do not resend unchanged payload |

Once an admin fixes permissions or destinations, blocked deliveries can be moved back to `PENDING` via an audited operation. Never let a scheduler continuously retry `BLOCKED_PERMISSION` records; that only creates repetitive logs and requests.

## Logs and diagnostic information to collect

Logs should help operations identify the right workspace, destination, and error type without exposing credentials or sensitive content.

Record:

- Source system event ID/correlation ID.
- Slack API method, workspace ID, and permitted channel ID.
- Token type at `BOT` or `USER` level—never log the token value.
- Raw `error` code returned by Slack.
- Delivery status, attempt count, and error timestamp.
- Owner or team responsible for fixing configuration if known.

Never log bot tokens, user tokens, Signing Secrets, Incoming Webhook URLs, `Authorization` headers, or full payloads containing customer data. For private channels, restrict displaying channel names on dashboards if viewers are not authorized to know those channels exist.

Illustrative operational record:

```text
event_id: evt-7f2a91
workspace_id: T01234567
channel_id: C0123456789
method: chat.postMessage
token_type: BOT
error: not_in_channel
delivery_status: BLOCKED_PERMISSION
attempt_count: 1
```

This information is sufficient for operations to begin investigating without exposing credentials or message contents.

## Testing the three errors with a staging workspace

Create a dedicated test Slack app and test channels to verify each condition. Do not test by posting to production channels or arbitrarily archiving/unarchiving operational channels.

| Scenario | Expected outcome |
|---|---|
| Pass a non-existent channel ID | Appropriate destination error; delivery is not marked `SENT` |
| Token belongs to workspace A while channel ID belongs to workspace B | Do not mis-send; detect workspace/installation mismatch |
| Bot lacks visibility into a private channel | Do not conclude channel was deleted; request admin verification |
| Bot sees channel but has not joined | Recognize `not_in_channel`; no continuous retries |
| Bot joined channel and holds required scope | `chat.postMessage` can succeed if workspace permits |
| Bot has not joined public channel, no `chat:write.public` | Check membership or scope; operation may be rejected |
| Bot has not joined public channel, granted `chat:write.public` | Can post if scope is granted and workspace policy allows |
| Bot has not joined private channel but has `chat:write.public` | Do not treat this scope as private channel access |
| Channel is archived | Recognize `is_archived`; do not retry same destination |
| Channel unarchived after approval | Re-check membership and send one test delivery |
| Channel replaced by new destination | Send to new destination only after registry and audience approval |
| HTTP 429 during testing | Honor `Retry-After`; do not confuse with channel error |

In unit tests, mock `ChatPostMessageResponse` to verify mapping `getError()` to error categories. In integration tests, verify workspace, channel, and membership using a staging app. Tests should not depend on live channels whose state an admin might unexpectedly change.

## Operational runbook when alerts fail to send

When the dashboard reports blocked deliveries, the runbook should guide operators to the right action:

1. Open the delivery record by event ID and identify the workspace and destination key.
2. Check the error code returned by Slack, rather than relying solely on HTTP status.
3. If `channel_not_found`, check channel ID, workspace/installation, and visibility with an admin.
4. If `not_in_channel`, confirm channel type and invite the bot or request the appropriate scope per policy.
5. If `is_archived`, confirm whether archiving was intentional; request unarchiving or update to an approved destination.
6. After making changes, send a safe test message and confirm `ok=true`.
7. Only replay pending deliveries after the root cause is resolved; preserve the event ID to avoid creating duplicates.
8. Audit who changed the destination or permissions and when the replay occurred.

If urgent notifications are blocked, the system may need a pre-approved fallback channel, such as a pager or another on-call system. Never pick an arbitrary Slack channel as a fallback. Fallbacks must also have their own defined audience, permissions, and testing procedures.

## Pre-release checklist

- [ ] Destination registry stores channel ID alongside workspace ID.
- [ ] Credentials are selected per matching Slack app installation/workspace.
- [ ] Channel names are not used as primary routing keys.
- [ ] `response.isOk()` is checked and `getError()` is classified.
- [ ] `channel_not_found` triggers checks on ID, workspace, status, and visibility.
- [ ] `not_in_channel` triggers membership checks; `chat:write.public` is considered only for public channels.
- [ ] Private channels invite the bot per policy rather than using public scopes to bypass membership.
- [ ] `is_archived` triggers archive verification and approved destination decisions.
- [ ] No automatic fallback to public channels or `#general`.
- [ ] Configuration/permission errors are not retried continuously.
- [ ] HTTP 429 and transport errors have dedicated policies.
- [ ] Logs include event ID, workspace/channel ID, and error code without tokens/secrets.
- [ ] Unit and integration tests cover all three errors in a staging workspace.

## Conclusion

`channel_not_found`, `not_in_channel`, and `is_archived` all block notification posting yet require different fixes. `channel_not_found` requires checking the channel ID, workspace, and whether the token can see the target; `not_in_channel` requires verifying bot membership and considering `chat:write.public` only for public channels; `is_archived` requires confirming archive status and deciding whether to unarchive or switch destinations upon approval. In Java/Spring, check `response.isOk()`, classify `getError()`, persist blocked states, and replay only after the root cause is fixed. Never retry blindly or divert alerts to another channel, as doing so can both create noise and leak data.

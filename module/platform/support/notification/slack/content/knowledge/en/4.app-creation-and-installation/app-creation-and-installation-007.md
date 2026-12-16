# Adding the App to the Target Channel and Checking Membership

Installing a Slack app into a workspace only creates and provisions the bot identity within that workspace. For a bot to send alerts to a specific channel using a bot token, the app typically also needs to be added to the target channel and have the appropriate scopes. These two steps have different scopes: installing the app grants permissions to the application in the workspace, whereas adding the app to a channel determines where the bot participates and interacts.

In a Java/Spring Slack notification system, you must verify the right workspace, the right channel ID, that the bot is present in the channel, and that the token used by the application belongs to the right workspace. If any of these conditions is missing, `chat.postMessage` can return an error even when the token is valid.

```mermaid
flowchart TD
    A[Slack app installed in workspace] --> B[Identify target workspace and channel]
    B --> C{Public or private channel?}
    C -->|Public| D[Add bot to channel]
    C -->|Private| E[Authorized member invites bot]
    D --> F[Check bot in member list]
    E --> F
    F --> G[Verify channel ID and bot token]
    G --> H[Send test message]
    H --> I{Slack accepted?}
    I -->|Yes| J[Save channel ID and result]
    I -->|No| K[Classify permission or configuration error]
```

## 1. Distinguishing Installing the App in a Workspace from Adding It to a Channel

A Slack app can be installed into a workspace while its bot user has not joined any channels yet. In that state, the token may be properly issued and `auth.test` may confirm the token is valid, yet the bot still cannot post to a private channel it has not been invited to.

| Task | Scope | Outcome |
|---|---|---|
| Install Slack app | Workspace | App is installed, bot token is issued per approved OAuth scopes |
| Add app to channel | A specific channel | Bot appears in the channel and can interact per granted permissions |
| Configure channel ID | Java/Spring application | Router posts to the right conversation in the right workspace |
| Test delivery | End-to-end integration | Confirms token, scopes, channel mapping, and membership work together |

Do not conclude the app is ready solely because the OAuth page shows an installed status. You must also verify the target channel and the bot's permissions in that channel.

## 2. Preparing the Right Workspace and Target Channel

Before inviting the bot, identify the workspace containing the channel that needs to receive notifications. An organization may have multiple workspaces or multiple environments such as development, staging, and production. A bot token is issued for a specific app installation in a specific workspace; a channel ID from another workspace cannot be used interchangeably.

Record the following details in deployment configuration or operational documentation:

- Target workspace and corresponding environment.
- Channel name for human recognition.
- Channel ID used in API calls.
- Channel type: public or private.
- Team responsible for managing the channel and approving adding the app.
- Internal recipient key used by the application for routing, such as `support-on-call`.

The channel ID is the value the application should use when calling the Web API. A name like `#support-alerts` is helpful for operators but can change. You can open channel details in Slack to copy the channel link or inspect channel info; when extracting the ID from a URL, verify that it belongs to the right workspace before putting it into configuration.

Environment-specific configuration example:

```yaml
app:
  slack:
    workspace-key: production
    channels:
      support-on-call: ${SLACK_CHANNEL_SUPPORT_ON_CALL}
      payments-on-call: ${SLACK_CHANNEL_PAYMENTS_ON_CALL}
```

Environment variables must contain the actual channel IDs of the production workspace. Do not take the ID of a test channel and reuse it in production merely because both channels share the same name.

## 3. Verifying the App Is Installed in the Workspace

Someone authorized to manage Slack apps must verify the app is installed in the target workspace. Depending on organizational policy, the app creator, workspace admin, or someone granted app management permissions can perform this step.

General procedure:

1. Open the organization's Slack app management page and select the right app.
2. Verify the app is installed in the right workspace.
3. Open **OAuth & Permissions** and confirm the bot token has been issued.
4. Check Bot Token Scopes for required permissions, typically including `chat:write` for the message-sending flow.
5. If scopes were just added or changed, perform the app reinstallation flow to issue a token with the new permissions.
6. Store the bot token in the deployment environment's secret manager or secret store.

Do not share the bot token in tickets, chats, configuration files committed to Git, or screenshots. When verifying a token, inspect it via the application or an administrative tool that masks secret values.

A basic check via the Slack Web API is `auth.test`. This method confirms the token can authenticate and returns the corresponding workspace/user information. It does not prove the bot has joined the target channel; membership must be checked separately in the following steps.

## 4. Adding the Bot to a Public Channel

After the app is installed in the workspace, open the public channel that needs to receive notifications. You can add the bot via the Slack UI:

1. Open the target channel.
2. Select the channel name to open channel details.
3. Open the integrations section or **Integrations** tab.
4. Select **Add apps**.
5. Search for the Slack app by the bot's display name.
6. Select **Add** and confirm.
7. Open the channel's member list and verify the bot appears.

Depending on the Slack UI version and workspace policy, labels or menu positions may vary. Another approach is running `/invite @BotName` in the channel if the user performing the action has permission to invite members and the workspace allows it.

For public channels, some applications can use the `conversations.join` Web API so the bot joins the channel automatically when granted the `channels:join` scope. This is an automation option when aligned with organizational policy. For initial setup workflows, inviting the bot through the UI is usually easier to control because operators see the target channel and can confirm the result immediately.

After adding the bot, record the verified channel ID in the application configuration. Do not store only the channel name, because the router needs the exact ID to call `chat.postMessage`.

## 5. Adding the Bot to a Private Channel

Private channels are visible only to invited members. Installing a Slack app into a workspace does not automatically add the bot to any private channels. A member authorized to invite apps or a channel manager must add the bot according to workspace procedures.

The steps are similar to public channels:

1. A member with access opens the right private channel.
2. Open channel details and the **Integrations** section.
3. Select **Add apps**, find the app to add, and confirm.
4. Verify the bot appears in the channel's member list or integrations section.
5. Send a non-sensitive test message to confirm the bot can post.

If the app does not appear in the list, check whether the app is installed in the right workspace and whether workspace policy permits that app to join private channels. You cannot use `channels:join` to self-join a private channel the way you can with public channels. The bot must be invited by someone with appropriate permissions.

Do not send private data or real customer information on the first test. Use approved test content and a channel with clear ownership.

## 6. Distinguishing Membership from `chat:write.public` Posting Permission

In some cases, Slack allows a bot with the `chat:write.public` scope to post to public channels it has not joined. That does not mean the bot has become a member of the channel. Message-posting permission and membership status are two distinct concepts.

For alerting systems that require clear recipient management, prefer inviting the bot to approved channels and keeping channel IDs in a configuration allowlist. Consider `chat:write.public` only when there is a specific operational requirement and the broader permission scope has been evaluated. This scope does not replace inviting the bot to private channels.

When testing an integration, identify what needs to be proven:

- If you need to prove the bot is a member, check the member list or the membership field provided by the Slack API.
- If you only need to prove the bot can post to a public channel, check the actual send request and response.
- If you need to post to a private channel, confirm the bot has been invited and has access to the channel.

Do not use a single successful post to a public channel to conclude the bot has joined every channel in the workspace.

## 7. Verifying Membership via the Slack UI

This is the most direct check and usually the easiest to perform during initial setup.

1. Open the target channel.
2. Open the member list or channel details.
3. Look for the bot name or installed app name.
4. Confirm the bot belongs to the right channel and right workspace.
5. If the bot is missing, ask a channel owner or admin to add the app and re-check.

For private channels, the person checking must have permission to view the channel. Not seeing the channel in one account's UI does not prove the channel does not exist; that account might simply not be a member.

After confirming membership, send a test message using the running application's actual configuration. This simultaneously tests the secret, workspace, channel ID, scopes, and sending code. Testing only with another bot token on a personal machine does not verify the production configuration.

## 8. Verifying via the Slack Web API

With a bot token and appropriate conversation-reading scopes, the application can use `conversations.info` to retrieve channel information. The response may include an `is_member` field indicating whether the current token represents a member of the conversation.

Required read scopes depend on the conversation type. Public channels typically require `channels:read`; private channels typically require `groups:read`. Add read scopes only if the application genuinely needs API-based verification. If verification is done manually in Slack, do not grant extra channel-reading permissions to a notification-sending service.

Example with the Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsInfoResponse;

public class SlackMembershipChecker {
    private final MethodsClient methods;

    public SlackMembershipChecker(MethodsClient methods) {
        this.methods = methods;
    }

    public MembershipResult check(String channelId) throws Exception {
        ConversationsInfoResponse response = methods.conversationsInfo(request ->
            request.channel(channelId)
        );

        if (!response.isOk()) {
            return new MembershipResult(false, null, response.getError());
        }

        Boolean isMember = response.getChannel().isMember();
        return new MembershipResult(
            true,
            Boolean.TRUE.equals(isMember),
            null
        );
    }

    public record MembershipResult(
        boolean checkSucceeded,
        Boolean isMember,
        String errorCode
    ) {}
}
```

This is an illustrative example; cross-check response type names and getters against the Slack Java SDK version in use. `checkSucceeded` indicates whether the API returned a check result, while `isMember` is the membership outcome. Do not collapse these two values into a single boolean, because the API may fail due to missing scopes, the wrong workspace, or an inaccessible channel.

For a private channel to which the bot has not been invited, Slack may avoid disclosing channel info and return an error such as `channel_not_found`. This error code is insufficient to conclude the channel does not exist: the channel ID might be wrong, the token might belong to another workspace, or the bot might lack access. Ask an authorized member to verify the channel and invite the bot if needed.

If listing members via `conversations.members` is required, the application must have the appropriate read scope, handle pagination, and compare the bot's user ID against the returned list. Do not fetch the full member list on every notification send; this is a configuration verification task, not a required step on the per-message delivery path.

## 9. Verifying Bot Identity and Channel Mapping

When operating multiple workspaces, confirm that the bot token and channel ID belong to the same workspace. You can use `auth.test` to identify the token's workspace and bot user, then cross-check against the workspace containing the target channel. Do not rely solely on display names because an app can be installed in multiple workspaces with similar names.

An integration configuration record can include:

| Field | Example | Purpose |
|---|---|---|
| `workspace_key` | `production` | Selects the secret set and channel mapping |
| `bot_user_id` | `U0123456789` | Identifies the bot after token verification |
| `recipient_key` | `support-on-call` | Logical key in the application |
| `channel_id` | `C0123456789` | Target conversation in Slack |
| `channel_type` | `private` | Records channel type and permission workflow |
| `membership_verified_at` | verification timestamp | Tracks the latest verification |

Do not store the bot token in this configuration record. Store only a reference to the secret or secret configuration name. If the app is uninstalled and reinstalled, the token may change; the deployment process must update the secret and re-verify the connection before enabling sending.

Channel mapping should have an explicit allowlist. If a `recipientKey` is not configured, the service should return a configuration error and hold the event for later handling. Do not automatically fall back to a default channel, as that could route support alerts or sensitive data to the wrong team.

## 10. Sending a Test Message After Inviting the Bot

After confirming the app is installed and the bot appears in the channel, send an identifiable test message, such as:

```text
[SLACK-INTEGRATION-TEST] Bot has been added to channel support-on-call.
```

Test using the same `MethodsClient`, secret, and channel mapping that the application will use. A successful `chat.postMessage` response typically includes `ok: true`, `channel`, and `ts`. Record these non-sensitive values to correlate logs and confirm the message appears in the right place.

If the test send fails, classify the error before changing configuration:

| Result | What to check |
|---|---|
| `not_in_channel` | Bot has not joined the channel or token lacks required permissions |
| `channel_not_found` | Wrong channel ID, wrong workspace, or bot cannot access private channel |
| `missing_scope` | Missing OAuth scope for the called method |
| `invalid_auth` | Wrong, expired, or mismatched app/workspace token |
| HTTP 429 | Rate limit exceeded; honor `Retry-After` |
| HTTP 5xx or timeout | Check connectivity and apply bounded retries |
| `ok: false` | Read the `error` field; a successful HTTP status alone is not enough to mark delivery successful |

Do not send repeatedly in a loop to "see if it works." A single test message with an event ID and recorded result provides clearer verification and avoids cluttering the channel.

## 11. Handling Membership Errors in a Java/Spring Application

When `chat.postMessage` fails, the sender layer should translate Slack error codes into meaningful internal states. For example:

- `NOT_CONFIGURED`: recipient key does not exist in the allowlist.
- `AUTH_FAILED`: token is invalid or cannot be authenticated.
- `MISSING_SCOPE`: app is missing an OAuth scope.
- `CHANNEL_ACCESS_DENIED`: bot has not been invited or lacks channel access.
- `RATE_LIMITED`: Slack requires waiting before sending further.
- `TRANSIENT_FAILURE`: potentially temporary network or server error.

Do not retry `CHANNEL_ACCESS_DENIED`, `MISSING_SCOPE`, or `AUTH_FAILED` indefinitely. Mark the notification as requiring a configuration fix, record the recipient key, masked channel ID per logging policy, and error code, and escalate to the integration owner. Once the bot is invited or scopes are updated, pending events can be replayed under a controlled process.

If the system runs multiple workers, include a startup configuration check or a periodic health check at a reasonable frequency. There is no need to call `conversations.info` before every `chat.postMessage`; doing so increases request volume and does not eliminate the possibility of permissions changing immediately after the check. Check membership during onboarding, when channel mappings change, or when permission errors occur.

## 12. Channel Handover Checklist for the Runtime Environment

Before enabling automated notifications, the deployer and channel owner should confirm:

- The app is installed in the right workspace and the bot token belongs to that workspace.
- OAuth scopes are sufficient for the sending method in use, without over-provisioning permissions.
- The bot has been added to the right target channel; for private channels, confirmation is obtained from an authorized member.
- The channel ID has been verified and mapped accurately to the recipient key.
- The secret is stored in a secret store with read access controls and does not appear in logs.
- A test send using the application's configuration returns `ok: true` and the message appears in the right channel.
- Delivery outcome, channel, and timestamp are recorded for traceability.
- An owner is assigned for handling app uninstallation, bot removal from the channel, or workspace permission changes.

If a channel owner changes permissions, a channel is archived, the app is uninstalled from the workspace, or the bot is removed from the channel, the integration can stop delivering. You need a way to detect permission failures and a procedure to restore membership. Channel mappings should be managed alongside deployment configuration so changes can be reviewed and controlled.

## 13. Complete Example: Adding the Bot to a Support Channel

Suppose a Java/Spring application sends alerts when a ticket's priority is escalated. The Slack app has been installed into the production workspace with the `chat:write` scope. The channel owner opens `#support-on-call`, goes to channel details, selects **Integrations → Add apps**, finds the bot, and adds it to the channel. Then the owner checks the member list and confirms the bot appears.

The deployment team retrieves the channel's ID, stores it in environment-specific secret/config under `SLACK_CHANNEL_SUPPORT_ON_CALL`, and maps the `support-on-call` recipient key to that value. The application uses the bot token from the secret manager to call `chat.postMessage`. When Slack returns `ok: true`, the service persists `channel` and `ts` alongside the event ID. Subsequent ticket updates can use the original timestamp as `thread_ts` to group discussion into a single thread.

If delivery fails with `not_in_channel`, the channel owner re-checks the member list and re-adds the bot if it was removed. If `missing_scope` is returned, the app administrator updates scopes and reinstalls the app following the procedure. If `channel_not_found` is returned, the deployment team cross-checks the workspace, channel ID, and private channel access permissions. After fixing the issue, send one controlled test message before allowing workers to resume draining the notification queue.

This workflow ensures each alert reaches the right responsible team while providing clear evidence that the app is installed, the bot has joined the channel, and the Java/Spring configuration is using the right workspace and recipient.

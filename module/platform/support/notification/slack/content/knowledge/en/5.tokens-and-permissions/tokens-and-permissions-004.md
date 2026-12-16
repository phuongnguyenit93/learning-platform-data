# `chat:write.public` and scope of sending to unjoined public channels

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send alerts using Incoming Webhooks or the Slack Web API via the Slack SDK. When using the Web API, a bot normally needs to join a channel before posting messages. The `chat:write.public` scope is an intentional exception: it lets the application send messages to public channels in the installed workspace without the bot having joined them.

This scope is useful when the system must send alerts to a set of administrator-configured public channels without inviting the bot to each one individually. However, it broadens the bot's posting reach across public channels in the workspace. Grant it only when there is a clear requirement, paired with an application-controlled allowlist of destinations.

## How do `chat:write` and `chat:write.public` differ?

The two scopes complement each other:

| Scope | Core capability | When needed |
| --- | --- | --- |
| `chat:write` | Allows the bot to send messages via supported chat methods within conversations the bot has access to | Baseline permission for bot-token messaging flows |
| `chat:write.public` | Extends posting capability to public channels in the workspace that the bot has not joined | When posting to public channels without inviting the bot to them |

When you need to send to unjoined public channels, grant both `chat:write` and `chat:write.public` under **Bot Token Scopes** in the Slack app. `chat:write.public` does not replace the baseline `chat:write` permission.

You can select permissions based on the scenario:

| Scenario | Approach |
| --- | --- |
| Public channel, bot already joined | Usually only `chat:write` is needed |
| Public channel, bot not joined | Both `chat:write` and `chat:write.public` are needed |
| Private channel | Invite the bot to the channel and grant `chat:write`; `chat:write.public` does not grant access to private channels |
| Direct message (DM) | Open or use a DM conversation via the appropriate API; `chat:write.public` does not replace the DM-opening flow |

An essential requirement is that the public channel must belong to the workspace corresponding to the installation and bot token in use. A scope does not turn one workspace's token into posting rights in another workspace.

## What permissions does this scope not grant?

`chat:write.public` only extends posting capability to unjoined public channels. It does not automatically:

- Add the bot to a channel or make the bot a channel member.
- Allow posting to private channels where the bot has not been invited.
- Grant permission to read channel lists, message history, or membership details. Those actions require separate read scopes matching the API and conversation type.
- Allow sending DMs merely by passing a `user_id` into the `channel` parameter.
- Bypass workspace admin policies, rate limits, or other Slack API constraints.

If the business logic requires the bot to be present in a channel, receive channel events, read history, or perform membership-dependent actions, invite the bot to the channel and grant the appropriate additional scopes. Do not use `chat:write.public` as a generic substitute for conversation access rights.

## Configuring the scope in the Slack app

To grant the permission to the bot:

1. Open the Slack app configuration managed by your team and go to **OAuth & Permissions**.
2. Under **Bot Token Scopes**, add `chat:write` if the app does not already have it, then add `chat:write.public`.
3. Reinstall the app into the workspace so an authorized administrator approves the new scope. For apps installed across multiple workspaces, follow your organization's approval/reinstallation workflow for each installation.
4. Update the secret store with credentials returned by the OAuth flow if the token or installation metadata changed.
5. Re-verify the installation's permissions and send a test message to a test public channel that the bot has not joined.

Adding a scope to app settings does not mean every running installation immediately receives the new permission. If you forget to reinstall or an admin has not approved it, API calls may still be rejected for missing scopes. Never log tokens to inspect permissions; use app settings, OAuth metadata, and the scope headers returned by Slack where appropriate.

## Sending to public channels with Java/Spring

When using the Slack Web API, the `channel` parameter of `chat.postMessage` must be a channel ID. Do not pass display names such as `#alerts` as an identifier. The application should retrieve channel IDs from verified configuration or a governed route-management process.

Condensed example with the Slack Java SDK:

```java
public final class SlackAlertSender {
    private final MethodsClient methods;

    public SlackAlertSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String sendToPublicChannel(String channelId, String message)
            throws SlackApiException, IOException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(message));

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
```

This snippet does not verify on its own whether the channel is public or whether the bot has joined it. Slack validates the token, scopes, channel, and access rights when handling the request. The application must catch network/API exceptions at the delivery layer, classify errors to decide on retries, record status, and keep tokens out of logs.

If you need to reply in a thread, pass the parent message's timestamp via `threadTs(...)` in the `chat.postMessage` request. The timestamp must belong to the chosen conversation. `chat:write.public` does not replace the timestamp and does not make a thread belonging to a different channel a valid target.

## Choosing between granting the scope and inviting the bot

There are two common ways to post messages into public channels:

**Inviting the bot to the channel:** use `chat:write`, then invite the bot to the target channels. This fits when the bot needs presence in a defined set of channels, needs to receive events, or needs to perform other membership-based logic. The list of channels the bot belongs to also makes the operational boundary explicit.

**Adding `chat:write.public`:** keeps the bot out of channels while letting it post to public channels in the workspace. This fits one-way notification services that need to reach many public channels without adding the bot to each one. Because the permission has broad reach, the application must constrain which channel IDs are allowed to receive alerts.

Do not grant `chat:write.public` simply to fix a `not_in_channel` error without first confirming whether the channel is actually public. For private channels, the right fix is inviting the bot to the channel and verifying the required scopes.

## Managing destinations to prevent permission abuse

The `chat:write.public` scope increases the number of public channels the bot can reach. Therefore, the application's route resolver should restrict targets to administrator-controlled configuration. Never accept an arbitrary channel ID from external requests or user input and post to it directly.

A route configuration can associate tenant, workspace, alert severity, and channel ID:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    routes:
      production-critical:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_PRODUCTION_ALERTS_CHANNEL_ID}
```

This is a configuration structure example; real tokens and IDs must come from the deployment environment or an appropriate secret/config store. With multiple workspaces, each route must be bound to the right installation and bot token. Never reuse a single fixed channel ID across all tenants if workspaces differ.

Record the selected route, alert type, API outcome, and correlation ID to support auditing. Logs must never contain bot tokens, webhook URLs, or sensitive payloads. If rate or volume controls are needed, apply filtering, grouping, or cooldowns before calling Slack so broad posting privileges do not become a source of noise.

## Handling errors when sending to unjoined channels

| Symptom | Likely cause | How to check and handle |
| --- | --- | --- |
| `missing_scope` | Installation lacks the appropriate `chat:write` or `chat:write.public` scope | Check Bot Token Scopes and complete app reinstallation to approve the new permissions |
| `not_in_channel` | Bot has not joined the channel and the extended scope is missing/not applied, or the destination is unsuitable | Verify the channel is public in the right workspace; if it is private, invite the bot to the channel |
| `channel_not_found` | Wrong channel ID, belongs to another workspace, or unavailable to the installation | Retrieve the channel ID from the correct workspace's Slack config; do not substitute a channel name |
| `invalid_auth` or `token_revoked` | Wrong, revoked, or invalidated token | Check the installation and secret store; perform OAuth/reinstallation per workflow |
| HTTP `429` | Slack applied rate limiting to the method or workspace | Honor the `Retry-After` header, retry with bounds and appropriate backoff |
| Permission errors despite declared scope | App was not reinstalled, admin has not approved, or wrong token/installation is used | Cross-check workspace, active token, and actually granted scopes |

Do not retry infinitely on scope, channel, or permission errors. These are configuration issues that must be resolved before resending. For HTTP `429`, wait for the full duration in `Retry-After`; for other transient errors, use bounded retries with jittered backoff. After a timeout, account for the possibility that Slack received the message even though your application did not receive the response, so you avoid duplicate deliveries.

## Testing the `chat:write.public` permission

Before enabling production routes, test in a staging/sandbox workspace with a public channel that the bot has not joined. Verify at least the following cases:

| Case | Expected outcome |
| --- | --- |
| Has `chat:write` and bot joined the public channel | Send succeeds |
| Has `chat:write` and `chat:write.public`, bot not joined to public channel in same workspace | Send succeeds |
| Only `chat:write`, bot not joined to public channel | API rejects due to missing appropriate membership |
| Has `chat:write.public` but channel is private and bot not joined | Cannot post; bot must be invited to the channel |
| Token belongs to a different workspace than the channel ID | API rejects or cannot find the channel in that context |
| Missing `chat:write` despite adding `chat:write.public` | Fails baseline posting permission requirements |
| Slack returns HTTP `429` | Client waits per `Retry-After` and only retries within bounds |
| Route receives a channel ID outside the allowlist | Application rejects before calling Slack |

Also test the app reinstallation flow after adding the scope. If you only test with an older token that already had prior permissions, the test does not prove the new authorization flow works properly. In test logs, record only error codes, redacted route info, and correlation IDs.

## Guidelines for applying `chat:write.public`

- Default to granting only `chat:write` and inviting the bot to the channels the application genuinely needs to join.
- Add `chat:write.public` only when there is a real requirement to post to unjoined public channels.
- Grant scopes in Bot Token Scopes and reinstall the app so each installation approves the permissions.
- Use channel IDs within the matching workspace/installation context; never route by channel name.
- Maintain a route allowlist, throttle delivery frequency, and audit sends since the bot can post to multiple public channels.
- Handle `missing_scope`, `not_in_channel`, `channel_not_found`, and HTTP `429` by root cause; never retry blindly.

`chat:write.public` solves a narrow but useful requirement: posting messages to public channels in a workspace without joining them. By understanding the scope's boundaries, granting the right installation permissions, and constraining routes at the application layer, a Java/Spring system can deliver alerts to the right channels while keeping permissions and noise under control.

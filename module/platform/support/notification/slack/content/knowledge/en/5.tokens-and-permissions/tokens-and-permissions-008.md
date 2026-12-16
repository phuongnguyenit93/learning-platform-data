# OAuth permissions do not replace membership or admin policies

## Three permission layers that must be checked separately

When a Java/Spring application sends notifications to Slack, holding the right OAuth scopes is necessary but not sufficient. Scopes state which API groups the token is permitted to call. Slack still verifies whether the app is installed in the workspace, whether the bot has access to the target conversation, and whether workspace administrators allow that operation.

Distinguish three layers:

1. **Token OAuth permissions:** the token has the scope required for the API method, such as `chat:write` to post messages with a bot token.
2. **Conversation access rights:** whether the bot or user represented by the token can access the target channel, DM, or conversation. For bot tokens, the bot's membership is often the decisive factor.
3. **Workspace or organization policies:** whether administrators allow installing the app, using the feature, accessing the channel, or performing that operation.

These three layers are independent. Adding a scope does not automatically invite the bot to a channel, does not install the app in a workspace, and does not override Slack admin policies.

```mermaid
flowchart TD
    A[Java/Spring application sends request] --> B{Token valid and has scope?}
    B -->|No| C[Authentication error or missing_scope]
    B -->|Yes| D{Bot or user has target access?}
    D -->|No| E[Channel or membership error]
    D -->|Yes| F{Workspace allows operation?}
    F -->|No| G[Admin policy rejection error]
    F -->|Yes| H[Slack accepts operation]
```

For instance, a bot has `chat:write` but has not been invited to `#support-private`. The token is API-authorized to post messages, yet the bot is still not a member of that private channel. Slack may reject the request. Likewise, a bot that has joined the channel and holds the right scope can still be blocked if the workspace disallows the app or that type of content.

## OAuth scopes grant API access, not membership

OAuth scopes describe the API actions a token may request. For Slack notifications, the common scope is `chat:write` for a bot token calling `chat.postMessage`. This scope lets the bot post messages within conversations it can access; it does not automatically add the bot to all public or private channels.

A channel ID is also just a destination identifier. Knowing the ID of `#support-oncall` does not mean the bot can read or post to that channel. Access is enforced by Slack based on token, conversation membership, and workspace policy.

### Public channels and `chat:write.public`

Normally, a bot must join a channel before posting messages with `chat:write`. If there is a requirement to post to public channels without adding the bot as a member, Slack provides the supplementary `chat:write.public` scope for bot tokens. This scope lets the bot post into public channels it has not joined, within Slack's supported rules.

`chat:write.public` has narrow boundaries:

- Applies only to public channels; does not grant permission to post into private channels the bot has not joined.
- Does not make the bot a channel member and does not grant permission to read channel history or contents.
- Does not bypass admin policies or workspace app restrictions.
- Should not be added merely to skip the bot-invitation workflow if inviting the bot is appropriate and approved.

For private channels, the standard practice is asking an authorized member to invite the Slack app/bot to the channel. Once the bot joins, `chat:write` can be used to post messages if all other conditions are satisfied.

### User tokens are also constrained by user permissions

Slack provides bot tokens and user tokens. A bot token represents the app's bot; a user token represents an authorizing user. A user token is not a way to bypass workspace policies. Operations remain subject to granted scopes, the user's own access rights, and admin policies. If a user cannot access a private channel, the application should not expect a user token to expand their permissions.

For automated alerting systems, a bot token is usually the better fit because it represents the application rather than an individual employee. Only use a user token when there is a clear business need to act on behalf of a user and the organization has approved that usage.

## Membership and access rules by conversation type

Access requirements vary by destination type. Check both the conversation type and active token before implementing routing.

| Destination | What to check | Notes |
|---|---|---|
| Public channel | Whether the bot has joined; whether `chat:write` suffices or `chat:write.public` is needed | `chat:write.public` may allow posting without joining public channels, but grants no read rights |
| Private channel | Whether the bot has been invited to the channel | `chat:write.public` does not apply to bypass private channel membership |
| Single-user DM | Whether the app can open or use the DM under active scopes and policies | `im:write` may be required to open the DM; `chat:write` is used to post messages |
| Group DM | Whether the bot/token has access to that conversation | Do not infer access simply because a particular user is in the conversation |
| Slack Connect | Whether the app and workspace permit operating on cross-org conversations | Both local workspace and external organization policies can affect access |
| Incoming Webhook | Whether the webhook URL is still valid and configured for the right channel | The URL is bound to the chosen destination; never use payloads to arbitrarily switch channels |

For the Web API, a bot can be invited to a channel by a member with appropriate permissions. If the app needs to join public channels itself, evaluate the API and scopes for joining public channels per current Slack documentation; this does not allow the bot to self-join private channels. In many notification systems, explicit destination config and an admin-driven bot invitation workflow are easier to govern.

Incoming Webhooks resolve targets differently from the Web API. A webhook URL is created and bound to a channel during configuration/installation. The application uses that URL to post to the bound target; do not assume the URL lets you arbitrarily switch channels or bypass workspace policies. Because the URL can be used to post messages, protect it as a secret.

## Admin policies can restrict apps and operations

Workspace or organization administrators control which apps can be installed, who approves apps, which scopes are permitted, and where apps may operate. Some workspaces also enforce specific rules on channels, Slack Connect, custom apps, content, or posting rights.

Examples of restrictions you may encounter:

- The workspace requires a Slack admin to approve new apps or scope changes before installation.
- Custom apps or third-party integrations are restricted by an allowlist.
- Bots are disallowed from joining certain channels or channels containing sensitive data.
- Organization policies restrict Slack Connect connections or interactions with external users.
- An app is revoked, uninstalled, or loses permissions after an administrator changes settings.

These policies vary by Slack plan, workspace settings, and org-level governance. Applications must never assume permissions granted today will remain valid indefinitely. When an app is rejected or permissions change, maintain an operational escalation path to contact Slack admins.

### Approved scopes may still not be enough

Suppose a Slack app requests `chat:write` and is successfully installed by an admin. The bot can post to `#support-queue` once invited to the channel. However, if an admin revokes the app, blocks it in the workspace, or restricts channels allowed to receive notifications, that same token and scope no longer guarantee requests will succeed.

Likewise, `chat:write.public` is not a global admin privilege. It cannot let the app post into private channels without membership, cannot self-install the app into a workspace, and cannot override governance rules. If policy forbids an operation, seek approval or pick an approved target; never try another token to circumvent restrictions.

## Distinguishing Slack delivery errors

Do not handle every failed response by adding scopes or retrying. Classify root causes to know whether to fix the token, membership, target configuration, or policy.

| Common symptom or error | Likely permission layer | Appropriate action |
|---|---|---|
| `missing_scope` | OAuth scope | Check API method and token type; request minimal scope, then re-authorize/reinstall per workflow |
| `not_in_channel` | Bot membership | Verify channel ID and ask an authorized member to invite the bot; do not retry continuously |
| `channel_not_found` | Destination or access rights | Check channel ID, token workspace, and whether the bot can see the conversation; do not assume the channel was deleted |
| `restricted_action` or policy-based rejection | Workspace/org policy | Log error code safely and escalate to Slack admin for verification; do not broaden scopes to retry |
| `invalid_auth` or `token_revoked` | Credential or app installation | Check secret, workspace, and installation status; run token re-issuance if approved |
| HTTP 429 | Rate limit | Honor `Retry-After`, enqueue request, and retry within bounds |

The Slack API can return business errors in the response body even when the HTTP request reached the server. With the Slack SDK, check both response status and the `error` field; do not rely solely on HTTP status. When logging, record API method, destination type, error code, and an appropriate correlation ID; never log tokens or webhook URLs.

`missing_scope`, `not_in_channel`, `restricted_action`, and `invalid_auth` generally require permission or configuration changes rather than being transient faults. High-rate automatic retries create log noise without fixing the root cause. Retry only suitable transient errors per policy; for HTTP 429, respect the wait interval Slack specifies.

## Designing a Java/Spring sender around permission layers

Let the orchestration layer validate configuration and choose targets while the gateway handles Slack calls. When the gateway receives an error, it should return a structured result so the service distinguishes scope, membership, policy, and rate-limit failures.

Example handling responses from the Slack SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    String error = response.getError();

    switch (error) {
        case "missing_scope" -> throw new SlackConfigurationException(
            "Slack app is missing a required OAuth scope"
        );
        case "not_in_channel" -> throw new SlackDestinationAccessException(
            "Bot is not a member of the target channel"
        );
        case "restricted_action" -> throw new SlackPolicyException(
            "The workspace policy rejected this operation"
        );
        default -> throw new SlackDeliveryException(error);
    }
}
```

This illustrates error classification rather than an exhaustive handler for every Slack API method. In production code, verify the error codes your method can return, keep sensitive details out of exceptions, and map failures to observable operational states.

Channel IDs can be configured per environment:

```yaml
notifications:
  slack:
    destinations:
      support: ${SLACK_SUPPORT_CHANNEL_ID}
      oncall: ${SLACK_ONCALL_CHANNEL_ID}
    bot-token: ${SLACK_BOT_TOKEN}
```

A channel ID specifies where the application intends to send. Configuring an ID does not replace inviting the bot to the channel and does not guarantee admins permit the app to operate there. The bot token must live in a secret manager or equivalent mechanism, never committed to the repository.

## Pre-release permission verification procedure

Before enabling notifications in production, developers and Slack admins should verify each workspace and target:

1. **Identify the token:** bot token or user token, which workspace it was issued for, and which app owns it.
2. **Verify scopes:** which scopes the API method requires; whether those scopes are granted to the active installation.
3. **Verify app installation:** app is installed and approved; neither revoked nor excluded from allowlists.
4. **Verify membership:** whether the bot is present in each target private/public channel; if absent from a public channel, whether there is justification and valid `chat:write.public` permission.
5. **Verify destination policies:** whether the channel is permitted to receive that alert type; whether Slack Connect or external users alter requirements.
6. **Test sending in a sandbox workspace:** test success, missing scope, bot not in channel, invalid channel, and admin-rejected actions.
7. **Prepare operations:** identify admin contacts, revoked-token recovery steps, and channel update procedures when policies change.

### Suggested test matrix

| Scenario | Expected outcome |
|---|---|
| Bot has `chat:write`, joined public channel | Delivery succeeds if workspace allows the app and action |
| Bot has `chat:write`, not joined public channel | Rejected due to membership; invite bot or evaluate `chat:write.public` if truly needed |
| Bot has `chat:write.public`, not joined public channel | Can post if scope is granted and workspace does not block the action |
| Bot has `chat:write.public`, not joined private channel | Scope must not be treated as a way around private channel membership |
| Bot joined channel but app revoked/blocked by admin | Send fails; escalate to administrators |
| Channel ID belongs to a different workspace from token | Send fails; check workspace and target configuration |
| Admin changes scopes or revokes token | Permission/auth failure detected and reinstallation/re-authorization triggered |
| Slack returns HTTP 429 | Wait per `Retry-After`, retry within bounds without looping |

When operating multiple environments or workspaces, repeat checks for each one. A bot invited to a staging channel is not automatically invited to a production channel. An app approved in one workspace is not implicitly allowed in another.

## Real-world scenario: ticket alerts to a private channel

A customer support system needs to send urgent ticket alerts to `#support-oncall`, which is a private channel. The development team configured a bot token and the `chat:write` scope, yet the API returns `not_in_channel`.

Proper resolution:

1. Confirm the token belongs to the right workspace and `channelId` matches `#support-oncall`.
2. Ask a Slack admin or authorized member to invite the bot into the private channel per organizational policy.
3. After the bot joins, re-test sending with `chat:write` in a test workspace or via the deployment workflow.
4. If policy blocks the app, stop sending and request admin approval; do not add `chat:write.public` since that scope does not grant access to private channels.
5. Log the outcome and alert operations if the target is not ready so critical events are not silently dropped.

In this scenario, OAuth scopes were already correct from the start. The issue was bot membership. Identifying the right permission layer resolves the failure quickly and avoids granting unrelated permissions.

## Principles to remember

- OAuth scopes allow a token to call a set of APIs; they do not grant membership or access to every conversation.
- `chat:write.public` can let a bot post to public channels without joining, but does not bypass private channel membership and grants no read rights.
- User tokens remain bound by the authorizing user's rights and workspace policies.
- Slack admins can approve, restrict, or revoke apps and operations; scopes never override those policies.
- Incoming Webhooks are bound to configured channels; the URL is a secret and not an arbitrary routing mechanism.
- Classify errors by scope, membership, destination, policy, and rate limits; retry only appropriate transient errors.

A reliable notification system must verify token, conversation, and workspace policy before sending. When a request is rejected, fix the specific permission layer causing the failure instead of blindly broadening scopes or switching identities.

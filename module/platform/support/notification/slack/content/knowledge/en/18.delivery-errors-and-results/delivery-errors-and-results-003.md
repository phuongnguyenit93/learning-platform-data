# `missing_scope`, `no_permission`, and restricted permissions

## 1. Why distinguish permission errors?

When a Java/Spring application sends notifications via the Slack Web API, a request can be rejected even while the token remains valid. The cause may be that the token has not been granted the required OAuth scope, the bot lacks permission to access the channel, the application is using the wrong token type, or the workspace enforces policies restricting the operation. These causes require different fixes.

If every error were handled by adding scopes, the application would request overly broad permissions while still failing to solve the issue. For example, adding `chat:write` does not automatically put the bot into a private channel; reinstalling the app cannot bypass admin-only policies; switching from a bot token to a user token is not a universal fix for every failure either.

In module `SUPPORT_NOTIFICATION_SLACK`, the application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to deliver alerts, job results, and business updates. To reach the right recipients, the adapter must distinguish OAuth errors, resource permissions, token types, and workspace policies before deciding to retry or request administrator intervention.

## 2. Four permission layers to inspect

Permission grants can be divided into four layers:

1. **OAuth scope:** which group of methods or operations is the token authorized to invoke?
2. **Credential type and installation:** is the request using a bot token, user token, or Incoming Webhook URL; which app and workspace does the credential belong to?
3. **Resource permissions:** can the bot or user access the specific channel, conversation, file, or target object?
4. **Workspace/organization policy:** do admins, security settings, or organizational policies permit that action?

```mermaid
flowchart TD
    A[Slack API request denied] --> B{Credential valid?}
    B -->|No| C[Fix token, installation or secret]
    B -->|Yes| D{Correct token type?}
    D -->|No| E[Use supported credential type]
    D -->|Yes| F{Required scope granted?}
    F -->|No| G[Request minimum scope and re-authorize]
    F -->|Yes| H{Resource accessible?}
    H -->|No| I[Check membership and resource permissions]
    H -->|Yes| J{Workspace policy allows action?}
    J -->|No| K[Request admin/policy review]
    J -->|Yes| L[Inspect method-specific error and request]
```

The layers are related but do not substitute for one another. A token with `chat:write` still cannot post into a channel the bot cannot access. A bot that has joined a channel still cannot call a method requiring a different scope. A valid token and scope can still be rejected by workspace policy.

## 3. `missing_scope`: token has not been granted the required scope

`missing_scope` indicates the request requires an OAuth scope that the current token does not possess. With the Slack Web API, this typically appears in a JSON response with `ok: false` and `error: "missing_scope"`; the HTTP status may still be `200 OK`. Therefore, checking only the HTTP status is insufficient.

Illustrative response example:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "incoming-webhook"
}
```

The `needed` and `provided` fields may appear to aid diagnostics, but you should not assume they are always present or list every scope completely. The `missing_scope` error code together with the documentation of the called method is the primary basis for investigation.

For instance, a bot token using `chat.postMessage` normally needs the `chat:write` bot scope. If a token was only granted `incoming-webhook`, the webhook grant does not automatically permit calling `chat.postMessage`. Similarly, uploading files via the Files API requires an appropriate file write scope such as `files:write`; permission to post messages does not automatically grant upload permissions.

### 3.1. Declared scopes and granted scopes are two different states

Adding a scope in the Slack app configuration only updates the permissions the app requests. The workspace must approve that scope during OAuth installation or re-authorization before the token receives the corresponding grant.

Therefore, when encountering `missing_scope`:

1. Identify the exact API method and token type being invoked.
2. Read the method documentation to find the required scope for that token type.
3. Check the scopes in the Slack app configuration, under the appropriate bot token scopes or user token scopes section.
4. If the scope is not declared, add the minimum required scope.
5. Complete the re-installation or OAuth re-authorization flow per workspace policy so the grant is updated.
6. Load the new token or updated credential into the secret manager, then verify again.

Do not just edit the manifest and assume the existing token already has the new permission. Previously issued tokens may retain the old grant until the workspace re-approves.

## 4. Distinguishing bot token scopes from user token scopes

A Slack app can request bot token scopes and user token scopes. These two groups represent two different authorization contexts:

- **Bot token:** acts on behalf of the application's bot. This is usually the right choice for automated notifications from a Java/Spring backend.
- **User token:** acts on behalf of an authorizing user. Use only when a feature genuinely requires user context and after evaluating permissions, token lifecycle, and security requirements.

You cannot arbitrarily substitute scopes from one group with the other. When an API method requires a specific token type or scope, using the wrong token type can lead to errors such as `not_allowed_token_type` or corresponding authentication/permission failures.

Examples of common scopes in notification systems:

| Need | Commonly involved scope or credential | Notes |
| --- | --- | --- |
| Post messages as a bot via Web API | Bot scope `chat:write` | The bot still needs access to the target channel. |
| Post messages via Incoming Webhook | OAuth grant `incoming-webhook` and webhook URL | The URL is bound to the channel selected during installation. |
| Post to public channels without joining | Bot scope `chat:write.public` | Use only when necessary; private channels still require appropriate access. |
| Upload files | Appropriate file write scope, typically `files:write` | Separate from permission to post messages. |
| Read conversation history | History read scope matching the conversation type | Also requires resource access; exact scope depends on channel type. |

These examples are not an exhaustive list. Always consult the documentation page for the method being called, as scope requirements can differ by token type, conversation type, and installation model.

## 5. `no_permission`: request rejected due to access rights

`no_permission` signals that Slack rejected the operation because access rights or preconditions for the action were not met. Do not automatically treat it as synonymous with `missing_scope`.

Several causes may lie outside OAuth scopes:

- The user or bot does not have permission to access the target object.
- The resource belongs to a different workspace than the credential.
- The channel, file, or conversation is restricted by membership or policy.
- The action requires administrative rights or a special role.
- The workspace or organization enforces a policy blocking that operation.
- The token type or installation context is incompatible with the method.

The exact meaning of `no_permission` depends on the method and context. Check the error documentation of the specific method, the response body, token type, workspace ID, and target resource. Do not deduce that simply adding a scope will fix it.

If a method returns `no_permission` when the required scope is already granted, check resource permissions and workspace policies next. For channels, verify the bot has joined and the channel allows the bot to post. For administrative actions, verify the actor has the appropriate role or whether admin approval is required.

## 6. Distinguishing `missing_scope`, `no_permission`, and channel errors

Other error codes help narrow down the cause:

| Error code or signal | What it typically indicates | What to inspect |
| --- | --- | --- |
| `missing_scope` | Token has not been granted the scope required for the method. | Check required scopes and actual OAuth grants. |
| `no_permission` | Action denied due to permissions or policy in the specific context. | Check resource, roles, workspace policy, and method docs. |
| `not_in_channel` | Bot is not a member of the target channel. | Invite the bot to the channel or evaluate appropriate sending method. |
| `channel_not_found` | Channel ID does not exist, belongs to another workspace, or is inaccessible in current context. | Check team ID, channel ID, channel type, and membership. |
| `not_allowed_token_type` | Method does not accept the token type being used. | Use a credential type supported by the method. |
| `invalid_auth` | Token is invalid, revoked, or not accepted. | Check secrets, installation, and token state. |
| `restricted_action` | A restriction or policy prevents the action. | Check workspace/organization settings and admin requirements. |

Specific error names and responses may vary by method or Slack conditions. This table is for guiding investigation, not replacing the API method documentation. In particular, `channel_not_found` does not necessarily prove a channel was deleted; Slack may avoid revealing resources that the token is not permitted to access.

## 7. Channel and conversation access permissions

OAuth scopes permit calling a group of operations, but access to each conversation is checked separately. For a bot posting messages:

- Public channels: the bot usually needs to be invited to join the conversation. The `chat:write.public` scope can allow a bot to post to public channels without joining, if workspace and app grants permit.
- Private channels: the bot must be added to the channel; broad scopes do not automatically grant access to private channels.
- DMs or group conversations: check conversation type, participants, and supported API methods.
- Slack Connect: channels with members from external organizations; review data-sharing policies and app permissions.

If encountering `not_in_channel`, verify whether the bot has been invited to the right channel. Do not add `chat:write.public` as a knee-jerk reaction; inviting the bot to specific channels is usually clearer and easier to govern. Only use public posting scopes when there is a clear, approved product requirement.

If encountering `channel_not_found`, check whether the channel ID belongs to the token's `team_id`. In multi-tenant systems, destinations must be mapped per tenant and installation—never use a channel ID from another workspace.

## 8. Permissions restricted by admins or workspace policies

Workspace admins can restrict who may install apps, which scopes are approved, which bots may join channels, or which actions are allowed. Slack Enterprise Grid can also enforce organization-level or workspace-specific policies.

Some error signals may relate to policy restrictions, such as `restricted_action`, `restricted_action_read_only`, `admin_only`, or `ekm_access_denied`. Exact meanings depend on the method and organization configuration; not every workspace returns the same code for the same situation.

When suspecting an admin restriction:

1. Check whether the app is permitted to be installed in the workspace.
2. Determine whether scope changes or actions require admin approval.
3. Check whether the workspace has read-only mode, app restrictions, or data protection policies enabled.
4. Verify whether the bot is permitted to join the channel or use the corresponding feature.
5. Provide the admin with the app name, workspace ID, API method, error code, and minimum required scopes.

Do not attempt to bypass policies by using another user token, changing bot identity, or sending through a different webhook without organizational authorization. Resolve it at the proper administrative level.

## 9. Incoming Webhooks have their own permission model

An Incoming Webhook URL is not a bot token and does not invoke `auth.test`. Webhook sending permission is granted during the OAuth/installation flow via the `incoming-webhook` grant, after which Slack generates a URL bound to the chosen channel.

Key points to remember:

- The `chat:write` scope does not automatically create a webhook URL.
- The `incoming-webhook` grant does not automatically grant permission to call arbitrary Slack Web API methods.
- A webhook URL posts only to its bound destination; you cannot switch channels arbitrarily via a `channel` field in the payload.
- If a workspace requires admin approval for apps, enabling Incoming Webhooks does not bypass approval.
- If a webhook is revoked or the URL is wrong, check the installation state and runtime secret.

When a webhook POST fails, check the HTTP status and response body per the Incoming Webhooks contract. Do not classify every webhook error as `missing_scope`, because webhook requests do not use a bot token to call the Web API. If you need to manage messages, threads, or upload files, use the Web API with appropriate scopes.

## 10. Checking scopes and token identity in Java/Spring

`auth.test` verifies that a token is accepted by Slack and identifies the corresponding workspace/user/bot. It is not a comprehensive check for every scope, membership, or policy. Therefore, use it to confirm credential identity, then check grants and resource permissions separately.

Example calling `auth.test` with the Slack SDK:

```java
AuthTestResponse identity = slack.methods(botToken)
    .authTest(request -> request);

if (!identity.isOk()) {
    throw new SlackAuthenticationException(identity.getError());
}

if (!expectedTeamId.equals(identity.getTeamId())) {
    throw new SlackWorkspaceMismatchException();
}
```

Then, the adapter calls the business method and checks the API response:

```java
ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(message.text())
        .blocks(message.blocks())
    );

if (!response.isOk()) {
    SlackFailure failure = slackErrorMapper.map(
        "chat.postMessage",
        response.getError()
    );
    deliveryTracker.recordRejected(notificationId, failure);
}
```

This is a structural example; `SlackAuthenticationException`, `SlackWorkspaceMismatchException`, `SlackFailure`, and `slackErrorMapper` are internal components. Do not assume every method response has the same auxiliary fields. If a response provides `needed`/`provided` or `x-oauth-scopes`/`x-accepted-oauth-scopes` headers, you may record them for diagnostics per logging policy, without logging tokens or sensitive payloads.

Do not call `auth.test` before every message. Verify on startup, after credential rotation, or on a suitable operational cadence. Actual send requests must still handle errors because scopes, memberships, or policies may change since the last verification.

## 11. Permission error classifier in the adapter

The adapter should translate Slack error codes into internal root-cause categories rather than letting application services handle scattered error strings.

Example error categories:

| Internal category | Example error codes/signals | Action |
| --- | --- | --- |
| `AUTHENTICATION` | `invalid_auth`, `not_authed` | Check token, secret, and installation. |
| `MISSING_SCOPE` | `missing_scope` | Request minimum scope, re-authorize, and update credentials. |
| `TOKEN_TYPE_MISMATCH` | `not_allowed_token_type` | Select a token type supported by the method. |
| `RESOURCE_ACCESS` | `not_in_channel`, `channel_not_found`, certain `no_permission` cases | Check channel, membership, and workspace. |
| `ADMIN_POLICY` | `restricted_action`, `admin_only`, corresponding policy errors | Escalate for admin review; do not auto-retry. |
| `RATE_LIMITED` | HTTP 429 and `Retry-After` | Schedule retry after the duration Slack specifies. |
| `INVALID_REQUEST` | Payload or parameter errors | Fix renderer/request; do not retry the same payload. |
| `UNKNOWN` | Unrecognized error code | Store original code, bound retries, and require investigation. |

`no_permission` may need further analysis per API method; sufficient data is not always available to distinguish `RESOURCE_ACCESS` from `ADMIN_POLICY`. When uncertain, keep a generic `UNKNOWN` or `PERMISSION_DENIED` category and record safe context for investigation rather than automatically adding scopes.

## 12. Step-by-step diagnostic procedure

When Slack rejects a request, investigate in sequence:

1. **Verify credential:** are the bot token/user token/webhook URL of the right type and for the right environment?
2. **Verify workspace:** does `team_id` or installation metadata match the expected workspace?
3. **Verify API method:** which method was called and which token types are supported?
4. **Read full response:** HTTP status, `ok`, `error`, `needed`, `provided` if present, and relevant headers.
5. **Cross-check OAuth grants:** is the required scope declared and has the workspace approved it?
6. **Check resource:** is the channel ID correct, has the bot joined, does the resource still exist, and is access permitted?
7. **Check policies:** are admin approval, app restrictions, read-only mode, Enterprise policy, or EKM involved?
8. **Choose action:** fix configuration, request admin action, switch to the right credential type, or retry only when the error is confirmed transient.

Do not change multiple scopes simultaneously before identifying the cause. Each change should have a clear purpose and be tested on a staging workspace/channel.

## 13. Example delivery error handling matrix

| Scenario | Classification | Appropriate action |
| --- | --- | --- |
| Bot calls `chat.postMessage`, Slack returns `missing_scope` needing `chat:write` | Missing scope | Add minimum bot scope, request workspace/admin re-approval, and update token. |
| Bot has `chat:write` yet returns `not_in_channel` | Channel permission | Invite the bot to the target channel; do not add unrelated read scopes. |
| Token authenticates successfully but `team_id` differs from destination workspace | Wrong installation/context | Stop sending; load credentials for the right tenant/workspace. |
| Method accepts only user tokens but app uses a bot token | Wrong token type | Check method requirements and redesign authorization flow if user context is truly needed. |
| Workspace denies operation due to policy or admin-only restriction | Administrative restriction | Submit an approval request with minimum scope and purpose. |
| Webhook URL revoked | Webhook credential | Recreate/re-issue webhook via installation workflow and update secret. |
| Slack returns HTTP 429 | Rate limit | Wait per `Retry-After`; do not treat as a permission error. |
| Response `no_permission` with unclear scope | Unclassified permission denial | Read method docs, check resource and policy; do not guess by adding scopes. |

## 14. Security when handling and logging permission errors

Logs must contain enough detail for diagnosis without leaking credentials or tenant data. You may log:

- `notificationId`, `attemptId`, `tenantId`, and `installationId`.
- Controlled workspace ID and destination ID.
- API method, HTTP status, Slack error code, and timestamp.
- Internal error category and next action.
- `needed`/`provided` scopes if provided by the response and allowed by logging policy.

Do not log:

- Bot tokens, user tokens, or Incoming Webhook URLs.
- `Authorization` headers or request URLs containing secrets.
- Full payloads containing unnecessary customer data or personal information.
- File contents, session cookies, or login credentials.

Never put tokens in exception messages. If you need to distinguish which secret was used, log an internal credential reference or non-reversible fingerprint per security policy, never the secret value.

## 15. Testing scope and restricted-permission errors

Unit tests should verify the error classifier and handling decisions:

- `missing_scope` is classified as `MISSING_SCOPE` without continuous retries.
- `no_permission` with unknown cause stays in a permission-denied category requiring investigation, without automatically adding scopes.
- `not_in_channel` triggers membership check guidance.
- `not_allowed_token_type` is distinguished from `invalid_auth`.
- HTTP 429 with `Retry-After` is scheduled for retry, not classified as a permission error.
- `ok: false` is detected even when HTTP status is 200.
- Workspace mismatch stops delivery before calling transport.
- Logs do not contain tokens, webhook URLs, or sensitive content.

Integration tests should use a dedicated test Slack app and workspace. Simulate missing scopes, bot not invited to channel, credentials belonging to another workspace, and misconfigured webhooks. Never revoke production tokens or alter production policies solely for testing.

## 16. Pre-production permission error handling checklist

- [ ] Clearly identify whether a bot token, user token, or Incoming Webhook URL is used.
- [ ] Verify credentials belong to the right Slack app, workspace, and tenant.
- [ ] Match the API method against supported token types and required OAuth scopes.
- [ ] Distinguish declared scopes from scopes actually approved by the workspace.
- [ ] After adding scopes, complete re-install/re-authorization per policy and update secrets.
- [ ] Verify bot membership and channel/conversation permissions.
- [ ] Verify admin restrictions, workspace settings, and Enterprise policies.
- [ ] Do not treat `no_permission` as `missing_scope` without evidence.
- [ ] Classify 429s, authentication failures, payload errors, and undetermined results separately.
- [ ] Log error codes and safe context without logging tokens or webhook URLs.
- [ ] Test on a staging workspace/channel before deployment.

## 17. Key principles to remember

`missing_scope` indicates the token lacks a required OAuth scope; identify the right bot/user scope, declare minimum permissions, and complete re-authorization so the token receives the new grant. `no_permission` signals permission denial in a specific context, potentially tied to resources, roles, or workspace policies; do not automatically fix it by adding scopes.

Always inspect credential type, workspace identity, scopes, channel membership, and admin policies layer by layer. `chat:write`, `incoming-webhook`, `files:write`, and data-reading scopes serve different capabilities and do not substitute for one another. Classify errors in the Slack adapter, stop retrying permission failures that require intervention, engage admins when policies block actions, and keep secrets out of logs. Cause-driven handling helps Java/Spring applications maintain least privilege, fix errors in the right place, and keep delivering notifications to the intended recipients.

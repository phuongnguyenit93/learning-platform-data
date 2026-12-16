# Reinstalling or Re-authorizing When Scopes Change

In the `SUPPORT_NOTIFICATION_SLACK` system, the Java/Spring application calls Slack Incoming Webhooks, the Slack Web API, and the Slack SDK to send alerts to channels or threads. Each integration method requires appropriate OAuth permissions. When adding, removing, or changing scopes, updating the configuration on the app management page only describes the permissions the app wants; workspaces that already installed the app still need to re-authorize those permissions for the change to take effect.

The reinstallation process requests approval of the new permissions for a workspace. Once completed, the backend must update the installation metadata and credentials returned by Slack, re-verify the required API operations, and only then promote the change to operations.

## 1. What Is a Scope and Why Is Reinstallation Required?

An OAuth scope is the name of a permission an application asks Slack to grant. Scopes determine what types of actions or data a token is allowed to access. For example, a bot token has the `chat:write` scope to post messages as a bot; the `incoming-webhook` scope serves to provision an Incoming Webhook configuration.

There are two main scope groups to distinguish on the **OAuth & Permissions** page:

| Scope group | Corresponding token | How it is used |
| --- | --- | --- |
| Bot Token Scopes | Bot token, typically starting with `xoxb-` | Backend acts under the application's bot identity, such as posting messages to channels |
| User Token Scopes | User token, typically starting with `xoxp-` | Acts under the authorizing user's identity when business logic genuinely needs user permissions |

The two scope groups are not interchangeable. If the backend calls APIs with a bot token, adding a scope to User Token Scopes does not grant that permission to the bot. Identify which token is used in each flow before modifying configuration.

Slack requires the app to be reinstalled or re-authorized in the workspace for scope changes to apply. If you only edit the scope list on the configuration page without completing the reinstallation step, the existing token may still lack the new permissions. The typical outcome is the API returning errors such as `missing_scope` when the backend calls a method requiring that permission.

## 2. Identifying Which Scopes Need to Change

Before reinstalling, list the business operations and map them to the corresponding tokens and scopes. Common examples:

| Requirement | Commonly used scope | Notes |
| --- | --- | --- |
| Post messages as a bot via `chat.postMessage` | `chat:write` (Bot Token Scope) | Bot must have access to the destination channel |
| Post to public channels the bot has not joined | `chat:write.public` (Bot Token Scope) along with appropriate posting permissions | Applies only to public channels; does not grant access to private channels |
| Provision an Incoming Webhook | `incoming-webhook` | Installation flow allows choosing the channel bound to the webhook |
| Post ephemeral responses as a bot | `chat:write` (Bot Token Scope) | Target user must belong to the channel and meet API conditions |

The exact scope list depends on the API, token type, and app configuration. Cross-check the documentation of the Slack method being called before adding permissions. Do not add broad scopes merely to work around an undiagnosed error.

For example, if `chat.postMessage` returns `missing_scope`, check whether the request is signed with a bot token or user token, identify the scope required by the method, and add the scope to the right group. If the API returns `not_in_channel`, the cause may be that the bot has not joined the channel; adding scopes will not necessarily resolve that error. For private channels, the bot must be invited to the channel by an authorized member.

## 3. Workflow for Reinstalling the App in Slack

Perform this in a test workspace first, then apply it to each production workspace following the organization's governance process.

### Step 1: Open the App Configuration

1. Sign in to Slack with an account authorized to manage or install apps in the workspace.
2. Open the app management page in the Slack API and select the notification system's app.
3. Go to **OAuth & Permissions** to inspect existing Bot Token Scopes and User Token Scopes.
4. Cross-check the scope list against backend operations and record the changes to apply.

If the workspace belongs to an organization with an app approval policy, regular users may not be allowed to reinstall apps themselves. In that case, submit a request through the internal app governance workflow for administrators to review and approve.

### Step 2: Update Scopes

1. Add new scopes to the right token group that will be used.
2. Remove scopes no longer needed if narrowing permissions is within the change scope.
3. Review the entire list to avoid duplicate or overly broad permissions.
4. Save the configuration and document the business justification for each scope.

If enabling Incoming Webhooks or modifying webhook configuration, check **Incoming Webhooks** in the app configuration. With the OAuth flow, the `incoming-webhook` scope allows requesting webhook provisioning and lets the installer select the target channel. Once granted, store the webhook URL and associated channel in the secret store alongside workspace metadata.

### Step 3: Reinstall into the Workspace

1. On **OAuth & Permissions**, select **Reinstall to Workspace** or the corresponding install/re-authorize button displayed by Slack.
2. Slack opens the consent screen. Review the requested permissions and confirm with an account authorized to install.
3. If the flow asks to pick a channel for an Incoming Webhook, choose the right operational channel.
4. Wait for Slack to complete and redirect back to the application or confirmation page.

Button labels may vary by installation status and Slack UI. What matters is completing the OAuth authorization flow for the workspace; merely clicking save on the scope configuration is not enough.

### Step 4: Update Installation Details in the Backend

With OAuth v2, Slack redirects the user back to the registered Redirect URL with an authorization code and `state`. The backend must verify that `state` matches the initiated installation session, then exchange the code for installation details via `oauth.v2.access`. The response may include the bot `access_token`, the `scope` list, `team` details, and `incoming_webhook` data if the app requested webhook permissions.

When processing the OAuth result:

- Verify the `ok` field of the response before updating installation data.
- Associate tokens and scopes with the right workspace/team ID; do not store a single shared bot token for all workspaces if the app supports multiple workspaces.
- Update the bot token in the secret manager if Slack returns a new value. Also store the actual granted scopes metadata for operations and verification.
- If the response contains `incoming_webhook`, store the URL, channel ID, and corresponding channel name as a separate credential.
- Record a successful installation status only after the token and metadata have been persisted securely.

Do not assume the old token always remains valid or always stays unchanged after reinstallation. Treat the new OAuth response as the authoritative data for that installation and update the secret store from the actual result. If the system has multiple workspaces, repeat the process for each installation needing the scope change.

## 4. Handling the OAuth Callback in a Java/Spring Application

The callback is where the backend finalizes authorization. A typical implementation flow consists of:

1. Build the OAuth URL with `client_id`, redirect URL, required scopes, and a random, unpredictable `state`.
2. Store `state` tied to the installation session with a short expiration; do not use a fixed value across all requests.
3. Receive `code` and `state` at the Redirect URL. Compare `state` against the stored value, check expiration, and reject invalid callbacks.
4. Call `oauth.v2.access` from the backend with client ID, client secret, code, and matching redirect URL.
5. Validate the response, persist the token and metadata by team ID, then redirect the administrator to a confirmation page.

The example below illustrates the code exchange using Spring `WebClient`. DTOs and secret storage should be adapted to your application architecture:

```java
MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("client_id", slackClientId);
form.add("client_secret", slackClientSecret);
form.add("code", authorizationCode);
form.add("redirect_uri", slackRedirectUri);

JsonNode oauthResult = webClient.post()
    .uri("https://slack.com/api/oauth.v2.access")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(form))
    .retrieve()
    .bodyToMono(JsonNode.class)
    .block();

if (oauthResult == null || !oauthResult.path("ok").asBoolean(false)) {
    throw new IllegalStateException("Slack OAuth installation failed");
}

String teamId = oauthResult.path("team").path("id").asText();
String botToken = oauthResult.path("access_token").asText();
String grantedScopes = oauthResult.path("scope").asText();

secretStore.put("slack/" + teamId + "/bot-token", botToken);
installationRepository.updateScopes(teamId, grantedScopes);
```

This code is an illustrative skeleton: add network error handling, timeouts, required field checks, transactional metadata updates, and secure secret persistence. Do not log `client_secret`, the authorization code, or the access token. In reactive applications, avoid calling `.block()` on an event loop; keep the processing in a reactive chain or execute it on an appropriate worker.

`state` prevents CSRF in the installation flow. The Redirect URL must match Slack's configuration. If the app uses PKCE where supported by the OAuth configuration, the backend must retain and send the corresponding `code_verifier` when exchanging the code.

## 5. Synchronizing Tokens and Deploying Changes Safely

After Slack grants permissions, the application must ensure running instances use the new credentials. Practices to apply:

- Store tokens by `team_id` or the corresponding installation key, along with bot user ID, scope list, installation timestamp, and active status.
- Place tokens in a secret manager; the business database should store only secret references and non-sensitive metadata.
- Update secrets atomically or with versioning so instances never read a partially written value.
- If tokens are cached in memory, emit a reload signal or restart required components after updating the secret.
- Do not delete the old credential before verifying the new credential has been stored and can be used by the application. Have a rollback procedure if installation or secret updates fail.
- With multiple workspaces, track outcomes separately per installation; do not mark the whole system as upgraded merely because one workspace succeeded.

When narrowing scopes, verify that legacy flows no longer call APIs requiring removed permissions. After re-authorizing, effective permissions must match the application's minimal needs. If the organization requires approval, represent the pending-approval state separately rather than treating it as installed.

## 6. Verifying Permissions After Reinstallation

Do not end the process immediately when Slack redirects back to the application. Run verification with the exact token and workspace that will run in production.

| Check | Expected result |
| --- | --- |
| Cross-check team ID and bot user ID | Token is linked to the right workspace and bot |
| Read scope list from OAuth result | Contains the scopes required by backend flows |
| Call `auth.test` with bot token | Token is valid and identifies the right workspace/bot |
| Send test message via `chat.postMessage` to a test channel | API succeeds; `channel` and `ts` are recorded |
| Send to a channel the bot has not joined | App handles `not_in_channel` or corresponding permission error; invite bot if it is a valid destination |
| Send via Incoming Webhook | URL is valid and message reaches the chosen channel |
| Send ephemeral message if used | API succeeds when user is a channel member |
| Check logs and secret store | No exposure of tokens, client secret, or webhook URLs |

`auth.test` confirms the token authenticates and returns identity details; it does not prove all required scopes were granted. Test every API the application actually uses. For production workspaces, you can test first using a clearly marked test message and a dedicated testing channel.

## 7. Common Errors During Re-authorization

| Error or symptom | Possible cause | Resolution |
| --- | --- | --- |
| `missing_scope` | Missing scope or added to the wrong token group | Identify token in request, add scope to the right group, and reinstall in the workspace |
| `not_in_channel` | Bot has not joined the target channel | Invite bot to channel; check channel permissions and routing rules |
| `invalid_auth` or `token_revoked` | Invalid or revoked token, or backend still using old credential | Check installation, update secret from OAuth response, and reload token |
| OAuth callback reports invalid state | Wrong, expired, or unassociated state for the install session | Reject callback; re-initiate OAuth flow with a fresh state |
| OAuth returns access error or requires approval | Workspace/organization policy restricts app installation | Escalate request to administrator and wait for approval |
| Webhook fails to send after reinstallation | Old URL invalid, webhook config not issued, or channel changed | Check `incoming_webhook` in install result, update secret and channel mapping |
| One workspace works, another reports missing permissions | Only one installation received the new scopes | Reinstall each workspace needing the change and store credentials separately by team ID |

Do not retry configuration errors such as missing scopes or revoked tokens indefinitely. Record the error code, team ID, API method, and event ID for traceability; strip tokens and sensitive data from logs.

## 8. Checklist Before Promoting Changes to Operations

- [ ] Identified the required APIs, token types, and minimal scopes.
- [ ] Scopes added or removed in the right Bot Token Scopes / User Token Scopes group.
- [ ] Workspace completed Reinstall and administrator approval if required.
- [ ] OAuth callback verified `state` and checked the `ok` response.
- [ ] Tokens, webhook URLs, and metadata stored securely per workspace.
- [ ] Backend instances loaded the new credentials.
- [ ] Required APIs tested with the exact token and channels.
- [ ] Logs contain no client secrets, access tokens, authorization codes, or webhook URLs.
- [ ] Each workspace in the rollout list has its own verified installation status.

When scopes change, reinstalling the app is the step that authorizes the workspace so the new configuration takes effect. The Java/Spring backend must verify the OAuth callback, synchronize tokens and metadata per workspace, and test the actual APIs. This workflow ensures the Slack system receives the exact permissions it needs while keeping credentials and access scope under control.

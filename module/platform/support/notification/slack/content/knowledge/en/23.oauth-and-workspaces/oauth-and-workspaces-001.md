# Distinguishing single-workspace apps from multi-workspace installations

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can send alerts to Slack using Incoming Webhooks, the Slack Web API, and the Slack Java SDK. A Slack app may be installed in only a single workspace managed by the same operations team, or installed across multiple workspaces to serve multiple customers/units. These two models differ primarily in the OAuth installation lifecycle, how credentials are stored, and how tokens are selected when sending.

With a single workspace, the application typically has one bot token configured via a secret manager and a known set of channel IDs. With multiple workspaces, you cannot use a single shared token everywhere: each installation creates its own credentials and workspace context. The backend must store each installation, determine the workspace of the route or event, and then retrieve the corresponding token and target destination.

## Workspace, Enterprise, and Slack app are distinct concepts

A Slack app is an application created in the Slack API. A workspace is the collaboration space where the app is installed. An organization can manage multiple workspaces; with Slack Enterprise Grid, workspaces can belong to the same Enterprise organization.

| Concept | Common identifier | Role in the application |
| --- | --- | --- |
| Slack app | App ID, Client ID | Defines app configuration, OAuth scopes, redirect URL, and signing secret |
| Workspace/team | `team_id` in `T...` format | Identifies the workspace to which an installation or route belongs |
| Enterprise organization | `enterprise_id` in `E...` format | Identifies an organization containing multiple workspaces or an org-level installation context |
| Conversation/channel | `channel_id` in `C...` format | Identifies where messages are posted in Slack |
| Bot user | `bot_user_id` in `U...` format | Identifies the bot user created for the installation |
| Installation | Installation record of the app and issued token | Binds the app to a specific workspace or Enterprise context |

Do not use workspace names or channel names as primary keys. Names can change, collide, or be insufficient to identify a tenant. Store Slack IDs alongside the internal tenant context and route key.

An app installed across multiple workspaces is still the same Slack app with the same Client ID. However, each workspace installation can have its own bot token, bot user, granted scopes, and webhook URL. Do not assume that workspace A's token can send messages to workspace B just because both have installed the same app.

## Single-workspace model

The single-workspace model fits internal bots serving only one organization or one workspace controlled by the same operations team. The deployment workflow is typically straightforward:

1. Create the Slack app and configure the required bot scopes.
2. Install the app into the target workspace.
3. Obtain the installation's bot token and store it in a secret manager.
4. Configure the team ID, channel IDs, and route keys per environment.
5. The application initializes `MethodsClient` from the configured token and sends messages to allowed channel IDs.

Example Spring configuration for a single workspace:

```yaml
notification:
  slack:
    team-id: ${SLACK_TEAM_ID}
    bot-token: ${SLACK_BOT_TOKEN}
    destinations:
      production-critical:
        channel-id: ${SLACK_PRODUCTION_CHANNEL_ID}
      staging-alerts:
        channel-id: ${SLACK_STAGING_CHANNEL_ID}
```

Tokens are injected from the environment or secret store; the YAML file contains only placeholders. When there are multiple environments such as dev/staging/prod, each environment can still use its own installation or separate credentials depending on operational policy. This remains a single-workspace-per-deployment model as long as each instance serves only one workspace.

Example client initialization:

```java
MethodsClient methods = Slack.getInstance().methods(properties.botToken());

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(route.channelId())
    .text(message));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

This is a simple approach when the token and routes are predetermined for one workspace. You must check `response.isOk()` and save `response.getTs()` if thread continuation is needed. The bot must still have the appropriate scopes and access to the target channel.

## When is a multi-workspace model needed?

A multi-workspace model is required when a service serves multiple tenants, and each tenant installs the same Slack app into their own workspace. For example, a multi-customer support platform wants to send alerts into each customer's own Slack workspace.

In this case, the application must:

- Provide an OAuth installation flow so each workspace's administrator can install the app.
- Store separate tokens and metadata for each installation.
- Bind the installation to an authenticated internal tenant.
- Select the installation based on the route or event context rather than using a default token.
- Store channel IDs per workspace and verify access permissions before sending.
- Handle uninstalls, token revocation, scope changes, and token rotation.

Overview diagram:

```text
             Slack app (single Client ID)
                       |
                 OAuth install flow
                       |
          +------------+------------+
          |            |            |
          v            v            v
      Workspace A  Workspace B  Workspace C
      install A    install B    install C
          |            |            |
      token A      token B      token C
          |            |            |
          +------------+------------+
                       |
               Installation store
                       |
          Route/tenant -> installation
                       |
               Slack sender service
                       |
          MethodsClient with matching token
                       |
          Channel ID in matching workspace
```

Each send must combine the matching installation and conversation pair. Selecting token B and sending to a channel ID in workspace A is a routing/authorization error, even if both workspaces have installed the same app.

## OAuth installation for multiple workspaces

For an app that needs to be installed across multiple workspaces, implement OAuth v2. The Slack app must configure exact redirect URLs, minimal bot scopes, and app distribution suitable for the target installers. If the app is used outside its initial development workspace, you must enable and complete the distribution/authorization steps according to Slack policies and organization administrators.

The installation flow typically includes:

1. An administrator or authorized installer clicks **Add to Slack** or an installation link provided by the application.
2. The backend generates a random, single-use `state` bound to the login session/tenant with a short expiration.
3. The browser is redirected to the Slack OAuth authorize URL with `client_id`, `scope`, `redirect_uri`, and `state`.
4. Slack displays the permission and workspace confirmation screen.
5. Slack redirects back to the redirect URL with the authorization `code` and `state`.
6. The backend compares the state, verifies it is unexpired/unused, and exchanges the code for a token via `oauth.v2.access`.
7. The backend reads the team/enterprise context, bot identity, scopes, and webhook information if granted.
8. The backend encrypts the credentials and persists the installation before marking it complete.

`state` protects against CSRF and binds the callback to the session that initiated the installation. Do not skip state verification just because the callback originates from a Slack hostname. Never place client secrets, bot tokens, or refresh tokens in URLs or the browser.

## Choosing minimal OAuth scopes

Scopes are declared in the Slack app and approved by the installer. Request only the permissions required for actual functionality:

| Need | Scope to consider | Notes |
| --- | --- | --- |
| Send messages as a bot | `chat:write` | The bot needs access to the target conversation |
| Send to public channels the bot has not joined | `chat:write.public` | Use only when truly necessary; does not replace permissions for private channels |
| Provision an Incoming Webhook | `incoming-webhook` | The OAuth response may return webhook details bound to the selected channel |
| Upload files | `files:write` | Additional read permissions are needed if the workflow must look up files |
| Read conversation metadata | Appropriate conversation read scope, e.g., `channels:read` or equivalent for the channel type | Read permissions depend on conversation type and token |
| Receive events | Event subscriptions and appropriate bot/user scopes | Requires configuring the request URL, verifying signatures, and subscribing to needed events |

Bot scopes and user scopes are two separate groups. Do not request user token scopes if the feature can run using a bot token. After adding new scopes, existing installations may need to re-authorize/reinstall so administrators can grant the new permissions. Simply changing the app configuration does not automatically update permissions on previously issued tokens.

## Exchanging the authorization code for an installation

After the callback, the backend calls the Slack OAuth v2 access endpoint with `client_id`, `client_secret`, `code`, and the registered `redirect_uri`. The response may include fields such as:

- `access_token` and `token_type` for the bot installation.
- `scope` reflecting the granted permissions.
- `bot_user_id` and app details.
- `team` with team ID/name when the installation is tied to a workspace.
- `enterprise` with enterprise ID/name when an Enterprise context is present.
- `is_enterprise_install` to identify an organization-level installation.
- `incoming_webhook` if the app requested and was granted an Incoming Webhook.
- Refresh token/expiry fields if token rotation is enabled.

Do not assume every response has a non-null `team.id`. With Enterprise Grid, an installation may have an enterprise context; store `enterprise_id`, `team_id` if present, and `is_enterprise_install` according to the actual response. Do not infer a workspace from the organization name or assign a default team ID.

Only mark an installation `ACTIVE` after verifying a successful response, determining the installation context, and securely persisting the credentials. If database persistence fails after OAuth issues a token, do not dump the token into logs to salvage the process; use a controlled retry/reinstallation workflow.

## Storing installations separately per workspace

Do not store a single global `SLACK_BOT_TOKEN` when one backend serves multiple workspaces. Instead, create an installation store with appropriate keys. Condensed example schema:

```sql
CREATE TABLE slack_installation (
    id UUID PRIMARY KEY,
    app_id VARCHAR(80) NOT NULL,
    tenant_id VARCHAR(120) NOT NULL,
    enterprise_id VARCHAR(80),
    team_id VARCHAR(80),
    is_enterprise_install BOOLEAN NOT NULL DEFAULT FALSE,
    bot_user_id VARCHAR(80),
    bot_access_token_ciphertext TEXT NOT NULL,
    refresh_token_ciphertext TEXT,
    token_expires_at TIMESTAMPTZ,
    granted_scopes TEXT NOT NULL,
    webhook_url_ciphertext TEXT,
    webhook_channel_id VARCHAR(80),
    status VARCHAR(30) NOT NULL,
    installed_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

In production implementations, define appropriate unique constraints for each installation type. For example, a workspace-scoped installation can be identified by `app_id + team_id`; an org-wide installation needs to be keyed by `app_id + enterprise_id + is_enterprise_install`. If the database allows nullable fields in unique indexes, design partial indexes or normalized keys to avoid multiple semantically identical records bypassing the constraint.

Credentials must be encrypted at rest, with encryption keys stored outside the database. Restrict access to the installation store by service role and tenant. Do not return tokens to admin APIs or frontend UIs; expose only non-sensitive metadata such as workspace name, team ID, scopes, and installation status when needed.

## Selecting the right installation and token when sending

A route should identify the tenant, installation context, and channel ID. The sender does not accept a token from the caller; the sender uses the route to query the installation store, decrypts the credential at a protected layer, and creates or retrieves the corresponding `MethodsClient`.

Example models and store interface:

```java
public record SlackInstallationKey(
    String appId,
    String enterpriseId,
    String teamId,
    boolean enterpriseInstall
) {}

public record SlackInstallation(
    SlackInstallationKey key,
    String botAccessToken,
    String botUserId,
    Set<String> grantedScopes
) {}

public interface SlackInstallationStore {
    Optional<SlackInstallation> findActive(SlackInstallationKey key);
}
```

Example sender selecting a client from a verified route:

```java
public String send(SlackRoute route, String text) throws IOException, SlackApiException {
    SlackInstallation installation = installationStore
        .findActive(route.installationKey())
        .orElseThrow(() -> new SlackInstallationMissingException(route.teamId()));

    MethodsClient methods = Slack.getInstance().methods(installation.botAccessToken());

    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(route.channelId())
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

The records/store in the example are internal models. `SlackRoute` must come from a route store that has already verified tenant permissions; do not allow external requests to supply `teamId`, `channelId`, or an installation key and use them directly. Inspect `grantedScopes` for diagnostics and still handle actual Slack API errors, since granted scopes do not guarantee the bot has been invited to every channel.

To reduce client creation overhead, you can cache `MethodsClient` by installation ID or credential version. When a token is refreshed, revoked, or replaced, invalidate the corresponding cache entry. Do not use the bot token as a loggable cache key; if a fingerprint is needed, use an internal ID or an irreversible hash.

## Routing by tenant and workspace

A multi-tenant system should have a mapping layer:

```text
tenant_id
   |
   v
Slack route key (e.g., production-critical)
   |
   v
installation_id / enterprise context
   |
   v
team_id + channel_id
   |
   v
MethodsClient of the corresponding installation
```

Example route table:

| Tenant | Route key | Team ID | Channel ID |
| --- | --- | --- | --- |
| `tenant-a` | `production-critical` | `T_A` | `C_A_ALERTS` |
| `tenant-b` | `production-critical` | `T_B` | `C_B_ALERTS` |

Route keys may be identical across tenants, but installations and channel IDs must remain isolated. Never query a route solely by `route_key` without tenant context. When receiving events from Slack, verify the request signature first, then use the team/enterprise context from the verified payload to look up the installation and tenant mapping.

With Enterprise Grid, distinguish between workspace-scoped installations and org-wide installations. An org-wide installation does not mean every channel is automatically a valid target; you must still identify the conversation ID, verify permissions, and enforce organization policies. Do not force a fake `team_id` onto an installation with `is_enterprise_install=true` if Slack does not return a specific team.

## Incoming Webhooks in a multi-workspace model

If the OAuth response includes `incoming_webhook`, this information typically contains the webhook URL, channel ID/name, and configuration URL. The webhook URL is issued for the installation and channel selected during installation. Store the encrypted URL alongside the installation/route; do not use a single shared webhook URL across all workspaces.

```text
Installation A -> webhook URL A -> channel A
Installation B -> webhook URL B -> channel B
Installation C -> webhook URL C -> channel C
```

Incoming Webhooks fit a fixed destination per installation. If a tenant needs multiple channels, you may need to configure multiple webhooks/routes according to the supported Slack app workflow or switch to the Web API to select channel IDs dynamically. Do not assume a `channel` payload field can override the webhook's destination.

A webhook URL is a secret capable of posting messages to the linked channel. Do not expose the URL in logs, frontends, metrics, exceptions, or plaintext databases. When an app is uninstalled or a webhook is revoked, disable the corresponding route and require reinstallation/re-provisioning through the proper workflow.

## Installation lifecycle: install, scope updates, uninstall

Installations are not immutable data. Administrators can uninstall the app, change permissions, or reinstall the app. The system must handle lifecycle events:

| Event | Required application action |
| --- | --- |
| Initial install | Create an installation record; store encrypted token, scopes, and workspace context |
| Reinstall / additional scopes granted | Update the existing installation or create a new revision; refresh client and route caches |
| App uninstalled from workspace | Mark the installation inactive/uninstalled, disable routes, and stop sending |
| Token revoked / invalid | Mark credentials invalid, stop continuous retries, and require re-OAuth |
| Channel renamed | Update name metadata; keep the channel ID if the conversation has not changed |
| Bot removed from channel | Keep the installation, but flag the route as needing membership verification |
| Tenant disconnected | Disable mappings and apply credential retention/deletion policies |

You can receive the `app_uninstalled` event if the app registers the appropriate subscription, while also handling authentication errors such as `token_revoked` or `invalid_auth` from the Web API. Events are not the sole source of truth: maintain reconciliation workflows and administrative actions to handle missed events.

When an app is reinstalled, do not continue using the old token under the assumption it is still valid. Store the new token, new scopes, bot identity, and new webhook URL if present; update the installation status and cache atomically by version.

## Token rotation and credential lifecycle management

If a Slack app enables token rotation, access tokens expire and must be refreshed using `expires_in` and the refresh token issued by Slack. Store the expiration timestamp and encrypted refresh token, and update the new tokens atomically so multiple workers do not refresh the same credential concurrently, causing overwrites or reuse of an already-rotated refresh token.

General refresh workflow:

1. Before the access token expires, a worker claims the refresh lock for the installation.
2. Call the OAuth token endpoint using the Slack-supported refresh flow.
3. Validate the response and store the new access token, new refresh token, and expiration.
4. Increment the credential version and invalidate the `MethodsClient` cache.
5. If refresh fails because the token was revoked, mark the installation as requiring re-OAuth; do not retry indefinitely.

Do not assume every installation has rotation enabled or that all tokens share the same expiration. Rely on the actual response and Slack app configuration. Never log old or new tokens and never send refresh tokens to clients. If the system uses non-rotating tokens, it still needs to handle revocation, reinstallation, and policy-based secret rotation.

## OAuth security and tenant isolation

With multiple workspaces, the OAuth callback is a critical security boundary. You must:

- Use HTTPS for the authorize callback and an exact registered redirect URL.
- Generate a random, single-use, short-lived `state` bound to the session/tenant initiating the installation.
- Never trust `team_id` or `enterprise_id` submitted by the browser; obtain them from the verified OAuth response or signature-verified events.
- Keep `client_secret`, bot tokens, refresh tokens, signing secrets, and webhook URLs in a secret manager/encrypted store.
- Verify that the installing user has permission to link a Slack workspace to the selected internal tenant.
- Never allow one tenant to access another tenant's installations, channels, or tokens.
- Delete or disable credentials when a tenant disconnects, according to retention policy.

The app's signing secret is used to verify requests from Slack; it does not replace the bot token and does not identify the installation. After verifying the signature, use the context in the payload to select the installation. Do not use a different signing secret per workspace if the workspaces install the same Slack app; the signing secret belongs to the app, while the bot token belongs to the installation.

## Common mistakes when moving from single-workspace to multi-workspace

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a global bot token for all tenants | Sends to the wrong workspace or fails permissions | Store tokens per installation and resolve by tenant/team |
| Storing only `team_name` | Cannot uniquely identify workspaces when names change/collide | Use `team_id` and enterprise context |
| Using channel name instead of channel ID | Routes break on rename or duplicate names | Store `channel_id` and keep name as metadata |
| Selecting a token from a client-supplied team ID | May access the wrong tenant | Verify tenant/route first, then resolve the internal installation |
| Ignoring `is_enterprise_install` | Cannot distinguish workspace installs from org installs | Store enterprise/team context accurately from the OAuth response |
| Sharing a single webhook URL | Tenants may receive wrong alerts or leak secrets | Store separate webhooks per installation/route |
| Adding scopes without reinstalling | Old tokens still lack permissions | Require re-authorize/reinstall to grant new scopes |
| Not handling uninstall/revoke | Sender keeps using dead credentials | Disable the installation and require re-OAuth |
| Non-atomic token refresh | Multiple workers overwrite new tokens | Use a lease/version and update the token pair in one transaction |
| Client cache not invalidated | Sender keeps using stale credentials | Cache by installation ID and credential version |

## Testing single- and multi-workspace models

Tests must prove that routes always select the right installation and never leak data across tenants:

| Scenario | Expected result |
| --- | --- |
| Single workspace with configured bot token | Sender uses the configured client and channel ID |
| Install app in workspace A | Creates a dedicated installation record for A |
| Install same app in workspace B | Creates a dedicated installation record for B with token/context B |
| Tenant A sends an alert | Selects token A and channel ID A |
| Tenant B sends an alert | Selects token B and channel ID B |
| Route A references channel B | Validation/route resolver rejects it |
| OAuth callback with invalid or expired state | Rejects callback and stores no token |
| OAuth response is an enterprise install | Stores enterprise context and `is_enterprise_install` flag accurately |
| App uninstalled from workspace A | Installation A becomes inactive; B continues working |
| Token A is revoked | Blocks sending for A and requires re-OAuth; B is unaffected |
| Additional scopes granted after reinstall | Updates granted scopes and client version |
| Token rotation enabled | Refresh is locked; new tokens are saved atomically |
| Webhook URL for A is revoked | Only webhook route A is disabled |
| Event from workspace A | Verifies signature, then maps to installation/tenant A |

Unit tests should mock the installation store and verify that the sender never uses another tenant's token. OAuth integration tests should use test workspaces and verify installation, callback, scopes, token storage, and uninstallation. Never use production tokens in tests or fixtures.

## Implementation principles

- Use a single configured bot token only when the deployment truly serves a single workspace/installation.
- Use OAuth v2 and an installation store when the same app serves multiple workspaces or tenants.
- Store `team_id`, `enterprise_id`, `is_enterprise_install`, bot identity, and scopes separately based on the actual response.
- Each route combines tenant, installation context, and channel ID; do not use channel names as keys.
- Resolve tokens server-side from the installation store; never accept arbitrary tokens or workspace contexts from clients.
- Encrypt bot tokens, refresh tokens, and Incoming Webhook URLs; never log them or return them to the frontend.
- Handle reinstalls, scope changes, app uninstalls, token revocations, and token rotation.
- For Incoming Webhooks, store URLs per installation/destination; for the Web API, select channel IDs through verified routes.
- Test tenant isolation, OAuth callbacks, enterprise installs, and credential refreshes.

The single-workspace model is simple because the application can use a preconfigured installation. The multi-workspace model requires OAuth and an installation store so each tenant has its own credentials, workspace context, and routes. When Java/Spring selects the right installation before every send, the application can scale from an internal bot to a multi-workspace service while maintaining clear security and routing boundaries.

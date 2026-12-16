# Storing installations by workspace or enterprise and installation context

## Installation is the authorization context of a Slack app

A Slack app can be installed in a single workspace, multiple workspaces, or across an entire Enterprise Grid organization. Each installation creates a distinct authorization context: which app is installed, where it is installed, who performed the installation, which bot/user identity was granted, and which credentials are permitted.

For a Java/Spring notification application, you should not store a single bot token in configuration and reuse it across all workspaces. The sender must look up the installation matching the event and Slack destination. Selecting the wrong token can send requests to the wrong workspace, fail to see the channel, or act under an unintended identity.

Three types of identifiers must be distinguished:

- **Workspace ID (`team_id`):** identifies a specific workspace, such as a Support team's workspace.
- **Enterprise ID (`enterprise_id`):** identifies an Enterprise Grid organization that may contain multiple workspaces.
- **Installation context:** indicates whether the app is installed at the workspace level or enterprise level, typically expressed via `is_enterprise_install` alongside the corresponding IDs.

An enterprise can have multiple workspaces. Therefore, storing each installation solely by `enterprise_id` loses the distinction between workspace installs. Conversely, storing only `team_id` cannot fully represent enterprise-level installations when the response is not tied to a single workspace.

```mermaid
flowchart TD
    A[Slack app installed] --> B{Installation context}
    B -->|Workspace install| C[team_id + app_id]
    B -->|Enterprise install| D[enterprise_id + app_id]
    C --> E[Installation Store]
    D --> E
    E --> F[Credential reference and scopes]
    G[Event or delivery] --> H[Read team_id / enterprise_id / app_id]
    H --> I[Resolver selects matching installation]
    I --> J[Slack Web API or Webhook]
```

For the `SUPPORT_NOTIFICATION_SLACK` module, the installation store is the source of truth for resolving tokens, bot identity, and permissions by workspace/enterprise before sending alerts.

## Distinguishing workspace installations and enterprise installations

### Single-workspace installation

A workspace installation is tied to a specific Slack workspace. The OAuth response typically includes `team` information with the workspace ID and name. `team.id` is the stable identifier to persist; the workspace name is display metadata only and can change.

An enterprise may have multiple separate workspace installations. For example, an organization has `T_SUPPORT`, `T_ENGINEERING`, and `T_OPERATIONS`; each workspace can install the same Slack app while receiving its own credentials, bot memberships, and destination configurations.

In this model, the primary lookup key is the app ID combined with the workspace ID and installation type. Do not use the workspace name as a key, and do not assume workspace A's token can post to a channel belonging to workspace B.

### Enterprise Grid-level installation

Slack supports installing apps at the enterprise level for Enterprise Grid organizations, depending on app capabilities and organization administration workflows. The OAuth v2 response can provide `enterprise` and the `is_enterprise_install` flag; in some enterprise-level installation contexts, `team` information may not be bound to a specific workspace.

Therefore, store `enterprise_id` and `is_enterprise_install` explicitly. Do not infer an enterprise installation merely from the presence of an `enterprise` object in the response, because an individual workspace can also belong to an enterprise. Nor should you assume every enterprise installation can call every API across every workspace: each method still has its own scope rules, conversation visibility, membership, and enterprise-install support rules.

### An organization can have both installation types

In practice, the same Slack app can be installed in several individual workspaces while also being managed under an enterprise model. If the store keeps only one record per `enterprise_id`, one installation can overwrite another. If the resolver blindly prefers an enterprise token without checking workspace context, the application may select the wrong credential.

Store the installation type as part of the identity and clearly define the token selection policy. For example, a delivery targeting a channel in `T_SUPPORT` may require the workspace installation for `T_SUPPORT`; a workflow designed for an enterprise-wide installation may select the corresponding enterprise record. Do not automatically fall back between the two types without verifying the API method and required permissions.

## Fields to store from the OAuth v2 response

After an administrator completes OAuth, Slack returns installation data and tokens. The exact structure depends on installation type and granted scopes, but commonly handled fields include:

| Field from OAuth response | Meaning | Recommended storage |
|---|---|---|
| `app_id` | Authorized Slack app | Store to partition installations |
| `team.id` | Workspace ID if the response is workspace-scoped | Store as ID; may be null in enterprise install contexts |
| `team.name` | Workspace name | Display metadata, can be re-synced |
| `enterprise.id` | Enterprise Grid ID if present | Store separately; do not substitute for `team_id` |
| `enterprise.name` | Organization name | Display metadata |
| `is_enterprise_install` | Indicates whether the app is installed at the enterprise level | Store explicitly as boolean |
| `authed_user.id` | Slack user who authorized/installed the app | Store actor ID if business needs audit |
| `authed_user.access_token` | User token if returned by the flow/scopes | Store separately, encrypted, and use only when user context is needed |
| `access_token` | Installation token, typically a bot token when bot scopes exist | Never store in plaintext; put in secret store |
| `scope` | Granted scopes | Store as a normalized list for per-method permission checks |
| `bot_user_id` | Bot user ID of the installation | Store for auditing and diagnostics |
| `incoming_webhook.url` | Webhook URL issued if returned by the flow | Treat as secret; store in secret store |
| `incoming_webhook.channel_id` | Channel bound to the webhook | Store target ID alongside installation |
| `incoming_webhook.configuration_url` | Webhook configuration URL if present | Protect and show only to appropriate admins |

Not every flow returns all of the fields above. Store only fields actually present in the response and relevant to the domain; do not fabricate dummy values for missing fields.

### Bot tokens and user tokens are distinct credentials

A bot token represents the app's bot and is typically used for `chat.postMessage`, message management, and operations permitted by bot scopes. A user token represents the authorizing user and should only be used when the business logic genuinely requires user context.

Do not place bot tokens and user tokens into the same `access_token` column without a credential type. If storing both, separate them by principal type, scopes, expiration, and secret reference. The resolver must know whether the method being called requires bot identity or user identity.

Do not use `authed_user.id` to assume all bot actions execute under that user's identity. The installer user and the bot user are two different actors.

## Designing the Installation Store schema

A relational schema should keep installation metadata and secret references separate. For example:

```sql
CREATE TABLE slack_installation (
    id                    UUID PRIMARY KEY,
    app_id                VARCHAR(64) NOT NULL,
    installation_type     VARCHAR(24) NOT NULL,
    team_id               VARCHAR(64),
    team_name             VARCHAR(255),
    enterprise_id         VARCHAR(64),
    enterprise_name       VARCHAR(255),
    is_enterprise_install BOOLEAN NOT NULL,
    bot_user_id           VARCHAR(64),
    installer_user_id     VARCHAR(64),
    bot_token_ref         VARCHAR(255),
    user_token_ref        VARCHAR(255),
    webhook_secret_ref    VARCHAR(255),
    granted_scopes        TEXT,
    installation_status   VARCHAR(24) NOT NULL,
    installed_at          TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL,
    revoked_at            TIMESTAMP
);
```

This is an illustrative schema; UUID types, scope list storage, and timestamps should be adapted to your database. `installation_type` should have explicit values such as `WORKSPACE` or `ENTERPRISE`; validate consistency across this type, `is_enterprise_install`, `team_id`, and `enterprise_id`.

Data rules to enforce:

- A workspace installation must have `team_id`.
- An enterprise installation must have `enterprise_id` and `is_enterprise_install = true`; `team_id` may be null if no specific workspace is present in the response.
- `app_id` must always be stored to avoid mixing installations from multiple Slack apps.
- `installer_user_id` is for auditing, not the key for resolving the bot token.
- Tokens should only be stored as `*_token_ref`; actual secret values reside in a secret manager or vault.
- `granted_scopes` should be normalized into a list to check scopes per method.
- Statuses such as `ACTIVE`, `REVOKED`, `PENDING_REAUTH`, or equivalent prevent the resolver from using revoked installations.

### Unique keys and avoiding installation overwrites

You can use two separate unique key sets:

```sql
CREATE UNIQUE INDEX uq_slack_workspace_install
ON slack_installation (app_id, team_id, installation_type)
WHERE installation_type = 'WORKSPACE';

CREATE UNIQUE INDEX uq_slack_enterprise_install
ON slack_installation (app_id, enterprise_id, installation_type)
WHERE installation_type = 'ENTERPRISE';
```

This example uses partial index syntax in PostgreSQL. For other databases, implement equivalent unique constraints. Do not create a unique constraint solely on `enterprise_id`, because an enterprise can have multiple workspace installations and an app can be installed in multiple contexts.

If an organization allows multiple installations of the same type within a workspace (for example, multiple app IDs or multiple tenant mappings), include the appropriate scope in the key. Do not force all organizations into a single key when the domain allows multiple independent installations.

### Separating tokens from metadata

The application database only needs to hold references to secrets, such as `vault://slack/prod/app-A/team-T_SUPPORT/bot-token`. The secret manager must enforce read access controls, auditing, and encryption. Do not use reference names that contain tokens, webhook URLs, or personal data.

If token rotation is enabled, store additional metadata such as `token_expires_at`, `refresh_token_ref`, and the last refresh timestamp in a separate credential table. Refresh tokens are also secrets; never store them in plaintext in the installation table.

## OAuth v2 flow and persisting the installation

A typical installation flow includes the following steps:

1. The administrator chooses to install the app into a workspace or enterprise according to granted permissions.
2. The application generates a random `state`, binds it to the browser session or temporary OAuth transaction, and stores an expiration.
3. The browser is redirected to the Slack OAuth authorization URL with `client_id`, `redirect_uri`, appropriate scopes, and `state`.
4. The administrator reviews and approves the requested Slack permissions.
5. Slack redirects back to the callback with the authorization `code` and `state`.
6. The backend validates `state`, then exchanges the code for tokens via `oauth.v2.access` on the server side.
7. The backend verifies the response belongs to the expected `app_id` and reads `team`, `enterprise`, `is_enterprise_install`, bot/user identity, and granted scopes.
8. Credentials are written to the secret manager; installation metadata is inserted or updated in the database.
9. Audit the installation event and mark the installation `ACTIVE` only after saving succeeds.

Do not trust `team_id`, `enterprise_id`, or scopes sent by the browser as authoritative data. Obtain these values from the OAuth response after a successful code exchange and verify they match the expected app/flow.

### `state` for CSRF protection on the OAuth callback

`state` must be sufficiently random, single-use, and bound to a server-side OAuth transaction. When the callback arrives, compare the received state against the stored value, check expiration, and mark it consumed before proceeding. Do not merely check that the `state` query parameter exists.

Never put the Signing Secret, bot token, user token, or confidential information into `state`. `state` is a correlation/CSRF token for the flow, not a credential transport mechanism.

### Update the installation only after verifying the response

Do not mark an installation `ACTIVE` as soon as the user returns to the callback. The authorization code may be expired, reused, or fail during token exchange. Update it only after `oauth.v2.access` succeeds and secrets have been securely stored.

If writing to the secret manager succeeds but the database update fails, you need a recovery process to avoid orphaned credentials. If the database writes first and the secret manager fails, the installation must remain in an inactive state and must not be selected by the resolver.

## Selecting the right installation for each event or delivery

In a multi-workspace system, the resolver needs explicit context from the event or delivery record. Commonly needed attributes include:

- `api_app_id`: the Slack app receiving the event or configured for the integration.
- `team_id`: workspace context if the event belongs to a specific workspace.
- `enterprise_id`: enterprise context if present.
- `is_enterprise_install`: enterprise-level installation context when provided by the payload or installation metadata.
- `destination_key` and `channel_id`: the configured business destination.
- Principal type: bot or user token, depending on the operation.

Resolver rules should be explicit:

1. Verify the event's app ID and workspace/enterprise match the configured integration.
2. If the delivery requires a specific workspace installation, look up by `app_id + team_id + WORKSPACE`.
3. If the delivery is configured to use an enterprise installation, look up by `app_id + enterprise_id + ENTERPRISE`.
4. Fall back from a workspace installation to an enterprise installation only if application policy allows it, the API method supports it, and actual permissions have been verified.
5. Verify the installation is still `ACTIVE`, the token reference exists, and required scopes are granted.
6. Verify the target channel belongs to the appropriate workspace context and the bot has necessary membership/permissions.
7. If no valid installation is found, transition the delivery to a state requiring configuration attention; do not pick a default token from another workspace.

Do not pick the "latest" or "first found" record when multiple installations match. Selection rules must be based on tenant, app ID, installation type, and approved destinations.

### Resolver example in Java

```java
public record SlackInstallContext(
    String appId,
    String teamId,
    String enterpriseId,
    boolean enterpriseInstall
) {}

public enum InstallationType {
    WORKSPACE,
    ENTERPRISE
}

public Installation resolve(
        SlackInstallContext context,
        InstallationPolicy policy) {

    if (context.teamId() != null && policy.requiresWorkspaceInstall()) {
        return repository.findActiveWorkspaceInstall(
                context.appId(), context.teamId())
            .orElseThrow(() -> new InstallationNotFoundException(
                "No active workspace installation"));
    }

    if (context.enterpriseId() != null
            && policy.allowsEnterpriseInstall()
            && context.enterpriseInstall()) {
        return repository.findActiveEnterpriseInstall(
                context.appId(), context.enterpriseId())
            .orElseThrow(() -> new InstallationNotFoundException(
                "No active enterprise installation"));
    }

    throw new InstallationNotFoundException("No permitted installation context");
}
```

This is an illustrative example, not a default rule for every Slack API method. In real implementations, enterprise context can come from either the installation record or the event envelope; distinguish between "an event belongs to a workspace inside an enterprise" and "the app is installed at the enterprise level." These two are not synonymous. `InstallationPolicy` should be determined by the destination and method, not decided by an untrusted payload.

### Event context and delivery context can differ

An event received from workspace `T_SUPPORT` may trigger an alert sent to a channel in workspace `T_ONCALL`. In that case, the selected token must be based on the configured destination, not defaulted to the event source's installation.

Store separately:

- Source workspace/enterprise of the event.
- Destination workspace/enterprise.
- Installation used for sending.
- Target channel ID.

Separating contexts aids auditing and prevents misrouting when a single app receives events from multiple workspaces but routes notifications to different support teams.

## Integrating with Slack Bolt or a custom installation store

Slack Bolt supports installation storage via an installation store abstraction. If using Bolt for Java, implement or configure the store matching the exact pinned library version's abstraction so OAuth callbacks persist installations and event handlers look up the appropriate installation.

If building a custom store with Spring Data/JPA, keep the following operations in clear service methods:

- `saveInstallation`: writes metadata and secret references after successful OAuth.
- `findWorkspaceInstallation`: looks up by app ID and team ID.
- `findEnterpriseInstallation`: looks up by app ID and enterprise ID.
- `findInstallationForContext`: applies workspace/enterprise selection policy.
- `markRevoked`: disables the installation upon receiving uninstall/revoke signals.
- `updateCredentialReference`: replaces the secret reference after token rotation or reauthorization.

Do not let business services query the installation table directly and pick a token by taking the first row. Every credential lookup should go through the resolver so policies, scope checks, and auditing are applied consistently.

## Token rotation, reauthorization, and revoking installations

Installations are not immutable data. Admins can uninstall the app, revoke tokens, change scopes, or reinstall the app. The system must update statuses to prevent using stale credentials.

### Token rotation

If the Slack app enables token rotation, access tokens expire and must be refreshed via Slack's OAuth mechanism. Store `expires_at`, the refresh token reference, and refresh status. Refreshes must be synchronized so multiple workers do not race using the same refresh token; update the new credentials atomically after a successful refresh.

Do not assume all bot tokens share the same lifetime or that every installation has token rotation enabled. Rely on OAuth response metadata and actual app configuration.

### Reauthorization and scope changes

When adding scopes, administrators may need to re-authorize or reinstall the app to grant the new permissions. After the callback, update scopes from the new response and replace the credential reference if the token changed. Do not blindly append new scopes to the old list if Slack has not actually granted those permissions.

If a token fails with `invalid_auth`, `token_revoked`, or an equivalent error, mark the installation as needing reauthorization and stop infinite retries. Operational alerts should identify the workspace/enterprise and app ID without exposing the token.

### App uninstallation or permission revocation

When receiving an uninstall event or corresponding revocation signal, mark the installation `REVOKED`, disable credential references, and prevent the resolver from selecting it. Handle secrets in the vault according to deletion/retention policies; do not merely delete the database record while leaving credentials active without control.

Pending deliveries must be re-evaluated. Do not automatically switch them to another workspace's token; require an admin to reinstall the app or approve a different destination.

## Securing installations and multi-tenant data

The installation store holds data that can grant capabilities across Slack workspaces. Protect it as a credential and authorization metadata vault.

Principles:

- Encrypt bot tokens, user tokens, refresh tokens, and webhook URLs in a secret manager.
- Store only secret references in the application database.
- Enforce access control by service identity; admin UIs must never display plaintext secrets.
- Audit OAuth installs, reauthorizations, scope changes, token refreshes, and revocations.
- Verify `app_id`, `team_id`, `enterprise_id`, and installation type before sending.
- Never allow one tenant mapping to access another tenant's installation.
- Never log access tokens, refresh tokens, webhook URLs, or authorization headers.
- Restrict administrative installation endpoints; OAuth callbacks must verify state and a fixed redirect URI.
- Maintain secure backup/restore procedures for metadata and secret reference recovery workflows.

Workspace IDs and Enterprise IDs are not tokens, but they are still internal identifiers. Do not put them into high-cardinality logs/metrics unnecessarily. If support tracing is needed, use normalized IDs or correlation IDs.

## Testing the Installation Store and token selection

Unit and integration tests must verify both storage and the resolver, especially when multiple workspaces belong to the same enterprise.

| Scenario | Expected result |
|---|---|
| OAuth installs app in workspace A | Stores `app_id`, `team_id=A`, type `WORKSPACE`, and corresponding secret reference |
| Same app installed in workspace B | Creates a separate record without overwriting workspace A |
| App installed at enterprise level | Stores `enterprise_id`, `is_enterprise_install=true`, and context from response |
| Enterprise has multiple workspaces | Each workspace installation remains distinct; enterprise ID is not used as a single unique key for all |
| Same enterprise has both workspace install and enterprise install | Resolver selects according to policy, not arbitrarily |
| OAuth response lacks `team` in enterprise context | Stores valid enterprise install if response has required data; does not fabricate a team ID |
| Mismatched `team_id` and `enterprise_id` context | Rejects or routes to configuration verification handling |
| Workspace A's token requested for channel B | Blocked before calling Slack on workspace mismatch |
| Both bot token and user token exist | Resolver selects the right principal type per method/policy |
| Insufficient scopes | Does not mark installation as authorized; requires reauthorization or scope fix |
| Token rotation succeeds | Updates secret reference and expiry safely without logging tokens |
| App uninstalled/revoked | Installation transitions to `REVOKED`; resolver does not return that credential |
| OAuth callback with invalid/expired state | Rejects callback and stores no installation |
| Secret manager write succeeds but DB fails | Orphaned credential recovery runs; installation is not falsely marked ACTIVE |

For integration tests, use a dedicated staging Slack app and workspaces. Verify actual OAuth v2 responses for both workspace installs and enterprise installs if the organization uses Enterprise Grid. Do not assume every field is always present in the same way across all installation types.

## Pre-release checklist

- [ ] Installations are explicitly classified as `WORKSPACE` or `ENTERPRISE`.
- [ ] `app_id`, `team_id`, `enterprise_id`, and `is_enterprise_install` are stored from the actual response.
- [ ] Workspace installations are keyed by workspace; enterprise installations are keyed by enterprise.
- [ ] `enterprise_id` alone is not used as a unique key for all installations.
- [ ] Bot tokens, user tokens, refresh tokens, and webhook URLs are typed separately and stored in a secret manager.
- [ ] The database stores only secret references, no plaintext credentials.
- [ ] OAuth `state` is random, single-use, time-limited, and verified in the callback.
- [ ] Installations become ACTIVE only after OAuth exchange and secret storage succeed.
- [ ] Resolver takes app/workspace/enterprise context and enforces an explicit policy.
- [ ] No fallback to another installation unless the method and permissions are verified.
- [ ] Scopes, membership, destination, and installation status are checked before sending.
- [ ] Token rotation, reauthorization, and uninstall/revoke workflows are implemented.
- [ ] Deliveries store event source context and destination context separately.
- [ ] Installs, scope changes, refreshes, and revocations are audited.
- [ ] Multi-workspace setups within the same enterprise and mismatch scenarios are tested.

## Conclusion

The installation store must preserve the exact context in which a Slack app was installed: workspace installations bind to `team_id`, while enterprise installations bind to `enterprise_id` and `is_enterprise_install`. An enterprise can contain multiple workspaces, so never use the enterprise ID as the sole unique key for every record. After OAuth v2, persist the app/workspace/enterprise identity, bot/user identity, and scopes; place tokens and webhook URLs into a secret manager and keep only references in the database. When sending notifications, the resolver must choose the installation by app, destination, and explicit policy, checking status, scopes, and membership before calling the API. This design enables Java/Spring applications to support multiple workspaces or Enterprise Grid without mixing credentials, permissions, or destinations.

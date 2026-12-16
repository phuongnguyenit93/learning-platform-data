# Selecting the right bot token, webhook, and destination per installation

A Slack app can be installed in multiple workspaces, and each workspace can choose different channels to receive notifications. In that setup, a Java/Spring application must resolve the right installation before retrieving credentials and routing messages. Sharing a single bot token or Incoming Webhook URL across all workspaces can send messages to the wrong tenant, trigger permission denials, or leak data across customers.

Treat every Slack app installation as an installation with its own identity and credentials. Store `team_id`, `enterprise_id` when present, the bot token, the webhook URL if the installation grants one, scopes, and installation status in a secure data store. When sending, resolve the installation from the event's tenant/workspace, then resolve the recipient key to a channel ID or webhook belonging to that exact installation. Never select credentials by channel name or from a global default token.

```mermaid
flowchart TD
    A[Business event] --> B[Resolve tenant/workspace context]
    B --> C[Find active Slack installation]
    C --> D{Credential available?}
    D -->|No| E[Hold / report installation missing]
    D -->|Yes| F[Resolve recipient key]
    F --> G{Transport policy}
    G -->|Web API| H[Use installation bot token]
    G -->|Incoming Webhook| I[Use installation webhook URL]
    H --> J[Send to validated channel ID]
    I --> K[Send to configured webhook destination]
    J --> L[Store delivery result]
    K --> L
```

## 1. Installation as the credential and routing boundary

A Slack app is the integration definition; an installation is a specific instance of the app installed into a workspace or enterprise context. One app can have many independent installations. Each installation can have its own bot user, tokens, scopes, and destination configuration.

For example, a SaaS platform serving three customers:

| Customer | Slack workspace | Alert channel | Credential |
|---|---|---|---|
| Company A | `T_A` | `C_A_SUPPORT` | Installation A's bot token |
| Company B | `T_B` | `C_B_SUPPORT` | Installation B's bot token |
| Company C | `T_C` | `C_C_SUPPORT` | Installation C's webhook URL or bot token C |

An event from customer B must be sent using installation B. Never take channel `C_B_SUPPORT` and use A's token just because token A happens to be available in configuration. A channel ID only makes sense within its corresponding workspace; credentials and destinations must be validated as a pair.

An installation record should represent the exact scope in which Slack installed the app. For regular workspaces, `team_id` is the key identifier. For Slack Enterprise Grid, also store `enterprise_id` and specific team/workspace details when present. An enterprise-level installation does not mean every channel in every team can be routed arbitrarily; you still must verify the target team/channel and corresponding access permissions.

## 2. Distinguishing bot tokens, user tokens, and Incoming Webhooks

The three credential types serve different purposes and carry different permissions:

| Credential | Characteristics | When to use |
|---|---|---|
| Bot token (`xoxb-...`) | Represents the app's bot in the installation; permissions depend on bot scopes and membership | Sending messages, updating messages, reading data the bot is permitted to access |
| User token (`xoxp-...`) | Represents an authorizing user; scope and lifecycle are tied to user authorization | Only when the feature genuinely needs to act on behalf of a user |
| Incoming Webhook URL | Secret URL issued for the installation and selected channel | One-way messaging to the configured webhook destination |

For notification systems, a bot token is usually the right choice for the Web API because actions execute under the bot identity and can call methods such as `chat.postMessage`, `chat.update`, or `chat.getPermalink` according to granted scopes. User tokens should only be used when there is an explicit requirement for user identity or user permissions; never use a user token to bypass bot membership restrictions.

Incoming Webhooks fit one-way delivery flows. The webhook URL is bound to a single destination chosen during installation. Webhooks do not replace bot tokens for operations that need message lifecycle management, channel queries, or multiple Web API methods.

Do not infer credential types solely from prefixes displayed in logs. Store an explicit `credential_type`/`transport` in the installation record and keep secret values in a secret store.

## 3. OAuth flow for installing a Slack app

For multi-workspace applications, OAuth is the process that creates or updates an installation. The OAuth v2 flow typically includes:

1. A workspace administrator initiates Slack app installation.
2. The application generates an authorize URL with `client_id`, redirect URI, required bot scopes, and a random `state` parameter.
3. Slack directs the user to the permission consent screen.
4. After approval, Slack redirects back to the application's callback with an authorization `code` and `state`.
5. The backend verifies `state`, then exchanges the code via `oauth.v2.access`.
6. The backend reads installation metadata and credentials from the response.
7. The backend securely saves the installation and destination configuration.
8. The application marks the installation active after data is committed.

`state` protects against CSRF and must be bound to the installation session started by the application. Use an unpredictable, short-lived value accepted only once. Never trust a `team_id` or workspace submitted from the browser as proof of installation; take installation details from the verified OAuth response.

Condensed authorize URL example:

```text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,channels:read
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_ONE_TIME_STATE
```

The scopes in the example are illustrative. Choose the minimal scopes required for actual features; if using Incoming Webhooks, request the `incoming-webhook` scope under the supported Slack installation flow. Do not request message-reading or workspace-admin permissions if the app only sends alerts.

## 4. Reading the OAuth response and creating the installation record

The OAuth v2 response can provide fields such as `access_token`, `token_type`, `scope`, `app_id`, `team`, `enterprise`, `bot_user_id`, `authed_user`, and `incoming_webhook` when the corresponding scopes/install flows are used.

Fields to pay attention to:

| Response field | Usage |
|---|---|
| `team.id` | Workspace ID of the installation when present |
| `team.name` | Display name for operations; never use as a unique key |
| `enterprise.id` | Enterprise ID if the installation belongs to Enterprise Grid |
| `access_token` | Returned bot token or corresponding token; store as a secret |
| `scope` | Granted scopes; store to verify method capabilities |
| `bot_user_id` | Bot user identifier in the installation |
| `incoming_webhook.url` | Webhook URL if the OAuth response provisioned a webhook |
| `incoming_webhook.channel_id` | Channel ID linked to the webhook |
| `incoming_webhook.channel` | Channel name for display; can change |
| `incoming_webhook.configuration_url` | Webhook configuration link if returned by Slack |

Not every response contains every field. For instance, if the app does not request an Incoming Webhook, there is no reason to assume `incoming_webhook.url` exists. Enterprise installations can have a different team structure than standard workspaces. Parse nullable fields and validate preconditions for the installation type before saving.

Illustrative JSON example:

```json
{
  "ok": true,
  "access_token": "xoxb-example-token",
  "token_type": "bot",
  "scope": "chat:write,channels:read",
  "app_id": "A0123456789",
  "team": {
    "id": "T0123456789",
    "name": "Acme Workspace"
  },
  "enterprise": null,
  "bot_user_id": "U0123456789"
}
```

The token and IDs in this example are not real credentials. If the response contains `incoming_webhook`, store the webhook URL separately as a secret and read `channel_id` from the response; never construct URLs based on channel names.

## 5. Designing installation data and secret storage

Do not store all credentials in a single environment variable if the application serves multiple workspaces. You need an installation registry and an access-controlled secret store.

A data model may include:

| Table / entity | Typical fields | Role |
|---|---|---|
| `slack_installation` | `installation_id`, `app_id`, `team_id`, `enterprise_id`, `bot_user_id`, `status`, `installed_at`, `updated_at` | Installation metadata and status |
| `slack_installation_secret` | `installation_id`, `credential_type`, `secret_ref`, `expires_at`, `refresh_secret_ref` | Secret references; never store plaintext in regular tables |
| `slack_scope_grant` | `installation_id`, `scope_type`, `scope_name` | Granted scopes |
| `slack_destination` | `installation_id`, `recipient_key`, `channel_id`, `transport`, `secret_ref`, `enabled` | Mapping from recipient to channel or webhook |
| `slack_delivery` | `delivery_id`, `event_id`, `installation_id`, `recipient_key`, `status`, `attempt_count` | Traceability for each send attempt |

If storing credentials in a secret manager, the database holds only `secret_ref`. If your organization requires encrypting directly in the database, use envelope encryption/KMS, restrict read permissions, and rotate keys. Never store tokens or webhook URLs in columns that can be exported to analytics, debug dumps, or unprotected backups.

The installation key should be stable and unique per app. One option is `app_id + enterprise_id + team_id` with explicit handling of nulls, or an internal `installation_id` generated when the OAuth callback is verified. Never use workspace names because names can change or collide.

## 6. Storing Incoming Webhooks under the right installation

When OAuth provisions an Incoming Webhook, Slack returns the URL and associated channel information. Store both the webhook URL and `channel_id` under the same installation. A webhook URL is a secret with permission to post messages; anyone holding the URL can send to that destination.

Example destination record:

```json
{
  "installation_id": "inst-7f12",
  "recipient_key": "support-on-call",
  "transport": "INCOMING_WEBHOOK",
  "channel_id": "C0123456789",
  "channel_name_snapshot": "support-alerts",
  "secret_ref": "secret/slack/inst-7f12/webhook/support-on-call",
  "enabled": true
}
```

`channel_name_snapshot` is for display only. If the channel is renamed, the ID remains the more stable identifier. If an administrator changes the webhook or reinstalls the app, update the secret reference under the new installation and audit the change. Never write full webhook URLs to logs, exceptions, or configuration UIs.

One installation can have multiple recipient keys. If each webhook is tied to a single channel, create separate mappings for each configured destination. Do not assume a webhook can switch channels by adding `channel` to the payload; the target destination is bound to the issued webhook.

## 7. Selecting destinations by tenant context

Each business event must carry a trusted tenant/workspace context from the internal system. The recipient router uses that context to look up the active installation, then maps `recipient_key` to find the destination.

Resolution flow:

1. Extract the tenant ID from the verified business domain.
2. Look up the active Slack installation for that tenant and app.
3. Verify `team_id`/`enterprise_id` matches the context.
4. Look up the recipient key, such as `support-on-call` or `payments-alerts`.
5. Verify the destination is enabled and the transport is permitted by policy.
6. Retrieve the channel ID or webhook secret reference from the registry.
7. Send through the corresponding adapter and record the selected installation/destination.

Never accept arbitrary `channel_id`, bot tokens, or webhook URLs from client requests and send directly. Clients may request an allowlisted recipient key; the server resolves that key to a concrete destination. This reduces the risk of tenant A accidentally sending notifications to workspace B or posting to an unauthorized channel.

Example router:

```java
public record SlackDestination(
    String installationId,
    String workspaceKey,
    String recipientKey,
    String channelId,
    String transport,
    String secretRef
) {}

public SlackDestination resolve(
    String tenantId,
    String recipientKey
) {
    SlackInstallation installation = installations
        .findActiveByTenant(tenantId)
        .orElseThrow(() -> new SlackInstallationMissingException(tenantId));

    return destinations
        .findEnabled(installation.id(), recipientKey)
        .orElseThrow(() -> new SlackDestinationMissingException(recipientKey));
}
```

This example shows only lookup logic; implementations must also validate app ID, workspace/enterprise context, and secret status before returning a destination. Never fall back to the first installation in the database when a mapping is missing. A missing installation is a routing error that must be recorded and handled explicitly.

## 8. Selecting the bot token for the Slack Web API

For the Web API, read the bot token from the resolved installation's secret reference. Never use a global default `MethodsClient` bound to the first workspace's token.

You can build clients per installation with bounded caching:

```java
public MethodsClient methodsClientFor(SlackInstallation installation) {
    String botToken = secretStore.read(installation.botTokenSecretRef());
    return slack.methods(botToken);
}
```

This is a brief example; `slack` is the application-managed Slack SDK facade. In production, avoid creating a fresh client per message if doing so allocates new transports/connection pools. You can cache `MethodsClient` by installation ID and secret version, evicting entries when tokens rotate, get revoked, or the installation is removed.

Cache keys must never contain plaintext tokens. When the secret version changes, invalidation must ensure new requests use the new credentials. In-flight requests may finish using the old token per transition policy; do not delete old secrets before valid in-flight operations finish or expire.

An app serving multiple workspaces can hold many different bot tokens. Never use installation A's token for a channel belonging to B, even if the method and scopes match. Verify installation context before calling the API; Slack may return `channel_not_found` or permission errors if the token cannot access the target channel.

## 9. Scopes and permissions must stay bound to the installation

Scopes granted in the OAuth response are part of the installation configuration. One workspace may install the app with different scopes than another workspace if installations or permission upgrades happened at different times.

Common example scopes:

| Need | Scope to consider |
|---|---|
| Send messages as a bot | `chat:write` |
| Send messages to public channels the bot hasn't joined (if design permits) | `chat:write.public` |
| List public channels to pick a destination | `channels:read` |
| Read private channel info the bot has access to | `groups:read` or corresponding scope for the API method |
| Upload files | `files:write` |
| Send Incoming Webhooks | `incoming-webhook` in the appropriate installation flow |

Exact scopes depend on the method, token type, and Slack API version. Check the documentation for the method you call and request minimal permissions. `chat:write.public` does not bypass all membership or private channel access requirements. The safest common approach is to invite the bot into the target channel.

Persist granted scopes so adapters can check capabilities before calling methods. If a scope is missing, stop automatic retries and prompt an administrator to reauthorize/reinstall to grant permissions. Never silently switch to a user token or another webhook to work around a scope error.

## 10. OAuth callback in Java/Spring

The callback must verify `state` before exchanging the code. Then exchange the code via Slack OAuth v2 and persist the installation. Structural example:

```java
@RestController
public class SlackOAuthController {
    private final OAuthStateStore states;
    private final SlackOAuthService oauthService;

    @GetMapping("/slack/oauth/callback")
    public ResponseEntity<String> callback(
        @RequestParam String code,
        @RequestParam String state
    ) {
        OAuthInstallContext context = states.consumeValid(state);
        SlackInstallationData installation = oauthService.exchangeCode(code);
        oauthService.persistInstallation(context, installation);
        return ResponseEntity.ok("Slack workspace connected");
    }
}
```

`consumeValid` must verify that the state exists, is unused, is unexpired, and binds to the user/tenant that initiated the flow. `exchangeCode` calls `oauth.v2.access` via the SDK or an HTTP client; `persistInstallation` must securely store secrets and metadata within an appropriate transaction. Never return `code`, tokens, or webhook URLs in browser responses or logs.

Pseudo-code service example:

```java
public SlackInstallationData exchangeCode(String code) {
    var response = slack.methods().oauthV2Access(request -> request
        .clientId(properties.clientId())
        .clientSecret(secretStore.read(properties.clientSecretRef()))
        .code(code)
        .redirectUri(properties.redirectUri())
    );

    if (!response.isOk()) {
        throw new SlackOAuthException(response.getError());
    }

    return SlackInstallationData.from(response);
}
```

Builder/getter names depend on the Slack Java SDK version. Never log full OAuth requests or responses since they can contain credentials. Use TLS for callbacks, enforce a fixed redirect URI, and never let clients supply arbitrary redirect URIs.

## 11. Token rotation and refresh

If the Slack app enables token rotation, access tokens expire and the OAuth response can include `expires_in`, `refresh_token`, and related metadata. In that case, the installation store must keep both the access token and refresh token in the secret store alongside expiration time and version. Workers must retrieve valid tokens; never cache an old token indefinitely.

General refresh flow:

1. Before the access token expires, a worker claims the refresh lock for the installation.
2. Call the OAuth v2 token endpoint with `grant_type=refresh_token`, current refresh token, client ID, and client secret.
3. Verify the response succeeded.
4. Atomically store the new access token and new refresh token.
5. Increment the secret version and invalidate the old client cache.
6. Only after saving succeeds, allow new requests to use the new token.

Refresh tokens can rotate on each refresh; do not reuse an old refresh token after receiving a new one if Slack returns a replacement refresh token. Use a distributed lock/lease per installation so multiple replicas do not refresh concurrently. If refresh fails because the credential was revoked or the app secret is wrong, mark the installation as needing reauthorization and stop retrying sends with the invalid token.

If the app does not enable token rotation, do not assume access tokens have `expires_in` or refresh tokens. Store the exact metadata Slack returns and implement according to the configured OAuth mode.

## 12. Reinstall, scope upgrades, and uninstall

Installations can change over time:

- An administrator reinstalls the app.
- The app requests additional scopes and the administrator approves them.
- A token is revoked.
- An administrator uninstalls the app from the workspace.
- A webhook is changed or the destination configuration is updated.
- A workspace is renamed or a channel is renamed/moved.

Do not treat installation records as immutable. Every successful OAuth callback must determine whether it is a new installation or an update to an existing installation, then replace credentials transactionally and audit the change. When scopes change, update the actual granted scope list; do not simply add desired scopes into the database.

If the app receives an appropriate uninstall/revoke event, mark the installation `DISABLED` or `REVOKED`, disable related destinations, and stop workers from dispatching new sends. Do not delete delivery history or audit trails. If the app is reinstalled, create a new credential version and reactivate after verifying destinations.

Do not leave old webhook URLs active in configuration after an installation has been removed. Delete or revoke secrets per policy while retaining disabled secret references for auditing if needed.

## 13. Routing in Slack Enterprise Grid

Enterprise Grid can have one enterprise containing multiple workspaces/teams. Do not use `enterprise_id` alone as the destination key for all messages. A channel belongs to a specific team; events and recipient mappings must preserve the exact context.

Store at minimum:

- `enterprise_id` if provided by the response.
- `team_id` when the installation or event has workspace context.
- Target `channel_id`.
- `installation_id` and installation type.
- Internal `recipient_key`.

If the app is installed at the enterprise level, verify `team_id` or routing parameter requirements for the API method being called. Do not assume an enterprise token can post to every channel without additional context or permissions. For each delivery, verify the channel belongs to an allowed workspace/team and that the installation has access.

If an event originates from a team in Enterprise Grid, use `team_id` in the event/verified context to resolve the destination. If team context is missing, do not guess channels by name or pick the first workspace; place the delivery in a state requiring verification.

## 14. Handling multiple installations in a single application

A registry service can be responsible for looking up installations, scopes, secrets, and destinations. The Slack adapter receives `installationId` or a resolved credential provider; business services do not read secrets directly.

Recommended architecture:

```text
Business Event
    |
    v
Tenant / Workspace Resolver
    |
    v
Slack Installation Registry
    |-- installation metadata
    |-- scope grants
    |-- credential secret references
    `-- recipient -> destination mappings
    |
    v
Slack Transport Router
    |-- Web API adapter (bot token)
    `-- Incoming Webhook adapter (webhook URL)
    |
    v
Delivery Store / Retry Queue
```

Services should have clear responsibilities:

- `SlackInstallationService`: creates/updates installations and manages status.
- `SlackCredentialProvider`: retrieves and refreshes credentials for the right installation.
- `SlackDestinationResolver`: resolves recipient keys into channels/webhooks.
- `SlackTransportRouter`: selects Web API or webhook according to policy.
- `SlackDeliveryService`: sends messages, records results, retries, and classifies errors.

Never let a controller accept a token and pass that token down through multiple layers. Pass a verified installation ID or destination context; the credential provider fetches secrets right next to the transport layer.

## 15. Example sender selecting the right installation

A business event carries `tenantId` and a recipient key. The sender resolves the installation and fetches the corresponding bot token:

```java
public SlackSendResult send(
    String tenantId,
    String recipientKey,
    String text
) {
    SlackInstallation installation = installationService
        .requireActiveForTenant(tenantId);

    SlackDestination destination = destinationResolver
        .requireEnabled(installation.id(), recipientKey);

    if (!"WEB_API".equals(destination.transport())) {
        throw new IllegalStateException("Destination is not configured for Web API");
    }

    String token = credentialProvider.botToken(installation.id());
    MethodsClient methods = methodsClientFactory.forInstallation(
        installation.id(), token
    );

    var response = methods.chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(text)
    );

    if (!response.isOk()) {
        return SlackSendResult.failed(response.getError());
    }

    return SlackSendResult.sent(
        installation.id(),
        response.getChannel(),
        response.getTs()
    );
}
```

This is an illustrative example; the factory must manage client/transport lifecycles and cache by installation/secret version. Before sending, verify the channel ID belongs to the right workspace/team context. Results should record installation ID, recipient key, channel, and `ts` for traceability. Never return tokens in `SlackSendResult`.

## 16. Example sender selecting an Incoming Webhook

If the destination is configured as a webhook, fetch the secret URL by installation and recipient key. Never send a bot token in a webhook request.

```java
public void sendWebhook(
    SlackInstallation installation,
    SlackDestination destination,
    Map<String, Object> payload
) {
    if (!"INCOMING_WEBHOOK".equals(destination.transport())) {
        throw new IllegalArgumentException("Wrong transport for destination");
    }

    String webhookUrl = secretStore.read(destination.secretRef());
    webhookClient.postJson(webhookUrl, payload);
}
```

`webhookClient` must enforce Slack HTTPS/host allowlists, timeouts, redirect policies, and HTTP status handling. Never log the URL or include it in exceptions. Because webhook responses do not provide full metadata like the Web API, use the Web API for flows that need to save `ts` for later updates/replies.

If a webhook URL becomes invalid, do not fall back to another installation's webhook. Mark the destination as needing admin reconfiguration and keep the delivery in an appropriate retry/blocked state.

## 17. Protecting credentials and isolating tenants

Bot tokens, user tokens, refresh tokens, and Incoming Webhook URLs are all secrets. Protect them at rest, on read, and during rotation.

- Store them in a secret manager/KMS or encrypted vault with access controls.
- Restrict service account permissions to read only credentials of needed installations.
- Never log tokens, webhook URLs, refresh tokens, or Authorization headers.
- Never put credentials in queues, event payloads, exceptions, or metric labels.
- Use TLS for OAuth callbacks and Slack API calls.
- Restrict outbound hosts when calling webhooks/response URLs to mitigate SSRF.
- Delete or revoke credentials when an installation is removed.
- Audit installations, scope grants, refreshes, destination changes, and revocations.
- Isolate tenant context in cache keys, database queries, and delivery records.

Do not use channel names as security boundaries. Two workspaces can both have a channel named `#alerts`; only a channel ID paired with its workspace/installation provides sufficient routing context. Never allow cache lookups to omit tenant ID or installation ID.

## 18. Routing errors and credential errors

| Error | Possible cause | Action |
|---|---|---|
| No active installation | Tenant has not installed the app or uninstalled it | Mark `INSTALLATION_MISSING`; prompt installation |
| `invalid_auth` / `token_revoked` | Token is wrong, revoked, or expired | Stop send retries; refresh/reauthorize per OAuth mode |
| `missing_scope` | Installation lacks the required scope | Prompt scope upgrade/reinstall |
| `channel_not_found` | Wrong channel ID, channel in another workspace, or bot lacks access | Verify mapping and installation context |
| `not_in_channel` | Bot has not been invited into the channel | Invite bot or choose a valid destination |
| Webhook 404/410 or error response | Webhook revoked/deleted or bad URL | Disable secret reference and require reconfiguration |
| Destination disabled | Administrator disabled the recipient | Do not send; hold state per policy |
| Tenant/workspace mismatch | Event and installation do not share context | Reject routing and record security event |
| Secret store unavailable | Unable to retrieve credential | Defer delivery; do not use another tenant's cached credential |

Do not infinitely retry authentication, scope, or mapping errors. Never fall back to a default token. For 429 errors, respect `Retry-After`; for 5xx or transient network errors, retry within limits. If a request times out when Slack may already have created the message, store an `UNKNOWN` status to reconcile before resending.

## 19. Safe reinstallation and destination updates

When an administrator changes the alert channel, the application must update destination mappings under strict controls. Never change `channel_id` based on a channel name without verifying permissions.

Update workflow:

1. Authenticate that the actor belongs to the tenant and has integration management permissions.
2. List or verify channels within the right workspace using a token with appropriate scopes.
3. Verify the bot can access the channel; invite the bot if required by the workflow.
4. Save the new channel ID alongside the installation/recipient key.
5. Verify or send a safe test notification if the workflow permits.
6. Activate the new mapping and audit both old and new mappings.
7. Handle pending deliveries according to policy: keep the old destination snapshot or re-resolve after confirmation.

When reinstalling the app, new credentials can replace old ones. Update the secret version before deleting old secrets; invalidate client caches and stop sending with revoked installations. Preserve history so you can explain why a delivery went to a specific destination at that point in time.

## 20. Testing multi-workspace and multi-installation setups

Single-workspace tests are insufficient to catch tenant leakage bugs. Test with at least two installations having distinct tokens and channels.

**OAuth tests:**

- Valid state is accepted once; forged or expired state is rejected.
- OAuth callback persists exact `team_id`, `enterprise_id`, scopes, and bot user ID.
- Responses without `incoming_webhook` do not create empty webhook secrets.
- Reinstalls update the credential version and status on the right installation.
- Token rotation saves new access/refresh tokens atomically when enabled.

**Routing tests:**

- Tenant A resolves only installation A and destination A.
- Tenant B resolves only installation B and destination B.
- Identical channel names across two workspaces still map to two different channel IDs.
- Events missing workspace context are rejected or placed in a verification-needed state.
- Disabled/revoked installations are never selected for new deliveries.

**Credential tests:**

- Web API uses the bot token of the exact installation.
- Webhook adapter fetches URLs from the secret reference of the exact installation.
- Tokens or URLs never appear in logs/exceptions/results.
- Secret store outages defer deliveries without falling back to other secrets.
- Cache invalidation on secret version change works properly.

**Permission and lifecycle tests:**

- Missing scopes are classified as configuration errors, not retried continuously.
- Bot not in channel is handled per membership policy.
- Uninstall/revoke disables destinations.
- Reinstall preserves delivery history.
- Enterprise Grid preserves exact enterprise/team/channel context.

| Scenario | Expected result |
|---|---|
| Tenant A event | Uses only credential and destination A |
| Tenant B event | Uses only credential and destination B |
| Two workspaces both named `#alerts` | Channel IDs are not confused |
| Workspace without app installed | No default token used; reports installation missing |
| Bot token revoked | Stops sending and requests reauthorization |
| Webhook URL revoked | Destination disabled; no other URL used |
| Insufficient scopes | Reports permission error and prompts scope upgrade |
| Installation reinstalled | New credentials used after secure persistence |
| Redis/client cache holds stale token | Invalidated by secret version |
| Event has enterprise but lacks team context | Destination is not guessed |

## 21. Monitoring and auditing installations

Monitor installation statuses so operations teams know which workspaces are connected and able to receive alerts.

Metrics and states to track:

- Counts of active, disabled, revoked, and reauthorization-required installations.
- Counts of enabled destinations by transport.
- Failed deliveries by workspace tier, transport, and error class.
- Counts of `invalid_auth`, `missing_scope`, `not_in_channel`, and webhook failures.
- Last token refresh time and expiration status if rotation is enabled.
- Counts of OAuth installs/reinstalls, scope upgrades, and uninstalls.
- Installation/destination resolution latency and secret store errors.

Do not place high-cardinality `team_id`, channel ID, installation ID, or secret references into metric labels unnecessarily. Structured logs can use internal installation IDs and event IDs for traceability, while still omitting credentials and secret URLs.

Audit records should log actor, tenant, workspace/enterprise, action, before/after scopes, before/after destinations, timestamp, and outcome. Never record tokens in audit entries. If cross-tenant delivery is suspected, audits should show which installation and recipient mapping were resolved for that delivery.

## 22. End-to-end example: sending alerts for multiple customers

Suppose a monitoring platform has three customers: A, B, and C. Each installs the same Slack app into its own workspace. During the OAuth callback, the backend verifies state, exchanges the code, and receives bot tokens and team IDs for A and B; customer C chooses Incoming Webhooks, so the response includes a webhook URL and channel ID. Each installation is saved separately with its corresponding scopes and secret references.

A `ServiceDegraded` event for customer B arrives from the internal system with tenant ID B and recipient key `support-on-call`. The router finds active installation B, verifies the `chat:write` scope, resolves channel ID `C_B_SUPPORT`, and retrieves bot token B. The sender builds a `MethodsClient` bound to credential B, calls `chat.postMessage`, and saves the channel and `ts` in the delivery record.

An event for customer C uses the same recipient key, but installation C is configured with transport `INCOMING_WEBHOOK`. The router fetches webhook secret reference C and POSTs the payload to C's URL. At no point is bot token B or customer A's webhook URL used. If the secret store is unreachable, the delivery is deferred rather than trying another tenant's credential.

Later, administrator B uninstalls the app. The system detects the uninstall/revoke event, marks installation B inactive, disables its destinations, and halts new deliveries. A week later, B reinstalls the app with updated scopes; the OAuth callback creates a new credential version, updates secrets, and reactivates the installation after verifying the channel. Old delivery records retain the old installation ID for auditing.

With this model, OAuth identifies the installation, the secret store holds credentials, the destination registry maps recipient keys to channels or webhooks, and the transport router sends with the right credential. This separation lets a single Java/Spring application serve multiple workspaces without mixing tokens, confusing duplicate channel names, and safely handles reinstalls, revocations, or destination changes.

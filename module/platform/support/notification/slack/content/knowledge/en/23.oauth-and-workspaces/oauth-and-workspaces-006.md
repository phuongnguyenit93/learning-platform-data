# Token rotation, access token expiration, and storing refresh tokens securely

A Slack app installed across multiple workspaces can hold many different credential sets. Each installation can have its own bot token; some features also use user tokens or app-level tokens. When token rotation is enabled, access tokens expire and refresh tokens must be replaced after every use.

If a Java/Spring application simply stores a single bot token in an environment variable and reuses it forever, it cannot handle rotating token lifecycles or multiple workspaces. If multiple workers concurrently use the same refresh token, one worker may exchange the token successfully while another continues using the stale refresh token and fails. If refresh tokens are stored in plaintext or logged, anyone obtaining the token can keep minting new credentials.

This lesson explains how Slack's OAuth lifecycle works, how to enable and migrate to token rotation, schedule preemptive refreshes, store token pairs securely, synchronize across installations, and handle refresh errors. Examples focus on bot tokens for a Slack notification system using the Web API in Java/Spring, while distinguishing user tokens, app-level tokens, and Incoming Webhook URLs.

## 1. Distinguishing Slack credential types

Before designing storage, determine who a token represents and its scope of use.

| Credential type | Scope | Common use | Storage scope |
|---|---|---|---|
| Bot access token | One app installation in a workspace or Enterprise Grid | Sending messages, reading data per bot scopes | Per installation |
| User access token | One user who authorized the app in a workspace | Performing actions as the user with user scopes | Per installation and user |
| App-level token | Slack app, for app-level APIs | Opening Socket Mode connections, certain app-level APIs | Per Slack app |
| Incoming Webhook URL | One webhook destination configured during app install | Posting messages to the channel bound to the webhook | Per destination |
| Client ID / Client Secret | Slack app | Performing OAuth and token refreshes | App configuration secret |

For notification systems, a bot token is usually preferred because the bot operates under the app installation rather than depending on the installer's personal user account. User tokens should be persisted only when features genuinely require that user's permissions or identity.

App-level tokens serve app-level APIs such as Socket Mode; never use them in place of bot tokens to call `chat.postMessage`. Nor is an Incoming Webhook URL an OAuth access token: it is a destination-specific credential and is not refreshed via `oauth.v2.access`.

Do not lump all credentials into one `slackToken` field. Store `token_type`, the corresponding installation or principal, and the scopes for each credential.

## 2. How does token rotation change access token lifecycles?

When token rotation is disabled, Slack OAuth access tokens typically remain long-lived until revoked or uninstalled. When rotation is enabled for supported granular tokens, access tokens become short-lived.

According to Slack documentation:

- Rotating access tokens expire after **12 hours**.
- Responses return `expires_in` with remaining seconds of validity; the current value is `43200`.
- Each refresh returns a new access token and a new refresh token.
- Refresh tokens are designed for single use.
- Old refresh tokens are revoked after a short grace period.
- Applications must persist the new refresh token for the next cycle.

Flow:

~~~text
Access token A + Refresh token A
             |
             | oauth.v2.access
             | grant_type=refresh_token
             v
       Slack OAuth API
             |
             v
Access token B + Refresh token B
             |
             | store new token pair
             v
Use Access token B
             |
             | before expiration
             v
Refresh token B -> Access token C + Refresh token C
~~~

Never keep refresh token A and reuse it in the next cycle. After a successful refresh, the application must switch to refresh token B.

Nor should you hardcode that every access token is always valid for exactly 12 hours. Read `expires_in` from the response and compute `expires_at` from the response receipt time. Twelve hours is Slack's current setting; `expires_in` is the actual value your code should use.

## 3. Which tokens can be rotated?

Slack supports token rotation for granular bot tokens, user tokens, and app-level tokens under their respective configurations.

### 3.1. Bot tokens and user tokens

Enable `token_rotation_enabled` in the app configuration. Once enabled, newly issued tokens follow the rotation mechanism and access tokens expire. Bot tokens and user tokens have separate refresh tokens; never use a bot refresh token to refresh a user token or vice versa.

For notification systems, the bot token is usually the primary credential. If the app also uses user tokens, each user has a separate token and refresh token that must be stored by user ID.

### 3.2. App-level tokens

App-level tokens have a separate rotation toggle under App-Level Tokens or via `settings.app_level_token_rotation_enabled` in the app manifest.

Rotating app-level tokens are used where app-level tokens are accepted, such as `apps.connections.open` for Socket Mode. This remains an app-level credential, not a per-workspace bot token.

App-level rotation has specific characteristics:

- Only eligible apps can enable it.
- Slack requires granular bot apps; workflow apps are ineligible for app-level token rotation.
- Only tokens created after enabling participate in rotation; existing tokens do not automatically convert to rotating tokens.
- Rotating access tokens expire after 12 hours.
- Each refresh token is single-use.
- Slack permits up to two active app-level access tokens so you can refresh ahead of expiration without dropping open connections.

Store app-level credentials in a separate table keyed by `app_id`; do not attach them arbitrarily to a single workspace installation.

### 3.3. Incoming Webhooks do not undergo token rotation

An Incoming Webhook URL is a secret URL issued for a destination. It does not have an access/refresh token pair and is not refreshed using `oauth.v2.access`.

Protect webhook URLs as credentials: encrypt at rest, never log them, restrict read access to authorized senders, and replace the URL if the webhook is revoked or reconfigured.

## 4. Enabling token rotation and preparing migration

Token rotation changes the credential lifecycle. Slack warns that once enabled, it cannot be turned back off via standard app settings. Therefore, prepare refresh workflows and test thoroughly before enabling in production.

Recommended procedure:

1. Inventory existing bot tokens, user tokens, and app-level tokens in use.
2. Identify the installation/workspace and features using each token.
3. Implement storage capable of holding access tokens, refresh tokens, expirations, and versions.
4. Implement the refresh worker, concurrency locks, and expiration alerts.
5. Test on a development workspace.
6. Enable token rotation for the app or corresponding token type.
7. Exchange existing long-lived access tokens using `oauth.v2.exchange`.
8. Verify new tokens work and save the initial token pairs.
9. Monitor at least one full refresh cycle before rolling out broadly.

Enabling rotation does not automatically convert existing tokens into short-lived ones. Existing tokens must be migrated per Slack's guidance.

### 4.1. Converting long-lived tokens with oauth.v2.exchange

For an existing long-lived access token, call `oauth.v2.exchange` once to exchange it for a short-lived access token and refresh token:

~~~http
POST https://slack.com/api/oauth.v2.exchange
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
&client_secret=YOUR_CLIENT_SECRET
&token=EXISTING_ACCESS_TOKEN
~~~

Condensed sample response:

~~~json
{
  "ok": true,
  "access_token": "xoxe.xoxb-1-...",
  "expires_in": 43200,
  "refresh_token": "xoxe-1-...",
  "token_type": "bot",
  "scope": "chat:write",
  "bot_user_id": "U123456",
  "app_id": "A123456",
  "team": {
    "id": "T123456",
    "name": "example-workspace"
  }
}
~~~

Token values in this example are placeholders, not working credentials.

An access token can only be exchanged this way once. After the first conversion, Slack invalidates the original long-lived token per the migration workflow. Do not manually call `auth.revoke` on the old token to "clean up"; doing so can break the installation and force users to reinstall the app. You can use `auth.test` to verify the old token is no longer active per Slack's documentation.

After receiving the response, immediately persist the new access token, new refresh token, token type, scopes, and expiration under the right installation. Never store just the access token and discard the refresh token.

## 5. Refreshing access tokens with oauth.v2.access

Subsequent refreshes use `oauth.v2.access` with `grant_type=refresh_token`.

Request:

~~~http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
&client_secret=YOUR_CLIENT_SECRET
&grant_type=refresh_token
&refresh_token=CURRENT_REFRESH_TOKEN
~~~

Successful response format:

~~~json
{
  "ok": true,
  "access_token": "xoxe.xoxb-1-new-access...",
  "expires_in": 43200,
  "refresh_token": "xoxe-1-new-refresh...",
  "token_type": "bot",
  "scope": "chat:write",
  "app_id": "A123456",
  "team": {
    "id": "T123456"
  }
}
~~~

The application must verify:

- The HTTP request completed.
- The JSON contains `ok: true`.
- A new access token is present.
- A new refresh token is present.
- `expires_in` has a positive value.
- `token_type`, `scope`, `app_id`, and workspace match the credential being refreshed.

HTTP 200 does not guarantee the OAuth operation succeeded. Slack can return JSON with `ok: false`; always inspect `ok` and `error` before mutating current credentials.

Never put refresh tokens in query strings or request logs. Send data over HTTPS via POST form body; never include Authorization headers, client secrets, or tokens in exception messages.

## 6. Computing expires_at and scheduling preemptive refreshes

Upon receiving the response, compute:

\[
expires\_at = received\_at + expires\_in
\]

For example, if the response has `expires_in = 43200` and is received at 08:00 UTC:

~~~text
received_at = 08:00
expires_in  = 12 hours
expires_at  = 20:00
~~~

Do not wait until `expires_at` to refresh. Workers should refresh ahead of time with a safety margin to avoid expiration during Slack API slowdowns, scheduler delays, or application restarts.

Example policy:

- Schedule refresh when 30 minutes remain before `expires_at`.
- Add small jitter so many installations do not refresh at the exact same instant.
- If the system pauses temporarily, check expirations immediately on startup.
- On transient refresh failure, retry with backoff while leaving enough margin before expiry.
- If the token is already expired, refresh immediately if the refresh token is still valid.

The 30-minute margin is only a starting point. Tune the margin based on latency, deployment schedules, retry capacity, and installation volume. Always calculate from `expires_in` in the response rather than assuming every token has the same duration.

### 6.1. Avoid refreshing too early or too frequently

Slack enforces a limit of two active access tokens when credentials are refreshed repeatedly ahead of expiration. If an application refreshes every few minutes, the oldest token can be revoked when the limit is exceeded.

Therefore:

- Refresh only when reaching the configured threshold.
- Re-check expiration after acquiring the refresh lock.
- Do not trigger a refresh merely because an API request was slow if the access token still has ample lifetime.
- Do not create multiple independent schedulers refreshing the same credential.
- Do not run periodic refreshes on a short cron schedule while ignoring `expires_at`.

### 6.2. Recording timestamps from the response

Use `Clock` for testability and consistent expiration math:

~~~java
Instant receivedAt = clock.instant();
Instant expiresAt = receivedAt.plusSeconds(response.expiresIn());
~~~

If the response lacks `expires_in` or has an invalid value, do not default to 12 hours and treat the credential as valid. Place the refresh attempt into a handleable error state and emit an alert.

## 7. Storing installations and tokens across multiple workspaces

A Slack app installed in multiple workspaces has multiple installations. Workspace A's bot token does not represent workspace B, even when both install the same app.

With Enterprise Grid, you may encounter organization-wide installations. In that case, `enterprise_id` is populated and `team_id` may not be set the same way as a workspace-level installation.

Installation model:

~~~sql
CREATE TABLE slack_installation (
    installation_id UUID PRIMARY KEY,
    app_id VARCHAR(32) NOT NULL,
    enterprise_id VARCHAR(32),
    team_id VARCHAR(32),
    is_enterprise_install BOOLEAN NOT NULL DEFAULT FALSE,
    installed_by_user_id VARCHAR(32),
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Each installation has a stable internal ID. Never use `team_id` alone as the primary key because apps can be installed at the Enterprise level and one app can have multiple installation styles.

Credential table for bot and user tokens:

~~~sql
CREATE TABLE slack_oauth_credential (
    credential_id UUID PRIMARY KEY,
    installation_id UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    token_type VARCHAR(24) NOT NULL,
    principal_id VARCHAR(32) NOT NULL DEFAULT '',
    access_token_ciphertext BYTEA NOT NULL,
    refresh_token_ciphertext BYTEA NOT NULL,
    scopes TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    token_version BIGINT NOT NULL DEFAULT 1,
    last_rotated_at TIMESTAMPTZ,
    refresh_status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    refresh_lease_owner VARCHAR(64),
    refresh_lease_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (installation_id, token_type, principal_id)
);
~~~

Conventions:

- `token_type = bot`, `principal_id = ''` for the installation's bot token.
- `token_type = user`, `principal_id = user_id` for user tokens.
- `installation_id` links credentials to a workspace or Enterprise installation.
- `token_version` increments after every token pair replacement.
- `refresh_status` tracks whether the credential is active, refreshing, or requires reinstallation.

Use a consistent normalization convention for `principal_id` to prevent `NULL` from causing inconsistent unique constraint behavior across databases. If your schema supports partial unique indexes, you can define separate indexes for bot and user tokens.

App-level tokens should live in a separate credential table keyed by `app_id`, since they are app-scoped rather than belonging to a specific installation.

## 8. Resolving the right installation when sending notifications

When an event arrives from Slack, use workspace/Enterprise metadata to locate the corresponding installation. When a business service requests sending a message, the routing layer must determine the installation before retrieving any token.

Example:

~~~text
Incoming business event
        |
        v
Resolve workspace / enterprise
        |
        v
Find Slack installation
        |
        v
Find bot credential for installation
        |
        v
Check token expiry and refresh status
        |
        v
Get current access token
        |
        v
Slack Web API sender
~~~

Never use a singleton `SLACK_BOT_TOKEN` across all workspaces if the app is installed in multiple places. A single configuration variable may suffice for a lone development workspace, but multi-workspace production requires an installation store.

Attributes used for resolution:

- `app_id` to choose the right Slack app.
- `enterprise_id` if the installation is Enterprise-scoped.
- `team_id` if the installation is workspace-scoped.
- `user_id` if a user token is required.
- `token_type` to choose bot, user, or app-level credentials.

If no installation or credential is found, return an explicit routing error. Never fall back to a default workspace's token, as doing so can leak data to another organization.

## 9. Protecting refresh tokens and access tokens at rest

Refresh tokens are high-value secrets because they can mint new access tokens. Protect them at least as strictly as access tokens; in many systems, enforce even tighter access controls.

Recommended safeguards:

1. **Encrypt at rest**: use envelope encryption or KMS; never store plaintext tokens in the database.
2. **Separate encryption keys from the database**: keep key encryption keys in KMS/secret manager, not in the token table.
3. **Restrict read permissions**: only authorized OAuth/token services and senders may read credentials.
4. **TLS in transit**: both when calling Slack and when internal services query the secret store.
5. **Never log tokens**: redact access tokens, refresh tokens, client secrets, webhook URLs, and Authorization headers.
6. **Exclude tokens from telemetry**: never put tokens in metric labels, trace attributes, or exception fields.
7. **Isolate environments**: development, staging, and production have separate app credentials and keys.
8. **Audit access**: record which actor or service reads, replaces, or revokes credentials.
9. **Encrypt backups**: protect database backups and key recovery under the same standard.
10. **Lifecycle deletion**: when an installation is removed, disable credentials and handle deletion/retention per policy.

Never commit tokens into source code, configuration YAML, Docker images, or files checked into Git. The client secret is an app-level credential; keep it in a secret manager and grant access only to the backend OAuth service.

## 10. Updating access token and refresh token as an atomic pair

A successful refresh produces two coupled values: a new access token and a new refresh token. Never update one field and leave the other holding the old value.

Example failure scenario:

1. Write the new access token to the database.
2. Process crashes before writing the new refresh token.
3. Next time, the worker uses the old refresh token.
4. Slack rejects it because that refresh token has already been consumed.

Replace both as a pair inside the same database transaction after receiving a successful response:

~~~sql
UPDATE slack_oauth_credential
SET access_token_ciphertext = :new_access_ciphertext,
    refresh_token_ciphertext = :new_refresh_ciphertext,
    expires_at = :new_expires_at,
    token_version = token_version + 1,
    last_rotated_at = CURRENT_TIMESTAMP,
    refresh_status = 'ACTIVE',
    refresh_lease_owner = NULL,
    refresh_lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE credential_id = :credential_id
  AND token_version = :expected_version
  AND refresh_lease_owner = :worker_id;
~~~

If the update affects zero rows, the worker lost ownership or the token version changed. Never overwrite newer credentials with an older response.

Encrypt both tokens before passing them to the repository. Wrap the transaction solely around persisting the credential pair; never hold a database transaction open while waiting on the HTTP call to Slack.

## 11. Preventing multiple workers from refreshing the same refresh token

Because refresh tokens are single-use, two workers must never concurrently call Slack with the same refresh token.

One implementation pattern is a distributed lock keyed by credential:

~~~text
lock key:
slack-token-refresh:{credential_id}
~~~

Workflow:

1. A worker reaching threshold reads the credential and `token_version`.
2. The worker acquires a leased lock for `credential_id`.
3. After acquiring the lock, re-read the latest credential.
4. If another worker already refreshed the token and it has sufficient lifetime remaining, exit.
5. If refresh is still needed, send the latest refresh token from the record to Slack.
6. Validate the response.
7. Persist the new token pair using compare-and-set on `token_version` and `lease_owner`.
8. Evict old client/token caches.
9. Release the lock.

Locks must have a TTL and an ownership token; if requests can take longer, renew the lease. Never use infinite locks that can wedge an entire installation if a worker dies.

You can use database advisory locks, Redis locks with fencing/leases, or a scheduler assigning single ownership per credential. Specific mechanics depend on infrastructure, but the rule is that only one refresh may be in flight for a given credential version.

Never rely solely on `synchronized` or `ReentrantLock` when running multiple pods; in-JVM locks do not coordinate across instances.

## 12. Handling refresh errors

Not all errors require the same response.

| Scenario | Action |
|---|---|
| OAuth response `ok: true` with both new tokens | Encrypt, persist new token pair, increment version |
| Slack HTTP 429 | Honor `Retry-After`; reschedule before expiry if time permits |
| Slack HTTP 5xx or network error confirmed before sending | Retry with backoff and jitter |
| Timeout, unknown whether Slack processed the refresh | Mark unknown state; do not blindly loop with the old refresh token |
| Refresh token revoked or invalid | Mark as needing reinstallation/reauthorization |
| Wrong Client ID/secret | Stop continuous retries; alert on OAuth configuration |
| Database fails to save the new token pair | Keep credential in a reconciliation-needed state; do not treat refresh as complete |
| Installation removed | Disable credentials and stop sending |

A tricky edge case occurs when Slack rotates the refresh token successfully, but the application loses the response or fails to commit it to the database. The old refresh token may already be revoked after the grace period; the application cannot derive the new refresh token.

You cannot guarantee exactly-once atomicity between the Slack OAuth API and your database because they do not share a distributed transaction. Therefore:

- Keep secret-free audit logs per `credential_id` and `token_version`.
- Record status `REFRESH_UNKNOWN` when the outcome cannot be determined.
- Re-check stored credentials and installation state.
- If new tokens cannot be safely recovered, prompt reinstallation/reauthorization.
- Do not retry infinitely using the old refresh token.

## 13. Example refresh client with Spring WebClient

You can call the Slack OAuth API via `WebClient`. The example below uses a form body; client ID and client secret are injected from backend secret configuration.

Response DTO:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record SlackRefreshResponse(
    boolean ok,
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("refresh_token") String refreshToken,
    @JsonProperty("expires_in") Long expiresIn,
    @JsonProperty("token_type") String tokenType,
    String scope,
    String error,
    @JsonProperty("app_id") String appId
) {}
~~~

OAuth client:

~~~java
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;

public class SlackOAuthClient {
    private final WebClient webClient;
    private final String clientId;
    private final String clientSecret;

    public SlackOAuthClient(
            WebClient.Builder builder,
            String clientId,
            String clientSecret
    ) {
        this.webClient = builder
            .baseUrl("https://slack.com")
            .build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public SlackRefreshResponse refresh(String refreshToken) {
        var form = new LinkedMultiValueMap<String, String>();
        form.add("client_id", clientId);
        form.add("client_secret", clientSecret);
        form.add("grant_type", "refresh_token");
        form.add("refresh_token", refreshToken);

        return webClient.post()
            .uri("/api/oauth.v2.access")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData(form))
            .retrieve()
            .bodyToMono(SlackRefreshResponse.class)
            .block();
    }
}
~~~

This is a minimal example. In production, add timeouts, HTTP 429/5xx handling, and validation for null responses, `ok`, `expiresIn`, `tokenType`, and JSON errors. Never log form bodies or exceptions containing tokenized requests/responses.

An `ok: false` response can still deserialize into the DTO. Calling services must verify `ok` before mutating credentials:

~~~java
SlackRefreshResponse response = oauthClient.refresh(currentRefreshToken);

if (response == null
        || !response.ok()
        || response.accessToken() == null
        || response.refreshToken() == null
        || response.expiresIn() == null
        || response.expiresIn() <= 0) {
    throw new SlackCredentialRefreshException(
        "Slack credential refresh was not successful"
    );
}
~~~

Production exceptions should include only sanitized error codes, never raw tokens or complete response bodies.

## 14. Organizing the refresh coordinator in Java/Spring

The refresh coordinator orchestrates locking, expiration checks, OAuth calls, and persisting the new token pair. Senders should not perform ad-hoc refreshes on every request.

Pseudocode:

~~~java
public void refreshIfDue(UUID credentialId) {
    try (var lease = lockManager.acquire(
            "slack-token-refresh:" + credentialId)) {

        Credential current = repository.findById(credentialId)
            .orElseThrow();

        Instant now = clock.instant();
        if (current.expiresAt().isAfter(
                now.plus(refreshWindow))) {
            return;
        }

        SlackRefreshResponse response =
            oauthClient.refresh(decrypt(current.refreshTokenCiphertext()));

        validateResponse(response, current.tokenType());

        Instant expiresAt = clock.instant()
            .plusSeconds(response.expiresIn());

        repository.replaceCredentialPair(
            current.credentialId(),
            current.tokenVersion(),
            lease.ownerToken(),
            encrypt(response.accessToken()),
            encrypt(response.refreshToken()),
            expiresAt
        );

        tokenCache.evict(current.credentialId());
    }
}
~~~

`Credential`, `lockManager`, `repository`, `refreshWindow`, `validateResponse`, `encrypt`, `decrypt`, and `tokenCache` are application-defined components. The pseudocode shows the order of operations; ensure the lock uses a lease, the repository uses compare-and-set, and the response is validated against the installation and token type.

Never hold a database transaction open across `oauthClient.refresh`. Open a short transaction only inside `replaceCredentialPair`. If saving the new pair fails, do not report refresh success to the caller.

### 14.1. Token and SDK client caches

If senders cache `MethodsClient` or authorization headers, update caches once token rotation completes. Caches should bind to `credential_id` and `token_version`; when the version changes, old clients must be replaced or token providers must read the new token.

Do not let instances cache old access tokens past `expires_at`. Short-lived caching is fine, provided expiry and version are checked before use.

Never share a single `MethodsClient` with a hardcoded token across installations. Resolve the client/token provider per resolved installation.

## 15. Bolt for Java and self-managed OAuth

If using Bolt for Java with OAuth and an appropriate `InstallationStore`, the framework supports token rotation in supported versions. This can be convenient since the framework integrates refresh with the installation lifecycle.

Whether using Bolt or calling the Java Slack SDK directly:

- Use a persistent installation store in production.
- Verify the pinned Bolt/SDK version supports token rotation.
- Verify the installation store actually persists the new access token, refresh token, and expiry.
- Never assume an in-memory store suffices across multiple pods or restarts.
- Test refreshes across at least two cycles to catch accidental reuse of stale refresh tokens.

If using only the Java Slack SDK Web API client without Bolt's OAuth lifecycle, manage the refresh coordinator and installation store yourself as described above.

Never allow both Bolt and a custom scheduler to refresh the same credential without defining a single owner. Two concurrent mechanisms can consume the same refresh token.

## 16. OAuth installation for multiple workspaces

A Slack app distributed to multiple workspaces must persist each installation after the OAuth callback succeeds.

High-level installation flow:

~~~text
Admin clicks Add to Slack
        |
        v
App builds OAuth URL + state
        |
        v
Slack authorizes scopes
        |
        v
Redirect to callback with code + state
        |
        v
Backend verifies state
        |
        v
oauth.v2.access (authorization code)
        |
        v
Receive installation + token data
        |
        v
Store by enterprise/team installation
        |
        v
Start token refresh lifecycle
~~~

Protections to enforce:

- Generate random, unpredictable `state` bound to the install session.
- Verify `state` on callback to prevent CSRF.
- Use a registered redirect URI.
- Keep `client_secret` on the backend; never expose secrets to the browser.
- Request only required bot scopes and user scopes.
- Persist installations by `enterprise_id`, `team_id`, `is_enterprise_install`, and `app_id`.
- Store bot tokens and user tokens as separate credentials if the response contains both.
- Never consider an OAuth callback successful until installation data and credentials are durably persisted.

`oauth.v2.access` serves two distinct contexts: exchanging an authorization code during initial installation and refreshing credentials via `grant_type=refresh_token`. Do not conflate these two flows.

### 16.1. PKCE and refresh token expiration

PKCE is a security layer for the OAuth authorization code flow, particularly useful for public clients. PKCE is not token rotation and does not replace secure refresh token storage.

If PKCE is enabled with custom URI scheme redirects for desktop/mobile apps, Slack issues rotating tokens even if app-level token rotation is not enabled. In that case, refresh tokens expire after 30 days; never assume refresh tokens live forever. Enabling PKCE is a one-way configuration change in Slack, so test callbacks, code verifiers, and refresh lifecycles before enabling in production.

For Java/Spring backends using HTTPS redirect URIs and a client secret, keep the client secret on the server. If you have public clients, never embed the client secret in desktop/mobile apps; use PKCE per Slack guidance and store refresh tokens using platform-appropriate secure storage.

## 17. User tokens must be refreshed per user

If an app uses user tokens, a single installation can have multiple user authorizations. Each user token has its own scopes, access token, refresh token, and expiry.

Example:

~~~text
Workspace T012
  |
  +--> Bot credential
  |
  +--> User U100 credential
  |
  +--> User U200 credential
  |
  +--> User U300 credential
~~~

When refreshing a user token:

- Look up the credential by `installation_id + user_id`.
- Use that specific user's refresh token.
- Verify the response has `token_type = user`.
- Store the new token pair and expiry in the matching record.
- Never overwrite the installation's bot credential.
- If a user revokes permission, mark that user credential inactive.

For standard channel notifications, do not acquire a user token just because that user installed the app. Using a bot token lets the app send under its bot identity without depending on the installer's personal account lifecycle.

## 18. App-level tokens and Socket Mode

If using Socket Mode, the app needs an app-level token with an appropriate scope such as `connections:write`. An app-level token does not represent a workspace and cannot be used to post messages to channels.

If app-level token rotation is enabled:

- Store access tokens and refresh tokens in an app credential store keyed by `app_id`.
- Refresh via `oauth.v2.access` with `grant_type=refresh_token`.
- Update the new token pair as a single unit.
- Coordinate when to swap the app-level token and manage the WebSocket connection lifecycle.
- Avoid dropping active connections during token swaps; leverage Slack's token overlap policy and verify client behavior.

If the application sends notifications solely via the Web API without Socket Mode, do not create an app-level token just to call `chat.postMessage`.

## 19. Revoke, uninstall, and reinstall

Distinguish revoking a single token from uninstalling the app.

- `auth.revoke` can revoke a single token. With token rotation enabled, Slack allows revoking an individual rotating token without necessarily deleting the entire installation.
- `apps.uninstall` removes the app from the workspace/organization and revokes all tokens associated with that installation.
- When a user revokes permissions or a workspace admin uninstalls the app, the application must update installation status and stop sending with those credentials.
- If a refresh token is revoked or the installation no longer exists, stop infinite retries; prompt an OAuth reinstallation flow.

Upon uninstall:

1. Mark the installation `REVOKED` or `UNINSTALLED`.
2. Stop claiming notification jobs for that installation.
3. Disable associated bot/user credentials.
4. Evict token/client caches.
5. Handle Incoming Webhook URLs and routing destinations per retention policy.
6. Record a token-free audit event.
7. If the user reinstalls, create or update the installation record and store new credentials.

Never substitute another workspace's credential for an uninstalled installation.

## 20. Testing token rotation

Test both token lifecycle logic and behavior when Slack or the database fails.

| Scenario | Setup | Expected result |
|---|---|---|
| Refresh succeeds | Response has new access/refresh and `expires_in` | Both saved as pair; version incremented |
| Old refresh token reused | Token already rotated | Old token not reused; error handled per policy |
| Two workers refresh concurrently | Same `credential_id` and `token_version` | Only one worker calls OAuth |
| Access token still valid | Scheduler runs early | No refresh performed |
| Access token nearing expiry | `now` passes refresh threshold | Refresh scheduled/executed |
| HTTP 429 | OAuth API returns `Retry-After` | Retries at appropriate time |
| HTTP 5xx | Temporary Slack failure | Backs off and preserves safe state |
| Timeout with unknown outcome | Request may have been processed by Slack | Marked as needing reconciliation |
| Database write fails | Slack already returned new tokens | Old pair not treated as if refresh never happened |
| Workspaces A and B | Two installations of the same app | Each workspace uses independent credentials |
| User token and bot token | Same installation | Refreshed and saved per principal/type |
| Enterprise installation | `team_id` may be absent | Resolved via enterprise installation key |
| Uninstall | Installation removed | Stops sending and disables credentials |
| Reinstall | Workspace reinstalls app | Saves new installation/credentials |
| Token rotation migration | Using long-lived token | Exchanged once; new token verified |
| Bolt installation store | App restarts after refresh | New token persists across restarts |

Use `Clock.fixed` to test expirations and refresh margins. Mock the OAuth endpoint to verify form requests, `ok: false` responses, HTTP 429, timeouts, and missing-field responses. Never use production tokens in unit tests or fixtures.

For integration tests, use dedicated test workspaces and tokens. Never print tokens to the console when tests fail.

## 21. Metrics and operations

Monitor credential lifecycles to detect installations at risk of losing notification capability.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `slack_oauth_credentials_active` | Number of active credentials |
| `slack_oauth_token_expiry_seconds` | Time remaining until expiration |
| `slack_oauth_refresh_attempt_total` | Total refresh attempts |
| `slack_oauth_refresh_success_total` | Total successful refreshes |
| `slack_oauth_refresh_failure_total` | Total failed refreshes |
| `slack_oauth_refresh_lock_contention_total` | Number of lock contentions across workers |
| `slack_oauth_refresh_unknown_total` | Credentials with unknown refresh outcomes |
| `slack_oauth_reauthorization_required` | Installations needing reinstallation/reauthorization |

Do not use `team_id`, `user_id`, tokens, or webhook URLs as high-cardinality or sensitive metric labels. Aggregate metrics by token type and status; detailed logs should use controlled internal IDs.

Alert when:

- Credentials have little time left without any refresh attempt.
- Refreshes fail consecutively.
- An installation transitions to `REAUTH_REQUIRED`.
- `REFRESH_UNKNOWN` counts increase.
- A credential is refreshed abnormally often.
- A workspace lacks valid credentials while notification jobs remain queued.

## 22. Common design mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Storing only the access token | Cannot refresh when token expires | Store the new refresh token after every refresh |
| Reusing old refresh tokens | Slack rejects subsequent refreshes | Replace the refresh token after every successful response |
| Refreshing right at expiration | Business requests fail mid-refresh | Refresh ahead of expiry with a safety margin |
| Multiple workers refreshing together | One consumes the token; others fail | Single-flight lock per credential |
| Saving access and refresh tokens separately | Crash can leave mismatched token pair | Update the pair in a single transaction |
| Storing plaintext tokens | Database leak exposes credentials | Encrypt via KMS/envelope encryption |
| One bot token for all workspaces | Sends to wrong workspace or fails auth | Resolve installation before retrieving token |
| Using user tokens for all alerts | Tied to personal accounts | Prefer bot tokens when appropriate |
| Using app-level token to post messages | Wrong credential/API type | Use bot token for Web API messaging |
| Using OAuth refresh on webhook URLs | Wrong credential lifecycle | Manage webhook URLs as dedicated destination secrets |
| Refreshing too often | Can exceed the two-active-token limit | Refresh only based on expiry and margin |
| Ignoring `expires_in` | Miscalculated expiration times | Compute from actual response |
| Ignoring uninstalls | Keeps trying to send on removed installations | Disable credentials and routing |
| Logging full OAuth requests | Leaks client secrets and refresh tokens | Redact bodies, headers, and exceptions |

## 23. Checklist before enabling rotation in production

- [ ] Bot, user, app-level tokens, and webhook URLs are classified separately.
- [ ] Each installation is identified by app/workspace/Enterprise.
- [ ] Persistent installation store is in place.
- [ ] Access tokens and refresh tokens are stored encrypted.
- [ ] Token type, scopes, `expires_at`, and `token_version` are persisted.
- [ ] Client secret is stored in a secret manager.
- [ ] Refresh worker is deployed before enabling rotation.
- [ ] Refresh margin and jitter are configured.
- [ ] Lock/lease prevents concurrent refreshes.
- [ ] New token pairs are saved within a single transaction.
- [ ] SDK client caches invalidate after token rotation.
- [ ] Handling is implemented for 429, 5xx, timeouts, and invalid/revoked refresh tokens.
- [ ] Process exists for `REFRESH_UNKNOWN` and prompting reauthorization.
- [ ] `oauth.v2.exchange` is tested for existing long-lived tokens.
- [ ] At least two consecutive refresh cycles are tested.
- [ ] Multiple workspaces and separate user tokens are tested.
- [ ] App-level tokens are verified if Socket Mode is used.
- [ ] No credentials are logged or committed.
- [ ] Uninstall and reinstall flows are tested.
- [ ] Alerts exist for expiration, refresh failures, and reauthorization required.

## 24. Principles to apply

Each Slack installation must maintain its own credentials by workspace or Enterprise; user tokens also require user identity, while app-level tokens are app-scoped. With token rotation, access tokens expire after 12 hours under current Slack configuration and refresh tokens are single-use. Every refresh must persist the new access token, new refresh token, and expiry as an atomic pair.

Schedule refreshes ahead of expiration based on `expires_in`, lock refreshes per credential so multiple workers cannot consume the same refresh token, encrypt tokens at rest, and never log secrets. When a response or database write has an unknown outcome, do not blindly retry using the old refresh token; reconcile or prompt reinstallation if new credentials cannot be recovered.

Keep OAuth lifecycles separate from Incoming Webhook URLs. Use bot tokens for per-installation notifications when appropriate, user tokens only when user permissions are required, and app-level tokens for app-level APIs like Socket Mode. This design keeps notifications flowing reliably across multiple workspaces without depending on a single long-lived token or a single installation.

## 25. Official references

- [Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack OAuth v2 access](https://docs.slack.dev/reference/methods/oauth.v2.access/)
- [Slack OAuth v2 exchange](https://docs.slack.dev/reference/methods/oauth.v2.exchange/)
- [Slack token types](https://docs.slack.dev/authentication/tokens/)
- [Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Using PKCE](https://docs.slack.dev/authentication/using-pkce/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
- [Bolt for Java app distribution and OAuth](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack security best practices](https://docs.slack.dev/concepts/security/)

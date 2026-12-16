# Revoked, expired, or invalidated tokens after installation changes

When a Java/Spring application stops sending Slack notifications, the cause may be an expired token, a revoked token, missing permissions, or a credential no longer bound to an active installation. These scenarios exhibit similar symptoms but require different fixes. Continuously retrying a revoked token only increases error volume and can back up the notification queue.

In the `SUPPORT_NOTIFICATION_SLACK` module, the backend may deliver notifications via Incoming Webhooks or the Slack Web API using a bot token. This lesson focuses on credential lifecycle: recognizing invalidated tokens, handling token rotation, reacting to app uninstalls or permission changes, re-verifying installations, and safely restoring delivery. You must distinguish bot tokens, user tokens, Incoming Webhook URLs, OAuth client secrets, and Signing Secrets because they serve distinct purposes and cannot replace one another.

## 1. Distinguishing expiration, revocation, and missing permissions

An unusable credential does not always mean the token expired. Classify by root cause before deciding whether to refresh, reinstall the app, or fix configuration.

| Status | Common causes | Resolution path |
|---|---|---|
| Access token expired | App has token rotation enabled and the token's lifetime ended | Use the refresh token via Slack's OAuth flow, save the new token, then retry once |
| Token revoked | User or admin revoked permissions, app was uninstalled from workspace, or token was revoked | Mark installation as needing re-authorization; do not retry with the old token |
| Missing scope | API requires a scope not granted by the workspace for that token type | Add the required scope, request reinstallation/re-authorization, then update the installation |
| Missing channel access | Bot not invited to channel, channel archived, or workspace policy blocks the action | Check channel ID, membership, and policy; do not refresh tokens to fix this error |
| Wrong token type | Calling an API with a user token when a bot token is required, or vice versa | Select the right token and check corresponding scopes |
| Misconfigured credential | Secret truncated, copied from wrong environment, token from another workspace, or stale config | Cross-check installation and secret store, then update with accurate configuration |

Keep three concepts separate:

- **Authentication:** whether Slack recognizes the credential and identifies the token's identity.
- **Authorization:** whether the token holds required scopes and the installation has rights to the target resource.
- **Membership:** whether the bot or user has access to the specific channel.

For example, a bot token can authenticate successfully while `chat.postMessage` still fails because the bot was not invited to a private channel. Conversely, if the bot is in the channel but the token was revoked, membership will not make the request succeed.

## 2. Slack credentials have different lifecycles

| Credential | What is it used for? | When invalidated |
|---|---|---|
| Bot access token | Calls Web APIs under bot identity, e.g. `chat.postMessage` | Refresh if token rotation is enabled and the refresh token is valid; if revoked, reinstallation/re-authorization is required |
| User access token | Calls APIs under an authorizing user's identity | Depends on the user, permissions, and token setup; may require asking the user to re-authorize |
| Refresh token | Exchanges for a new access token when token rotation is enabled | If expired, revoked, or already rotated/superseded, the authorization flow must be re-run |
| Incoming Webhook URL | Sends messages to a linked channel | Has no refresh flow like OAuth access tokens; create/authorize a new webhook and replace the secret |
| OAuth client secret | Exchanges authorization codes or refresh tokens on the backend | If rotated or misconfigured, OAuth exchange/refresh fails; update the app secret |
| Slack Signing Secret | Verifies requests sent from Slack to your endpoint | If changed, update the webhook/event verification secret; it does not replace a bot token or grant Web API access |

Never store all credentials in a generic field like `SLACK_TOKEN`. Store them by type, workspace/enterprise, and purpose. This prevents accidentally using a refresh token as a bot token, a user token for bot operations, or a Signing Secret for API calls.

## 3. Token rotation and access token lifetime

Slack supports token rotation for apps and installations configured with this mechanism. When rotation is enabled, access tokens expire and Slack issues a refresh token for the backend to obtain new access tokens. The OAuth response includes lifetime details such as `expires_in`; the application should rely on the value Slack returns rather than hardcoding a fixed duration.

General workflow:

1. The backend receives an access token and refresh token upon completing OAuth or a previous refresh.
2. Persist both tokens securely alongside the access token's expiration timestamp and corresponding installation.
3. Before the access token expires, a coordinated process runs a refresh against Slack's OAuth endpoint.
4. When Slack returns success, save the new access token, new refresh token, and new expiration as an atomic update.
5. Subsequent API calls use the new access token.

```mermaid
sequenceDiagram
    participant Worker as Spring worker
    participant Store as Installation store
    participant Slack as Slack OAuth
    Worker->>Store: Read access token and expires_at
    alt Access token still valid
        Store-->>Worker: Return current token
    else Near expiration or expired
        Store-->>Worker: Current refresh token
        Worker->>Slack: oauth.v2.access with grant_type=refresh_token
        Slack-->>Worker: New access token, new refresh token, expires_in
        Worker->>Store: Atomically save latest token pair
        Store-->>Worker: Confirm update
    end
    Worker->>Slack: Call Web API with valid access token
```

A refresh token is also a secret capable of minting new tokens. Protect it at the same level as an access token. When Slack issues a new refresh token, save it immediately upon a successful refresh. Never keep using an old refresh token once Slack has rotated it.

### Preventing two workers from refreshing simultaneously

If two workers simultaneously detect that an access token is about to expire and both use the same refresh token, one request may succeed while the other fails because the refresh token has already been replaced. The system might accidentally overwrite the new token with stale results or mark the installation broken even though the first refresh succeeded.

Use a per-installation synchronization mechanism, such as a distributed lock, optimistic versioning, or a conditional database update. Only one worker may refresh at a time. When saving the result, update access token, refresh token, `expires_at`, and version inside a single transaction. Other workers should re-read the latest record before deciding to refresh.

### Proactive refresh and bounded retries

Do not wait until the exact moment of expiration to refresh. Set an early refresh threshold accounting for network latency and processing time, without refreshing overly frequently. Use `expires_in` from Slack to compute `expires_at` using server time; subtract a configurable buffer to avoid sending tokens right at expiration.

If a refresh fails due to transient network errors, retry within bounds using backoff and jitter. If Slack indicates the refresh token is invalid, revoked, or the installation is no longer authorized, transition to a state requiring reinstallation. Never infinitely retry the same refresh token.

## 4. Refreshing tokens with OAuth v2 in Spring

When token rotation is enabled, the backend calls the OAuth v2 access endpoint with `grant_type=refresh_token`, the active refresh token, client ID, and client secret. The client secret and refresh token must only be transmitted from the backend over HTTPS.

Condensed example using `WebClient`:

```java
@Service
public class SlackOAuthRefreshClient {
    private final WebClient webClient;
    private final String clientId;
    private final String clientSecret;

    public SlackOAuthRefreshClient(
            WebClient.Builder builder,
            @Value("${integrations.slack.client-id}") String clientId,
            @Value("${integrations.slack.client-secret}") String clientSecret) {
        this.webClient = builder.baseUrl("https://slack.com").build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public Mono<SlackRefreshResponse> refresh(String refreshToken) {
        return webClient.post()
                .uri("/api/oauth.v2.access")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromFormData("grant_type", "refresh_token")
                        .with("refresh_token", refreshToken)
                        .with("client_id", clientId)
                        .with("client_secret", clientSecret))
                .retrieve()
                .bodyToMono(SlackRefreshResponse.class)
                .flatMap(response -> response.ok()
                        ? Mono.just(response)
                        : Mono.error(new SlackOAuthException(response.error())));
    }
}
```

`SlackRefreshResponse` and `SlackOAuthException` are illustrative internal types. Your DTO must map actual response fields such as `ok`, `access_token`, `refresh_token`, `expires_in`, `scope`, and `token_type`; validate `ok` and the presence of required fields before persisting. Production code must also handle HTTP errors, timeouts, response parsing errors, and keep bodies containing credentials out of logs.

After a successful refresh, update the new token pair in the installation store. Never replace only the access token while ignoring the new refresh token. If the app serves multiple workspaces, look up the right refresh token using an installation key such as `team_id` or the appropriate enterprise identifier; never use one workspace's token for another workspace.

## 5. Verifying tokens and classifying API errors

When you suspect a token is no longer valid, call `auth.test` with the exact token under inspection. A successful response confirms Slack recognizes the token and returns identity details such as the corresponding workspace and user/bot. `auth.test` does not prove the token has scopes for all methods, that the bot is in every channel, or that a given business operation will succeed.

Example using the Slack Java SDK:

```java
MethodsClient methods = Slack.getInstance().methods(botAccessToken);
AuthTestResponse response = methods.authTest();

if (!response.isOk()) {
    String error = response.getError();
    // Classify the error and update installation state in the token management layer.
    throw new SlackAuthenticationException(error);
}

String teamId = response.getTeamId();
String botUserId = response.getUserId();
```

This snippet illustrates token verification; imports and response types should match the Slack Java SDK version managed in your project. Never log `botAccessToken`. You can run verification at worker startup, upon detecting authentication errors, or inside a rate-limited health check; avoid calling `auth.test` before every message if that adds unnecessary load.

The Slack Web API can return business errors in JSON with `ok: false` and an `error` field even when the HTTP status does not convey the full cause. Therefore, inspect both HTTP status and response body according to your SDK/client. Never treat every HTTP 200 as a successful operation.

| Error code or symptom | How to interpret | Appropriate action |
|---|---|---|
| `invalid_auth` | Credential rejected or invalid in request context | Check token, token type, workspace, and configured secret; if rotation is active, check expiration/refresh |
| `token_revoked` | Token has been revoked | Mark installation as needing re-authorization; do not retry the old token |
| `token_expired` if returned by the API | Access token has expired | Attempt refresh if installation supports token rotation and refresh token is valid |
| `not_authed` | Request is missing required authentication info | Check headers/tokens passed into the client |
| `missing_scope` | Token authenticated but lacks the scope for the method | Add the scope to the right token type and reinstall the app for approval |
| `account_inactive` | Associated account is inactive or deactivated | Inspect user token and user status; switch to a bot token if user identity is unnecessary |
| `channel_not_found` or channel access error | Wrong channel ID, channel does not exist, or bot lacks access | Check channel ID, workspace, and membership |
| `ratelimited` or HTTP 429 | Rate limit exceeded | Honor `Retry-After` and throttle the queue; never swap tokens to bypass rate limits |

This error list is only a classification guide. Specific codes vary by API method and version. Preserve the exact Slack error code for diagnostics and do not assume every `invalid_auth` can be refreshed. Revoked tokens require re-authorization, whereas tokens merely expired under rotation can be refreshed.

## 6. App uninstalled, token revoked, or workspace changed

When a user or admin uninstalls the app from a workspace, the installation is no longer authorized as before. Bot tokens and installation-bound permissions may be revoked. Events such as `app_uninstalled` can help the backend update installation status if the app is configured to receive those events; still handle API errors directly because callbacks are not always the sole source for detecting state changes.

When signaled that the app was uninstalled or Slack confirms the token is revoked:

1. Mark the installation as `UNINSTALLED` or `REAUTH_REQUIRED` in the database.
2. Stop using the old token and stop retrying queued messages with that credential.
3. Retain necessary metadata so administrators know which workspace needs reinstallation; do not keep revoked tokens around for retries.
4. Notify the integration owners via approved operational channels.
5. Ask an authorized person to reinstall the app and approve the required permissions.
6. Receive the new installation/token, verify workspace, scopes, and bot user ID, then return the installation to active status.
7. Replay only still-valid notifications according to business policy; avoid dumping all stale alerts and flooding the channel.

If a user revokes a user token, only flows relying on that user token are affected. The installation's bot token may continue working. Store and handle status separately per token type rather than disabling the entire app simply because one user token became invalid.

### When the app is reinstalled

Reinstallation may issue new tokens or installation metadata. Update the installation per workspace, and do not pair new tokens with stale metadata if the workspace or bot user identity changed. Verify the actually granted scopes from the OAuth response; do not assume all declared scopes were approved.

If the installer declines new permissions, keep the installation marked as lacking support for the new feature and clearly report which scopes are missing. Do not repeatedly prompt for reinstallation before the admin agrees. Existing features may continue running if older permissions remain active; toggle feature availability based on actual granted permissions.

## 7. Changing scopes or OAuth configuration

When adding scopes—such as expanding from posting messages to reading channel details—update Bot Token Scopes or User Token Scopes for the right token type, then perform the reinstallation/re-authorization flow so the workspace approves them. Old tokens do not automatically acquire new permissions simply because app settings changed.

After reinstallation:

- Persist the actual granted scope lists separately for bot tokens and user tokens.
- Verify the new token via `auth.test` and execute a minimal API call corresponding to the newly added permission.
- Update worker caches or secret references so old tokens are no longer used.
- Monitor `missing_scope` and channel-permission errors during rollout.
- Enable new features only once the corresponding installation holds all required permissions.

When removing unused scopes, also verify permission status after reinstallation and audit dependent flows. Do not assume removing a scope on the configuration page immediately revokes that permission from active running tokens.

Changing the OAuth client secret is a separate event: it affects authorization code exchanges and token refreshes. When rotating the client secret, roll out the new secret following security workflows, test OAuth/refresh in staging, and avoid running parallel instances with inconsistent config. The Signing Secret verifies incoming requests from Slack; changing the Signing Secret does not rotate bot tokens or add scopes to Web API tokens.

## 8. Invalidated Incoming Webhook URLs

An Incoming Webhook URL is a credential for posting messages to a linked channel, not an OAuth access token. It has no refresh token and cannot be verified with `auth.test` like a bot token. When the URL is revoked, the webhook is deleted, or the app is uninstalled, send requests may receive error responses from Slack.

Webhook recovery workflow:

1. Verify the URL is pulled from the right environment's secret store and has not been truncated or swapped with another workspace's URL.
2. Check app and webhook status in Slack configuration.
3. If the webhook was revoked or is no longer provisioned, ask an authorized person to re-authorize the channel and obtain a new URL.
4. Update the new secret in the secret manager, roll out configuration to the sender, and test in a sandbox channel.
5. Revoke the old URL if it still exists and audit logs to check for potential exposure.

Never attempt to refresh a webhook URL using an OAuth refresh token. The two credential types have distinct issuance and revocation mechanisms. If you need dynamic channel selection or API-based token/scope inspection, consider migrating delivery to the Slack Web API with a bot token.

## 9. Designing installation state in the application

To prevent every service from interpreting errors differently, manage the installation lifecycle centrally. For example, a record may use the following states:

| State | Meaning | Sender behavior |
|---|---|---|
| `ACTIVE` | Credential is valid and required permissions are verified | Allow sending per policy |
| `REFRESH_REQUIRED` | Access token is near expiration or expired, while refresh token remains usable | Coordinate a single locked refresh |
| `REFRESHING` | A worker is currently refreshing the installation | Other workers wait or re-read the record after update |
| `REAUTH_REQUIRED` | Token revoked, refresh token invalid, or required scopes unapproved | Stop sending and request reinstallation/re-authorization |
| `UNINSTALLED` | App has been uninstalled from the workspace | Halt all calls using this installation |
| `SUSPENDED` | Paused per operational or administrative policy | Do not enqueue new messages until re-enabled |

These state names are an internal design, not statuses returned by Slack. State transitions should capture reason, timestamp, workspace, token type, and latest error code. Never store raw tokens in audit records.

Every notification-sending service should retrieve active credentials through an installation-management layer. This layer selects the right workspace, checks status, refreshes if allowed, and classifies failures. When a token updates, caches across instances must be refreshed or invalidated by version so other instances do not keep using stale tokens.

## 10. Proper retry strategy on credential failures

Retries are appropriate only for transient faults. For authentication or permission errors, fix the root cause first.

| Error category | Automatic retry? | Action |
|---|---|---|
| Timeout or transient network error | Bounded | Backoff, jitter, and persist indeterminate-outcome state |
| HTTP 5xx | Bounded | Retry per policy; monitor error rate |
| HTTP 429 / rate limit | Yes, after wait | Honor `Retry-After` and rate-limit delivery |
| Access token expired, refresh token valid | After refresh succeeds | Refresh once, save new token, then retry the API call once |
| Token revoked or app uninstalled | No | Transition to `REAUTH_REQUIRED`/`UNINSTALLED`, await reinstallation |
| `missing_scope` | No | Add scope and request workspace approval |
| Bot lacks channel access | No | Fix membership or channel mapping |
| Invalid payload | No | Fix formatter or data before resending |

If a send request times out, you cannot be certain Slack did not already post the message. A retry could create a duplicate. Attach an internal event ID to delivery records, use a queue/outbox, cap retry attempts, and handle indeterminate results cleanly. Once the installation recovers, replay only still-relevant messages and coalesce outdated alerts if appropriate.

## 11. Security and observability for the credential lifecycle

- Store access tokens, refresh tokens, webhook URLs, client secrets, and Signing Secrets in a secret manager or encrypted vault; restrict read access by service and environment.
- Never write tokens, webhook URLs, refresh tokens, or client secrets into logs, exceptions, traces, metric labels, or support tickets.
- Record `team_id`, token type, granted scopes, `expires_at`, installation version, status, and error code; avoid storing secret material.
- Track refresh success/failure counts, installations needing re-authorization, tokens nearing expiration, `invalid_auth`, `token_revoked`, `missing_scope` errors, and queued messages held back.
- Alert before batches of installations require simultaneous refreshes or when a workspace enters `UNINSTALLED`.
- Maintain rotation and revocation procedures for suspected exposure. After updating secrets, confirm instances pick up new values and evict stale caches.
- Keep an audit trail for install, reinstall, scope change, refresh, revoke, and uninstall events; store only necessary metadata.

Health checks should inspect installation state and may call `auth.test` at a reasonable cadence. Never let health checks post real messages to channels. A token can be valid while message-sending APIs still fail due to missing scopes or channel access, so run functional tests separately in a test environment.

## 12. Testing token invalidation scenarios

Test with mocked OAuth/API clients to simulate responses without using production tokens:

- Valid access token: API call succeeds with no redundant refresh.
- Access token near expiration: only one worker refreshes the installation; others use the new result.
- Successful refresh: access token, refresh token, and `expires_at` update atomically.
- Invalid or revoked refresh token: installation moves to `REAUTH_REQUIRED` with no infinite retry.
- Two workers refreshing concurrently: new token is never overwritten by stale results.
- API returns `invalid_auth`, `token_revoked`, `missing_scope`, or `account_inactive`: classified accurately and handled properly.
- `auth.test` succeeds but sending to an unauthorized channel fails: reports separate membership/channel permission error.
- App uninstalled: installation moves to `UNINSTALLED`, sender halts delivery, and queue stops replaying with the old token.
- Reinstall: stores accurate workspace, token type, bot user ID, and new scopes; sender uses the new version.
- Webhook URL revoked: does not call OAuth refresh; requests a new URL and updates the secret.
- Client secret or Signing Secret rotated: test OAuth and inbound signature verification separately without confusing them with bot tokens.
- Logs, traces, and exceptions contain zero credentials.

After mocked tests, use a test workspace to verify reinstallation and posting to a test channel. Never test by intentionally revoking production tokens or flooding operational channels with failing messages.

## 13. Recovery runbook when notifications stop sending

When Slack alerts stop delivering, on-call engineers can follow these steps in order:

1. Identify the workspace, installation, credential type, and timestamp when requests started failing.
2. Read the HTTP status alongside the Slack error code; run `auth.test` if using a Web API token.
3. If the access token expired and rotation is enabled, refresh once using installation locking; update both access token and refresh token.
4. If the token is revoked, the app was uninstalled, or the refresh token is invalid, halt retries and ask an authorized person to reinstall/re-authorize the app.
5. If a scope is missing, cross-check the API method, add the right scope to the right token type, and reinstall.
6. If the bot lacks channel access, check channel ID, membership, and workspace policies.
7. If an Incoming Webhook failed, check URL status and provision a new webhook if needed; do not apply OAuth refresh.
8. Send a controlled test message, confirm the right channel received it, and update installation status.
9. Process the remaining backlog according to deduplication and notification freshness policies.
10. Document root cause, replaced credentials, affected workspaces, and remediation in the audit log.

## 14. Pre-operations checklist

- [ ] Clearly separated bot tokens, user tokens, refresh tokens, webhook URLs, client secrets, and Signing Secrets.
- [ ] If token rotation is enabled, persisted `expires_in`, `expires_at`, and the new refresh token after every refresh.
- [ ] Implemented locking or concurrency control to prevent multiple workers from refreshing the same installation.
- [ ] Integrated `auth.test` or equivalent checks to diagnose tokens without confusing them with scope/membership checks.
- [ ] Classified `invalid_auth`, `token_revoked`, `missing_scope`, channel errors, and rate limits.
- [ ] Revoked tokens or uninstalled apps transition to re-authorization required and stop retrying.
- [ ] Scope changes follow a reinstallation flow and verify actually granted permissions.
- [ ] Revoked webhook URLs have a re-issuance and replacement flow without using OAuth refresh.
- [ ] Secrets are protected and never appear in logs, traces, or error messages.
- [ ] Queues enforce bounded retries, handle indeterminate timeouts, and avoid replaying stale, noisy alerts.
- [ ] Tested refresh, revoke, reinstall, missing scopes, lost membership, and secret rotation in a test workspace.

A reliable notification system knows what state its credentials are in and selects the matching recovery path. Refresh access tokens when rotation permits, require reinstallation when tokens or installations are revoked, add scopes when permissions are missing, and fix membership when the bot lacks channel access. Accurate root-cause classification lets Java/Spring applications recover quickly without infinite retries or duplicate notifications.

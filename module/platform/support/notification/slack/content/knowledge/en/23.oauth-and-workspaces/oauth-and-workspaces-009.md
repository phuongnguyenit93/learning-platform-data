# Changing scopes, reinstalling, and updating corresponding tokens

When a Slack application needs additional permissions to read events, post messages, or access a new conversation type, simply editing the scope list in source code is not enough. Workspaces that have already installed the app must grant the new permissions through an appropriate OAuth/reauthorization workflow. Once an administrator approves, the backend must verify the installation, persist the exact tokens and scope list Slack actually granted, and update clients and workers using those credentials.

For SUPPORT_NOTIFICATION_SLACK on Java/Spring, distinguish **scope changes and reinstallation** from **refresh token rotation**. Reauthorization/reinstall is the flow for requesting or updating permissions that requires administrator approval; refresh tokens only exchange expiring access tokens within an existing grant. You cannot use a refresh token to add scopes that a workspace has not granted.

## 1. When do scopes need to change?

Scopes are permissions Slack grants to an app or user token. Required scopes depend on the API method, token type, and features the application uses. Examples:

| Need | Scope to consider | Notes |
|---|---|---|
| Send messages with bot token | chat:write | Grant send permission only when the feature requires it |
| Post to public channels the bot hasn't joined | chat:write.public where appropriate | Still check channel policies and app permissions |
| Read messages in public channels | channels:history | Request only if the application genuinely needs to read content |
| Read messages in private channels | groups:history | The bot must have access to the conversation |
| Receive app mentions | app_mentions:read | Requires configuring the corresponding Events API subscription |
| Read user data on behalf of a user | Appropriate user scope | User tokens and bot tokens maintain separate grants |

The scope names above illustrate common needs, not an exhaustive list. Consult documentation for the exact method and token type before requesting permissions. Never ask for broad scopes merely to avoid fixing a configuration error.

Permission updates may be needed when:

- Adding a new feature calling a Slack API method without an existing scope grant.
- Expanding from message sending to reading events or conversation history.
- Adding an Events API subscription that requires new permissions.
- Enabling interactions or features needing a user token instead of a bot token.
- An administrator narrows permissions or reinstalls the app after configuration changes.
- Slack returns `missing_scope` for a method even though the token is still valid.

Scopes belong to an authorization grant already approved by Slack. Changing the list in source code, environment variables, or the app manifest does not automatically update already-persisted tokens.

## 2. Distinguishing bot scopes, user scopes, and event subscriptions

Slack OAuth v2 separates permissions for bot tokens and user tokens:

- The `scope` parameter in the authorization request asks for bot scopes.
- The `user_scope` parameter asks for user scopes when the app has features requiring a user token.
- `scope` and `authed_user.scope` in the OAuth response show the respective permissions Slack granted.

Never place user scopes in the bot scope list or vice versa. If the application only sends notifications with a bot token, do not request user scopes just because they appeared in an OAuth example for another feature.

Event subscriptions are also a separate configuration in the Slack app. To receive events, configure event types in Event Subscriptions and ensure the app holds the required scopes. Adding a scope without subscribing to the event will not cause Slack to send that event; subscribing to an event without the needed permissions can also break the workflow.

| Component | Role | What to verify when changing |
|---|---|---|
| Bot scopes | Permissions of the bot token | Requested `scope` and `scope` returned by Slack |
| User scopes | Permissions of a user token | `user_scope`, `authed_user.scope`, and user token |
| Event subscriptions | Event types Slack delivers to the app | Event list, request URL/Socket Mode, and matching scopes |
| Interactivity settings | Allows buttons, modals, shortcuts to send payloads | Request URL or Socket Mode and callback handlers |
| App manifest | Declarative app configuration managed as a file | Deployed manifest and actual configuration on Slack |

## 3. Reauthorization/reinstall differs from refresh token rotation

These two workflows serve different purposes:

| Criterion | Reauthorization / reinstallation | Refresh token rotation |
|---|---|---|
| Goal | Obtain admin approval for permissions or update installation | Exchange an expiring access token |
| Can grant new scopes? | Yes, if the admin approves requested scopes | No |
| Requires authorization code? | Yes, via OAuth authorization flow | No; uses refresh token |
| Requires admin interaction? | Usually yes, when permissions must be granted/re-approved | No; workers can auto-refresh |
| Result to persist | Installation/tokens and new grant returned by Slack | New access token, refresh token, and expiry |
| Common errors | `invalid_code`, invalid `state`, admin denied, missing scopes | Refresh token expired/revoked, old token already rotated |

Do not use refresh tokens to fix `missing_scope` when the scope was never granted. Conversely, do not force an administrator to reinstall the app just because an access token is nearing expiration if token rotation is operating normally.

## 4. Preparing before requesting new permissions

Before opening an OAuth flow, update configuration and code so the app is ready for the new permissions:

1. Identify the new API method or event and the minimal required scopes.
2. Update OAuth scopes in the app configuration or manifest.
3. If new events are needed, update Event Subscriptions and confirm corresponding handlers are deployed.
4. Deploy backend code capable of handling new responses/payloads before enabling the feature for tenants.
5. Update the admin UI to explain the new permissions and why they are needed.
6. Provide an "Update Slack Permissions" flow so an authorized admin of the right tenant can initiate OAuth.
7. After the grant is updated, enable the new feature only after actual scope verification succeeds.

Never enable a feature based solely on desired configuration. If the administrator cancels the consent screen or grants insufficient permissions, the tenant must remain in a permissions-update-needed state; existing features can continue running if the old grant remains valid.

## 5. Creating an OAuth authorization request with `state`

When an administrator chooses to update permissions, the backend generates a random, single-use `state` bound to:

- The authenticated administrator.
- The `tenant_id` they are authorized to manage.
- The `installation_id` being updated.
- The expected workspace/enterprise.
- The bot and user scopes to request.
- An expiration timestamp and whether it has been consumed.

Then redirect to the Slack OAuth v2 authorization endpoint. Logical URL example:

~~~text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,app_mentions:read
  &user_scope=
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_ONE_TIME_STATE
~~~

The example illustrates bot scopes; if the app needs user scopes, populate `user_scope` with the minimal list. Actual URLs must be properly URL-encoded. Never put bot tokens, refresh tokens, signing secrets, or confidential tenant IDs in URLs.

`state` prevents CSRF and binds the callback to the exact admin session. It must be generated with a cryptographic random source, stored server-side, given a short TTL, compared securely, and consumed once. Never use `tenant_id` as `state` or merely encrypt the tenant ID and treat it as secure state.

## 6. Handling the OAuth callback and verifying the installation

Slack redirects to the callback with an authorization `code` and `state`. The backend must:

1. Verify the internal user is still authenticated and authorized to manage the tenant.
2. Look up `state`, verify it is unexpired/unused, and consume it atomically.
3. Confirm the state binds to the installation being updated.
4. Exchange the authorization code via the Slack OAuth v2 access endpoint.
5. Verify the response `ok`, bot token, team/enterprise identity, installation type, and granted scopes.
6. Compare the identity Slack returned against the workspace/enterprise expected by `state`.
7. Verify required scopes were actually granted.
8. Encrypt credentials and update the installation transactionally.
9. Invalidate caches and run a health check before enabling the new feature.

Never hold a database transaction open while calling the Slack OAuth endpoint. OAuth codes are short-lived and bound to the exchange step; do not blindly retry a code after a timeout. If it is uncertain whether the exchange succeeded, reconcile callback/state status and initiate a fresh authorization flow when needed.

### Verifying identity before persisting

Never trust `team_id` or `enterprise_id` from callback query parameters. Use the identity in the OAuth response after exchange succeeds:

- A workspace installation must match the `team_id` expected by `state`.
- An enterprise installation must match the enterprise context and workspace mappings allowed by the product.
- Never bind an installation to a different tenant merely because workspace names match.
- If the response belongs to another tenant or workspace, abort the callback and write a redacted audit event.

If `team_id` is absent in an enterprise installation response, do not fabricate a team ID. Verify the enterprise identity and workspace mappings according to the installation mode your application supports.

## 7. Reading actual scopes returned by Slack

Requested scopes are not proof of granted scopes. After `oauth.v2.access`, inspect the corresponding scope fields:

- `scope`: bot scopes granted to the bot token.
- `authed_user.scope`: user scopes granted to the user token, if the response includes user authorization.
- `authed_user.access_token`: user token if requested by the app and returned by Slack.
- `access_token`: bot access token in the installation response.
- `refresh_token` and `expires_in`: rotation metadata if the app/token grant uses token rotation.
- `team`, `enterprise`, and `is_enterprise_install`: installation identity/context.

Responses vary by installation type, token, and OAuth configuration. Parse against the actual schema, tolerate absent optional fields, and validate the token type needed by your features. Do not assume every response includes a user token or refresh token.

Example scope checker:

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

public final class SlackScopePolicy {
    private SlackScopePolicy() {}

    public static Set<String> parseScopes(String scopeValue) {
        if (scopeValue == null || scopeValue.isBlank()) {
            return Set.of();
        }
        return Arrays.stream(scopeValue.split(","))
            .map(String::trim)
            .filter(value -> !value.isEmpty())
            .collect(Collectors.toUnmodifiableSet());
    }

    public static Set<String> missing(
        Set<String> required,
        Set<String> granted
    ) {
        return required.stream()
            .filter(scope -> !granted.contains(scope))
            .collect(Collectors.toUnmodifiableSet());
    }
}
~~~

Example validation:

~~~java
Set<String> requiredBotScopes = Set.of("chat:write", "app_mentions:read");
Set<String> grantedBotScopes =
    SlackScopePolicy.parseScopes(oauthResponse.scope());

Set<String> missing =
    SlackScopePolicy.missing(requiredBotScopes, grantedBotScopes);

if (!missing.isEmpty()) {
    throw new MissingSlackScopesException(missing);
}
~~~

This is illustrative validation for bot scopes. For user scopes, read the user authorization fields separately and compare against required user scopes. Never merge both sets into one undifferentiated list ignoring token ownership.

## 8. Atomically updating tokens and scopes

Once the OAuth exchange succeeds and identity/scopes are valid, the backend must update the installation. A record may store:

| Field | Meaning |
|---|---|
| `installation_id` | Stable internal installation identifier |
| `tenant_id` | Tenant owning the installation |
| `team_id`, `enterprise_id` | Verified Slack identity |
| `bot_access_token_ciphertext` | Encrypted bot token |
| `bot_refresh_token_ciphertext` | Encrypted refresh token, if present |
| `bot_expires_at` | Access token expiration computed from `expires_in` |
| `granted_bot_scopes` | Bot scopes actually returned by Slack |
| `user_access_token_ciphertext` | Encrypted user token, if present |
| `granted_user_scopes` | User scopes actually returned by Slack |
| `token_version` | Credential version for cache invalidation |
| `status` | `ACTIVE`, `REAUTH_REQUIRED`, `SCOPE_MISMATCH`, or equivalent |

Never replace an active token before the new response is verified. Safe workflow:

1. Exchange the code and validate the response outside any transaction.
2. Encrypt new tokens in application memory.
3. Open a short transaction, locking the installation or checking version.
4. Verify the installation still belongs to the expected tenant/workspace and has not been revoked.
5. Update token, refresh token, expiry, scopes, and `token_version` together.
6. Commit the transaction.
7. Invalidate stale caches/clients and notify workers to use the new version.

If saving the new token fails, preserve the old state per policy and do not report permission update success. If required scopes were not granted, save `SCOPE_MISMATCH` or `REAUTH_REQUIRED` without enabling the new feature.

### Example installation update service

The code below illustrates boundaries between the OAuth client, policy, and repository. Interfaces are internal components; Slack SDK adapters must map the actual response of the version in use:

~~~java
public class SlackReauthorizationService {
    private final OAuthCodeExchanger oauth;
    private final OAuthStateStore states;
    private final TenantAuthorization authorization;
    private final InstallationRepository installations;
    private final CredentialEncryptor encryptor;
    private final SlackScopePolicyService scopePolicy;
    private final SlackClientCache clientCache;

    public void complete(
        AuthenticatedAdmin admin,
        String code,
        String state
    ) {
        OAuthState saved = states.consumeValid(state);
        authorization.requireCanManageInstallation(
            admin.userId(),
            saved.tenantId(),
            saved.installationId()
        );

        SlackOAuthResult result = oauth.exchange(code);
        validateExpectedSlackIdentity(saved, result);
        scopePolicy.requireGrantedScopes(result, saved.requestedScopes());

        EncryptedTokenSet tokens = encryptor.encrypt(result.tokenSet());

        installations.replaceCredentialsAtomically(
            saved.tenantId(),
            saved.installationId(),
            saved.expectedInstallationVersion(),
            result.identity(),
            tokens,
            result.grantedScopes(),
            result.expiresAt()
        );

        clientCache.evict(saved.installationId());
    }

    private void validateExpectedSlackIdentity(
        OAuthState state,
        SlackOAuthResult result
    ) {
        if (!state.matchesSlackIdentity(result.identity())) {
            throw new IllegalStateException(
                "Slack OAuth response does not match the expected installation"
            );
        }
    }
}
~~~

`replaceCredentialsAtomically` should use optimistic locking or row locking to prevent a stale callback from overwriting newer credentials. Never pass plaintext tokens into logs or exceptions. If Slack returns new webhook credentials, update them separately per installation and target channel after verifying the response.

## 9. Token rotation is a separate flow

If token rotation is enabled, access tokens expire and Slack returns `expires_in` and a refresh token. When an access token nears expiration, a worker or client resolver uses the refresh token to obtain a new access token. This is not a permission-escalation step.

General refresh flow:

1. Read the active installation and check `bot_expires_at`.
2. Acquire a lock by `installation_id` so only one worker refreshes that installation.
3. Read the current refresh token within a narrow scope.
4. Call the OAuth v2 access endpoint with `grant_type=refresh_token`, client credentials, and the refresh token.
5. Verify response success and matching identity/token owner.
6. Encrypt the new access token and new refresh token.
7. Update both alongside expiry and `token_version` inside one transaction.
8. Invalidate the client cache and release the lock.

Slack can rotate the refresh token on a successful refresh. Therefore, never update only the access token while keeping the old refresh token. If two workers use the same refresh token concurrently, one thread can invalidate the other's refresh token. Use a distributed lock or optimistic version check and commit only a token pair from the same response.

Do not hardcode token lifetimes. Use `expires_in` from the response to compute `expires_at`, apply a buffer before expiration, and handle revoked/expired refreshes by transitioning to a reauthorization-needed state.

### Example token refresh service

~~~java
public class SlackTokenRefreshService {
    private final InstallationRepository installations;
    private final InstallationLock lock;
    private final SlackOAuthClient oauth;
    private final CredentialDecryptor decryptor;
    private final CredentialEncryptor encryptor;
    private final SlackClientCache clientCache;

    public void refreshIfNeeded(InstallationId installationId) {
        lock.withLock(installationId, () -> {
            SlackInstallation current = installations
                .findActive(installationId)
                .orElseThrow();

            if (!current.needsRefresh()) {
                return;
            }

            String refreshToken =
                decryptor.decrypt(current.refreshTokenCiphertext());
            SlackTokenResponse response = oauth.refresh(refreshToken);

            EncryptedTokenSet nextTokens = encryptor.encrypt(
                response.accessToken(),
                response.refreshToken()
            );

            installations.replaceTokenPair(
                installationId,
                current.tokenVersion(),
                nextTokens,
                response.expiresAt()
            );
            clientCache.evict(installationId);
        });
    }
}
~~~

This example assumes `oauth.refresh` calls the right OAuth endpoint and validates the response. If `token_version` changes before commit, the repository must reject the overwrite and the service must re-read the new state. Never infinitely retry a refresh token rejected by Slack.

## 10. Troubleshooting missing scopes after an update

If the API still returns `missing_scope` after an administrator completes reauthorization, inspect in order:

1. Which scope does the called method require per current documentation?
2. Is the request using a bot token or a user token?
3. Was the stored scope granted to the right token type?
4. Did the new OAuth response actually contain that scope?
5. Is the client resolver using the new `token_version` or a stale cache?
6. Is the request using the right workspace/enterprise installation?
7. Did the administrator complete consent and did Slack return full permissions?
8. Are the corresponding event subscriptions or settings enabled?

Never manually edit the scope list in the database just to silence errors. The database must reflect the actual grant Slack returned. If permissions were not granted, keep the new feature disabled or degraded and guide the administrator through authorization again.

## 11. Narrowing or revoking scopes that are no longer needed

Removing a scope from a manifest or new request list does not prove old tokens have lost that permission. Narrowing permissions must follow Slack's appropriate app/installation management process and be verified against actual grants/tokens.

Safe steps:

- Identify unused scopes and remove them from new request configurations.
- Audit which code, event subscriptions, and methods depend on those scopes.
- Perform the permission update/reinstall per the appropriate Slack flow with admin approval.
- Re-verify the scopes Slack returns and the status of old tokens.
- If old tokens must be revoked, run the appropriate revocation workflow after new tokens are active and dependencies are gone.
- Delete or disable old credential data per retention policy without deleting required audit records.

Never call `auth.revoke` as if it merely removes a single scope: revoking a token can render that token unusable. When revoking entire credentials, plan ahead for running workers, caches, and pending jobs before executing.

## 12. Impact on workers, caches, and pending deliveries

When an installation is updated, workers may hold old `MethodsClient` instances or jobs may be waiting in the outbox. Define a transition policy:

- Every installation has a `token_version` or credential version that increments on update.
- Cache keys bind to installation and `token_version`.
- After commit, publish an invalidation event or clear matching caches.
- Workers resolve fresh credentials when starting delivery; never store raw tokens inside jobs.
- Jobs requiring new scopes run only once scopes are verified.
- Jobs not needing new scopes can proceed if the current token/grant remains valid.
- If the installation is revoked or remapped to another tenant, stop related jobs and require reconfiguration.
- Do not resend a notification solely because a token was updated; preserve idempotency keys and delivery state.

If a request is in flight while a token is replaced, its response may arrive after the update transaction. Record outcomes by `notification_id` and attempt ID, never allowing an old worker to overwrite a newer `token_version` or installation status.

## 13. Installation statuses and OAuth error handling

A small state machine helps admin UIs and workers see what stage an installation is in:

| Status | Meaning | Action |
|---|---|---|
| `ACTIVE` | Credentials valid and required scopes granted | Allow authorized features |
| `SCOPE_UPDATE_REQUIRED` | New configuration needs additional scopes | Prompt admin to update permissions |
| `AUTHORIZATION_PENDING` | Waiting for OAuth callback | Keep current token active for now |
| `SCOPE_MISMATCH` | Slack returned fewer scopes than required | Do not enable new features |
| `TOKEN_REFRESH_REQUIRED` | Access token nearing expiry or recoverable refresh error | Refresh per policy |
| `REAUTH_REQUIRED` | Refresh token revoked/expired or grant invalid | Require admin to reauthorize |
| `REVOKED` | Token/installation revoked or app uninstalled | Halt deliveries using this installation |

Errors to classify:

| Error | Handling |
|---|---|
| `invalid_code` or expired/used code | Start a new OAuth flow; never infinitely replay codes |
| Invalid, expired, or consumed state | Reject callback and log security audit |
| Admin cancels consent | Keep old token if still valid; do not enable new scopes |
| Workspace/enterprise mismatch | Refuse saving credentials and alert admin |
| `missing_scope` | Check token type, scope grant, and client cache |
| Refresh token rejected | Transition to `REAUTH_REQUIRED`; stop continuous retries |
| Network error during exchange/refresh | Reconcile state; never save unverified credentials |
| DB save fails after OAuth exchange | Preserve old state, record incomplete callback, and recover via state/idempotency |

Never let a scope update failure break active notifications if they can still be sent with the existing valid grant. You can disable only the new feature while keeping existing features `ACTIVE` per policy.

## 14. Logging, auditing, and observing permission updates

Record audit events whenever permissions or credentials change:

- Tenant and installation ID.
- Administrator who performed the change.
- Before and after bot/user scopes, scrubbed of sensitive data.
- OAuth start time and callback success or failure.
- Old and new `token_version`, without logging tokens.
- Health check status and enabled/disabled features.
- Reason for reauthorization, revocation, or reinstallation.

Never log authorization codes, `state`, client secrets, access tokens, refresh tokens, signing secrets, or response URLs. Never place tokens into metric labels or exception messages.

Useful metrics:

| Metric | Purpose |
|---|---|
| `slack_oauth_reauthorization_total` | Track permission update successes/failures |
| `slack_scope_mismatch_total` | Detect installations missing granted scopes |
| `slack_token_refresh_total` | Track refresh successes/failures |
| `slack_token_refresh_lock_contention_total` | Detect multiple workers racing on refresh |
| `slack_installation_reauth_required` | Count installations needing admin intervention |
| `slack_client_cache_invalidation_total` | Confirm client caches invalidate after changes |

Dashboards must display installation details only to administrators authorized for that tenant. In multi-tenant setups, never let one tenant's admin view scopes or installation history of another tenant.

## 15. Testing scope changes and token updates

Tests must cover both the OAuth flow and delivery behavior after updates:

1. **Valid state:** callback is accepted only when `state` matches the right admin session, tenant, and installation.
2. **State replay:** duplicate callback with an already-consumed `state` is rejected.
3. **Unauthorized admin:** cannot update the installation.
4. **Workspace mismatch:** OAuth response with a different `team_id` than `state` does not save tokens.
5. **Enterprise install:** verify enterprise identity and workspace mapping per installation type.
6. **Complete scopes:** bot scopes returned by Slack include all required scopes.
7. **Missing scopes:** transitions to `SCOPE_MISMATCH` without enabling new features.
8. **Separate bot/user scopes:** user scopes are never used to satisfy bot token checks.
9. **Token swap:** new tokens and new scopes are updated atomically.
10. **OAuth exchange timeout:** unverified tokens are not persisted and codes are not blindly replayed.
11. **Refresh rotation:** new access token, refresh token, and expiry are saved together.
12. **Concurrent refresh:** only one refresh wins; stale workers never overwrite newer `token_version`.
13. **Cache invalidation:** clients after update use the new `token_version`.
14. **Revoke/uninstall:** installation is disabled and new jobs stop using that credential.
15. **Scope removal:** do not assume removing a scope from a manifest revokes old grants/tokens.
16. **Backward compatibility:** existing features keep working if old grants remain valid and policy permits.
17. **Secret redaction:** logs contain no code, `state`, tokens, or client secrets.
18. **Tenant isolation:** updating installation A never alters credentials/caches of B.

Use mocked OAuth clients to test callbacks, token exchanges, and refresh responses. Use repository tests to verify atomic updates and optimistic versioning. Integration tests against a test Slack workspace confirm real consent screens and scope grants; never revoke production tokens for testing.

## 16. Checklist before releasing permission changes

- New methods/events and minimal required scopes are identified.
- Bot scopes, user scopes, and event subscriptions are clearly separated.
- Backend has deployed required handlers before enabling new features.
- Admin UI explains why permissions are needed and requires an authorized admin.
- OAuth `state` is random, has a TTL, binds to tenant/installation, and is single-use.
- Callback verifies admin, `state`, workspace/enterprise identity, and OAuth response.
- Scopes are checked from the grant Slack returns, not assumed from the requested list.
- New tokens, refresh tokens, expiry, and scopes are saved atomically.
- Credentials are encrypted; old caches/clients are invalidated after commit.
- Refresh token rotation is handled separately with locking and atomic token pair updates.
- Workers do not carry raw tokens in queues and resolve the right installation.
- Jobs needing ungranted permissions are held or halted with an explicit status.
- Revocations/uninstalls halt only the target installation without affecting other tenants.
- Tests cover state replay, missing scopes, concurrent refreshes, caches, and tenant isolation.
- Audits/metrics contain no secrets or tokens.

Scope changes are updates to an authorization grant requiring administrator approval; refresh token rotation only maintains access tokens within an existing grant. Request exact bot/user scopes, verify the identity and scopes Slack actually returns, and update credentials, expiry, `token_version`, and caches atomically. Separating these two flows lets Java/Spring applications add permissions to the right workspace, keep active notifications running, and avoid stale tokens or cross-tenant permission leaks.

# `invalid_auth`, `token_revoked`, `account_inactive`, and invalid tokens

When Slack rejects a Web API call due to credentials, the notification system can stop sending in bulk even though workers, queues, and message contents continue functioning normally. Remediation depends on the token type, installation state, and authentication root cause. `invalid_auth`, `token_revoked`, and `account_inactive` have distinct meanings; you cannot lump them all into a single "token expired" error and automatically retry or ask users to reinstall the app.

This lesson belongs to the **Delivery Errors and Results** chapter of module `SUPPORT_NOTIFICATION_SLACK`. The module guides building a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit, covering routing to channels or threads, token protection, rate-limit handling, retries, delivery errors, and testing. The focus here is identifying failing credentials, verifying the right installation, distinguishing expired tokens from revoked tokens, recovering safely, and updating delivery states to avoid duplicate sends or dropped alerts.

After this lesson, you will be able to:

- Distinguish `invalid_auth`, `token_revoked`, `account_inactive`, `token_expired`, and `not_authed`.
- Understand why `invalid_auth` does not always mean a token was revoked.
- Use `auth.test` to verify a token and match workspace/app identity.
- Distinguish bot tokens, user tokens, app-level tokens, and refresh tokens.
- Handle expired access tokens when token rotation is enabled.
- Track `tokens_revoked` and `app_uninstalled` events to update the installation store.
- Design credential states and halt/re-authorization policies in Java/Spring.
- Test authentication errors without exposing tokens or accidentally revoking installations.

## 1. Why classify authentication errors?

A `chat.postMessage` request can fail because a token was truncated during copy, a staging secret was used by mistake, the token belongs to another workspace, an access token expired, the installing user was deleted, or the app was uninstalled from the workspace. These scenarios require different recovery steps.

For example:

- If a secret is missing characters, fix the secret store or deployment configuration.
- If a token is valid but belongs to another workspace, select the right installation for the recipient.
- If a rotated access token expired, use the current refresh token.
- If a token was revoked, an old refresh token may no longer work; re-authorization is required depending on token type and installation state.
- If the workspace or user was deleted, retrying the request cannot restore it.

Retrying an invalid token does not make it valid. Infinite retries also increase log noise, consume rate limits, and mask the actual configuration failure. Workers must halt deliveries for the failing installation, mark an explicit state, and emit controlled operational alerts.

## 2. Distinguishing common authentication errors

The Slack Web API returns errors in the response `error` field. Many methods return HTTP 200 with `ok:false`, so you must read both `ok` and `error`; checking only the HTTP status is insufficient.

| Error | Meaning per Slack | Initial handling |
|---|---|---|
| `invalid_auth` | Credentials are invalid or Slack cannot authenticate the request; may relate to token or IP restrictions | Check token source, token type, secret, installation, and IP allowlist; do not immediately assume app reinstall is needed |
| `token_revoked` | Token is tied to a deleted user/workspace or an uninstalled app in the case of a user token | Mark the corresponding authorization as revoked; check the installation and request OAuth re-authorization if needed |
| `account_inactive` | Bot token belongs to a deleted user or workspace | Block the credential; move installation to `NEEDS_REVIEW` and verify workspace/app lifecycle |
| `token_expired` | Access token has expired | If token rotation is enabled, refresh with the current refresh token; otherwise verify credential type and re-issuance workflow |
| `not_authed` | Request has no authentication token | Check Authorization header, client configuration, and secret injection |
| `not_allowed_token_type` | Token type is not permitted to call that method | Use the right bot/user/app-level token per method documentation |
| `missing_scope` | Valid token lacks the required OAuth scope | Add the scope and complete the appropriate installation/authorization flow again |
| `team_access_not_granted` | Token has not been granted access to the requested workspace | Resolve the right installation or request access for the corresponding workspace |

Slack describes `invalid_auth` as a credential authentication failure; on some methods, this error can also appear when a request originates from a disallowed IP. `auth.test` is a useful diagnostic method because it checks authentication and returns the token's identity. <https://docs.slack.dev/reference/methods/auth.test/>

Do not treat the table above as a one-to-one mapping between error code and a single root cause. Some errors may be returned depending on token type, method, and installation state. Store the original error code along with sanitized request context for investigation.

### Incoming Webhooks have a separate error contract

An Incoming Webhook URL is a private URL bound to a specific app and chosen channel; it is not an OAuth access token and does not send `Authorization: Bearer ...`. Therefore, `auth.test` cannot validate a webhook URL. When sending via webhook, read both the HTTP status and the plain-text response body.

| Webhook response | Meaning | Action |
|---|---|---|
| HTTP 200, body `ok` | Delivery succeeded | Mark delivery `SENT` |
| `invalid_token` | Webhook URL/credential is expired, wrong, or missing | Check secret store and re-issue webhook via app installation if needed |
| `no_active_hooks` | Webhook has been disabled | Stop sending via this URL; reconfigure the webhook |
| `no_service` | Webhook disabled, deleted, or invalid | Stop retrying old URL; inspect installation and recreate if permitted |
| `team_disabled` | Workspace is no longer active | Block deliveries to that workspace and verify lifecycle |
| `action_prohibited` | Administrative policy blocks posting messages | Do not retry until policy changes |
| `invalid_payload` | Invalid JSON/payload | Fix payload before resending |
| `channel_not_found` or `channel_is_archived` | Destination is no longer usable | Fix route or pick a valid channel |

Slack may return HTTP 400, 403, 404, or 410 for webhook failures. Do not classify webhook `invalid_token` as Web API `invalid_auth`; they belong to two different contracts. Slack IP allowlisting for OAuth tokens applies to Web API and SCIM, not Incoming Webhooks. <https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/> <https://docs.slack.dev/concepts/security/>

Example reading the response with the Slack Java SDK:

```java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;

public WebhookDeliveryResult sendWebhook(String webhookUrl, String text)
        throws IOException {
    WebhookResponse response = Slack.getInstance().send(
            webhookUrl,
            Payload.builder().text(text).build());

    if (response.getCode() == 200 && "ok".equals(response.getBody())) {
        return WebhookDeliveryResult.sent();
    }

    return WebhookDeliveryResult.failed(
            response.getCode(), response.getBody());
}
```

`WebhookDeliveryResult` is an application domain result type. When the response is unsuccessful, classify the body/status per the table above; do not include `webhookUrl` in exceptions or logs. An `IOException` may indicate a connection error where it is unclear whether the request reached Slack, so do not blindly retry POST if you do not know whether the webhook already created a message.

## 3. `invalid_auth`: authentication error, insufficient evidence to conclude revocation

`invalid_auth` signals that Slack cannot authenticate the request. Common causes to check:

1. The secret in the environment or secret manager is missing, wrong, truncated, or contains unintended newlines/spaces.
2. The application is using another app's token or a token from another environment.
3. The token belongs to a different workspace/installation than the target workspace.
4. The token type is wrong for the called method, e.g., using an app-level token to call a method requiring a bot token.
5. The token was revoked, replaced, or is no longer accepted by Slack.
6. The request was sent from an IP outside the app/organization allowlist configuration.
7. The Authorization header is malformed, such as missing `Bearer ` or the client failing to attach the header.

Identify token kind from installation metadata and how the application issued the credential; do not rely solely on prefixes. Bot tokens typically start with `xoxb-`, user tokens with `xoxp-`, and app-level tokens with `xapp-`. When token rotation is enabled, access tokens may have an `xoxe.` prefix before the token kind, such as `xoxe.xoxb-...` or `xoxe.xapp-...`. Do not hard-code `startsWith("xoxb-")` checks as the source of permission decisions.

### Diagnostic procedure

When receiving `invalid_auth`, proceed in order:

- Identify the exact app ID, installation ID, workspace ID, and token type selected by the sender.
- Verify the secret exists, has the right secret version, and was not truncated when injected into the process. Never print the token value to logs for comparison.
- Check whether the request actually sends `Authorization: Bearer ...` or if the SDK is using a different token than expected.
- Check the worker's actual egress IP and IP allowlist configuration if the app uses this restriction.
- Call `auth.test` with the credential under investigation to verify authentication and identity.
- If the token is valid but its identity differs from the expected installation, stop sending and fix the mapping; do not use that token for the current tenant.
- Only proceed to refresh or re-authorization workflows once the token state has been classified.

`invalid_auth` is not a reason to automatically call `auth.revoke`, `apps.uninstall`, or delete the installation record. Those operations can invalidate existing credentials and make recovery harder.

## 4. Using `auth.test` to verify token and installation

Slack `auth.test` checks authentication and returns information about the identity represented by the token. This method requires no OAuth scope. For a valid token, the response may contain:

- `team_id`: current workspace.
- `enterprise_id`: Enterprise organization if the workspace belongs to an org.
- `user_id`: user represented by the user token or bot user.
- `bot_id`: bot identity if the token is a bot token.
- `url`, `team`, `user`: additional identity details.

For an invalid token, a typical response is:

```json
{
  "ok": false,
  "error": "invalid_auth"
}
```

Successful bot token example:

```json
{
  "ok": true,
  "url": "https://example.slack.com/",
  "team": "Example Workspace",
  "user": "bot",
  "team_id": "T12345678",
  "user_id": "U12345678",
  "bot_id": "B12345678"
}
```

After `auth.test` returns `ok:true`, compare `team_id` and `enterprise_id` against the installation record. A token may be completely valid yet belong to another workspace; in a multi-tenant system, that is still a serious bug because of the risk of sending data to the wrong organization.

Do not call `auth.test` before every message. Use it after OAuth installation, after detecting an authentication error, in periodic health checks at a reasonable cadence, or after refreshing a token. The method has its own rate limit; checking too frequently adds traffic without improving reliability.

### Verification example with the Slack Java SDK

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.auth.AuthTestResponse;
import java.io.IOException;
import com.slack.api.methods.SlackApiException;

public class SlackCredentialProbe {
    private final MethodsClient methods;

    public SlackCredentialProbe(MethodsClient methods) {
        this.methods = methods;
    }

    public AuthIdentity verify() throws IOException, SlackApiException {
        AuthTestResponse response = methods.authTest(req -> req.build());

        if (!response.isOk()) {
            throw new SlackCredentialException(response.getError());
        }

        return new AuthIdentity(
                response.getTeamId(),
                response.getEnterpriseId(),
                response.getUserId(),
                response.getBotId());
    }
}

public record AuthIdentity(
        String teamId,
        String enterpriseId,
        String userId,
        String botId) {
}
```

`MethodsClient` must be constructed with the token to verify. `AuthIdentity` retains only IDs and does not retain the access token. When `response.isOk()` is false, store the error code and installation reference; do not store the response object if it may contain request context or credentials.

## 5. `token_revoked`: authorization has been revoked

Slack describes `token_revoked` as a token associated with a deleted user/workspace or an uninstalled app when using a user token. This state differs from `token_expired`.

Possible causes of token revocation include:

- A user or administrator revoked the authorization.
- A user uninstalled the app or disconnected Sign in with Slack.
- The associated workspace or user was deleted.
- The app was uninstalled from the workspace and installation tokens were revoked.
- An individual token was revoked via `auth.revoke`.

Appropriate actions:

1. Determine whether the affected token is a bot token or a user token.
2. Look up the installation by app ID, workspace ID, and user/bot ID.
3. Mark the specific credential `REVOKED` and stop using it.
4. If the installation still exists and token rotation is enabled, check whether another token/refresh token remains valid.
5. If authorization cannot be recovered via refresh, ask the user/admin to reinstall or re-authorize.

Do not fabricate new tokens by string concatenation, copying another installation's token, or reusing stale cached tokens. OAuth is the authoritative source of grants; the backend must update the installation from the new OAuth response.

## 6. `account_inactive`: bot token belongs to an inactive account/workspace

Slack describes `account_inactive` as a case where an authentication token uses a bot token, yet the user or workspace has been deleted. This is not simply a network error or an expired token.

For example, a customer deletes the workspace where the bot was installed. The application database still holds the installation record, and workers keep picking the old token. Slack returns `account_inactive`. Retrying the message repeatedly cannot bring the workspace back to life.

The application should:

- Immediately block the failing credential and move the installation to `NEEDS_REVIEW`.
- Verify whether the bot user/workspace is still active or the app was uninstalled; only after confirmation mark the installation `INACTIVE` or `REMOVED`.
- Stop dispatching new deliveries through the failing credential while verifying.
- Retain audit records and delivery history per retention policies.
- If the customer creates a new workspace, handle it as a new installation via OAuth.
- Do not automatically bind a new workspace to an old installation based on domain or company name.

If `account_inactive` appears unexpectedly while the workspace is believed to be active, verify the app ID, bot user ID, workspace ID, and token source before closing the installation. The application may be mistakenly using a token from another tenant.

## 7. Distinguishing `token_expired` from revoked tokens

This is an important distinction when token rotation is enabled for the app:

| State | Refreshable? | Handling |
|---|---|---|
| Access token expired (`token_expired`) | Yes, if the refresh token is still valid | Call `oauth.v2.access` with `grant_type=refresh_token` |
| Access token revoked | Not by default | Check refresh token and installation; re-authorize if authorization was lost |
| Refresh token already used or revoked | Cannot reuse old token | Use the latest stored refresh token; if no valid token remains, repeat OAuth |
| Installation uninstalled | No | Reinstall app via OAuth with admin/user permission |
| `invalid_auth` with unknown cause | Undetermined | Check secret, token type, IP, installation, and `auth.test` |
| `account_inactive` | Not recoverable by refresh | Verify user/workspace and installation lifecycle |

For apps without token rotation, Slack OAuth access tokens normally do not expire on their own. Therefore, do not assume every authentication error is an expired access token. For apps with rotation enabled, access tokens have a 12-hour lifetime and must be refreshed before expiry. <https://docs.slack.dev/authentication/using-token-rotation/>

## 8. Token rotation: refreshing access tokens properly

When token rotation is enabled, `oauth.v2.access` accepts `grant_type=refresh_token` along with `client_id`, `client_secret`, and the current refresh token. A successful response provides a new access token, `expires_in`, and a new refresh token.

Refresh flow:

```text
Access token nearing expiry
          |
          v
Acquire lock by credential ID
          |
          v
Read latest refresh token
          |
          v
POST oauth.v2.access
grant_type=refresh_token
          |
          v
Slack returns new access + refresh token
          |
          v
Persist both tokens in one transaction
          |
          v
Release lock / publish new credential version
```

Slack refresh tokens are designed for single use. After use, the old refresh token is revoked after a grace period. Therefore:

- Do not run two concurrent refreshes for the same credential.
- Do not retry with the same old refresh token after a refresh request may have succeeded while the response was lost.
- Persist the new refresh token together with the new access token before allowing other workers to read the credential.
- Use locks or optimistic versioning to prevent stale processes from overwriting new tokens.
- Compute expiration from `expires_in`; do not hard-code assumptions outside the response.
- Store the refresh token as a high-privilege secret and never log it.

If a refresh request times out after sending the body, the outcome may be unknown: Slack may have consumed the old refresh token and issued a new one. Do not blindly retry with the old refresh token. Design an appropriate reconciliation/re-authorization workflow and record `REFRESH_UNKNOWN` if the new token cannot be determined.

Form-encoded request example:

```http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID&client_secret=YOUR_CLIENT_SECRET&grant_type=refresh_token&refresh_token=CURRENT_REFRESH_TOKEN
```

In real applications, use an HTTP client or OAuth SDK to encode the form properly; do not concatenate credentials directly into URLs or log the request body.

## 9. `auth.revoke` and `apps.uninstall` do not have the same effect

These two methods are credential administration operations, not health-check tools.

| Method | Scope | Impact |
|---|---|---|
| `auth.revoke` | A single access token | Revokes the specified token; for a bot token, the bot user is deactivated and loses channel memberships |
| `apps.uninstall` | An app installation in a workspace | Uninstalls the app and revokes all tokens tied to that installation |
| `admin.apps.uninstall` | One or more workspaces or an entire Enterprise org | Admin uninstalls the app within the specified scope; operation cannot be undone via API |

With token rotation, `auth.revoke` can revoke a single token without necessarily uninstalling the app; other tokens and event deliveries may remain according to the installation state. Without token rotation, revoking the last token usually requires authorization to be re-granted. `apps.uninstall` revokes all installation tokens. <https://docs.slack.dev/reference/methods/auth.revoke/> <https://docs.slack.dev/reference/methods/apps.uninstall/>

Never call `auth.revoke` to test a token. Use `auth.test`. Never call `apps.uninstall` to "reset" a failing send request; only uninstall when a user or administrator genuinely wants to remove the app.

## 10. Receiving `tokens_revoked` and `app_uninstalled` events

The Slack Events API provides two useful app lifecycle events:

- `tokens_revoked`: one or more API tokens of the app were revoked.
- `app_uninstalled`: the app was completely uninstalled from the workspace.

The `tokens_revoked` payload contains `team_id`, `api_app_id`, and lists of user IDs in two groups: `oauth` and `bot`. The elements are user IDs, not token strings. Therefore, the installation store must record the relationship between token credentials, workspace, token kind, and user/bot ID to handle the event.

Abbreviated payload example:

```json
{
  "team_id": "T12345678",
  "api_app_id": "A12345678",
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": ["U_USER_01"],
      "bot": ["U_BOT_01"]
    }
  },
  "type": "event_callback",
  "event_id": "Ev12345678"
}
```

When receiving an event:

1. Verify the event source according to the transport in use: request signature if using HTTP Events API, or valid envelope/connection if using Socket Mode.
2. Deduplicate by `event_id`.
3. Look up credentials by `api_app_id`, `team_id`, token kind, and user/bot ID.
4. Mark the exact credential revoked without mistakenly deleting other installation tokens.
5. If the event is `app_uninstalled`, mark the installation inactive and stop new deliveries.
6. Retain audit records, update the credential cache, and emit operational alerts.

Slack does not guarantee the ordering of `tokens_revoked` and `app_uninstalled`; `tokens_revoked` may arrive after `app_uninstalled`. Handlers must be idempotent and must not transition an `UNINSTALLED` installation back to `ACTIVE` merely because of a late-arriving event. <https://docs.slack.dev/reference/events/tokens_revoked/> <https://docs.slack.dev/reference/events/app_uninstalled/>

## 11. Credential state model in the application

Credential state should be separated from delivery state. A token error does not mean the notification event is deleted; it means the sender currently lacks valid credentials to continue delivering via that installation.

Example states:

| Credential state | Meaning | Sender behavior |
|---|---|---|
| `ACTIVE` | Token verified and not expired | Allow sending if scope/route are valid |
| `EXPIRING` | Access token nearing expiry | Refresh before sending or on schedule |
| `REFRESHING` | A process is currently refreshing | Wait/read new credential version; do not refresh in parallel |
| `REFRESH_UNKNOWN` | Refresh request sent but outcome unclear | Halt duplicate refresh; reconcile or re-authorize |
| `REAUTH_REQUIRED` | No refreshable credential remains | Pause sending and request OAuth re-authorization |
| `REVOKED` | Specific token has been revoked | Stop using that token |
| `INACTIVE` | User/workspace or installation no longer active | Stop deliveries to installation |
| `AUTH_DIAGNOSTIC_REQUIRED` | Slack returned `invalid_auth`, cause undetermined | Pause this token and check secret, IP, token kind, `auth.test` |
| `CONFIG_ERROR` | Wrong token type, missing secret, or identity mismatch | Halt and fix configuration/mapping |

A reference schema:

```sql
CREATE TABLE slack_credential (
    id                      UUID PRIMARY KEY,
    installation_id         UUID NOT NULL,
    token_kind              VARCHAR(16) NOT NULL,
    subject_user_id         VARCHAR(32),
    access_token_ciphertext TEXT NOT NULL,
    refresh_token_ciphertext TEXT,
    expires_at               TIMESTAMPTZ,
    status                   VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    version                  BIGINT NOT NULL DEFAULT 0,
    last_auth_test_at        TIMESTAMPTZ,
    last_error_code          VARCHAR(64),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_slack_token_kind
        CHECK (token_kind IN ('BOT', 'USER', 'APP_LEVEL'))
);
```

This schema is illustrative; tokens must be encrypted using KMS/secret manager and never stored in plaintext in the database. `subject_user_id` helps map `tokens_revoked` events to the exact user token or bot identity. For org-level installations, the installation key must support enterprise context; do not assume workspace ID always has a value.

## 12. Classifying errors in Java before deciding on retry

Each sender should not interpret error strings independently. Create a centralized classifier to map Slack errors into domain actions.

```java
public enum CredentialFailure {
    MISSING_CREDENTIAL,
    INVALID_OR_MISCONFIGURED,
    REVOKED,
    ACCOUNT_INACTIVE,
    EXPIRED,
    TOKEN_TYPE_MISMATCH,
    MISSING_SCOPE,
    UNKNOWN
}

public final class SlackCredentialErrorClassifier {
    private SlackCredentialErrorClassifier() {}

    public static CredentialFailure classify(String error) {
        if (error == null) return CredentialFailure.UNKNOWN;

        return switch (error) {
            case "not_authed" -> CredentialFailure.MISSING_CREDENTIAL;
            case "invalid_auth" -> CredentialFailure.INVALID_OR_MISCONFIGURED;
            case "token_revoked" -> CredentialFailure.REVOKED;
            case "account_inactive" -> CredentialFailure.ACCOUNT_INACTIVE;
            case "token_expired" -> CredentialFailure.EXPIRED;
            case "not_allowed_token_type" -> CredentialFailure.TOKEN_TYPE_MISMATCH;
            case "missing_scope" -> CredentialFailure.MISSING_SCOPE;
            default -> CredentialFailure.UNKNOWN;
        };
    }
}
```

`EXPIRED` leads to refresh only when the credential record confirms token rotation is enabled for the app and a current refresh token exists. If the app does not use rotation, investigate the credential type and installation rather than assuming a refresh token exists. Do not rely solely on the error string to decide to call OAuth refresh.

## 13. Spring service handling credential failures

The service can translate failures into credential states and decide whether the sender may proceed. Do not retry messages when a token is `REVOKED`, `INACTIVE`, or `CONFIG_ERROR`.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SlackCredentialFailureService {
    private final SlackCredentialRepository credentials;
    private final InstallationRepository installations;

    public SlackCredentialFailureService(
            SlackCredentialRepository credentials,
            InstallationRepository installations) {
        this.credentials = credentials;
        this.installations = installations;
    }

    @Transactional
    public void recordFailure(
            String credentialId,
            String errorCode,
            CredentialFailure failure) {

        SlackCredential credential = credentials.findByIdForUpdate(credentialId)
                .orElseThrow();
        credential.recordError(errorCode);

        switch (failure) {
            case REVOKED -> credential.markRevoked();
            case ACCOUNT_INACTIVE -> {
                credential.markInactive();
                installations.markNeedsReview(credential.installationId());
            }
            case EXPIRED -> credential.markExpired();
            case INVALID_OR_MISCONFIGURED -> credential.markAuthDiagnosticRequired();
            case TOKEN_TYPE_MISMATCH, MISSING_CREDENTIAL ->
                    credential.markConfigurationError();
            case MISSING_SCOPE -> credential.markPermissionError();
            case UNKNOWN -> credential.markNeedsInvestigation();
        }
    }
}
```

This is illustrative domain code; repository/entity names should match your project. `invalid_auth` is recorded as `AUTH_DIAGNOSTIC_REQUIRED` to inspect `auth.test`, IP allowlist, and installation mapping before concluding misconfiguration. For `account_inactive`, the credential is blocked immediately; the installation moves to `NEEDS_REVIEW` to verify the bot user/workspace and app lifecycle before marking it permanently inactive. A revoked user token does not necessarily mean the bot installation was removed.

## 14. Preventing credential errors from dropping notifications

When a sender cannot deliver due to credential errors, notification deliveries should be retained according to policy. Delivery states can include:

| Delivery state | Meaning |
|---|---|
| `PENDING` | Not yet sent |
| `SENDING` | Currently being processed by a worker |
| `RETRY` | Transient error eligible for scheduled retry |
| `BLOCKED_CREDENTIAL` | Waiting for token recovery or re-authorization |
| `SENT` | Slack confirmed successful delivery |
| `DEAD` | Permanent failure or retry budget exhausted |

For example, when an installation returns `invalid_auth`, deliveries move to `BLOCKED_CREDENTIAL`, the credential moves to `AUTH_DIAGNOSTIC_REQUIRED`, and other installations keep sending. Once OAuth completes and the new credential is verified, workers can move non-expired deliveries back to `PENDING`/`RETRY` in order and within budget. Do not replay old messages indefinitely; apply TTL, priority levels, and deduplication policies to avoid a flood of notifications upon reconnection.

For urgent alerts, a fallback channel or alternative contact method may be needed. Fallbacks must be explicitly configured, have verified recipients, and be audited; never automatically send the same sensitive payload to a random channel when a token fails.

## 15. Verifying token against the right installation in multi-workspace systems

In multi-workspace applications, errors often occur when tokens are retrieved from cache by app ID or tenant slug instead of the exact installation key.

Before sending:

1. Resolve the recipient to a verified workspace/enterprise context.
2. Select the installation matching both `app_id` and workspace/enterprise ID.
3. Select the right token kind for the method.
4. Check that the credential status is `ACTIVE` and the token is not expired.
5. If using token rotation, check refresh timing and fetch the latest credential version.
6. Ensure required scopes have been granted.
7. After `auth.test`, cross-check `team_id`, `enterprise_id`, and bot/user identity with the installation record.

Never use workspace A's token to send to a channel ID in workspace B. Slack may return auth, access, or channel errors depending on the method; even if a request were accepted, selecting the wrong tenant remains an application security bug.

## 16. Protecting tokens and handling leak incidents

Slack tokens are bearer credentials. Anyone holding a token can invoke methods within the token's scopes and permissions. Protect access tokens, refresh tokens, app-level tokens, Incoming Webhook URLs, and OAuth client secrets.

Operational rules:

- Store tokens in a secret manager or encrypted database; restrict read access by service/installation.
- Pass tokens via `Authorization: Bearer ...` when calling the Web API.
- Never write tokens or full Authorization headers into logs, traces, exceptions, or crash dumps.
- Redact webhook URLs and refresh tokens in error reports.
- Never place tokens inside Block Kit values, `private_metadata`, URLs, or notification text.
- Restrict who can view installation records and perform re-authorization.
- Audit refresh, revoke, OAuth callback, and credential state change operations.

If a token is leaked:

1. Identify the affected token kind, installation, and scopes.
2. Stop using the token in the application and purge it from secret caches.
3. Revoke the exact token or uninstall the app per approved procedure; understand the blast radius before calling `auth.revoke` or `apps.uninstall`.
4. Issue new credentials via OAuth/rotation according to installation state.
5. Update the secret store, invalidate caches, and verify using `auth.test`.
6. Check logs, CI artifacts, crash dumps, and places where the token may have been copied; delete or restrict access per incident response procedures.

Do not simply delete a token from a configuration file and assume the old credential is invalidated. If a token was exposed, you must handle revocation/rotation on Slack and update all copies in the system.

## 17. Testing credential errors

Tests should cover the error classifier, auth probe, installation mapping, token rotation, and delivery state.

| Scenario | Expected outcome |
|---|---|
| Missing/blank token | `not_authed` or local configuration error; no repeated requests |
| Truncated token or wrong secret | `invalid_auth`; opens diagnostics, no auto-uninstall |
| Valid token but blocked IP | `invalid_auth`; check egress/allowlist |
| `auth.test` returns `ok:true` and matching team/bot | Valid credential |
| `auth.test` returns `ok:true` but different team ID | Installation mismatch; block sending |
| `auth.test` returns `invalid_auth` | Credential unauthenticated; investigate secret/revoke/IP |
| `token_revoked` for user token | Mark user authorization revoked |
| `account_inactive` for bot token | Block credential and move installation to `NEEDS_REVIEW` for verification |
| `token_expired` with valid refresh token | Refresh once and persist new token pair |
| Old refresh token used a second time | No infinite loop; use latest token or require OAuth again |
| Refresh timeout after send | `REFRESH_UNKNOWN`; do not blindly replay old refresh token |
| Incoming Webhook returns `invalid_token` | Block that URL credential and re-issue webhook if installation remains valid |
| Incoming Webhook returns `no_active_hooks` or `no_service` | Stop retrying old URL; inspect webhook configuration/installation |
| `missing_scope` | Permission error; do not mark token invalid |
| Duplicate `tokens_revoked` event | Idempotent; credential is not processed multiple times |
| `app_uninstalled` arrives before `tokens_revoked` | Installation remains inactive after late event |
| One workspace token fails | Deliveries for other workspaces continue working |
| Token exposed in test logs | Test fails because secret was not redacted |

Unit tests can mock `MethodsClient.authTest` and error responses. Integration tests should use a real database to verify credential version updates, refresh locks, and transactions. Never call `auth.revoke` or `apps.uninstall` on a production workspace for testing.

## 18. JUnit example for the error classifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class SlackCredentialErrorClassifierTest {
    @ParameterizedTest
    @CsvSource({
        "not_authed, MISSING_CREDENTIAL",
        "invalid_auth, INVALID_OR_MISCONFIGURED",
        "token_revoked, REVOKED",
        "account_inactive, ACCOUNT_INACTIVE",
        "token_expired, EXPIRED",
        "not_allowed_token_type, TOKEN_TYPE_MISMATCH",
        "missing_scope, MISSING_SCOPE"
    })
    void mapsSlackErrorsToCredentialActions(
            String error, CredentialFailure expected) {
        assertEquals(expected,
                SlackCredentialErrorClassifier.classify(error));
    }
}
```

Add separate tests verifying that `invalid_auth` does not invoke automatic refresh or uninstall. Tests for `token_expired` should verify refresh is invoked only when token rotation is enabled and a current refresh token exists.

## 19. Short runbook when the notification sender receives an auth error

```text
Slack API response
       |
       v
Read HTTP status + body.error
       |
       +---- token_expired ----> Rotation enabled and refresh token present?
       |                           | yes -> refresh once, persist new tokens
       |                           | no  -> reauthorization / investigate
       |
       +---- token_revoked ----> Mark credential revoked; check OAuth again
       |
       +---- account_inactive -> Block credential; verify bot account/workspace lifecycle
       |
       +---- invalid_auth -----> auth.test + secret + token type + IP + tenant
       |
       +---- not_authed -------> Check Authorization header/config injection
       |
       +---- missing_scope ---> Check scopes and app reinstall workflow
       |
       v
Update credential state + delivery state
       |
       v
Alert operator / request reauthorization
```

The runbook must record `app_id`, installation ID, workspace/enterprise ID, token kind, method, error code, request correlation ID, and timestamp. Never log tokens, refresh tokens, or Authorization headers.

## 20. Common mistakes

**Treating every `invalid_auth` as a revoked token.** The error may stem from a wrong secret, token type, workspace mismatch, or IP allowlist. Diagnose before re-authorizing.

**Treating `token_revoked` like `token_expired`.** Revoked tokens do not recover via retry. Distinguish refreshable expiry from revoked authorization.

**Ignoring `account_inactive`.** Bot tokens belonging to deleted accounts/workspaces cannot be restored simply by refreshing.

**Checking only HTTP status.** The Web API can return HTTP 200 with `ok:false`; always read the `error` field.

**Not checking identity after `auth.test`.** A valid token belonging to a different workspace can still send to the wrong tenant.

**Refreshing an old refresh token multiple times.** Refresh token rotation is one-time; persist new tokens and prevent concurrent refreshes.

**Using `auth.revoke` for testing.** This method mutates real credential state. Use `auth.test` for diagnostics.

**Uninstalling the app when a single user token fails.** `apps.uninstall` revokes all tokens of the installation; determine scope before acting.

**Deleting the installation record immediately on the first event.** Keep audit records and handle events idempotently; `tokens_revoked` and `app_uninstalled` may arrive out of order.

**Retrying deliveries infinitely when credentials fail.** Move deliveries to `BLOCKED_CREDENTIAL`, enforce age limits, and resume only after credentials are verified.

## References

- [Slack: `auth.test`](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack: `auth.revoke`](https://docs.slack.dev/reference/methods/auth.revoke/)
- [Slack: `apps.uninstall`](https://docs.slack.dev/reference/methods/apps.uninstall/)
- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: Sending messages using Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Java SDK: Incoming Webhooks](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: App distribution and installation store](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)

## Conclusion

`invalid_auth` requires diagnosing credentials and environment; `token_revoked` indicates authorization was revoked; `account_inactive` indicates the bot token is tied to a deactivated user or workspace. `token_expired` should only trigger a refresh when the app uses token rotation and holds a valid refresh token. Use `auth.test` to verify token and installation identity, track `tokens_revoked` and `app_uninstalled` to synchronize state, and keep deliveries pending while credentials await recovery. Proper error classification helps senders stop futile retries, avoid unintended app uninstalls, and resume sending safely once permissions are restored.

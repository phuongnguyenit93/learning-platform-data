# App uninstallation, permission revocation, and halting installation sends

A Slack installation can stop working because a workspace uninstalls the app, a user revokes a token, an admin changes permissions, or credentials are invalidated. When that happens, the Java/Spring application must halt notifications for that specific installation, delete or disable the corresponding tokens, and stop workers from continuously retrying with invalidated credentials.

The key distinction is that **revoking a single token does not always mean uninstalling the entire app from the workspace**. Slack distinguishes `tokens_revoked` from `app_uninstalled`, and the `auth.revoke` API from `apps.uninstall`. Treating every case as a full uninstall can accidentally wipe out other users' permissions. Conversely, deleting tokens without halting queues causes workers to keep sending and generating continuous errors.

## 1. Distinguishing token revocation from app uninstallation

Slack provides two important Events API events:

| Event | Meaning | Handling scope |
|---|---|---|
| `tokens_revoked` | One or more API tokens for the app were revoked | Identify the exact revoked user/bot tokens in the workspace and disable matching records |
| `app_uninstalled` | The app was completely uninstalled from the workspace installation | Disable the entire installation and all tokens/credentials belonging to it |

`tokens_revoked` contains a `tokens` field with two arrays: `oauth` and `bot`. Elements in both arrays are **Slack user IDs**, not token values. `team_id` in the event wrapper identifies the affected workspace; `api_app_id` identifies the Slack app.

`app_uninstalled` signals that the app has been completely removed; Slack considers an installation uninstalled only once the last user and bot token for that app in the workspace has been revoked. This event requires no additional OAuth scopes, though the app must subscribe to it via the Events API. Slack notes that the order of `app_uninstalled` and `tokens_revoked` is not guaranteed: you may receive `tokens_revoked` after `app_uninstalled`.

### Example `tokens_revoked`

```json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev0123456789",
  "event_time": 1797163200,
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": ["U0123456789"],
      "bot": ["U0987654321"]
    }
  }
}
```

This example reports that the user token for `U0123456789` and the bot user `U0987654321` were revoked in workspace `T0123456789`. The payload never sends actual access tokens or refresh tokens. The application must use the workspace ID and user IDs to look up the matching stored token records.

### Example `app_uninstalled`

```json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev9876543210",
  "event_time": 1797163300,
  "event": {
    "type": "app_uninstalled"
  }
}
```

This event applies to the app installation in the workspace named in the wrapper. Upon receipt, the system must halt all send tasks belonging to that installation.

## 2. Distinguishing `auth.revoke` and `apps.uninstall`

Two Web API methods have different impacts:

| Method | Purpose | Impact |
|---|---|---|
| `auth.revoke` | Revoke a single access token | Invalidates the specified token; with token rotation, can revoke one token without uninstalling the entire app |
| `apps.uninstall` | Uninstall the app from an installation | Removes the app from the workspace and revokes all tokens belonging to that installation |

For apps without token rotation, `auth.revoke` generally revokes the corresponding authorization and may require the user/team to reinstall or reauthorize. For apps with token rotation enabled, Slack describes `auth.revoke` as revoking a single individual token while the installation remains intact; events can continue arriving and new tokens can be generated through appropriate flows.

`apps.uninstall` is the right choice when you want to completely remove an app from an installation. Never use `auth.revoke` as a substitute for `apps.uninstall` if the goal is removing the entire installation. Conversely, never trigger a full uninstall merely because one user token was revoked.

When a bot token is revoked, the bot user may be deactivated and removed from channel memberships; Incoming Webhooks tied to that bot token may also be removed. Therefore, if the application uses webhook URLs, manage webhook lifecycles alongside installation/token records and stop sending to invalidated URLs.

## 3. Missing OAuth scopes differ from revoked tokens

A failed API call does not always mean an uninstall occurred. Distinguish carefully:

| Signal | Possible meaning | Action |
|---|---|---|
| `missing_scope` | Token is still recognized, but lacks a scope required by the method | Check granted scopes, update OAuth consent/installation per workflow, then use a token with the new permissions |
| `no_permission`, `access_denied` | Workspace, channel, or resource policy forbids the operation | Verify admin permissions, channel membership, and workspace policies |
| `invalid_auth`, `token_revoked` | Token is wrong, revoked, or no longer valid | Halt requests using that token; inspect the token store and reauthorization flow |
| `account_inactive` | Associated user or workspace is no longer active | Disable the matching token/installation and verify account status |
| HTTP 429 / `ratelimited` | Rate limited, not permission revocation | Wait per `Retry-After`; do not delete tokens |
| HTTP 5xx / timeout | Service or connectivity failure | Retry within limits; do not conclude the app was uninstalled |

`missing_scope` usually requires updating scopes and completing the appropriate consent/reinstall flow; retrying with the same token will not grant missing permissions. `token_revoked` requires halting usage of that token. Do not blindly map all 401/403 errors to `app_uninstalled`, because proxies, policies, and scopes can produce the same HTTP status group.

## 4. Subscribing to revocation and uninstall events

In Slack app settings, enable the Events API and subscribe to:

- `tokens_revoked` to learn which tokens were revoked.
- `app_uninstalled` to learn when an installation was completely removed.

Neither event requires extra OAuth scopes per current reference, though you still must configure the Events API transport (HTTP Request URL or Socket Mode) and handle acknowledgments per protocol. In HTTP mode, verify request signatures with the Signing Secret. In Socket Mode, acknowledge envelopes with `envelope_id` over the WebSocket.

Events API delivery can stop immediately once an app is uninstalled or a token is revoked. Therefore, events are an important cleanup signal, not the sole guarantee that local state is accurate. Add fallback handling when API calls return `token_revoked`, `invalid_auth`, or when token refreshes fail.

Do not depend on the ordering of these two events. Handlers must be idempotent: receiving `tokens_revoked` either before or after `app_uninstalled` must move the installation into a safe state without recreating disabled credentials.

## 5. Enabling built-in revocation handlers in Bolt for Java

Bolt for Java provides default handlers for `tokens_revoked` and `app_uninstalled`. To use them, register an `InstallationService` and enable the handlers:

```java
App app = new App(appConfig);

InstallationService installationService = new MyInstallationService();
app.service(installationService);

app.enableTokenRevocationHandlers();
```

Calling `enableTokenRevocationHandlers()` registers default handlers for `TokensRevokedEvent` and `AppUninstalledEvent`. The default handlers integrate with the deletion methods on `InstallationService`.

A custom `InstallationService` must implement the appropriate deletion operations:

- `deleteBot(Bot bot)` to delete the associated bot installation/token record.
- `deleteInstaller(Installer installer)` to delete the associated installer/user token record.
- `deleteAll(String enterpriseId, String teamId)` to delete all installation data for the workspace/enterprise when the app is uninstalled.

Save and lookup methods must use the exact same enterprise/team/user keys used during app installation. If `deleteBot` or `deleteInstaller` clears only a cache without deleting durable storage, tokens can be reloaded from the database after a restart.

### When do you need a custom handler?

Built-in handlers fit when your installation deletion behavior matches default rules. If the application needs to keep audit tombstones, cancel outbox/queue jobs, stop schedulers, revoke webhook secrets, or update business state, you may need custom handlers or service extensions that execute those steps transactionally.

Do not register both built-in handlers and custom handlers for the same event in a way that deletes the same record or executes side effects twice. Choose one clear processing path, or wrap additional actions idempotently.

## 6. Designing installation statuses in the database

Do not represent all states merely by whether a token is present or absent. An installation may exist while one user token is revoked; a bot token may be revoked while other tokens remain; or the entire app may be uninstalled.

Suggested internal statuses:

| Status | Meaning | Allow new notifications? |
|---|---|---|
| `ACTIVE` | Installation valid; required tokens usable | Yes |
| `TOKEN_REVOKED` | A specific token was revoked | Do not use that token; others continue only if domain allows |
| `SCOPE_BLOCKED` | Token valid, but lacks a required scope | Do not call methods requiring the missing scope |
| `UNINSTALLING` | Halting jobs and cleaning up after uninstall signal | No |
| `UNINSTALLED` | App removed from the installation | No |
| `REAUTH_REQUIRED` | Needs OAuth/reinstall to restore permissions | No, until reauthorization completes |
| `DISABLED` | Admin or ops intentionally paused sending for the installation | No |

With token rotation and multiple user tokens, store statuses per token record in addition to an overall installation status. A revoked bot token should not delete another user token if the event specifies only that bot user ID. `app_uninstalled` is the signal to halt the entire installation.

Example schema:

```sql
CREATE TABLE slack_installation (
    installation_id      VARCHAR(128) PRIMARY KEY,
    app_id               VARCHAR(64) NOT NULL,
    enterprise_id        VARCHAR(64),
    team_id              VARCHAR(64),
    status               VARCHAR(24) NOT NULL,
    generation           BIGINT NOT NULL,
    installed_at         TIMESTAMP WITH TIME ZONE,
    revoked_at           TIMESTAMP WITH TIME ZONE,
    revocation_event_id  VARCHAR(128),
    updated_at           TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_token_record (
    token_record_id      VARCHAR(128) PRIMARY KEY,
    installation_id      VARCHAR(128) NOT NULL,
    token_type           VARCHAR(16) NOT NULL,
    user_id              VARCHAR(64),
    status               VARCHAR(24) NOT NULL,
    access_token_cipher  TEXT,
    refresh_token_cipher TEXT,
    expires_at           TIMESTAMP WITH TIME ZONE,
    revoked_at           TIMESTAMP WITH TIME ZONE
);
```

This schema is illustrative. Define unique keys by app, enterprise/team, and user/token type matching your application's installation model. Never store plaintext tokens; when a token is revoked, delete ciphertext or move it to a protected quarantine store per audit policy.

## 7. Handling `tokens_revoked` by exact user ID

The `tokens_revoked` event contains no token strings. It contains lists of affected user IDs. Therefore, look up records by `team_id`, app ID, token type, and user ID.

Workflow:

1. Verify the event arrived over a valid transport (HTTP signature or Socket Mode session).
2. Deduplicate by `event_id`.
3. Read `team_id`, `api_app_id`, and both lists `tokens.oauth`/`tokens.bot`.
4. Locate matching token records in the right workspace installation.
5. Mark those token records revoked and clear associated token ciphertext/caches/refresh leases.
6. Cancel or block jobs requiring the newly revoked token.
7. If no valid token remains for the delivery mode, transition the installation to `REAUTH_REQUIRED`.
8. Record audit metadata such as event ID, user ID, token type, and timestamp; never log token values.

Never attempt to derive a token string from a user ID. Never wipe all tokens in a workspace just because one user token was revoked. For bot tokens, `tokens.bot` contains the bot user ID; map it accurately to the installation's bot record.

## 8. Handling `app_uninstalled` and halting the entire installation

Upon receiving `app_uninstalled`, the application must prevent all new send operations for the affected installation. A safe workflow includes:

1. Create an uninstall tombstone keyed by `api_app_id`, `team_id`, and enterprise context.
2. Transition the installation to `UNINSTALLING` or `UNINSTALLED` within a transaction.
3. Increment `generation` to invalidate jobs/workers holding an older generation.
4. Mark all bot/user tokens under the installation as revoked and clear caches.
5. Clear refresh leases, refresh jobs, and invalidated webhook secrets.
6. Cancel unsent notification jobs, retry jobs, and application-managed scheduled tasks.
7. Halt workers waiting to send and reject new job claims for the installation.
8. Retain audit tombstones and minimal delivery history per retention policy.

Do not delete business data such as incidents/tickets just because the Slack app was uninstalled. Remove or disable only credentials and Slack links; keep source domain data per product retention policies.

### Halting queues means more than deleting tokens

If a worker already dequeued a job before the uninstall event arrived, deleting the token in the database does not guarantee the worker will stop. Attach `installation_id` and `installation_generation` to every job. Before sending, the worker verifies the installation is still `ACTIVE` and the generation matches. On uninstall, increment the generation; workers holding stale jobs are blocked.

```mermaid
flowchart TD
    A[Receive app_uninstalled] --> B[Deduplicate event_id]
    B --> C[Transaction: mark UNINSTALLING]
    C --> D[Increment installation generation]
    D --> E[Revoke token records and clear cache]
    E --> F[Cancel pending/retry jobs]
    F --> G[Stop schedulers and reject new claims]
    G --> H[Mark UNINSTALLED + retain tombstone]
    H --> I[Worker checks status/generation before send]
    I --> J[Stale-generation job is blocked]
```

A request already sent to Slack before uninstall may have an unknown outcome. You cannot retract a message Slack already accepted simply by stopping a worker. Record `UNKNOWN` when unsure whether the request reached Slack, and do not retry once the installation is uninstalled.

## 9. Canceling notification jobs and scheduled sends

Applications often have multiple scheduling layers:

- Jobs sitting in the application's database/outbox or message queue.
- Retry jobs waiting on `Retry-After`.
- Scheduled tasks in the Spring scheduler.
- Scheduled messages already created on Slack via `chat.scheduleMessage`.

When an installation is removed, cancel/suppress all application-managed jobs before workers send. For messages already scheduled directly on Slack, those are Slack-owned resources. If a token is still valid and the schedule is pending, you can call `chat.deleteScheduledMessage` with the exact `channel` and `scheduled_message_id`. Once the app is uninstalled and tokens are revoked, the application may no longer have permission to cancel them; do not assume deleting local tokens automatically cancels Slack-side scheduled messages. Record unreconciled schedules and escalate to owners/admins via the proper workflow.

For Incoming Webhooks, webhook URLs tied to the installation/bot token must also be disabled in the secret store. Do not let workers continue calling a stale URL after receiving a revocation signal. Never log the URL for diagnostics.

## 10. Preventing workers from sending with stale credentials

A safe queue design checks installation state immediately before making the request:

```java
public void process(NotificationJob job) {
    InstallationSnapshot snapshot = installationRepository
        .findSnapshot(job.installationId())
        .orElseThrow(InstallationUnavailableException::new);

    if (snapshot.status() != InstallationStatus.ACTIVE) {
        deliveryRepository.markSuppressed(job.id(), "installation_inactive");
        return;
    }

    if (snapshot.generation() != job.installationGeneration()) {
        deliveryRepository.markSuppressed(job.id(), "stale_installation_generation");
        return;
    }

    TokenCredential credential = tokenProvider.getCurrentCredential(
        job.installationId(), job.tokenType(), job.userId());

    slackSender.send(credential, job);
}
```

This is a structural pattern; snapshot, repository, and sender types are application-defined abstractions. Check status close enough to send time to minimize races between reads and HTTP calls. For sensitive operations, use an installation lease/claim or fencing token. Never hold a database transaction open while waiting on the Slack HTTP request.

### Handling in-flight requests

If an uninstall occurs after an HTTP request has already started:

- If Slack returns `ok: true`/webhook `200 ok`, record that the message was accepted; you cannot pretend the operation did not happen.
- If Slack returns `token_revoked`/`invalid_auth`, block the token and halt subsequent sends.
- If a timeout leaves it unclear whether Slack received the request, mark `UNKNOWN` and do not retry after the installation is disabled.
- Never silently switch to another user's or another workspace's token to complete the job.

## 11. Using authentication errors as a fallback signal

The Events API is the primary signal for updating state, but the application must also guard against Web API requests returning auth errors:

| Result | Reaction |
|---|---|
| `token_revoked` | Mark the exact token record revoked; stop using and stop retrying with that token |
| `invalid_auth` | Inspect secret store, token version, installation, and refresh/re-auth state; do not immediately wipe the whole installation without verification |
| `account_inactive` | Mark the associated token/account inactive and trigger appropriate installation handling |
| `missing_scope` | Set `SCOPE_BLOCKED` for methods needing that scope; do not treat as uninstall |
| `not_in_channel` | Keep the installation if the token is still valid; handle membership/channel separately |
| `ratelimited` | Keep the token; wait per `Retry-After` |

If the API returns `token_revoked` for a bot token, stop sending with that token. If the app holds a valid user token, switch delivery mode to the user token only if the product explicitly supports it, the user consented, and scopes match; never automatically fall back to bypass a revocation decision.

## 12. Reinstalling and creating a new installation generation

After an app is uninstalled or tokens cannot be recovered, a user/admin must complete OAuth installation/authorization again. Upon receiving a successful OAuth callback:

1. Identify the app, enterprise/workspace, and new user/installer.
2. Verify state/redirect and complete the OAuth exchange.
3. Save new tokens along with scopes, refresh token, and expiry if token rotation is enabled.
4. Create a new installation generation or `ACTIVE` state only after the token pair is persisted successfully.
5. Update channel mappings and webhook configuration for the new installation.
6. Resume eligible, still-valid jobs; do not automatically replay all old jobs.
7. Retain tombstones of old installations so late-arriving events cannot accidentally delete the new installation.

### Handling late events after reinstallation

Because `app_uninstalled` and `tokens_revoked` can arrive out of order, an old event can arrive after a user has already reinstalled the app. Matching solely by `team_id` and deleting the current record can accidentally erase the newly installed token pair.

Store `installation_generation`, `installed_at`, `event_time`, and `event_id`. When handling an event, compare the event timestamp against the current installation timestamp/generation. Never apply an older revocation event to a newer installation generation. If an event lacks enough data to identify generation, route it for reconciliation rather than blindly deleting new credentials.

For `tokens_revoked`, also match by user ID and token type. For `app_uninstalled`, apply the tombstone to the installation generation represented by that event; never let an old callback disable a newer installation.

## 13. Integrating with Bolt's `InstallationService`

Bolt for Java provides default handlers for `tokens_revoked` and `app_uninstalled`, yet a custom `InstallationService` must delete data at the right scope. Methods to support include:

```java
public interface InstallationCleanup {
    void deleteBot(Bot bot);
    void deleteInstaller(Installer installer);
    void deleteAll(String enterpriseId, String teamId);
}
```

This illustrates related cleanup operations, not a replacement for the SDK interface declaration. Implement the full `InstallationService` matching the exact Slack Java SDK version in use.

In production implementations:

- `deleteBot` deletes only the bot token record and cache matching the installation/token identity.
- `deleteInstaller` deletes only the user token record for the affected installer/user.
- `deleteAll` deletes or disables all token/installation records for the target enterprise/team.
- All methods must be transactional and idempotent; repeated calls must not corrupt state.
- Cleanup must increment generation or write tombstones before workers can claim new jobs.
- Audit tombstones may be retained even after token records are deleted.

When using built-in handlers, verify that deletion methods in your custom service update the database, caches, and job state as needed. If the built-in handler only clears the installation store, use a dedicated cleanup layer or custom handler to cancel queues/schedulers.

## 14. Idempotency and non-guaranteed event ordering

The Slack Events API can retry deliveries. `event_id` is the right key for deduplicating events. Never build a state machine that depends on event arrival order.

An event inbox table can store:

```sql
CREATE TABLE slack_revocation_event (
    event_id           VARCHAR(128) PRIMARY KEY,
    app_id             VARCHAR(64) NOT NULL,
    team_id            VARCHAR(64),
    event_type         VARCHAR(32) NOT NULL,
    event_time         BIGINT,
    installation_gen   BIGINT,
    processing_status  VARCHAR(24) NOT NULL,
    received_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    processed_at       TIMESTAMP WITH TIME ZONE
);
```

Processing rules:

- Same `event_id` arrives again: do not run side effects a second time.
- `tokens_revoked` arrives first: disable matching token records; if `app_uninstalled` arrives later, clean up the whole installation.
- `app_uninstalled` arrives first: write the uninstall tombstone; a subsequent `tokens_revoked` must never recreate records or flip status back to active.
- Stale event arrives after reinstall: check generation/timestamp and leave the new installation's tokens intact.
- Event missing identifying metadata: store for reconciliation rather than broadly deleting by guesswork.

## 15. Testing app uninstall and token revocation

Unit and integration tests should cover both token scope and queue behavior:

- `tokens_revoked` with an `oauth` user ID disables only the matching user token record.
- `tokens_revoked` with a `bot` user ID disables only the matching bot token record.
- Events contain no token strings; handlers never search for or log tokens by assuming payload format.
- `app_uninstalled` marks the installation inactive and disables all token records for the exact workspace/app.
- `tokens_revoked` and `app_uninstalled` can arrive in either order with the same safe final state.
- Duplicate delivery of the same `event_id` does not execute cleanup twice.
- Late events arriving after reinstall do not delete the new installation generation.
- Workers polling the queue do not claim jobs for an uninstalled installation.
- Workers that already claimed a job before sending are blocked by the status/generation check.
- Timed-out in-flight requests transition to `UNKNOWN` and do not retry after uninstall.
- Retry jobs, scheduled jobs, and app-side notification jobs are canceled or suppressed.
- Incoming Webhook URLs and token caches are invalidated; no worker uses stale secrets.
- `missing_scope` is not confused with `app_uninstalled`.
- `ratelimited` does not cause token records to be deleted.
- Reinstalling creates a new generation and re-enables only authorized jobs.
- Logs/audits never contain access tokens, refresh tokens, webhook URLs, or client secrets.

Use mocked Events API payloads to test handlers, a test database instance to verify transactions/generations, and queue tests to verify workers are blocked. For end-to-end tests, use a test workspace and perform revocations/uninstalls in a recoverable manner; never test against production installations.

## 16. Runbook when an app is uninstalled or a token is revoked

1. Identify `api_app_id`, `team_id`, event type, and `event_id`.
2. If `tokens_revoked`, read user IDs in `tokens.oauth` and `tokens.bot` to locate the exact token records.
3. If `app_uninstalled`, identify the installation generation to close.
4. Deduplicate the event and verify it is not older than the current installation.
5. Transition token/installation statuses to revoked or uninstalled inside a transaction.
6. Increment generation, invalidate caches, and clear related refresh leases.
7. Cancel pending/retry/scheduled application jobs and block workers holding older generations.
8. Reconcile in-flight requests; keep `UNKNOWN` if it is unclear whether Slack accepted the message.
9. Determine whether OAuth reauthorization/reinstall is needed or only a single token needs re-issuance.
10. After reinstalling, create a new generation, persist the new token pair, and re-enable only valid tasks.

Logs should include event ID, app/workspace alias, installation generation, token type, user ID, job ID, and cleanup decision. Never log token values or webhook URLs.

## 17. Key takeaways

`tokens_revoked` reports specific tokens being revoked; `app_uninstalled` reports that the app has been completely removed from an installation. In `tokens_revoked`, the `oauth` and `bot` arrays contain user IDs, not token strings. `auth.revoke` revokes a single token; `apps.uninstall` removes the app and revokes all tokens of the installation. Never confuse these cases with `missing_scope`, rate limits, or network failures.

In Java/Spring, enable appropriate Events API handlers, and use Bolt's `enableTokenRevocationHandlers()` if your custom `InstallationService` implements `deleteBot`, `deleteInstaller`, and `deleteAll`. On uninstall, stop queues, retries, schedulers, and workers via installation status and generation fencing—never just delete tokens from the database. Process events idempotently regardless of arrival order and keep tombstones so stale events cannot wipe out a newer reinstallation. These steps ensure the system stops sending promptly, protects other workspaces, and avoids retrying with revoked credentials.

## References

- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: `auth.revoke` method](https://docs.slack.dev/reference/methods/auth.revoke/)
- [Slack: `apps.uninstall` method](https://docs.slack.dev/reference/methods/apps.uninstall/)
- [Slack: Using token rotation — uninstalling apps](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack Java SDK: App Distribution (OAuth) — revocation handlers](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)

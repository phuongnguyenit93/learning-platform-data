# Synchronizing token refresh operations across multiple workers

When a Slack app is installed in multiple workspaces or a single workspace has multiple workers processing notifications, workers can concurrently read an access token that is nearing expiration. If all of them call `oauth.v2.access` with the same refresh token, they compete to use the same credential. Slack refresh tokens are designed for single use: the first successful request issues a new access token and a new refresh token; the old refresh token is then revoked. Remaining workers may receive errors, or one worker may overwrite the new token with stale data if the application does not control persistence.

The solution is to coordinate refreshes per installation and per token type. At any moment, only one worker holds the right to use the current refresh token; remaining workers wait, re-read the new token pair from shared storage, and continue. Persisting the access token, refresh token, and expiration timestamp must be an atomic update. With multiple Java/Spring instances, an in-memory lock inside one JVM is insufficient; you need a distributed coordination mechanism or database-level locking.

## 1. Why can multiple workers break token rotation?

When token rotation is enabled, Slack access tokens expire after 12 hours. The application uses the refresh token to call `oauth.v2.access`, receiving a new access token and the next refresh token. The old refresh token is single-use; independent workers cannot all spend it simultaneously.

Example of two workers reading the same installation record:

```text
Token store before refresh:
  access_token  = A0
  refresh_token = R0
  expires_at    = 12:00

Worker A reads A0/R0 ──┐
                       ├── both call oauth.v2.access(refresh_token=R0)
Worker B reads A0/R0 ──┘

Slack accepts one refresh:
  access_token  = A1
  refresh_token = R1

The remaining worker uses already-consumed R0 and receives an error.
```

Even when only one refresh request succeeds, the system can still suffer overwrite bugs:

1. Worker A receives `A1/R1` and persists it successfully.
2. Worker B still holds stale `A0/R0` in memory.
3. A stale write or mis-synchronized cache writes back `A0/R0`.
4. Subsequent workers keep using the old refresh token and refreshes fail.

Therefore, you must prevent both race conditions: multiple workers calling Slack with the same refresh token, and a stale worker overwriting the new token pair.

## 2. Token rotation rules to keep in mind

According to Slack OAuth token rotation guidance:

- Rotating access tokens expire after `expires_in` seconds; with current token rotation, Slack returns `expires_in: 43200` (12 hours).
- Refresh tokens are single-use. Every successful refresh must save the new refresh token and use it for the next cycle.
- `oauth.v2.access` requires `client_id`, `client_secret`, `grant_type=refresh_token`, and the current refresh token.
- Slack revokes used refresh tokens after a short grace period. Do not rely on the grace period to let multiple workers refresh concurrently.
- Calling refresh does not immediately invalidate the old access token; the old access token can still work until its expiration time.
- Slack enforces a limit of at most two active access tokens in certain repeated pre-expiry refresh cases. Do not refresh on every request or let every replica run its own rotation loop.
- Token rotation cannot be turned off once enabled in app settings. Test thoroughly in a development workspace before enabling in production.

Do not hardcode a 12-hour duration into logic if the response provides `expires_in`. Store the expiration timestamp computed from the response and use a configurable buffer to refresh ahead of expiration. This lets the system adapt to policy changes or token types with different characteristics.

## 3. Lock at the right scope: installation and token subject

Do not use a single global lock across all workspaces. Each workspace installation has its own token lifecycle. Furthermore, bot tokens and user tokens are two independent token pairs.

A coordination key may consist of:

```text
app_id
+ enterprise_id
+ team_id
+ token_type (BOT or USER)
+ user_id (for user tokens only)
```

For bot tokens, the lock typically binds to the workspace or enterprise installation. For user tokens, you must include the user ID because each installer/user can have a separate token pair. Normalize how `null` values of `enterprise_id` or `team_id` are represented so database/Redis keys do not accidentally conflate two installations.

| Token | Identifying data | Recommended refresh key |
|---|---|---|
| Bot token | App + enterprise/workspace installation | `appId:enterpriseId:teamId:BOT` |
| User token | App + enterprise/workspace + user | `appId:enterpriseId:teamId:USER:userId` |
| Rotating app-level token | App + token record/name or token identifier | A dedicated key per app-level token record |

Never share the same refresh lock for bot tokens and user tokens. Never share token pairs across workspaces. If an installation holds both bot and user tokens, each pair must be refreshed and stored independently.

## 4. Storing token pairs in shared storage

When running multiple replicas, every worker must read from the same durable data source. You can use PostgreSQL/MySQL, Redis backed by a database, or a shared installation store. Never store refresh tokens solely in static variables, local files, or per-container caches.

Illustrative relational schema:

```sql
CREATE TABLE slack_installation_token (
    token_record_id       VARCHAR(128) PRIMARY KEY,
    app_id                VARCHAR(64) NOT NULL,
    enterprise_id         VARCHAR(64),
    team_id               VARCHAR(64),
    token_type            VARCHAR(16) NOT NULL,
    user_id               VARCHAR(64),
    access_token_cipher   TEXT NOT NULL,
    refresh_token_cipher  TEXT NOT NULL,
    expires_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    token_version         BIGINT NOT NULL,
    refresh_state         VARCHAR(24) NOT NULL,
    lease_owner           VARCHAR(128),
    lease_until           TIMESTAMP WITH TIME ZONE,
    refresh_generation    BIGINT NOT NULL DEFAULT 0,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

This is an illustrative schema; add unique constraints matching your real installation key. `access_token_cipher` and `refresh_token_cipher` must store ciphertext from the application/KMS encryption layer, never plaintext tokens. `token_version` supports optimistic concurrency; `lease_owner`, `lease_until`, and `refresh_generation` support refresh coordination.

Persist the access token, refresh token, and `expires_at` in the same transaction. Never update the access token first and update the refresh token in a separate transaction. If the process crashes between two writes, the system may save the new access token while losing the new refresh token, preventing future refreshes.

## 5. Single-flight workflow: one worker refreshes, others wait

Single-flight means only one refresh operation is in progress for a given token pair. Other requests do not call Slack with the old refresh token; they wait for the result or re-read the record once the winning worker finishes.

General workflow:

1. Worker reads the latest token record.
2. If `expires_at` is well beyond the refresh threshold, use the current access token.
3. If the token is nearing expiration, the worker attempts to acquire a lease/lock for that specific token record.
4. If lock acquisition fails, the worker waits briefly or re-reads the store; it does not call refresh.
5. The lock-winning worker re-reads the record after acquiring the lock, because another worker may have updated the token just moments earlier.
6. If the updated record already contains a valid access token, release the lock and use the new token.
7. If refresh is still needed, call Slack using the latest refresh token from the record.
8. Upon success, save the new access token, new refresh token, and `expires_at` inside a transaction with version/generation checks.
9. Release the lease once the transaction commits.
10. Waiting workers re-read the record and use the new access token.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Shared token store
    participant Slack as Slack OAuth API
    A->>DB: Read token record version 7
    B->>DB: Read token record version 7
    A->>DB: Acquire refresh lease
    DB-->>A: Lease granted, generation 12
    B->>DB: Acquire refresh lease
    DB-->>B: Lease busy
    B->>DB: Wait / re-read later
    A->>DB: Re-read current refresh token
    A->>Slack: oauth.v2.access(refresh_token=R7)
    Slack-->>A: A8, R8, expires_in
    A->>DB: Atomic save A8/R8/expiry, version 8
    A->>DB: Release lease
    B->>DB: Re-read token record
    DB-->>B: A8/R8, version 8
    B->>B: Use A8; do not refresh R7
```

The critical detail is that worker B must re-read the token after failing to acquire the lock. Never keep the earlier copy of `R7` and call refresh after worker A finishes.

## 6. Using leases and fencing/versions to prevent stale writers

A distributed lock must handle cases where a worker hangs or loses connectivity while holding the lock. A time-bounded lease lets another worker take over if the owner dies. However, if a lease expires while an old worker's OAuth request is still in flight, a new worker could start refreshing the same refresh token. Since Slack does not accept fencing tokens from applications, leases must be renewed when needed and configured with a duration longer than the maximum OAuth request timeout plus a safety buffer.

Two complementary mechanisms can be combined:

- **Lease owner + lease expiry:** only the worker holding the current lease may initiate a refresh.
- **Fencing generation or token version:** each lease grant increments a generation counter; when saving results, the database accepts only the generation/version owned by that worker. Stale workers cannot overwrite a newer token pair.

Conceptual SQL to claim a lease:

```sql
UPDATE slack_installation_token
SET lease_owner = :workerId,
    lease_until = :leaseUntil,
    refresh_generation = refresh_generation + 1,
    refresh_state = 'REFRESHING'
WHERE token_record_id = :recordId
  AND expires_at <= :refreshThreshold
  AND (lease_until IS NULL OR lease_until < :now);
```

If `1` row is updated, the worker has claimed the lease. If `0` rows are updated, another worker holds the lease or the token does not yet need refreshing. Re-read the record to distinguish the two cases.

When saving the result, check generation and version:

```sql
UPDATE slack_installation_token
SET access_token_cipher = :newAccessCipher,
    refresh_token_cipher = :newRefreshCipher,
    expires_at = :newExpiresAt,
    token_version = token_version + 1,
    refresh_state = 'READY',
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE token_record_id = :recordId
  AND lease_owner = :workerId
  AND refresh_generation = :generation
  AND token_version = :versionBeforeRefresh;
```

If the update affects zero rows, the worker no longer holds write authority. Never overwrite with an unconditional `save()`. Re-read the current record and proceed based on the new version.

Fencing/versions protect the store from stale writers; they do not stop Slack from receiving two refresh requests concurrently in flight over the network. Therefore, keep leases stable throughout the entire OAuth request, renew leases if processing takes long, and set HTTP timeouts shorter than the lease window.

## 7. Handling workers that lose the lease

Losing workers should not tie up threads in a tight polling loop. Options include:

- Waiting on notifications/events from the distributed lock service if supported by infrastructure.
- Polling the database/Redis with short exponential backoff, jitter, and a total timeout bound.
- Returning the business request to a queue until the token provider becomes ready.
- Re-reading the token record before each use, checking `token_version` to discard stale cache entries.

If the old access token has not expired yet, workers can keep using it while another worker refreshes, because Slack does not immediately invalidate the old access token upon refresh. However, never use the old refresh token to trigger another refresh. If the access token is already expired and the other worker has not persisted the new token yet, wait within a reasonable limit and then transition the failure to a recoverable error state.

Never create a single refresh lock for the entire application. An overly broad lock forces independent workspaces to wait on each other and hurts throughput. Each token record needs its own lock.

## 8. Calling `oauth.v2.access` and persisting the new token pair

The refresh request uses OAuth v2:

```http
POST https://slack.com/api/oauth.v2.access
Content-Type: application/x-www-form-urlencoded

client_id=YOUR_CLIENT_ID
client_secret=YOUR_CLIENT_SECRET
grant_type=refresh_token
refresh_token=CURRENT_REFRESH_TOKEN
```

A successful response contains the new access token, new refresh token, and expiration:

```json
{
  "ok": true,
  "access_token": "xoxe.xoxb-...",
  "token_type": "bot",
  "expires_in": 43200,
  "refresh_token": "xoxe-...",
  "scope": "chat:write,channels:read",
  "team": {
    "id": "T0123456789"
  }
}
```

Java example using Slack API Client (model/getter names should be verified against your pinned SDK version):

```java
OAuthV2AccessResponse response = methods.oauthV2Access(req -> req
    .clientId(clientId)
    .clientSecret(clientSecret)
    .grantType("refresh_token")
    .refreshToken(currentRefreshToken));

if (!response.isOk()) {
    throw new SlackTokenRefreshException(response.getError());
}

Instant newExpiresAt = clock.instant().plusSeconds(response.getExpiresIn());

tokenRepository.replaceTokenPairAtomically(
    tokenRecordId,
    expectedVersion,
    expectedGeneration,
    encrypt(response.getAccessToken()),
    encrypt(response.getRefreshToken()),
    newExpiresAt
);
```

`replaceTokenPairAtomically` is an application-defined repository method. It must verify version/generation and update both tokens plus `expires_at` in one transaction. Never log `currentRefreshToken`, the full response object, or either new token.

## 9. Using Bolt for Java and `InstallationService`

If the application uses Bolt for Java with an OAuth installation store, the SDK supports token rotation. The Java SDK documentation requires an `InstallationService` compatible with token rotation where the new fields are persisted and loaded accurately.

According to the Bolt Java v1.9.0 release notes, a custom `InstallationService` must:

- Implement `saveBot(Bot bot)`.
- Update `findBot`/`saveBot` to persist and return `botRefreshToken` and `botTokenExpiresAt`.
- Update `Installer` persistence to store and return `installerUserRefreshToken` and `installerUserTokenExpiresAt`.
- If persisting both bot and installer together, update the corresponding save methods to preserve the new token pairs.

Bolt authorization middleware uses `TokenRotator` to check for expiring tokens; when refresh is needed, the middleware updates the access token, refresh token, and expiry on the model, then calls `InstallationService` to save it. With multiple workspaces, use an `InstallationService` keyed and stored per installation rather than a global bot token.

### What Bolt does not automatically solve for every deployment

Bolt automates the refresh flow at the framework level when configured properly, yet your custom `InstallationService` still determines how data is persisted. Do not assume a naive `saveBot()` is safe against multiple replicas concurrently reading and refreshing the same record. Ensure the store enforces atomic updates, version checks, and distributed coordination per installation.

Specifically, middleware can read an installation, invoke `TokenRotator.performTokenRotation(...)`, and then call `saveBot(...)`/`saveInstallerAndBot(...)`. If multiple replicas read the same refresh token before any replica saves the result, the underlying store needs a single-flight mechanism so only one replica calls refresh. Adding `synchronized` in a single instance does not protect other instances.

Illustrative custom service structure:

```java
public final class SharedInstallationService implements InstallationService {
    private final InstallationRepository repository;
    private final DistributedRefreshCoordinator refreshCoordinator;

    @Override
    public Bot findBot(String enterpriseId, String teamId) {
        return repository.findBot(enterpriseId, teamId);
    }

    @Override
    public void saveBot(Bot bot) {
        repository.saveBotWithVersionCheck(bot);
    }

    // Remaining InstallationService methods are implemented
    // according to the application's schema, authorization, and installation history.
}
```

This snippet illustrates store responsibilities only; `InstallationService` has additional methods that must be implemented for your SDK interface version. Integrate `DistributedRefreshCoordinator` at the point actually performing the refresh or in the corresponding authorization/service layer. Do not treat this condensed example as a complete, directly compilable implementation.

When using Bolt, enable handling for `tokens_revoked` and `app_uninstalled` events to delete or disable matching installation records. This prevents the store from continuing to serve revoked tokens or uninstalled apps.

## 10. Handling errors during refresh

Not every refresh error can be retried with the current refresh token.

| Scenario | Handling |
|---|---|
| Worker fails to acquire lease | Re-read token store; if already refreshed, use the new token; if another worker is refreshing, wait |
| Slack returns success | Persist access token + refresh token + expiry atomically, then release lease |
| Slack returns refresh token auth error | Re-read store first; another worker may have rotated it. If store still holds the old refresh token and no refresh is running, flag for reauthorization/investigation |
| HTTP 429 | Honor `Retry-After`; hold lease or coordination state per policy so other workers do not immediately hit the same token |
| HTTP 5xx before Slack processed it | Retry within bounds if known unprocessed; maintain single-flight |
| Timeout after sending request | Outcome unknown; do not immediately reuse old refresh token across workers |
| Database fails after Slack issued new tokens | Mark `REFRESH_UNKNOWN`; prefer recovering the new result from the worker/secure secret store if still held; never overwrite with old tokens |
| `invalid_grant` or refresh token revoked | Check for newer records and installation status; if no valid token pair exists, prompt OAuth reauthorization/reinstall per workflow |

### The `REFRESH_UNKNOWN` state

A difficult edge case happens when Slack consumes the refresh token and returns the new token pair, but the worker dies before saving the response. The database still holds the old refresh token, while Slack may have invalidated it. Another worker using the old token will receive an error.

There is no safe way to derive the new refresh token from the old access token or reconstruct the token string. Because refresh tokens are secrets returned only in the response, the application must try to retain the response securely in memory and commit immediately. If the result is completely lost, reinstallation/reauthorization may be required to obtain a new token pair. Never infinitely auto-retry or fall back to old tokens.

On request timeouts, Slack may have received and processed the request even though the client received no response. Mark the state as unknown, inspect worker/transaction/sanitized logs, and await coordination resolution. Do not treat Slack's grace period as a guarantee that replaying the old refresh token is safe.

## 11. Updating caches and clients after refresh

Many applications cache tokens in memory to reduce database queries. After one worker finishes refreshing, other instances must stop using the old refresh token. Approaches include:

- Cache tokens by `token_record_id` together with `token_version`.
- Emit an invalidation event after transaction commit; events are hints only, while the database remains the source of truth.
- On cache miss or stale version, re-read the latest token pair.
- Never cache a refresh token beyond its current version; never populate cache before database transaction commit.
- For in-flight API requests using the old access token, allow them to finish if Slack still accepts the token; for the next refresh, always read the new refresh token.

Never broadcast plaintext tokens over a message queue or logs. If invalidation events carry only the installation key and new version, there is no need to put tokens in the event.

## 12. Proactive refresh schedules and expiration buffers

Do not wait for access tokens to expire before refreshing. Schedule refreshes ahead of `expires_at` with enough buffer for:

- Clock skew across instances.
- Lock/lease acquisition wait time.
- Network timeouts and retries.
- OAuth API load and database commit latency.
- Queue or scheduler delays.

You can configure a refresh window—a lead time before expiration—without refreshing too early or on every request. Use `expires_in` from the response to calculate `expires_at`, and refresh only when the token approaches expiration per policy. A scheduled job should only emit a signal that "this token needs checking"; the coordinator itself must still re-check expiration and acquire the lease before calling Slack.

Example condition:

```java
boolean shouldRefresh(Instant expiresAt, Instant now, Duration safetyWindow) {
    return !expiresAt.isAfter(now.plus(safetyWindow));
}
```

Set the safety window based on your SLA and real system latency. If workers restart and re-run scheduled jobs, leases/single-flight must still protect token records from concurrent refreshes.

## 13. Isolating multiple workspaces and multiple apps

For apps installed in multiple workspaces, never store tokens in a single global `SLACK_BOT_TOKEN` variable. The OAuth installation store must distinguish app, enterprise, team, and user when needed. Each installation has its own token pair and expiry.

Example:

| Installation | Token record | Independent refresh? |
|---|---|---|
| App A / Team T1 / Bot | `A:T1:BOT` | Yes |
| App A / Team T2 / Bot | `A:T2:BOT` | Yes |
| App A / Team T1 / User U1 | `A:T1:USER:U1` | Yes |
| App A / Team T1 / User U2 | `A:T1:USER:U2` | Yes |
| App B / Team T1 / Bot | `B:T1:BOT` | Yes |

Locking per installation ensures workers for Team T1 do not block Team T2, and refreshing a bot token does not block user tokens. When uninstalling an app or revoking a token, update only the matching record and cache; never delete another workspace's credentials.

## 14. Protecting tokens throughout the pipeline

Refresh tokens typically outlive access tokens and can mint subsequent tokens. Treat them as high-sensitivity secrets:

- Encrypt access tokens, refresh tokens, and client secrets at rest.
- Restrict read/write permissions on the token store by service account and environment.
- Never log request forms, `Authorization` headers, full JSON responses, or token exceptions.
- Never place tokens in metric labels, trace spans, or audit messages.
- Never send plaintext tokens over Redis Pub/Sub, queues, or event buses.
- Use TLS for database/Redis and OAuth endpoints.
- Keep audit records of refresh timestamps, installation keys, token versions, and outcomes without token values.
- Delete or disable token records upon receiving `tokens_revoked`/`app_uninstalled` or when an installation is removed.
- Separate client secrets from bot/user tokens and grant access only to components calling OAuth refresh.

If a token leak is detected, revoke/rotate per Slack's process and investigate recent refreshes. Never simply scrub logs and keep using exposed credentials.

## 15. Testing multi-worker synchronization

Single-worker unit tests are insufficient to prove concurrency safety. Simulate multiple workers reading the same token record and hitting the refresh threshold together.

Scenarios to test:

- Two or more workers concurrently detect the same expiring token; only one calls `oauth.v2.access`.
- Lease-losing workers re-read the new token pair and never use the old refresh token.
- Two different workspaces can refresh in parallel without blocking one another.
- Bot tokens and user tokens in the same workspace use separate locks.
- The new token pair and `expires_at` are persisted in the same transaction.
- A stale worker cannot overwrite a record with a newer `token_version` or fencing generation.
- Leases renew while an OAuth request is still running; leases do not expire mid-flight and admit a second refresh request.
- A worker dying before calling Slack releases the lease after timeout.
- A worker dying after Slack succeeds but before committing produces `REFRESH_UNKNOWN` rather than blindly retrying the old refresh token.
- `invalid_grant` on a losing worker causes it to re-read the store before demanding reauthorization.
- Old access tokens still valid within Slack's window are not confused with stale refresh tokens.
- Caches across instances invalidate by version after commit.
- Secrets never appear in logs, traces, metrics, or test reports.

Conceptual concurrency test example:

```java
@Test
void onlyOneWorkerRefreshesTheSameTokenRecord() throws Exception {
    // Arrange: same installation record with expiring access A0, refresh R0.
    // Launch multiple workers concurrently with the same tokenRecordId.
    // Mock OAuth endpoint to count refresh calls and return A1/R1.

    // Assert:
    // - OAuth refresh is invoked exactly once.
    // - Database persists only one new token pair A1/R1.
    // - All workers end up using the new version or waiting boundedly.
    // - No worker writes back A0/R0.
}
```

In integration tests, use real test database/Redis instances to verify atomic updates and leases. Mocking OAuth responses only validates application logic; it does not prove Slack refresh tokens are reusable. Never use production refresh tokens in tests.

## 16. Runbook when multiple workers report refresh failures

When encountering `invalid_grant`, `invalid_auth`, or multiple workers reporting expired tokens:

1. Identify the affected app, enterprise/workspace, token type, and user ID.
2. Inspect the current token record, `token_version`, `expires_at`, `refresh_state`, and lease metadata without exposing plaintext tokens.
3. Check whether another worker just refreshed and committed a new version.
4. If the version incremented, invalidate stale caches and use the new token pair.
5. If a lease is actively held, do not start a parallel refresh; wait for the lease owner.
6. If a lease expired, check whether the old worker might still have an OAuth request in flight before granting a new lease.
7. If Slack may have consumed the refresh token while the database lacks the new pair, mark `REFRESH_UNKNOWN` and block blind retries.
8. If the refresh token is truly revoked or the new token cannot be recovered, execute OAuth reauthorization/reinstallation per procedure.
9. After recovery, verify multiple workers pick up the new token version and monitor refresh errors for at least one cycle.

Operational logs should include internal `token_record_id`, installation alias, token type, version, generation, worker ID, lease hold duration, and Slack error code. Never log access tokens, refresh tokens, or client secrets.

## 17. Key takeaways

Slack refresh tokens are single-use; when multiple workers share a token pair, only one worker may perform the refresh. Lock by app/installation/token type/user, re-read the record after acquiring the lease, store access token + refresh token + expiry atomically, and use versions/fencing to block stale writers. Across multiple instances, `synchronized` or `ConcurrentHashMap` inside a single JVM is insufficient.

Bolt for Java supports token rotation when `InstallationService` persists refresh token and expiry fields properly, yet custom stores must still enforce distributed synchronization. If a refresh request times out after possibly reaching Slack, treat it as `REFRESH_UNKNOWN`; never blindly replay the old refresh token. Securing token stores, testing concurrency, and maintaining a reauthorization runbook let Java/Spring applications keep Slack connections stable across multiple workspaces and workers.

## References

- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Tokens](https://docs.slack.dev/authentication/tokens/)
- [Slack Java SDK: App Distribution (OAuth)](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
- [Slack Java SDK: Bolt for Java v1.9.0 release notes](https://github.com/slackapi/java-slack-sdk/releases/tag/v1.9.0)
- [Slack Java SDK: MultiTeamsAuthorization token rotation middleware (v1.9.0)](https://github.com/slackapi/java-slack-sdk/blob/v1.9.0/bolt/src/main/java/com/slack/api/bolt/middleware/builtin/MultiTeamsAuthorization.java)

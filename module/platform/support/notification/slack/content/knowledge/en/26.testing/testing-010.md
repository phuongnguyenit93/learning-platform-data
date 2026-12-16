# Testing tenant isolation, token rotation, and halting delivery on app uninstall

A single Slack app can be installed across multiple workspaces and serve multiple tenants within the same Java/Spring application. Each installation has its own credentials, scopes, channels, and lifecycle. Three high-impact bugs are using the wrong tenant's credentials, continuing to send with stale tokens after token rotation, and still delivering notifications to a workspace after an administrator uninstalls the app.

Testing these cases requires going beyond a unit test confirming the sender calls the Slack API. You must prove that tenant A cannot use tenant B's tokens or destinations; new tokens are persisted and used consistently after refresh; and all queued deliveries are blocked once an installation is uninstalled or a token is revoked. Tests should cover repositories, secret stores, caches, OAuth clients, queue workers, race conditions, and the integrated path from events to the Slack adapter.

    flowchart TD
        A[Tenant test event] --> B[Resolve installation]
        B --> C[Load credential for installation]
        C --> D{Installation active?}
        D -->|No| E[Block delivery]
        D -->|Yes| F{Token still valid?}
        F -->|No| G[Refresh token]
        G --> H[Persist new token version]
        H --> I[Invalidate old cache]
        F -->|Yes| J[Send Slack]
        I --> J
        J --> K[Record delivery result]
        E --> L[Audit and do not retry sending]

## 1. Testing objectives and trust boundaries

In multi-workspace installations, every delivery must execute within its verified context. That context includes the internal tenant, installation, workspace or enterprise, recipient key, and transport. Never use workspace names or channel names as routing proof because they can collide or change.

Three core objectives:

1. **Tenant isolation:** a delivery only reads credentials and destinations belonging to the installation resolved for the corresponding tenant.
2. **Token rotation:** when Slack issues a new access token and refresh token, the system persists the new version, invalidates stale caches, and stops reusing superseded refresh tokens.
3. **Uninstall/revoke enforcement:** when the app is uninstalled or tokens are revoked, no new deliveries are sent via that installation; queued jobs are blocked or handled per explicit policy.

Test scope includes:

- OAuth callbacks and installation registry.
- Repositories querying installations/destinations.
- Secret manager adapters and token providers.
- Client/token caches.
- Workers and delivery queues.
- Handlers for uninstall or revoke events.
- Slack Web API/Incoming Webhook adapters.
- Audit logs, metrics, and delivery states.

Automated tests do not need production workspaces or real credentials. Use mock fixtures, mock servers, and a dedicated development workspace for contract/end-to-end tests.

## 2. Data model to test

Each app installation should have a stable internal installation ID. Metadata may include:

| Field | Meaning |
|---|---|
| installation_id | Internal installation identifier |
| tenant_id | Tenant owning the integration in the application |
| app_id | Slack app ID |
| team_id | Workspace ID when installation is workspace-scoped |
| enterprise_id | Enterprise ID if applicable |
| bot_user_id | Bot user of the installation |
| status | ACTIVE, DISABLED, UNINSTALLED, REVOKED, or REAUTH_REQUIRED |
| credential_version | Current credential version |
| access_token_secret_ref | Access token reference in secret store |
| refresh_token_secret_ref | Refresh token reference if token rotation is enabled |
| access_token_expires_at | Access token expiration timestamp |
| scopes | Actual scopes granted by Slack |
| installed_at / updated_at | Lifecycle timestamps |

Destinations are stored separately, bound to an installation:

| Field | Meaning |
|---|---|
| destination_id | Mapping identifier |
| installation_id | Installation owning the destination |
| recipient_key | Logical recipient key, e.g., support-on-call |
| channel_id | Target Channel ID if using Web API |
| transport | WEB_API or INCOMING_WEBHOOK |
| secret_ref | Webhook URL reference if using webhooks |
| enabled | Whether destination is permitted for use |

Deliveries retain the installation resolved at creation time:

| Field | Meaning |
|---|---|
| delivery_id | Identifier for one delivery to a recipient |
| tenant_id | Source tenant |
| installation_id | Selected installation |
| workspace_id | Verified team/enterprise context |
| recipient_key | Logical recipient |
| status | PENDING, SENDING, SENT, RETRY_WAIT, BLOCKED, or FAILED |
| attempt_count | Attempt count |
| last_error | Normalized error code |

Tables can use foreign keys to installation and appropriate unique constraints. If one tenant can install the same app across multiple workspaces, do not assume a 1:1 mapping between tenant ID and installation ID. For Enterprise Grid, handle contexts where team ID may be absent explicitly rather than substituting workspace names.

## 3. Designing fixtures for at least two tenants

Tenant isolation tests require at least two tenants and two installations with distinct tokens/destinations. With only one tenant, a test can pass even if the code relies on a global token.

Sample fixture:

| Attribute | Tenant A | Tenant B |
|---|---|---|
| tenant_id | tenant-a | tenant-b |
| installation_id | inst-a | inst-b |
| team_id | T_A | T_B |
| bot token secret ref | secret/slack/inst-a/bot | secret/slack/inst-b/bot |
| dummy bot token | ACCESS_TOKEN_A_TEST | ACCESS_TOKEN_B_TEST |
| recipient key | support-on-call | support-on-call |
| channel_id | C_A_SUPPORT | C_B_SUPPORT |
| transport | WEB_API | WEB_API |

Both tenants intentionally share the same recipient key and can share the same channel display name, yet have different channel IDs and credentials. This catches code that accidentally looks up by channel name or global recipient key while ignoring the installation.

Dummy secrets are used only in tests and hold no Slack permissions. Do not print fixture tokens to consoles or test reports unnecessarily. Sentinels like TOKEN_A and TOKEN_B can be used in mocks, while still asserting logs never contain those values.

## 4. Testing tenant isolation at the repository layer

Repositories must query destinations scoped to the resolved installation. A query filtering solely by recipient key can return another tenant's destination when keys match.

Tests should cover:

- Looking up an installation by tenant returns the active installation.
- Looking up a destination by installation ID and recipient key returns the right channel.
- Tenant A cannot read destinations bound to installation B.
- Identical recipient keys exist in A and B without cross-contaminating results.
- DISABLED/UNINSTALLED installations are never returned as active.
- Mismatched workspace/enterprise context fails lookup explicitly.
- Missing mappings return INSTALLATION_MISSING or DESTINATION_MISSING rather than falling back to the first record.

Example repository query:

    Optional<SlackDestination> findEnabledByInstallationIdAndRecipientKey(
        String installationId,
        String recipientKey
    );

Tests should seed data for both tenants in the same test database to prove filters genuinely isolate rows. Use H2 or Testcontainers depending on SQL dialect, transaction, and unique-constraint fidelity. If logic relies on row-level security or database-specific upserts, prefer Testcontainers matching the production database engine.

## 5. Testing that the sender never uses the wrong token

Mock the credential provider and Slack client factory to observe which token is selected. When sending a tenant A event, only inst-a's token may enter the Web API client. When sending a tenant B event, only inst-b's token may enter its client.

Conceptual test example:

    @Test
    void tenantAUsesOnlyInstallationATokenAndChannel() {
        when(installationService.requireActiveForTenant("tenant-a"))
            .thenReturn(installationA);
        when(destinationResolver.requireEnabled("inst-a", "support-on-call"))
            .thenReturn(destinationA);
        when(credentialProvider.botToken("inst-a"))
            .thenReturn("ACCESS_TOKEN_A_TEST");

        sender.send("tenant-a", "support-on-call", "test message");

        verify(methodsClientFactory).forInstallation("inst-a", "ACCESS_TOKEN_A_TEST");
        verify(webApiA).chatPostMessage(argThat(request ->
            request.channel().equals("C_A_SUPPORT")
        ));
        verifyNoInteractions(webApiB);
    }

This is a structural example; actual builders/request types depend on the Slack Java SDK version and project abstractions. If the client factory caches clients, assert the cache key includes installation ID and credential version. Never key solely on tenant ID if a tenant can hold multiple installations.

Important negative tests:

- Tenant A event whose payload attempts to specify installation B: server must ignore or reject the untrusted field.
- Destination B passed to the sender alongside installation A: validation must fail.
- Installation A inactive: credential provider and Slack client are never called.
- Secret store errors for A: never fall back to token B.
- Token A revoked: never retry with a default app token or another user token.

## 6. Testing caching and credential isolation

Caching can break tenant isolation even when repositories are sound. For example, a cache key using only the recipient key support-on-call causes tenant B requests to reuse tenant A's cached channel or client.

Cache keys should include:

- installation ID;
- credential version or secret version;
- credential/client type;
- if needed, Slack app ID or workspace context.

Never use plaintext tokens as cache keys or log keys. When credential version increments, stale cache entries must be invalidated or never selected for new requests.

Cache tests:

1. Resolve clients for inst-a and inst-b; verify the two clients do not share credentials.
2. Send another request for inst-a; cache hit must still point to inst-a's current version.
3. Increment inst-a's credential version; new requests must receive the new client/token.
4. Invalidating inst-a does not remove or alter inst-b's credentials.
5. Uninstall inst-a; all related cache entries must be evicted from the send path.
6. Cache miss when secret store fails must raise an error; never return another tenant's entry.

If the cache is distributed, test serialization and invalidation events. If caches are local per replica, test that every replica observes version changes or checks installation state prior to sending. Pure TTLs can let stale tokens linger too long after uninstall.

## 7. Token rotation: lifecycle and data that must change

When a Slack app enables token rotation, access tokens expire and refresh tokens are used to obtain new access tokens. Slack returns expiration metadata alongside new credentials in the OAuth response; the application should rely on response values and current configuration rather than hardcoding assumed lifetimes.

A successful refresh can replace both the access token and refresh token. The system must:

1. Claim refresh rights for the installation.
2. Read the current refresh token from the secret store.
3. Call the OAuth token endpoint with grant type refresh token.
4. Validate the response and required fields.
5. Persist the new access token, new refresh token, and expiry metadata.
6. Increment the credential version.
7. Update installation pointers/metadata consistently.
8. Invalidate the stale client cache.
9. Route new requests to the new credential version.

Never keep using an old refresh token once Slack has issued a replacement refresh token. Never mark rotation successful merely because the endpoint returned HTTP 200; verify response validity and confirm persistence of the new credentials.

## 8. Testing refresh token requests and responses

Use a mock HTTP server or mock OAuth client to verify the request sends the right grant type, client ID, client secret, and refresh token for the refreshing installation. Never call real OAuth in unit tests.

Response cases to test:

- Success with new access token, new refresh token, and valid expiry metadata.
- HTTP 200 with an error body or missing required tokens.
- Invalid/revoked refresh token.
- Wrong client secret.
- HTTP 429 or 5xx.
- Timeout before receiving response.
- Valid response but secret store/database fails to save new tokens.
- Response with invalid or already-expired expiry metadata.

Do not assume every Slack OAuth response includes identical fields across all modes. When token rotation is enabled, validate the fields Slack requires for that mode. If the app does not enable rotation, do not execute refresh flows or require dummy refresh tokens.

Sample mock response body:

    {
      "ok": true,
      "access_token": "xoxb-new-access",
      "refresh_token": "xoxe-new-refresh",
      "expires_in": 43200,
      "token_type": "bot",
      "scope": "chat:write"
    }

Tokens and lifetimes in this example are test data. In production code, read expiry from the response, compute expiration timestamps using a reliable clock, and redact tokens in HTTP logging/interceptors.

## 9. Testing atomic token updates

After a refresh, the access token and refresh token must update as one credential generation. Saving only the new access token with the old refresh token can cause the next refresh to fail. Saving only the new refresh token with the old access token can cause the sender to keep using an expired access token.

Transaction/persistence tests:

- Both tokens and expiry are saved under the same version.
- If partial saving fails, the installation is not marked rotation-complete.
- Cache is never invalidated toward an unpersisted version.
- New requests read only committed versions.
- New secret references are written to the right installation.
- Other installations' tokens remain untouched.

When the secret manager and database do not share a distributed transaction, design a clear stateful update sequence. For instance, create the new secret version first, then atomically swap the database pointer to the new version; only after the pointer commits, publish invalidation. On mid-flight errors, keep both old and new versions for reconciliation instead of deleting old secrets before knowing which pointer is active.

Token refresh can invalidate the old refresh token. Consequently, if Slack issued new tokens that the application failed to persist durably, mark the installation as needing recovery/reauthorization and raise an operational alert. Never silently keep retrying refresh with the old token and compounding failures.

## 10. Testing concurrent refreshes across multiple replicas

Two workers can notice an access token nearing expiry and both call refresh using the same refresh token. Under rotation, the second request can fail because the token was already consumed or replaced.

Use a distributed lock/lease, optimistic versioning, or single-flight per installation. The lock key must bind to installation ID, not a broad tenant key. Once one worker finishes refreshing, others read the new credential version instead of refreshing again.

Concurrency tests:

- Launch multiple concurrent requests for an installation near expiry.
- Assert only one refresh request is sent within the lock window.
- Remaining requests wait or read the new credential version.
- New refresh token commits only once.
- Two distinct installations can refresh in parallel.
- Expired lock from a dead worker lets another worker proceed after checking version.
- A stale worker cannot overwrite a newer token version with a slower response.

One technique is compare-and-set on version:

    UPDATE slack_installation
       SET credential_version = :newVersion,
           access_token_secret_ref = :newAccessRef,
           refresh_token_secret_ref = :newRefreshRef,
           access_token_expires_at = :expiresAt
     WHERE installation_id = :installationId
       AND credential_version = :expectedVersion;

If the updated row count is 0, another worker updated the version or the installation changed state. Do not overwrite; reload the record and decide next steps. This SQL is illustrative; ensure secret pointers and state update within appropriate transaction boundaries.

## 11. Testing cache invalidation after rotation

A common bug occurs when refresh succeeds yet the Slack client cache retains the stale token. Subsequent requests continue getting `invalid_auth` even though the secret store holds the new token.

Tests should verify:

- Before refresh, the factory returns a client for credential version 4.
- Successful refresh persists version 5.
- Cache invalidation event carries the exact installation ID and version 5.
- Subsequent requests never use the version 4 client.
- An in-flight request on version 4 may finish or fail; never let it revert the cache to version 4.
- Failed refreshes never evict currently valid credentials.
- Uninstall always invalidates client caches regardless of whether tokens remain unexpired.

If SDK clients hold connection pools or HTTP transports, manage their lifecycle. Do not leak unbounded clients on every rotation; close old clients safely after in-flight requests drain per SDK/transport mechanisms.

## 12. App uninstall: installation state must change immediately

When a workspace uninstalls the Slack app, the installation is no longer allowed to send messages. The application can receive corresponding lifecycle events such as app uninstall or token revoked if subscribed with required scopes; it must also treat authentication failures from the Slack API as an additional signal.

Upon confirming uninstall/revoke:

- Mark installation UNINSTALLED or REVOKED.
- Disable all destinations attached to the installation.
- Block creation of new deliveries for the installation.
- Stop workers from sending PENDING or RETRY_WAIT deliveries.
- Cancel or mark unsent scheduled notifications per policy.
- Invalidate token/client caches.
- Deactivate or delete secrets per retention policy.
- Write an audit event with timestamp, source, and reason.
- Notify integration owners via an independent channel if action is needed.

Do not delete delivery history or installation metadata needed for audits. Retain the terminal state so workers never accidentally treat an old installation as active.

## 13. Testing uninstall and revoke event handlers

If using the Events API, verify subscriptions and live payloads for the uninstall/revoke events your application relies upon. Event names and schemas must match current Slack documentation and installation type; never infer behavior from event names alone.

Handler tests:

- Valid event identifies the right team/enterprise and installation.
- Event from workspace A does not disable installation B.
- Duplicate events are idempotent.
- Event arriving after installation is already inactive never reverts state back to active.
- Events missing context are never applied by guessing an installation.
- Database updates and outbox/audit records commit consistently.
- Persistence failures never return a success ACK if transport must retry.

Beyond uninstall events, test the case where tokens are revoked before the app-uninstall event arrives. When the Slack API returns `invalid_auth` or `token_revoked`, mark the credential/installation as requiring reauthorization per policy and stop retrying with that token. A `missing_scope` error must be classified differently from uninstall: the app may still be installed while lacking permission for a specific method.

## 14. Blocking deliveries already queued

Disabling a destination in the database is insufficient if a worker already read the job and is preparing to send. Workers must check installation state right before calling Slack, not just at delivery creation time.

A guard can perform:

1. Load delivery and installation.
2. Verify delivery is non-terminal and installation is ACTIVE.
3. Verify destination is still enabled and belongs to that installation.
4. Claim the attempt using a lease/optimistic lock.
5. Re-check installation state if the job may have waited long after claim.
6. Send the request using the current credential version.
7. Persist outcome and attempt metadata.

When uninstall is recorded, unsent jobs transition to BLOCKED_APP_UNINSTALLED or CANCELLED. Never place them into normal retry queues. If the app is reinstalled later, do not automatically replay all old notifications; require an explicit replay policy checking event age and usefulness.

## 15. Race conditions between uninstall and in-flight requests

An HTTP request already sent to Slack cannot be recalled. If uninstall happens right as a worker is sending, the request may reach Slack before the disabled state takes effect. Therefore, the system must distinguish:

- Jobs that have not started an attempt: definitively blocked after inactive state commits.
- Attempts claimed but not yet sent: final state check blocks before sending.
- In-flight requests: cannot guarantee cancellation; record outcome when response arrives.
- Requests timing out during uninstall: `UNKNOWN` outcome; never retry with an inactive installation.
- Requests completed prior to uninstall: preserve `SENT` status and audit.

Use transactions/leases to serialize state changes and attempt claims as needed. However, do not hold database locks open across Slack network calls. You can check state right before the call, while still acknowledging a tiny race window between that check and bytes leaving the process.

Race tests must verify that once uninstall commits, no new attempts begin. In-flight attempts are recorded as in-flight/unknown and are never retried. Never claim a message already received by Slack can be recalled.

## 16. Reinstall must not resurrect stale credentials

When an admin reinstalls the app, Slack can issue new credentials and different scopes. Treat this as a new installation generation or update the installation under explicit versioning rules. Never flip the old state back to ACTIVE before new credentials are persisted and verified.

Tests to include:

- Reinstall creates a new credential version.
- Stale secret references are never used for new requests.
- Destinations must be re-verified; never assume old channels still exist or the bot is still invited.
- New installations do not mistakenly pick up deliveries from an old generation.
- Uninstall and reinstall history is preserved in audits.
- Old pending deliveries are never replayed automatically without policy checks on age and business relevance.
- Old caches are invalidated before enabling the sender for the new installation.

If reusing the same internal installation ID across reinstalls, increment the generation/version so all old delivery snapshots remain distinguishable. If creating a new installation ID, record `replaced_by`/`reinstall_of` links for auditing. Never overwrite credential history keyed solely on team ID without retaining versions.

## 17. Testing that tokens and secrets never leak

Tenant isolation is not only about picking the right token. Ensure tokens never appear in logs, exceptions, traces, test reports, or delivery payloads.

Security tests:

- Secret provider returns tokens for the exact installation ID.
- Tokens are never serialized into SlackDelivery or event payloads.
- HTTP client logging never prints Authorization headers or OAuth request bodies containing refresh tokens.
- Exceptions from the OAuth client are normalized without raw responses/tokens.
- MDC, trace attributes, and metric labels contain no secrets.
- Cache keys contain no plaintext tokens.
- Secret store ACLs prevent tenant A from reading tenant B's secrets.
- Webhook URLs are treated as secrets just like bot tokens.
- Test fixtures use only dummy tokens and never production credentials.

You can use sentinel strings in tests and scan captured logs:

    assertThat(capturedLogs)
        .doesNotContain("ACCESS_TOKEN_A_TEST")
        .doesNotContain("REFRESH_TOKEN_A_TEST");

Ensure the log appender is captured during tests and inspect error logs as well, not just success logs. Never print sentinels to the console when assertions fail.

## 18. Test pyramid: unit, integration, and end-to-end

You do not need real Slack for every test. Split tests by scope:

| Test layer | Components | Suitable tools | Goal |
|---|---|---|---|
| Unit | Resolver, token provider, lifecycle policy, delivery guard | JUnit, Mockito, AssertJ | Tenant/token/state selection rules |
| Repository integration | Query scopes, unique keys, transactions, optimistic locks | Testcontainers or suitable test DB | Data isolation and atomic updates |
| HTTP contract | OAuth refresh, Web API responses, webhook failures | WireMock or MockWebServer | Verify requests/responses and errors |
| Worker integration | Queues, outbox, retries, cancellation | Broker container or adapter test | Jobs do not send after uninstall |
| End-to-end sandbox | OAuth install, test message delivery, uninstall/reinstall | Slack development workspace | Verify real Slack behavior |

Keep unit tests fast and plentiful; integration tests fewer while covering transactions, concurrency, and caching; Slack sandbox tests small and controlled. Never use a production workspace to test revokes or uninstalls.

## 19. Example test for token rotation with a mock OAuth server

A mock OAuth server can verify the form body sent to the token endpoint and return mock responses. Verify the refresh request uses the refreshing installation's current refresh token, not a global token.

Pseudo-test example:

    @Test
    void refreshPersistsNewAccessAndRefreshTokens() {
        oauthServer.enqueueJson("""
            {
              "ok": true,
              "access_token": "ACCESS_TOKEN_A_NEW",
              "refresh_token": "REFRESH_TOKEN_A_NEW",
              "expires_in": 43200,
              "token_type": "bot",
              "scope": "chat:write"
            }
            """);

        tokenService.refresh("inst-a");

        assertThat(secretStore.read("secret/inst-a/access"))
            .isEqualTo("ACCESS_TOKEN_A_NEW");
        assertThat(secretStore.read("secret/inst-a/refresh"))
            .isEqualTo("REFRESH_TOKEN_A_NEW");
        assertThat(installationRepository.findById("inst-a").orElseThrow()
            .credentialVersion()).isEqualTo(5);
    }

This is a conceptual example; enqueue helpers and repository models depend on your test framework. Avoid Java text blocks if the project runs on an older Java version; JSON fixture resources can be used instead. Tests should verify request body, HTTP status, response validation, secret persistence, version update, and cache invalidation.

Add a failure test: valid OAuth response yet secret store rejects writes. The outcome must leave rotation incomplete, keep the installation off the new version, and avoid sending with uncertain credentials. Trigger operational alerts per policy for the case where Slack issued new credentials that failed to persist.

## 20. Example test for uninstall blocking workers

An integration test can create a PENDING delivery, transition the installation to UNINSTALLED, and then run the worker:

    @Test
    void pendingDeliveryIsBlockedAfterInstallationUninstall() {
        installationRepository.save(installation("inst-a", "ACTIVE"));
        deliveryRepository.save(pendingDelivery("del-1", "inst-a"));

        lifecycleService.markUninstalled("inst-a");
        worker.process("del-1");

        assertThat(deliveryRepository.findById("del-1").orElseThrow().status())
            .isEqualTo("BLOCKED_APP_UNINSTALLED");
        verifyNoInteractions(slackApiClient);
    }

This test proves the worker checks installation state at execution time. Add a case where the worker already claimed the attempt before uninstall yet before calling the API; once state changes, the final check must block the call. For already in-flight requests, separately test the UNKNOWN outcome and confirm no retries occur once the installation is inactive.

## 21. Comprehensive test matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Tenant isolation | Tenant A sends notification | Only installation A's token and channel are used |
| Tenant isolation | Tenant B shares same recipient key | Never receives A's destination |
| Tenant isolation | Client passes another tenant's installation ID | Request rejected or untrusted field ignored |
| Tenant isolation | A's secret store fails | Never falls back to token B |
| Cache | Cache hit for installation B | Returns B's client and B's credential version |
| Cache | Credential version increments | Stale client is invalidated |
| Rotation | Refresh succeeds | Access/refresh tokens and expiry persisted under same version |
| Rotation | Refresh token invalid | Installation needs reauthorization; no infinite retry |
| Rotation | Two workers refresh concurrently | Only one successful refresh commits |
| Rotation | Persisting new tokens fails | Does not mark rotation complete; triggers alert |
| Uninstall | Valid app uninstall event | Installation inactive and destinations disabled |
| Revoke | Slack returns token revoked | Halts delivery with that credential |
| Queue | Delivery PENDING at uninstall | Moves to BLOCKED/CANCELLED; no Slack call |
| Race | Request in-flight during uninstall | Records result/UNKNOWN; no retry |
| Reinstall | Workspace reinstalls app | New credential generation, no stale secrets |
| Security | OAuth error contains token | Logs/exceptions are redacted |

## 22. Failure modes and states to distinguish

Do not collapse every situation into FAILED. Distinct states tell workers whether to retry:

| State | Meaning | Retry Slack send? |
|---|---|---|
| SENT | Slack confirmed successful send | No |
| RETRY_WAIT | Transient failure, installation still active | Yes, per schedule and rate limit |
| BLOCKED_APP_UNINSTALLED | App was uninstalled | No |
| BLOCKED_TOKEN_REVOKED | Token was revoked | No until reauthorized |
| REAUTH_REQUIRED | Credential/scope needs admin intervention | Do not auto-retry continuously |
| CANCELLED | Delivery cancelled per policy | No |
| UNKNOWN | Uncertain whether Slack received request | Reconcile before retrying |
| FAILED_PERMANENT | Payload/destination unrecoverable | No |

When an installation is inactive, workers must stop retrying even if attempt count is still low. If the installation is reinstalled, never automatically move BLOCKED_APP_UNINSTALLED deliveries back to RETRY_WAIT; replays require separate decisions based on event age, recipient mapping, and tenant consent/policy.

## 23. Testing audits, metrics, and lifecycle alerts

Every token rotation, uninstall, revoke, reinstall, or destination update should write an audit record with actor/source, installation ID, timestamp, before/after state, and result. Audits contain no tokens or webhook URLs.

Metrics to track:

- Installations by state: ACTIVE, UNINSTALLED, REVOKED, REAUTH_REQUIRED.
- Refresh successes/failures by error class.
- Lock contention or refresh concurrency conflicts.
- Deliveries blocked due to uninstall/revoke.
- Attempts stopped at the send guard.
- Age of deliveries blocked or awaiting replay decisions.
- Cache invalidations and cache version mismatches.

Do not use tokens, secret refs, team IDs, channel IDs, or delivery IDs as labels if they introduce high cardinality or leak metadata. Use bounded labels such as operation, result, and error class; installation details belong in access-controlled logs or audit stores.

Test that audits are recorded even when handlers receive duplicate events, when OAuth refresh fails, and when workers block deliveries. Never let audit failures leave an installation mistakenly active; if auditing is mandatory, lifecycle transactions should commit state and audits together.

## 24. Sandbox testing and validation workflow

End-to-end tests with a Slack development workspace should follow a bounded scenario:

1. Install the app into test workspaces A and B.
2. Verify OAuth callbacks store the right installations and scopes per workspace.
3. Send a test message from tenant A and one from tenant B; confirm exact channels.
4. Enable token rotation on the test app if supported by config and run refresh per test procedure.
5. Verify the new token version is used for subsequent requests.
6. Uninstall the app from workspace A.
7. Create or retain a pending delivery for A; confirm the worker does not call Slack.
8. Verify workspace B continues sending normally.
9. Reinstall the app into A and verify the new credential/destination generation.
10. Verify audits and delivery history preserve the full lifecycle.

Never automatically uninstall/reinstall an app on a shared workspace if others depend on that app. Use dedicated test workspaces and announce rehearsal windows clearly. After testing, clean up fixtures, revoke test credentials, and verify no test secrets remain in logs or caches.

## 25. End-to-end synthesis: two tenants, token refresh, and uninstall

A support platform serves two tenants A and B. Each tenant installs its own Slack app. The registry stores inst-a with team T_A, token version 4, and channel C_A; inst-b has team T_B, token version 2, and channel C_B. Both use the recipient key support-on-call.

The test emits a tenant A event. The resolver selects inst-a, the secret provider fetches token A, and the sender posts to Slack channel C_A. The test verifies zero interactions with client B. A tenant B event posts to C_B using token B. Even with identical recipient keys, mappings stay scoped per installation.

Next, access token A nears expiration. The token service claims the lock for inst-a, uses refresh token A to call the OAuth endpoint, and receives a new access token A plus a replacement refresh token. The service saves the new secret version, updates credential version 5, and invalidates the version 4 client cache. The next request for A uses version 5; client B stays on version 2. Multiple concurrent workers requesting refresh for A trigger only one refresh request.

An administrator uninstalls the app from workspace A. The lifecycle handler marks inst-a UNINSTALLED, disables C_A, invalidates caches, and blocks pending deliveries. Workers check the send guard prior to API calls so no new messages are sent to A. Workspace B continues operating. A request already in-flight prior to uninstall may return a result afterward; the system records the attempt and does not retry since the installation is inactive.

When A reinstalls the app, the system verifies OAuth state, stores a new credential generation, and re-verifies destinations. Stale deliveries do not replay automatically; policy evaluates age and business relevance before creating new deliveries. Audits preserve the link between the old installation and the reinstall.

This test suite proves three essential properties: credentials and destinations are isolated per installation; token rotation updates durably and consistently; and uninstall/revoke halts future sends even for deliveries already queued. That forms the foundation for running multi-workspace Slack notifications in Java/Spring without cross-tenant leaks or continuing to use invalidated credentials.

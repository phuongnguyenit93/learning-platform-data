# Multi-Workspace Routing with Isolated Tokens, Data, and Quotas

## 1. Exercise Objectives

In this hands-on exercise, you will build a multi-tenant Slack notification service. Each customer can connect one or more Slack workspaces to the same Slack app. The service must select the right installation, retrieve the right credentials, access only the current tenant's data, and coordinate rate limits across all workers.

This exercise belongs to the `SUPPORT_NOTIFICATION_SLACK` module, using Java/Spring, the Slack Web API, Incoming Webhooks, the Slack SDK, and Block Kit. The focus is on three boundaries that must be enforced independently:

1. **Credential isolation:** tokens and webhooks from workspace A must never be used when sending to workspace B.
2. **Data isolation:** notifications, destinations, delivery attempts, and audit records of tenant A must never be accessible from tenant B's context.
3. **Quota isolation:** workers across replicas must share rate-limit state at the exact scope Slack enforces, without letting one rate-limited workspace block all other workspaces.

The expected outcome is a service capable of handling notifications for at least three test workspaces, running multiple concurrent workers, surviving token rotation and HTTP 429s, and backed by tests proving no credentials or data leak across tenants.

## 2. Scenario and Business Requirements

A customer support platform has three tenants:

| Internal tenant | Slack workspace | Target channel | Requirement |
| --- | --- | --- | --- |
| `tenant-north` | Workspace North | `#support-alerts` | Critical ticket alerts and job result notifications. |
| `tenant-central` | Workspace Central | `#ops-notifications` | Operational alerts and handling status updates. |
| `tenant-south` | Workspace South | `#support-alerts` | Ticket alerts and periodic reports. |

All three workspaces install the same Slack app, yet each installation has its own bot identity and bot token. Channel names may overlap across workspaces; channel IDs differ. The system must never route based solely on channel name.

Business flows:

- An internal API receives a notification along with tenant context and a recipient key.
- The destination resolver finds the installation and channel belonging to that tenant.
- The credential resolver retrieves the bot token or webhook secret for that exact installation.
- The sender selects Web API or Incoming Webhook based on destination configuration.
- A shared rate limiter coordinates quotas across workers.
- The delivery tracker persists statuses, attempts, and outcomes scoped by tenant.
- If Slack returns HTTP 429, all relevant workers must honor `Retry-After` according to the defined limiter scope.
- If a token is revoked or lacks a scope, only the affected installation transitions to a state requiring reauthorization.

Never allow clients to submit a bot token, webhook URL, Slack channel ID, or installation ID directly to pick credentials. Clients only pass a system-published recipient key; the backend resolves tenant and installation from the authenticated caller identity.

## 3. Target Architecture Diagram

~~~mermaid
flowchart TD
    Caller[Internal caller] --> Auth[Tenant authentication]
    Auth --> API[Notification API]
    API --> DB[(Shared database)]
    DB --> W1[Worker A]
    DB --> W2[Worker B]
    W1 --> Resolver[Installation and destination resolver]
    W2 --> Resolver
    Resolver --> Vault[(Encrypted credential store)]
    W1 --> Limiter[(Shared rate limiter)]
    W2 --> Limiter
    W1 --> SlackA[Slack workspace North]
    W2 --> SlackB[Slack workspace Central]
    W1 --> SlackC[Slack workspace South]
    API --> Obs[Metrics logs traces]
    W1 --> Obs
    W2 --> Obs
~~~

The database stores metadata and business state. A secret manager or encrypted credential store holds tokens. Redis can hold shared rate-limit buckets and cooldowns. Local caches are only TTL/versioned copies; they are never the source of truth for tenant mappings, token status, or quotas.

## 4. Preparing the Test Environment

Create or use three test Slack workspaces under your administration. Never use production credentials in this exercise.

In each workspace:

1. Install the same Slack app.
2. Create or choose a test channel.
3. Invite the bot to the channel if Web API methods require membership.
4. Record the team ID, channel ID, and bot user ID from installation data or the appropriate API.
5. Grant minimal bot scopes needed for sending messages.
6. If testing Incoming Webhooks, enable the capability and issue a separate webhook per installation.
7. Store credentials in a test secret manager or simulated secret store; never write tokens into seed files or logs.

Configure the application to use one app ID with multiple installations. Even if the exercise runs with separate test apps, retain the app ID key on installation records so the resolver can never select the wrong app.

## 5. Multi-Tenant Data Design

Create these minimum tables:

- `tenant`: internal customer.
- `slack_installation`: relationship between a tenant and a Slack app/workspace.
- `slack_destination`: recipient key mapped to an installation's channel or webhook.
- `slack_notification`: send request.
- `slack_delivery_attempt`: each dispatch attempt.
- `slack_credential_metadata`: secret reference, version, type, and status; actual secret values reside in the secret manager or ciphertext.
- `slack_audit_event`: changes to permissions, installations, destinations, and significant deliveries.

Simplified PostgreSQL schema example:

~~~sql
CREATE TABLE tenant (
    id              UUID PRIMARY KEY,
    tenant_key      VARCHAR(80) NOT NULL UNIQUE,
    status          VARCHAR(24) NOT NULL
);

CREATE TABLE slack_installation (
    id              UUID PRIMARY KEY,
    tenant_id       UUID NOT NULL REFERENCES tenant(id),
    app_id          VARCHAR(40) NOT NULL,
    team_id         VARCHAR(40),
    enterprise_id   VARCHAR(40),
    bot_user_id     VARCHAR(40),
    status          VARCHAR(24) NOT NULL,
    granted_scopes  TEXT[] NOT NULL DEFAULT '{}',
    UNIQUE (tenant_id, app_id, team_id),
    UNIQUE (tenant_id, id)
);

CREATE TABLE slack_credential_metadata (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    installation_id     UUID NOT NULL,
    credential_type     VARCHAR(32) NOT NULL,
    secret_ref          VARCHAR(240) NOT NULL,
    credential_version  BIGINT NOT NULL,
    status              VARCHAR(24) NOT NULL,
    expires_at          TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, installation_id, credential_type, credential_version),
    FOREIGN KEY (tenant_id, installation_id)
        REFERENCES slack_installation(tenant_id, id)
);

CREATE TABLE slack_destination (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    installation_id     UUID NOT NULL REFERENCES slack_installation(id),
    destination_key     VARCHAR(100) NOT NULL,
    channel_id          VARCHAR(40),
    transport           VARCHAR(24) NOT NULL,
    webhook_secret_ref  VARCHAR(240),
    status              VARCHAR(24) NOT NULL,
    UNIQUE (tenant_id, destination_key),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, id, installation_id),
    FOREIGN KEY (tenant_id, installation_id)
        REFERENCES slack_installation(tenant_id, id)
);

CREATE TABLE slack_notification (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL REFERENCES tenant(id),
    destination_id      UUID NOT NULL,
    idempotency_key     VARCHAR(160) NOT NULL,
    payload_ref         VARCHAR(240) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    available_at        TIMESTAMPTZ NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, id, destination_id),
    FOREIGN KEY (tenant_id, destination_id)
        REFERENCES slack_destination(tenant_id, id)
);

CREATE TABLE slack_delivery_attempt (
    id                  UUID PRIMARY KEY,
    tenant_id           UUID NOT NULL,
    notification_id     UUID NOT NULL,
    attempt_number      INTEGER NOT NULL,
    destination_id      UUID NOT NULL,
    installation_id     UUID NOT NULL,
    transport           VARCHAR(24) NOT NULL,
    outcome             VARCHAR(32) NOT NULL,
    slack_error_code    VARCHAR(80),
    started_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    FOREIGN KEY (tenant_id, notification_id, destination_id)
        REFERENCES slack_notification(tenant_id, id, destination_id),
    FOREIGN KEY (tenant_id, destination_id, installation_id)
        REFERENCES slack_destination(tenant_id, id, installation_id),
    UNIQUE (tenant_id, notification_id, attempt_number)
);
~~~

This schema is a starting point for PostgreSQL. You can add composite foreign keys for installation/destination, indexes by status and `available_at`, retention, encryption, or partitioning. The key point is that every tenant-sensitive relationship carries `tenant_id` and is enforced by appropriate keys rather than relying solely on developers remembering `WHERE` clauses.

## 6. Enforcing Tenant Scoping in Every Query

A common mistake is querying a destination by ID without scoping to the tenant:

~~~sql
SELECT *
FROM slack_destination
WHERE id = :destination_id;
~~~

Replace it with a tenant-scoped query:

~~~sql
SELECT *
FROM slack_destination
WHERE tenant_id = :authenticated_tenant_id
  AND destination_key = :recipient_key
  AND status = 'ACTIVE';
~~~

After fetching the destination, verify the installation also belongs to the same tenant:

~~~sql
SELECT i.*
FROM slack_installation i
JOIN slack_destination d
  ON d.installation_id = i.id
 AND d.tenant_id = i.tenant_id
WHERE d.tenant_id = :authenticated_tenant_id
  AND d.id = :destination_id
  AND i.status = 'ACTIVE';
~~~

In the application, `tenant_id` must originate from the verified authentication context, never from an arbitrary value passed in JSON by the caller. You can use PostgreSQL Row-Level Security as an additional defense-in-depth layer while still checking tenant scope in repositories/services and ensuring connection pools set and reset session context safely.

## 7. Designing the Installation Resolver

The resolver takes a tenant context and recipient key and returns a validated destination:

~~~java
public record ResolvedSlackDestination(
    UUID tenantId,
    UUID installationId,
    String appId,
    String teamId,
    String channelId,
    TransportType transport,
    String credentialRef,
    long credentialVersion
) {}

public interface SlackDestinationResolver {
    ResolvedSlackDestination resolve(
        UUID authenticatedTenantId,
        String recipientKey
    );
}
~~~

The resolver must:

1. Verify the tenant is `ACTIVE`.
2. Look up the destination by tenant ID and recipient key.
3. Verify the destination is `ACTIVE`.
4. Load the referenced installation.
5. Verify the installation belongs to the same tenant and right app.
6. Verify the installation is not `REVOKED`/`DISABLED`/`REAUTH_REQUIRED`.
7. Verify the transport has a valid credential reference.
8. Return the resolved object without plaintext token values.

Never allow the resolver to accept an installation ID from the caller to select credentials. If a tenant has multiple Slack workspaces, the recipient key must unambiguously identify a destination within one installation; avoid ambiguous rules like "send to the nearest channel named `#support-alerts`".

## 8. Storing Credentials Per Installation

Each installation has its own bot token. Never use a single global `SLACK_BOT_TOKEN` variable across three workspaces.

Metadata should contain:

| Field | Example | Is secret? |
| --- | --- | --- |
| `installation_id` | Internal UUID | No |
| `app_id` | `A...` | No |
| `team_id` | `T...` | No |
| `bot_user_id` | `U...` | No |
| `token_type` | `BOT` | No |
| `credential_ref` | secret path/version | No, but restrict access |
| `token_version` | `4` | No |
| `granted_scopes` | `chat:write` | No |
| `status` | `ACTIVE` | No |
| token value | `xoxb-...` | Yes |

Token values are stored in a secret manager or encrypted via KMS envelope encryption. The database stores references and versions. Never write tokens into exceptions, logs, traces, metric labels, or seed files. Secret read permissions should be granted only to the notification-sending workload, not to every service running in the same namespace.

If using Incoming Webhooks, each webhook URL is also a dedicated secret bound to its installation/destination. Never assume workspace A's webhook works in workspace B.

## 9. Credential Resolver and Versioned Caching

Design the resolver to return credentials only after validating the installation:

~~~java
public record SlackCredential(
    String token,
    CredentialType type,
    long version
) {}

public interface SlackCredentialResolver {
    SlackCredential resolveFor(
        UUID tenantId,
        UUID installationId,
        long expectedVersion
    );
}
~~~

Rules:

- Verify tenant/installation mapping before reading the secret.
- Verify status is `ACTIVE` and credential type matches the transport.
- Compare the token version against current metadata.
- Local caches only hold credentials for a short duration alongside their version.
- On rotation/revocation, emit an invalidation event; offline instances must detect stale versions via TTL/version checks.
- Never return credentials over business APIs or serialize them into DTOs.
- Never log objects holding tokens; `toString` must be redacted or object logging avoided.

If the secret manager is temporarily unreachable, never fall back to another installation's token. You may use an unexpired cached entry per policy if status/version have been verified; otherwise, defer the job and raise an operational alert.

## 10. Never Trust Caller-Supplied Team IDs or Channel IDs

Callers only pass a recipient key such as `support-critical`. The backend extracts the tenant from the security context and resolves the internal channel ID. This prevents tenant A from swapping a channel ID in the request to attempt posting into workspace B.

If an API needs dynamic channel selection, allow selection only from destinations explicitly authorized for that tenant. Verify which installation owns the destination and that the installation belongs to the current tenant. Never accept arbitrary webhook URLs or Slack API URLs; this also prevents SSRF and credential leaks via redirects.

For inbound callbacks from Slack, verify the signature first, then resolve the app/team/enterprise context to an installation. Never select an installation solely by an ID supplied in an unverified payload.

## 11. Isolating Notification and Delivery Data by Tenant

Every notification, attempt, and audit record must carry a tenant ID. Administrative queries or dashboards must also filter by tenant according to the viewer's permissions.

Implementation requirements:

- Notification list APIs return only records belonging to the current tenant.
- Get-by-ID APIs check both tenant and ID; never return data if the ID belongs to another tenant.
- Workers claiming jobs may process multiple tenants, yet every job must carry its tenant ID and be re-verified before resolving destinations.
- Delivery attempts must reference notifications of the same tenant via composite foreign keys or equivalent constraints.
- Audit events must store tenant/installation references for investigation.
- Exports/reports must never mix payloads or channel details across tenants.
- Dead-letter queues must preserve tenant context without storing tokens or webhook URLs.

You can use a repository base class or tenant-aware query helper to reduce the chance of omitting tenant predicates. Still, write negative tests to prove isolation.

## 12. Choosing Rate-Limit Scopes

Do not use a local counter per JVM. If four worker replicas each send one request per second, the overall system sends four requests per second. A shared limiter must coordinate across all replicas.

Model quotas according to current Slack documentation and observed responses:

- App/workspace or installation + Web API method.
- Workspace + method when Slack enforces workspace-scoped quotas.
- Channel + message posting when pacing sends to individual channels.
- Separate transport buckets if Incoming Webhooks and Web API have distinct operational policies.
- Shared cooldown updated upon receiving HTTP 429.

Do not assume every method shares the same quota, nor that all rate limits are strictly per channel. Keep policies versioned in configuration so they can adjust per method/tier. Honor Slack's returned `Retry-After` header; never hardcode a single number for all APIs.

## 13. Designing Rate-Limit Keys

Construct keys reflecting the actual quota scopes, for example:

~~~text
slack:rl:{app_id}:{team_id}:{method}
slack:rl:{app_id}:{team_id}:chat.postMessage:{channel_id}
slack:cooldown:{app_id}:{team_id}:{method}
~~~

These keys use placeholder notation; when building real keys, substitute the braced values using a single shared hash tag containing the actual app and team IDs, for example:

~~~text
slack:rl:{A123:T456}:chat.postMessage
slack:rl:{A123:T456}:channel:C789
slack:cooldown:{A123:T456}:chat.postMessage
~~~

With Redis Cluster, keys updated atomically together must share the same hash tag so they map to the same hash slot. If a request must consume tokens from both a workspace bucket and a channel bucket, the script must check both before deducting tokens; never deduct one bucket and fail on the other without compensating.

Namespace keys by app ID and team ID to avoid sharing quotas between unrelated Slack apps or workspaces. Never put token values into keys. Channel IDs can appear in limiter keys since they stay internal to Redis, but never put high-cardinality channel IDs into metric labels.

## 14. Atomic Limiter Updates and Server Time

Token buckets require atomic operations:

1. Read the token count and last-updated timestamp.
2. Calculate refilled tokens based on elapsed time.
3. Check cooldown state.
4. Check all applicable buckets.
5. If sufficient, deduct tokens and return allowed.
6. If insufficient, return `retryAt`/`secondsToWait` without sleeping the worker thread.

With Redis, a Lua script can perform this in a single atomic operation. Use `Redis TIME` for elapsed calculations instead of relying on each JVM's local clock. Configure capacity, refill rate, request cost, and TTL via managed policies.

If Redis is unreachable, apply your chosen failure policy. For non-urgent notifications, you can usually defer jobs in the database until the limiter recovers. Never let each replica fall back to a full local quota, because total traffic would multiply by the replica count.

## 15. Handling HTTP 429 and Retry-After

When a worker receives HTTP 429:

1. Read `Retry-After` and identify the corresponding method/workspace/channel scope.
2. Update the shared cooldown in the limiter.
3. Set the notification's `available_at` to the earliest permitted retry timestamp.
4. Persist attempt outcome `RATE_LIMITED`/`DEFERRED`.
5. Release the job lease via a conditional update checking owner/version.
6. Other workers check the shared cooldown before sending.
7. Add bounded jitter when scheduling to avoid thundering herds on replay.

If the header is missing or invalid, apply bounded backoff per method policy and log a normalized error category. Never retry continuously, never call `Thread.sleep` inside workers, and never throttle only the instance that happened to receive the 429.

## 16. Preventing One Workspace from Starving Others

Do not use a single global FIFO queue if one tenant can generate a large backlog or hit a long rate-limit cooldown. Partition scheduling by tenant/workspace or destination so independent jobs continue making progress.

A fair scheduling policy can:

- Cap maximum in-flight jobs per tenant.
- Cap concurrent workers per installation.
- Maintain separate queues or virtual queues per workspace.
- Prioritize critical notifications within policy bounds.
- Prevent any single tenant from monopolizing the entire worker pool.
- When workspace A hits 429, defer workspace A's jobs while letting workspace B continue sending if bucket B has quota.

Fair scheduling must never violate Slack quotas. A worker dispatches only when all mandatory buckets grant permits. Conversely, workspace A's cooldown should not throttle workspace B unless Slack indicates a broader shared quota scope.

## 17. Exercise Part A — Building the Installation Registry

**Task**

Create three tenants and three test Slack installations. Each installation has its own app ID, team ID, bot user ID, token reference, token version, and status. Create at least two destinations per tenant, with one using the Web API and one optionally using Incoming Webhooks.

**Implementation requirements**

1. Create SQL migrations for tenant, installation, destination, and credential metadata tables.
2. Add unique constraints so the same destination key cannot bind to two destinations within one tenant.
3. Add composite foreign keys or service validation so destinations and installations always share the same tenant.
4. Implement a repository method resolving destinations by authenticated tenant ID + recipient key.
5. Create seed data containing only fake credential references.
6. Write a test where tenant A requests a recipient key that exists only in tenant B.

**Expected outcome**

- The resolver returns the exact installation and channel ID.
- No plaintext tokens appear in database seed files.
- Tenant B's destination cannot be resolved by guessing recipient keys or UUIDs.

## 18. Exercise Part B — Sending Notifications with the Right Credentials

**Task**

Build `NotificationService` accepting tenant context, recipient key, notification type, and payload reference. The service resolves destination, installation, and credentials, then selects the transport.

**Implementation requirements**

1. Implement `SlackDestinationResolver` and `SlackCredentialResolver`.
2. Use separate fake tokens for the three installations in tests.
3. `WebApiTransport` calls a mock Slack endpoint and records the selected `Authorization` token in a safe test assertion.
4. `IncomingWebhookTransport` accepts URLs only from the secret resolver, never from callers.
5. Persist delivery attempts with tenant, installation, transport, and outcome.
6. When an installation is `REVOKED` or `REAUTH_REQUIRED`, do not dispatch.
7. When credential version changes, stale caches must be invalidated or expire per policy.

Never print real or fake full tokens to test logs. Assert using a test double checking internal credential identity rather than logging headers to output.

**Expected outcome**

- `tenant-north` notifications use only North installation credentials.
- `tenant-central` notifications use only Central credentials.
- `tenant-south` notifications use only South credentials.
- There is no fallback path to another tenant's token when resolution fails.

## 19. Exercise Part C — Distributed Rate Limiter

**Task**

Build `DistributedSlackRateLimiter` backed by a Redis token bucket. Configure separate workspace/method buckets and channel buckets for message posting.

**Implementation requirements**

1. Define capacity and refill rate policies via test configuration.
2. Write an atomic Redis Lua script to refill, check cooldown, and consume buckets.
3. Use `Redis TIME` for elapsed calculations.
4. Update the shared cooldown when the Slack mock returns HTTP 429 with `Retry-After`.
5. Two worker replicas must share the same keyspace.
6. Deferred jobs must persist `available_at` and release their lease.
7. Simulate a Redis outage and verify the failure policy.
8. Verify workspace A in cooldown does not block workspace B when quota scopes are independent.

**Expected outcome**

With a test policy of capacity 2 and refill 1 token/second for a bucket, the first two requests succeed and the third is deferred with an appropriate wait time. Two workers cannot concurrently consume the single remaining token. When A receives a 429 with a 10-second cooldown, requests under key A are deferred for that window while key B continues being permitted under its own policy.

These numbers are for tests only; they do not describe production Slack quotas. Production policies must rely on Slack documentation and actual `Retry-After` headers.

## 20. Exercise Part D — Running Multiple Workers and Verifying Leases

**Task**

Run at least two worker instances polling the job table concurrently. Use DB-backed leases to guarantee a job has at most one valid owner at any time.

**Implementation requirements**

- Claim jobs transactionally using mechanisms such as `SELECT FOR UPDATE SKIP LOCKED` on PostgreSQL.
- Leases carry owner, expiry, and fencing version.
- Heartbeats renew only when owner/version still match.
- Every result/defer/fail update is conditioned on owner/version.
- A worker that lost its lease must stop updating state.
- Worker crashes before dispatch permit reclaiming after expiry.
- Timeouts after dispatch that may have reached Slack must transition to `UNKNOWN` or reconciliation rather than retrying blindly.

**Expected outcome**

Two workers never process the same lease version concurrently. An old worker returning after losing its lease cannot overwrite the newer worker's outcome. Tests prove reclaiming does not automatically produce an extra Slack message when the previous send ended in `UNKNOWN`.

## 21. Exercise Part E — Token Rotation and Cache Invalidation

**Task**

Simulate rotating Workspace Central's token from version 3 to version 4 while three workers are running.

**Implementation requirements**

1. Save the new version in the secret store before activating it.
2. Use a distributed refresh lease/lock so only one worker performs the refresh.
3. Atomically update the credential reference, expiry, and version.
4. Publish an invalidation event.
5. Each worker evicts version 3 from cache and loads version 4.
6. If the installation transitions to `REVOKED`, workers do not use stale cached tokens.
7. If the secret store temporarily errors, workers defer rather than borrowing a token from another workspace.

**Expected outcome**

No two concurrent refreshes happen for the same installation. Once version 4 is active, workers use the new version; North and South workspaces keep their tokens unchanged. Revoking Central stops Central dispatches without affecting other installations.

## 22. Tenant and Credential Isolation Test Matrix

| Test case | Action | Expected outcome |
| --- | --- | --- |
| Tenant A picks destination A | Send valid recipient key | Uses installation/token A. |
| Tenant A guesses destination B | Send B's recipient key | 404/403 per policy; never reads secret B. |
| Tenant A sends installation ID B | Try passing out-of-contract ID | Ignored or rejected; resolver uses auth context. |
| Destination A points to installation B | Create invalid fixture | Rejected by constraint/service validation. |
| Token A revoked | Send notification A | A moves to `REAUTH_REQUIRED`/`REVOKED`; B and C keep working. |
| Token B rotated | Send concurrently across multiple workers | All workers switch to the new version. |
| Webhook A changed | Send notification B | Neither reads nor uses webhook A. |
| Identical channel names | Send to each tenant | Channel ID belonging to the exact workspace is used. |
| Caller passes external webhook URL | Send arbitrary URL | API rejects URL as a destination. |
| Worker caches stale token | Revoke/rotate while worker is running | Cache invalidated/version-checked; revoked token is never reused. |

Add tests for inactive tenants, disabled installations, incomplete enterprise contexts, nonexistent channels, and disabled destinations.

## 23. Rate Limit and Concurrency Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Two workers consume the last token concurrently | Only one worker is permitted. |
| Workspace A exhausts quota | Job A is deferred; workspace B continues if bucket B has quota. |
| Channel A hits 429 | Cooldown applied to the configured key scope. |
| HTTP 429 with `Retry-After` | `available_at` and shared cooldown honor the header. |
| HTTP 429 missing `Retry-After` | Bounded backoff policy, no continuous retry. |
| Redis unavailable | Consistent failure policy; never falls back to unbounded local quotas. |
| Redis recovers | Backlog drains at bucket rate without bursting. |
| One tenant has a large backlog | Other tenants retain worker capacity per fairness policy. |
| Worker dies after consuming a token | Do not auto-refund tokens unless proven undispatched; apply safe policy. |
| Sudden replica scale-out | Total quota remains governed by the shared limiter. |

Distinguish concurrency limits from rate limits: semaphores limit simultaneous in-flight requests, whereas token buckets limit request rate over time. You may need both.

## 24. End-to-End Drill Scenario

Execute in this order in a test environment:

1. Install the Slack app in three workspaces and persist installation metadata.
2. Create separate destination keys per tenant.
3. Send one test notification for each tenant.
4. Verify bot identity, channel ID, and message format in each workspace.
5. Start two worker instances.
6. Enqueue at least 20 notifications per tenant with distinct idempotency keys.
7. Set test bucket limits low to trigger deferrals.
8. Configure the mock Slack server to return HTTP 429 for Workspace North with `Retry-After`.
9. Verify North defers under the shared cooldown while Central/South keep sending under their own quotas.
10. Rotate Central's token and verify cache invalidation across both workers.
11. Revoke South's token and verify only South stops.
12. Attempt to access another tenant's destination or notification via API.
13. Abruptly stop one worker while holding a lease; verify reclaim and `UNKNOWN` handling.
14. Inspect audit records, metrics, traces, and log redaction.

Record each step's results, queue times, attempt counts, deferral counts, accepted counts, `UNKNOWN` counts, and rejected isolation attempts.

## 25. Deliverables

Create a deliverables directory in your exercise project containing:

- SQL migrations and entity-relationship diagram.
- Seed data for three tenants/installations without real secrets.
- Installation/destination resolver and credential resolver.
- Token store abstraction with versioned caching and invalidation.
- Distributed rate limiter and Redis Lua script.
- Job lease repository and worker coordination.
- Unit tests for resolvers, tenant isolation, and credential selection.
- Integration tests for DB constraints, Redis atomicity, and concurrency.
- End-to-end drill report with metrics and redacted screenshots/logs.
- Short runbooks for `invalid_auth`, `missing_scope`, HTTP 429, Redis outages, token rotation, and tenant mapping errors.

Never include tokens, webhook URLs, Signing Secrets, or sensitive notification contents in deliverables. If attaching Slack workspace screenshots, redact usernames or unnecessary customer data.

## 26. Acceptance Criteria

The exercise passes when:

- Three tenants send notifications to the exact matching workspace and channel.
- Credentials are resolved per installation; no shared global token exists.
- Callers cannot pick another tenant's installation, channel, or webhook URL.
- All notification/destination/attempt queries are tenant-scoped.
- Database constraints prevent linking destinations and installations across different tenants.
- The token store enforces secret references/encryption, versioning, and status checks.
- Token rotation refreshes once per installation and invalidates caches.
- The shared rate limiter works properly across at least two workers.
- HTTP 429 updates a cooldown observed by all replicas.
- A workspace in cooldown does not block other workspaces with independent quotas.
- Leases and fencing prevent stale workers from overwriting states.
- Timeouts after dispatch are classified as `UNKNOWN` when the outcome is unclear.
- Concurrency tests and negative tenant-isolation tests are present.
- Logs, traces, and metrics contain no tokens or webhook URLs.
- Reproducible runbooks and drill reports are included.

A submission that succeeds only on the happy path without negative tests, shared limiting, or token isolation does not meet requirements.

## 27. Self-Assessment Questions

1. Why can a single global bot token not be used across multiple workspaces?
2. Why is a recipient key safer than accepting a raw channel ID or webhook URL from callers?
3. Which tables require `tenant_id` and composite foreign keys?
4. Why is a local token bucket insufficient when running multiple worker replicas?
5. When must rate-limit keys distinguish app, workspace, method, and channel?
6. When one workspace receives HTTP 429, why should you not halt all other workspaces by default?
7. Why do token caches need versions and invalidation events?
8. What happens if two workers concurrently refresh the same refresh token?
9. What do leases and fencing tokens protect, and what can they not protect when calling the Slack API?
10. Why must a timeout after dispatch potentially transition to `UNKNOWN` instead of retrying immediately?

## 28. Extension Suggestions

After finishing the core requirements, you can extend:

- Combine PostgreSQL Row-Level Security with tenant-aware repositories.
- Separate worker deployments and scale by queue age while respecting Slack quotas.
- Add fair scheduling by tenant and priority.
- Add destination health states to automatically disable broken mappings.
- Use OpenTelemetry trace links between API enqueue and worker dispatch.
- Add auditing for OAuth reinstalls, scope changes, token rotations, and revocations.
- Test Redis failover and database failover.
- Build dashboards segmented by tenant with controlled cardinality.

Extensions must never weaken the accepted isolation guarantees.

## 29. Practice Conclusion

A multi-workspace system must cleanly separate internal tenants, Slack apps, installations, bot identities, destinations, and credentials. Every notification must be resolved from an authenticated tenant context; all related data and relationships must be tenant-scoped. Tokens and webhook URLs must belong to the exact installation, be stored securely, and be managed with versions. Never use a single global token variable or allow callers to pick credentials directly.

Rate limits must be coordinated across replicas via a shared atomic limiter, bucketed by actual quota scopes, with shared cooldowns on Slack 429 responses. Leases and fencing coordinate workers without creating exactly-once guarantees for external HTTP side effects; timeouts after dispatch may require `UNKNOWN` and reconciliation. Upon completing this exercise, you must demonstrate both successful delivery paths and rejection, deferral, token rotation/revocation, and worker failure scenarios. This is the foundation for scaling a Slack notification service while preserving each workspace's data, credential, and quota boundaries.

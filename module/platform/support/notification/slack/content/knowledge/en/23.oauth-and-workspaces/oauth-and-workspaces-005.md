# Separating configuration, quotas, and data across tenants

A Slack app can be installed in multiple workspaces. Each workspace has its own bot token, scopes, channels, routing configuration, and API rate limits. If a Java/Spring application uses a single global token, a global channel configuration, or a queue without tenant context, notifications can go to the wrong workspace, customer data can be accessed across tenants, and one noisy tenant sending too many requests can slow down all other tenants.

For SUPPORT_NOTIFICATION_SLACK, treat the Slack installation as the credential boundary and the workspace as the delivery context. Map them to internal tenants under an explicit policy; store configuration, business data, delivery status, and quotas per tenant; and resolve the exact installation token right at send time. Shared components such as the signing secret or app-level token must be kept distinct from per-installation credentials.

## 1. Defining tenant boundaries

Before designing tables or caches, define what a tenant means in your product. In a SaaS product, a tenant is typically a customer or organization using the application. A Slack workspace is an external resource where the tenant installs the app. The two concepts may overlap one-to-one, but that is not required.

Examples:

- One customer installs the app into a single Slack workspace: one internal tenant maps to one workspace.
- One customer has multiple workspaces by department or environment: one internal tenant can have multiple Slack installations.
- Each workspace belongs to an independent customer: each workspace can be mapped to a separate tenant.
- An app is installed at the Enterprise Grid level: an installation can span multiple workspaces; map enterprise and workspaces according to product policy.

Do not use workspace names as tenant keys. Names can change and are not unique identifiers. Slack provides identifiers such as `team_id` and `enterprise_id`; the application should also maintain a stable internal `tenant_id`.

| Identifier | Owner | Role |
|---|---|---|
| tenant_id | Your application | Customer data and configuration boundary |
| team_id | Slack | Workspace identifier |
| enterprise_id | Slack | Enterprise Grid organization identifier, if present |
| installation_id | Your application | Stored installation/credential record identifier |
| user_id | Slack | Installer or acting user, depending on payload |

team_id may not appear in some enterprise-level installation contexts. Never assume every installation always has both team_id and enterprise_id. Store the installation type and mapped covered workspaces instead of forcing every case into a single workspace key.

## 2. Distinguishing app-level credentials from installation-level credentials

Not every Slack secret belongs to a single tenant. Classify them before storing:

| Credential | Scope | Management approach |
|---|---|---|
| Signing secret | Slack app | Store in secret manager; used to verify incoming HTTP requests to the app |
| App-level token (xapp-...) | Slack app / Socket Mode connection | Store securely; used to open Socket Mode connections with appropriate scopes |
| Bot token (xoxb-...) | Installation/workspace or enterprise install | Store separately per installation, encrypted at rest |
| User token (xoxp-...) if required by app | User authorization within an installation | Store separately per installation and user, with restricted scopes |
| Refresh token | Rotating token grant | Encrypt; replace atomically after each successful refresh |
| Incoming Webhook URL | Installation and target channel | Store as a dedicated credential, encrypted and never logged |
| response_url | A specific interaction | Short-lived credential; store temporarily only if async processing is needed |

The signing secret is not selected by team_id like a bot token. Nor is a Socket Mode app-level token a bot token for calling chat.postMessage. Do not store different token types in a single generic field without an explicit credential type, owner, and lifecycle.

Request only scopes needed for actual features. Store the granted scope list returned by Slack alongside the installation so you can explain missing_scope errors and detect permission changes after an administrator reinstalls the app.

## 3. Data model for installations and tenant mappings

A minimal model separates tenants, Slack installations, and workspace mappings:

~~~sql
CREATE TABLE tenant (
    tenant_id       UUID PRIMARY KEY,
    display_name    VARCHAR(200) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    created_at      TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_installation (
    installation_id        UUID PRIMARY KEY,
    tenant_id              UUID NOT NULL REFERENCES tenant(tenant_id),
    enterprise_id          VARCHAR(40),
    team_id                VARCHAR(40),
    is_enterprise_install  BOOLEAN NOT NULL DEFAULT FALSE,
    bot_token_ciphertext   TEXT,
    bot_refresh_ciphertext TEXT,
    bot_expires_at         TIMESTAMP WITH TIME ZONE,
    bot_scopes             TEXT NOT NULL,
    status                 VARCHAR(30) NOT NULL,
    installed_at           TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at             TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE slack_installation_workspace (
    installation_id UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    team_id          VARCHAR(40) NOT NULL,
    PRIMARY KEY (installation_id, team_id)
);
~~~

This is a PostgreSQL example; data types, unique indexes, and relationships must be adapted to how your application handles workspace installs or enterprise installs. If the product enforces that each workspace belongs to only one tenant, add an appropriate unique constraint on the team_id mapping. If an enterprise installation covers multiple workspaces, store explicit mappings for each permitted workspace. Never infer allowed workspaces solely from enterprise_id.

You do not have to store tokens in plaintext in these tables. Columns with the ciphertext suffix indicate encrypted data; encryption keys should reside in KMS/secret manager and be independently rotatable. You may store secret references instead of ciphertext if the system manages credentials centrally.

### What should be isolated per tenant

- Target channel configuration, thread policy, and enabled alert types.
- Routing rules by service, environment, severity, or team.
- Installation and token used for sending.
- Queues, outbox records, attempt counts, and delivery statuses.
- Idempotency keys scoped within a tenant.
- Business data, notification history, and message references.
- Internal quotas, job concurrency limits, and retry configuration.
- Caches of configuration and workspace metadata.

App-wide values such as the signing secret, message schemas, and default templates can be shared. When a tenant overrides a template or routing rule, store overrides per tenant and define a clear precedence order.

## 4. OAuth flow and binding installations to the right tenant

The OAuth installation flow must ensure the callback binds to a tenant the administrator is authorized to configure. Never read tenant_id from a query string and trust it directly.

A typical flow includes:

1. An authenticated administrator logs into the internal application and selects an authorized tenant.
2. The backend generates a random state bound to the login session and tenant context with a short expiration.
3. Redirect the administrator to Slack OAuth authorization with the registered redirect URI and required scopes.
4. Slack redirects back to the callback with an authorization code and state.
5. The backend verifies the state, user session, and tenant admin permissions.
6. The backend exchanges the code for installation/tokens via the Slack OAuth API.
7. Validate team_id, enterprise_id, installation type, and scopes in the response.
8. Save or update the installation inside a short transaction, encrypting credentials and writing workspace mappings.
9. Initialize default configuration for the tenant or prompt the administrator to pick target channels.

Never keep a database transaction open while calling the OAuth API. Perform the exchange and response validation first, then persist data inside a transaction. If the callback is delivered repeatedly, handle it idempotently so two installation records are never created for the same installation.

### Example service completing installation

The following code uses internal interfaces to illustrate responsibility boundaries; exact Slack SDK/OAuth client classes depend on the SDK version and Bolt configuration:

~~~java
public class SlackInstallService {
    private final OAuthCodeExchanger oauth;
    private final OAuthStateStore states;
    private final TenantAuthorization tenantAuthorization;
    private final InstallationRepository installations;
    private final CredentialEncryptor encryptor;

    public InstallationId completeInstall(
        String code,
        String state,
        AuthenticatedAdmin admin
    ) {
        OAuthState savedState = states.consumeValid(state);
        tenantAuthorization.requireCanInstall(
            admin.userId(),
            savedState.tenantId()
        );

        SlackOAuthResult result = oauth.exchange(code);
        validateSlackIdentity(result);

        EncryptedCredential botToken =
            encryptor.encrypt(result.botAccessToken());
        EncryptedCredential refreshToken =
            result.botRefreshToken() == null
                ? null
                : encryptor.encrypt(result.botRefreshToken());

        return installations.saveOrUpdate(
            savedState.tenantId(),
            result.enterpriseId(),
            result.teamId(),
            result.isEnterpriseInstall(),
            botToken,
            refreshToken,
            result.botScopes(),
            result.botExpiresAt()
        );
    }

    private void validateSlackIdentity(SlackOAuthResult result) {
        if (result.botAccessToken() == null || result.botAccessToken().isBlank()) {
            throw new IllegalStateException("Slack did not return a bot token");
        }
        if (!result.isEnterpriseInstall()
            && (result.teamId() == null || result.teamId().isBlank())) {
            throw new IllegalStateException("Workspace installation has no team ID");
        }
    }
}
~~~

consumeValid must verify that state is unused, unexpired, and bound to the right login session. validateSlackIdentity is an illustrative minimal check; you must also verify whether the tenant is allowed to link to the returned workspace/enterprise. Never log authorization codes or tokens.

## 5. Resolving the Slack client per installation

A common mistake is creating `MethodsClient` once using the first workspace's bot token and injecting that singleton into every service. When tenant B sends a notification, the request still uses tenant A's token.

Resolve the installation from the tenant context and target workspace before calling Slack:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;

public class SlackMethodsClientResolver {
    private final InstallationRepository installations;
    private final CredentialDecryptor decryptor;

    public SlackMethodsClientResolver(
        InstallationRepository installations,
        CredentialDecryptor decryptor
    ) {
        this.installations = installations;
        this.decryptor = decryptor;
    }

    public MethodsClient forWorkspace(TenantId tenantId, String teamId) {
        SlackInstallation installation = installations
            .findActiveForWorkspace(tenantId, teamId)
            .orElseThrow(() -> new IllegalStateException(
                "No active Slack installation for this tenant/workspace"
            ));

        String botToken = decryptor.decrypt(installation.botTokenCiphertext());
        return Slack.getInstance().methods(botToken);
    }
}
~~~

Slack.getInstance() can be shared as an SDK factory, but MethodsClient must be constructed with the resolved installation's token. You can cache clients if the cache key includes the installation/token version and the cache is invalidated on token refresh, revocation, or uninstallation. Never cache a global client bound to a single tenant.

When sending messages:

~~~java
public void sendIncident(
    TenantId tenantId,
    String teamId,
    String channelId,
    List<LayoutBlock> blocks
) throws Exception {
    MethodsClient methods = clientResolver.forWorkspace(tenantId, teamId);
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text("New alert requires attention.")
        .blocks(blocks)
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }
}
~~~

Before sending, verify the channel belongs to a workspace mapped to that tenant and installation. Never accept a `channel_id` from an external request and skip tenant validation. Slack may reject unauthorized requests, but the application must still prevent misrouting in the domain layer.

## 6. Separating configuration per tenant

Do not store target channels, severity thresholds, or routing rules in static/global variables when each tenant has its own configuration. You can define application defaults and apply tenant overrides:

~~~yaml
notifications:
  slack:
    defaults:
      enabled: true
      max-attempts: 5
      request-timeout: 8s
    tenants:
      # Illustrative example; real data should be managed in a database/config service.
      tenant-a:
        enabled: true
        destinations:
          production: C012ALERTS
      tenant-b:
        enabled: true
        destinations:
          production: C045OPS
~~~

Never store bot tokens or webhook URLs in tenant configuration YAML committed to a repository. Static configuration suits non-sensitive defaults; credentials and admin-managed overrides belong in secure stores/databases.

A tenant configuration may include:

| Group | Examples |
|---|---|
| Integration status | Enabled, paused, uninstall pending |
| Destinations | Channel IDs by environment or incident type |
| Routing | Severity P1/P2, service owner, on-call hours |
| Message policy | Template version, whether to use threads |
| Retry policy | Max attempts, backoff cap, valid-until |
| Internal quotas | Notifications per minute, queue capacity |
| Retention | Retention window for delivery history and redacted payloads |

Store `config_version` or `updated_at` so caches detect changes. When an administrator changes a channel, workers need an explicit policy: use the destination snapshot from event creation time or the current configuration at send time. For alerts tied to a specific incident and initially selected channel, snapshots usually keep auditing consistent; for dynamic routing policies, re-check before sending.

## 7. Data isolation in the database

Every table holding per-tenant data should have a `tenant_id` column or a mandatory relationship to a tenant-scoped record. Example:

~~~sql
CREATE TABLE slack_notification_outbox (
    tenant_id          UUID NOT NULL REFERENCES tenant(tenant_id),
    notification_id    UUID NOT NULL,
    installation_id    UUID NOT NULL
        REFERENCES slack_installation(installation_id),
    team_id            VARCHAR(40) NOT NULL,
    destination_id     VARCHAR(40) NOT NULL,
    idempotency_key    VARCHAR(250) NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(30) NOT NULL,
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMP WITH TIME ZONE,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, notification_id),
    UNIQUE (tenant_id, idempotency_key)
);
~~~

Primary keys and unique keys include `tenant_id` so one tenant cannot accidentally collide with another tenant's idempotency keys. Foreign key constraints should ensure the installation belongs to the same tenant; a composite foreign key on `tenant_id` and `installation_id` can be used if the schema defines a matching unique constraint.

Every query must filter by tenant:

~~~sql
SELECT notification_id, status, created_at
FROM slack_notification_outbox
WHERE tenant_id = :trusted_tenant_id
  AND status IN ('PENDING', 'RETRY_WAIT');
~~~

trusted_tenant_id must originate from authentication/session or a verified installation mapping, never directly from caller-supplied query/body fields. Avoid repository methods like `findById(id)` on sensitive data if they bypass tenant scope; prefer `findByTenantIdAndId(tenantId, id)`.

### Other isolation layers

- **Cache:** include tenant/installation in cache keys, e.g., `tenant:{id}:slack-config:{version}`.
- **Object storage:** isolate prefixes/buckets or access policies per tenant; never use public URLs for sensitive logs.
- **Search indexes:** attach mandatory tenant filters to every query.
- **Background jobs:** carry `tenant_id` and `installation_id` in job metadata.
- **Audit logs:** record actor, tenant, installation, destination, and action; never log tokens.
- **Metrics/traces:** attach tenant context with controlled cardinality and access controls.

Row-level security can provide defense in depth on supported databases, but does not replace tenant scoping in application code. When using connection pooling, reset session variables/tenant context between requests to prevent context leakage from previous connections.

## 8. Propagating tenant context across requests and workers

In HTTP requests, tenant context is usually determined after user authentication or Slack installation verification. When handing off work to an executor/queue, never assume `ThreadLocal` propagates safely across threads.

Pass tenant context as explicit data:

~~~java
public record SlackDeliveryCommand(
    TenantId tenantId,
    InstallationId installationId,
    String teamId,
    String destinationId,
    UUID notificationId
) {}
~~~

Workers use the command to re-resolve the active installation, verify tenant/workspace mappings, and send. Never put raw bot tokens into message queues. If an installation is uninstalled after a job is enqueued, the worker must detect the inactive status and stop delivery.

If the application still uses a `ThreadLocal`-based `TenantContextHolder`, always set context inside `try/finally`, clear it afterward, and never treat it as the sole source of truth. For async execution, pass the tenant ID via the command and reconstruct the context on the worker.

## 9. Isolating rate limits and quotas

Slack rate limits and internal product quotas are two separate layers:

- **Slack rate limits:** limits enforced by Slack per API method/installation/workspace under Slack policies. Exact thresholds vary by method and current policy.
- **Internal quotas:** limits set by the application for resource fairness, preventing one tenant from monopolizing workers or flooding notifications.

Never hardcode a single rate limit number for all methods. When receiving HTTP 429, respect the `Retry-After` header. Workers must store the retry timestamp for the specific tenant and method involved.

A minimal rate-limit coordination key should include workspace/installation and method:

~~~text
rate-limit:{team_id}:{api_method}
~~~

If an enterprise installation spans multiple workspaces, still distinguish the scope Slack actually enforces for that method. Use the `team_id` or installation key matching the request context; do not lump all workspaces into a single bucket if Slack throttles per workspace.

### Preventing one tenant from blocking all others

Suppose workspace A receives HTTP 429 on `chat.postMessage`, while workspace B sends normally. If the application executes a global sleep or pauses a single shared queue, A's error unnecessarily delays B.

The design should provide:

- Separate rate-limiter buckets per tenant/workspace and method.
- Individual `next_attempt_at` timestamps per delivery.
- Workers picking eligible jobs across multiple tenants, preventing one tenant from filling an entire batch.
- Concurrency limits on in-flight jobs per tenant.
- Backoff with jitter within permitted `Retry-After` bounds.
- Dead-letter handling and per-tenant alerts so a misconfigured tenant does not create an unbounded backlog.

For example, when A gets 429, set the retry timestamp only for bucket A/corresponding method. Workers can still process valid jobs for B. If Slack or infrastructure returns an app-wide limit, apply an additional app-level bucket while preserving tenant-level fairness.

### Illustrative internal quotas

| Quota | Purpose | Enforcement |
|---|---|---|
| Notifications/minute/tenant | Limit message volume generated by a tenant | Per-tenant token bucket |
| Concurrent deliveries/tenant | Prevent one tenant from starving workers | Semaphore or scheduler quota |
| Queue capacity/tenant | Bound a tenant's backlog | Reject, coalesce, or alert per policy |
| Retry budget/tenant | Prevent retry storms | Cap attempt counts and total retry duration |
| Max payload size | Protect memory and Slack limits | Validate before enqueueing/sending |

When internal quotas are exceeded, return an error or throttled status per the product contract; do not impersonate Slack HTTP 429 when it is an internal application quota decision. Distinguish `TENANT_QUOTA_EXCEEDED` from `slack_rate_limited` in logs and metrics.

## 10. OAuth token rotation and safe credential updates

If the application enables token rotation, access tokens expire and must be refreshed via refresh tokens. Store the expiration time returned by Slack rather than assuming all tokens share the same lifetime.

Refresh flow:

1. A worker or client resolver detects the access token is nearing expiration.
2. Acquire a lock keyed by `installation_id` so only one thread refreshes that installation.
3. Read the decrypted refresh token within a narrow scope.
4. Call the OAuth token endpoint outside any database transaction.
5. Encrypt the new access token and new refresh token.
6. Atomically update both tokens, expiry, and token version.
7. Invalidate old client caches.
8. Retry a Slack send request only if an auth error indicates an expired token and the operation is safely retryable.

Refresh tokens can rotate after every refresh. If two workers refresh the same installation simultaneously, the second worker may use an old refresh token that has already been replaced. Use a distributed lock or optimistic version check per installation, and update the token pair in a single transaction.

Never refresh workspace A's token to serve workspace B. Never store plaintext tokens in outboxes, logs, exception messages, or metric labels. When a token is revoked, mark the installation as needing reauthorization instead of retrying indefinitely.

## 11. Uninstall, revocation, and permission changes

Tenant isolation must be preserved even when a Slack app is uninstalled from a workspace:

- Receive and handle uninstall/revocation events according to the Slack app configuration and installation type.
- Mark the installation inactive/revoked in the database.
- Cancel unsent jobs using that installation or move them to a reconfiguration-required state.
- Clear/invalidate client caches and in-memory plaintext tokens per policy.
- Never reroute jobs to another tenant's token.
- Retain redacted audit records showing uninstall time and affected deliveries.
- On reinstallation, create or update the installation per policy; verify scopes and destinations before re-enabling sends.

If an enterprise installation is removed, identify the exact affected workspaces. Do not disable all tenants belonging to the same enterprise if an event applies only to one specific workspace.

## 12. Secure configuration and caching

Caching improves configuration and installation resolution performance, but cache keys must include tenant boundaries:

~~~text
tenant:{tenant_id}:slack-installation:{installation_id}:token-version:{version}
tenant:{tenant_id}:slack-routing:{config_version}
tenant:{tenant_id}:slack-quota
~~~

Principles:

- Never cache plaintext bot tokens longer than necessary.
- When caching `MethodsClient`, keys must bind to installation and token version.
- On refresh, revocation, uninstallation, or scope change, invalidate corresponding caches/clients.
- When changing channel routing, increment `config_version` or publish an invalidation event.
- Do not key solely by `team_id` if a tenant can have multiple installations or credential types.
- Apply sensible TTLs and cache access controls commensurate with data sensitivity.

A dangerous cache bug is using a global key like `slack:client` across the entire application. Tenant A's client can end up reused for tenant B. Tests must verify that cache lookups for two tenants never return the same credential/client for different installations.

## 13. Per-tenant logging, metrics, and operations

Logs and metrics should aid troubleshooting for a single tenant without exposing another tenant's data.

Useful log fields:

- Internal `tenant_id` and `installation_id`.
- `team_id` or `enterprise_id` applicable to the request.
- `notification_id`, `event_id`, API method, and destination key.
- Attempt count, HTTP status, Slack error code, and `Retry-After`.
- Config version, token version, and installation status.

Never log access tokens, refresh tokens, signing secrets, app-level tokens, Incoming Webhook URLs, or `response_url`. Never log full payloads containing customer data. If payload diagnostics are needed, store redacted copies in an access-controlled store.

Metrics to monitor:

| Metric | Breakdown |
|---|---|
| `slack_delivery_total` by outcome | Success/failure rate by tenant or workspace |
| `slack_rate_limited_total` by method | Which tenants hit 429 frequently |
| `slack_outbox_pending` | Backlog per tenant |
| `slack_oldest_pending_age` | Oldest waiting job |
| `slack_token_refresh_failure_total` | Installations requiring reauthorization |
| `slack_installation_inactive_total` | Jobs pointing to uninstalled apps |
| `slack_tenant_quota_rejected_total` | Internal quotas exceeded |

Avoid unbounded cardinality in metric labels if tenant counts are very large. Use logs/traces for per-tenant lookups, while aggregating metrics by tiers or top-N tenants. Dashboards and log explorers must also enforce authorization so tenant A admins cannot view tenant B data.

## 14. Testing tenant isolation

Multi-tenant tests must actively prove that data, tokens, and quotas are never crossed:

1. **OAuth installs A and B:** tenant A's callback persists team/token A; tenant B's persists team/token B.
2. **Tenant mapping:** a team ID not belonging to the current tenant is rejected before reading or sending data.
3. **Client resolver:** sending for A uses token A; sending for B uses token B.
4. **Channel routing:** B's channel is rejected within tenant A's context.
5. **Database queries:** repositories always filter by `tenant_id`; tenant B's record ID cannot be read from tenant A.
6. **Unique keys:** identical idempotency keys across two tenants do not collide when the domain permits two separate deliveries.
7. **Caches:** A's config/client is never returned to B.
8. **Async workers:** commands preserve exact tenant and installation across queues; never rely on stale `ThreadLocal`.
9. **Rate limits:** HTTP 429 on A does not pause B's bucket.
10. **Quotas:** A exceeding quota does not reject B while B still has quota.
11. **Token rotation:** refreshing A's token updates only installation A; concurrent refreshes never overwrite new tokens.
12. **Uninstall:** removing installation A halts A's jobs without affecting B.
13. **Enterprise install:** covered workspaces must exist in allowed mappings; unmapped workspaces are rejected.
14. **Secret redaction:** tokens, refresh tokens, webhook URLs, and response URLs never appear in logs.
15. **Dashboard authorization:** admin A cannot view installation details, delivery history, or granular metrics of B.

Include integration tests with at least two test workspaces and two separate credential sets. Unit tests mocking the Slack client only verify that code passes the expected token; they do not replace end-to-end checks on database scoping, cache keys, and access controls.

## 15. Checklist before enabling multi-workspace support

- Internal tenants and workspace/enterprise install mappings are clearly defined.
- Every installation has its own ID, status, and persisted scopes.
- Bot/user tokens and refresh tokens are encrypted or stored via secret references.
- Signing secrets and app-level tokens are managed at the app level.
- OAuth state binds to the admin session and a tenant authorized to install.
- Callbacks verify `team_id`, `enterprise_id`, and installation type before saving.
- Each Web API client resolves from the right installation; no global tokens.
- Channels, routing rules, template overrides, and quotas are separated per tenant.
- All queries, caches, object keys, and outbox records carry tenant context.
- Async workers receive explicit tenant/installation IDs and never carry raw tokens in queues.
- Rate limits and retry buckets are separated per workspace/method; `Retry-After` is honored.
- Internal quotas use distinct statuses/error codes, never confused with Slack 429.
- Token rotation locks per installation and updates token pairs atomically.
- Uninstalls/revocations disable only the targeted installation and its related jobs.
- Tests prove tenant A cannot read, send to, or consume tenant B's quota.
- Logs, metrics, and dashboards do not expose credentials or cross-tenant data.

Tenant isolation in Slack integrations begins with defining clear boundaries between internal customers, workspaces, and installations. From there, store credentials per installation, configuration and data per tenant, resolve Web API clients by target workspace, and coordinate rate limits/quotas independently. When OAuth, caches, databases, queues, and workers all carry explicit tenant context, a Java/Spring application can serve multiple workspaces without misrouting notifications or letting one tenant impact another.

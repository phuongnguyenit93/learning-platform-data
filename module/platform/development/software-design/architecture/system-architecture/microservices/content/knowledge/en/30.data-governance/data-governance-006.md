# Multi-Tenant Architecture and Choosing Data Isolation Levels in Microservices

## 1. The Problem: One Platform Serving Multiple Tenants

**Multi-tenancy** is an architectural approach where a software platform serves multiple organizations, businesses, accounts, or customer groups called **tenants**. Tenants may share code and infrastructure while remaining strictly separated in identity, access permissions, configuration, resources, data, and operational lifecycles.

Consider a SaaS retail management platform with:
- Tenant A: a small store chain with a few thousand products.
- Tenant B: a distributor with millions of records and heavy traffic.
- Tenant C: an organization mandating data remain inside one country in dedicated storage.
- Tenant D: an enterprise customer requiring strict recovery SLAs, security, and isolation.

The same `order-service` microservice may handle orders for every tenant, yet requests from A must never read, modify, or infer B's data. When B runs a heavy report, A must still meet latency commitments. If C leaves the platform, the system must export, delete, and verify data scope per policy. If D requires a dedicated database, the product must still support upgrades, monitoring, and operations without duplicating the entire codebase.

**Data isolation** is the set of technical and operational boundaries ensuring tenant data is partitioned, accessed, and processed strictly per policy. It goes far beyond `WHERE tenant_id = ?` in SQL; isolation also spans caches, files, message brokers, search indexes, backups, logs, AI/analytics pipelines, encryption keys, and operator privileges.

Objectives:
1. Distinguish tenant, user, account, organization, workspace, and resource owner.
2. Compare shared-table, schema-per-tenant, database-per-tenant, cluster/account-per-tenant, and hybrid models.
3. Trace tenant identity from authentication and authorization down to datastores.
4. Defend against cross-tenant data leakage, mistaken operations, and noisy neighbors.
5. Manage migrations, backup/restore, data residency, and onboarding/offboarding per tenant.
6. Choose isolation levels based on risk, load, cost, tenant count, and operational capacity.

## 2. Who Is the Tenant, and Where Are the Boundaries?

A **tenant** is typically the customer entity owning data and service policies. In B2B products, a tenant is often a company. In collaboration tools, a tenant may be a workspace. Users do not map one-to-one with tenants; one user can belong to multiple tenants with different roles.

Identifiers to distinguish:

| Identifier | Example | Meaning |
| --- | --- | --- |
| User ID | `user_842` | Individual human or service principal identity |
| Tenant ID | `tenant_b2f` | Organizational scope and data isolation boundary |
| Membership | `user_842` belongs to `tenant_b2f` | Authorized affiliation with a tenant |
| Role / permission | `orders:read`, `billing:admin` | Permissions scoped within a tenant |
| Resource ID | `order_572` | Business object identifier |
| Environment | `production` | Deployment environment boundary |
| Region | `ap-southeast-1` | Data storage and processing geography |
| Deployment / partition | `shared-eu-2` | Physical placement serving the tenant |

Multiple tenants can share a shard without sharing access rights. Likewise, a single tenant might contain sub-workspaces; clarify whether legal boundaries and data permissions live at the tenant or workspace level.

**Tenant context** is trusted metadata identifying which tenant a request or job operates on behalf of. It can hold tenant ID, effective user/service identity, scopes, policy revision, region, or routing keys. The context itself must be **authenticated and authorization-bound**, never taken blindly from client-supplied headers.

### 2.1. Do not confuse "multi-tenancy" with "multi-environment"

Test, staging, and production are software lifecycle boundaries. Tenant A and Tenant B are customer boundaries **within a single environment**. Never share test and production credentials, nor rely on tenant settings as a substitute for network/IAM environment isolation.

### 2.2. Logical vs. physical vs. operational isolation

- **Logical isolation:** shared physical resources separated by tenant keys, row-level security, namespaces, policies, and application routing.
- **Physical isolation:** dedicated database instances, clusters, storage accounts, cloud accounts, or hardware.
- **Operational isolation:** per-tenant admin access, backups, encryption keys, incident response, quotas, change windows, and audits.

Giving a tenant its own database while all tenants share the same root credentials and cross-deletable backup bucket still fails operational isolation expectations.

## 3. Four Core Storage Models

### 3.1. Shared database, shared schema, shared tables

All tenants share one database and common tables. Every tenant-owned row carries `tenant_id`.

~~~sql
CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL,
    total_amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

**Pros:** minimal resource overhead, fast tenant onboarding, single-schema migrations, ideal for SaaS with many small tenants. **Cons:** risk of missing tenant predicates, join bugs, hard deletes, heavy analytical queries, noisy neighbors, and difficult per-tenant restores.

Best fit when: tenant count is large, per-tenant size is relatively small, residency rules align, and the team enforces strong tenant guards from design and testing down to the database.

### 3.2. Shared database, schema-per-tenant

Each tenant receives its own schema inside the same database engine/instance, such as `tenant_a.orders` and `tenant_b.orders`.

**Pros:** clearer SQL namespace and privilege boundaries than shared tables; certain exports/restores and schema tasks simplify. **Cons:** schemas, tables, migrations, catalog metadata, and connections/configs multiply with tenant count; tenants still share CPU, memory, I/O, and instance failure domains. At thousands of tenants, migrations and catalog bloat become burdensome.

Best fit when: tenant count is moderate, schema separation is desired without separate DB instances, and the team automates provisioning/migrations and schema-scoped DB roles.

### 3.3. Database-per-tenant

Each tenant gets a dedicated logical database, residing either on shared servers/clusters or separate instances. Each tenant uses separate connection/database credentials and migration state.

**Pros:** cleaner role separation, restricted access, and scoped backup/restore; easier to tune, relocate, or scale one tenant depending on topology. **Cons:** higher connection, pooling, monitoring, migration, backup, and upgrade overhead; logical databases sharing one instance still share most compute/I/O and failure domains.

Distinguish **separate logical databases on a shared server** from **dedicated instances/clusters**. The two options differ drastically in resource isolation, blast radius, and cost.

### 3.4. Cluster/account-per-tenant or dedicated deployment

Large tenants receive dedicated databases, caches, brokers, compute, VPCs/projects/cloud accounts, or even dedicated regions.

**Pros:** strong boundaries for resources, permissions, data, stability, compliance customization, and recovery. **Cons:** higher infrastructure cost, configuration drift, environment sprawl, and heavy upgrade, observability, and security patching overhead.

Best fit for tenants with strict enterprise or regulatory mandates, massive scale, high isolation requirements, and pricing tiers that justify the cost.

### 3.5. Quick comparison

| Criterion | Shared tables | Schema-per-tenant | Database-per-tenant | Cluster/account-per-tenant |
| --- | --- | --- | --- | --- |
| Cost per tenant | Low | Low–Moderate | Moderate–High | High |
| Provisioning new tenant | Fast | Create schema | Create DB/pool | Full IaC/workflow |
| SQL/data namespace isolation | Mostly policy/`tenant_id` | Stronger namespace/roles | Clearer per DB | Strongest infra separation |
| CPU/I/O isolation | Low | Low | Depends on shared vs. separate instance | High when resources isolated |
| Schema migrations | One set of tables | Per schema | Per database | Per deployment |
| Single-tenant restore | Hard when interleaved | Engine- and relation-dependent | Often simpler | Most isolated |
| Very large tenant counts | Advantageous | Catalog overhead grows | Operationally costly | Very costly operationally |
| Tenant customization | Hard to customize deeply | Flexible but risks drift | Controlled customization | Most flexible |
| Cross-tenant bug risk | High without guards | Exists if routing/roles wrong | Exists if wrong DB selected | Lower, never zero |
| Per-tenant residency/retention | Needs partitioning/policy | Some limitations | Easier to design | Most flexible |

This table reflects general trade-offs, not guaranteed security. **A shared-table system with RLS and disciplined engineering can be safer than a database-per-tenant system where admin privileges and credentials are carelessly shared.**

## 4. Hybrid Model: One Platform, Multiple Isolation Tiers

In many SaaS products, the optimal choice is not one uniform tier. You can offer:
- Standard tier: shared tables in a pooled database.
- Enterprise tier: dedicated database while sharing stateless application compute.
- Regulated tier: dedicated database, keys, region, and compute.
- Very large tenants: dedicated shards or clusters for capacity.

~~~mermaid
flowchart TD
    U[Client / API request] --> ID[Authentication & tenant authorization]
    ID --> RES[Tenant directory / routing service]
    RES --> APP[Shared stateless services]
    APP --> ROUTE{Tenant placement}
    ROUTE --> S[Shared DB pool + RLS]
    ROUTE --> D[Dedicated tenant DB]
    ROUTE --> R[Dedicated region/cluster]
    S --> OBS[Metrics / audit / backup policies]
    D --> OBS
    R --> OBS
~~~

The **Tenant directory** is the authoritative mapping `tenant_id → isolation tier, shard/database, region, state, config revision`. Never let clients pick a database using an arbitrary parameter. Version placement records, control read access, and cache directory entries with safe invalidation policies.

Hybrid models let tenants scale up without rewriting the product, while introducing the challenge of migrating tenants across tiers with safe cutovers, data accuracy, and clear rollbacks.

## 5. Criteria for Choosing Isolation Levels

Decision-making starts with requirements, not technology:

1. **Data sensitivity:** personal, financial, contractual, trade secrets, or legal records.
2. **Compliance and residency:** which country/region holds data, where backups land, and who administers it.
3. **Tenant scale:** user count, traffic, storage size, growth rate, bursts, and analytics load.
4. **Noisy-neighbor tolerance:** can a giant tenant's query degrade another tenant's p99?
5. **SLAs/SLOs:** latency, availability, RTO/RPO, maintenance windows, and dedicated support needs.
6. **Access patterns:** online transactions, event streaming, search, or batch analytics.
7. **Customization:** divergent schemas, extensions, versions, encryption keys, or integrations.
8. **Lifecycle:** onboarding/offboarding, exports, backup/restore, and tenant portability.
9. **Operational capacity:** how many DBs/clusters the team can safely patch, migrate, back up, and monitor.
10. **Economics:** baseline cost per tenant vs. revenue and contract breach penalties.

### 5.1. Practical decision matrix

| Requirement | First Model to Consider | Why |
| --- | --- | --- |
| Tens of thousands of small tenants, uniform schema | Shared table + `tenant_id` + RLS | Efficient provisioning and cost |
| Hundreds of tenants needing namespace/migration flexibility | Schema-per-tenant | Separate schemas on shared DB runtime |
| Tenants requiring independent restores/retention | Database-per-tenant | Cleaner data origin and recovery scope |
| Tenants with massive traffic bursts | Dedicated DB/shard or cluster | Mitigates noisy neighbors on shared resources |
| Tenants with country-specific residency limits | Verified regional placement | Guarantees storage, backups, and processing stay in-region |
| Tenants needing independent infra and key control | Dedicated account/cluster + keys | Clear IAM, blast radius, and operational boundaries |
| Tenants growing from small to enterprise | Hybrid + migration path | Upgrades tiers without changing product interfaces |

Never treat "dedicated" as the sole requirement for compliance. Compliance also depends on access controls, retention, deletion, logging, contracts, organizational controls, and audit evidence.

### 5.2. Ask upfront about cross-tenant analytics

Organizations often want aggregated reports across tenants. If analytics needs centralized access, never expose operational databases directly to an ordinary service. Instead, route classified, pseudonymized/aggregated data under valid legal bases and permissions through a dedicated pipeline into a data warehouse. Cross-tenant aggregation is a **controlled exception**, never an excuse to drop tenant predicates.

## 6. Tenant Identity: From Request to Datastore

A request crosses multiple layers:

~~~text
Browser / API client
  → Identity provider (access token)
  → API Gateway (authentication)
  → Application (membership + authorization)
  → Tenant context (trusted)
  → Data access routing / RLS
  → Cache / DB / object store
  → Audit log / metrics
~~~

### 6.1. Trusted tenant ID sources

A tenant ID may arrive in a token claim, subdomain, or URL path like `/tenants/{id}/orders`. Wherever it originates, the server must **verify that the user/service identity has permission for that tenant**. Never accept a self-asserted `X-Tenant-Id` header and query the DB without checking membership.

Especially when users belong to multiple tenants, the frontend can choose an active tenant, while the backend verifies:
- Token validity, signature, issuer, and audience.
- User or service principal holds active membership in that tenant.
- Role/permissions match the requested action and resource.
- Tenant is active (not suspended or deleting).
- Tenant switches emit audit events where required.

**Authentication differs from authorization.** Logging into the platform does not grant read access across every tenant.

### 6.2. Never trust client-supplied `tenant_id` in request bodies

Example request:

~~~http
POST /api/orders
Authorization: Bearer <token-for-tenant-A>
Content-Type: application/json

{
  "tenantId": "tenant-B",
  "productId": "product-42",
  "quantity": 1
}
~~~

If the handler persists `tenantId` from the JSON without cross-checking, user A can inject data into tenant B. Always **derive the tenant from the verified authorization context**; if payloads include a tenant field, assert equality against one canonical source.

### 6.3. Context across RPC and async flows

An `order-service → inventory-service` call must propagate verified tenant identity or a delegated token. Internal headers are not automatically trustworthy just because they travel over a private network. Combine mTLS/workload identities with signed claims or service-level authorization policies.

In message brokers, events carry tenant IDs and aggregate IDs; consumers must verify the producer/workload is authorized to publish, schema validity, version, and processing permissions. Never treat every payload on a shared topic as an unquestionable identity source.

## 7. Shared-Table Design: Tenant-Safe Keys and Constraints

When tenants share tables, keys and constraints must prevent cross-tenant leakage even if application code has bugs.

### 7.1. Composite primary keys and foreign keys

PostgreSQL example:

~~~sql
CREATE TABLE customers (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    email TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
      REFERENCES customers(tenant_id, customer_id)
);
~~~

The composite foreign key `(tenant_id, customer_id)` prevents an order in tenant A from pointing to a customer in tenant B as long as constraints hold. `UNIQUE (tenant_id, email)` allows the same email to exist across distinct tenants when business rules permit.

Globally unique IDs (UUIDs) do not replace tenant guards. A `SELECT ... WHERE order_id = ?` can still leak another tenant's record if code skips isolation checks. Schema constraints and authorization must function as independent defense layers.

### 7.2. Tenant-scoped indexes and hot partitions

Queries typically look like:

~~~sql
SELECT order_id, status
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
ORDER BY created_at DESC
LIMIT 100;
~~~

A suitable index might be:

~~~sql
CREATE INDEX ix_orders_tenant_created
  ON orders (tenant_id, created_at DESC);
~~~

Actual indexes must match real workloads and query plans. When `tenant_id` is always the primary filter, leading composite indexes with `tenant_id` often helps, though no single column order is optimal for every query. Evaluate selectivity, sort order, query frequency, and write amplification.

With very large tenants, shared tables can experience skew, bloat, lock contention, and difficult partitioning. You can hash/range partition by tenant or time, or route giant tenants to dedicated shards; each choice trades off query complexity vs. migration overhead.

## 8. Row-Level Security (RLS) in PostgreSQL

**Row-Level Security** enforces per-row read/write predicates inside the database engine. It provides a critical safety net for shared tables when developers accidentally omit a tenant filter in queries.

Illustrative policy:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
USING (
  tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)::uuid
);

ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

`USING` filters rows visible to reads/updates/deletes; `WITH CHECK` validates inserted rows or new values on updates. If the tenant setting is unset, the comparison evaluates to NULL/false and blocks access under the intended fail-closed policy.

**Mandatory conditions for RLS effectiveness:**
- Application DB role is not a superuser and lacks `BYPASSRLS`.
- Govern table ownership carefully; table owners bypass RLS unless `FORCE ROW LEVEL SECURITY` is enabled per PostgreSQL behavior.
- Every tenant-scoped table—including child tables, views, and secondary SQL paths—enforces proper policies.
- Tenant context is set **inside the transaction** from an authenticated identity.
- Prevent SQL injection that could alter session settings or escalate privileges.
- Govern `SECURITY DEFINER` functions, migration jobs, and admin roles.
- Test SELECT, INSERT, UPDATE, DELETE, JOINs, aggregates, and bulk imports/exports.
- Never replace resource-level and business-operation authorization with RLS alone.

### 8.1. Setting tenant context per transaction

With connection pooling, setting a session-wide variable and forgetting to reset it leaks the previous tenant's context to the next request. Use `SET LOCAL` or `set_config(..., true)` inside the transaction:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', '11111111-1111-4111-8111-111111111111', true);
SELECT order_id, status FROM orders;
COMMIT;
~~~

The third parameter `true` scopes the setting as **transaction-local** in PostgreSQL. In application code, pass tenant values via proper parameter binding rather than raw string concatenation. If an ORM or query runs outside a transaction or before setting tenant context, ensure it fails closed.

RLS is not magic security: session variables set by the application role can be tampered with if an attacker can execute arbitrary SQL under that same role. RLS is **defense in depth**, not a substitute for preventing SQL injection, least-privilege DB roles, and strong auth.

### 8.2. Testing RLS

Minimum test suite:
1. Tenant A owns order A1; tenant B owns order B1.
2. Context A SELECT/COUNT/JOIN sees only A.
3. Context B sees only B.
4. Context A attempting to INSERT a row for tenant B is rejected.
5. Context A attempting to UPDATE `tenant_id` to B is rejected.
6. Unset tenant context cannot read tenant-scoped data.
7. Reusing pooled connections across A and B never leaks data.
8. Background jobs lacking tenant context cannot bypass policies accidentally.
9. Export/report paths and admin APIs are tested separately.
10. Elevated migration/maintenance roles are used strictly per operational policy.

When a schema holds shared "global" reference tables, define which tables are globally readable and avoid blindly slapping tenant predicates onto every query. Protect global tables with proper write privileges and keep them clearly separate from tenant-private data.

## 9. Schema-per-Tenant: Routing and Namespace Management

This model shares logic/models while allocating a dedicated namespace per tenant:

~~~text
database shared_saas
  ├── tenant_a.orders
  ├── tenant_a.customers
  ├── tenant_b.orders
  └── tenant_b.customers
~~~

Key considerations:
- Never interpolate raw client input directly into SQL schema identifiers.
- Maintain an allowlisted, controlled tenant directory mapping `tenant_id → schema_name`.
- Scope DB role grants strictly to required schemas where the access model allows.
- Manage connection pools and `search_path` cleanly; pooling risks leaks if session state persists.
- Run migrations across every schema with version tracking and retry support.
- Catalog/metadata costs grow with tenant and database-object counts.
- Restoring a single schema may require handling dependencies, extensions, and global resources.

Schemas do not isolate performance: all schemas compete for CPU, I/O, WAL, connection caps, and instance-level maintenance.

## 10. Database-per-Tenant: Routing, Pools, and Credentials

With dedicated databases, the application selects a `DataSource` or connection pool based on tenant placement. Crucial requirement: **look up placement solely from a trusted directory**, never construct database URLs from a request's tenant name.

Pattern:

~~~text
Validated tenant context
    ↓
Tenant directory (tenant -> database connection reference)
    ↓
Pool manager / tenant-aware DataSource
    ↓
Tenant's database
~~~

### 10.1. Connection explosion risk

Suppose 1,000 tenants each get a 10-connection pool that eagerly keeps all 10 open. Potential open connections hit **10,000**, exhausting server limits and memory even when most tenants sit idle.

Options:
- Lazy pool creation and idle pool eviction.
- Bound pool sizes by workload and tenant tier.
- Use connection proxies/poolers compatible with transaction semantics.
- Scale by shard or tenant cohort instead of initializing every DB simultaneously.
- Monitor total connections and DB pressure before scaling out app replicas.

Database-per-tenant increases **control-plane overhead for provisioning, credential rotation, migrations, and monitoring**. Build an automated lifecycle service rather than manual per-tenant operations.

### 10.2. Database privilege scoping

Separate credentials per tenant limit blast radius when a credential leaks, provided grants restrict access strictly to that tenant's database and secret store. Embedding a shared root credential in every pod defeats much of the isolation benefit. Map workload identities and secret managers strictly to permitted databases.

## 11. Separating Compute, Database, Cache, and Broker: Isolation Is Multi-Dimensional

A tenant with a dedicated database may still share:
- API pods / worker pools.
- Redis clusters.
- Kafka brokers and consumer groups.
- Object storage buckets or search clusters.
- CI/CD runners, secret managers, IAM.
- Observability backends and admin consoles.

Describe isolation as a multi-axis vector:

`Isolation = (compute, data, network, identity, keys, backups, observability, operations)`

Examples:
- Standard tier: shared compute, shared DB with RLS, shared Redis with key namespaces, service-level IAM.
- Enterprise tier: shared stateless compute, dedicated DB, dedicated secrets, dedicated backups.
- Regulated tier: dedicated compute/account/network/DB/keys/backups, monitored via a tightly scoped control plane.

Never slap on a "single-tenant" or "dedicated" label while ignoring shared dependencies. Architecture docs and customer contracts must accurately describe every relevant axis.

## 12. Cache Isolation and Preventing Cross-Tenant Cache Leaks

Example caching product prices:
- **Unsafe key:** `product:42` when prices vary per tenant.
- **Better key:** `tenant:<tenantId>:product:42:price:<currency>`, with canonicalization rules.
- Store `tenantId`/owner inside cached entries when needed to assert on read.
- Cache keys must also distinguish permission scopes, locales, or feature flags if they alter responses.

Multi-tier caching spans in-process caches, Redis, and CDNs/API gateways. Even if Redis keys are right, an HTTP cache returning Tenant B's personalized response to Tenant A still leaks data. For tenant-private data, configure `Cache-Control`, `Vary`/cache keys, authorization, and CDN rules carefully.

**Do not rely on key prefixes as your sole security boundary.** Higher tiers may warrant dedicated Redis ACLs/instances or keyspace/account isolation, while restricting dangerous commands, bulk deletes, and credential scopes.

### 12.1. Tenant-scoped invalidation

When `ProductUpdated` occurs for Tenant A, consumers invalidate only A's keys. Events lacking `tenantId` can wipe out other tenants' entries or trigger global cache-miss storms.

Events must carry `tenantId`, `aggregateId`, `version`, `eventId`, and a trusted origin. Handlers validate context and version, act idempotently, and prevent events from Tenant A from overwriting Tenant B's copies.

## 13. Isolating Object Storage and Uploaded Documents

Files and images usually live outside databases:
- Dedicated buckets per tenant, or shared buckets with strictly controlled prefixes.
- IAM/resource policies binding tenant identity to object paths.
- Never rely solely on filenames like `invoice.pdf` for access control.
- Pre-signed URLs must be short-lived, scoped to method/object/tenant, and never issued to other users.
- Server validates tenant ownership before generating download URLs.
- Metadata/DB records link object keys to tenants to support retention, exports, and deletion.
- Storage backups, versioning, and lifecycles align with tenant policies.

An unguessable URL is not authorization. If Tenant A learns Tenant B's object key, the server must deny reads even within the same bucket.

### 13.1. Cross-tenant path traversal and uploads

Never concatenate raw client paths into storage keys without normalization. Validate filenames, content types, malware scanning where needed, size quotas, object ownership, overwrite behavior, and upload destinations. Tenant paths should use server-issued opaque IDs rather than raw organization strings that could inject path segments.

## 14. Isolating Message Brokers and Event Processing

Multi-tenant brokers can use:
1. Dedicated topics/queues per tenant.
2. Shared topics carrying `tenantId` in messages, partitioned by tenant/aggregate.
3. Dedicated brokers/namespaces/clusters for high-tier tenants.
4. Hybrid: shared for the long tail, dedicated for large tenants.

Trade-offs:
- **Topic per tenant:** cleaner ACLs and quotas, yet multiplies topics, partitions, and consumers.
- **Shared topic:** fewer infra objects and simpler ops; consumers must carefully enforce tenant context, filtering, and fairness.
- **Dedicated broker:** higher isolation at higher cost and replication/monitoring overhead.

Bind every message to its source tenant. Never trust a bare `tenantId` inside a payload if any producer can publish freely to the topic. Enforce authenticated producer identities, ACLs, schema validation, and trace/audit trails.

### 14.1. Consumer lag and noisy neighbors

One tenant emitting millions of messages can stall other tenants sharing a consumer pool. Implement fair scheduling or per-tenant quotas, backpressure, proper partitioning, DLQs, and timeouts.

Note that partitioning Kafka strictly by `tenantId` pins a giant tenant to one partition, bottlenecking scale; combine `tenantId + aggregateId` or custom sharding strategies while understanding ordering semantics. Never partition solely by tenant when single tenants drive heavy volume.

### 14.2. Async context and correlation

In Java, HTTP thread-local tenant contexts do not automatically propagate across executors, schedulers, Kafka listeners, or reactive pipelines. Workers must extract tenant identity from a trusted source attached to the job/message, bind context for the execution scope, and **clear it in a `finally` block** (or use framework context propagation). Tenant context leaking between pooled threads causes severe cross-tenant breaches.

## 15. Isolating Search Indexes, Vector Stores, and Analytics

Tenant data often replicates into Elasticsearch/OpenSearch, warehouses, or vector databases. PostgreSQL RLS **does not automatically protect these copies**.

For search:
- Index per tenant or shared index with server-enforced tenant filters.
- Queries, facets, autocomplete, counts, and highlighting must all obey tenant scope.
- Search documents store `tenantId` and source versions.
- Tenant deletion/relocation must purge/reindex relevant documents.
- Roles/search APIs must never allow arbitrary bypassing of tenant filters.
- Index snapshots/backups must respect retention and residency.

For vector search or AI retrieval:
- Enforce tenant metadata filters during retrieval AND validate returned results.
- Vectors/embeddings are derived data that can leak sensitive info.
- Never drop tenant scoping during reranking, result caching, source document fetching, or citations.
- Test that semantically similar queries never surface another tenant's documents.
- Manage deletion/re-embedding when source documents are revoked.

For analytics:
- CDC/ETL pipelines preserve tenant provenance.
- Access policies govern raw, staging, and derived tables alike.
- Cross-tenant data is aggregated only with explicit authority and clear purpose.
- Audit who exported, shared, or downloaded tenant data.

## 16. API Authorization: RBAC, ABAC, and Ownership

**RBAC** assigns roles (`viewer`, `editor`, `admin`) inside a tenant. **ABAC** evaluates attributes such as tenant, owner, document status, data labels, region, sensitivity, and policies.

An `order-service` policy rule might read:

~~~text
ALLOW readOrder when
    authenticatedUser IS memberOf(context.tenant)
    AND user HAS permission orders:read IN context.tenant
    AND requestedOrder.tenantId == context.tenantId
    AND requestedOrder.visibilityPolicy ALLOWS thisUser
ELSE DENY
~~~

Database RLS guards the tenant perimeter, yet reading an order **within the same tenant** may further depend on role, team, or owner. Never conflate matching `tenantId` with full business authorization.

### 16.1. Users belonging to multiple tenants

When a user switches tenants:
- Backend verifies membership on every request or per verified session policy.
- Sessions/tokens bind tenant context or enforce proper reauthorization.
- Prevent browser tab A from accidentally mutating Tenant B after switching active tenants.
- Client/query cache keys include `tenantId` so old-tenant data never flashes on screen.
- Logout or membership revocation immediately invalidates corresponding access per security requirements.

### 16.2. IDOR / BOLA

Insecure Direct Object Reference (IDOR) / Broken Object Level Authorization (BOLA) occurs when `GET /orders/{orderId}` looks up solely by `orderId` and returns the row. Even unguessable UUIDs require verifying tenant and ownership. Hard-to-guess IDs deter enumeration, **not substitute for authorization**.

## 17. Java/Spring Boot Example: Scoped Tenant Context

Minimal request-layer skeleton:

~~~java
public record TenantPrincipal(
    String userId,
    String tenantId,
    Set<String> permissions
) {}

public final class TenantContextHolder {
    private static final ThreadLocal<TenantPrincipal> CURRENT =
        new ThreadLocal<>();

    public static void set(TenantPrincipal principal) {
        CURRENT.set(principal);
    }

    public static TenantPrincipal require() {
        TenantPrincipal principal = CURRENT.get();
        if (principal == null) {
            throw new IllegalStateException("Missing tenant context");
        }
        return principal;
    }

    public static void clear() {
        CURRENT.remove();
    }
}
~~~

This is an illustrative skeleton; add `import java.util.Set;` and integrate properly with Spring Security. Only authenticated code that verified tenant membership may populate the context. Never construct principals from unverified HTTP headers.

In a servlet filter, typical structure:

~~~java
try {
    TenantPrincipal trustedPrincipal =
        tenantAuthorizer.resolveAndAuthorize(request);
    TenantContextHolder.set(trustedPrincipal);
    filterChain.doFilter(request, response);
} finally {
    TenantContextHolder.clear();
}
~~~

Types `tenantAuthorizer`, `request`, `response`, and `filterChain` depend on your project. `ThreadLocal` suits synchronous servlet threads only; **never apply it mechanically to WebFlux or async execution**. In Reactor, use Reactor Context and framework security context propagation to avoid mixing contexts across nonblocking requests.

### 17.1. Setting RLS inside the same transaction

A tenant-scoped read service binds tenant context within the transaction/connection—pseudocode:

~~~text
tenant = validatedTenantFromSecurityContext()
BEGIN TRANSACTION
  SELECT set_config('app.tenant_id', tenant.uuid, true)
  SELECT ... FROM orders ...
COMMIT OR ROLLBACK
~~~

Business SQL statements must run **within that same transaction/connection**. With ORMs and connection pools, ensure tenant setup occurs before the first query rather than relying on leftover session state. On exceptions, roll back so the DB clears transaction-local settings.

Under RLS, queries lacking tenant context must fail closed. Background jobs require authenticated job context and dedicated transactions, never borrowing the last tenant from a thread pool.

## 18. Data Isolation for Background Jobs and Batch Processing

Work triggered outside HTTP requests is easily overlooked:
- Scheduled invoice generation.
- Search index rebuilds.
- Notification fan-outs.
- Data retention/deletion jobs.
- Billing aggregations.
- Bulk imports/exports.
- Database migrations.

Tenant-specific job payloads should carry `tenantId`, `jobId`, owner/issuer, validated permissions/scope, placement version, and an idempotency key where suitable.

~~~json
{
  "jobId": "job-9021",
  "tenantId": "tenant-b2f",
  "type": "EXPORT_ORDERS",
  "requestedBy": "user-842",
  "authorizedScope": "orders:export",
  "idempotencyKey": "export-2026-11-12-tenant-b2f"
}
~~~

Payload is illustrative. Before executing, workers validate job provenance, re-check current permissions if policy requires, target the right tenant datastore, and emit audits. Never accept queue jobs carrying forged `tenantId`s.

**Platform-wide jobs** genuinely reading across tenants need separate identities and allowlists, audits, and per-tenant batching to bound blast radius. Never run all tasks under a DB root account out of convenience.

## 19. Noisy Neighbors and Resource Governance

**Noisy neighbors** occur when one tenant exhausts CPU, I/O, memory, connections, queues, or API quotas, degrading other tenants. This strikes shared-table, schema-per-tenant, and even database-per-tenant setups sharing compute or instances.

Suppose Tenant B exports 50 million rows:
- Connection pools saturate.
- Disk I/O and DB CPU spike.
- Buffer/query caches get evicted.
- Tenant A's API p99 climbs despite flat traffic.
- A's background jobs stall behind B's queue.

Countermeasures:
1. **Per-tenant rate limits** on requests, reads/writes, and external API calls.
2. **Concurrency budgets** per tenant and operation—especially exports/reports.
3. **Fair queues / schedulers** guaranteeing baseline throughput per tenant.
4. **Database statement/query timeouts** and sensible quotas.
5. **Connection pool partitioning** or per-tenant semaphores.
6. **Resource quotas** for background workers and dedicated tenant workloads.
7. **Workload tiering:** separate OLTP from analytics, read replicas, or warehouses.
8. **Hot tenant migration:** relocate oversized tenants to dedicated shards/DBs/clusters.

Overly tight quotas can throttle high-paying tenants unfairly; tie limits to SLAs and capacity plans. Controlling noisy neighbors cuts cost while keeping latency predictable.

### 19.1. Per-tenant metrics without cardinality explosions

Measure overall latency/errors by service/tier/region with drill-downs for large tenants / top offenders. At millions of tenants, slapping `tenantId` onto every Prometheus metric explodes cardinality. Alternatives:
- Sampled logs/traces carrying tenant metadata per data policy.
- Aggregations by tier/shard, top-K tenants, or separate analytics.
- Audit events and billing counters with proper retention.
- Bounded on-demand per-tenant dashboards.

Never put PII or tokens in metric labels. `tenantId` itself may be sensitive depending on context; scope telemetry access appropriately.

## 20. Encryption, Secrets, and Tenant-Specific Keys

Data isolation may require layered encryption:
- **Transport:** TLS/mTLS between services and datastores.
- **At rest:** encrypted databases, storage, backups.
- **Application/field level:** encrypting sensitive fields prior to persistence.
- **Tenant-specific envelope keys:** keys provisioned per tenant or tier per policy.
- **KMS/HSM policies:** decrypt access scoped by workload and tenant.

**Key per tenant** enables privilege separation and crypto-erasure in certain setups, yet increases cost, complexity, and KMS dependency. Never assume "deleting the key erases all data" if plaintext lingers in caches, logs, backups, or derived systems.

During key rotation:
1. Track key versions alongside ciphertext.
2. Plan re-encryption or dual-key decryption windows.
3. Test application rollouts and background jobs.
4. Ensure backups and DR remain decryptable.
5. Audit KMS grants, decrypt calls, and key-unavailable errors.

If tenants bring their own keys (BYOK), specify what happens when customers revoke keys: data becomes unreadable while ciphertext backups still exist. Onboarding, rotation, revocation, and recovery require explicit contracts.

## 21. Data Residency and Multi-Region Tenants

**Data residency** restricts where data may be stored or processed geographically/jurisdictionally. It covers far more than the primary database:
- Backups, snapshots, replicas, WAL/transaction logs.
- Caches and CDN edge nodes.
- Object storage and file uploads.
- Logs, traces, support tickets, alert payloads.
- Analytics/warehouses, search indexes, embedding/vector stores.
- Egress to third-party providers and cross-region support tooling.

The tenant directory must specify permitted regions/placements. Application routing must never fail over to another region purely for lower latency if doing so violates residency rules.

### 21.1. Failover can conflict with residency

Multi-region DR is common, yet a customer may forbid data leaving their country. If the standby region sits in another country, failing over there violates compliance. Design compliant intra-country standby regions, appropriately scoped backups, or a contractually approved degraded mode.

### 21.2. Region does not equal tenant authorization

Keeping data in the right country does not stop Tenant A's user from reading Tenant B's data in that same region. Enforce both location and authorization.

## 22. Backups, Restores, and Deleting a Single Tenant

In shared tables, backups hold interleaved data from many tenants. If Tenant A asks to restore to yesterday, restoring the entire DB wipes out Tenant B's recent updates—completely unacceptable.

Strategies:
- **Tenant-scoped logical exports** keyed by `tenant_id` and dependencies, stored as verifiable artifacts.
- **Dedicated databases:** largely independent backup/restore, still requiring alignment with auxiliary systems.
- **Temporary point-in-time copy:** restore full DB into an isolated environment, extract the tenant's rows, and merge/reconcile safely.
- **Event log/replay:** rebuild tenant read models given sufficient retention, ordering, and schema compatibility.
- **Object storage:** restore scoped objects/prefixes with tenant metadata.
- **Search/analytics:** reindex/rebuild tenant documents without disturbing other tenants.

Every restore workflow must define **recovery target, consistency, and merge semantics**: overwrite the whole tenant? Restore only deleted rows? Use idempotency/versions to avoid clobbering newer updates? Which cross-service events need replay or compensation?

**Shared database backups do not automatically provide tenant-level restores.** That capability must be explicitly engineered, automated, and rehearsed.

### 22.1. Tenant offboarding and data deletion

When a customer leaves the platform:
1. Confirm export/retention requirements, signing authority, and closure date.
2. Freeze mutations or transition tenant state to `DEPROVISIONING`.
3. Export permitted data with metadata, schema, and version.
4. Revoke tokens, API keys, webhooks, IAM bindings, and signed URLs.
5. Delete or purge data across DBs, caches, object storage, search, queues, and derived stores per policy.
6. Handle backups under retention rules and mandatory legal retention obligations.
7. Persist audit evidence: scope, timestamps, processed systems, and open exceptions.
8. Release dedicated resources, quotas, and billing.
9. Retain a safe tenant tombstone / ID reservation to prevent ID reuse from mixing data.

Never treat `DELETE FROM tenants WHERE id=?` as complete erasure. Data can remain in object storage, events, logs, warehouses, backups, and indexes.

## 23. Tenant Provisioning and Lifecycle

A new tenant can traverse states:

~~~mermaid
flowchart LR
    A[Requested] --> B[Validated]
    B --> C[Provisioning]
    C --> D[Active]
    D --> E[Suspended]
    E --> D
    D --> F[Deprovisioning]
    E --> F
    F --> G[Deleted / Retained metadata]
~~~

### 23.1. Idempotent provisioning

Onboarding a tenant may create:
- Tenant record and placement mapping.
- Schema/DB or namespace resources.
- Credentials, keys, IAM bindings.
- Default roles, admin memberships, and quotas.
- Initial migrations and seed reference data.
- Object storage prefixes/buckets and broker namespaces.
- Dashboards, alerts, billing, and backup policies.

Any step can fail midway. Use an idempotent state machine/workflow with bounded retries, compensation, and audits. Never flip a tenant to `Active` before security boundaries and DB migrations are ready.

### 23.2. Suspended tenants

Suspending a tenant for billing or policy reasons does not mean deleting its data. Define which operations stay permitted (viewing invoices, contractual exports), block unauthorized mutations, and decide whether background jobs pause. Never enforce tenant status solely in the frontend.

## 24. Schema Migrations Across Thousands of Tenants

Shared-table models run migrations once over shared tables, carrying higher lock/blast-radius concerns. Schema-per-tenant and database-per-tenant must roll out across many namespaces/DBs.

Questions to answer:
- Can migrations run online with lock and statement timeouts?
- Which schema version is each tenant on?
- Are migrations retryable and idempotent?
- Can small and large tenants upgrade in separate batches?
- Is app code compatible with both old and new schemas during rollout windows?
- Are some tenants suspended or offline for months?
- Will code rollbacks break on migrated schemas?

Follow **expand → migrate → contract**:
1. Expand: add backward-compatible columns/tables/indexes.
2. Deploy app code supporting both old and new structures.
3. Backfill data by batch/tenant while tracking progress.
4. Switch read/write paths once data is ready.
5. Contract: drop legacy structures only when no tenant or consumer needs them.

With database-per-tenant, the control plane tracks per-tenant `schema_version` and rolls out in cohorts. Never fire thousands of concurrent DDLs if doing so saturates cluster connections, CPU, or I/O. Failed migrations need explicit retry/repair policies.

### 24.1. Avoid arbitrary schema drift

Enterprise tenants sometimes request custom fields. Creating bespoke physical schemas per tenant quickly spirals into unmanageable version fragmentation. Prefer extensible attributes, schema-validated JSON documents, plugins/feature flags, or versioned modules. Allow bespoke schemas only after pricing in upgrade, testing, and DR costs.

## 25. Migrating a Tenant from Shared to Dedicated

A tenant may outgrow a shared pool or acquire new compliance mandates, requiring live relocation without losing updates.

Conceptual steps:

1. Lock in source/target, schema version, placement revision, and access controls.
2. Provision dedicated DB/cluster, secrets, policies, monitoring, and backups.
3. Capture an initial snapshot/export of the tenant from source.
4. Sync ongoing writes via CDC/outbox or incremental replication.
5. Verify per-table row counts/checksums, versions, business relations, and offsets.
6. Temporarily gate writes or run a cutover protocol enforcing **single writer**.
7. Update tenant directory placement to the new revision safely.
8. Shift traffic; verify reads, writes, business flows, and stale caches.
9. Keep source read-only for a policy-defined rollback window.
10. Complete migration; purge legacy copies after retention and emit audits.

### 25.1. Beware of dual-write

Writing simultaneously to shared and dedicated DBs sounds simple, yet one write can succeed while the other fails; non-idempotent retries diverge datasets. Prefer CDC/change logs, transactional outboxes, sequence/version guards, and fenced cutovers. If dual-write is used, explicitly define consistency, retries, reconciliation, and ownership.

### 25.2. Tenant directory caches

After cutover, an app instance holding a cached old placement can keep writing to the shared DB. Use placement versions, cache invalidation, fencing, and writer guards to prevent split-brain. Never just lower a TTL and hope all requests switch cleanly.

## 26. Microservices Architecture and Ownership

In microservices, each service ideally owns its business data. Sharing a tenant directory must never let another service write directly to an owning service's DB merely because they share a tenant.

Example:

~~~text
Tenant API / Identity
       │
       ├── Order Service ─── Order DB (tenant isolation)
       ├── Catalog Service ─ Catalog DB (tenant isolation)
       ├── Billing Service ─ Billing DB (tenant isolation)
       └── Search / Analytics (derived tenant-scoped projections)
~~~

`order-service` can use shared tables with RLS while `billing-service` uses dedicated DBs due to risk and retention. **Not every service has to use the exact same tenant isolation model.** Choose per service's data profile and contracts, while keeping tenant identity/policies, audits, provisioning, and lifecycle consistent platform-wide.

### 26.1. Cross-service transactions

An order touches order, inventory, and billing data. Never stretch a single SQL transaction across multiple databases just to "hold tenant context." Use sagas/outboxes and idempotent operations, ensuring every step propagates trusted tenant context. A wrong `tenantId` at one step corrupts data across services, requiring correlation, audits, and end-to-end testing.

### 26.2. Tenant ownership of event schemas

Events should carry `tenantId`, `aggregateId`, `schemaVersion`, `eventId`, and producer identity; consumers validate scope. Never publish full customer profiles onto shared topics just because services need a couple of fields.

## 27. Operational Governance and Support Privileges

Boundaries must guard against operator mistakes as well:
- Support agents view tenant data strictly per assigned tickets and approved permissions.
- Admin consoles must not allow unconstrained cross-tenant queries by default.
- Break-glass access requires justification, approval/notifications, and auditing.
- DB migration accounts are separate from runtime application roles.
- Backup operators do not automatically hold decryption access to business contents.
- Tenant data exports control requester, scope, and file expiration.
- Secrets are scoped by environment, tier, and tenant with planned rotation.
- Never use production data in testing without proper governance and de-identification.

An accidental `DELETE FROM orders` on a shared table can wipe out multiple tenants. Combine DB constraints/RLS, restricted roles, change reviews, dry-runs, and backup/PITR—and add approval gates and command guards around elevated maintenance roles.

### 27.1. Tenant-scoped audit trails

Audit events should answer:
- Which principal/identity acted?
- On behalf of which tenant?
- What operation, resource, and outcome occurred?
- When, and from which workload/region?
- Were policy overrides or break-glass used?
- What data was exported, deleted, or restored?
- Does the event carry a correlation ID for investigations?

Never dump secrets or arbitrary sensitive contents into audits. Segregate audit log access from tenant data access where needed, under defined retention.

## 28. SLOs, Billing, Quotas, and Cost Attribution

Multi-tenancy requires attributing cost and performance:
- Request rates, throughput, latency, and error rates per tier/tenant where feasible.
- DB QPS, connections, storage bytes, I/O, and backup volume.
- Broker messages, queue lag, and job runtimes.
- Object storage bytes/requests and egress.
- External API usage, AI tokens, or compute seconds where relevant.
- Cache memory and hit ratios.

**Billing metrics** need durable, auditable counters; scraped Prometheus time series that can drop samples are not always suitable as billing sources of truth. Emit durable usage events / idempotent aggregations for high-precision billing.

### 28.1. SLOs by tenant tier

Enterprise tiers may guarantee lower p95 and shorter RTOs than Standard tiers. If all tenants share one unthrottled DB, big-tenant bursts breach other tiers' SLOs. Tie isolation tiers directly to capacity planning, throttling, and upgrade/migration policies.

Never assume a dedicated DB alone delivers a higher SLA: apps, DNS, IAM, networks, brokers, and external providers can still share failure domains.

## 29. Multi-Tenant Backup/DR: Regional Outages vs. Single-Tenant Incidents

Two recovery classes exist:
1. **Platform disaster:** region loss, cluster failure, compromised shared account. Recover many tenants in business priority order within RTO/RPO.
2. **Tenant-specific incident:** tenant accidentally deletes data, credential compromise, or targeted restore request. Recover that tenant without harming others.

In shared databases, single-tenant restores require isolated staging restores and extraction. In dedicated databases, restores isolate cleanly, yet must still reconcile external systems like object storage, search, and brokers. Restoring Tenant B to 10:00 while billing events ran until 10:10 requires reconciliation to prevent duplicate invoices.

### 29.1. Rehearsing restores by isolation tier

A solid DR drill proves:
- Target RTO/RPO met per tenant/tier.
- Backups decrypt and restore cleanly.
- Only target tenant data is restored.
- Other tenants on shared DBs/clusters remain untouched.
- Search, caches, files, queues, and analytics resynchronize compatibly.
- Event replays stay idempotent without duplicate side effects.
- Tenant routing and permissions work accurately post-recovery.

## 30. Threat Model: Common Data Leakage Vectors

| Leak Vector | Example | Control |
| --- | --- | --- |
| Missing tenant predicate | `SELECT * FROM orders WHERE order_id=?` | RLS, repository APIs, tests |
| Client-spoofed tenant | `X-Tenant-Id: tenant-B` | Verified membership and auth from trusted tokens |
| JOIN dropping tenant key | Order A points to Customer B | Composite FKs and query scoping |
| Uncleaned `ThreadLocal` | Worker reuses prior tenant context | `finally` cleanup, proper context propagation |
| Connection pool session leak | Leftover `search_path`/session variable for A | Transaction-local scope/resets |
| Cache key missing tenant | `product:42` shared across tenants | Canonical keys, ACLs, cache policies |
| CDN caching private responses | B's response served to A | `Cache-Control`/`Vary` and authorization |
| Wrong-scope object storage URL | Signed URL for B's invoice | Ownership checks and short-lived URLs |
| Consumer trusting forged payload tenant | Event writes cross-database | Producer auth, schemas/ACLs, authorization |
| Search index missing tenant filter | Search returns other tenant's docs | Server-enforced filters/index policies |
| Uncontrolled analytics exports | Support downloads all customers | Scoping, approvals, and audits |
| Shared backup permissions | Tenant A operator reads B's backup | IAM, encryption, and backup boundaries |
| Broken tenant migration cutover | App instances still write to old source | Placement versions and fencing |
| Over-privileged admin console | Support views all tenants by default | Least privilege, break-glass, audits |

Threat models must also address side channels such as response timings, counts, or facets revealing the existence of another tenant's records. Filtering results only after fetching/searching globally can still leak aggregate counts, autocomplete suggestions, or error differentials. Enforce tenant scope **at query time**, never solely post-fetch.

## 31. Complete Design Example: SaaS Order Management Platform

Suppose a platform serves 12,000 small tenants, 120 mid-sized tenants, and 8 enterprise tenants.

### 31.1. Tiering

**Standard:** shared PostgreSQL tables, RLS, `tenant_id` in PKs/FKs/indexes; rate limits and job quotas. **Growth:** dedicated shards or schemas/DBs when load warrants. **Enterprise:** contractually dedicated DBs/clusters, dedicated secrets/backups/retention, optional dedicated regions and KMS keys.

This setup is illustrative. Tenant count alone never dictates tiers; evaluate workload, data sensitivity, and compliance.

### 31.2. Order creation path

1. Client sends JWT identifying the user; tenant is selected in endpoint or session.
2. Gateway verifies signature/issuer/audience and forwards trusted identity.
3. `order-service` verifies active tenant membership and `orders:create`.
4. Tenant directory resolves placement and `Active` status.
5. Data layer selects DB/transaction; shared DBs set transaction-local RLS context.
6. Order persists with `tenant_id` from trusted context; composite constraints enforce relations.
7. Same transaction stores outbox event carrying `tenantId` and `aggregateId`.
8. Event relay publishes to broker under trusted producer identity.
9. Inventory worker processes within tenant scope, enforcing idempotency and quotas.
10. Response, audit, and telemetry log minimal tenant/tier/operation info.

### 31.3. Cached read path

1. Handler requires `orders:read`.
2. Cache key includes `tenantId`, `resourceId`, and version if needed.
3. On cache miss, query DB under tenant context.
4. Application checks in-tenant permissions, not just membership.
5. Private responses prevent shared CDN caching.
6. Traces/logs carry correlation IDs without embedding sensitive data.

### 31.4. When an Enterprise tenant grows 10x

Monitor per-tenant/tier SLOs, pool contention, DB I/O, queue lag, and cost. If shared pools strain, schedule migration to a dedicated DB via snapshot + CDC + fencing + placement cutover. Validate data parity and traffic, track config/digest versions, and update backups/DR.

## 32. Step-by-Step Architecture Selection Process

**Step 1 — Define the tenant model.** Who does a tenant represent, how many tenants can a user join, which permissions are global vs. tenant-scoped?

**Step 2 — Classify data and behaviors.** Which records are private, shared reference, or sensitive; is cross-tenant analytics needed; which flows need hard isolation?

**Step 3 — Quantify scale.** Current/projected tenants, data skew, top-tenant traffic, bursts, connections, growth, and backup volume.

**Step 4 — Pin down contracts.** Data residency, retention, RTO/RPO, availability, security, dedicated exports/restores.

**Step 5 — Select isolation tiers.** Shared tables/RLS, schemas, databases, clusters/accounts, or hybrid with clear upgrade paths.

**Step 6 — Design trust boundaries.** Tenant identity, membership, authorization, DB roles, routing directory, credentials/keys, and audits.

**Step 7 — Cover every data copy.** Databases, caches, messages, object storage, search, analytics, logs, backups, and customer support tooling.

**Step 8 — Automate lifecycle.** Provisioning, schema migrations, credential rotation, billing/quotas, suspension, exports, offboarding, and restores.

**Step 9 — Test failure modes.** Cross-tenant access, pooled context leaks, missing tenant predicates, hot tenants, out-of-order events, migration cutovers, and restores.

**Step 10 — Tie into operations.** Per-tier SLOs, noisy-neighbor alerts, capacity planning, compliance evidence, and drills.

## 33. Practice Exercise

A multi-store SaaS order-management company has:
- One PostgreSQL database where `orders` lacks `tenant_id` in its PK.
- An API accepting `X-Tenant-Id` from the frontend without checking membership.
- Redis keys formatted `order:{orderId}`.
- A shared Kafka topic carrying events without `tenantId`.
- Background jobs using a `ThreadLocal` tenant context with no cleanup.
- Support agents holding `SELECT` on all tables to resolve tickets.
- Large customers demanding dedicated databases and 30-minute data restores.

**Task A — Threat model:** list at least 6 data-leak or scope-violation paths categorized across API, DB, cache, event, worker, and operations.

**Task B — Schema design:** write PK/FK/indexes with `tenant_id` for `orders`/`customers`; explain the value of composite FKs and RLS.

**Task C — Auth:** describe how the backend verifies tenant membership instead of trusting arbitrary headers, including multi-tenant users.

**Task D — Isolation tiers:** propose shared-table for small tenants and dedicated DBs for large ones; list migration criteria covering load, residency, RTO/RPO, and cost.

**Task E — Copy isolation:** write Redis keys, event envelopes, object storage policies, and search filters preventing tenant mixing.

**Task F — Cutover:** describe snapshot, incremental sync, fencing, placement versioning, reconciliation, and rollback windows when moving a big tenant to a dedicated DB.

**Task G — Operations:** design quotas, alerts, support break-glass, and single-tenant restores that do not affect other tenants.

A strong solution identifies **trusted tenant identity sources**, **where boundaries are enforced**, **layers that still leak data even with split DBs**, and **how tenant migrations and restores are verified**.

## 34. Self-Check Questions

1. How does a tenant differ from a user and a workspace?
2. Why is `WHERE tenant_id = ?` in application code insufficient as the sole security boundary?
3. What differentiates shared tables, separate schemas, separate databases, and separate instances?
4. Does a separate logical DB on a shared instance guarantee CPU/I/O isolation?
5. What does PostgreSQL RLS protect, and when can roles bypass it?
6. Why is setting a tenant on a connection session without resetting dangerous?
7. Why does a valid token not justify selecting any arbitrary tenant ID?
8. When users belong to multiple tenants, how do you prevent frontend caches from flashing the previous tenant's data?
9. How can search indexes and CDNs leak data even when SQL queries are correct?
10. Why must `tenantId` in event payloads have provenance/producer checks?
11. Across which shared resources do noisy-neighbor risks appear?
12. Why should you avoid attaching unbounded tenant IDs to every Prometheus metric?
13. Why is tenant-level restore harder in shared tables?
14. Why do replication and backups not automatically yield independent single-tenant restores?
15. What causes tenant migration dual-writes to lose consistency?
16. Why do hybrid architectures need a tenant directory and placement revisions?
17. Which copies beyond the primary DB fall under data residency?
18. Under what conditions does a "dedicated database" still fail security requirements?
19. When deleting a tenant, why must caches, warehouses, object storage, events, and backups be handled?
20. When should you pick a dedicated cluster over shared tables with RLS?

## 35. Summary

**Multi-tenant architecture is the discipline of designing data, permission, and resource boundaries for multiple customers on one platform.** Shared tables optimize cost and onboarding speed while demanding strict tenant enforcement from identity, schemas, and RLS across every data copy. Schema-per-tenant and database-per-tenant improve separation while adding namespace, connection, migration, and backup management overhead. Dedicated clusters/accounts provide the strongest boundaries at higher cost and operational complexity.

No single isolation level fits every tenant. Base decisions on **data sensitivity, compliance/residency, scale, noisy neighbors, recoverability, cost, and automation maturity**. Hybrid models frequently excel when serving both thousands of small tenants and a handful of enterprise customers.

A genuinely secure system prevents not only cross-tenant `SELECT`s, but also safeguards caches, files, events, search, analytics, backups, logs, and operational support paths. Tenant IDs must originate from verified identity, flow cleanly with proper context across services, and back every access and relocation with audits, tests, and recoverability. When these foundations are built into the architecture, the platform can scale tenant counts and isolation tiers without sacrificing data consistency or security.

# Routing by Version, Region, or User Cohort

## 1. Context and Objectives

In a microservices system, a service name does not necessarily point to a single process or a single deployment cluster. The same API may run across multiple versions, multiple geographic regions, serving different user segments. **Conditional routing** decides which backend receives a request based on permitted information and system policies.

Three common questions:

1. **By version:** Can legacy clients keep using the v1 contract while newer clients move to v2?
2. **By region:** Should users in Vietnam route to the Asia cluster, while certain data is constrained to remain in another region?
3. **By user cohort:** Can only an internal group or 5% of eligible users try a new deployment before wider rollout?

Example:

~~~text
                     +-------------------------------+
Client request ----> | API Gateway / Edge Router     |
                     | authenticates & checks policy |
                     +---------------+---------------+
                                     |
                   +-----------------+------------------+
                   |                 |                  |
              /api/v1           /api/v2            By cohort
                   |                 |                  |
             orders-v1         orders-v2        stable / canary
                   |
            By allowed region
              |            |
          ap-southeast     europe
~~~

This diagram shows only **selection dimensions**. In practice, do not apply three independent rule sets sequentially without defining precedence and scope. Each request needs **a single final routing decision** that is explainable and verifiable.

Learning objectives:

- Understand the relationship among service discovery, load balancing, and rule-based routing.
- Design routing by API version, region, user cohort, and rollout percentage.
- Distinguish business policies, routing, and feature flags.
- Preserve session/cohort stability, access permissions, and data integrity.
- Build canary, rollback, and regional transition plans without corrupting transactions.
- Measure results with quality metrics rather than traffic percentages alone.

## 2. Three Layers: Service Discovery, Route Selection, and Load Balancing

Routing is not synonymous with service discovery.

| Layer | Question Answered | Example |
|---|---|---|
| **Service discovery** | Which backends exist, with what addresses and statuses? | Find currently serving endpoints of `order-service` |
| **Routing policy** | Which version/region/cohort does the request belong to? | API v2 client, EU tenant, canary cohort |
| **Load balancing** | Within the chosen backend group, which instance gets the request? | Pick a healthy instance via balancing algorithm |

A typical path:

~~~text
Request
   |
   v
Authenticate / extract trusted context
   |
   v
Apply routing rules: version + residency + cohort
   |
   v
Select logical backend pool
   |
   v
Service discovery: list of serving instances
   |
   v
Load balancing + health checks
   |
   v
Backend instance
~~~

For example, choosing the backend pool **orders-v2-eu-canary** does not mean pinning a fixed IP. The router still relies on discovery and load balancing to pick an eligible instance and avoid unhealthy ones.

**Authorization principle:** clients must never forge internal headers to bypass authorization, residency, or canary rules. Distinguish **client-requested inputs** from **authoritative system decisions**.

## 3. Data Model for a Routing Decision

To avoid ambiguous rules, explicitly define inputs and outputs.

**Inputs** may include:

- Operation: HTTP method, path, target service/API.
- Supported or requested API version.
- Authenticated caller identity and API permissions.
- System-managed tenant/account and data residency region.
- Preferred serving region, latency, and backend health.
- Cohort/experiment assignment computed via a stable algorithm.
- Feature flags, rollout state, and active operational policies.
- Request ID and trace ID for auditing the decision.

**Output** should be an explicit decision, for example:

~~~json
{
  "targetPool": "orders-v2-eu-canary",
  "apiVersion": "v2",
  "region": "eu-west",
  "cohort": "canary",
  "policyRevision": "routing-2026-11-11-01"
}
~~~

This is an illustrative record for internal logging/tracing, not data to expose to clients. A decision may also record selection reasons and fallback paths, without logging sensitive values in plaintext.

High-assurance fields such as **tenant home region** must come from a trusted policy source. IP geolocation is a convenient hint for latency, **not reliable proof of allowed data residency or user nationality**.

## 4. Routing by API Version

### 4.1. When are multiple versions needed?

Version routing is helpful when:

- Older clients cannot upgrade immediately.
- Contract changes break compatibility: changing field types, removing required fields, changing endpoint semantics.
- Two implementations must run in parallel during a migration period.
- Testing v2 with an eligible subset of clients before retiring v1.

Separate three concepts:

1. **API contract version:** data semantics, behavior, and errors clients are permitted to rely on.
2. **Application release version:** binary/container version such as `2.4.7`.
3. **Experiment/canary revision:** a slice of traffic hitting a new binary that still serves the same API contract.

Never overload a single value **v2** for all three without clarifying. A canary release of API v1 must still uphold the v1 contract regardless of the new code's deployment version.

### 4.2. Ways to represent version

**Version in path:**

~~~http
GET /api/v1/orders/123
GET /api/v2/orders/123
~~~

Pros: easy to observe and route; cacheable/protectable by path. Cons: version becomes part of the URL, requiring management of multiple paths.

**Version via header:**

~~~http
GET /api/orders/123
Accept: application/vnd.example.orders.v2+json
~~~

Or a published internal header:

~~~http
X-Api-Version: 2
~~~

Header versioning keeps URLs stable, yet requires specifying content negotiation, cache keys, and behavior when the header is missing/unsupported. **X-Api-Version** is an example contract header name, not a mandatory HTTP standard across all gateways.

**Version via host:**

~~~text
v1.api.example.com
v2.api.example.com
~~~

Easy to separate infrastructure, yet complicates DNS/TLS/certificate configs and can fragment endpoints.

No single approach is always best. Public APIs require deprecation notices, migration plans, and client compatibility. Internal RPCs can often rely on schema evolution without URL versioning for every deployment.

### 4.3. Pick version first, release second

A sound rule in principle:

~~~text
Client calls contract /api/v1
     |
Select only backends compatible with API v1
     |
Within the v1-compatible group:
    95% -> stable release
     5% -> canary release
~~~

Do not randomly send 5% of v1 requests to an implementation **that only understands v2** if the contract has breaking changes. Canarying is only safe when backends in the pool serve **the same contract requested by the client** or have a verified translation adapter.

### 4.4. Version routing example

~~~text
if request.path starts with "/api/v1/":
    pool = "orders-api-v1-compatible"
else if request.path starts with "/api/v2/":
    pool = "orders-api-v2-compatible"
else:
    return 404 or contract-defined version error
~~~

Return a clear error when a version is unsupported. Do not silently forward a v1 client to v2 if semantics differ.

## 5. Routing by Region

### 5.1. Purpose

There are several reasons to route requests to different regions:

- Reduce latency by serving from infrastructure close to users.
- Distribute load across regions.
- Satisfy **data residency** or data sovereignty policies.
- Limit blast radius of regional outages.
- Support active-active, active-passive, or disaster recovery architectures.

However, **where a request is received is not necessarily where data is stored or finally processed**. If a gateway in Singapore forwards requests to a database in Europe, latency, data permissions, and failover must be evaluated along the actual path.

### 5.2. Three regional concepts not to conflate

| Attribute | Meaning | Which decision can it inform? |
|---|---|---|
| **Client location** | Network location inferred from IP/GPS supplied by client | Hinting nearby endpoint to optimize latency |
| **Tenant/data home region** | System-managed, approved region for the data | Determining where read/write access to authoritative data is allowed |
| **Runtime healthy region** | Region currently healthy with available capacity | Choosing a compliant region with valid fallback |

A tenant whose home region is **EU** may log in from Vietnam. Routing solely by GeoIP to Asia could violate data policies if data is accessed or replicated improperly. Conversely, a system serving only public CDN content can pick the nearest region with no personal data residency concern.

### 5.3. Regional policy example

~~~text
1. Authenticate request -> tenantId
2. Read tenant.homeRegion from trusted source
3. Determine list of allowed regions for processing data
4. Inspect health, capacity, latency of allowed regions
5. Pick an allowed serving region capable of responding
6. If no allowed region is available:
      fail closed / return controlled error
      do not blindly spill over to an unapproved region
~~~

Step 2 must avoid heavy load or circular dependencies on every request: cache the tenant-region mapping with clear TTL, version, and invalidation mechanisms. An overly stale cache can misroute when a tenant migrates; update conditions and authoritative data sources must be designed explicitly.

### 5.4. GeoDNS, global load balancing, and application routing

- **GeoDNS** can return regional endpoints based on DNS resolver location/EDNS client subnet or other policies. This is usually just a network-proximity hint, not complete residency enforcement.
- **Global load balancers** pick ingress points by region, health, and capacity.
- **Application gateway/service layer** decides using tenant, identity, operation, and data rules.
- **In-region service discovery** locates serving backend instances.

One system may use all four layers. Measure the full path and prevent Gateway A from choosing EU while backend B directly calls a service in a prohibited region.

### 5.5. Data consistency across multi-region

Before routing writes to another region, clarify:

- Does each tenant have **a single write leader** or multi-primary?
- Is data replicated synchronously or asynchronously?
- Is read-after-write guaranteed when switching regions?
- During cross-region disconnect, are writes accepted in the secondary region?
- How are update conflicts detected and resolved?
- Is there write-ownership *fencing* to prevent split-brain?
- Do RPO/RTO and failover drills meet requirements?

If the data layer has a single primary in the EU, shifting write APIs to Asia does not magically enable local writes; requests may still cross regions or fail because the backend lacks authoritative data.

**Correct routing must align with correct data topology.**

## 6. Routing by User Cohort

### 6.1. When is cohort routing needed?

Cohort routing is useful when:

- Letting internal staff test a new release.
- Canary rolling out to 1%, 5%, 20% of users.
- Testing a new backend architecture with a specific customer group.
- Enabling features by tenant or subscription tier.
- Running ring rollouts: internal → beta → limited → general.
- A/B testing with clear measurement goals and valid comparison groups.

Do not interpret “5% of users” as “5% of requests” when users need a consistent experience. A single user sending multiple requests could bounce between two backends if the router splits percentages randomly per request.

### 6.2. Random weighted traffic vs. stable cohorts

**Weighted split per request:**

~~~text
Each request randomly:
95% -> stable
 5% -> canary
~~~

Suited for stateless infrastructure tests where backends share the same contract, yet **does not guarantee a user stays in one group**. The same person can hit stable on request one and canary on request two.

**Stable cohort assignment by identity:**

~~~text
cohort = hash(experimentId + stableUserId) mod 10,000

If cohort < 500:
    canary (5%)
Else:
    stable
~~~

This keeps a user in the same group provided:

- The same algorithm, encoding, namespace/salt, and inputs are used everywhere.
- The ID is stable post-authentication.
- Assignment policies are not altered mid-flight unintentionally.
- Mapping and routing logic are consistent across all gateways.
- Anonymous edge cases are defined explicitly.

5% **of eligible users** does not mean exactly 5% of traffic volume, because usage intensity varies across users.

### 6.3. Which identifier is appropriate?

| Request Type | Suggested Cohort Key | Notes |
|---|---|---|
| Logged-in user | Stable internal user ID | Do not put raw emails/PII directly into metrics |
| Multi-tenant SaaS | Tenant ID | Whole tenant should share a backend if sharing state |
| Pre-login request | Signed/gateway-managed anonymous cookie | Must handle cookie deletion, consent, and device changes |
| B2B integration | Client/application ID | Must come from authentication, never arbitrary headers |
| Background job | Job/workflow ID or tenant ID | Do not switch backends mid-steps if workflow state differs |

Choose the unit matching the **change's blast radius**. If a canary alters a tenant's data schema, splitting users within the same tenant across two backends can cause inconsistency. Splitting by **tenant** may be safer.

### 6.4. Feature flags are not entirely the same as routing

A feature flag controls behavior inside a service (e.g., enabling a new pricing algorithm), while routing selects which backend or cluster handles the request. The two can work together:

~~~text
Routing decision:
    tenant A -> orders-v2-canary pool

Internal feature decision:
    tenant A -> enable new-pricing-algorithm
~~~

When using both, avoid “two sources of truth” causing inconsistency. A new release may deploy with the flag still off. Conversely, turning on a new flag on a backend that lacks support breaks requests. Documentation should specify the compatibility matrix across releases, API versions, flags, and data schemas.

## 7. Stable Cohort Selection Algorithm — Java Example

This snippet illustrates deriving a bucket 0–9,999 from a trusted identity and rollout name. To prevent experiments from always overlapping the same users, each experiment uses a distinct namespace.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class CohortBuckets {
    private CohortBuckets() {}

    public static int bucket(String experimentId, String stableId) {
        if (experimentId == null || stableId == null
                || experimentId.isBlank() || stableId.isBlank()) {
            throw new IllegalArgumentException("Missing experiment or identity");
        }

        byte[] input = (experimentId + ":" + stableId)
            .getBytes(StandardCharsets.UTF_8);

        byte[] hash;
        try {
            hash = MessageDigest.getInstance("SHA-256").digest(input);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        long first32 = ((long) (hash[0] & 0xff) << 24)
                     | ((long) (hash[1] & 0xff) << 16)
                     | ((long) (hash[2] & 0xff) << 8)
                     |  (long) (hash[3] & 0xff);

        return (int) (first32 % 10_000L);
    }

    public static boolean isCanary(
            String experimentId, String stableId, int basisPoints) {
        if (basisPoints < 0 || basisPoints > 10_000) {
            throw new IllegalArgumentException("Expected 0..10000");
        }
        return bucket(experimentId, stableId) < basisPoints;
    }
}
~~~

Usage:

~~~java
String experiment = "orders-release-2026-11";
String tenantId = authenticatedPrincipal.tenantId();

boolean canary = CohortBuckets.isCanary(experiment, tenantId, 500);
// 500 / 10000 ~= 5% of tenant IDs in the eligible set.
~~~

**Limitations of the example:**

- SHA-256 with predictable inputs **is not an anonymization or authentication mechanism**. Do not send sensitive IDs to clients in a reversible form.
- Production systems may use a feature-flag service or HMAC with a managed key to reduce predictability of cohort assignment if security requires it.
- Modulo hashing yields near-uniform distribution, yet does not guarantee exact percentages in small user groups.
- For statistically rigorous A/B comparisons, design experiments to avoid selection bias and traffic skew.
- When ramping rollout from 5% to 10%, keeping the same namespace/bucket ensures the initial 5% stay in canary. Changing the namespace reshuffles groups.
- If a user who has already used a new schema or workflow must be rolled back, routing back to stable is only safe when **data and contracts are compatible**; do not infer safety from hashing.

## 8. A Combined Policy: version × region × cohort

A system may need all three conditions simultaneously. Precedence must be explicit and verifiable:

1. **Authentication and authorization:** extract caller, tenant, and permissions from a trusted source.
2. **API type decision:** determine the requested contract version and whether it is supported.
3. **Data constraints:** determine allowed regions for the tenant/operation.
4. **Cohort eligibility:** did the tenant opt into beta? Are device/client compatible?
5. **Stable cohort assignment:** internal/beta/canary/stable per published policy.
6. **Backend pool selection:** only among pools **matching API version, region, and cohort**.
7. **Health/capacity checks:** pick a healthy instance in the pool; apply permitted fallback.
8. **Record decision:** policy revision, pool, reason, and metrics/tracing.
9. **Execute:** forward request with security context, deadline, trace, and idempotency if applicable.

Illustrative routing table:

| API version | Tenant home region | Cohort | Backend pool |
|---|---|---|---|
| v1 | EU | Stable | orders-v1-eu |
| v1 | Asia | Stable | orders-v1-ap |
| v2 | EU | Stable | orders-v2-eu |
| v2 | EU | Canary | orders-v2-eu-canary |
| v2 | Asia | Stable | orders-v2-ap |
| v2 | Asia | Canary | orders-v2-ap-canary |

A v1 user in EU **must not** fail over to v2 Asia simply because v2 Asia is healthy. Nor may a residency-constrained tenant be moved to another region just to meet availability goals. When valid pools exhaust capacity, **fail closed or degrade per policy**; never bypass invariants on your own.

### 8.1. Simple decision flow

~~~text
request
  |
  v
authenticate()
  |
  +-- denied -> 401/403
  |
  v
version = negotiateVersion(request)
  |
  +-- unsupported -> documented version error
  |
  v
allowedRegions = policy.allowedRegions(tenant, operation)
  |
  +-- none -> deny / unavailable
  |
  v
cohort = assignment(tenantId, experimentId, eligibility)
  |
  v
candidatePools = match(version, allowedRegions, cohort)
  |
  +-- no healthy allowed pool -> configured safe fallback or error
  |
  v
select endpoint via service discovery + load balancing
~~~

Never use client-supplied internal headers to bypass authentication or eligibility steps.

## 9. HTTPRoute Example (Kubernetes Gateway API)

The following example illustrates **routing by version header** and **weighted balancing between two releases sharing the v2 contract**. This is a sketch for a Kubernetes environment with a suitable Gateway API controller; actual feature support and implementation depend on the controller/version.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-v2
  namespace: commerce
spec:
  parentRefs:
    - name: api-gateway
  hostnames:
    - api.example.internal
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
          headers:
            - name: X-Api-Version
              type: Exact
              value: "2"
      backendRefs:
        - name: orders-v2-stable
          port: 8080
          weight: 95
        - name: orders-v2-canary
          port: 8080
          weight: 5
~~~

Explanation:

- Only requests with header `X-Api-Version: 2` and matching path hit this rule.
- **95/5** are request weights to the two matching backends; not a 5% stable user cohort.
- Both backends must satisfy **the same v2 contract**. If the canary makes breaking contract changes, weighted routing like this must not be used.
- An HTTPRoute like this **does not automatically enforce** data residency, tenant authorization, or stable cohort hashing.
- The rule must sit within a complete gateway/namespace/route design, including other routes for v1 and default behavior for invalid headers.
- Timeouts, retries, TLS, authentication, telemetry, and health policies must be configured at the corresponding layers; they do not appear automatically from this YAML.
- When multiple routes match, verify controller/spec precedence rules; do not assume YAML line order acts as a security policy.

If **tenant-consistent canarying** is required, a trusted cohort decider (edge app, policy service, or consistency-aware router) must bind requests to the decided backend pool; request weighting alone in the example above is insufficient.

## 10. Service Discovery and Backend Health Status

Routing only works when pools are advertised accurately and have ready instances.

Common **discovery sources**:

- Kubernetes Services/Endpoints and internal DNS.
- Service registries or a service mesh control plane.
- Regional DNS/global load balancers.
- Platform-managed dynamic endpoint configurations.

Endpoint attributes usable in policies:

~~~yaml
service: orders
contract: v2
region: eu-west
release: canary
capacityClass: standard
readiness: ready
~~~

This is a conceptual metadata pattern, not a universal schema across every registry.

### Readiness differs from liveness

- **Liveness:** is the process running or showing signs of deadlock?
- **Readiness:** should the instance receive new requests?
- **Business dependency health:** does the instance have the required data, message broker, and load capacity to serve the operation?

An instance can be “alive” yet unready due to schema migrations, cold caches, or exhausted connection pools. Routers must avoid unready instances while avoiding overly aggressive probing that causes overload.

In multi-region setups, health checks must also examine reachability to the **authoritative data source**. An API server that is healthy yet lacks write authority in a region may not be eligible to accept write requests.

## 11. Sticky Sessions and Workflow Consistency

### 11.1. User-based stickiness

Sticky sessions store a user's routing state in a cookie, session ID, consistent hash, or assignment store. This helps keep a user's requests on one backend group, yet requires deciding:

- What creates stickiness? User ID, session, or tenant?
- How long does the group stay fixed? What happens after login/logout?
- If the backend fails, is the fallback compatible with data/session?
- Do all gateways share the same algorithm and policy revision?
- How are cookies signed/protected so users cannot pick their own group?

Avoid pinning sticky sessions to a specific pod unless truly necessary. Stickiness by **pool/cohort** is usually more flexible and still allows load balancing across healthy instances.

### 11.2. Transaction/workflow-based stickiness

An order creation request might start on a canary version, then wait for an event or callback. When the next step arrives, the system must decide whether to **keep the workflow on the same behavior** or use a newer version.

If workflow state depends on the processing version, store the **workflow version** or **policy revision** alongside the business operation rather than inferring it solely from a current user cookie. If rollout shifts mid-flight, an asynchronous callback lacking a user session must still preserve semantics.

Example:

~~~text
Order #A:
  checkoutWorkflowVersion = "v2"
  assignedRegion = "eu-west"
  operationId = "ord-A"

Later payment callback:
  lookup Order #A
  use workflow version and data ownership from state
  NOT hash anonymous caller anew
~~~

This does not mean every event must return to the exact same instance. The goal is **keeping business contracts and state consistent**, potentially across multiple equivalent instances.

## 12. Weighted Canary vs. Blue-Green and Ring Rollouts

| Strategy | Implementation | Aspects to Manage |
|---|---|---|
| **Weighted canary** | Send a small percentage of requests to the new release | Measure divergence, stickiness when needed, rollback |
| **Stable cohort** | A stable set of users/tenants uses the new release | Consistent assignment; request count ≠ user count |
| **Blue-green** | Shift most/all traffic between two environments | Data/schema compatibility, clear rollback |
| **Ring rollout** | Internal → beta → limited → general | Eligibility rules, decision gates |
| **Shadow traffic** | Copy requests to new backend without using its response | Prevent side effects and data leaks |
| **Regional rollout** | Controlled deployment region by region | Infrastructure, data, and policy differences |

Canaries need **success metrics and stop conditions**. Seeing pods healthy and not crashing is not enough.

Illustrative gates:

- Canary error rate does not exceed agreed increase threshold over stable.
- p95/p99 latency does not breach SLOs.
- No increase in data invariant violations, transaction timeouts, or transaction contention.
- No data permission, authorization, or information leak incidents.
- Sufficient traffic/data for valid comparison before increasing percentages.

Concrete thresholds must reflect baselines and product goals. For cohorts of high-value or low-volume customers, even tiny error counts matter; there is no universal “safe in all cases” 1% or 5% percentage.

## 13. Shadow Traffic Must Not Cause Side Effects

An experimentation technique is copying live requests to a new backend and comparing responses:

~~~text
Client
  |
Primary backend --------------> response used
  |
  +---- shadow copy ---------> shadow backend
                               |
                           measure/compare only
                           commit no side effects
~~~

**Risk:** shadowing a POST request can create an order, deduct stock, send emails, or charge payment a second time. Never blindly shadow write traffic hoping the new backend “just peeks”.

Controlled options:

1. Shadow only read-only operations with valid access permissions.
2. Isolate data environments so shadow cannot modify production.
3. Mock/stub third parties and block outbound side effects.
4. For sensitive data, uphold privacy and residency for the shadow destination.
5. Evaluate results by semantic equivalence rather than byte-for-byte JSON comparison when timestamps or IDs differ.

Shadow traffic does not replace real canary testing for write behavior, yet can lower risk prior to rollout.

## 14. Rollback and Data Compatibility

Routing traffic back to stable only reverses **the request path**. It does not reverse a schema migration, already-emitted messages/events, or data written by the new version.

Suppose canary begins writing `orderStatus="PENDING_REVIEW"` while stable only understands `CREATED/PAID/CANCELLED`. After rolling back the router, stable may fail to read records created by canary.

Before rollout, verify:

- Is the database schema compatible with both releases?
- Do APIs and events maintain backward/forward compatibility during overlap?
- Is **expand → migrate → contract** used to avoid immediate breaking changes?
- Can stable handle new statuses or enum values?
- Do caches/search projections use divergent schemas?
- Were events emitted that old consumers cannot parse?
- Where will in-flight workflows resume after a rollback?
- Should traffic ramp stop if the schema has crossed a **point of no rollback**?

A **safe rollback** may require disabling feature flags, blocking new data shapes, running corrective migrations, or keeping a compatibility adapter. Never claim “flipping weight from 5 to 0 means rollback succeeded”.

### 14.1. Multi-step data change rollout

Example of adding a new field:

~~~text
Phase 1:
  Both Stable and Canary understand old and new fields if present.

Phase 2:
  Canary begins writing the new field in a non-breaking way for Stable.

Phase 3:
  Monitor data and consumers; gradually expand cohort.

Phase 4:
  Remove old field only after all relevant consumers
  have migrated and the rollback window is no longer needed.
~~~

If the new field carries information only the new version understands, define an adapter or explicit state-compatibility plan before expanding.

## 15. Safe Fallback: Differences Across Version, Region, and Cohort

Not every route shares the same fallback policy.

| Cause | Potentially Appropriate Fallback | Dangerous Fallback |
|---|---|---|
| Canary has high error rate | Route cohort back to stable **if state/contract compatible** | Route back to stable when it cannot read new data |
| Instance fails | Pick another healthy instance in same pool | Switch to a breaking API version |
| Entire regional pool fails | Switch region only if residency, data, and failover policy permit | Route EU tenant to an unapproved region |
| v2 client calls unsupported version | Return contract error; require client adjustment | Silently downgrade to v1 with different semantics |
| Router cannot determine tenant | Deny or serve public operation per policy | Guess tenant from IP and grant data access |
| Cannot determine cohort | Default to stable per agreed policy | Randomly assign canary for sensitive operations |

**Fail closed** fits conditions that could breach security, authorization, or residency. For availability, use an approved degradation strategy rather than arbitrary route switching.

## 16. Security of Routing Context

Routing info can affect which backend receives data. Therefore design strict trust boundaries:

- **Identity:** derive from verified tokens or service identity, never an unverified `X-User-Id` header from the client.
- **Tenant:** derive from principal and permission maps to avoid cross-tenant access.
- **Region:** use system data residency policies; never trust GeoIP for compliance decisions.
- **Version:** clients may request an API version, yet verify it is supported and permitted.
- **Cohort:** assignment is decided by a trusted controller; never let clients self-select `X-Canary: true`.
- **Internal headers:** gateways strip forged external headers before injecting verified ones, or pass context over an authenticated/mTLS trusted channel.
- **Service authorization:** backends still enforce data-access rules; being selected by a router is not sufficient authorization for every action.
- **Audit:** record which policy selected the route and who approved policy changes.

If a canary deploys in a region where sensitive data is prohibited, sending “only a small percentage” **does not make a compliance risk small enough to be legal**.

## 17. Cookies, Caches, and Intermediate Layers

Cohort/version routing interacts with caching:

1. **Cache key:** two API versions returning different responses must not accidentally share a cached response.
2. **Header-based variation:** if responses vary by request header, configure caches/CDNs properly (such as `Vary` where meaningful in HTTP).
3. **Authorization and tenant:** never cache private responses across different users/tenants.
4. **Sticky cookies:** if using a cookie for cohort assignment, set appropriate scope, expiration, signing, and `SameSite`/`Secure`/`HttpOnly` attributes.
5. **Cache invalidation:** rollouts changing pricing algorithms or response formats may need compatible invalidation policies.
6. **Service workers / mobile clients:** older clients may retain cached responses or offline state, so version policies must account for this.

A gateway picking the right pool while an upstream CDN serves a wrong cached version still breaks the contract. Testing should cover the **end-to-end path**, not just router unit tests.

## 18. Observing and Verifying Routing

Every request should carry enough routing decision info for traceability. Illustrative attributes:

~~~text
routing.policy_revision = 2026-11-11-01
routing.contract_version = v2
routing.region = eu-west
routing.cohort = canary
routing.backend_pool = orders-v2-eu-canary
routing.fallback_reason = none
trace_id = ...
~~~

Names are internal attribute examples, not mandatory OpenTelemetry defaults.

**Mind cardinality and privacy:** avoid using detailed user IDs, emails, tenant IDs, or session IDs as high-cardinality metric labels. Use low-cardinality labels like version, region, cohort, backend pool, and policy revision appropriately; keep business IDs in protected logs/traces as needed.

Metrics worth tracking:

| Metric | Question |
|---|---|
| Request volume by version/region/cohort | How is actual traffic distributed? |
| Distinct users/tenants by cohort | Is 5% measured by users or by requests? |
| HTTP/gRPC error rate | Which backend has issues? |
| p50/p95/p99 latency by route | Which route is abnormally slow? |
| SLO burn rate | Is the rollout burning the error budget? |
| 4xx vs 5xx | Contract error or system error? |
| Fallback count/reason | Which rules trigger re-routing often? |
| Cross-region traffic | Are there unintended data paths? |
| Routing decision mismatch | Do different gateways compute different cohorts? |
| Version compatibility failures | Which clients use unsupported contracts? |
| Workflow state mismatch | Did rollback/canary break workflows? |
| Pool health/capacity | Do backends have resources as traffic grows? |

When comparing canary and stable, account for **differences in user populations**, workloads, and time windows. A cohort holding a few large tenants may show higher errors unrelated to the release; conversely, a canary limited to internal employees may not reflect production traffic.

## 19. Step-by-Step Rollout Policy

A cohort rollout may follow:

### Step 1: Describe the change

Identify service, API contract, release, data types, deployment regions, eligible audience, and observability targets. State invariants to preserve: zero lost orders, no spike in payment errors, zero tenant data leaks.

### Step 2: Verify compatibility

Run contract tests for APIs/events; check schema migrations, shared caches, sessions, workflow versions, and rollback safety. If the new backend introduces a breaking API version, keep client version negotiation separate from canary deployment.

### Step 3: Define cohorts and permissions

Choose authenticated stable user/tenant IDs, namespace, and bucketing algorithm. Document whether percentages apply to **users** or **requests**, stickiness policy, exclusion groups, and transition rules.

### Step 4: Verify regions and infrastructure

Ensure all pools have valid data residency, proper data access, health/readiness, capacity, TLS, tracing, and failover readiness. Verify routing across gateways, CDNs, service mesh, and asynchronous callbacks.

### Step 5: Test in a constrained environment

Start with an internal group or staging with suitable data. Use read-only shadowing where helpful; block unintended side effects. Never use production data outside authorized scope.

### Step 6: Ring rollout

Hypothetical example:

~~~text
Internal -> Beta tenants -> 1% -> 5% -> 20% -> 50% -> 100%
~~~

Levels are purely illustrative. Advance rings only after gathering enough data per defined gates, never automatically by timer if error rates are degrading.

### Step 7: Monitor and act

Watch latency, errors, saturation, business conversion, invalid states, cross-region access, and actual users/tenants in the cohort. Compare against matching baselines, watching for regressions and stop conditions.

### Step 8: Expand or roll back

If gates pass, raise percentages per policy. If guardrails breach, freeze rollout, roll back routing where safe, or trigger prepared data mitigations. Record decision timestamps, owners, and outcomes.

### Step 9: Clean up old policies

Once complete, remove unused rules, set deprecation deadlines for old APIs, clean up obsolete feature flags, and audit access controls. Stale policies easily create “ghost” routes causing bugs on a slice of traffic.

## 20. Practice Scenario: Orders v2 API in Two Regions

Suppose an application has:

- Orders v1 and Orders v2, both still supporting clients under their respective contracts.
- Two regions **EU** and **Asia**, each tenant having a configured home region.
- 10% of eligible tenants use Orders v2 canary in their home region; not all clients support API v2 yet.
- Legacy clients continue calling `/api/v1/orders`.
- Some ordering tasks span long workflows via Payment callbacks.

### 20.1. Design questions

1. Do you select region first or cohort first? Why must residency be treated as a hard constraint?
2. If a tenant is assigned to canary yet calls API v1, which backend should the router choose?
3. If requests for the same tenant arrive through two different Gateways, how do you keep cohort assignment consistent?
4. If the EU region goes completely down, under what conditions can EU tenant write traffic fail over to Asia?
5. If Orders v2 writes a new state that v1 cannot read, how can rollback stay safe?
6. When the Payment callback arrives minutes later, which routing info should it rely on?
7. If 10% of tenants generate 40% of traffic, is the rollout percentage wrong?
8. Define three technical SLIs, two business metrics, and three automatic rollout stop conditions.

### 20.2. One reference approach

- Authenticate tenant and determine home region first; all candidate pools must belong to allowed regions.
- API version is a contract: v1 goes only to v1-compatible pools; binary canary rollouts live inside pools sharing the same contract.
- Use stable hashing on tenant + experiment ID rather than per-request randomness when continuous state matters.
- Store workflow version or operation routing context inside business state so callbacks work properly without relying on cookies.
- Roll back canary only if stable can read/write created state; otherwise, apply compatibility steps or a data rollback path.
- If EU goes down, fail over only to an approved region with eligible data; otherwise, return a controlled error.
- Track both **distinct tenants** and **request volume**; tenant percentage does not equal request percentage.

## 21. Pitfalls to Recognize

**Mistake: “Sending 5% of requests to v2 is a 5% user canary.”** One user can bounce between stable and canary, which is especially risky for sessions and workflows. Pick the right assignment unit.

**Mistake: “Routing EU by IP is enough for residency compliance.”** IPs may not reflect tenant home region or database placement. Rely on trusted metadata and data topology.

**Mistake: “HTTPRoute already handles authorization.”** Matching paths/headers does not enforce access rights. Backends still need AuthN/AuthZ.

**Mistake: “Rollback means setting weight to 0.”** New data, emitted events, and in-flight workflows may be incompatible with the old version.

**Mistake: “API version equals image version.”** Canary releases must uphold contracts; breaking API v2 needs client version negotiation.

**Mistake: “Internal users worked fine so production is safe.”** Workloads, data, and internal user behavior differ from real customers; rollouts need representative metrics.

**Mistake: “If a region drops, shift to any healthy region.”** Never violate data, compliance, write authority, or invariants just for availability.

**Mistake: “Router picks a fixed pod for stickiness.”** Increases failure risk when that instance dies. Keep cohort/pool sticky and balance across healthy instances inside it.

**Mistake: “Letting clients send `X-Canary: true` is fine.”** Untrusted headers can bypass eligibility, reach beta releases, or hit wrong regions. Gateways must verify and sign/validate context or use a trusted channel.

## 22. Routing Policy Document Template

~~~markdown
# Routing Policy: <service name>

## Objective
- Business capability / API contract:
- Affected audience:
- Rollout / residency / latency goals:

## Inputs and Trust Levels
- Client-requested API version:
- Authenticated tenant/user ID:
- Tenant home region and authoritative data source:
- Cohort/experiment ID and eligibility:
- Backend health/capacity:
- Precedence order and policy revision:

## Decision rules
- Supported versions:
- Allowed regions:
- Cohort assignment:
- Candidate backend pools:
- Default route:
- Fallback and fail-closed conditions:

## State and consistency
- Session/workflow stickiness:
- Database ownership and write leader:
- API/event/schema compatibility:
- Cross-region data movement:
- Data rollback capability:

## Rollout
- Internal/beta/canary rings:
- Tenant/user/request percentages:
- SLIs, SLOs, and business KPIs:
- Guardrails and approvers:
- Rollback runbook:

## Operations
- Metrics, tracing, logs, and dashboards:
- Health/readiness and discovery:
- Incident response and failover:
- Review/deprecation date for rule:
~~~

This template should be version-controlled alongside policy changes. Routing configuration is **critical software**: it needs reviews, tests, and change traceability.

## 23. Pre-Production Checklist

- [ ] Distinguished contract version, release version, and experiment cohort.
- [ ] Single unambiguous precedence rule when version × region × cohort all apply.
- [ ] Only authenticated sources used for user/tenant identity.
- [ ] Region routing aligns with data permissions, ownership, and replication.
- [ ] Fail-closed behavior defined when no permitted region is available.
- [ ] Backend pools discovered dynamically and contain only ready instances.
- [ ] Sticky assignment fits user/tenant/workflow and is consistent across gateways.
- [ ] Weighted request routing is not confused with stable user cohorts.
- [ ] All canary backends serve the same API contract when splitting traffic by weight.
- [ ] Caches and CDNs cannot serve responses for the wrong version, cohort, or tenant.
- [ ] Compatibility plan exists for schemas, events, and running workflows.
- [ ] Route rollback is not treated as data rollback.
- [ ] Write traffic with side effects is never shadowed into production.
- [ ] Metrics split by region/version/cohort without creating high-cardinality labels.
- [ ] Rollout gates, guardrails, and incident procedures are verified.
- [ ] Old rules are cleaned up after migration/deprecation completes.

## 24. Key Takeaways

**Routing by version, region, or user cohort decides where a valid request is served within the constraints the system must protect.** Version routing preserves client contracts; region routing ties to latency, residency, and data ownership; cohort routing enables controlled testing and rollouts. When combining them, authenticate context, select pools in clear precedence order, load balance across healthy instances, and preserve state consistency across sessions and workflows. A successful canary is not merely shifting 5% of requests: it must preserve invariants, security, recoverability, and user experience.

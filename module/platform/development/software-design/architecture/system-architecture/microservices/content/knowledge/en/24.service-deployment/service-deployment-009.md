# Distinguishing Independent Deployment from Zero Operational Dependencies

## 1. Context: "Deployable Independently" Does Not Mean "Exists in Isolation"

In microservices architecture, a major motivation for splitting a system into services is allowing each team to develop, test, and release changes to its service without releasing the entire application simultaneously. This capability is commonly called **independent deployability**.

However, a service can be independently deployable while still calling peer services, connecting to databases, authenticating through an Identity Provider, fetching secrets, using message brokers, and relying on DNS, networking, container platforms, or ingress to serve requests. Those runtime relationships are **operational dependencies**. These two concepts lie on orthogonal design dimensions.

For example:

```text
                       [Users]
                          |
                       Gateway
                          |
                          v
                      Order API
                      /   |   \
                     /    |    \
            Inventory  Payment  PostgreSQL
                |        |
              Redis   Payment Provider
                           |
              (Shared base: DNS, TLS, IdP,
               Kubernetes, Secret Manager,
               networking, logging, monitoring)
```

Order API can build into its own Docker image, deploy through its own pipeline, and roll back independently. Yet if Order API must synchronously call Payment to complete checkout, checkout availability still depends on Payment. If PostgreSQL drops connectivity, Order API may keep running and returning `/health = 200` while order creation fails.

**Core takeaway:** "independent deployment" describes *the ability to change a version and put it into service without forcing simultaneous deployments of other components*; "zero operational dependencies" is a much stronger claim about *behavior when other components become unavailable*. In real systems, services retain many dependencies that must be actively managed.

After this lesson, you will be able to:
- Define boundaries across build, release, deploy, runtime, and failure domains.
- Explain why an independently deployable service still relies on operational dependencies.
- Classify direct, transitive, synchronous, asynchronous, data, and infrastructure dependencies.
- Design contracts and rollouts supporting mixed-version execution.
- Define graceful degradation behaviors when downstreams fail instead of assuming "every service survives on its own."
- Measure true independence using deployment, runtime, and incident-response evidence.

## 2. Key Terms to Distinguish

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Independent development** | Can Team A change feature A without editing B's codebase? | Orders updates shipping fee rules solely inside Orders' repo/module |
| **Independent build** | Can artifact A compile, test, and package separately? | `orders:bootJar` or the Orders image builds standalone |
| **Independent release** | Can a distinct version of A be published alone? | Orders `2.7.1` publishes while Payments stays at `3.4.0` |
| **Independent deployment** | Can A roll into production without deploying B simultaneously? | Orders rolls out compatibly with running Payments |
| **Independent rollback** | Can A safely revert to its prior version alone? | Orders rolls back and still reads current schemas/events |
| **Runtime dependency** | Which peers or infrastructure does A need to serve a request? | Orders calls Inventory and PostgreSQL |
| **Failure isolation** | When B fails, is A's blast radius contained? | Order history still loads while Recommendations is down |
| **Operational autonomy** | Can A be operated, observed, scaled, and recovered with clear ownership? | Orders team owns dedicated on-call, SLOs, dashboards, runbooks |

These properties **do not automatically imply one another**. A single repository holding multiple services can still support independent deployment. Conversely, separate repositories do not guarantee independent deployment if services share database tables and require lockstep releases.

Likewise, never equate *separate containers* with *real failure boundaries*: splitting an application into separate processes that all require the same database transaction or single central endpoint can still leave a severe shared point of failure.

## 3. Defining Independent Deployment Through Verifiable Behavior

A service `S` is considered reasonably independently deployable if a valid change to `S` can traverse this lifecycle:

```text
S modifies source
    |
    v
S builds + tests + publishes artifact
    |
    v
S deploys/canaries new version
    |
    v
S passes health/SLOs and stays compatible with running dependencies
    |
    v
S stabilizes or rolls back per contract
```

Throughout this cycle, peer services **are not forced** to rebuild or redeploy at the same time simply because `S` changed. Still, scheduled compatibility checks, contract updates, and planned infrastructure changes may remain necessary.

Verifiable indicators:
1. `S` has an identifiable artifact, version, and immutable image digest.
2. Pipelines target build/test/deploy specifically for `S`.
3. `S` remains compatible with currently running versions of other services, including during canary/rolling windows.
4. Database/event/API changes expand first and contract only after consumers migrate.
5. `S` can scale, restart, or roll back within bounds without breaking contracts or corrupting data state.
6. Deploying `S` has dedicated ownership, monitoring, and rollback criteria.

Merely seeing a "Deploy Orders" button in CI does not prove independence. If clicking that button feeds incompatible data to another service or requires immediate coordinated schema changes, independent deployment exists only in the CI UI, not in the architecture.

## 4. Why Do Operational Dependencies Still Exist?

Suppose each service deploys completely on its own:

```text
orders-image:v4   → deployment/orders
payments-image:v9 → deployment/payments
stock-image:v3    → deployment/inventory
```

Independent images do not erase business requirements:
- Orders needs accurate inventory to confirm purchases.
- Payments needs a payment gateway to collect funds.
- Users need an Identity Provider or token verification capability.
- Every service relies on DNS/networking to locate peers and TLS/CAs to authenticate.
- Consumers rely on brokers to receive events or alternative mechanisms to proceed.

These are **functional capability dependencies**. In sound design, every dependency has an explicit contract and expected failure modes. Services do not aim to delete all dependencies; they need to know **which ones are mandatory for which operations, when to fail fast, when to wait, and when to fall back**.

Distinguish "process is up" from "business capability is available":

```text
Order process UP        ≠ Checkout available
Readiness PASS          ≠ Payment path healthy
All pods Running        ≠ User transaction succeeds
HTTP 200 from Gateway   ≠ Order confirmed
```

A group of services can appear completely healthy at the process level while failing on a core business path.

## 5. Mapping Dependencies by Type and Criticality

| Dependency Type | Example | Impact on Failure |
| --- | --- | --- |
| **Mandatory synchronous** | Orders calls Inventory to reserve stock immediately | Requests may time out/fail; directly impacts latency |
| **Optional synchronous** | Orders calls Recommendations for extra suggestions | Can drop suggestions and still return core response |
| **Asynchronous** | Orders publishes `OrderPlaced` via broker | Backlog builds up; downstream completion delays |
| **Data** | PostgreSQL, Redis, object storage | Reads/writes blocked or degraded |
| **Identity and security** | IdP, token introspection, CA, secrets | Logins or connections fail; policy must be explicit |
| **Control plane** | Kubernetes API, service mesh control plane | Deploys/scaling/cert renewal stall; data plane may keep serving briefly |
| **Network/discovery** | DNS, ingress, load balancers, service discovery | Unreachable endpoints or misrouting |
| **Shared resources** | Database clusters, node pools, message brokers | Load from one tenant/service degrades peers |
| **External partners** | Payment gateways, shipping providers | Business state enters pending, failed, or awaits reconciliation |
| **People/processes** | Contract approvals, on-call, release windows | Lead time or recovery slows down |

**Mandatory vs. optional** is not a fixed property of an entire service. Inventory may be mandatory for "confirm purchase" yet optional when viewing an already finalized invoice. Classify dependencies per **operation** and service-quality tier.

A dependency map should express:

```text
Operation: POST /checkout
  -> Inventory.reserve    REQUIRED, synchronous
  -> Payment.authorize    REQUIRED, synchronous or stateful async
  -> EmailNotification    OPTIONAL, asynchronous
  -> Analytics.track      OPTIONAL, asynchronous

Operation: GET /orders/{id}
  -> Orders database      REQUIRED
  -> Recommendations      NOT REQUIRED
  -> Payment              NOT REQUIRED if status already persisted properly
```

Explicit classification prevents an optional downstream from becoming a single point of failure for the entire service.

## 6. Direct and Transitive Dependencies

In distributed systems, the Orders team may know Orders calls Payments, unaware that Payments calls Risk Service and an external processor:

```text
Checkout → Orders → Payments → Risk
                           |
                           +→ External Processor
```

If Risk fails, Payment times out; Orders times out; Checkout fails. This is a **transitive dependency**. Upstream blast radius can exceed what direct call graphs suggest.

When mapping dependencies:
1. Capture real service-to-service edges from live traces/traffic, not just source code or configs.
2. Tag operations and explain why each edge is mandatory or optional.
3. Record sync/async mode, timeouts, retries, deadlines, and circuit breakers.
4. Record owners, SLOs, and endpoint/topic change/deprecation policies.
5. Document data stores, access permissions, and shared infrastructure.
6. Highlight **shared failure domains**: distinct services sharing a cluster, availability zone, node pool, broker, or secret issuer.

Keep topology maps updated from telemetry and service catalogs. A dependency deleted from main handlers may still lurk inside scheduled jobs or error-recovery paths.

## 7. Impact on End-to-End Business Availability

Suppose a request requires three sequential services, assuming independent availability probabilities of 99.9% each over the same window. The chance all three are up simultaneously is:

```text
P(success) = 0.999 × 0.999 × 0.999
           ≈ 0.997003 = 99.7003%
```

This illustrates multiplication **only under independence**; in reality, correlated faults (DNS, networking, identity, cloud regions) invalidate strict independence. Request completion also depends on latency, retries, fallbacks, transaction design, and success definitions.

The key takeaway is not the exact number, but the principle: **a synchronous user journey requiring multiple mandatory components can have lower availability than any individual component**.

If Recommendations is optional and fails, product pages still load. Yet if Checkout requires both inventory and payment, a failure in either fails checkout or shifts it into a pending state.

Therefore, define SLOs for **user journeys** (order creation, payment completion, order status lookup) alongside per-service SLOs.

## 8. Version Compatibility Is a Prerequisite for Independent Deployment

When Orders deploys a new version, peer versions stay running for hours or days:

```text
Time T0:
  Orders v1 → Inventory v1 → Payment v1

Time T1:
  Orders v2 → Inventory v1 → Payment v1

Time T2:
  Orders v2 → Inventory v2 → Payment v1

Time T3:
  Orders v2 → Inventory v2 → Payment v2
```

If Orders v2 works only with Inventory v2, users suffer errors at T1. "Upgrade every service together" destroys independence and makes partial rollbacks risky.

A **compatibility matrix** specifies:

| Consumer | Provider | Required Behavior |
| --- | --- | --- |
| Orders v1 | Inventory v1 | Currently supported |
| Orders v2 | Inventory v1 | Must work during migration if Orders can deploy first |
| Orders v1 | Inventory v2 | Must work if provider deploys first |
| Orders v2 | Inventory v2 | Target behavior |

You do not need to support every historical version forever. Establish a **support window** policy: which versions coexist, which contracts enter deprecation, and when fields/endpoints can safely be removed.

### Example HTTP Response Evolution

Inventory v1 returns:

```json
{
  "sku": "SKU-42",
  "available": 10
}
```

Inventory v2 wants to add `reserved`:

```json
{
  "sku": "SKU-42",
  "available": 10,
  "reserved": 3
}
```

Adding optional fields is generally safer than changing `available`'s type or dropping existing fields, though you must check consumer deserialization policies. Consumers configured to reject unknown properties break even on additive fields.

To preserve independent deployment, contract tests must guard **all currently supported consumer versions**, not just HEAD in Git.

## 9. Expand–Migrate–Contract for APIs and Events

Safe contract evolution workflow:

1. **Expand:** provider supports the new format/semantics while preserving the old format.
2. **Verify:** consumer/provider contract tests confirm expected coexisting combinations pass.
3. **Migrate consumers:** deploy updated consumers capable of using new features while tolerating old data during transition.
4. **Switch producer:** start emitting new formats/values once required consumers are ready.
5. **Observe:** track legacy path usage and check broker backlogs/retained messages.
6. **Contract:** drop old fields/endpoints/schemas once zero consumers rely on them and retention windows clear.

For example, Payments adds `PENDING_REVIEW` to an event enum. Until Orders recognizes it, the producer should not emit it broadly right upon code merge. Deploy consumers supporting the new state first, then enable emission via a feature flag with an explicit owner and sunset date.

```text
Provider supports OLD + NEW
        |
        v
Consumers updated to parse NEW
        |
        v
Producer starts emitting NEW
        |
        v
Historical messages / old deployments drained
        |
        v
Provider stops supporting OLD
```

Each phase is a separate change with clear promotion and rollback criteria. **A single code commit does not switch deployed versions everywhere simultaneously.**

## 10. Data Dependencies: Owning a Database Does Not Mean Needing No Data from Elsewhere

A core microservices principle is **data ownership**: preventing other services from reading or writing internal schemas directly. Still, when Orders needs payment status from Payments, Orders has a business dependency on Payments' data.

Integration patterns:
- Synchronous API: Orders queries Payment on demand; data is fresh, yet availability and latency coupling increase.
- Asynchronous events: Payments emits `PaymentAuthorized`, Orders maintains a local projection; reduces synchronous coupling while accepting eventual consistency.
- Query models/read projections: maintain read views from contracted events or change feeds.
- Workflows/Sagas: coordinate distributed steps via state transitions and compensations instead of spanning distributed ACID locks.

**Avoid shared database tables acting as hidden APIs.** When Orders and Payments query the same table directly, schema edits force lockstep releases and turn independent deployment into an illusion. Service-owned data does not always require separate physical DB servers, yet schema ownership and read/write boundaries must be strictly enforced.

### Schema Migrations Must Support Older Versions

Suppose Orders v2 renames `customer_name` to `buyer_display_name`:

```text
Release A: add buyer_display_name (nullable or safe default)
Release B: app writes both or provides a compatibility layer
Release C: backfill and deploy new readers
Release D: confirm zero consumers still read customer_name
Release E: drop old column in a separate change
```

Exact ordering and dual-write mechanics depend on schema constraints, transactions, data size, and migration tooling. Never drop an old column in the same release as new code while v1 instances remain running or v1 rollback stays open.

Likewise, backward-incompatible data migrations can render **independent artifact rollback** unsafe. Thus independent deployment always encompasses data lifecycles.

## 11. Asynchronous Dependencies Are Still Dependencies

Replacing synchronous HTTP with Kafka or RabbitMQ does not eliminate dependency; it alters its shape and timing.

```text
Order Service  --->  Broker  --->  Payment Consumer
      |                             |
      v                             v
  Save order                 Process payment
      |
      v
Status PENDING, later CONFIRMED/FAILED
```

When Payment Consumer fails:
- Order API may still accept requests and return `PENDING` per contract.
- Broker backlogs climb and business completion slows down.
- Users cannot yet treat the order as paid.
- On recovery, consumers may receive duplicate redeliveries.
- If retention fills/expires or DLQs go unhandled, business progress can stall or drop.

Thus "asynchronous decoupling" mainly means **temporal decoupling on the request path**, not immunity from business outcomes.

Safe async operation requires:
1. Durable messaging, acknowledgements, and adequate retention.
2. Transactional outboxes or equivalents to keep DB writes and event emissions consistent.
3. Idempotent consumers, operation IDs, and duplicate handling.
4. Bounded retries, backoff, and dead-letter handling.
5. Monitoring backlogs, consumer lag, message age, and workflow completion times.
6. Reconciliation for overdue pending states.
7. Contract/versioning for historical events and older consumers.

A service can deploy on its own while still depending on brokers, consumers, and async pipelines to fulfill business obligations.

## 12. Separating "Hard" and "Soft" Dependencies per Operation

A **hard dependency** is mandatory to complete an operation per its contract. A **soft dependency** can fail while the operation still delivers an acceptable outcome.

Example order-view API:

```text
GET /orders/83
   |
   +-- Orders DB: REQUIRED
   |
   +-- Customer Profile service: OPTIONAL if permitted snapshot exists
   |
   +-- Recommendations: OPTIONAL
   |
   +-- Audit: logging policy may be mandatory for sensitive actions
```

Intentional degradation behaviors:
- Recommendations fails → omit recommendations, return order details.
- Profile is slow → display cached customer name stored on the order if contract permits.
- Orders DB fails → cannot serve accurate order unless a valid cache policy covers it.
- IdP unreachable → JWTs can still validate locally using cached public keys, provided revocation and token expiration rules remain respected.
- Payment times out → never falsely report "failed, not charged"; enter `PENDING_RECONCILIATION` and query actual status.

Never fall back by **presenting fabricated data as real**. Unknown stock cannot safely default to "in stock" if checkout proceeds to charge and oversell.

Decision matrices must align with SLOs and business invariants, not just HTTP status codes.

## 13. Preventing Cascading Failures: Timeouts, Retry Budgets, Circuit Breakers, and Bulkheads

One slow runtime dependency can trigger cascading outages if upstreams wait indefinitely or nest retries.

```text
Payment slows down
    |
    v
Checkout times out / retries
    |
    v
Payment receives even higher load
    |
    v
Thread/connection pools exhaust
    |
    v
Orders and Gateway slow down too
```

Core protections:

| Mechanism | Problem Solved |
| --- | --- |
| Per-call timeout | Avoid waiting too long on one downstream |
| End-to-end deadline | Prevent layers from resetting timers and doing useless expired work |
| Bounded retries + jitter | Retry only transient faults with spread delays |
| Retry budget | Cap total extra traffic generated by retries |
| Circuit breaker | Fail fast on degraded dependencies and probe recovery carefully |
| Bulkhead / concurrency cap | Prevent one slow dependency from starving all threads/connections |
| Load shedding | Reject excess load early instead of queueing unboundedly |
| Idempotency | Ensure repeated requests never duplicate business side effects |
| Contracted cache/fallback | Preserve partial capability when dependencies degrade |

In a `Gateway → Orders → Payments` chain, if every layer retries up to 3 attempts, one failing user request can generate `3 × 3 × 3 = 27` calls at the leaf under nested retries. Assign clear retry ownership, max attempts, budgets, and deadlines—never blindly stack default retries across gateways, SDKs, and services.

When a dependency is mandatory, these safeguards do not turn it optional; they keep **failure blast radius and resource burn** bounded.

## 14. Shared Infrastructure Dependencies and Failure Domains

Independently deployed services often share:
- Kubernetes clusters, node pools, availability zones, or regions.
- DNS resolvers, service discovery, ingress, API Gateways.
- Service mesh control planes, certificate authorities, trust bundles.
- Identity Providers, token verifiers, Secret Managers.
- Database/broker clusters, connection gateways, NAT or egress proxies.
- Object storage, artifact registries, or orchestration configs.
- Monitoring/alerting and incident communication platforms.

For instance, Payments and Orders run as separate Deployments on the same node pool. If the node pool runs out of capacity, both lose serving capacity. Separate deployments do not create **resource isolation** unless CPU/memory, connection limits, and shared quotas are explicitly bounded.

Control plane outages do not always halt the data plane immediately. Some workloads keep serving requests with cached configs when the Kubernetes API blips, though deploys, scaling, and certificate renewals stall. Actual behavior depends on your stack and configuration—test and document it.

A failure-domain map should link:
- Service → compute cluster/node pool/region.
- Service → network/DNS/ingress.
- Service → database/broker/secret issuer.
- Critical user journey → mandatory dependency set.
- On-call owner and runbook for every shared component.

**Separate boxes on a logical diagram do not guarantee physically isolated failure domains.**

## 15. Security Also Establishes Operational Dependency Boundaries

A service may require:
- Valid access tokens for incoming API calls.
- mTLS certificates to call downstreams.
- IAM roles to fetch secrets or connect to databases.
- Updated key rotations/JWKS from the identity system.
- Network policies permitting valid service-to-service routes.

If certificates expire, running images stop communicating. If an IdP rotates signing keys before resource servers refresh public keys, requests fail with mass 401s. If Secret Manager is temporarily down when an instance restarts, new instances fail to boot even while existing ones keep serving.

Rules:
1. Each service needs a dedicated **workload identity** with least privilege.
2. Distinguish workload identity from end-user permissions.
3. Every resource service must still validate and authorize by audience, scope, and tenant/resource.
4. Plan cert/secret rotations with overlap windows or controlled cutovers.
5. Maintain runbooks covering unavailable issuers, CAs, secret stores, or policy engines.
6. Never "fix" dependency incidents by disabling TLS verification or authorization checks.

Operational autonomy includes managing and recovering security dependencies—never bypassing them.

## 16. Independent Deployment Still Requires Coordinated Contract Releases

"No simultaneous deployment required" does not mean "no communication across teams."

A change in Orders may require:
- Agreeing on a new Payment API version.
- Provider supporting both old and new contracts temporarily.
- Publishing versioned client SDKs.
- Consumers deploying in safe order.
- Teams knowing when legacy paths can safely retire.
- Cross-service integration tests or synthetic journeys confirming end-to-end compatibility.

Example coordinated release:

```text
Change: Payment adds response field authorizationRef

1) Payment expands response while retaining legacy fields
2) Provider contract verification PASSES
3) Orders deploys code capable of reading authorizationRef
4) Orders begins using the new field once safely adopted
5) Monitor errors and active consumer versions
6) Remove legacy compatibility path after migration completes
```

Each step deploys independently, yet the **release roadmap** remains cross-team work. Proactive coordination is precisely what preserves deploy-time independence.

If teams must deploy together every week just to change DTOs or shared database tables, investigate that coupling—it is a design smell, not an unavoidable price of microservices.

## 17. Deployment-Time and Pipeline Dependencies

Even with isolated CI/CD pipelines, deployments can be blocked by shared infrastructure:
- Container registry unreachable.
- Build runners or artifact signing services down.
- Shared Helm charts or GitOps controllers broken.
- Namespace quotas blocking new Pods.
- Incomplete schema migration jobs.
- Feature flag services or config stores missing expected versions.
- Admission webhooks rejecting manifests after policy updates.

These are **deployment-time dependencies**—distinct from **request-time dependencies**, yet equally capable of halting releases.

Strong pipelines should:
- Build immutable artifacts with provenance.
- Validate contract/migration compatibility pre-deploy.
- Use canary/rolling rollouts and business-aware readiness.
- Enforce timeout/rollback gates when infrastructure stalls.
- Avoid rebuilding every service when only one changed unless dependency graphs demand it.
- Never declare "deploy succeeded" merely because a controller accepted manifests; verify rollout progression and live health signals.
- Audit service versions, image digests, config versions, and database schema states.

Independent deployment means **not forcing peer services to deploy at the same time**; it does not skip infrastructure readiness or pre-release safety checks.

## 18. Readiness, Liveness, and Business Health

Services must separate three signal levels:

**Liveness:** is the process healthy or stuck requiring a restart? Never tie liveness deeply to all downstreams, or a minor outage triggers fleet-wide restart loops.

**Readiness:** can the instance safely receive new requests? If core capabilities are completely broken, readiness may reflect that—yet forcing every optional dependency into readiness pulls all healthy instances out of load balancers whenever a secondary service blips.

**Business/SLI health:** do user journeys complete within expected latency and correctness bounds? Measure per operation: checkout, order view, refunds, history lookup.

Example:

```text
GET /actuator/health/liveness  → process alive
GET /actuator/health/readiness → instance ready for traffic
Synthetic checkout journey     → controlled business-integration check
```

These paths follow common Spring Boot Actuator conventions when configured; actual mappings may vary. Never trigger real charges or heavy side effects inside continuously polled health probes.

Track business SLOs separately from Pod `Running`/`Ready` states.

## 19. An Operational Dependency Matrix

Example ownership table for Order Service:

| Operation | Dependency | Mandatory? | Timeout/Failure Behavior | Owner |
| --- | --- | --- | --- | --- |
| `POST /orders` | Orders DB | Yes | Controlled failure; never confirm fake orders | Orders |
| `POST /checkout` | Inventory reserve | Yes | Enforce deadline; report inability to confirm on stockout/unknown | Inventory |
| `POST /checkout` | Payment authorization | Conditional per contract | Enter pending/reconcile on indeterminate outcomes | Payments |
| `GET /orders/{id}` | Orders DB | Yes | Return semantically accurate error | Orders |
| `GET /orders/{id}` | Recommendations | No | Omit recommendations, keep order details | Recommendations |
| `OrderPlaced` publish | Broker | Workflow-dependent | Durable outbox or pending/error per design | Platform/Orders |
| Service startup | Secret Manager | Per provisioning design | Halt startup, bounded retry, or use valid cached creds per policy | Platform |
| All authenticated calls | Token validation | Yes | Fail closed per policy; separate cached JWKS from issuer outage | Identity |

Optional extra columns: SLOs, contract versions, retry budgets, circuit breaker thresholds, trace/metric links, rollback plans, criticality, and escalation paths.

Keep this matrix living: real distributed traces and dependency registries routinely uncover calls omitted from design docs.

## 20. Typical Incidents: Independently Deployed, Yet Operations Still Break

### Scenario A — Payments Time Out During Checkout

Orders and Payments run separate pipelines. An external payment gateway slows down; Orders retries three times; Gateway retries too. Under load spikes, Orders' connection pools exhaust.

**Lesson:** deployment autonomy does not prevent cascading failures. Enforce end-to-end deadlines, bounded retries, breakers, backpressure, and business handling for indeterminate states. Isolating resource pools/operations lets read-only Order functions like history lookup stay online.

### Scenario B — Producer Changes Event Enum

Inventory v2 emits `StockStatus=RESERVED_PENDING`, while Orders v1 understands only `AVAILABLE` and `OUT_OF_STOCK`. Both deploy independently, yet Orders consumers crash parsing the new event.

**Lesson:** event schemas and semantics require compatibility tests, unknown-enum handling policies, and ordered producer/consumer rollouts.

### Scenario C — Shared DB Migration

Orders v2 drops column `status_code` while Orders v1 still reads it during a canary rollout. Old Pods throw SQL errors.

**Lesson:** database schemas have versioned lifecycles. Expand/contract enables mixed versions, independent deployment, and safe rollbacks.

### Scenario D — Control Plane Fails

Payments cannot deploy because the GitOps controller is unavailable, yet Payments v1 keeps serving normally. Orders needs a hotfix whose shared chart depends on that same controller.

**Lesson:** separate runtime availability of running versions from the ability to deploy new ones. Each dependency class needs its own runbook.

### Scenario E — Shared Resource Saturation

Orders and Reports share one DB cluster. A massive reporting query exhausts connection limits, blocking Orders from creating orders despite zero direct traffic to Reports.

**Lesson:** indirect dependencies through shared resources require quotas, isolated pools, workload isolation, and capacity governance.

### Scenario F — IdP/JWKS Rotation

The Identity Provider signs tokens with a new key before APIs refresh their key sets. Gateways and services return mass 401s.

**Lesson:** secret/key/certificate distribution is a chain-wide operational dependency requiring overlapping rotations and testing.

## 21. Testing Independent Deployment vs. Testing Operational Dependencies

These two properties require distinct verification suites.

### 21.1 Testing Independent Deployability

- Build, test, package one service, and publish its standalone image digest.
- Deploy Orders v2 while keeping Payments/Inventory on current versions.
- Run consumer/provider contract tests across coexisting old and new versions.
- Canary 10% traffic, watch errors, then ramp (percentage is illustrative).
- Roll back Orders to v1 after v2 wrote rows; verify readability and state consistency.
- Verify phased schema migrations with zero breaking changes at deploy time.
- Confirm no hidden pipeline triggers bulk redeployments of unrelated services.

### 21.2 Testing Operational Dependencies

- Disable or slow an optional dependency: do responses still carry core data?
- Disable a mandatory downstream: do deadlines, status codes, and retry budgets hold?
- Inject temporary DNS or network loss: do clients fail cleanly without reconnect storms?
- Pause the broker: how do outboxes/backlogs, pending states, and reconciliation behave?
- Drop DB connectivity in a controlled test: verify pools, circuit breakers, and saturation.
- Rotate certificates, secrets, and JWKS while old and new Pods coexist.
- Fail an availability zone/node pool where permitted to test shared failure domains.
- Spike load on a co-tenant sharing infrastructure to measure real isolation.

Fault tests must run only in authorized environments with explicit blast-radius bounds. To avoid flaky async assertions, poll with deadlines rather than fixed sleeps.

**A test proving "Orders deploys cleanly" does not prove "Orders still handles checkout when Payment fails."** State the objective of each test before running it.

## 22. Designing Observability Around User Journeys and Dependencies

Key metrics to track:

| Metric | Meaning |
| --- | --- |
| `service_deployment_version` or image digest | Identifies running code per service |
| `deployment_success_rate` | Tracks standalone rollout reliability |
| `request_success_rate` by operation | Measures core capability health |
| `request_duration_seconds` (p95/p99) | Tracks user and dependency latency |
| `downstream_error_rate` by dependency | Pinpoints failure sources |
| `retry_attempts_total` | Catches load amplification |
| `circuit_breaker_state` | Shows tripped dependencies |
| `connection_pool_pending` | Surfaces resource contention |
| `queue_lag` and `oldest_message_age` | Gauges async backlogs |
| `business_workflow_pending_age` | Catches stalled long-pending transactions |
| `deployment_rollback_count` | Tracks post-release recovery frequency |
| `contract_compatibility_failures` | Detects contract breaks pre/post-deploy |

Never infer business availability solely from process uptime. For checkout, define SLIs measuring transactions completing—or entering contracted valid states—within explicit time bounds. Lingering pending transactions should not count as final success when users expect completed payments.

Distributed traces should connect `Gateway → Orders → Payments → provider` with outcomes, deadlines, and correlation IDs. Log enough context to debug without writing bearer tokens, payment credentials, or unnecessary PII into spans.

### Two Distinct Questions When Reading Dashboards

1. **Release question:** can a new Orders version roll out and roll back without forcing simultaneous deployments elsewhere?
2. **Runtime question:** when Payment or a shared dependency degrades, which Orders capabilities remain available, at what quality, and for how long?

Both require separate measurements yet belong together in reliability reviews.

## 23. Operational Ownership and On-Call

Having a dedicated service owner does not mean that owner can resolve every incident alone. When checkout breaks:
- Orders team verifies requests, timeouts, and idempotency.
- Payments team checks consumers, providers, and indeterminate transactions.
- Platform team handles DNS, brokers, ingress, TLS, or clusters.
- Security/Identity owners verify credentials, policies, and tokens.
- SRE/Incident commanders coordinate multi-service outages.

Define **service ownership** alongside **incident coordination**:

```text
Order Service owner:
  API contract, business logic, DB, deploys, dashboards, runbooks

Payment Service owner:
  payment contract, external provider integration, reconciliation

Platform owner:
  shared networking, brokers, cert infrastructure, CI/CD, observability

Incident response:
  incident lead + affected service owners + shared dependency owners
```

Any critical dependency lacking an owner/on-call rotation poses major risk regardless of how independently services deploy. Runbooks should document:
- How to distinguish internal service bugs from dependency faults.
- How to shed traffic or tune breakers, retries, and feature flags temporarily.
- How to safely roll back when data/events have mutated.
- How to verify recovery and drain backlogs/pending workflows.
- Owning teams and escalation paths for each dependency.

## 24. Anti-Patterns to Recognize

**"Each service has its own repo and pipeline, so there's zero coupling."** Coupling hides in APIs, schemas, shared DBs, synchronous calls, and operations.

**"Every service returns health 200, so checkout is healthy."** Process health never replaces user-journey verification.

**"Using an event bus eliminates dependencies."** Brokers, schemas, consumers, and backlogs simply become different dependencies to manage.

**"For stability, release every service at the exact same version."** While simple early on, locking into coordinated releases forfeits independent deployability. Transition toward contract/versioned rollouts instead.

**"Just add retries and downstreams will recover."** Unbounded retries amplify outages into cascading collapses.

**"With a circuit breaker, we can do without Payment."** Breakers fail fast; they do not fulfill mandatory payment business logic.

**"Rolling back the image reverts the migration."** Data schemas, emitted events, and committed transactions do not follow image rollbacks automatically.

**"A service has zero dependencies on peers because it only reads the shared database."** Shared DBs create the tightest coupling—far harder to version independently than explicit APIs.

**"Zero dependencies is the ideal goal."** In real systems, the true goal is **contracted, measurable, isolated dependencies with clear recovery paths**.

## 25. Architecture Decision Checklist per Dependency

Whenever adding a call from service A to B, answer in order:

1. **Must B be called synchronously on the request path?** If not, consider events/queues or local projections.
2. **Does B supply critical truth or decorative enrichment?** Classify hard vs. soft dependency per operation.
3. **Can a cache/snapshot suffice?** Evaluate acceptable staleness, permissions, and correctness.
4. **If B times out, what is the business outcome?** Fail, pending, compensation, or bounded fallback?
5. **What are the deadlines and retry budgets?** Prevent nested retries and bound total chain latency.
6. **Can B evolve its contract independently?** Agree on versioning and contract tests.
7. **Who owns which data?** Prevent shared DBs or hidden distributed transactions.
8. **Who owns incidents and SLOs?** Assign owners and runbooks.
9. **Does shared infrastructure cause A and B to fail together?** Map failure domains.
10. **Can A deploy and roll back independently?** Verify mixed-version runtime behavior.

If questions 4 or 6 have no answers, splitting A and B into two deployments has not yet delivered true reliability or release autonomy.

## 26. Practice Exercises

### Exercise 1 — Boundary Classification

An app places Orders, Payments, and Inventory in three separate containers, all reading/writing the same `orders` table. Each deploys via its own CI pipeline. Classify independent build, deployment, rollback, and runtime/data dependencies, and explain why schema edits can force simultaneous rollouts.

### Exercise 2 — Hard/Soft Dependency Map

Trace request paths for `GET /orders/{id}` and `POST /checkout`. Label mandatory vs. fallback-capable dependencies, and propose exact responses when Recommendations, Inventory, or Payment fail.

### Exercise 3 — Mixed-Version Rollout

Inventory v2 adds status `RESERVED_PENDING`, which Orders v1 does not recognize. Sequence consumer, provider, contract-test, feature-flag, and rollback steps so Inventory v2 deploys independently while still serving Orders v1.

### Exercise 4 — Illustrative Availability Math

Three mandatory downstreams have availabilities of 99.95%, 99.9%, and 99.8%. Assuming strict independence for this exercise, compute theoretical availability of a synchronous path needing all three. Explain why shared faults or caching keep this formula from fully capturing real behavior.

### Exercise 5 — Failure Handling Design

A payment provider times out after recording a transaction; Orders receives no response. Design operation IDs, pending/reconciliation states, idempotency, and deadlines. Explain why you cannot default to "treat as failed and retry with a fresh charge request."

### Exercise 6 — Independent Deploy Blocked by Platform

A cluster cannot schedule new Pods due to a broken admission webhook while running Pods keep serving. Distinguish deployment-time from runtime dependencies; propose monitoring, runbooks, and recovery verification criteria.

### Exercise 7 — Resilience Testing

Use a test environment to simulate a 10-minute broker outage. Specify backlog, outbox, consumer idempotency, retention, message age, and which business states still count as successful, contrasting this with a basic image-deploy test.

### Exercise 8 — Dashboard Design

List at least four SLIs for Order Service and three SLIs for the checkout user journey. Map each SLI to its telemetry source, owner, and automated or operational response upon threshold breach.

## 27. Key Takeaways

- **Independent deployment means upgrading one service without forcing peer services to deploy at the exact same time.**
- **Operational dependencies span functionality, data, infrastructure, and people at runtime; separate images, repos, or pipelines do not erase them.**
- **Independent deployment requires temporal compatibility**, because rolling/canary rollouts naturally produce mixed-version overlap windows.
- **Almost no real system has "zero dependencies."** Know which dependencies are mandatory per operation and define acceptable failure modes.
- **Event-driven messaging reduces temporal coupling**, yet still creates dependencies on brokers, backlogs, schemas, and consumers.
- **Shared databases, shared resources, and common infrastructure** introduce shared failure domains despite separate packaging.
- **Timeouts, retry budgets, breakers, bulkheads, idempotency, and recovery** contain error amplification without replacing core business logic.
- **Verify deployment autonomy and runtime resilience with distinct test suites**, and track user-journey SLOs.
- **Ownership and incident coordination** must be explicit: independent releases do not mean each team can fix every cascading dependency alone.

Strong microservices architecture **empowers each service to evolve at its own pace** while **explicitly acknowledging and governing remaining dependencies** through contracts, compatibility, fault isolation, observability, and operational discipline.

### Further Reading

- Martin Fowler — Microservices: https://martinfowler.com/articles/microservices.html
- Martin Fowler — Microservice Prerequisites: https://martinfowler.com/bliki/MicroservicePrerequisites.html
- Google SRE Book — Addressing Cascading Failures: https://sre.google/sre-book/addressing-cascading-failures/
- Google SRE Workbook — Implementing SLOs: https://sre.google/workbook/implementing-slos/
- Microsoft Azure Architecture Center — Microservices Architecture Style: https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/microservices
- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- OpenTelemetry — Distributed Traces: https://opentelemetry.io/docs/concepts/signals/traces/

Formulas, availability figures, service versions, and rollout workflows in this lesson are illustrative examples. Real behavior must always be verified against the contracts, infrastructure, and SLOs of your operating system.

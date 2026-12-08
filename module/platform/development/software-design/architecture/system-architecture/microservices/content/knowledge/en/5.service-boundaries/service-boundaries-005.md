# Identifying Deployment Dependencies and Lockstep Releases

In a microservices architecture, splitting a system into multiple applications, repositories, or containers does not guarantee that services can be **deployed and released independently**. If a small change in one service forces several other services to edit code, run migrations, or go to production at the same time, the system still suffers from **lockstep release dependencies**. This is an important signal to re-examine service boundaries and integration contract design.

This lesson guides you through identifying deployment dependencies, distinguishing runtime dependencies from release dependencies, tracing technical and business root causes, and designing safe upgrade paths. The running example is an e-commerce system comprising Catalog, Pricing, Ordering, Inventory, and Payments.

## 1. Understanding the Core Concepts

**Deployment**: placing a software version, configuration, database schema, or infrastructure onto an environment. Deployment can happen without users seeing the new feature—for example, when the feature remains disabled behind a feature flag.

**Release**: enabling users or other systems to actually use the new behavior. A release can happen after deployment via configuration, a feature flag, or routing changes.

**Independent deployability**: a service can receive a new build, operate safely alongside running versions of its consumers/providers, and roll back or roll forward **without forcing** unrelated services to deploy simultaneously.

**Deployment dependency**: a condition where rolling out version A into an environment is safe only after a corresponding version, migration, configuration, or action from B is in place. A controlled technical dependency may be acceptable; what warrants attention is frequent changes requiring multiple parties to coordinate as a single deployment unit.

**Lockstep release**: components must be released at the same time or in a strict order, within a narrow window, otherwise the system breaks or produces invalid data. For example, new Ordering only understands new Pricing API responses, while old Ordering cannot parse them. If both versions are cross-incompatible, operations must switch both together.

**Runtime dependency**: service A needs service B to complete an action—for instance, Ordering calling Payments. A runtime dependency does not inevitably cause lockstep releases: stable contracts, resilience, and compatibility can allow each service to deploy separately.

**Build dependency**: service A uses a library, generated client, or schema package at compile time. This is not necessarily a deployment dependency if artifacts are properly versioned and compatible. Conversely, a shared library with a mandatory simultaneous-update workflow can turn build coupling into release coupling.

What must be verified is **the ability for old and new versions to run side by side**, covering requests, responses, messages, storage schemas, and business state across the real rollout and rollback window.

## 2. Why Are Lockstep Release Dependencies Harmful?

A product-driven release may intentionally span multiple services. The problem appears when **nearly any small change** requires a shared deployment and testing train.

Common consequences:

- Time to ship features to production depends on the calendar availability of multiple teams.
- Pull requests in service A stall waiting for B's API, database migration, or pipeline.
- A bug in one small component forces the entire group to roll back; sometimes rollback is impossible if data/schemas were transformed incompatibly.
- Blast radius grows: deploying one service drags changes across multiple business flows.
- Services require shared maintenance windows and expensive end-to-end testing.
- Teams cannot choose their own release cadence, undermining the organizational benefits of microservices.
- During incidents, it is hard to know which service to roll back, which versions remain compatible, and which steps are irreversible.

Still, **not every coordinated release is an architectural flaw**. High-risk major changes, infrastructure cutovers, migrations with compatibility limits, or cross-domain business policy launches may require coordination. Distinguish a planned transition from recurring lockstep dependencies on nearly every code change.

## 3. Quick Identification Signals

Track the cycle from code edit to production. Strong signals include:

1. One PR editing a contract forces multiple repositories to merge and deploy within the same sprint.
2. Release runbooks say “Deploy Pricing first, immediately deploy Ordering and Checkout; never roll back just one side.”
3. Different services are governed by a single release version and only one pipeline deploys them all.
4. Changing one DTO/entity requires regenerating and republishing clients for every consumer.
5. Multiple services directly read/write the same table, forcing synchronized column/constraint changes.
6. When the producer changes an event payload, old consumers fail to parse or drop messages with no recovery path.
7. Adding a new enum/status causes old consumers to crash, flood dead-letter queues, or transition into wrong states.
8. Deployment succeeds in staging yet fails to go to production because new configurations, secrets, or infrastructure have not been provisioned across multiple services.
9. Business teams dare enable a feature only after confirming every service runs the exact same commit or image tag.
10. Rolling back service A is blocked because data created by the new version can no longer be read by the old version.

A single isolated incident is not conclusive. Check **which change caused the dependency, whether compatibility mechanisms exist, and how far apart deployments can be staggered**.

## 4. Types of Dependencies and How to Spot Them

| Dependency Type | Real-World Symptom | What to Inspect |
| --- | --- | --- |
| API contract | Producer changes field, route, type, or error code; consumer must update same day | Can consumer versions understand both old and new producer responses? |
| Message/event schema | Old consumer fails to read new event; new consumer only understands new event | Rules for adding/removing fields, schema registry, versions, deserialization |
| Semantic contract | Payload still parses, yet meaning of status, currency, or settlement time changed | Behavioral tests, state machines, business invariants |
| Database schema | Multiple services share tables/columns; migrations break old queries | Data ownership, live queries, lifespan of old schema |
| Shared library/client | Changing a shared library forces all services to build/deploy | Version pinning, compatibility, publishing and release history |
| Workflow/state transition | Service A starts emitting a state that B does not handle yet | Workflow versions, event ordering, feature activation |
| Infra/configuration | Changing topics, queues, permissions, TLS, secrets, or routing edits many services | Infrastructure as Code, backward-compatible provisioning |
| UI/backend | New frontend only works with new backend | API compatibility, capability negotiation, feature flags |
| Data migration | Transforming data formats so old code cannot read them | Dual-read/write, backfill, data rollback strategy |
| Operational process | A runbook, release train, or approval gate forces bundling services | Is runtime compatibility actually missing, or is it just deployment policy? |

**Distinguish technical coupling from process-induced coordination:** A single pipeline can force services to deploy together even when each service is fully compatible. Conversely, separate pipelines do not prove independence if schemas/APIs require simultaneous updates. Analyze both technical structure and process.

## 5. Distinguishing Runtime Dependencies from Release Dependencies

Consider Ordering calling Pricing to fetch product prices:

~~~text
Ordering --HTTP--> Pricing
~~~

Case 1: Pricing offers a stable v1 contract; it adds an optional `discountBreakdown` field while still returning `price` and `currency`. Old Ordering ignores the new field. New Ordering uses it when present and falls back when absent. **Both services have a runtime dependency yet can deploy independently.**

Case 2: Pricing changes `price` from an integer in minor units to an `{amount, currency}` object and immediately drops the old field. Old Ordering cannot parse the response. New Ordering does not understand old Pricing either. **Both new versions must deploy in lockstep or go through an adaptation phase.**

Therefore, base design conclusions on a version compatibility matrix:

| | Old Pricing | New Pricing |
| --- | --- | --- |
| Old Ordering | Works | Must work during rollout window |
| New Ordering | Must work during rollout window | Works |

If only the two diagonal cells work, releases are coupled. Migration aims to create a phase where at least every version combination possible during rollout is safe. You do not need every version at every point in time to stay compatible forever; define a **support window** and when v1 may be retired.

Note: “The API did not return HTTP 500” does not prove compatibility. A consumer could miscalculate money, omit discounts, or misinterpret a new status into wrong behavior. Test both semantics and data state.

## 6. Investigation Workflow for Deployment Dependencies

### Step 1 — Pick a Concrete Change

Use a recent or upcoming change: “Add regional price tiers,” “Restructure shipping address,” “Split payments table,” or “Add `PARTIALLY_SHIPPED` status.” Record the owning service, provider, and affected consumers.

Do not start with “services X and Y are coupled”; record the **specific command, field, or schema** triggering coordination.

### Step 2 — Trace Dependencies Across Code and Data

Cross-check:

- OpenAPI/gRPC/Protobuf/GraphQL schemas, generated clients, and validators.
- Event payloads/schemas, serializers/deserializers, handlers, and dead-letter policies.
- Database access code (ORM models, SQL, migrations), especially cross-boundary access.
- Version dependencies of libraries, internal SDKs, and shared artifacts.
- Deployment manifests, Helm charts, Kubernetes ConfigMaps, secrets, topics/queues, feature flags, and routing policies.
- CI/CD pipelines, stage dependencies, approval gates, deploy ordering, release and rollback scripts.
- Integration tests, contract tests, production incidents, runbooks, and release logs.

A code reference alone does not prove a deployment dependency. Determine whether old code can work with new outputs.

### Step 3 — Map Dependency Direction and Conditions

For each edge A → B, record:

- **Provider / consumer:** who supplies the contract and who needs it?
- **Reason:** which field, enum, endpoint, table, event, config, or invariant?
- **Compatibility:** old A ↔ new B, new A ↔ old B across realistic combinations.
- **Rollout conditions:** must B deploy first? Can v1/v2 coexist?
- **Activation timing:** does deploying the binary already have an effect, or only when a flag turns on?
- **Rollback:** can old service code read data/events created by the new service?
- **Evidence:** tests, logs, PR links, migrations, or past incidents.

Do not dump every runtime dependency into the release graph. Mark an edge as needing coordination only when **a deployment/release action is blocked by a change in another component**.

### Step 4 — Spot Cycles and Locked Clusters

Example:

~~~text
Catalog --(shared Product DTO)--> Pricing
Pricing --(breaking API change)--> Ordering
Ordering --(new order status)--> Payments
Payments --(shared DB update)--> Ordering
~~~

If Ordering can deploy only after new Payments, while new Payments requires new Ordering, the graph contains a cycle. No simple one-by-one deployment order satisfies both. You need an **intermediate compatibility phase**, separated data ownership, or a controlled coordinated cutover.

Use dependency graphs of concrete changes; do not conclude two services must merge solely because they call each other at runtime.

### Step 5 — Measure Frequency and Impact

Look at the past 10–20 deployments: how many required deploying another service for technical reasons, how many were delayed, how many rollbacks were blocked, how many incidents followed contract changes, what was the longest wait time, and how many teams had to coordinate.

A useful metric is the **percentage of changes requiring coordination**, not the number of services in the system. Weigh alongside business criticality; an edge that rarely changes yet can lose money still deserves serious attention.

### Step 6 — Choose a Remedy and Validate with a Trial Migration

Choose contract evolution, data separation, reducing build dependencies, state management, or adjusting service boundaries. Draft a rollout plan proving versions can coexist and roll back safely.

## 7. Dependency Inventory Table Template

Record per change, not only per service pair:

| Change | Provider / Owner | Consumer | Old vs. New Versions | Must Deploy Together? | How to Handle |
| --- | --- | --- | --- | --- | --- |
| Add optional `discountBreakdown` field | Pricing | Ordering | Old consumer ignores field | No | Additive contract + tests |
| Change `price` from number to object | Pricing | Ordering | Mutually incompatible | Yes, if changed directly | Expand/migrate/contract |
| Rename `StockReserved` event | Inventory | Ordering | Old handler misses it | Yes, if renamed immediately | Dual-publish or time-boxed adapter |
| Add nullable column to Orders' own table | Ordering | Ordering | Old code keeps running | No, if migration is safe | Expand schema first |
| Shared order table written by two services | Ordering + Payments | Both | No clear ownership | Usually yes | Separate ownership and sync via contract |
| Upgrade logging lib without interface changes | Platform | Many services | Deployed binaries unaffected | No | Each service upgrades at its own pace |

You can add columns for impact severity, v1 sunset deadline, migration owner, test links, and rollback plans. Never write “No” merely because no error has been seen yet; test old/new combinations and the data produced by those versions.

## 8. Core Technique: Designing Backward-Compatible Changes

### 8.1. Add First, Migrate Gradually, Remove Last

A breaking contract change is typically split into three phases: **expand → migrate → contract**.

Suppose you want to change Pricing's response from:

~~~json
{
  "sku": "A100",
  "priceMinor": 159900,
  "currency": "VND"
}
~~~

to:

~~~json
{
  "sku": "A100",
  "price": {
    "amountMinor": 159900,
    "currency": "VND"
  }
}
~~~

Plan:

1. **Expand:** Pricing returns both the legacy `priceMinor`/`currency` and the new `price`. Existing consumers keep working. Deploy new Pricing first and verify old consumers read accurately.
2. **Migrate:** Each consumer updates to prefer `price`, while falling back to `priceMinor`/`currency` when calling an un-upgraded Pricing instance if rollback or multi-region scenarios require it. Consumers deploy at their own cadence.
3. **Observe:** Track which consumers still read legacy fields; run consumer-driven contract tests and telemetry, confirming all supported clients have migrated.
4. **Contract:** Stop emitting legacy fields after the published support window, with a contingency plan if legacy callers appear. If all consumers cannot be controlled, consider separate endpoints/versions instead of removing fields.

These phases usually span **multiple deployments**, requiring simultaneous changes only if it is proven no safe intermediate state can exist.

### 8.2. Do Not Arbitrarily Alter Data Semantics

“Keeping the field name” is not enough. For example, status `PAID` used to mean money was captured, and now only means authorized. Old consumers might start creating Shipments early even though JSON looks unchanged. This is a semantic breaking change.

Use statuses/events whose names accurately reflect conditions, add a new phase/version or contract, migrate consumers one by one, and enable new behavior only once downstream understands it.

### 8.3. Bidirectional Compatibility During the Deployment Window

With rolling updates, replicas of the same service may run versions N and N+1 simultaneously. If a new producer sends an enum an old consumer does not recognize, a fraction of requests/messages will fail intermittently.

Before rolling out, check:

- Do old consumers ignore unknown fields? Do they fail fast on unknown enums?
- Do new consumers require new fields even when old producers do not emit them yet?
- Do caches or retries let old payloads linger longer than deployment duration?
- Do queues hold old-version messages for hours or days?
- Can rolled-back consumers read state written by the new version?
- Can the new feature be turned off without rolling back schemas or data?

Compatibility must cover at least the combinations the system can genuinely encounter during transition.

## 9. APIs and Consumer-Driven Contract Tests

A **producer contract** describes what the producer promises to provide; a **consumer contract** describes what a consumer actually needs to function. Consumer-driven contract tests catch consumer-breaking changes before production.

Example:

~~~text
Ordering requires from Pricing:
- sku matches the request
- amountMinor is an integer >= 0
- currency is a valid currency unit
- when no price is found, return a defined business error
- timeouts/5xx must never be treated as price 0
~~~

Workflow:

1. Consumers publish contracts for scenarios they actually use.
2. Producers verify new builds still satisfy supported contracts.
3. CI checks the matrix of running or supported versions.
4. When a producer wants to retire an old contract, confirm relevant consumers have upgraded and the support window has ended.
5. E2E tests remain in place for critical paths such as checkout totals and payments; contract tests do not replace cross-service business testing.

Do not turn contract tests into a gate forcing all services to deploy together. Their purpose is **verifying compatibility**, allowing consumers and producers to deploy at different times.

For third-party clients or mobile apps that cannot upgrade immediately, contracts must be maintained longer with explicit versioning. An old mobile app cannot be rolled out like an internal service.

## 10. Event-Driven Integration Can Still Cause Lockstep Releases

Systems using message brokers still suffer release coupling if event schemas or semantics are unstable.

For example, Inventory currently publishes:

~~~json
{
  "eventId": "evt-17",
  "eventType": "StockReserved",
  "orderId": "ord-12",
  "sku": "A100",
  "quantity": 2
}
~~~

A new version needs to distinguish stock locations and adds `warehouseId`. If adding an optional `warehouseId` can be ignored by old consumers, new Inventory can deploy first and new Ordering can gradually switch to reading it. However, if business correctness requires every consumer to use `warehouseId` to avoid shipping from the wrong warehouse, **syntactic compatibility is not enough**.

Remedy direction:

- Use events for domain facts that occurred, documenting semantics and ownership.
- Prefer additive changes; optional fields need clear default semantics.
- Do not change the meaning of an old `eventType` under the same name. For major changes, create a new `eventType`/schema version and migration strategy.
- If dual-publishing v1/v2, define correlation IDs so consumers do not process the same business action twice.
- Consumers must be idempotent, with retry policies, DLQs, and late/out-of-order handling when design requires.
- Check topic retention, outbox backlog, replays, and retired consumer versions before deleting old contracts.
- A schema registry with backward/forward/full compatibility rules helps, yet registries only check structure; semantics still require tests.

For example, a new consumer that only understands `StockReservedV2` **should not** deploy before the producer unless parallel support for `StockReserved` exists. Deploy the consumer accepting both v1/v2 first, then let the producer emit v2, and finally retire v1 when no old consumers remain.

## 11. Shared Databases: A Deep Source of Coupling and Hard Rollbacks

A common pattern:

~~~text
Ordering ----\
              > shared database: orders, order_items, payments
Payments ----/
Reporting ---/
~~~

When Ordering alters `order_status`, Payments' SQL may break; when Payments adds a new status, Reporting may miscalculate. At that point, the database schema has become an **implicit contract** among services.

Concrete signs:

- One table grants INSERT/UPDATE/DELETE privileges to multiple services.
- Migrations live in repo A yet pipeline B must run them.
- Service B imports A's JPA entities or DAOs.
- Database locks or stored procedures update multi-domain data together.
- Code rollback is blocked because the old schema was dropped or data format changed irreversibly.

Improvement path: establish one **authoritative owner for data**, with other parties accessing via APIs, events, or fed read models. Splitting schemas/databases can follow later; the immediate priority is removing overlapping direct writes and defining ownership contracts.

When altering tables with existing consumers, apply safe migrations:

~~~sql
-- Expand phase: add new column without dropping existing columns.
ALTER TABLE orders ADD COLUMN shipping_country_code VARCHAR(2) NULL;

-- Migrate phase: application/worker backfills data in batches,
-- with checkpointing, retries, and progress monitoring.

-- Contract phase: drop old column only after all legacy read/write paths
-- are gone and the rollback window has elapsed.
~~~

Implementation principles:

1. Pre-migrations must keep old code running; add nullable columns, safe indexes, and constraints at appropriate stages.
2. If dual-writing old and new columns is needed, designate the source of truth and handle divergence if one write fails.
3. Backfills must be idempotent, batched, checkpointed, rate-limited, and handle records created mid-run.
4. Switch reads to the new schema only after required data are ready; monitor nulls/invalids/mismatches.
5. Never drop/rename columns in the same deploy as new application code. Wait until all old consumers vanish and the rollback window passes.
6. Code rollbacks cannot always undo data migrations; prefer behavioral rollback via flags or rolling forward compatible schemas.

Special database migrations (changing partitioning, primary keys, encryption, or massive tables) may require dedicated tools and online migration strategies; never assume every `ALTER TABLE` is non-blocking.

## 12. Shared Libraries and Monorepos: When Do They Become Release Coupling?

Sharing libraries for logging, tracing, security, or client code is not wrong. Check whether the library forces runtime synchronization.

**Low-coupling case:** HTTP client library version 2 is published immutably; service A stays pinned to version 1; the server supports both protocols during transition. Services upgrade independently.

**High-coupling case:** A `shared-domain` package contains entities, enums, and DB migrations; changing a status in the package forces every service to pull the new version and deploy together. Combined with dependencies always pointing to `latest`, services lose control of their upgrade cadence.

Design recommendations:

- Share stable code with low-churn domain semantics; avoid a single live domain model across all bounded contexts.
- Publish versioned artifacts explicitly; lock dependencies via lockfiles/version pinning.
- Generate clients from public contracts supporting compatibility between old and new versions.
- Do not force shared library changes into simultaneous deployments unless concrete security/operational reasons dictate it.
- A monorepo can house many independent deployment units. Conversely, multiple repos do not guarantee independent microservices if integrations break compatibility.

Changing a shared CI workflow or base image may trigger rebuilding multiple services, yet **rebuilding** differs from **mandatory simultaneous releasing**. Evaluate the mechanism accurately before altering boundaries.

## 13. Separating Deployment from Feature Activation

One way to ease lockstep pressure is deploying new code across services first while keeping new behavior disabled until the system is ready.

Example pricing-change flow:

~~~text
T1: Pricing deploys support for pricing_v2, still returns v1
T2: Ordering deploys support to read both v1 and v2
T3: Checkout deploys support to display the new calculation
T4: Enable feature flag for a subset of users
T5: Observe outcomes, ramp traffic in stages
T6: Retire v1 after all supported consumers have switched
~~~

Distinguish three states: **code present**, **contract in use**, and **feature enabled**. Separating them lets teams deploy independently even when related feature launches must be coordinated.

Feature flags do not solve everything. A flag helps only if old and new code paths coexist safely and data can be shared or versioned. Assign flag owners, cleanup deadlines, and version telemetry to avoid permanent dead flags.

## 14. Designing a Rollback-Capable Rollout

Suppose a requirement changes shipping address from a free-text string to structured `country`, `province`, `district`, and `addressLine`.

**Before change:**

~~~json
{ "shippingAddress": "12 Le Loi, District 1" }
~~~

**Desired after change:**

~~~json
{
  "shippingAddress": {
    "countryCode": "VN",
    "provinceCode": "79",
    "districtCode": "760",
    "addressLine": "12 Le Loi"
  }
}
~~~

Changing `shippingAddress` directly from string to object breaks old consumers' deserialization, while older orders still store strings.

Migration plan:

| Phase | Action | Safety Condition |
| --- | --- | --- |
| 0. Inventory | List producers, consumers, databases, mobile clients, and running versions | Clear owners and real version list |
| 1. Expand | Add optional `shippingAddressV2`; keep legacy `shippingAddress` | Old consumers keep working |
| 2. Reader migration | New consumers read V2 if present, fall back to string if absent | Mixed-version and historical data tests pass |
| 3. Writer migration | New producers write both V2 and legacy representation during transition | Consistent dual-write, missing-data checks |
| 4. Backfill | Convert legacy data where possible; unparseable rows flagged for handling | Idempotent worker with stats and retries |
| 5. Activation | Enable feature by cohort/traffic and monitor | Kill switch / load throttle ready |
| 6. Contract | Stop legacy field after consumers and rollback window pass | Proof old consumers stopped |
| 7. Cleanup | Remove temporary code/flags/migrations | Docs and contracts updated |

**Phased rollback:** During phases 1–5, downgrading versions/flags must still read and process newly created data. If V2 holds information that legacy strings cannot fully represent, define what backward representation loses, whether rollback blocks the feature, or whether an adapter is needed. After the contract phase, rolling back to very old versions may no longer be supported; this must be a published operational decision.

Never treat “deployment finishes in five minutes” as a reason to skip the mixed-version window. Retries, queue backlogs, mobile clients, multi-region setups, and long-lived requests keep multiple versions coexisting much longer.

## 15. Business Dependencies: When Should Coordination Be Kept?

Some changes require coordination even when technically deployable independently. Examples include new tax regulations taking effect at a specific timestamp, or transaction-approval rules needing consistency across Pricing, Checkout, and Invoicing.

Handle this by:

- Putting versioned policies under one authoritative owner.
- Deploying code supporting the new policy early, activating at `effectiveAt` or via feature flag when the time arrives.
- Recording `policyVersion`/`ruleVersion` on transactions for traceability and to avoid re-evaluating under different rules.
- Identifying which consumers must upgrade before activation, then verifying readiness.
- Designing idempotency, retries, and compensation for distributed workflows.

**Do not trade away critical business invariants for the slogan “every service deploys anytime.”** The goal is shifting coordination from binary swaps to deliberate business activation, while keeping rollouts and rollbacks safe.

If two domains constantly co-change code, share transactions/owned data tightly, and always change for the same business reason, revisit the bounded contexts or consider a modular monolith. Sometimes one unified module costs less to operate than two permanently lockstepped services.

## 16. Indicators to Track After Improvements

Do not measure deployment count alone. Track together:

| Indicator | Formula / Meaning | Proper Interpretation |
| --- | --- | --- |
| Independent deploy ratio | Deploys not requiring version coordination with other services / total deploys | Exclude voluntary product bundling not technically required |
| Mandatory dependencies per change | Other services that must upgrade before change works safely | Distinguish runtime dependencies from deploy dependencies |
| Lead time waiting on coordination | Time waiting for other teams' changes, migrations, or release windows | Evaluate on linked changes |
| Rollback autonomy | Can revert a service without reverting other components | Includes schemas and newly created data |
| Compatibility coverage | Tested version pairs / version pairs able to coexist | Include semantic behavior, not just schema parsing |
| Contract break incidents | Incidents caused by schema, semantics, or version mismatch | Track APIs, events, databases, clients |
| Release blast radius | Services/business flows forced to change in a release | Do not confuse with deployed replica count |
| Migration debt | Legacy contracts/flags awaiting removal and their age | Tech debt grows if you expand without contracting |

For example, do not report “100% independent deployment” if a pipeline deploys one image/service yet every release pauses waiting on three other services. Nor should you fake independence by letting consumers silently ignore bad data.

## 17. Common Mistakes When Fixing Coupling

### 17.1. “Just Split Repositories and Pipelines”

Splitting repositories helps ownership and builds, yet does not fix breaking APIs, shared DBs, or state transitions. Prove old/new version pairs are compatible before declaring victory.

### 17.2. “Using a Message Broker Eliminates Coupling”

Brokers decouple request-time synchrony, yet events can still break schemas/semantics. Producers can upgrade while old messages sit in queues. Design versioning, retention, retries, consumer idempotency, and event lifecycles.

### 17.3. “Just Bump the API Version to Deploy”

Coexisting V1 and V2 reduce coupling, yet require version selection, deprecation, consumer telemetry, security maintenance, and sunset policies. Versioning does not replace semantic design and compatibility testing.

### 17.4. “Database Migrations Can Run Right at Deploy Time”

Dropping/renaming columns before old code disappears makes rollback hard or impossible. Migrations must be phased, accounting for locks, historical data, concurrent writers, and rollback limits.

### 17.5. “Only Test New Version Against New Version”

An all-new staging environment misses mismatches occurring during production rolling updates. Test **old consumer/new producer**, **new consumer/old producer**, old/new data, pending events, and rollbacks.

### 17.6. “Ignoring Errors in Consumers Means Compatibility”

Succeeding deserialization while applying wrong defaults can lose money or violate business rules. Design explicit defaults, check unknown statuses, and fail safely when critical data are missing.

### 17.7. “Have Every Service Share One Unified Model”

Shared domain libraries create coupling whenever semantics evolve. Each bounded context owns its model; integrate via explicit contracts and mappings, even if that adds small translation code.

## 18. Pre-Release Checklist for Contract Changes

1. **Owner:** Who owns the API/event/data/policy? Is there a list of active consumers?
2. **Scope:** Which fields, enums, state machines, data, schemas, or configs are changing?
3. **Compatibility:** How do old/new producers and consumers interact? Do tests cover business semantics?
4. **Mixed versions:** How long can rolling updates, multi-region setups, mobile clients, retries, and queues keep old versions alive?
5. **Database:** Is the schema expanded first? Does old code keep running? Is backfill safe?
6. **Migration:** Who owns each expand, migrate, and contract phase? What criteria confirm v1 can retire?
7. **Feature activation:** Can code deploy first and behavior enable later? Are readiness checks in place?
8. **Rollback:** Does downgrading a service or toggling off a feature preserve valid data? Are any changes irreversible?
9. **Observation:** Are metrics, tracing, contract errors, DLQs, backlogs, and alerts ready?
10. **Cleanup:** When will temporary fields, handlers, flags, adapters, tables, and transitional code be removed?
11. **Ownership:** Are incident runbooks, rollback decision makers, and rollout stop conditions clear?
12. **Evidence:** On which tests, versions, and environments is the compatibility conclusion based?

A release may proceed through several ordered steps **and still remain independently deployable**, provided each step yields a safe, stoppable state. Planned ordering does not equate to simultaneous change within a narrow window.

## 19. Practice Exercise: Auditing Pricing–Ordering–Payments Boundaries

Suppose a business adds promo codes applicable per individual item. Currently:

- Pricing returns `totalAmount` as an integer.
- Ordering saves `totalAmount` and line items.
- Payments receives `totalAmount` from Ordering and permits creating a payment only once per `orderId`.
- Reporting queries the `orders` table directly to compute revenue.

The new version must support `itemDiscounts`, `totalBeforeDiscount`, `totalAfterDiscount`, and a `PAYMENT_PENDING_REVIEW` status for some orders. The team proposes deploying all four applications simultaneously.

Tasks:

1. Identify concrete runtime, build, database, and release dependencies.
2. Build old/new matrices for Pricing → Ordering and Ordering → Payments APIs.
3. Distinguish additive fields from semantic changes to `totalAmount` and payment status.
4. Propose expand/migrate/contract steps for APIs, events, and the `orders` table.
5. Design a mechanism preventing duplicate payments when messages resend or consumers receive two versions.
6. Specify when Reporting can detach from the `orders` table onto read models/events.
7. Identify which stages allow rollback and which require roll-forward.
8. Propose three contract tests and three integration/rollback tests proving no simultaneous deployment window is needed.

One viable analysis path:

~~~text
Pricing:
  - Add new fields, keep legacy totalAmount clearly defined
  - Publish contract and support old consumers

Ordering:
  - Read both old/new formats during transition
  - Lock price/discount snapshot by ruleVersion
  - Emit new status only after Payments deploys compatible handler

Payments:
  - Add handler reading new status before Ordering emits it
  - Enforce idempotency by payment operation key
  - Never silently treat unknown statuses as "paid"

Reporting:
  - Migrate gradually from direct orders table queries to events/read model
  - Verify data discrepancies, then revoke table read permissions
~~~

With such changes, **activating the discount policy** can be coordinated at a business-chosen time, while code deployments for each service occur earlier on separate days.

## 20. Architectural Decision Summary

To detect deployment dependencies and lockstep releases, always start from **a concrete change** and ask: “If only this service deploys, will remaining versions continue handling requests, events, data, and states accurately?” If the answer is “no,” trace the conflicting contract or ownership.

To reduce coupling, prioritize compatible contracts, clear data owners, version management, contract testing, phased migrations, and decoupling deployment from feature activation. Consider merging services or shifting business boundaries only after identifying the real source of coupling. The measure of success is that **every change can be deployed, observed, paused, and recovered within a controlled scope**, while business invariants remain protected.

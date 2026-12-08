# Decoupling Deployment Time from Feature Release Time in Microservices

In a microservices system, shipping new code to production and allowing users to invoke new behavior are **two separate decisions**. A deployment may succeed technically while the new feature still causes business logic bugs, spikes latency, or overloads downstream services once broadly enabled. When those two moments are tightly coupled, teams are forced to choose between delaying deployments or exposing unvetted features to all users at once.

**Decoupling deployment from release** lets teams deploy new code safely first, then deliberately enable, ramp up, observe, pause, or turn off new behavior via controlled configuration. This underpins **progressive delivery**: rolling out changes incrementally based on live evidence rather than treating a successful deploy as job done.

Example: Checkout Service introduces a new shipping fee algorithm. The team deploys a version containing both old and new algorithms to production with the feature flag OFF. After confirming environment stability, they enable it for internal staff, then a small customer cohort, measure error rates and fee discrepancies, and only then expand scope. If anomalies appear, they flip the flag off to revert to legacy behavior—within limits permitted by design—while the application deployment stays running.

This lesson explains the concepts, tooling, and design workflows to separate those two moments, particularly when features span multiple services, databases, message brokers, and coexisting deployment versions.

## 1. Distinguishing Deployment, Release, Rollout, and Rollback

These terms often appear together yet describe distinct activities.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Deployment** | Placing a new artifact/configuration into a runtime environment | Deploying Order Service v2.8 to Kubernetes |
| **Release / feature activation** | Exposing new behavior to a user group or workload | Enabling new shipping fees for 5% of eligible customers |
| **Rollout** | Expanding deployment or activation scope according to plan | Ramping from 5% to 25%, 50%, 100% |
| **Rollback deployment** | Reverting the application to a prior artifact/configuration | Switching back to image 2.7 after startup failures |
| **Disable/rollback feature** | Turning off new behavior via config, usually without swapping binaries | Flipping the `new-shipping-fee` flag to OFF |
| **Roll forward** | Shipping a new patch instead of reverting to an old artifact | Deploying 2.8.1 to fix a schema compatibility bug |
| **Experiment** | Splitting user cohorts to measure impact methodically | Comparing checkout completion rates across two variants |

There are **two independent axes**:

~~~text
Axis 1: What code is deployed?
    Old version -----------------------> New version containing both paths
                                                  |
Axis 2: Who experiences the new feature?          |
    OFF -> INTERNAL -> 1% -> 5% -> 25% -> 50% -> 100%
                                                  |
    On error: 25% -> OFF while the new binary keeps running
~~~

A successful deployment proves only that the artifact passed startup checks. It **does not** prove the new behavior is safe under millions of requests or diverse tenant workloads.

Conversely, feature flags do not make incompatible code changes safe. If a new binary cannot read legacy data, cannot interoperate with older service versions, or breaks schemas immediately at startup, leaving the flag OFF will not save it. Compatibility must be designed independently.

## 2. The Problem with Tying Releases Directly to Deployments

Suppose three microservices collaborate on order processing:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service ---> Pricing Service
  |                  |
  |                  +-- New discount policy
  |
  +---------------> Payment Service
  |
  +---------------> Inventory Service
~~~

Pricing Service swaps its discount algorithm in a single deployment. The instant new pods accept traffic, all Order Service calls compute prices under the new rules. Any rounding bug, cache key collision, or expensive query impacts every user simultaneously. Binary rollback takes time and becomes risky if database state has already changed.

Decoupling deployment from release addresses key needs:

1. **Smaller blast radius:** only a small slice of users hits the change initially.
2. **Evidence-based defect detection:** observe latency, error rates, and business outcomes for the enabled cohort.
3. **Rapid incident shutoff:** one operational control restores known-good behavior.
4. **Independent engineering and business cadences:** deploy code during business hours, launch features precisely when campaigns go live.
5. **Cross-service coordination:** all components can deploy support for a new protocol before turning usage on.
6. **Safer production testing:** let internal staff or pilot tenants validate on real infrastructure.
7. **Controlled experiments:** measure behavioral impact against stable control cohorts.

However, keeping both old and new code paths increases complexity. Leaving flags around indefinitely creates untestable branches, confusion over default behavior, and configuration drift. Every flag requires a clear purpose and a **retirement plan**.

## 3. What Feature Flags Are—and Are Not

A **feature flag** (or **feature toggle**) is a runtime configuration decision (or controlled evaluation point) selecting a code path.

~~~text
Request
  |
  v
Mandatory authentication / authorization
  |
  v
Evaluate flag + context
  |
  +-- OFF ------------------> Legacy path
  |
  +-- ON, eligible ---------> New path
  |
  v
Result + variant-tagged telemetry
~~~

Flags may be simple booleans, multi-variant selectors, or rules targeting tenants, regions, client versions, user segments, or deterministic percentages.

### Flag Categories by Purpose

| Category | Example | Operational Characteristics |
| --- | --- | --- |
| **Release flag** | new-checkout-flow | Short-lived until rollout finishes and legacy code is deleted |
| **Operational / kill switch** | enable-recommendations | Quickly disables optional features during errors or overload |
| **Experiment flag** | pricing-layout-variant | Requires stable cohort assignment and exposure tracking |
| **Migration flag** | read-from-new-index | Controls read/write cutovers during storage or API migrations |
| **Entitlement / plan gating** | premium-export-available | Longer-lived, tied to strict permission and billing policies |
| **Internal / preview** | dashboard-v2-for-staff | Grants early access to employees or pilot tenants |

Not all flags share identical lifecycles. Release flags are temporary; operational kill switches may persist longer as safety controls; entitlements govern business access and security and require authoritative enforcement.

**Feature flags are not authorization mechanisms.** Unauthorized users must still be denied access to sensitive data even if a UI or API flag is ON. Never rely on hiding a frontend button behind a flag to protect backend endpoints.

## 4. Storing and Evaluating Feature Flags

Flags can be supplied via:

- **Application-bundled configuration:** simple to manage, yet changes require deploy/restart; ill-suited to rapid kill switches.
- **Environment variables or ConfigMaps:** works for service-wide toggles if reload pipelines are clear; many runtimes read only at boot.
- **Feature management services:** manage targeting rules, percentage rollouts, change history, audits, RBAC, and runtime SDKs.
- **Internal database/cache config:** flexible, yet teams own synchronization, caching, consistency, and config failures themselves.
- **Service meshes/traffic routers:** shift traffic across deployments, better suited to canary deployments than intra-binary business branching.

### Server-Side vs. Client-Side Evaluation

**Server-side evaluation** fits decisions impacting business rules, security, money, data access, or side effects. The server evaluates authenticated context and picks the path, never trusting clients to self-report "I am in the ON group."

**Client-side evaluation** fits UI presentation details such as layouts, animations, or public copy. Targeting rules and sensitive attributes must never be leaked to clients if doing so exposes internal policies. Even when clients hide UI elements, backend APIs must still enforce full authorization.

**Hybrid:** the server computes secure decisions and returns a publishable set of capabilities; the client adapts the UI accordingly without receiving raw targeting rules.

## 5. Designing a Feature Flag with a Clear Contract

A flag definition requires more than a key and an ON/OFF value.

| Attribute | Illustrative Example | Rationale |
| --- | --- | --- |
| Key | checkout.new-pricing.v2 | Stable identifier shared by code and operations |
| Owner | Team Checkout | Accountable person/team for rollout and cleanup |
| Purpose | Enable new shipping calculation rules | Prevents orphaned flags with unclear intent |
| Type | Release flag | Dictates lifecycle and measurement rules |
| Unconfigured default | OFF | Deterministic fallback behavior |
| Scope | Production; eligible tenants | Prevents accidental activation in incompatible environments |
| Targeting | Internal, allowlist, 1–100% | Controls who receives which variant |
| Dependencies | Pricing v2 API + compatible data | Activate only when prerequisites are met |
| Owner approval | Rollout lead | Change governance |
| Observability | Flag key, variant, rates, business outcomes | Detects regressions early |
| Kill switch | OFF within defined SLA | Incident mitigation mechanism |
| Expiry/cleanup | After stabilization and rollout sign-off | Prevents accumulating technical debt |

Values above are illustrative; real teams pick keys, criteria, and windows suited to their systems.

Conceptual configuration schema:

~~~yaml
flag:
  key: checkout.new-pricing.v2
  enabled: true
  default: false
  targeting:
    environments: [production]
    allowedTenants: [internal-demo]
    percentage: 5
  prerequisites:
    pricingApiVersion: v2
  owner: checkout-team
  purpose: progressive-release
~~~

This structure is a **conceptual data model**, not a product-specific schema. Field names and evaluation semantics depend on the chosen tool or SDK.

## 6. Step-by-Step Deploy-Then-Release Workflow

A common workflow:

~~~text
Code + tests + compatible migrations
        |
        v
Build immutable artifact
        |
        v
Deploy to production with flag OFF
        |
        v
Smoke tests + connectivity + telemetry checks
        |
        v
Enable for internal users / test tenants
        |
        v
1% -> measure -> 5% -> measure -> 25% -> measure -> 50% -> measure -> 100%
        |               |                |
        +------- failure at any step ----+
                        |
                        v
                   Pause / OFF
                        |
                        v
            Diagnose, fix, and re-evaluate
        |
        v
Stable at 100% -> clean up legacy branch and flag per plan
~~~

Percentages are illustrative. In B2B systems with few tenants carrying high volume, roll out by specific tenant rather than user percentage. For high-risk flows like payments, start with internal accounts using realistic test data and explicit halt criteria.

Every percentage increase is an **operational change**: log who changed it, when, before/after state, and accompanying metrics. Never ramp up simply because no HTTP 500s appeared within two minutes; async workflows, cache expirations, and multi-step business journeys take time to surface bugs.

### Gate Criteria at Every Step

Before expanding scope, verify:

- Error rates, timeouts, and p95/p99 latencies on affected endpoints.
- Business outcomes: checkout completion rates, pending payment ratios, refunds, and order success counts.
- Database connections, CPU, queue lag, and downstream dependency quotas.
- Zero upward trend in data mismatches, backfill backlogs, or duplicate event processing.
- Support and ops teams have visibility into the rollout.
- Designated responders with authority to toggle the flag off and an active incident channel.

Never apply one rigid threshold across all metrics; tailor hold, ramp, pause, and rollback criteria to each feature's SLOs and risk profile.

## 7. Percentage Rollouts Require Stable Bucketing

A classic bug is flipping a coin randomly on every request:

~~~text
request 1: user A -> ON
request 2: user A -> OFF
request 3: user A -> ON
~~~

This creates erratic user experiences. For payments, orders, or variant-dependent records, switching paths mid-flight causes business corruption.

**Deterministic bucketing** hashes a stable identifier with the flag key to keep cohort assignment consistent during rollout:

~~~text
bucket = stableHash(flagKey, allocationId, salt) % 10000

If bucket in [0, 500) and percentage = 5% -> ON
Else -> OFF
~~~

This is algorithmic pseudocode, not a production hash specification. Define ID normalization, salts, hash versioning, multi-variant allocation, and cross-language SDK parity explicitly.

**Choose the right bucketing unit:**

- **User ID** when individual users can safely experience independent behavior.
- **Tenant/account ID** when everyone inside an organization must see consistent features.
- **Order/workflow ID** when a multi-step transaction must stay on one variant end-to-end.
- **Instance** when testing pod-level operational health, though user impact is harder to isolate.

For anonymous users, handle transitions smoothly upon login so behavior doesn't flip abruptly. Never emit raw emails or personal data in bucketing logs or reports unnecessarily.

### Sticky Decision Principle

Once a session or workflow starts on variant A, subsequent steps may need to preserve variant A even if global rollout percentages change. Persist the **policy version or variant decision** inside the transaction context whenever consistency affects outcomes.

For example, Order Service quotes a price using algorithm v2 during draft creation. Minutes later at confirmation, never silently recalculate using v1 simply because the flag was turned off if mid-flight price changes corrupt the order. Define explicit business states, quote expirations, and in-flight handling rules instead.

## 8. Java/Spring Boot Example: Routing Two Execution Paths

Suppose Checkout Service has a legacy flow and a new flow. Place the flag decision at one explicit routing boundary using authenticated context and emit telemetry on the chosen variant.

~~~java
package example.checkout;

import org.springframework.stereotype.Service;

record CheckoutCommand(
    String cartId,
    String deliveryAddressId
) {}

record CallerContext(
    String tenantId,
    String userId
) {}

record CheckoutResult(
    String orderId,
    String status
) {}

interface FeatureDecision {
    boolean isEnabled(String flagKey, CallerContext caller);
}

interface CheckoutFlow {
    CheckoutResult execute(
        CheckoutCommand command,
        CallerContext caller
    );
}

@Service
final class CheckoutRouter {
    private static final String FLAG_KEY = "checkout.new-flow.v2";

    private final FeatureDecision decisions;
    private final CheckoutFlow legacy;
    private final CheckoutFlow next;

    CheckoutRouter(
        FeatureDecision decisions,
        LegacyCheckoutFlow legacy,
        NewCheckoutFlow next
    ) {
        this.decisions = decisions;
        this.legacy = legacy;
        this.next = next;
    }

    CheckoutResult execute(
        CheckoutCommand command,
        CallerContext caller
    ) {
        // Authentication and authorization must run in the proper layer
        // before calling the router; flags never replace authorization.
        boolean newEnabled = decisions.isEnabled(FLAG_KEY, caller);

        if (newEnabled) {
            return next.execute(command, caller);
        }
        return legacy.execute(command, caller);
    }
}
~~~

`LegacyCheckoutFlow` and `NewCheckoutFlow` are application-provided implementations of `CheckoutFlow`. `FeatureDecision` is backed by config or a feature flag SDK with a defined fail-safe policy. This illustrates a **routing seam**, not a complete checkout use case.

Benefits of this design:

- Encapsulates branching in one clear service.
- Avoids scattering ad-hoc `if (flag)` checks across controllers and repositories.
- Enforces a shared `CheckoutResult` contract across both paths.
- Enables isolated testing of OFF, ON, and flag-provider failure states.
- Isolates new-feature bugs from authorization, DB config, or shared infrastructure failures.

Be careful: **not every operation can simply retry on the alternate branch after failure**. A timed-out payment call may already have charged the card. Never fall back automatically to legacy checkout when new checkout fails unless idempotency and transaction states are guaranteed. Choose the branch **before triggering side effects** or build explicit business recovery paths.

### 8.1. Decouple Decision Evaluation from Business Logic

Let `FeatureDecision` compute the decision from caller context while business flows focus solely on computation or orchestration. If every downstream class re-queries the flag provider mid-request, config updates or unsynchronized instance caches can cause inconsistent decisions within a single request.

Snapshot feature decisions at the start of the request and pass them down to relevant layers. For multi-day async workflows, persist the chosen variant or schema version in business state or event payloads whenever downstream behavior depends on it.

### 8.2. Flag Provider Failure Policies

When the feature management service is unreachable, define deterministic behavior:

- Release flags for new features can usually **fall back to OFF** when reliable state is unavailable.
- Incident kill switches disabling dangerous paths may require **preferring a verified local OFF override** to prevent accidentally turning them back on.
- Cached rules may serve up to a bounded staleness TTL, while emitting staleness metrics.
- In-flight tasks must not switch variants mid-execution if doing so corrupts state.
- Authorization or compliance flags must never fail open to "allow" just because the config provider failed; enforce authorization independently and fail closed.

No single default fits **every** flag. Safety depends on the business consequences of ON vs. OFF. Specify fail-safe defaults per flag rather than blindly setting a global `true` or `false`.

## 9. How Feature Flags, Canary Deployments, and Blue-Green Differ

These techniques pair well together yet are not interchangeable.

### 9.1. Feature Flag

- **Unit of control:** runtime logic paths inside the application.
- **Decision:** whether behavior A or B executes.
- **Capability:** one binary version serves both behaviors.
- **Risk:** old/new code branches coexist; consistency depends on design.
- **Example:** enabling a new recommendation engine for internal users.

### 9.2. Canary Deployment

- **Unit of control:** traffic routed across deployment versions.
- **Decision:** percentage of requests hitting the new binary vs. the old binary.
- **Capability:** measures startup, resource usage, memory leaks, and binary compatibility.
- **Risk:** every request hitting the new binary receives new behavior unless gated by a flag.
- **Example:** routing 2% of requests to v2 pods to validate a new Java runtime or library.

### 9.3. Blue-Green Deployment

- **Unit of control:** two ready, equivalent environments/instance fleets.
- **Decision:** shifting the bulk of traffic from blue to green.
- **Capability:** fast cutover and reversal if traffic can safely switch back.
- **Risk:** mutated data, schemas, and side effects can make flipping back unsafe.
- **Example:** switching router targets to the green release after readiness checks pass.

### Quick Comparison

| Technique | Controlled By | Requires Two Code Versions Running? | Strongest Verification Target |
| --- | --- | --- | --- |
| Feature flag | Runtime configuration rules | No; typically one binary holds both paths | Feature behavior across user cohorts |
| Canary deployment | Traffic split across instances/versions | Yes, two instance fleets/versions serving | Operational risk of a new binary |
| Blue-green | Traffic cutover between environments | Yes, two deployment groups | Cutover mechanics and fast environment fallback |

High-stakes releases often use **canary to roll out the binary**, then **feature flags to turn on behavior** across ready instances. Monitor both axes to isolate deployment issues from feature logic bugs.

## 10. Multi-Microservice Releases: Versions and Compatibility

In microservices, services deploy independently. When Order Service calls Pricing Service, you cannot assume all instances upgrade simultaneously.

~~~text
Time T0:
  Order v1 ---> Pricing v1

Time T1:
  Order v1 ---> Pricing v1 / Pricing v2 (coexisting)

Time T2:
  Order v1/v2 ---> Pricing v2

Time T3:
  All versions support the new contract
  -> safe to enable feature relying on new contract
~~~

If a feature works only when **every service recognizes a new field**, flipping it on early causes message errors or consumer failures.

### Principles When Multiple Versions Coexist

1. **Backward-compatible APIs:** add optional fields, keep legacy contracts during transition, never silently redefine existing fields.
2. **Tolerant consumers per agreed schemas:** older consumers gracefully accept or ignore new fields; breaking changes require explicit versioning.
3. **Avoid unconditional enum additions:** older consumers may crash on unfamiliar enum values.
4. **Compatibility tests:** test new producers with old consumers and vice versa across supported versions.
5. **Keep legacy paths valid when flags are OFF:** never let the legacy branch depend on deleted schemas or APIs.
6. **Guard activation with prerequisites:** enable flags only once every required service supports the new contract.

This is where separating deploy and release shines: deploy code that **understands the new protocol** across services first, then enable emitting data under that protocol.

## 11. Expand–Contract for Database Changes

Feature flags cannot rescue a deployment that already dropped a column still queried by legacy instances. Schema evolution must step through compatible phases.

Example: splitting `customer_name` into `first_name` and `last_name`:

~~~text
Phase 1 — Expand:
  ALTER TABLE adds first_name, last_name (initially nullable)
  Old app keeps reading customer_name
  New app can understand both old and new

Phase 2 — Migrate:
  Batch backfill historical rows
  Apply dual-write or compatible write strategy as needed
  Monitor completeness and data drift

Phase 3 — Release:
  Enable read-from-new-fields for a small cohort
  Compare outputs and expand scope
  Cut over completely once data is verified ready

Phase 4 — Contract:
  Retire legacy read/write paths per schedule
  Confirm zero legacy versions still rely on old schema
  Drop customer_name last
~~~

Not every migration requires dual-writing. Dual-writing also risks divergence between representations; establish an authoritative source of truth, conversion rules, tests, and monitoring.

Once writes produce data readable only by the new version, **turning off the feature flag may no longer suffice to roll back**. Rollback behavior depends on compatibility and migration contracts, not merely an OFF switch.

### 11.1. Destructive Changes Need Dedicated Plans

Dropping columns, altering primary keys, splitting tables, changing billing calculations, or emitting new event formats can render old and new data incompatible. Before flipping the flag ON, confirm legacy paths can still handle records created by the new path (and vice versa) during the support window—or explicitly declare rollback limits with data remediation procedures.

Never use feature flags to skip migration rollback planning on irreversible data changes.

## 12. Decoupling Releases in Event-Driven Architectures

Asynchronous flows mean "turning a flag ON for 5% of users" is no longer a purely synchronous HTTP decision:

~~~text
User
  |
  v
Order Service --- saves order + event ----> Broker
                                          |
                               +----------+----------+
                               |                     |
                         Inventory Consumer   Billing Consumer
                               |                     |
                          reserves stock      charges/invoices
~~~

A request processed under the new variant may emit a message consumed minutes later. If the consumer evaluates the feature flag **only at message consumption time**, it may make a different decision than when the event was created.

Questions to resolve:

- Does the producer select the variant, or does each consumer evaluate independently?
- If the flag flips OFF after an event was emitted, how do consumers handle in-flight legacy/new events?
- Does the event carry the schema version, business context, or variant decision needed?
- If consumers do not support the new event version yet, may the producer emit it?
- Are messages retried from DLQs days later still contract-valid?

Generally, record **business facts and schema versions** inside events rather than relying on mutable runtime flags to interpret historical occurrences. Whenever a variant alters business meaning, embed the explicit version or decision so consumers process consistently. Never dump raw internal flag rules or sensitive PII into broker payloads.

For event replays, distinguish **evaluating flags for new actions** from **replaying historical decisions**. Replays must never alter settled amounts or ownership simply because current flag config changed.

## 13. Dark Launches, Shadow Traffic, and Data Readiness

A **dark launch** deploys a new execution path without exposing its output to users, verifying production operability or gathering signals ahead of formal release.

**Shadow traffic** mirrors live requests to the new path in observation mode, comparing outputs without using the shadow result for the primary user response.

~~~text
Client request
       |
       v
Legacy path ----------> Primary response to user
       |
       +--- controlled copy ----> New calculation
                                       |
                                       v
                                 Compare / metrics
                                 (zero real side effects)
~~~

Essential safeguards:

- Shadow paths **must not trigger business side effects** like charging cards, sending SMS, reserving inventory, or calling partner APIs.
- Respect permissions, security, and production data policies; never copy PII into unprotected environments.
- Avoid doubling load on databases or downstream services without quotas/bulkheads.
- Distinguish benign differences (timestamps, cache timing) from genuine algorithmic bugs.
- Never publish shadow events onto production topics consumed by live workers.
- Where safe shadow isolation cannot be guaranteed, test using synthetic fixtures or appropriate staging environments instead.

Dark launches excel at validating operational readiness and catching calculation discrepancies, yet **do not replace live progressive rollouts** because shadow traffic can differ from primary traffic in load patterns, caching, and user interaction.

## 14. Feature Flags and Stateful Business Data

Read-only UI features are straightforward to turn off. Features that **mutate state, emit messages, or trigger external side effects** demand stricter rules.

### 14.1. Orders and Payments

When a new checkout flow uses updated payment logic, distinguish:

- Unstarted requests: free to route via flag.
- Requests with created payment intents: must continue using state machines/idempotency rather than "retrying" on the legacy path as a brand-new attempt.
- Orders persisted in a new schema: can the legacy path still read and complete them?
- Payment timeouts: never assume no charge occurred; reconcile state before retrying.
- When turning the flag OFF: how are in-flight transactions already started on the new branch handled?

Feature flags should gate **the entry point of a new workflow**, while already-started workflows continue along persisted state rules. For irreversible steps, maintain runbooks for in-flight transactions and explicit rollback boundaries.

### 14.2. Search or Recommendations

These are typically easier rollout candidates:

- New rankings can be tested on targeted cohorts.
- On failures, fall back to the legacy algorithm or qualified caches.
- Compare latency, click-through, and conversion rates by cohort.
- Include the variant in cache keys so results from two algorithms never cross-contaminate.

### 14.3. Integrity-Critical Data Changes

If the new branch writes record structures the legacy branch cannot parse, enabling even 1% can break business flows for those affected records. Verify compatibility, migrations, recovery paths, and existing data handling before exposing the flag to any live customer.

## 15. Operating Feature Flags in Distributed Environments

In microservices, the same flag is evaluated across numerous pods, regions, and services. Clarify **target consistency guarantees**.

### 15.1. Cached Configuration and Propagation Latency

If every instance caches flag rules for 30 seconds, flipping a flag off leaves a window where some pods still evaluate the old value. Claims of "instant millisecond shutoff" hold true only if the entire pipeline from control plane to SDK guarantees that bound.

Define:

- Does refresh use streaming, polling, or TTLs?
- How stale may local cache values grow?
- On losing control-plane connectivity, do instances retain last-known-good or revert to defaults?
- How do operators verify the **effective flag state** active across pods?
- During an emergency halt, what is the real end-to-end shutoff SLA?
- In multi-region setups, are there cross-region sync delays or per-region policy differences?

An OFF toggle in a dashboard is not proof all traffic returned to the legacy path. Emit live telemetry measuring actual request shares across variants.

### 15.2. Configuration Access Control

Flags form a **control plane governing production behavior**. Enforce:

- Role-based access control for creating, editing, toggling, and deleting flags.
- Audit trails capturing actor, timestamp, environment, old/new rules, and reason.
- Approvals proportional to risk; emergency kill switches need fast, pre-authorized paths.
- Strict separation between staging and production; test toggles must never spill into production.
- Alerts on unscheduled flag flips or abrupt percentage jumps.
- Treat flag service API tokens as secrets; never embed admin tokens in frontend code.

**Never rely on flag key obscurity for security.** Secret keys still leak; backend authorization and config governance provide the real boundary.

### 15.3. Avoiding Dangerous Synchronous Dependencies

If every request makes a synchronous network call to a feature service, a feature service outage slows down or breaks the entire system. SDKs normally use local caching/streaming and local evaluation. Specify clear timeouts, startup loading behavior, rate limits, and fail-safe defaults.

Never let feature flag management become a single point of failure for core requests.

## 16. Telemetry: Measuring by Variant and Business Outcome

Enabling a 5% rollout is meaningless without observing whether that cohort fares better, worse, or fails to receive the intended experience. Combine **technical metrics** and **business metrics**.

| Metric Category | What to Monitor |
| --- | --- |
| Traffic | Request rate by route, service, variant, and region where relevant |
| Reliability | Error rates, timeouts, circuit breakers, fallback rates |
| Latency | p50/p95/p99 latency, downstream latency, DB connection wait |
| Business outcomes | Checkouts completed, abandoned, rejected, refunded, pending payments |
| Data correctness | Result discrepancies, reconciliation mismatches, incomplete migrations |
| Infrastructure | CPU/memory, cache hit rates, connection pools, queue lag, quotas |
| Flag runtime | ON/OFF evaluation counts, flag config age, evaluation errors |
| Rollout | Actual traffic percentage per variant, target cohort shifts |

Use **low-cardinality, bounded labels** such as service, route template, variant, region, and outcome. Never attach `user_id`, `order_id`, `email`, or `trace_id` as metric labels. Use access-controlled logs/traces for single-transaction debugging.

### 16.1. Evaluating Guardrails

Example rollout guardrail rules:

~~~text
If:
- Error rate of the new variant breaches risk threshold
- p95 latency increases beyond acceptable bounds
- Checkout completion rate drops per business criteria
- Pending payment count behaves anomalously
Then:
- Halt expansion
- Turn flag OFF if safe to do so
- Record timestamp and root cause
- Investigate before re-attempting rollout
~~~

Account for sample size and variance; at 1% traffic, a handful of errors swings percentages dramatically. Do not treat tiny fluctuations as conclusive. Conversely, for high-severity defects like miscalculating money or leaking data, **a single verified incident warrants an immediate halt** without waiting for statistical significance.

### 16.2. Exposure and Experiment Analysis

An **experiment flag** does more than assign A/B buckets. To infer impact rigorously, record actual **user exposure to the variant**, assignment logic, timestamps, and evaluation criteria.

Considerations:

- Randomize stably on the appropriate unit; prevent users from switching cohorts.
- Check for sample-ratio mismatch: do cohort counts match expected splits?
- Prevent contamination: do users inside one tenant interact cross-cohort or switch devices?
- Distinguish "assigned to cohort" from "actually saw/used the feature".
- Maintain error, latency, and business-safety guardrails before optimizing conversions.
- Define adequate observation horizons; long-term effects often diverge from initial novelty.

Feature rollouts (risk reduction) and A/B experiments (causal inference) serve distinct purposes. Both may share a flag platform, yet decision criteria and statistical analysis must stay separate.

## 17. Testing Flag States

Maintaining two live paths in production requires testing both. Never run tests exclusively under default settings while ignoring the ON path.

### 17.1. Unit Tests

- OFF → executes legacy path.
- ON + eligible → executes new path.
- ON but ineligible tenant → resolves to OFF per policy.
- Flag provider errors/missing data → obeys defined fail-safe behavior.
- Both paths preserve identical API contracts and authorization checks.
- Tenant/user context comes from authenticated data, never arbitrarily from request bodies.

### 17.2. Integration Tests

- Flag ON/OFF against shared database schemas and supported service versions.
- Schema migrated before enabling; legacy path still reads data during compatibility window.
- New event schemas never crash older consumers.
- Caches isolate data/variants whenever outputs differ.
- Variant decisions propagate or persist cleanly across async workflows.
- Flipping a flag OFF never re-runs or duplicates an in-flight payment.
- On config service disconnect, applications obey cached/default policies and emit observability signals.

### 17.3. Rollout Tests

- Allowlist/internal cohorts receive ON accurately; non-allowlisted users do not.
- 0% and 100% settings behave strictly per policy.
- A given subject ID receives deterministic assignment across requests and instances.
- When ramping percentages, do existing cohorts retain assignments if required?
- How do salt or hash algorithm changes impact cohorts?
- Do targeting rule changes shift in-flight workflows mid-stream?
- Does the kill switch genuinely drain traffic back to the legacy path within the committed SLA?

Testing flags does not require running all **$2^N$** combinations across dozens of flags. Minimize cross-flag dependencies, model genuinely supported combinations, and test high-risk interactions.

## 18. Example Router Test Using a Fake FlagDecision

Illustrative test targeting the routing seam without booting a full Spring application context:

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class CheckoutRouterTest {

    @Test
    void flagOffUsesLegacyFlow() {
        FeatureDecision decisions = (flag, caller) -> false;
        LegacyCheckoutFlow legacy = mock(LegacyCheckoutFlow.class);
        NewCheckoutFlow next = mock(NewCheckoutFlow.class);

        CheckoutCommand command = new CheckoutCommand(
            "cart-1", "address-1"
        );
        CallerContext caller = new CallerContext(
            "tenant-1", "user-1"
        );
        CheckoutResult expected = new CheckoutResult(
            "order-1", "CREATED"
        );

        when(legacy.execute(any(), any())).thenReturn(expected);

        CheckoutRouter router =
            new CheckoutRouter(decisions, legacy, next);

        CheckoutResult result = router.execute(command, caller);

        assertThat(result).isEqualTo(expected);
        verify(legacy).execute(command, caller);
        verifyNoInteractions(next);
    }

    @Test
    void flagOnUsesNewFlow() {
        FeatureDecision decisions = (flag, caller) -> true;
        LegacyCheckoutFlow legacy = mock(LegacyCheckoutFlow.class);
        NewCheckoutFlow next = mock(NewCheckoutFlow.class);

        CheckoutCommand command = new CheckoutCommand(
            "cart-2", "address-2"
        );
        CallerContext caller = new CallerContext(
            "tenant-1", "user-2"
        );

        CheckoutResult expected = new CheckoutResult(
            "order-2", "CREATED"
        );

        when(next.execute(any(), any())).thenReturn(expected);

        CheckoutRouter router =
            new CheckoutRouter(decisions, legacy, next);

        CheckoutResult result = router.execute(command, caller);

        assertThat(result).isEqualTo(expected);
        verify(next).execute(command, caller);
        verifyNoInteractions(legacy);
    }
}
~~~

This example uses Mockito and AssertJ common in Spring Boot Test and assumes `LegacyCheckoutFlow` and `NewCheckoutFlow` implement `CheckoutFlow`. Testing real policies also requires testing targeting evaluation, fallbacks, consistency, and integration with your flag SDK/provider.

**Never treat router unit tests as sufficient for release.** Major failures typically occur in schemas, event formats, business outputs, thread/transaction boundaries, and external side effects.

## 19. Rapid Flag Shutoff Differs from True Rollback

Turning a flag OFF helps only if the legacy path remains valid and recovery paths were designed upfront.

### When OFF May Suffice

- The new feature only alters recommendations and has a safe fallback.
- UI shows/hides an independent component without altering persisted data.
- A new calculation path has not yet written incompatible data or triggered side effects.
- Shedding load from an optional, disableable capability.

### When Additional Action Is Required

- Database migrations already dropped columns or irreversibly transformed data.
- New events were emitted that legacy consumers cannot decode.
- Users already entered a payment flow with pending state.
- Orders or records were saved in a format readable only by the new path.
- Caches stored results in a new schema causing the old path to misread.
- Some pods missed the OFF update due to control-plane connectivity loss.

Runbooks must cover: shutoff triggers, authority, propagation SLA, confirming telemetry, handling in-flight transactions, repairing written data, binary rollback steps if needed, and stakeholder notifications.

**A kill switch does not undo data mutations.** Its goal is stopping new errors and capping blast radius; repairing data or state requires dedicated procedures.

## 20. Feature Flags and Resilience When the Control Plane Fails

A flag service becomes a hazardous dependency if every request blocks on the network to evaluate flags. On disconnect, systems need deterministic behavior.

Typical architecture:

~~~text
Control Plane (flag management)
         |
     stream/poll
         v
SDK cache / local evaluator
         |
  evaluate(context)
         |
      ON / OFF
         |
    business service
~~~

Make grounded policy decisions:

- How long can last-known-good decisions be cached?
- If the SDK fails to fetch config at boot, can the service still start?
- For a release flag, is failing safe to OFF guaranteed?
- For an operational kill switch, if cache holds ON when an emergency OFF is issued, how do pods receive the override?
- For long workflows, use the persisted snapshot decision or re-evaluate?
- Are alerts configured for flag evaluation failures and config staleness?

Never impose one policy blindly across every service. Stale decisions may be acceptable for UI layouts yet unacceptable for pricing or access rules.

## 21. Cleaning Up Feature Flags After Rollout

Once a new feature serves 100% of traffic stably, a **release flag** should be retired on schedule.

Keeping stale flags around indefinitely causes:

- Dead branches cluttering codebases yet still needing maintenance.
- Exponentially growing unit and integration test matrices.
- New logic accidentally coupling to legacy branches.
- Confusion over true production behavior when reading source code.
- Risk of operators accidentally flipping obsolete features back on.
- Inability to drop migrated schemas or legacy APIs due to lingering references.

Cleanup workflow:

1. Confirm 100% of target traffic runs the new branch stably for a sufficient window.
2. Verify zero legitimate traffic hits the legacy branch, including batch jobs and slow consumers.
3. Confirm no in-flight transactions, events, or data versions still need the legacy path.
4. Replace the router with the new default path.
5. Delete legacy code, flag key, targeting rules, and legacy tests cleanly.
6. After the cleaned version stabilizes, execute schema/API contract steps if ready.
7. Update documentation, dashboards, and runbooks, and close the flag lifecycle.

Never delete flags or legacy paths before confirming rollout stability and confirming fallback is no longer needed. Operational kill switches may remain long-term by design, provided they keep owners and periodic testing.

## 22. Common Design Mistakes

**"Deployed means released."** Exposes every user simultaneously and obscures blast radius isolation.

**"Flipping a feature flag replaces every type of rollback."** False for destructive migrations, payment side effects, or incompatible messages.

**"A flag only needs a boolean and no owner."** Missing owners, purposes, defaults, telemetry, and expiration dates turn flags into permanent clutter.

**"Random evaluation per request equals a 5% rollout."** Users bounce inconsistently across paths; use deterministic bucketing on the proper subject ID.

**"Checking the flag on the frontend is enough."** UI flags are not authorization; backends must still authenticate and enforce access.

**"Every pod receives OFF instantaneously."** Caches and control planes introduce propagation delay; measure actual effective state.

**"Ramp percentages up as fast as possible."** Async metrics and usage cycles need time to expose latent failures.

**"Turn off the flag after new checkout fails, then retry on legacy."** If side effects already executed, un-idempotent retries double-order or double-charge.

**"Enabling 1% affects only 1% of the system."** Bugs in migrations, shared caches, shared DBs, or background jobs affect everyone; assess blast radius by dependency, not just request share.

**"We have canary deployments, so we don't need release flags."** Canaries test runtime binaries; release flags govern business behavior—different goals that complement each other.

**"Wrap every `if` in a flag for safety."** Over-flagging creates unpredictable behavior and explodes test states.

**"One successful customer means we're ready for 100%."** Observe rare edge cases, load performance, extended runtime, data integrity, and business KPIs.

## 23. Sample Rollout Plan for a Specific Feature

Suppose the goal is replacing the shipping fee calculation algorithm in Checkout Service.

| Phase | State and Target Cohort | Advance Criteria |
| --- | --- | --- |
| Preparation | API/schema compatible; flag OFF | Contract and integration tests pass; rollback plan ready |
| Deploy | New code live in prod; hidden from customers | Smoke tests green; latency/resources normal |
| Internal | Employees / test tenants enabled | Fees reconcile cleanly; logs/traces/transactions accurate |
| 1% | Stable cohort, capped risk | Error rate, latency, and fee variance within thresholds |
| 5–25% | Gradual expansion under observation | Sufficient sample size; zero data/side-effect incidents |
| 50–100% | Broad expansion when safe | Business KPIs and guardrails satisfied |
| Cleanup | New path becomes default | Zero legacy dependencies; remove flag and dead code |

Percentages and thresholds must match real scale and risk. In payment systems, testing against controlled test accounts first often matters more than arbitrary percentages.

### Questions to Answer Before Flipping ON

1. Once ON, which exact customers receive new behavior? Are rules consistent across pods/regions?
2. Do legacy and new paths share identical API, event, and data contracts?
3. Will in-flight transactions retain their starting variant or shift mid-stream?
4. If KMS, flag providers, databases, or brokers fail, what is the safe fallback?
5. If switched OFF after 10 minutes, can records written by the new branch still be processed properly?
6. Do dashboards separate new-variant errors from system-wide errors?
7. Are on-call responders, runbooks, stop criteria, and kill-switch authority ready?
8. How long until enough data accumulates to justify expanding scope?
9. Does auditing record who toggled the flag and before/after rules?
10. Once rollout finishes, who owns deleting legacy code and retiring the flag?

## 24. Case Study Exercise: Deploy First, Enable Later

An e-commerce system includes these services:

~~~text
Mobile/Web
   |
   v
API Gateway -> Order Service -> Pricing Service
                    |                  |
                    v                  v
               PostgreSQL          Redis cache
                    |
                    +--> Broker --> Payment Consumer
                    |
                    +--> Broker --> Notification Consumer
~~~

The team rolls out **member discount v2**. Pricing Service adds a `discountVersion` field; Order Service persists a price snapshot; Payment Consumer charges the committed price. The team wants to release to premium customers first and ramp gradually. Some legacy mobile clients have not updated yet.

**Design tasks:**

1. Determine deployment ordering for Pricing, Order, and Payment Consumer so all active versions understand needed fields.
2. Propose flag key, owner, default, and account/tenant targeting.
3. Explain why `discountVersion` and committed price must be persisted on the order rather than having consumers re-query the current flag on event arrival.
4. Describe the rollout flow: internal → small cohort → gradual ramp with guardrails and halt conditions.
5. Design metrics to catch price discrepancies, Pricing latency spikes, and pending payment ratios.
6. Handle the case where a payment command was sent and then the flag flipped OFF; avoid double-charging or duplicate commands.
7. Define when to remove the legacy pricing path, flag config, and legacy mobile client support.

**Suggested solution approach:**

- Deploy consumers supporting new fields/versions before producers emit new event formats; use compatible API/event schemas.
- Both Pricing and Order handle OFF cleanly; committed price and version persist durably on the order, never recalculated due to config flips.
- Bucket rollouts deterministically by account/tenant; enforce entitlements/authorization separately from flags.
- Ramp up only after verifying accuracy and latency; on monetary errors, halt immediately and run data reconciliation.
- Transactions with created payment intents proceed along state machines/idempotency; never reroute to legacy to charge again.
- Clean up legacy paths once dependent clients/consumers/workflows exit support windows, then contract schemas and delete the flag per plan.

## 25. Adoption Checklist for Microservices Projects

Before releasing a new feature, teams should verify:

- **Separated moments:** artifact deployment pipelines and feature activation decisions operate independently.
- **Owned flags:** purpose, default, targeting, change permissions, audit trail, and expiry defined.
- **Compatibility:** APIs, databases, and event contracts interoperate across mixed versions.
- **Stable evaluation:** individual users or workflows do not flip branches unintentionally.
- **Business safety:** independent authorization, idempotency, persisted state, and side-effect rules defined.
- **Blast radius limits:** kill switch verified, shutoff SLA measurable, binary rollback and data recovery plans ready.
- **Observability:** metrics/traces/logs segmented by variant, release version, technical guardrails, and business outcomes.
- **Testing:** OFF/ON, provider outages, mixed versions, schema migrations, async flows, rollout targeting, and recovery tested.
- **Expansion process:** named owner, observation windows, and clear pause/shutoff triggers.
- **Debt cleanup:** retire release flags and delete legacy paths once safe.

---

**Key takeaway:** In microservices, **deployment puts new capability into the environment**, while **release decides who uses that capability and when**. Feature flags and progressive delivery cut risk, yet their effectiveness relies on inter-service compatibility, data and side-effect integrity, stable bucketing, variant-aware telemetry, operational governance, and incident recovery plans. Deploying first and enabling gradually is truly safe only when systems can observe, halt, and recover new behavior under control.

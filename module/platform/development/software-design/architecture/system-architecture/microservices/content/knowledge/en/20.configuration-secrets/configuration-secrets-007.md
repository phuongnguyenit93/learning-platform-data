# Feature Flags and Behavioral Changes Independent of Deployment

> **Topic:** Software Design Architecture → System Architecture → Microservices → Configuration and Secrets.  
> **Objective:** Understand how to use **feature flags** to enable, disable, or tune microservice behavior without rebuilding and redeploying source code for every change; roll out to targeted user cohorts, monitor risks, and roll back cleanly.

## 1. Why Decouple Deployment from Feature Release?

In a microservices system, a change usually passes through development, testing, image building, deployment, startup, and health verification. If enabling every feature required deploying another release, teams would couple **when code reaches an environment** with **who can use the feature and when**.

For example, **Order Service** implements a new discount algorithm. The code passes tests and deploys across 20 Pods, yet the business wants to enable it first for internal staff, then 5% of customers, and finally all users. Redeploying all Pods for each step increases risk, time, and coordination overhead.

**Feature flags** solve this by placing a runtime decision at the behavioral branch point:

- Code for both **old** and **new** paths is already present in the deployed artifact.
- A configuration mechanism or flag evaluation service decides which path the current request takes.
- Teams can ramp user percentages, restrict by tenant, pause rollout, or revert to the old path without swapping binaries.
- Every change is measured and has a clear owner.

Separate two distinct events:

- **Deployment:** placing a software artifact into an environment.
- **Release/activation:** deciding when and for whom a feature takes effect.

A flag only toggles behavior **already compiled into the running code**. It cannot inject undeployed code, restore dropped schemas, undo completed transactions, or make incompatible versions compatible.

## 2. What Is a Feature Flag?

A **feature flag**, also called a **feature toggle**, is a runtime-evaluated policy selecting a behavioral variant. The simplest flag has two values:

- **OFF:** execute the existing/stable behavior path.
- **ON:** execute the new behavior path.

In practice, a flag can offer multiple variations—such as `legacy`, `new-v1`, `new-v2`—or bounded parameter values like page size limits. What matters is **defining the business semantics** of each variation before enabling it.

~~~mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> F{Evaluate new-discount-engine}
    F -->|OFF| L[Legacy discount policy]
    F -->|ON| N[New discount policy]
    L --> R[Order response]
    N --> R
    CTRL[Flag control plane] -->|config snapshot / push| SDK[Flag SDK / cache]
    SDK --> F
~~~

Common components:

1. **Flag definition:** name, type, variations, description, default, owner, and planned expiration.
2. **Targeting rules:** environment, user segments, tenant, region, attribute conditions, and percentage rollout.
3. **Evaluation context:** subject and minimal attributes needed to choose a variation.
4. **Control plane:** where authorized users modify policies and preserve audit history.
5. **Runtime client/SDK:** fetches config, holds snapshots/caches, and evaluates flags inside the application.
6. **Telemetry/audit:** records policy edits, variation usage, business outcomes, and errors.

Not every system needs a dedicated commercial flag platform. Small applications can read flags from a centrally managed config store; large systems benefit from richer targeting, caching, auditing, change permissions, and rollout controls.

## 3. How Do Feature Flags Differ from Config and Secrets?

| Concept | Primary Purpose | Examples | Management Approach |
| --- | --- | --- | --- |
| **General configuration** | Operational parameters or environment setup | Connection timeout, endpoint, pool size | Versioned config or config service with validation |
| **Feature flag** | Select behavior or targeted audience | Enable new discount algorithm for 10% of users | Targeting, rollout, auditing, metrics, cleanup plan |
| **Secret** | Sensitive authentication or encryption material | API key, DB password, signing key | Secret manager, encryption, least privilege, rotation |
| **Access permissions** | Control whether users/workloads may access resources | User A can view User A's orders | Mandatory authorization policies in service/data layers |

A flag may live in a configuration store, yet **flag change workflows** are often more agile because they directly affect business flows and user cohorts.

**Never store secrets in flag payloads, targeting contexts, client-side SDKs, or browser responses.** Some platforms deliver flags to frontends; any client-side config must be assumed inspectable and modifiable by users.

**Feature flags do not replace authorization.** Hiding an "Admin" button behind a flag only shapes UX; the backend API must still verify tokens, roles, ownership, tenants, and access policies even if a caller invokes the endpoint directly.

## 4. Feature Flag Categories and Lifecycles

### 4.1. Release Flags

Used to deploy code ahead of time and gradually expose it to selected users—for instance, enabling `new-checkout-flow` for employees before public traffic.

Characteristics: short-to-medium lifespan. Once stable at 100% rollout, remove the conditional and delete the legacy path on schedule.

### 4.2. Experiment Flags

Used to compare variants of a hypothesis, such as A/B UI tests. Requires **stable cohort assignment, accurate exposure tracking, outcome metrics, guardrails, and stopping criteria**. Never alter bucketing rules mid-experiment, as that skews results.

Never assume running an A/B test authorizes exposing logic that alters money, permissions, or data without business controls.

### 4.3. Operational Flags / Kill Switches

Allow shedding load or disabling non-essential work during incidents—for example, `enable-recommendations` or `enable-bulk-imports` to protect checkout when a downstream dependency degrades.

A kill switch is effective only if updates propagate fast enough, the OFF path is genuinely safe, and already-started tasks do not remain outside control.

### 4.4. Permissioning / Entitlement Flags

Enable capabilities based on subscription tier, tenant, or contract—for example, granting export APIs only to enterprise tenants. These can be long-lived.

Distinguish **entitlement** (contractual feature eligibility) from **security authorization** (permission on specific resources). When entitlement is mandatory, enforce it via trusted server-side policy rather than frontend toggles.

### 4.5. Configuration / Parameter Flags

Select among bounded parameter values, such as `max-page-size` options `50`, `100`, or `200`. Must enforce data types, value ranges, schemas, and validation. Never blindly trust an arbitrary number returned by the control plane.

### 4.6. Classification by Longevity

- **Transient:** temporary release flags with an owner and planned removal date.
- **Long-lived:** operational or entitlement flags with legitimate long-term reasons to exist, still requiring periodic review.
- **Expired/stale:** flags no longer offering meaningful variation or no longer evaluated. Clean these up to avoid accumulating technical debt.

Every flag should be created with a **removal plan or justification for longevity**. Permanent ON/OFF branches expand state space, test complexity, and code clutter.

## 5. Designing an Operationally Clear Flag

Example descriptor for a discount-policy flag:

~~~yaml
key: checkout.discount-engine-v2
description: "Enable new discount calculation policy for eligible checkout requests"
type: release
owner: checkout-team
environments:
  production:
    defaultVariation: legacy
    rules:
      - match: internal-testers
        variation: v2
      - match: stable-percentage-cohort
        percentage: 5
        variation: v2
    fallbackVariation: legacy
rollout:
  guardrails:
    - checkout_error_rate
    - price_mismatch_count
    - p95_checkout_latency
  rollbackTarget: legacy
lifecycle:
  removeAfter: "post-rollout-cleanup"
~~~

This is an **illustrative descriptor structure**, not the exact schema of any particular flag platform. Map it to your chosen SDK/platform when implementing.

Essential fields to capture:

- **Unique, clearly namespaced key:** e.g., `checkout.discount-engine-v2`.
- **Purpose and success criteria:** what behavior changes and how it is measured.
- **Safe default/fallback:** when no rule matches or evaluation fails.
- **Owner and approvers:** who can alter rollout and who responds during incidents.
- **Environments:** development, staging, production; never auto-sync ON states across environments by default.
- **Targeting:** rely on verified attributes and deterministic cohort assignment.
- **Dependencies:** which service/schema versions, endpoints, or data must already be ready.
- **Cleanup trigger:** when to remove the flag, legacy code, and obsolete config.

Flag names should describe **meaningful conditions**. Avoid vague names like `tempFix1`, `newFeature`, or `toggle123`.

## 6. Flag Evaluation Flow Within a Request

Typical flow:

1. The service holds a governed, type-checked **configuration snapshot**.
2. Incoming requests pass authentication and extract **subject/tenant context** from verified identity.
3. At a clearly defined branch point, the app calls the **flag evaluator** with minimal context.
4. The evaluator returns **variation**, **revision**, and optional **reason** (target rule, default, fallback).
5. The service **pins the decision for the request or transaction** where consistency is required; never re-evaluate mid-transaction just because a background snapshot updated.
6. The service executes the chosen path and emits telemetry, then returns the response or handles exceptions per contract.
7. When a flag changes, instances receive updated snapshots via configured push/poll/cache mechanisms.

Flag checks should not trigger a remote HTTP call **for every check inside every request**, which puts the flag service synchronously on the critical path. Far more commonly, clients evaluate against a local background-updated snapshot or bounded cache.

### 6.1. Client-Side vs. Server-Side Evaluation

| Evaluation Location | Advantages | Limitations / Risks |
| --- | --- | --- |
| **Server-side SDK** | Keeps sensitive rules server-side; binds to verified identity; fits business logic | Requires snapshot, cache, and multi-instance sync management |
| **Gateway-level evaluation** | Unified routing policies and canary traffic | Does not replace fine-grained domain decisions |
| **Browser/mobile SDK** | Fast UI updates; fewer server calls for presentation | Flags and contexts can be inspected/tampered with; not a security boundary |
| **Batch/consumer evaluation** | Controls new workflows on queued messages | Must keep decisions stable across retries/replays |

If rules use sensitive attributes, evaluate server-side or send only the minimal evaluated result to clients.

## 7. Targeting: Enabling Features for the Right Audience

Common mechanisms:

- **Internal allowlists:** verified employee emails or user IDs for early validation.
- **Tenant/organization:** enabled for pilot customers under agreement.
- **Region:** geographic rollout respecting compliance, latency, and per-region infrastructure.
- **Application version:** enabled only when mobile/client versions support the new protocol.
- **Percentage rollout:** enabled for a deterministic percentage of subjects.
- **Attribute rules:** e.g., plan tier, account type, or use-case flags using trusted attributes.

**Never trust client-asserted targeting attributes** when cost, data, or permissions are involved. A client-sent `X-Tenant-Plan: enterprise` header is not sufficient to grant enterprise entitlements.

### 7.1. Percentage Rollouts Need Deterministic Bucketing

Enabling "10% of traffic" does not mean giving each request a 10% random chance of being ON. Per-request randomness causes the same user to flip between behaviors within one session, producing erratic results.

One standard technique is **deterministic bucketing**:

1. Pick a stable subject key such as an authenticated `subjectId` or `tenantId`.
2. Combine it with the flag key and a stable salt/version.
3. Hash into a fixed bucket range, e.g., `0` to `9,999`.
4. For a 10% rollout, turn ON for buckets `0–999`.
5. Increasing to 20% preserves the initial 10% cohort if rules stay unchanged.

**Design caveat:** 10% of users does not guarantee 10% of requests. If power users generate disproportionately high traffic, measure actual load per request, tenant, or workload. Enabling by **tenant** can also trigger sharp load jumps when a large tenant flips ON.

~~~mermaid
flowchart TD
    X[subjectId + flagKey + salt] --> H[Deterministic hash]
    H --> B[Bucket 0 to 9999]
    B --> C{Bucket below threshold?}
    C -->|Yes| V2[variation v2]
    C -->|No| OLD[variation legacy]
~~~

The same key and context must yield the same variation while policy stays unchanged. Changing salts or hash algorithms reshuffles cohorts; avoid doing so during monotonic progressive rollouts.

### 7.2. Java 21 Example: Deterministic Bucketing

This algorithm illustrates the principle. In production, prefer battle-tested SDKs while keeping hash algorithms and encodings consistent across services and languages.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class PercentageRollout {
    private PercentageRollout() {}

    // Enables for `percentage` percent of subjects.
    public static boolean enabled(
            String flagKey,
            String subjectId,
            String salt,
            int percentage
    ) {
        if (percentage < 0 || percentage > 100) {
            throw new IllegalArgumentException("percentage must be 0..100");
        }
        if (percentage == 0) {
            return false;
        }
        if (percentage == 100) {
            return true;
        }
        if (flagKey == null || flagKey.isBlank()
                || subjectId == null || subjectId.isBlank()) {
            return false; // Safe default example when identity is missing.
        }

        String stableKey = flagKey + "|" + salt + "|" + subjectId;

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(stableKey.getBytes(StandardCharsets.UTF_8));
            long first64Bits = ByteBuffer.wrap(digest).getLong();
            long bucket = Long.remainderUnsigned(first64Bits, 10_000L);
            return bucket < percentage * 100L;
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~

All instances evaluating the same `flagKey`, `salt`, and `subjectId` reach the same decision. At `percentage = 10`, buckets `0–999` return `true`. Modulo bias is negligible over uniform 64-bit hashes; for strict experimentation guarantees, follow your platform's unified bucketing specification.

**Never embed secrets, passwords, or unnecessary PII in the hash input.** If `subjectId` is sensitive, use an internal stable pseudonymous identifier and restrict context read access. Here `salt` separates cohorts and must not be mistaken for cryptographic security.

## 8. Implementing at Business Boundaries in Spring Boot

Suppose **Order Service** selects a post-discount pricing engine. The decision must remain consistent throughout a request so it never displays a v2 quote while billing under legacy rules.

Define abstractions:

~~~java
public record FlagContext(
    String subjectId,
    String tenantId,
    String environment
) {}

public record FlagDecision(
    String variation,
    String revision,
    String reason
) {}

public interface FeatureFlagEvaluator {
    FlagDecision evaluate(String flagKey, FlagContext context);
}
~~~

The service evaluates once and passes the decision into the domain operation:

~~~java
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private static final String DISCOUNT_FLAG =
        "checkout.discount-engine-v2";

    private final FeatureFlagEvaluator flags;
    private final DiscountEngine legacyEngine;
    private final DiscountEngine newEngine;
    private final CheckoutRepository repository;

    public CheckoutService(
            FeatureFlagEvaluator flags,
            DiscountEngine legacyEngine,
            DiscountEngine newEngine,
            CheckoutRepository repository
    ) {
        this.flags = flags;
        this.legacyEngine = legacyEngine;
        this.newEngine = newEngine;
        this.repository = repository;
    }

    public CheckoutResult checkout(CheckoutCommand command, FlagContext context) {
        FlagDecision decision = flags.evaluate(DISCOUNT_FLAG, context);

        DiscountEngine engine = switch (decision.variation()) {
            case "v2" -> newEngine;
            case "legacy" -> legacyEngine;
            default -> legacyEngine;
        };

        PriceQuote quote = engine.quote(command);

        // Persist required version/decision metadata on the transaction record.
        // Do not re-evaluate mid-transaction.
        return repository.createCheckout(
            command,
            quote,
            decision.variation(),
            decision.revision()
        );
    }
}
~~~

`DiscountEngine`, `CheckoutRepository`, `CheckoutCommand`, `CheckoutResult`, and `PriceQuote` are illustrative domain types; implement them with transactional guarantees suited to your system.

Key principles:

- **One decision per transaction:** if a snapshot updates between pricing and payment, never silently swap engines.
- **Intentional legacy fallback:** valid only while legacy remains safe and compatible. Never apply that fallback blindly to every flag.
- **Server calculates final prices:** flags select tested algorithms; never accept client-submitted totals.
- **Persist decision metadata** when needed for reconciliation, customer support, idempotency, and dispute resolution.
- **Never retry using a different engine** after side effects occur (inventory reserved, order persisted, or payment initiated). Switching paths mid-transaction creates inconsistent state.

Controllers build `FlagContext` from verified principals/tenants and environment config, never from arbitrary client headers.

### 8.1. Feature Flag Providers and Caching

An evaluator can wrap a feature-flag platform SDK or an internal provider:

~~~java
public interface FlagSnapshotProvider {
    FlagSnapshot currentSnapshot();
}

public interface FlagSnapshot {
    FlagDecision resolve(String flagKey, FlagContext context);
}
~~~

This is Java-style pseudocode. Providers must guarantee a **consistent snapshot**, never reading mismatched rule versions concurrently. Polling/streaming, storage, auth, and metrics live in infrastructure adapters separated from domain services.

## 9. Safe Release Progression: From OFF to 100%

Sample rollout progression:

| Phase | Targeting | Objective |
| --- | --- | --- |
| 0. Dark deploy | OFF for customers; optionally ON in test | Safely deploy new code to all instances |
| 1. Internal | Employees / test tenants | Verify real behavior with controlled data |
| 2. Canary | 1% or a few small tenants | Observe errors and performance on live traffic |
| 3. Ramp up | 5% → 10% → 25% → 50% | Confirm guardrails at every step |
| 4. General availability | 100% of eligible audience | Feature becomes the standard path |
| 5. Cleanup | Remove flag and legacy path when safe | Reduce branching and technical debt |

Percentages are illustrative, not rigid rules. For sensitive features like billing or permissions, use reconcilable cohorts, tight blast radius limits, and stricter acceptance gates.

**Every rollout increase is an operational change with risk.** Stepping 5% to 10% is generally safer than jumping from 5% to 100%, though exact pacing should reflect metrics, traffic volume, and failure modes.

### 9.1. Guardrails Before Expanding Percentage

Predefine thresholds such as:

- 5xx request error rates and business failure rates.
- p95/p99 latency, timeouts, and thread/connection/CPU saturation.
- Pricing anomaly rates and mismatches between quoted and charged amounts.
- Failed events, consumer lag, DLQ counts, and abandoned transaction rates.
- Product metrics like conversion, without sacrificing correctness or security.

**Compare variations per cohort** whenever possible. Aggregate metrics alone can mask failures occurring inside the 5% v2 cohort.

### 9.2. Stop / Rollback Rules

Examples:

- If pricing discrepancies exceed `0` on the invariant "committed total must match charged amount," halt rollout and investigate.
- If checkout p95 exceeds the SLO budget in the v2 cohort, freeze percentage or revert per runbook.
- If a new dependency causes widespread timeouts, shift the cohort back to legacy if fallback remains valid.

Specific thresholds must be approved against business requirements, load, and SLOs. **Rolling back a flag does not automatically undo already-mutated transactions or data.**

## 10. Rollback, Kill Switches, and Limits of Turning Flags OFF

Setting a flag **OFF** stops future requests from entering the new path provided:

1. All instances receive the update within an acceptable window.
2. In-flight calls honor consistent pinned decisions and finish cleanly.
3. The legacy path still exists and works correctly with current data.
4. No background tasks or consumers continue running the old flag state uncontrollably.

Actions **turning OFF cannot undo**:

- An email or SMS already sent.
- A payment transaction already settled.
- Data already persisted in a new format unreadable by legacy code.
- Events already published to external systems or independent consumers.
- Sensitive access grants already exercised.

In those cases, rely on compensation, reconciliation, data migrations, business state handling, and manual operations.

**Real kill switches** must be rehearsed: on-call operators hold permission to flip the flag, updates reach Pods within budget, metrics confirm new traffic shifts OFF, and runbooks address in-flight transactions.

Never design an OFF path that means **skipping security checks** or **bypassing validation** just to keep the system "up" during an incident.

## 11. Feature Flags in Microservices: Cross-Service Consistency

A user request traverses Gateway → Order → Payment → Inventory. If each service evaluates the same flag independently at slightly different times, risks emerge:

- Order selects v2 pricing while Payment processes under the legacy contract.
- Requests hitting two different replicas observe unsynchronized snapshots.
- A consumer processes a message minutes later after the flag was turned OFF.
- Retries of the same transaction execute under a different variation.
- One service has deployed v2 while another does not yet support it.

Mitigations:

### 11.1. Place Flags at the Right Owner

A flag governing pricing algorithms belongs to the **checkout domain owner**. Avoid letting multiple services interpret one global flag with ambiguous cross-service semantics.

### 11.2. Propagate Decisions or Contract Versions When Necessary

For tightly coupled cross-service operations, the initiating service can select a **contract version, calculation version, or workflow variant** and transmit it as an explicit typed field in requests/events.

Receivers must:

- Authenticate the caller and authorization.
- Verify the variant is within the supported set.
- Enforce the matching contract and protect invariants.
- Never trust raw client-supplied headers or variation overrides.

**Never forward entire rule sets or secret flag contexts** inside messages. Share only the specific decision required for processing.

### 11.3. Persist Versions in Events and Durable State

Example emitted event:

~~~json
{
  "eventId": "ea90b153-0c65-4d67-a1a3-bf7197e46bd1",
  "eventType": "CheckoutConfirmed",
  "schemaVersion": 2,
  "orderId": "ORD-2026-0112",
  "pricingPolicyVersion": "discount-v2",
  "flagRevision": "discount-engine-r17",
  "occurredAt": "2026-11-12T02:00:00Z"
}
~~~

**Values are illustrative.** Consumers honor `schemaVersion` and `pricingPolicyVersion` per the business contract rather than calling back to the feature flag service to "guess" what logic the producer ran.

### 11.4. Avoid Global Flags for Incompatible Cross-Service Changes

If one flag switches the entire cluster to an incompatible protocol, it breaks un-upgraded services. Use **expand–contract migrations** and cross-version compatibility before enabling the flag:

1. Deploy consumers capable of reading both old and new data/contracts.
2. Deploy producers capable of writing the new format while defaulting to the old one.
3. Enable the new producer path for a small cohort and monitor.
4. Expand and shift all traffic once compatibility is proven.
5. Remove legacy fields/code after confirming zero legacy consumers remain.

Flags help **control behavioral activation order**; they do not replace versioning, schema migration, or contract testing.

## 12. Configuration, Synchronization, and Flag Service Failure Modes

Flag evaluation must keep functioning even when the control plane degrades. Common models:

| Model | Advantages | Risks to Control |
| --- | --- | --- |
| Local config at startup | Simple, minimal runtime dependencies | Changing flags usually requires restart/redeploy |
| Periodic polling | Cacheable, survives brief disconnects | Propagation lag and load on control plane |
| Streaming/push | Fast propagation, great for kill switches | Connection drops, duplicate/reordered updates |
| Sidecar/relay/cache | Offloads direct calls from many services | Extra component and stale-cache risks |
| Per-request remote evaluation | Instant centralized consistency | Flag service latency and availability on critical path |

### 12.1. Define Explicit Stale and Fallback Policies

If the flag service is unreachable:

- **Standard release flags:** use the last-known-good snapshot; on cold start without a snapshot, use safe defaults.
- **Operational flags / kill switches:** measure sync latency; if an outage prevents updating kill switches, maintain a pre-designed emergency control path.
- **Entitlement/permission flags:** never fail open to grant extra privileges. Authorization must continue checking authoritative sources.
- **Data-writing mode flags:** fallbacks must match actual data compatibility. If legacy code cannot read newly written data, fail in a controlled manner instead of falling back blindly.

Set **maximum staleness** limits appropriate to each flag category. No single TTL fits both UI tweaks and critical transaction flags.

### 12.2. Atomic Snapshots and Update Ordering

A bundle of related rules or interdependent flags must be published as a revisioned snapshot. Never read rules from different timestamps and assemble a hybrid configuration that never existed in the control plane.

Services must:

- Swap snapshots only after parsing, schema validation, and version verification.
- Reject older updates attempting to overwrite newer revisions.
- Retain the prior valid snapshot if an update fails.
- Emit logs/metrics showing active revision and update timestamp.
- Evaluate flags against one consistent snapshot throughout an operation.

## 13. Access Control for Flag Changes and Auditing

Modifying a flag in production is **permission to alter production system behavior**, akin to deployment access. An editor can route large numbers of customers onto a new code path instantaneously.

Operational controls should include:

- **Role-based access control:** scope permissions by project, environment, flag type, and risk level.
- **Separation of duties:** require review or approval before ramping critical flags.
- **Audit trails:** who created/modified a flag, before/after states, timestamp, ticket/reason, and affected environments.
- **Emergency path:** ability to quickly disable risky flags and verify effect while preserving audit logs.
- **Least privilege:** application SDKs receive **read/evaluate** permissions only, never production rule-write rights.
- **Secret separation:** SDK keys/tokens reside in a secret manager, rotate, and have narrow scopes.
- **Environment isolation:** changes in staging must never accidentally flip production.

Never write raw PII, access tokens, targeting secrets, or sensitive payloads into audit or event logs. Retain sufficient traceability with appropriate retention and access controls.

## 14. Measuring Impact per Variation

Knowing whether a flag is ON or OFF is insufficient. Distinguish:

1. **Assignment:** which cohort the system assigned to the user.
2. **Exposure:** users/requests that actually reached and executed that behavior.
3. **Outcome:** technical and business results following exposure.

For example, 10,000 users are assigned to v2, yet only 1,000 reach checkout; counting all 10,000 as exposed distorts A/B metrics.

Signals to track:

| Group | Metrics/Events | Meaning |
| --- | --- | --- |
| Distribution | Assignment share per variation | Verifies targeting rules |
| Actual exposure | Requests/users executing v2 | True affected traffic |
| Technical health | 5xx, p95/p99 latency, timeouts, saturation | Detects technical regressions |
| Domain invariants | Price discrepancies, duplicate charges, abnormal order states | Detects business logic bugs |
| Product | Conversion, abandonment, engagement | Evaluates release/experiment goals |
| Operations | Config age, active revision, evaluation errors/fallbacks | Monitors flag infrastructure |
| Control | Rule edits, actors, propagation latency | Governance and change compliance |

Keep metric labels low-cardinality—**flag key, variation, revision**. Never attach `userId`, email, `orderId`, or high-cardinality `tenantId` as Prometheus labels. Send detailed cohort analytics to event pipelines governed by privacy and sampling policies.

### 14.1. Common Pitfalls in A/B Experimentation

- Users flipping variations mid-session pollutes results.
- v2 receives different geographic traffic than A due to targeting rules, making raw totals incomparable.
- Multi-device users or changing anonymous IDs break stable assignment.
- Adjusting rollout percentages mid-test without recording markers or adjusting analysis.
- Watching conversion while ignoring p99 latency or rare but severe payment errors.
- Failing to align the **randomization unit** (user, tenant, device, request) with the unit of measurement.

Feature flags provide bucketing mechanics; experimental design and statistical interpretation still require sound methodology.

## 15. Flag Cleanup Lifecycle and Technical Debt Control

Adding 5 flags per sprint without cleanup leaves services buried in branches and untestable combinations after a year. With $N$ independent flags, there are up to **$2^N$ state combinations**, even if not all are reachable.

Recommended metadata and workflow:

~~~yaml
flagKey: checkout.discount-engine-v2
owner: checkout-team
type: release
createdAt: "2026-10-01"
expectedReviewAt: "2026-12-01"
targetFinalVariation: v2
cleanupIssue: "CHK-482"
rollbackDependencies:
  - "legacy pricing must still read historical orders"
~~~

This is an illustrative manifest. Once v2 stabilizes:

1. Confirm all production instances and relevant clients/consumers support v2.
2. Confirm no cohorts still require legacy and no historical flows depend on the old calculation path.
3. Promote v2 to the standard path in code.
4. Delete legacy `if`/`else` branches, rules, and obsolete flag configurations.
5. Run regression tests and deploy the cleanup.
6. Delete the flag from the control plane only after confirming no legacy runtimes/SDKs still query it; order depends on fallback policy.

Long-lived operational flags need not be deleted, yet still require periodic reviews of necessity, owners, runbooks, fallbacks, and permissions.

### 15.1. Signs a Flag Has Gone "Stale"

- At 100% ON for months with no plan to ever turn OFF.
- No code paths evaluate the flag anymore.
- Owner is unclear and the release ticket closed long ago without cleanup.
- Removing one variation changes behavior for zero running clients.
- Flag remains in dashboards with zero evaluation metrics.

Never auto-delete a flag just because zero requests hit it in 24 hours; monthly batch jobs or infrequently updated clients may still rely on it.

## 16. Testing Strategy for Feature Flags

### 16.1. Unit Testing ON and OFF Paths

Test every valid behavior and business invariant:

- Legacy produces the exact same output as before.
- V2 produces correct outputs for normal and boundary cases.
- Evaluation failures return the contracted fallback.
- Neither branch bypasses authentication, authorization, or validation.
- A request keeps the same flag decision throughout its transaction.

Example with a stub evaluator:

~~~java
final class FixedFlagEvaluator implements FeatureFlagEvaluator {
    private final String variation;

    FixedFlagEvaluator(String variation) {
        this.variation = variation;
    }

    @Override
    public FlagDecision evaluate(String key, FlagContext context) {
        return new FlagDecision(variation, "test-revision", "test");
    }
}
~~~

Each test forces a variation and verifies domain outputs. Unit tests do not need a live production flag service to prove routing logic.

### 16.2. Contract and Integration Tests

- V2 producer interacting with older consumers when backward compatibility is required.
- Event emitted while ON, then processed after toggling OFF.
- Multiple replicas temporarily holding unsynchronized snapshot revisions.
- Service restart while control plane is unreachable: verify fallback/snapshot behavior.
- DB migration in expand phase with both old and new write paths active.
- Transaction retries and idempotency when a flag changes between attempts.
- Cache staleness, missing flags, unrecognized variations, and mistyped targeting rules.

### 16.3. Load and Chaos Tests

- Ramp v2 across growing cohorts while observing CPU, connection pools, latency, and downstream capacity.
- Drop control-plane connectivity, break relay links, inject malformed or stale updates.
- Verify kill switches propagate to all Pods within budget.
- Hammer concurrent requests while rollout percentages shift.
- Verify no memory leaks or unintended remote SDK calls on hot paths.

**There is no need to test all $2^N$ combinations** when $N$ is large. Prioritize legal combinations per dependencies, strongly interacting flags, version boundaries, fallback paths, and core invariants. Keep active flag counts low through disciplined cleanup and clean boundaries.

## 17. Feature Flags and CI/CD

Reference pipeline structure:

~~~mermaid
flowchart LR
    CODE[Merge new code] --> CI[Build + test]
    CI --> DEPLOY[Deploy ON/OFF compatible code]
    DEPLOY --> HEALTH[Health / contract checks]
    HEALTH --> ALLOW[Internal cohort]
    ALLOW --> CANARY[Canary rollout]
    CANARY --> FULL[Full rollout]
    FULL --> CLEAN[Remove temporary flag]
    OBS[Metrics + alerts] --> CANARY
    OBS --> FULL
~~~

Safe release pipelines generally require:

- **Code deployed across all targets** before selecting v2, unless gateways/routing guarantee requests reach only v2-capable instances.
- Immutable artifact builds; config/flag changes carry audit trails separate from code deploys.
- Ability to keep the current deployment intact while reverting only the variation when backward compatibility holds.
- **Release gates** grounded in live metrics and risk-appropriate approvals.
- Never treating flag ON as sufficient reason to delete old code immediately while un-updated consumers/clients remain.

**Dark launches** can run new logic invisibly, yet cost and side effects must be weighed. Only "shadow" pure calculations or paths guaranteed not to mutate data or call third parties; never charge real payments twice for comparison.

## 18. Designing Flags When Data Changes Are Involved

A major hazard: turning a flag OFF cannot undo data already written in a new format.

### 18.1. Expand–Migrate–Contract

Suppose you migrate `order_status` from a single string column to a new state machine:

1. **Expand:** add the new schema while old code keeps working; deploy code capable of reading both representations.
2. **Migrate/backfill:** convert existing data, handle historical edge cases, and verify consistency.
3. **Release flag:** enable the new write path once all consumers understand it.
4. **Observe:** monitor data skew, consistency, and errors per variation.
5. **Contract:** once all older versions are retired, drop legacy fields or write paths via planned migration.

Never flip a flag ON the moment a new DB column appears if Pods or consumers cannot yet handle the new format.

### 18.2. State Machines and Historical Data

When an order is created under pricing policy v2, subsequent cancellations, refunds, or reconciliations must rely on **the committed amounts and policy version**, never recalculating using whatever variation is currently live. Persist necessary metadata on domain records or events to reconstruct business logic accurately.

### 18.3. Side Effects and "Shadow Traffic"

If a shadow path sends emails, generates invoices, or writes payments, it is no longer side-effect-free experimentation. Implement shadows via pure functions, sandboxed downstreams, or non-mutating comparison logs. All write paths require clear idempotency and ownership.

## 19. Feature Flags, Canary Deployments, and Blue-Green Deployments

| Mechanism | Unit of Control | Best Suited For | Limitations |
| --- | --- | --- | --- |
| **Feature flag** | User, tenant, request, or business variant | Toggling code paths inside running versions | Requires both branches compatible; flag lifecycle overhead |
| **Canary deployment** | Percentage of requests routed to a subset of instances/versions | Validating a new binary on limited traffic | Does not keep a user on the same logic path without sticky routing |
| **Blue-green deployment** | Switching traffic between two environments/versions | Fast release cutovers and infrastructure rollbacks | Still requires DB/schema compatibility |
| **Rolling deployment** | Replacing instances gradually | Zero-downtime deployments | Mixed versions coexist temporarily |

These strategies compose well. You can rolling-deploy a build containing v2 with the flag OFF; once all Pods are ready, enable v2 for a 1% cohort and ramp up. To canary runtime, JDK, or dependency upgrades, feature flags alone cannot validate binary-level risks.

Always verify compatibility when **old + new instances**, **flag ON + OFF**, and delayed messages coexist.

## 20. Common Design Mistakes

### Mistake 1: Using Flags to Bypass Security

For example, setting `enable-auth=false` or `skip-ownership-check=true` in production to "mitigate an incident."

**Consequence:** turns operational toggles into access-control vulnerabilities. Authorization must exist independently of feature flags; internal tool flags still require real identity and policy enforcement.

### Mistake 2: Remote Call on Every Evaluation

Checkout requests depend on the flag service at every step; when the flag service slows down, checkout stalls.

**Fix:** SDK local snapshots/caches with bounded TTLs, timeouts, resource caps, and intentional fallbacks.

### Mistake 3: Randomizing Per Request

Users see v2 in their cart and legacy at checkout, or retries execute a different algorithm.

**Fix:** deterministic subject bucketing, pinned decision snapshots, and persisted policy versions where business requires.

### Mistake 4: Unrestricted Flag Edit Permissions

Any developer can flip v2 to 100% of production traffic without auditing.

**Fix:** RBAC, owners, approvals for high-risk edits, actor/revision logging, and audited emergency paths.

### Mistake 5: Assuming Turning OFF Undoes Everything

Payments settled, events emitted, databases migrated—turning OFF reverts none of them.

**Fix:** persist versions in state, use idempotency, compensation, reconciliation, and migration/rollback plans.

### Mistake 6: Uncontrolled Flag Combinations

Deeply nested `if` statements create conflicting variants and untestable code.

**Fix:** bind one flag to one meaningful decision, declare dependencies explicitly, set expirations, and clean up stable release flags.

### Mistake 7: Targeting on Untrusted Data

Clients self-report `plan=enterprise` to unlock privileged features.

**Fix:** read identity/tenant attributes from verified server sources, while enforcing permissions at the authorization layer.

### Mistake 8: Zero Visibility into Production Snapshots

Some Pods still run an old revision while the dashboard claims the flag is "ON."

**Fix:** expose active revisions, config age, evaluation errors, propagation latency, and per-variation metrics.

### Mistake 9: Flag Drift Across Environments

Staging enables v2 while production has the same flag configured differently without visibility.

**Fix:** explicit environment governance, diff reviews, promotion workflows or GitOps, avoiding uncontrolled auto-sync.

### Mistake 10: Cleaning Up Too Early or Too Late

Deleting the OFF branch while old clients remain, or leaving a flag at 100% ON for years.

**Fix:** verify deployment/consumer/contract compatibility first, then clean up per schedule, owner, and review dates.

## 21. Real-World Scenario: Releasing a New Discount Algorithm

Suppose an e-commerce platform wants to roll out **Discount Engine V2**. Previously, certain promotions applied in inconsistent order. Product wants a gradual rollout while every checkout preserves payment-amount integrity.

### Preparation Phase

- Define input/output contracts for both V1 and V2.
- Create flag `checkout.discount-engine-v2` defaulting to `legacy`.
- Write tests covering discounts, taxes, rounding, currencies, expired promotions, and refunds.
- Separate pure calculation from order persistence and payment charging.
- Persist `pricingPolicyVersion` and the locked quote on order records for future reference.
- Build dashboards tracking the invariant `order.totalAmount == chargedAmount` and checkout failure rates.
- Ensure Payment trusts the locked amount instead of recalculating under live policies.

### Release Phase

1. Deploy a build containing both V1 and V2 with the flag OFF.
2. Enable v2 for internal staff or test tenants.
3. Open to 1% of users via deterministic bucketing—never per-request random.
4. Monitor amount discrepancies, p95 latency, refund flows, and abandoned checkouts.
5. While guardrails hold, ramp 5% → 25% → 50% → 100% on schedule.
6. If discrepancies arise, stop routing new requests to v2 and retain processed records for reconciliation and business remediation.
7. Once historical orders and refund paths support the new version, schedule cleanup of V1 and the flag.

### When the Flag Service Disconnects

If Order Service holds a valid last-known-good snapshot, use it within defined staleness rules. On cold start without a snapshot, use the **approved default** or reject operations if correctness cannot be guaranteed—never guess variations randomly.

If rollout halts mid-checkout, already-initiated flows must complete or enter investigation using their pinned quote/decision rather than switching engines mid-flight.

## 22. Design Checklist Before Enabling a Production Flag

1. **Meaning:** what exact behavior does the flag select? What invariants hold for ON/OFF/variations?
2. **Owner:** who owns the code, rollout, incident response, and cleanup?
3. **Targeting:** are rules built on trusted subject/tenant attributes? Are cohorts stable?
4. **Default:** what happens when config is missing or the flag service fails?
5. **Compatibility:** do service versions, schemas, and events work concurrently?
6. **Side effects:** are there irreversible transactions, payments, emails, or data writes?
7. **Metrics:** how are exposure, technical errors, and business guardrails measured?
8. **Capacity:** how much traffic, CPU, and downstream call volume does 10% of users generate?
9. **Change permissions:** who can ramp percentages, halt, or enable at 100%?
10. **Propagation:** how long do updates take to reach every instance, and is the kill switch rehearsed?
11. **Testing:** are ON, OFF, fallbacks, flag drift, retries, older consumers, and DB migrations tested?
12. **Cleanup:** when will the flag and legacy path be removed?

## 23. Self-Check Questions

**1. With feature flags, do changes never require redeployment?**  
No. New behavioral code must still be built and deployed first. Flags only select behavior already supported by the running binary.

**2. What is the difference between a 10% user rollout and a 10% request rollout?**  
10% of users selects a stable user cohort, where individual users may generate varying request counts. 10% of requests splits raw traffic and can send the same user down two paths unless sticky. Choose the unit matching your goal.

**3. Why not randomize on every flag evaluation?**  
Because requests from the same user or transaction can switch variations, corrupting UX and data; deterministic bucketing keeps behavior stable.

**4. Why store `pricingPolicyVersion` on orders?**  
Because refunds, disputes, and reconciliations happen later after the flag has changed. Downstream operations must follow the policy and values active when the transaction was created.

**5. Can flipping a flag OFF roll back a migration that dropped a DB column?**  
No. You need backward-compatible migrations, expand–contract, backfills, and dedicated data rollback plans.

**6. Can a feature flag be used to "hide" an admin API?**  
It can hide UI elements or features from segments, but never replaces server-side authentication, authorization, and resource checks.

**7. One service receives a flag update while another uses an older snapshot: what should happen?**  
Design compatible contracts, monitor config age/revisions, avoid coupling cross-service logic to simultaneous independent evaluations, and pass workflow/contract versions when required.

**8. When the control plane fails, should all flags default to OFF?**  
No universal default fits all flags. Release flags may use legacy, entitlements must avoid granting extra access, and newly written data formats may be unreadable by legacy paths. Design fallbacks per flag.

**9. When should a release flag be removed?**  
Once rollout goals are met, no callers/consumers require the old variation, and deleting legacy code breaks neither backward compatibility nor historical data handling.

**10. Why audit flag changes?**  
Because flag edits can alter production behavior immediately. Audits identify who changed what, in which environment, at which revision, why, and when—essential for incident response.

## References

- Martin Fowler — Feature Toggles (aka Feature Flags): https://martinfowler.com/articles/feature-toggles.html
- OpenFeature — Specification: https://openfeature.dev/specification/
- OpenFeature — Concepts: https://openfeature.dev/docs/reference/concepts/
- Google Cloud — Deployment strategies / progressive delivery concepts: https://cloud.google.com/architecture
- Microsoft Azure Architecture Center — Feature flags: https://learn.microsoft.com/en-us/azure/architecture/patterns/feature-flags
- AWS AppConfig — Feature flags and safe deployment: https://docs.aws.amazon.com/appconfig/latest/userguide/appconfig-creating-configuration-and-profile-feature-flags.html

**Takeaway:** Feature flags are tools for **controlling when and where behavioral changes take effect**. They deliver safe progressive delivery when paired with compatible code, stable cohorts, safe defaults, per-variation telemetry, governed edit permissions, and disciplined cleanup. Transaction safety, authorization, and data migrations remain independent architectural responsibilities.
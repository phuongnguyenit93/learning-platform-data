# Release Automation and Promotion Gate Criteria

In a microservices architecture, a small change passes through many steps: building a service, verifying API contracts with other services, creating a container image, updating configuration and infrastructure, running canary deployments, observing live traffic, and only then expanding the release. If every transition relies on a manual gut check of "looks fine," teams struggle to sustain delivery velocity while controlling risk.

**Release automation** turns the path of delivering new versions into a repeatable, evidence-backed sequence with explicit stopping conditions. **Promotion gate criteria** (go/no-go criteria) define the conditions deciding whether a version advances to the next stage or must pause, fix defects, or revert to a safe version.

Key point: automation does not mean blindly pushing code regardless of risk signals. A sound pipeline decides whether to **promote, hold, reject, or roll back** based on predefined data and policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish continuous integration, continuous delivery, continuous deployment, deployment, and release.
2. Decompose a microservice release pipeline into stages with clear inputs, outputs, and transition gates.
3. Design automated checks for source code, artifacts, API contracts, data compatibility, configuration, and operations.
4. Define promotion gates specifying metrics, thresholds, observation windows, minimum samples, data sources, and actions on indeterminate outcomes.
5. Apply progressive delivery strategies—canary, rolling update, or blue-green—aligned with risk.
6. Distinguish code rollback, traffic draining, feature-flag shutoff, and data recovery.
7. Propose auditing, selective manual approvals, override authority, and pipeline testing mechanisms.
8. Interpret telemetry to confirm a "new version is healthy" on live traffic rather than merely checking container startup.

## 2. Distinguishing Build, Deployment, Release, and Promotion

These terms are frequently conflated:

| Term | Meaning | Example |
|---|---|---|
| **Continuous Integration (CI)** | Frequently integrating changes, building, and running fast tests to catch bugs early. | Pull request runs unit tests, static checks, and contract tests. |
| **Continuous Delivery** | Every passing change stays in a releasable state; production promotion may still be an explicit decision. | Verified artifact is ready to promote from staging. |
| **Continuous Deployment** | Changes clearing all gates automatically deploy to production. | Successful merge triggers production rollout without per-release manual sign-off. |
| **Build** | Producing a deployable artifact. | `order-service` container image with a specific digest. |
| **Deploy** | Placing an artifact into an environment or instance group. | Running the new image on 10% of production pods. |
| **Release** | Making new behavior usable by users or consumers. | Enabling a feature flag for 5% of users. |
| **Promotion** | Advancing the exact same version to the next environment or traffic tier. | Canary 5% → 25% → 100%. |
| **Rollback / abort** | Stopping a faulty version from receiving traffic and restoring safe service. | Routing back to the stable ReplicaSet or switching traffic to blue. |

You can **deploy without releasing**: a service runs the new image while the feature flag stays OFF. You can also **release without deploying**: enabling behavior already present in the running image. Separating these two actions narrows the blast radius of each step.

In microservices, each service typically maintains an independent deployment lifecycle; however, genuine independence depends on **contract compatibility and sound data sharing**, not merely having its own CI pipeline.

## 3. Release Path Model

A typical flow:

~~~text
Developer commit / Merge
          |
          v
  [CI: lint, unit, static checks]
          |
          v
 [Build artifact + SBOM/provenance]
          |
          v
 [Verify artifact + security policy]
          |
          v
 [Integration & contract tests]
          |
          v
 [Deploy to test/staging]
          |
          v
 [Smoke, e2e, migration checks]
          |
          v
 [Production canary 5%]
          |
          v
 [Gate: health + metrics + sample]
          |
          +------ Fail ------> Stop / Roll back / Investigate
          |                        ^
          +------ Unknown ----> Hold (do not promote)
          |
          v
 [Production canary 25%]
          |
          v
 [Gate: health + metrics + dependencies]
          |
          v
 [Production rollout 100%]
          |
          v
 [Post-rollout observation + evidence]
~~~

Each gate node requires an **owner**, explicit criteria, and logged outcomes. A green checkmark on the final job is insufficient: a "deploy successful" job may confirm only that Kubernetes accepted the manifest or pods reached Ready; it does not prove order completion rates held steady.

### 3.1. Four Questions Every Gate Must Answer

1. **What is being protected?** Example: block images with unapproved critical CVEs; prevent breaking API contracts.
2. **What evidence is used?** Example: versioned test reports, live production telemetry comparing canary vs. stable.
3. **What defines passing?** Thresholds, observation windows, minimum sample counts, acceptable failure rates.
4. **What happens on failure or missing data?** Fail, hold, roll back, open an incident, or escalate to authorized owners.

Gates should mirror real risk: fast, cheap gates run early; expensive or production-dependent gates run later—prior to expanding blast radius.

## 4. Pipeline Design Principles

**Build once, deploy many times.** The exact verified artifact moves from test to staging to production. Avoid rebuilding independently per environment, as dependencies or compiler inputs can drift.

**Use immutable artifacts.** Pin container images by digest (e.g., `image@sha256:<digest>`), not merely mutable tags like `latest`. Track the exact commit, build config, and dependencies behind every artifact.

**Traceable outputs.** Every release records a release ID, commit SHA, image digest, executed checks, gate policy, approver or automated decision, deployment status, and observation window.

**Separate secrets from artifacts.** Never bake credentials into images or print them in CI logs. Inject secrets via environment-scoped secret managers with strict access controls.

**Limit concurrent changes per target.** Two rollouts modifying the same service or executing database migrations concurrently invalidate canary comparisons; enforce concurrency locks.

**Idempotent and safely resumable.** Rerunning a failed job must never create a second artifact with different bytes under the same identifier, duplicate migrations, or erase audit history.

**Separate build pipelines from release orchestration.** Builds determine whether an "artifact is eligible," while rollout orchestration determines whether "this version operates safely in the target environment."

**Always provide stop controls.** Pipelines must support pause, abort, rollback, incident freeze locks, and clear intervention privileges.

## 5. Pre-Artifact Quality Gates

Early checks should give fast, actionable feedback:

- **Source quality:** agreed formatter/linting, compilation, essential static analysis.
- **Unit tests:** business rules, DTO mappings, error handling, edge cases.
- **Build reproducibility:** locked dependency and plugin versions; verify artifacts build from the intended commit.
- **Secret scanning:** catch committed credentials/tokens and sensitive config files.
- **Dependency/security scanning:** evaluate dependencies, licenses, and vulnerabilities against policy.
- **Container configuration:** run with least privilege, expose proper ports, define liveness/readiness probes.
- **Infrastructure validation:** lint/validate manifests, policy-as-code, config schemas, and IAM permissions.

Not every tool warning must unconditionally block releases. Policies should weigh severity, exploitability, runtime context, and provide **time-bound exceptions with named approvers and evidence**. Exceptions must never become the default shortcut whenever teams are rushed.

### Artifact and Provenance

Minimal release record:

~~~yaml
release:
  service: order-service
  sourceCommit: "8cf13b0"       # Illustrative example
  artifactDigest: "sha256:<verified-digest>"
  buildPipelineRun: "ci-1842"
  manifestRevision: "deploy-723"
  contractTestRun: "contract-912"
  policyVersion: "release-gates-v3"
  targetEnvironment: "production"
~~~

Values above are illustrative data. In production systems, digests must be real values confirmed by the registry; never pass placeholders as deploy inputs. For high-assurance supply chains, sign artifacts, generate SBOMs, verify provenance/attestations, and restrict deployment controllers to trusted origins.

## 6. Cross-Microservice Integration Gates

A core challenge in microservices is that services run disparate versions concurrently. Checking "service A runs" does not prove A interoperates with B, C, and un-upgraded consumers.

### 6.1. Contract Tests

Example:

~~~text
Checkout v14 --HTTP--> Pricing v7
Checkout v14 --gRPC--> Inventory v9
Checkout v14 --events--> Analytics v4
~~~

Gates must check critical contracts:

- URLs, HTTP methods, status codes, and response schemas for REST.
- Protobuf field numbers, types, and versioning rules for gRPC.
- Topics, event names, schemas, and semantics for Kafka/RabbitMQ.
- Error formats, timeouts, idempotency, and required/optional shifts.
- Whether un-upgraded consumers still parse new messages/responses.

**Consumer-driven contract tests** catch a provider changing a field consumers rely on even when provider unit tests stay green. Version contracts and bind them to actual deployable artifacts/commits.

### 6.2. Backward Compatibility

Safe changes expand before contracting:

~~~text
Step 1: Provider adds an optional field or new endpoint.
Step 2: Old and new consumers both operate cleanly with the new provider.
Step 3: Consumers migrate to the new usage.
Step 4: Monitor adoption and confirm legacy path usage drops.
Step 5: Retire legacy path once zero dependent consumers remain.
~~~

Removing fields, changing semantics, altering types, or tightening requirements can break older coexisting instances. Gates must test **version combinations that can coexist during rollout**, not merely "latest with latest."

### 6.3. Production-Like Integration Tests

A concise, high-value suite:

1. Order API calls Inventory using real protocols and test-environment auth.
2. Events publish and consumers decode schemas; consumer failures do not drop messages.
3. Timeouts, retries, and duplicate requests cause no unauthorized duplicate side effects.
4. Database transactions commit/roll back properly when dependencies fail.
5. Health checks detect unready services even when processes remain alive.

Bind results to exact artifact versions and infrastructure. If environment tests fail due to an unavailable dependency, mark them "indeterminate" and triage separately; never count skipped tests as green.

## 7. Database Migrations as an Explicit Gate

Databases are often shared across application versions during rolling updates. Changing schemas out of order breaks running code even when each binary works individually.

The **expand–migrate–contract** method:

~~~text
Current schema
    |
    v
EXPAND: add compatible tables/columns/indexes
    |
    v
DEPLOY: new version handles old/new schemas
    |
    v
MIGRATE: controlled data backfill
    |
    v
SWITCH: flip read/write paths, monitor outcomes
    |
    v
CONTRACT: drop legacy columns/paths only when zero consumers remain
~~~

Related gates:

- Migrations are versioned and tested against representative data and volumes.
- Preflight checks verify sufficient permissions, storage, and execution window.
- Long migrations batch work or execute off the critical response path by design.
- Data recovery plans and verified backups exist where risk demands.
- Old and new app binaries coexist smoothly on the schema throughout transition.
- Destructive steps dropping data or legacy columns have separate gates rather than running automatically inside canary jobs without sufficient evidence.

**Image rollbacks do not reverse data migrations.** If a new version wrote data in a new format, reverting pods to an old image may still fail. Release records must distinguish reversible steps from steps requiring roll-forward, compensation, or controlled restoration.

## 8. Deployed Does Not Mean Ready to Serve

Before shifting traffic, orchestrators must verify:

- New pods/processes stay running without restart loops.
- **Readiness** proves instances can serve traffic; liveness indicates only when a stuck process needs restarting.
- Startup probes or boot timeouts accommodate warm-up needs.
- Service discovery and routes point accurately to new workloads.
- Essential dependencies—databases, brokers, caches, config services—are healthy.
- Sufficient healthy replicas exist to absorb traffic shifts.
- Required data initialization, cache warm-up, or migrations completed.

Illustrative partial Kubernetes readiness manifest:

~~~yaml
containers:
  - name: order-service
    image: registry.example.invalid/order-service@sha256:<digest>
    ports:
      - containerPort: 8080
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
~~~

This is a conceptual snippet: replace image digest placeholders with real values and configure readiness/liveness paths to match Spring Boot Actuator/application specifics. Probes should reflect genuine readiness without turning brief downstream hiccups into cascading restart storms.

## 9. Progressive Delivery Strategies

There is no need to expose 100% of users to a new version the instant a build completes.

| Strategy | How It Works | Key Considerations |
|---|---|---|
| **Rolling update** | Replaces old instances incrementally with new ones. | Easy orchestrator support; partial traffic hits new versions during transition. |
| **Blue–green** | Prepares two equivalent fleets/environments, then flips routing. | Fast traffic cutover; mind sessions, state, DB schemas, and double-capacity cost. |
| **Canary** | Routes a small traffic slice to the new version, measures, then ramps up. | Limits blast radius; requires sufficient request volume and representative samples. |
| **Feature flag rollout** | Keeps one artifact while toggling behavior for targeted cohorts. | Separates deploy from activation; manage flag debt, cohorts, and side-effect ordering. |
| **Shadow traffic** | Mirrors requests for observation without serving shadow outputs. | Must never cause duplicate side effects, data leaks, or uncontrolled load spikes. |

Example production canary sequence:

~~~text
Stable v1: 100%, Canary v2: 0%
             |
             v
Stable 95%, Canary 5%   -- Observe 10-minute window
             |
             v
Stable 75%, Canary 25%  -- Observe 15-minute window
             |
             v
Stable 50%, Canary 50%  -- Observe 15-minute window
             |
             v
Stable 0%, Canary 100%  -- Post-rollout monitoring
~~~

Percentages and windows are **policy examples**; choose them based on traffic volume, risk, time-to-detect, and rollback speed. A service handling only a few requests per minute needs longer windows or alternative validation strategies.

## 10. Promotion Gates Must Be Deterministically Structured

"Canary looks okay" is far too vague. An automated policy needs at minimum:

| Component | What to Specify |
|---|---|
| **Target** | Service, version, environment, cohort, rollout step, and traffic share. |
| **Signal** | Availability/success rate, HTTP/gRPC errors, p95/p99 latency, saturation, business KPIs, dependency health. |
| **Baseline** | Comparison against stable fleet, SLOs, or historical equivalent traffic. |
| **Threshold** | Absolute caps and/or allowable delta relative to baseline. |
| **Observation window** | Continuous collection duration, e.g., 10–15 minutes. |
| **Minimum sample** | Request volume needed to decide; optionally scoped to key endpoints/cases. |
| **Data freshness** | Telemetry must be recent; silent collector outages must not look healthy. |
| **Failure action** | Hold, abort, roll back, disable feature flag, open incident. |
| **Unknown action** | On insufficient samples or ambiguous data: hold rollout, investigate, or require approval. |
| **Owner/evidence** | Versioned policy, accountable owner, query/results, and deployment ID. |

**Technical metrics are only half the picture.** For payments, checkout, or authentication, business KPIs like successful transaction completion rates are vital signals; Ready containers and low 5xx counts never prove business logic is sound.

### 10.1. Golden Signals and Business Signals

Common metrics:

- **Latency:** p95 or p99 on key routes compared with stable and SLOs.
- **Errors:** 5xx, gRPC failures, timeouts, open circuit breakers, exhausted retries.
- **Traffic:** total request count, actual traffic share, request mix distribution.
- **Saturation:** CPU, memory, pod restarts, thread/connection pools, queue lag, pending jobs.
- **Business correctness:** completed orders, successful charges, failed events, data mismatches, or duplicate side effects.
- **User experience:** client error rates, elevated wait times, or abnormal fallback triggers.

Never gate on a single metric. Instant responses returning errors to most users yield great latency yet awful outcomes. A canary with zero errors across three total requests lacks sufficient evidence.

## 11. Example 5% → 25% Promotion Policy

Suppose `order-service` runs two versions:

- Stable `v1` serves 95% of requests.
- Canary `v2` serves 5% of requests.
- Total traffic over a 10-minute window: roughly 20,000 requests.
- Expected canary volume is ~1,000 requests; measure actual traffic rather than trusting nominal 5%.

Example hypothetical gate rules:

| Condition | Advance Gate | On Failure |
|---|---|---|
| **Readiness** | All routed canary replicas are Ready with no CrashLoops or abnormal restarts. | HOLD/ABORT depending on fault. |
| **Sample size** | At least 800 canary requests within the window. | HOLD, keep observing. |
| **Metric freshness** | Data lag within bounds, proper labels distinguishing canary/stable. | HOLD, fix telemetry. |
| **5xx errors** | Canary 5xx ≤ 1% **and** exceeds stable by ≤ 0.5 percentage points. | ABORT if sample/confidence qualifies. |
| **p95 latency** | Canary p95 ≤ 400 ms **and** ≤ 25% higher than stable. | HOLD or ABORT per delta and policy. |
| **Business KPI** | No significant drop in checkout completion; zero pricing/data correctness bugs. | ABORT immediately on severe correctness defects. |
| **Infrastructure risk** | No OOMs, connection/queue lag saturation, or cluster incidents. | HOLD/ABORT. |
| **Active incidents** | No concurrent incident skewing measurements in scope. | HOLD. |

These are **illustrative values**, not universal standards. Defining "significant increase" requires concrete statistical rules or business thresholds. At low traffic, error rates fluctuate wildly: a couple of errors swing percentages dramatically. Combining absolute caps, baselines, and minimum sample thresholds prevents baseless choices, though it never eliminates all statistical uncertainty.

### Simple Math to Clarify Thresholds

Suppose:

~~~text
Stable:  19,000 requests, 57 5xx errors  -> 0.30%
Canary:  1,000 requests, 12 5xx errors   -> 1.20%

Canary absolute threshold:               1.00%
Delta threshold vs. stable:             +0.50 percentage points
Observed delta:                         +0.90 percentage points
~~~

The canary **fails** both illustrative checks. The gate can abort assuming valid data, comparable traffic, and policy confidence. Conversely, if canary received only 20 requests with zero errors, never conclude "100% success, promote!": sample size is insufficient.

**Distinguish percentage points from relative percentages:** moving from 0.30% to 1.20% is an increase of **0.90 percentage points**, equivalent to a 300% relative increase over 0.30%. State units explicitly in policies and dashboards to avoid misconfigured thresholds.

### Avoid Conflating Stable and Canary Traffic

Canaries must receive representative traffic. If the new version serves only a quiet region or test accounts skipping new paths, clean numbers fail to predict broad rollout safety. Verify:

- Endpoint distribution parity between stable and canary.
- Region, device, client tier, time-of-day, and payload scale parity.
- Whether sticky sessions skew sample cohorts.
- Whether critical modified code paths actually executed during the window.
- Whether a shared downstream outage affects both cohorts equally.

## 12. Three Decision States: PASS, FAIL, UNKNOWN

A binary "pass/fail" automated gate mishandles incomplete telemetry. A safer model uses three states:

~~~text
                        +-----------------------------+
                        | Check prerequisites         |
                        | build, tests, config, health|
                        +--------------+--------------+
                                       |
                            Failed?    +----> FAIL -> ABORT
                                       |
                                       v
                        +-----------------------------+
                        | Collect metrics in window   |
                        +--------------+--------------+
                                       |
                            Insufficient data?
                                       +----> UNKNOWN -> HOLD
                                       |
                                       v
                        +-----------------------------+
                        | Apply thresholds & policy   |
                        +--------------+--------------+
                                       |
                        +--------------+--------------+
                        |                             |
                       PASS                          FAIL
                        |                             |
                        v                             v
                    PROMOTE                    ABORT/ROLLBACK
~~~

Meanings:

- **PASS:** all mandatory checks verified with sufficient evidence; safe to advance.
- **FAIL:** one or more conditions breached; halt, drain traffic, or roll back per severity.
- **UNKNOWN:** telemetry missing, insufficient traffic, query timeouts, newly booted pods, or skewed measurements from an incident; **never auto-promote**.

Beyond those three gate outcomes, orchestrators track rollout states such as `PENDING`, `RUNNING`, `PAUSED`, `ROLLING_BACK`, and `COMPLETED` to prevent re-triggering conflicting actions.

### Gate Timeouts

Gates must not wait forever. For instance, wait at most 45 minutes to gather 800 requests. If 45 minutes elapse without sufficient samples, emit UNKNOWN with reason `INSUFFICIENT_TRAFFIC` so the owner decides whether to extend observation, generate synthetic tests, or cancel the rollout. Never flip to PASS merely because a wait timer expired.

## 13. Policy as Data, Not Memory

Illustrative manifest (pseudo-YAML, **not direct syntax for any specific tool**):

~~~yaml
apiVersion: delivery.example/v1
kind: PromotionPolicy
service: order-service
environment: production

steps:
  - trafficPercent: 5
    observation:
      window: 10m
      maximumWait: 45m
      minCanaryRequests: 800
      maxMetricAge: 2m
    prerequisites:
      minReadyReplicas: 2
      requireContractTests: true
      requireMigrationCompatibility: true
    checks:
      - name: http-5xx
        absoluteMaxPercent: 1.0
        maxDeltaPercentagePointsVsStable: 0.5
      - name: request-p95
        absoluteMaxMillis: 400
        maxRatioVsStable: 1.25
      - name: checkout-correctness
        requirement: NO_CRITICAL_REGRESSION
    onPass: PROMOTE_TO_25_PERCENT
    onFail: ABORT_AND_ROUTE_TO_STABLE
    onUnknown: HOLD_AND_NOTIFY_OWNER

  - trafficPercent: 25
    observation:
      window: 15m
      maximumWait: 60m
      minCanaryRequests: 2500
    onPass: PROMOTE_TO_100_PERCENT
    onFail: ABORT_AND_ROUTE_TO_STABLE
    onUnknown: HOLD_AND_NOTIFY_OWNER
~~~

Real pipelines bind policies to release IDs, deployment targets, metric endpoints, query languages, window start times, and policy versions. Orchestrators interpret real attributes rather than fictional YAML fields. Implementation can pair GitHub Actions/GitLab CI/Jenkins with Kubernetes controllers or progressive delivery tools chosen to match your architecture.

### 13.1. Orchestrator-Independent Decision Function

Pseudocode:

~~~text
evaluate(rollout, policy, metrics):
    if !rollout.versionMatchesExpected:
        return FAIL("VERSION_MISMATCH")

    if rollout.readinessFailed:
        return FAIL("NOT_READY")

    if metrics.queryUnavailable or metrics.tooOld:
        return UNKNOWN("METRICS_UNAVAILABLE")

    if metrics.canaryRequests < policy.minCanaryRequests:
        return UNKNOWN("INSUFFICIENT_TRAFFIC")

    if metrics.criticalBusinessRegression:
        return FAIL("BUSINESS_CORRECTNESS")

    if metrics.errorRate > policy.errorAbsoluteMax:
        return FAIL("ERROR_RATE")

    if metrics.errorRate - metrics.stableErrorRate >
            policy.maxErrorDelta:
        return FAIL("ERROR_REGRESSION")

    if metrics.latencyP95 > policy.latencyAbsoluteMax:
        return FAIL("LATENCY_SLO")

    if metrics.latencyP95 >
            metrics.stableLatencyP95 * policy.maxLatencyRatio:
        return FAIL("LATENCY_REGRESSION")

    if !metrics.requiredDependenciesHealthy:
        return FAIL("DEPENDENCY_HEALTH")

    return PASS("PROMOTION_ELIGIBLE")
~~~

This function illustrates core logic without replacing statistical rigor, sampling analysis, or cohort stratification. Real policies compare values using explicit units, guard against division by zero, ensure canary/stable comparability, and log complete decision evidence.

## 14. Reading Metrics Accurately in Automated Gates

Common pitfalls when wiring monitoring into automated decision engines:

### 14.1. Missing Data Does Not Equal Zero

An empty query series might reflect zero traffic, wrong label names, scrape failures, or dead collectors. If evaluators coerce empty series into `0 errors`, canaries look healthy despite zero telemetry. Distinguish:

- Zero errors across **N recorded requests**.
- Zero incoming requests.
- Requests arrived, yet telemetry failed to record them.
- Data has not refreshed within freshness bounds.

### 14.2. Compute Rates Over Matching Denominators

HTTP 5xx error rates should reflect:

~~~text
error_rate =
    canary 5xx requests in window
    -----------------------------
    total canary requests in same window
~~~

Standardize which requests count: whether health probes, scrape endpoints, synthetic traffic, or client-canceled requests are excluded. Never compare a canary denominator including health checks against a stable denominator excluding them.

### 14.3. Watch Tail Latency Instead of Averages

Latencies follow skewed distributions. Slow tail requests degrade user experience even when p50 stays flat. p95/p99 metrics matter, provided request volume is sufficient. For histogram metrics, configure buckets aligned with latency SLOs; avoid estimating percentiles near thresholds from overly coarse buckets.

### 14.4. Data Freshness and Integrity

Gates should verify:

- Correct labels separating version/canary/stable.
- Data timestamps start **after** the new version began receiving traffic.
- Queries do not read stale pre-rollout caches.
- Collection remains healthy across both stable and canary fleets.
- Telemetry drop rates have not spiked unexpectedly.
- Metric request counts align with gateway/mesh traffic measurements.

Telemetry is operational evidence, yet telemetry pipelines can break. Verifying "measurement integrity" must precede interpreting KPIs.

## 15. Health Gates, Readiness, and Alerts

Probes serve distinct purposes:

- **Startup probe:** grants warm-up time without premature restarts.
- **Readiness probe:** removes unready pods from traffic rotation.
- **Liveness probe:** detects wedged processes requiring genuine restarts.
- **Application smoke test:** checks one simple journey end-to-end post-deploy.
- **Synthetic probe:** injects safe test requests to catch failures even during low live traffic.

Never turn liveness probes into transient dependency checks that trigger restart storms. Passing readiness does not prove checkout or payment flows work. Gates should blend technical health with success rates, business metrics, and dependency monitoring.

### Halting Rollouts During Active Incidents

When an incident hits the same cluster or shared dependency, canary signals turn noisy while expanding traffic increases risk. Policies can HOLD rollouts during active incidents—unless an approved emergency fix moves through a dedicated controlled path.

## 16. Keeping Automated Rollbacks Safe

Rollback is a real operational mutation requiring clarity on what reverts cleanly and what cannot unwind automatically.

### 16.1. What Rollback Can Do

- Route traffic from canary back to stable.
- Scale down or retire faulty canary pods to stop serving requests.
- Flip feature flags OFF to halt faulty code branches.
- Restore prior manifest/config revisions if managed and safely reversible.

### 16.2. What Rollback Cannot Do

- Automatically undo database schema/data migrations.
- Recall already-published messages or sent emails.
- Erase external side effects committed at payment providers.
- Restore overwritten caches or mutated data without a dedicated plan.
- Guarantee legacy clients can read data persisted by the new version.

Make "rollback readiness" a pre-deploy gate: legacy versions remain compatible with current schemas; migrations use expand–contract; critical side effects enforce idempotency/compensation. Where rollback is impossible, prepare conditional roll-forward plans with appropriate approvals.

### 16.3. Verifying Rollback Success

Never stop at exit code 0 from a rollback command. Verify:

1. Traffic routing genuinely returned to the stable version.
2. Stable replicas are Ready with sufficient capacity for 100% load.
3. Error rates and latencies returned to acceptable ranges.
4. Zero new requests hit the faulty version.
5. In-flight requests, queued messages, and indeterminate transactions follow recovery policy.
6. Release records document cause, timestamp, and recovery evidence.

## 17. Feature Flags and Feature Activation

Feature flags separate "code is deployed" from "users experience new behavior." A rollout can proceed as:

~~~text
Deploy image v2 to 100% of pods
        |
        v
Flag OFF: legacy behavior continues serving
        |
        v
Flag ON for internal employees
        |
        v
Flag ON for 1% -> 10% -> 50% -> 100%
        |
        v
Clean up flag once stable
~~~

Feature activation gates must evaluate **new behavior by cohort**, not merely compare image versions. If v2 runs on 100% of pods while only 1% of requests have the flag ON, image-level metrics dilute feature metrics across the 99% untouched baseline.

Considerations:

- Track cohorts/segments safely without creating high-cardinality labels or leaking PII.
- Evaluate flags before sensitive side effects; verify flipping OFF actually halts the buggy path.
- Define fail-safe defaults if the flag service becomes unreachable.
- Never use flags merely to skip required migrations or mask data incompatibility.
- Assign owners, expiration dates, and cleanup schedules to every release flag.

## 18. Managing Cross-Service Changes

Release automation for one service can run independently, yet cross-service interactions require coordination.

Example: an Order v5 enhancement depends on Pricing v8:

~~~text
Pricing v7 -> Pricing v8 (adds optional field)
                   |
                   v
Contract tests: both Order v4 and v5 compatible
                   |
                   v
Deploy Pricing v8
                   |
                   v
Deploy Order v5
                   |
                   v
Confirm zero consumers remain on legacy path
~~~

Model dependencies via **compatibility readiness** rather than a blanket "deploy everything together" list. A service's code may be ready yet blocked from promotion until a provider reaches a compatible version or a dependency's feature flag turns on.

Evidence should include:

- Provider/consumer contract matrix covering coexisting versions.
- Ordering of database schema and event schema migrations.
- Active backward-compatible adapters.
- Message schema compatibility and retry behavior while legacy consumers run.
- Recovery plans if only part of a multi-service rollout succeeds.

If every microservice must release in lockstep, delivery coupling has crept into the system; refactor contracts and boundaries to restore independent deployment.

## 19. Environments and Configuration: Promote Artifacts, Validate Configs

The same image runs across staging and production under different configurations. Pipelines must manage:

- Versions of deployment manifests or GitOps repositories.
- Environment-specific settings: endpoints, resource limits, replica counts, timeouts, rate limits, feature flags.
- Secrets injected via access-controlled managers, absent from build logs.
- Network policies, service accounts, database/topic permissions.
- Monitoring/alerts and scrape/trace exporters configured before shifting traffic.
- Guards against conflicting settings, such as client timeouts shorter than expected response durations or undersized connection pools.

A configuration edit is a production change deserving gates comparable to code edits. GitOps controllers reporting "synced" confirm only declarative state convergence—never user health or business correctness.

## 20. Automation in GitHub Actions/GitLab/Jenkins and Rollout Controllers

Typically, CI systems excel at building, testing, and publishing artifacts, while deployment controllers or progressive delivery engines excel at shifting traffic percentages and orchestrating rollbacks.

~~~text
CI System
  ├─ Build and test
  ├─ Produce immutable image + provenance
  ├─ Publish artifacts
  └─ Open deployment change / trigger release
                         |
                         v
                Deployment Controller
                  ├─ Deploy canary
                  ├─ Query monitoring
                  ├─ Evaluate promotion gates
                  ├─ Shift traffic
                  └─ Abort / Rollback / Finish
                         |
                         v
                   Audit/Release Log
~~~

Pseudocode workflow:

~~~yaml
# Illustrative YAML sketch; not directly usable as a
# GitHub Actions or Kubernetes workflow file.
pipeline:
  on: merge-to-main

  stages:
    - name: ci
      run:
        - compile
        - unit-test
        - secret-scan
        - dependency-policy

    - name: package
      requires: [ci]
      run:
        - build-immutable-image
        - create-sbom-and-provenance
        - sign-and-publish-artifact

    - name: integration
      requires: [package]
      run:
        - provider-consumer-contract-tests
        - database-migration-compatibility
        - integration-tests

    - name: staging
      requires: [integration]
      run:
        - deploy-same-artifact
        - smoke-tests
        - verify-observability

    - name: production
      requires: [staging]
      run:
        - rollout-canary
        - evaluate-promotion-policy
        - promote-or-abort
        - post-rollout-observation
~~~

In real implementations, enforce version bindings: every stage handles the exact same artifact digest; rollout state transitions persist durably; concurrent runs never mutate the same target; publish/production deploy permissions stay separate from code-write or secret-read privileges.

## 21. Selective Manual Approvals

Not every release warrants a meeting; nor should every high-risk change push automatically without oversight.

Tier by risk:

| Change Category | Example | Decision Approach |
|---|---|---|
| Low risk | Updating log categories, internal refactors, adding default-OFF feature flags | Fully automated via CI, contracts, and rollout gates. |
| Medium risk | Tuning timeouts, caching, bumping client-facing dependencies | Stricter gates, longer canaries, owner actively watching. |
| High risk | Major protocol shifts, payments, auth, compatibility-breaking migrations | Responsible human approval, rehearsals, clear rollback/roll-forward plans. |
| Emergency | Hotfixes restoring production incidents | Expedited path with scoped permissions and full audit; retain core minimal checks. |

Approvals must bind to a **specific version**, concrete test evidence, and a validity window; never approve a mutable tag whose underlying artifact can change. Gate override permissions must be restricted, justified, and audited—never an arbitrary "force pass" button.

## 22. Recording Evidence and Auditability

Every release should answer:

1. **What was released?** Commit, artifact digest, manifest/config versions, feature flags.
2. **Who or what initiated it?** Trigger, pipeline run, approvers, owning team.
3. **Where was it deployed?** Environment, region/zone, cluster, namespace, service, cohort.
4. **Which gates did it clear?** CI runs, contract tests, migration readiness, security policies, smoke tests.
5. **Why was it promoted?** Observed metrics vs. baseline, observation window, sample size, policy version.
6. **What was the outcome?** Traffic served, errors, latencies, business KPIs, rollback/hold or completion.
7. **Were any gates overridden?** Reason, expiration, approver, compensating controls.

Example partial audit record:

~~~json
{
  "service": "order-service",
  "releaseId": "rel-2026-11-12-004",
  "artifactDigest": "sha256:<verified-digest>",
  "environment": "production",
  "step": "5-percent-to-25-percent",
  "policyVersion": "release-gates-v3",
  "observationWindow": "10m",
  "canaryRequestCount": 1000,
  "stableErrorPercent": 0.30,
  "canaryErrorPercent": 1.20,
  "decision": "FAIL",
  "action": "ABORT_AND_ROUTE_TO_STABLE",
  "reason": "ERROR_RATE_REGRESSION"
}
~~~

In production, records carry real digests, accurate timestamps, traceable links to metric queries, and rollout controller states. Exclude tokens, customer payloads, and sensitive PII from audit logs. Audit trails record technical and operational evidence, not raw request dumps.

## 23. Testing the Pipeline and Recovery Paths Themselves

A green pipeline is not automatically a safe pipeline. Test failure modes of gates and rollouts:

| Scenario | Expected Behavior |
|---|---|
| Unit or contract test fails | Artifact is blocked from promotion. |
| Staging and production image digests differ | Halt and demand artifact re-verification. |
| Canary pods fail Readiness | Receive zero traffic or abort per policy. |
| Zero canary requests observed | UNKNOWN/HOLD; never treat 0 errors as PASS. |
| Monitoring query times out / data missing | UNKNOWN/HOLD; never promote. |
| 5xx or p95 breaches threshold | FAIL; drain traffic/roll back per policy. |
| Business KPI drops despite normal 5xx | FAIL when detected by correctness gate. |
| Controller restarts mid-rollout | Resumes state from persisted release record without duplicating traffic shifts. |
| Two pipelines run for the same service | Serialized or isolated; never mix rollout metrics. |
| Rollback with expanded database | Stable remains compatible; verify recovery health. |
| Schema-breaking DB migration | Avoid blind auto-rollback; switch to dedicated recovery plan. |
| Feature flag service disconnects | Behaves per designed default; never widens exposure automatically. |
| Collector delivers delayed metrics | Evaluates only once window and freshness qualify. |
| Shared dependency hits an incident | HOLD or abort per policy; avoid misdiagnosing canary. |

**Rehearse rollbacks** prior to high-risk changes. Knowing how to run a traffic-shift command is insufficient; measure recovery time (RTO), residual data quality, in-flight request behavior, and business side effects.

### Fixture-Based Gate Testing

For a policy evaluator consuming metric inputs:

~~~text
Case A: sufficient samples, all thresholds met => PASS
Case B: low samples, 0 errors                  => UNKNOWN
Case C: stale metrics                          => UNKNOWN
Case D: high 5xx with sufficient samples       => FAIL
Case E: rollout version mismatch               => FAIL
Case F: business correctness failure           => FAIL
~~~

These tests verify decision logic rather than merely checking that tools run. Follow unit tests with integration tests against real or simulated telemetry and rollout controllers to confirm queries and actions work end-to-end.

## 24. Common Mistakes

1. **Treating green CI as sufficient for production:** ignores live traffic and real dependencies. Enforce runtime KPI gates.
2. **Using mutable `latest` tags:** identical names resolve to differing bytes. Pin digests and record provenance.
3. **Testing only latest versions:** misses contract breaks during mixed-version coexistence. Test version matrices.
4. **Too little canary traffic:** concluding "0 errors" with almost no requests. Enforce minimum samples and max wait times.
5. **Treating missing metrics as zero:** promotes blindly when monitoring breaks. Enforce UNKNOWN → HOLD.
6. **Relying solely on CPU or readiness:** lacks proof of user-facing correctness. Add application SLIs and business invariants.
7. **Shipping without pre-planned rollbacks:** discovers schema/data incompatibility mid-incident. Design expand–contract and rehearse.
8. **Equating image rollback with transaction rollback:** payment/event side effects do not vanish. Use idempotency and reconciliation/compensation.
9. **Jumping to 100% after one minute at 5%:** misses delayed failures. Choose observation windows matched to the system.
10. **Ungoverned gates lacking owners or policy versions:** impossible to explain why releases advanced. Persist decisions and evidence.
11. **Forcing manual approval on every change:** bottlenecks delivery and breeds rubber-stamping. Adopt risk-based automation.
12. **Letting manual overrides bypass all checks:** creates unverified exposure. Keep overrides rare, justified, time-bound, and audited.
13. **Running concurrent deployments that pollute metrics:** obscures which version broke. Serialize and isolate rollouts.
14. **Assuming 100% traffic means job done:** bugs surface as caches expire, batches run, or traffic peaks. Keep post-rollout observation active.

## 25. Migration Path from Manual Service Deployments

**Step 1 — Define targets:** document SLOs/SLIs and unacceptable service risks (e.g., lost orders, error/latency budgets, dropped messages, duplicate payments).

**Step 2 — Map current delivery:** trace merge to production—actors, manual stops, recurring failures, and sources of truth for images and configs.

**Step 3 — Standardize artifacts:** build immutable images per commit with digests/provenance; never rebuild during promotion. Separate secret management.

**Step 4 — Automate upstream checks:** compilation, unit, contract, integration, security, schema migration, and manifest checks. Separate mandatory gates from conditional advisories.

**Step 5 — Standardize readiness/staging:** verify app readiness, core smoke paths, and version/cohort-level canary vs. stable telemetry.

**Step 6 — Express policies as data:** version thresholds, windows, minimum samples, freshness rules, PASS/FAIL/UNKNOWN actions, and owners.

**Step 7 — Introduce small canaries:** route a narrow slice of traffic, record start time, and watch both technical and business signals.

**Step 8 — Automate decisions:** promote only on sufficient evidence; hold on indeterminate data; abort/roll back on defined anomalies.

**Step 9 — Verify recovery and audits:** rehearse rollbacks, log release records, verify stable health post-rollback; handle DB/message side effects explicitly.

**Step 10 — Expand scope cautiously:** extend to additional services/environments once telemetry proves reliable; tune policies from real incidents and traffic shifts.

A truly successful automated rollout proves **which version** ran, **how much traffic** it served, **which metrics** justified advancing, and **how to revert** if stop triggers fired.

## 26. Case Study Exercise

You own `checkout-service`. Current pipeline: merge to `main` → unit tests → build Docker image → deploy 100% to production. The team wants automated canary progression 5% → 25% → 100%.

System context:

- Checkout calls Inventory and Payment over HTTP.
- Checkout emits `OrderCreated` events to Notification Worker.
- An `orders` database table is shared by v1 and v2 during rollouts.
- Average traffic is 30,000 requests per 15 minutes, dropping significantly during off-peak hours.
- Available metrics: request count, 5xx, p95 latency, timeouts, queue lag, and checkout completion rate.
- Version v2 adds a new column and alters the `OrderCreated` event format.

**Questions:**

1. Which build/test checks should block deployment to staging?
2. How should compatibility between v1 and v2 be verified across the database and events?
3. Define a 5% gate specifying observation window, minimum sample, baseline, and PASS/FAIL/UNKNOWN actions.
4. If routing misconfiguration sends zero requests to canary, what must the evaluator return?
5. If 5xx stays flat while checkout completion drops sharply, may the gate promote?
6. If v2 rolls back after emitting new-format events unreadable by old Notification Workers, what plan is required?
7. If Payment Provider suffers an outage impacting both stable and canary alike, how should metrics be interpreted?

### Implementation Guidance

- Pre-staging: enforce compilation, unit tests, gRPC/HTTP/event contracts, schema compatibility, integration tests against Payment mocks/sandboxes, provenance, and security policies.
- DB: add columns via expand–contract so both v1 and v2 run concurrently. Events: use versioning or compatible schema evolution keeping legacy consumers working before changing the producer.
- The 5% gate can use a 10–15 minute window with traffic-calibrated minimum samples, enforcing sufficient requests, fresh metrics, stable vs. canary error/latency comparisons, and checkout completion rates.
- Misrouted or empty telemetry returns UNKNOWN/HOLD; never infer health from absent data.
- Correctness regressions warrant FAIL even when availability looks normal.
- Code rollbacks do not undo emitted messages; maintain compatible consumers, event versioning, or explicit replay/repair strategies.
- Shared dependency outages degrade both cohorts; distinguish common-cause incidents from v2 regressions and typically HOLD rollouts until reliable signal returns.

## 27. Key Takeaways

Microservice release automation is only genuinely safe when **every step forward rests on concrete evidence and explicit stop criteria**. Build once with immutable artifacts; verify contracts and migrations pre-production; roll out incrementally via canaries/feature flags; observe everything from readiness to latency, error rates, and business correctness.

Promotion gates return **PASS, FAIL, and UNKNOWN**: PASS only on sufficient, trustworthy evidence; FAIL when risk thresholds breach; UNKNOWN holds rather than guessing. Pairing versioning policies, audit trails, and rehearsed rollback/roll-forward plans lets teams deploy frequently while keeping cross-service, data, and user-experience failures under control.

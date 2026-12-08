# Correlating Deployment Versions with Incidents and Behavior Changes

## 1. Problem Statement and Objectives

An incident in a Microservices system often happens shortly after operations deploys a new version. For example, at 14:12 payment failure rates spike, while Payment Service began deploying at 14:08. Proximity in time is a helpful clue, yet **it does not prove the new version caused the incident**. At the exact same time, a payment provider outage, database migration, feature flag flip, traffic surge, or configuration fault could have occurred.

**Correlating deployment versions with incidents and behavior changes** means structuring observability data to answer three questions: what changed, which requests or users actually received the change, and do outcomes differ from before or from a control group?

After this lesson, you will be able to:

- Distinguish releases, artifacts, Git SHAs, deployments, configs, schemas, and feature flags.
- Attach version metadata to metrics, logs, traces, and change timelines.
- Understand why one service can run multiple versions concurrently.
- Compare canary vs. stable across error rate, latency, saturation, and business metrics.
- Detect behavior regressions even when HTTP still returns `2xx`.
- Separate correlation from causation and verify root causes.
- Manage rollouts, pauses, rollbacks, and recovery verification.
- Design traceable dashboards, alerts, runbooks, and incident records.

The context here is distributed architectures with independently deployed services running on Kubernetes or equivalent platforms.

## 2. Why Looking Only at Deploy Timestamps Is Not Enough

Suppose checkout p95 rises from 450 ms to 1,300 ms following a deployment. If dashboards show only `service.name=checkout`, it is hard to tell:

- Has the new version actually received any traffic yet?
- Are only new pods slow, or are all pods slow?
- Did the issue start when canary traffic shifted from 5% to 50%?
- Did a dependent service also deploy around the same time?
- Was a feature flag enabled only for specific tenants?
- Is a database migration holding table locks?
- Did a new runtime config change timeouts or connection pools?
- Which version did slow traces actually pass through?

A deployment timestamp is a **change event**, not direct proof of root cause. Determining impact requires examining runtime telemetry and outcomes across the exposed cohorts.

Example:

~~~text
14:00  Checkout v2.4.1 built
14:08  Production rollout started
14:12  New pods ready
14:15  Canary receives 5% traffic
14:22  Canary receives 50% traffic
14:24  Checkout p95 spikes
14:30  Rollback started
14:35  Traffic returns to stable
14:38  p95 drops
~~~

Marking only 14:08 on the chart could cause an investigator to miss the fact that symptoms erupted right when traffic shifted at 14:22.

## 3. Distinguishing Change Identifiers

| Field | Example | Purpose |
|---|---|---|
| `service.name` | `checkout-service` | Logical component name |
| `service.version` | `2.4.1` | Functional version |
| Git commit SHA | `8c91a1e` | Exact source revision |
| Build ID | `build-8421` | Specific CI build |
| Image digest | `sha256:abc...` | Immutable artifact |
| Deployment ID | `deploy-prod-1422` | Specific rollout into an environment |
| Rollout revision | `rollout-17` | Workload revision or stage |
| Config revision | `checkout-config-v39` | Runtime configuration |
| Feature flag revision | `flags-v12` | Active feature rules |
| DB schema version | `schema-148` | Database schema state |
| Experiment variant | `checkout-v2` | Cohort receiving new behavior |
| Environment/region | `production` / `region-a` | Deployment scope |

**`service.version` is not the same as deployment ID.** Binary `2.4.1` may be deployed to two regions at different times or redeployed with updated configuration. Recording only `2.4.1` blurs those distinct rollouts together.

**Git SHA is not the same as artifact.** One commit can yield different builds, dependencies, or base images. Record image digests and build provenance alongside commit SHAs.

**Code version does not cover every change.** Feature flags, retry settings, DNS, certificates, schemas, and authorization rules can change without changing the container image.

**A rollback is also a new deployment event.** Never delete or overwrite prior rollout history; record timestamp, target artifact, and recovery outcome.

## 4. Three Data Layers to Link

A clean model connects:

1. **Release artifact:** built from source code, carrying version, SHA, and image digest.
2. **Deployment record:** the event placing an artifact into an environment, including time, strategy, region, traffic allocation, and config.
3. **Runtime observation:** metrics, logs, and spans emitted by running instances/requests executing that actual artifact and configuration.

~~~text
Source code -> CI build -> Immutable artifact
                                  |
                                  v
                          Deployment record
                    version / env / region / stage
                                  |
                +-----------------+----------------+
                |                 |                |
              Metrics            Traces           Logs
          rate/latency        request path       error/events
          by version          by version         by version
                |                 |                |
                +-----------------+----------------+
                                  |
                                  v
                     Incident timeline + diagnosis
~~~

You do not need to copy every field of the deployment record onto every metric. Keep bounded dimensions on metrics and hold full detail in registries, traces, and logs.

## 5. A Sufficient Deployment Record

Example event emitted by a deployment system:

~~~json
{
  "deployment_id": "checkout-prod-20261112-1408",
  "service": "checkout-service",
  "environment": "production",
  "region": "region-a",
  "from_version": "2.4.0",
  "to_version": "2.4.1",
  "git_sha": "8c91a1e",
  "image_digest": "sha256:example-digest",
  "config_revision": "checkout-config-v39",
  "strategy": "canary",
  "started_at": "2026-11-12T07:08:00Z",
  "stage": "25-percent",
  "traffic_percent": 25,
  "status": "in_progress"
}
~~~

Data above is illustrative. Real records should carry stable IDs, timestamps, responsible actor or pipeline, before/after artifacts, environment, cluster/region, status, and links to related changes.

Never emit `completed` when the pipeline has merely started. Distinguish pods becoming ready, traffic shifting, and old versions finishing draining.

Events worth retaining:

- `deployment.started`
- `deployment.pods_ready`
- `deployment.traffic_shifted`
- `deployment.paused`
- `deployment.resumed`
- `deployment.completed`
- `deployment.aborted`
- `deployment.rollback_started`
- `deployment.rollback_completed`
- `configuration.changed`
- `feature_flag.changed`
- `database_migration.started` / `completed`

Organizations can standardize event names; keep schemas and authoritative emitters consistent.

## 6. Deployment Markers on Dashboards

A **deployment marker** is an annotation on a dashboard timeline placed alongside error rate, latency, throughput, or business success curves.

~~~text
Time          14:00    14:08    14:15    14:22    14:35
                |--------|--------|--------|--------|
Checkout p95     450ms    470ms    520ms   1300ms   460ms
                           ^        ^        ^        ^
                       deploy    canary 5%  50%    rollback
                       started
~~~

For multi-stage deployments, markers should reflect each traffic shift. Both stable and canary may serve requests simultaneously. Recording target version and actual traffic share keeps viewers from mistaking "deploy started" for "serving 100% of traffic."

If annotations arrive late, distinguish event time from ingestion time. Use UTC timestamps or explicit timezones to align events across tools.

## 7. Attaching Versions to Traces

In distributed tracing, each service emits spans with resource attributes. For example, in OpenTelemetry:

- `service.name`: `checkout-service`
- `service.version`: `2.4.1`
- `deployment.environment.name`: `production` (per active conventions)
- `service.instance.id`: instance/pod identity where appropriate

Illustrative environment-variable configuration:

~~~text
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
~~~

Exact attribute keys and config mechanisms depend on SDK/agent versions and semantic conventions. Verify they appear properly in the tracing backend.

Example trace:

~~~text
POST /checkout               Checkout v2.4.1     1700 ms
  cart.get                   Cart v1.8.3           70 ms
  inventory.reserve          Inventory v1.9.0     120 ms
  payment.authorize          Payment v3.2.5      1250 ms
    provider.request         External provider   1200 ms
  order.create               Order v2.1.0         140 ms
~~~

A request spanning multiple services **does not have a single service version**. Every span must record the version of the process that emitted it. A slow trace may enter through Checkout v2.4.1 while the real bottleneck sits in Payment v3.2.5 or an external provider.

When inspecting a trace, determine:

1. Which `SERVER` span actually handled the request.
2. That service's version at execution time.
3. The request's critical path.
4. Which dependency consumed time or threw errors.
5. Whether retries, timeouts, queue waits, or connection pool waits occurred.
6. Which upstream and downstream versions participated.

Never conclude from a single trace; inspect multiple fast and slow traces across comparable request groups.

## 8. Attaching Versions to Structured Logs

Logs should carry consistent structured fields for filtering:

~~~json
{
  "timestamp": "2026-11-12T07:23:12Z",
  "service": "payment-service",
  "serviceVersion": "3.2.5",
  "deploymentId": "payment-prod-20261112-1400",
  "region": "region-a",
  "traceId": "example-trace",
  "operation": "payment.authorize",
  "errorClass": "ProviderTimeout",
  "message": "Provider request timed out"
}
~~~

Preferably, loggers or collectors enrich version/deployment metadata consistently rather than having developers format it manually into log messages. Logs pinpoint when a new error class appeared, link to traces, and break down by instance.

However, **counting error logs does not always equal error rate**. A new release might raise log verbosity or change log formatting. Always divide by request volume or rely on stably defined metrics.

Never log tokens, API keys, card details, sensitive personal data, or full request bodies merely for correlation.

## 9. Attaching Versions to Metrics

Metrics are the primary source for measuring incident scale and trends. Useful dimensions include:

- `service`, `environment`, `region`
- `service_version` or rollout cohort
- Route template and method
- Standardized `status`/`outcome`/`error_type`
- Bounded dependency name

Example time series:

~~~text
http_server_requests_seconds_count{
  service="checkout-service",
  service_version="2.4.1",
  uri="/checkout",
  status="500"
}
~~~

Never put raw URLs containing order IDs or user IDs into metric labels. Think carefully before adding Git SHA, deployment ID, pod ID, or many feature flags to every time series: multiplying combinations can blow up costs and break the metrics backend.

For per-request detail, traces and logs fit better. For comparing releases during rollouts, a bounded `service_version` dimension usually provides high value.

## 10. Comparing Metrics Across Versions

| Signal | Meaning | Comparison Condition |
|---|---|---|
| HTTP 5xx / error rate | Visible technical failures | Identical outcome definitions |
| p50/p95/p99 latency | Latency and tail latency | Same route and load mix |
| Throughput/RPS | Traffic served per version | Show the denominator |
| CPU/memory/saturation | Resource exhaustion | Same instance sizes/limits |
| Retry attempts | Failures masked by retries | Check total downstream traffic |
| Queue backlog/age | Async slowdowns | Measure completion latency |
| DB waits/queries | Data-access behavior shifts | Inspect schemas/query plans |
| Payment success rate | Business outcome | Do not rely solely on HTTP 200 |
| Order correctness | Data created accurately | Verify invariants |
| Feature exposure | Who received new logic | Isolate controlled cohorts |
| Cost/dependency calls | Extra resources consumed by new build | Watch for fan-out / N+1 |

A release can return HTTP `200` while miscalculating prices, sending duplicate notifications, dropping events, corrupting data, or causing checkout abandonment. Therefore **business metrics** and correctness checks belong right beside technical metrics.

## 11. PromQL Examples for Canary vs. Stable

Assume the exporter emits classic HTTP request metrics with a `service_version` label. Metric/label names below are illustrative; use your system's actual names.

### 11.1. Request Rate by Version

~~~promql
sum by (service_version) (
  rate(http_server_requests_seconds_count{job="checkout"}[5m])
)
~~~

Check the denominator before trusting an error percentage, especially on a 1% canary with very few requests.

### 11.2. 5xx Error Ratio

~~~promql
sum by (service_version) (
  rate(http_server_requests_seconds_count{
    job="checkout",status=~"5.."
  }[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_seconds_count{job="checkout"}[5m])
)
~~~

When a version receives zero requests, the denominator is zero or the series disappears; never interpret that as a 0% error rate. Display request counts alongside ratios.

### 11.3. p95 Latency with Classic Histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

This applies to classic histograms carrying `le` buckets. With native histograms or different metric names, adjust the query accordingly. Histograms provide estimates dependent on bucket placement.

### 11.4. Comparing the Same Route

~~~promql
sum by (service_version, uri) (
  rate(http_server_requests_seconds_count{
    job="checkout",uri="/checkout"
  }[5m])
)
~~~

Route label names may be `uri`, `route`, or `http_route`. Always use normalized route templates to prevent label cardinality explosions.

## 12. Before/After Comparisons: Confounding Variables

Suppose p95 jumps after a deploy. A naive before/after comparison can mislead because:

- Peak traffic after 14:00 differs from pre-14:00 traffic.
- Heavy requests, large payloads, or cache misses increased.
- Autoscaling lagged behind traffic growth.
- Canary receives traffic from a different region or user segment than stable.
- A shared dependency failed concurrently.
- A database backup or migration caused I/O or lock contention.
- Connection pools started cold after restarts.
- Feature flags or configs changed independently.
- Trace sampling biased toward slow or failing requests.

Better methodology:

1. Pick representative pre/post windows.
2. Stratify by route, region, traffic type, payload/cohort, and load.
3. Compare concurrent stable and canary cohorts whenever available.
4. Display sample counts, distributions, and uncertainty.
5. Inspect dependency metrics and other change events.
6. State conclusions with calibrated confidence.

Never use tail-sampled traces directly to compute system-wide error rates or p95. Full-coverage metrics govern SLIs; traces explain individual cases.

## 13. Canaries and Rollout Verification

Canary releases route a slice of traffic to the new build:

~~~text
Stage 0: stable 100%
Stage 1: canary 1%
Stage 2: canary 5%
Stage 3: canary 25%
Stage 4: canary 50%
Stage 5: canary 100%
~~~

At each stage, compare canary against concurrent stable across:

- Request rate and traffic mix.
- Technical error rate, timeouts, latency.
- Business success rate.
- Saturation, retries, DB/queue side effects.
- Dependency health and sample sizes.
- Risk-appropriate guardrails.

For example, if canary sees 1 error in 20 requests, its error rate is 5%, while stable sees 0.3% across 50,000 requests. The gap warrants attention, yet canary sample size is too small to estimate the exact regression precisely. Extend observation safely where acceptable; for severe financial or data-safety bugs, stop impact immediately rather than waiting for more samples.

Canaries do not automatically guarantee a fair control group. If the new build runs only in region A while stable serves region B, differences may reflect regional network conditions. Document routing allocations, user cohorts, and feature exposure clearly.

## 14. Rolling Updates and Blue-Green Deployments

**Rolling updates:** old and new pods coexist during rollout. A service-wide aggregate dashboard easily masks errors occurring only on new pods. Group by version and watch pod readiness/draining, sticky sessions, and open connections.

**Blue-green:** two environments run in parallel before traffic cuts over. Before comparing metrics, confirm both use equivalent dependencies and configs and that the new environment actually serves requests. A 100% cutover makes concurrent comparison harder than canarying; rely on baselines and fast rollback readiness.

In both strategies, pipeline status "Success" may appear before all old requests finish draining. Deployment registries must track actual live traffic.

## 15. Version Matrix and Microservice Compatibility

Because services deploy independently, a single request traverses a combination of versions:

| Service | Stable | Canary |
|---|---|---|
| Checkout | 2.4.0 | 2.4.1 |
| Inventory | 1.9.0 | 1.9.1 |
| Payment | 3.2.4 | 3.2.5 |
| Order | 2.1.0 | None |
| Pricing | 1.6.2 | None |

If failures occur only when Checkout 2.4.1 interacts with Payment 3.2.5, metrics sliced solely by Checkout version show a diluted signal. Traces expose the **exact runtime combination** of service versions in each request.

Common compatibility failures:

- Producer alters event fields that older consumers cannot parse.
- New client sends API fields rejected by older servers.
- Changed retry/timeout policies amplify downstream load.
- Incompatible cache keys or serialization formats.
- New version requires schema changes not yet rolled out everywhere.
- Data written by the new version becomes unreadable to the old version upon rollback.
- A feature flag activates new logic before dependent services are ready.

Contract testing, schema versioning, expand-and-contract migrations, and compatibility matrices reduce these risks. Investigations need actual per-span/per-log runtime versions—not just a static "latest version" table.

## 16. Feature Flags and Configs Can Shift Behavior

Suppose Checkout 2.4.1 deploys at 10:00, yet the `new-payment-flow` flag flips on at 15:30, and errors spike at 15:31. If the timeline shows only the 10:00 deploy marker, investigators can easily overlook the closer change.

Record:

- Flag name, rule revision, applied variant.
- Timestamp changed and timestamp effective.
- Targeted cohort/tenant/region per data policy.
- Actor or pipeline performing the change.
- Before/after state and kill-switch/rollback procedure.
- Flag SDK cache TTLs and divergence across instances.

Do not place every user attribute or every flag into metric labels. For critical flags, use standardized span events/attributes and controlled cohort metrics.

**Configuration changes**—endpoints, pool sizes, feature parameters, TLS, retry policies—also require versioning/hashes and change markers. Never push secrets or full raw configs into observability systems.

## 17. Database Migrations and Data Behavior

A classic misattribution:

~~~text
14:00  Schema migration started
14:05  Database lock waits rise
14:08  Checkout v2.4.1 rollout begins
14:10  Latency spikes
14:15  Migration completes
14:18  Latency drops even though v2.4.1 remains running
~~~

Without migration change markers, Checkout takes the blame unfairly. Correlate DB migration versions and start/end/status markers with lock metrics, query latency, CPU/I/O, and connection saturation.

Production systems typically use expand-and-contract migrations:

1. Add schema compatible with both old and new code.
2. Deploy applications able to read/write in transition mode.
3. Backfill data in controlled batches.
4. Enable new code paths and ramp traffic.
5. Drop old schema only after zero dependent consumers remain.

Rolling back code does not always revert data or schemas. Runbooks must state rollback feasibility, limits, and data reconciliation steps.

## 18. Separating Correlation from Causation

**Correlation:** errors rose near a deployment timestamp. **Causation:** that change actually produced the failures via a verifiable mechanism.

Evidence supporting strong causation:

- Canary fails significantly more than concurrent stable under the same traffic mix.
- Error count scales with traffic percentage shifted to the new build.
- Traces and logs point to a distinct new code path or dependency behavior.
- Controlled reproduction triggers the regression.
- Toggling off the flag or rolling back reduces symptoms while other factors stay constant.
- The new build contains a logic change matching the observed symptom.

Counter-evidence:

- Errors began before the new version received any traffic.
- Stable and canary fail identically.
- A shared dependency suffered a region-wide outage.
- Traffic mix shifts, cold caches, or infrastructure explain the difference.
- Sampling or instrumentation skew made data non-representative.

Even a successful rollback does not always prove code causation: rolling back also resets connection pools, lowers concurrency, or triggers fallbacks. Label conclusions as confirmed, likely, or unresolved per evidence, documenting open unknowns.

## 19. Behavior Changes While HTTP Remains 200

Regressions may leave `5xx` unchanged:

- Checkout computes wrong prices while returning `200`.
- Payments get accepted twice due to retries missing idempotency.
- Orders save while downstream events vanish.
- Duplicate notifications go out.
- Altered timeouts force fallbacks returning degraded results.
- Updated authorization policies block legitimate users.
- Stale caches render outdated order states.
- Queue lag stretches even though HTTP enqueue returns `202`.
- Conversion drops due to UI regressions.

Measure **business success and correctness** with well-defined events:

~~~text
checkout_started
payment_authorized
order_created
checkout_completed
checkout_abandoned
~~~

When calculating conversion, deduplicate events, handle late arrivals, and hold denominators consistent. Use cohort/version metadata to compare exposed groups. For financial flows, prioritize business invariants and data reconciliation over green technical dashboards.

## 20. Incident Investigation Workflow Around Recent Changes

### Step 1 — Bound the Incident

Confirm affected metrics or business flows, start time, environment, region, service, route, and severity. Use UTC or explicit timezones.

### Step 2 — Assemble the Change Timeline

Gather deployments, rollout stages, config/flag edits, schema migrations, infrastructure updates, and dependency events in the relevant window. Overlay them on error rate, latency, throughput, saturation, and business metric graphs.

### Step 3 — Verify Runtime Exposure

Check which versions are actually serving requests in which regions/pods and canary traffic weights. Cross-check readiness, routing, and sticky sessions. Starting a deployment does not mean the new binary received traffic.

### Step 4 — Compare Cohorts

Compare concurrent stable and canary on the same routes and cohorts. Inspect request counts, distributions, error rates, latencies, and business outcomes. Rule out load, dependency, and flag differences.

### Step 5 — Drill Into Traces and Logs

Pick slow/failing traces from the suspect version to find the critical path, retries, timeouts, error origin, and participating service versions. Read logs by `trace_id` and error class.

### Step 6 — Check Alternative Causes

Inspect DBs, brokers, provider APIs, networking, CPU, memory, queues, migrations, certificates/configs, and platform events. Never assume "most recent deploy" equals root cause.

### Step 7 — Mitigate Impact

Pause canary progression, flip off flags, shed/shift traffic, or roll back if guardrails trip. Weigh risk and data reversibility. For severe issues, early mitigation is justified even before full root cause is proven.

### Step 8 — Verify Recovery

After intervention, confirm traffic returned to the intended version, old instances drained, error rates/latency/business success recovered, and inspect backlogs and unreconciled transactions.

### Step 9 — Document Conclusions

Record the timeline, tested hypotheses, evidence, causal confidence level, remediations, and missing guardrails to add.

## 21. Investigation Example: Checkout Success Drops

Suppose after a rollout:

| Group | Requests / 10m | HTTP 5xx | Completed Checkouts |
|---|---:|---:|---:|
| Stable 2.4.0 | 20,000 | 40 | 19,200 |
| Canary 2.4.1 | 2,000 | 6 | 1,760 |

Calculations:

- Stable 5xx: `40 / 20,000 = 0.20%`.
- Canary 5xx: `6 / 2,000 = 0.30%`.
- Stable checkout success: `19,200 / 20,000 = 96%`.
- Canary checkout success: `1,760 / 2,000 = 88%`.

The 8-percentage-point drop in business success far exceeds the tiny 5xx shift. That is a crucial signal: many requests returned `200` without completing orders. Inspect `order_created`, `payment_authorized`, and fallback paths to see where orders drop.

Still check routing, payment methods, regions, customer segments, traffic mix, and metric semantics. Never blame canary definitively from one summary table alone.

If disabling the `new-payment-flow` flag restores business success, record the flag-off event and inspect traces/code of the new branch rather than prematurely declaring binary `2.4.1` completely broken.

## 22. Java/Spring Boot Example: Attaching Versions to Metrics

A straightforward way to attach application version via Micrometer common tags:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsVersionConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> versionTags(
            @Value("#{systemEnvironment['APP_VERSION'] ?: 'unknown'}")
                    String version,
            @Value("#{systemEnvironment['APP_ENVIRONMENT'] ?: 'unknown'}")
                    String environment) {
        return registry -> registry.config().commonTags(
                "service_version", version,
                "environment", environment
        );
    }
}
~~~

This applies to Spring Boot with Actuator/Micrometer; configure the corresponding exporter per framework version. Deployment pipelines set `APP_VERSION` to the artifact identifier and `APP_ENVIRONMENT` to the target environment. Register common tags before meters are created.

Never replace these tags with per-request values. If you deploy a fresh version on every commit, evaluate cardinality and retention impact.

Traces record OpenTelemetry `service.version` via agent or SDK; logs pull the same `APP_VERSION` in logger/collector configs. Use one shared source of build/deployment metadata so metrics do not report `2.4.1` while logs report `2.4.0` from configuration drift.

### Example Pipeline Event

~~~json
{
  "type": "deployment.traffic_shifted",
  "deployment_id": "checkout-prod-20261112-1408",
  "service": "checkout-service",
  "environment": "production",
  "region": "region-a",
  "from_version": "2.4.0",
  "to_version": "2.4.1",
  "traffic_percent": 25,
  "timestamp": "2026-11-12T07:15:00Z",
  "status": "applied"
}
~~~

Events must reflect real traffic routing, not merely a zero exit code from a CI command. When using rollout controllers or service meshes, pull actual traffic split and readiness confirmations.

## 23. Version-Aware Alerts and Runbooks

Useful alerts include:

- Threshold-breaching signal, current value, baseline, and observation window.
- Service, environment, region, route, and user impact.
- Related recent deployment, config, flag, or schema changes.
- Suspect version/cohort only when telemetry supports it.
- Links to dashboards, trace searches, log queries, and runbooks.
- Steps to pause rollout, roll back, or toggle flags.

Example:

~~~text
Checkout completion rate dropped from 96% to 88% in canary
over 10 minutes; canary v2.4.1 currently receives 10% traffic in region-a.
Recent change: traffic shift at 14:15.
Check cohorts, payment methods, and dependencies before assigning root cause.
~~~

Never hardcode "Deployment X caused this outage" into alerts based solely on time correlation. Rank recent changes by relevance and present supporting evidence alongside them.

## 24. Rollbacks and Post-Rollback Verification

Treat every rollback as a tracked change event:

1. Record deployment ID, target version, and rollback reason.
2. Verify the older binary remains compatible with current schemas and data.
3. Shift traffic back or redeploy the previous artifact.
4. Monitor pod readiness and actual stable/canary traffic ratios.
5. Watch p95/p99, errors, throughput, and business correctness post-rollback.
6. Monitor queue backlogs, in-flight transactions, and late events.
7. Audit side effects that already occurred: duplicate transactions, lost orders, records needing reconciliation.
8. Emit `rollback_completed` only after runtime and core metrics stabilize.

If a feature flag triggered the issue, flipping the flag off is often faster and safer than rolling back the service. If an irreversible data migration ran, rolling back the binary can break things further. Runbooks must state exact options and constraints.

## 25. Common Mistakes

1. **Omitting versions from telemetry:** cannot separate old vs. new pods during rolling updates.
2. **Recording only one deploy timestamp:** misses traffic-shift stages.
3. **Assuming Git SHA suffices:** ignores image digests, configs, and schemas.
4. **Comparing before/after without traffic-mix controls:** leads to wrong conclusions.
5. **Ignoring sample counts:** drawing conclusions from a handful of canary requests.
6. **Measuring only HTTP status:** misses broken business outcomes.
7. **Not logging feature flag changes:** blames the nearest binary deploy unfairly.
8. **Putting dynamic IDs in metric labels:** explodes cardinality rapidly.
9. **Ignoring dependency versions:** misses cross-service compatibility bugs.
10. **Not tracking data migrations:** misses locks and backfills slowing the system.
11. **Using sampled traces to compute global error rates:** introduces statistical bias.
12. **Rolling back without checking data state:** leaves corrupted side effects behind.
13. **Claiming causation from correlation alone:** lacks falsification checks and verification.
14. **Skipping post-incident timelines:** prevents learning and reproducibility.

## 26. Practice Exercise

A Search service deploys v3.1.0 at 16:00, yet latency spikes at 16:20. Timeline:

- 16:00: `deployment.started`.
- 16:08: new pods ready with zero traffic.
- 16:15: canary receives 5%.
- 16:20: canary receives 50%; search p95 spikes.
- 16:22: Database reports rising pool waits.
- 16:28: feature flag `semantic-ranking` disabled; p95 drops while v3.1.0 keeps running.
- 16:35: rollout paused for investigation.

Answer:

1. Which timestamp links more directly to the p95 spike: 16:00 or 16:20? Why?
2. Can you conclude from this data that v3.1.0 itself is broken?
3. Why is the feature flag a strong suspect?
4. Which metrics should be compared between canary and stable?
5. What should you look for in traces along Search → Database?
6. Which fields must deployment and flag events include for correlation?
7. If disabling the flag restores latency while search result quality drops, can you call it fully recovered?

Hints: examine actual traffic shift timing and weights, query mix differences, DB pool waits, spans executing new query paths, evaluated flag variants, and business correctness of search results. A "faster" system returning wrong results does not meet its SLO.

## 27. Operational Readiness Checklist

- [ ] Every release records version, build ID, Git SHA, and artifact digest.
- [ ] Every deploy records deployment ID, environment, region, rollout stage, and start/end times.
- [ ] Pod readiness and traffic shifts are recorded as separate events.
- [ ] Metrics slice by version/cohort with bounded cardinality.
- [ ] Logs include version, timestamp, region, and trace ID where appropriate.
- [ ] Traces display the version of every participating service.
- [ ] Dashboards overlay deployment annotations and recent change timelines.
- [ ] Feature flag, config, schema, and infrastructure changes are also recorded.
- [ ] Guardrails cover errors, latency, saturation, and business correctness.
- [ ] Canary/stable comparisons control for route, region, traffic mix, and sample count.
- [ ] Alerts include change context without jumping to unsupported root-cause claims.
- [ ] Runbooks cover pause/abort/rollback and data compatibility checks.
- [ ] Post-rollback steps verify recovery and investigate side effects.
- [ ] Incident history traces cleanly back to artifacts and deployment decisions.

## 28. Key Takeaways

**Release version**, **deployment event**, and **an individual request executing on a specific instance** are three distinct layers of information. Understanding an incident requires connecting all three to observed outcomes.

A deployment close to an error spike is a clue, not proof. Combine change timelines, version-sliced metrics, traces of representative requests, logs, dependency metrics, and business correctness indicators. Concurrent canary/stable comparisons validate changes only when accounting for traffic mix, sample sizes, and independent changes.

Behavior regressions can stem from code, feature flags, configs, schemas, data, or dependencies—and rolling back code does not automatically undo all of them.

**Most important practice: record clearly what changed, who actually received the change, how outcomes differed, and what evidence justifies concluding the root cause.**

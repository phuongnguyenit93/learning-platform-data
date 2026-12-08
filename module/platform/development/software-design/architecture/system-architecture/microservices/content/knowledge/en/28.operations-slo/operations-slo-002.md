# Error Budgets and Release Velocity Decisions in Microservices

## 1. Why Does Reliability Relate Directly to Release Velocity?

A microservices system cannot guarantee that 100% of requests succeed at all times. Failures can arise from a new deployment, business logic bugs, an overloaded database, an unavailable broker, partner timeouts, or network partitions. However, demanding absolute reliability could force an organization to halt all changes and still miss the goal. Conversely, optimizing solely for feature delivery speed can exhaust the reliability users expect.

An **error budget** is the maximum amount of failure allowed over a time window while still meeting the committed **Service Level Objective (SLO)**. It establishes a quantitative shared language so product, engineering, operations, and leadership teams can balance **rate of change** with **actual reliability**.

Example: an API has an SLO of at least 99.9% valid request success over 30 days. With 10 million valid requests, the corresponding budget is at most roughly 10,000 non-conforming requests. If 9,500 requests have already failed after 20 days and the rate keeps deteriorating, continuously shipping high-risk features may be unreasonable. Conversely, if failures are rare and the service has ample budget remaining, the team has room to experiment and release faster within policy bounds.

**Key point:** an error budget is not a "right to intentionally cause failures." It is a risk-management tool grounded in user experience, used to choose whether to invest in changes or in improving reliability.

After this lesson, you will be able to:
1. Distinguish SLI, SLO, SLA, reliability targets, and error budgets.
2. Calculate error budgets by request count or by time without mixing the two units.
3. Understand burn rate, multi-window alerting, and why looking at remaining budget alone is insufficient.
4. Propose release policies when the budget is healthy, degrading, or exhausted.
5. Assess change risk using canaries, blast radius, feature flags, and compatibility.
6. Apply error-budget policies to cross-microservice flows and shared dependencies.
7. Design dashboards, incident reviews, and decision mechanisms without turning SLOs into a blame tool.

## 2. Foundations: SLI, SLO, and SLA

Three closely related concepts with distinct purposes:

| Term | Essence | Example |
| --- | --- | --- |
| **SLI – Service Level Indicator** | Quantitative measure of the quality users receive | Ratio of checkout requests completing validly within 2 seconds |
| **SLO – Service Level Objective** | Target value for an SLI over a time window | At least 99.9% good checkout requests over 30 days |
| **SLA – Service Level Agreement** | Commitment/agreement with consequences if breached, when specified | Contract defining refund/service credit terms when targets are missed |
| **Error budget** | Maximum acceptable failure to meet the SLO | With a 99.9% SLO, the allowed error fraction is 0.1% |
| **Error-budget policy** | Organizational rules for decisions based on budget consumption | Pausing high-risk releases when budget burns rapidly |

Not every SLO is an SLA. SLOs are typically set as engineering/internal targets and can be **stricter** than a contractual SLA. A service often has multiple distinct SLIs/SLOs: availability, latency, freshness, correctness, or workflow completion time.

An SLI must clearly state:
- **Population:** which requests/events/user journeys are counted.
- **Good event:** what conditions qualify as meeting the desired experience.
- **Bad event:** what conditions fail to meet it; not every HTTP 4xx is a service error.
- **Evaluation window:** 7 days, 28 days, 30 days, or another calendar period.
- **Data sources and measurement rules:** edge metrics, server metrics, synthetic checks, queue/event lifecycle, client telemetry.
- **Handling low traffic, missing telemetry, and maintenance:** never arbitrarily discard bad data.

Example SLI:

```text
Checkout availability SLI =
  number of eligible checkout requests with a good outcome
  --------------------------------------------------------
  total eligible checkout requests

Good:
  - response confirmed successful per contract
  - or valid PENDING state if explicitly defined by the SLO

Bad:
  - 5xx, timeouts, system processing errors
  - outcome failing to meet the contract within deadline

Not automatically counted as bad:
  - 400 due to invalid client input
  - requests legitimately blocked by security policy
```

Classification decisions must follow **expected user behavior**. If the system returns HTTP 200 without actually creating an order, that should not be counted as a success merely because the status code is 200.

## 3. Fundamental Error Budget Formulas

For a request-based SLI:

```text
SLO target:          T (e.g., 99.9% = 0.999)
Error fraction:      E = 1 - T
Eligible requests:   N
Allowed bad requests = N × E

Observed bad requests = B
Remaining budget = N × E - B
Budget consumed = B / (N × E)
```

When computing actual request counts, budget values may require explicit rounding rules for reporting or release gates. `N` is the request count **within the same measurement window**, not an arbitrary traffic forecast. With a rolling window, `N` and `B` shift continuously as data enters and leaves the window.

Example with a 99.9% SLO and 10,000,000 eligible requests:

```text
E = 1 - 0.999 = 0.001 (0.1%)
Allowed bad requests = 10,000,000 × 0.001
                     = 10,000

If B = 8,000:
  Consumed = 8,000 / 10,000 = 80%
  Remaining = 2,000 bad requests
```

Another interpretation is that 20% of the budget remains **at that moment of measurement**. It does not prove it is safe to release if the service is currently experiencing an incident causing a very high burn rate right now.

For a time-based SLI (for example, an endpoint checked over eligible time intervals), the budget is calculated over total duration:

```text
Allowed bad time =
  observation_window_duration × (1 - SLO_target)
```

Example for 99.9% over 30 days:

```text
30 days = 43,200 minutes
Allowed bad time = 43,200 × 0.001 = 43.2 minutes
```

**Do not directly interchange** "10,000 failed requests" with "43.2 minutes of downtime." A request-based SLI depends on request volume and when traffic occurs; a time-based SLI depends on sampling/time-bucket classification. During a 10-minute outage at peak hours, the number of bad requests can be massive.

## 4. Choosing SLIs Based on User Experience

A mistake in SLI selection can render the error budget meaningless even if the formulas are right.

### Availability

Usually measures the ratio of requests with a good outcome. For APIs, decide how to classify:
- 5xx and timeouts are bad.
- 4xx can be expected behavior, though 429 due to service overload may be bad depending on the contract.
- 401 from an expired valid token is usually not bad, whereas widespread 401s from a broken JWKS rotation can be bad.
- Are client-aborted requests included in the denominator?
- Is a request that succeeds on retry after the user already left counted as good?

Outcomes should be measured near the **boundary where users receive the service**, such as the Gateway or a synthetic client, rather than only requests reaching the service handler. If the gateway fails to route requests to the backend, backend metrics can stay green while users fail.

### Latency

A latency SLI can be the fraction of valid requests answered within a threshold:

```text
Good latency request =
  good response and end-to-end duration <= 500 ms

Latency SLI =
  number of good latency requests / total eligible requests
```

Combine correctness and latency per contract: returning HTTP 500 in 10 ms should not count as a good request just because it was fast. Alongside p95/p99 distributions, threshold-based SLIs often map directly to error budgets.

### Correctness and Data Freshness

A service can consistently return 200 while serving wrong data:
- Orders display `CONFIRMED` status before payment is confirmed.
- Search data is stale beyond threshold.
- Workers drop events or process duplicate side effects.
- Billing miscalculates fees or applies wrong exchange rates.

Correctness/freshness SLOs must define the **unit of impact**: transaction, record, event, or user journey. Sometimes data quality checks and business telemetry must be added; HTTP metrics alone are not enough.

### Asynchronous Workflows

In event-driven microservices, "consumers are still reading Kafka" does not prove users receive results. An SLI can measure:

```text
Ratio of shipment requests completed within 2 minutes =
   operations reaching a valid terminal state within 2 minutes
   -----------------------------------------------------------
   total operations due to complete within the measurement window
```

Use clear cohorts and due times to avoid marking a newly enqueued operation as failed before its deadline arrives. If a workflow has a valid `PENDING` state, define how long `PENDING` is acceptable.

## 5. Choosing SLO Targets: Too Low or Too High Both Cause Problems

An SLO is an agreement on quality meaningful to users and the cost to achieve that quality. Do not choose 99.999% for every service simply because the number looks impressive.

Examples:
- Checkout and payments typically carry high business risk and need transaction-tied SLOs.
- A recommendation service can tolerate failures while the product page still renders.
- An internal batch report may need freshness ("complete before 7:00 AM") rather than 100 ms latency.
- A search index projection may have a lag SLO under a few minutes, while audit event delivery has different requirements.

SLOs should be based on:
1. User expectations and the threshold where they notice degraded quality.
2. Available historical data, recent incidents, and pain points.
3. System constraints: avoidable errors, cost of error reduction, and complexity.
4. Journey criticality and mandatory downstream dependencies.
5. Legal, contractual, or security risks if applicable.
6. An error budget large enough to support practical decisions.

If an SLO is lower than what users need, the team can "meet the SLO" while delivering a poor experience. If it is set far above capability or detached from real need, the budget stays exhausted and policy permanently blocks changes, defeating its balancing role.

## 6. The Error Budget as the Economic Unit of Reliability

Consider two extremes:

**Optimizing solely for release velocity:**
- Continuous releases without bounding blast radius.
- Frequent minor incidents erode user trust.
- Teams chase rollbacks/hotfixes, reducing actual long-term delivery speed.

**Optimizing solely for absolute uptime:**
- Restricting nearly all changes even when reliability is already sufficient.
- Features that improve user experience ship slowly.
- Underlying failures from infrastructure, dependencies, or drift still happen.
- Safety degrades because security patches and needed refactors are delayed.

An error budget frames a concrete question: **"How much risk headroom does the organization have left, and which changes are worth spending that headroom on?"**

The process is not just reacting when budget runs out. It also allocates engineering effort:
- When budget is healthy and stable: prioritize new features, UX improvements, and controlled experiments.
- When budget drops rapidly: reduce blast radius, strengthen canaries/gates, and focus on error causes.
- When budget is exhausted: prioritize preventing incident recurrence, capacity, automation, observability, and reliability-restoring changes.
- When an item is likely to improve reliability: do not mechanically block it just because it is a "deployment."

**The error budget is a tool for both Product and Engineering**, not a KPI handed solely to operations.

## 7. Rolling Windows vs. Calendar Windows

### Calendar Window

For example, a 99.9% SLO for November. Every request from the first to the last day of the month is added to `N` and `B`. In the new month, budget figures for the new window start fresh.

Advantage: easy to align with monthly reporting. Drawback: near month-end, having little or abundant remaining budget can skew decisions sharply compared to month-start; "a new month resets past errors" does not match user memory.

### Rolling Window

For example, continuously recomputing the SLI over the **most recent 30 days**:

```text
Current date - 30 days ----------------------> Present
      ^                                      ^
      old data exits window                  new events enter
```

Advantage: no artificial cliff at month boundaries; reflects recent quality. Drawback: remaining budget also changes as old errors age out of the window, not only from new failures. Dashboards must interpret this accurately.

Teams must agree on:
- Timestamps, timezones, and period boundaries.
- Denominator sources and handling of missing data.
- How to treat incidents spanning across windows.
- That organizational reporting windows and operational alerting windows may differ.

**Never manually reset the budget to declare a service healthy** after an incident if current experience is still degraded. A rolling SLO is a measurement, not an incident memory or an erasure of remediation responsibility.

## 8. Burn Rate: Budget Consumption Speed

**Burn rate** measures the current error rate relative to the average error rate allowed to exactly meet the SLO over the full window.

For a request-based SLO with error allowance `E = 1 - T`:

```text
Observed bad-event fraction over short window = p
Burn rate = p / E
```

Example for a 99.9% SLO, `E = 0.001`:
- 0.1% error rate → burn rate = 1.
- 0.2% error rate → burn rate = 2.
- 1.44% error rate → burn rate = 14.4.
- 0.01% error rate → burn rate = 0.1.

**Burn rate 1** means the budget is being consumed at the exact average allowed rate; if sustained for the entire window, it hits the SLO threshold. Burn rate 14.4 means the current rate is 14.4 times the allowed pace. It does not indicate how much budget remains.

An approximate expression for the **fraction of budget spent over interval Δt** when traffic is relatively steady and the SLI is request-based:

```text
Fraction of budget spent ≈ burn_rate × (Δt / SLO_window)
```

With a 30-day rolling window = 720 hours:
- Burn 14.4 sustained for 1 hour → about 2% of budget.
- Burn 6 sustained for 6 hours → about 5% of budget.
- Burn 1 sustained for 24 hours → about 3.33% of budget.

These numbers assume roughly uniform traffic distribution. If traffic concentrates heavily by hour, a **request-based budget is consumed by eligible request count**, not uniformly by time. Dashboards must track both error fraction and request counts rather than just multiplying burn rate by elapsed time.

### High Burn Rate with Abundant Remaining Budget

A service ran smoothly for 28 days and still has 95% budget left. A deploy starts causing 15% of requests to fail over 10 minutes. Abundant remaining budget is no excuse to keep rolling out: a **very high burn rate** signals immediate intervention before user impact spreads.

### Low Burn Rate with Exhausted Budget

A service just came out of a major incident, and its error rate is now stable. A low burn rate indicates the outage has ended, yet the 30-day rolling budget may still be negative. Policy should prioritize preventing recurrence and restoring trust, not automatically treating every stable minute as sufficient to ship every high-risk change.

## 9. Multi-Window, Multi-Burn-Rate Alerting

Alerting solely on "remaining budget below 10%" is often too slow when a sudden outage strikes. Alerting solely on a 5-minute error rate is noisy due to sampling, low traffic, and brief bursts.

**Multi-window burn-rate** combines a long window to confirm sustained impact and a short window to confirm the error is still ongoing. Example reference model for a 99.9% SLO over rolling 30 days:

| Tier | Long Window | Short Window | Burn Threshold | Operational Meaning |
| --- | --- | --- | --- | --- |
| Fast, severe | 1 hour | 5 minutes | 14.4 | High speed; requires rapid response |
| Slow, sustained | 6 hours | 30 minutes | 6 | Less abrupt errors that still consume substantial budget |

Both **windows** should exceed the threshold before the corresponding alert fires, per the designed rule. This is a common reference example for reasoning; organizations must tune durations, burn levels, routing, and traffic guards to each specific SLO.

With a 30-day window and assuming steady traffic:
- Burn 14.4 over one hour corresponds to roughly 2% of budget.
- Burn 6 over six hours corresponds to roughly 5% of budget.

Evaluation frequency, recording rule behavior, missing metrics, and request volume must be verified. A low-traffic API can hit a 100% error rate from a single bad request, so a minimum volume condition or supplemental SLI may be needed to reduce noise. However, **never filter out all low-traffic alerts** if individual requests are critical.

### Responding to Alerts

- **Urgent page:** when burn is high enough and ongoing, requiring an on-call responder.
- **Ticket/working-hours:** when burn is smaller but sustained and below paging thresholds.
- **Release guardrail:** use burn rate and remaining budget to throttle rollout speed.
- **Root cause:** link alerts to operations, dependencies, change IDs, traces, and runbooks.

Alerts are signals to address SLO risk; do not generate one page per service when a single infrastructure failure causes dozens of SLOs to burn simultaneously. Use deduplication and incident coordination.

## 10. How Much Budget Remains? Two Views to Display

A decision-making dashboard should display both **remaining inventory** and **consumption rate**:

```text
Error budget remaining:       25%
Burn rate 5m:                0.4
Burn rate 1h:                0.7
Burn rate 6h:                1.1
Eligible requests 30d: 10,000,000
Bad requests 30d:          7,500
Allowed bad requests:     10,000
Current release version: checkout@2.18.4
```

Figures are illustrative. If 25% budget remains yet burn jumps from 0.4 to 15 after a canary, evaluate the rollout immediately. If 5% remains yet burn is ≈0 and the incident is resolved, reduce release risk during recovery instead of making pointless firefighting changes.

Three questions:
1. **How much error headroom remains?** Remaining budget and incidents still active in the window.
2. **Is it burning fast or slow?** Burn rate across multiple time horizons.
3. **Where do errors originate and how can they be controlled?** Endpoint, dependency, deploy, config, resource saturation, or security outage.

Do not make decisions from a single remaining-budget percentage without understanding which users are impacted and whether the issue has stopped.

## 11. Error-Budget Policy: Turning Metrics into Decisions

A policy must be **agreed upon before an incident occurs**, with owners, thresholds, effective durations, and exceptions. The following table is an example to customize, not a mandatory standard:

| Suggested State | Reference Facts | Direction of Action |
| --- | --- | --- |
| **Normal** | Ample budget remaining, burn stable below thresholds | Deploy via normal pipeline with standard canary/rollback |
| **Caution** | Budget declining rapidly or a burn alert is ongoing | Shrink release batches, strengthen contract/canary checks, limit risky changes |
| **Prioritize reliability** | Budget nearly exhausted, repeated incidents, or burn substantially above threshold | Defer high-risk feature releases; prioritize bug fixes, capacity, resilience, and telemetry |
| **Budget exceeded** | Window SLO missed or major user impact continues | Investigate, apply release exception review, focus on recovery and recurrence prevention |

An organization might use thresholds like **25%** or **10% remaining budget** to trigger discussions, though these are only starting points. Low-request systems or incidents severely affecting key customer segments may need different rules.

Policy must not mean "at 0%, block merging every commit." Changes that **restore or improve reliability**, mandatory security patches, expiring certificate replacements, data-loss prevention migrations, and reviewed safe fixes remain permitted.

### Decision Authority

Clear governance should establish:
- Service owners are accountable for SLO signals and operational health.
- Product owners participate in prioritizing features versus reliability.
- SRE/Platform supports SLI standards, tooling, capacity, and incident reviews.
- Release approver/incident commander handles emergency exceptions.
- Which cases trigger automatic rollback versus human decision.

Do not let a dashboard act as an absolute authority if telemetry is broken or missing data. Every exception can carry a rationale, time limit, and monitoring plan.

## 12. What Is Change Velocity and Why Manage It?

"Change velocity" is not merely commit count or deploy count. It encompasses the ability to deliver value safely to users, such as:
- Lead time from PR to useful release.
- Frequency of releasing a service independently.
- Time to detect defects after deployment.
- Time to recover when a release causes an incident.
- Change failure rate and user impact of changes.
- Percentage of releases modifying a single service without system-wide lockstep.

An organization with many deployments but constant rollbacks may have high apparent velocity yet low **effective delivery**. Error budgets bring the cost of user impact into discussions about velocity.

Do not measure individual productivity by "failed requests caused by developer X's commit" or "budget spent by team Y." Reliability is the outcome of many factors: architecture, infrastructure, traffic, processes, tests, and product choices. Turning budgets into a blame metric encourages teams to hide failures, redefine metrics, or avoid deploying necessary fixes.

## 13. Deciding by Type of Change, Not Just Budget State

Two releases on the same day do not carry the same risk:

| Change Type | Risk | Appropriate Guardrails |
| --- | --- | --- |
| UI copy edit with no backend impact | Usually small, scope-dependent | CI, canary/feature flag as needed |
| Checkout business logic change | High for revenue and correctness | Contract, integration, canary, business SLI, rollback |
| Database schema change | Risk of breaking mixed versions/rollback | Expand–migrate–contract, migration tests, data backup |
| Event schema change | Can break old consumers and flood DLQ | Schema compatibility, consumer-driven tests, staged emission |
| Base runtime/library upgrade | Affects multiple services | Affected-target CI, phased rollout |
| Performance/DB index tuning | Can improve or cause table locks | Load tests, query analysis, safe migration |
| Urgent security patch | Delay also carries high risk | Fast-track with canary/rollback and heightened monitoring |
| Expiring certificate/secret rotation | Not doing it guarantees an outage | Overlap, readiness, staged rollout, validation |

During a low-budget state:
- Defer large feature changes with wide blast radius when not urgent.
- Prioritize fixing incident recurrence, load shedding, retry budgets, or data corruption.
- If a high-risk change must deploy, apply mitigations: small canary, feature flag off by default, off-peak deploy, direct owner observation, rollback plan.
- Use telemetry to decide halt/continue by **user impact**, not merely Ready pod ratio.

**Delayed changes also carry risk.** Avoid policies that inadvertently block CVE patches, data-loss prevention migrations, or fixes for an actively burning bug.

## 14. Canaries and Progressive Delivery Preserve Budget

Canaries limit blast radius before full rollout:

```text
New version
     |
     v
1% traffic → evaluate SLI/business metrics
     |
     v
5% traffic → evaluate with sufficient sample size
     |
     v
25% traffic → check by tenant/region/endpoint
     |
     v
100% traffic or rollback
```

The percentages are **illustrative examples**, not default configs. 1% traffic may be too little to draw conclusions for low-traffic APIs or rare errors. When risk affects a specific tenant group, random traffic splitting may miss that group.

Canaries require:
1. A stable baseline of the old version, or traffic-adjusted comparison.
2. Appropriate metric groups: errors, latency, correctness, business conversion, DB saturation.
3. Accounting for sample size and variance; never declare success because 3 requests returned 200.
4. Clear evaluation deadlines and handling of missing metrics.
5. Rollback based on appropriate thresholds and confidence levels.
6. Schema/event compatibility while old and new coexist.
7. Auditing of continue or halt rollout decisions.

A canary reduces blast radius, yet **does not make a globally breaking schema change safe**. If a database migration runs before the canary and drops a column, all old pods can break immediately even when only 1% of traffic hits the new version.

## 15. Feature Flags, Kill Switches, and Blast Radius Reduction

Feature flags allow deploying code without enabling the new business path. When error budget is tight, this pattern separates **artifact release** from **risk activation**.

```text
Deploy code with new feature → Flag OFF
            |
            v
Enable flag for internal tenant
            |
            v
Enable for a small user cohort
            |
            v
Monitor business SLI and error budget
            |
            +→ If bad: Flag OFF / rollback
            |
            v
Expand in waves
```

Guardrails:
- Never let flags become an authentication/authorization bypass.
- Assign an owner and an expiry/deletion plan to avoid technical debt.
- Test both flag ON/OFF and mixed-version behavior.
- Configure safe fallbacks if the feature flag service becomes unavailable.
- Document which telemetry measures the flag-enabled cohort.
- For operations with side effects (payments, data writes), turning a flag off does not automatically undo already-executed actions; reconciliation/compensation is required.

If a flag only affects 5% of requests, the aggregate SLI can mask severe errors in that cohort. Measure both the **overall SLO** and the **risky rollout path** so large numbers do not hide small cohorts.

## 16. Microservices: One Journey Can Burn Multiple Budgets

Example checkout flow:

```text
Client
  |
  v
Gateway → Checkout → Inventory → Payment
                       |             |
                    Database       Provider
```

Each service has its own SLO, yet users care whether **checkout completes accurately and on time**. If a Payment call times out, the entire checkout can fail even while Gateway and Checkout remain "up."

Recommended practices:
- Define a **journey SLI** for the checkout action at an entry point close to users.
- Maintain separate SLIs for Checkout, Inventory, and Payment for diagnostics.
- Attach traces and correlation IDs to identify the dependency causing impact.
- Measure timeouts at the edge, even when downstream does not emit error metrics.
- Do not multiply one failed user journey into many "bad user requests" simply because services retry; however, each service can track its own metric for operations it owns.
- Distinguish user-level impact from internal request-level metrics when reporting.

### A Theoretical Calculation

If three mandatory services on a synchronous path each have 99.9% availability and failures are assumed independent, the probability that all three are simultaneously available is:

```text
0.999 × 0.999 × 0.999 ≈ 0.997003
                              ≈ 99.7003%
```

This is an illustrative calculation, not a production estimate when there are common-mode failures, retries, caching, async processing, or correlated failures. It demonstrates that **individual service SLOs do not automatically guarantee the journey SLO**.

Therefore, error budgets must be decided at least at two levels: critical user journeys and the services/dependencies serving them. Definitions across levels must remain consistent—do not casually add or subtract service budgets as a shared cash pool.

## 17. Attributing Error Budget Across Services and Dependencies

Suppose the Checkout SLO is 99.9%, and multiple components contribute failures. An incident attribution table can be built:

| Impact Source | Bad Checkout Requests (Example) | Observation |
| --- | ---: | --- |
| Checkout code | 1,200 | Post-deploy bug |
| Inventory timeout | 2,300 | Connection pool exhaustion |
| Payment provider outage | 3,500 | External dependency |
| Gateway routing | 500 | Misconfiguration |
| Unknown/other | 500 | Needs better tracing |
| **Total** | **8,000** | In an example window with 10,000 budget |

These figures illustrate grouping root causes and assume **no double-counting** of requests. In practice, a single request may be affected by multiple causes; classification rules should assign a primary cause or a consistent attribution scheme. **The journey error budget counts user failures**, not a simple sum across individual service dashboards.

A service cannot simply declare "provider's fault, excluded from SLO" if users genuinely could not complete the business flow and the contract does not allow the exclusion. Root-cause analysis assigns remediation work, not an erasure of user impact.

Teams can:
- Negotiate dependency SLOs when selecting providers.
- Support fallbacks or a valid pending state when the business contract permits.
- Reduce unnecessary synchronous dependencies.
- Use circuit breakers/bulkheads to prevent cascading failures.
- Build reconciliation when payment outcomes are indeterminate.
- Propose business continuity plans for critical dependency outages.

## 18. Full Example: 20% Budget Remaining Before a Major Release

A checkout system uses a 30-day request-based SLO of 99.9%, and at evaluation time shows:

```text
Eligible requests 30d:    10,000,000
Allowed bad:                  10,000
Observed bad:                  8,000
Remaining:                     2,000 (20%)
Current burn rate 1h:            0.8
Next change:      pricing logic change and retry config update
```

The new release is planned for 100% of traffic, yet the retry change could send more requests to Payment when the provider slows down.

A decision review should examine:
1. **Change risk:** does it touch payment correctness, idempotency, and concurrency?
2. **User impact potential:** if it fails, how many transactions/tenants are impacted?
3. **Mitigation:** are feature flags, canaries, deadlines, and rollbacks verified?
4. **Reliability debt:** where did the recent 8,000 errors come from; are any recurring?
5. **Urgency:** does the new feature have a hard deadline, or is it an improvement that can wait?
6. **Budget forecast:** if errors spike during a peak hour, how much headroom remains?
7. **Ownership:** who watches the dashboard, and who has authority to halt rollout?

A sound decision might be:
- Deploy the retry budget/guardrail fix separately if it reduces risk.
- Defer or narrow enabling the new pricing logic if not urgent.
- Run a small canary with halt criteria tied to the checkout SLI and payment anomalies.
- Do not make breaking schema changes or remove the old processing path before proving compatibility.
- After release, record results against baseline to refine the policy.

This is a weighed judgment example, **not an automatic rule** that 20% budget always bans releases.

## 19. When Budget Is Negative or the SLO Is Violated

If total bad requests exceed the allowed budget:

```text
Allowed bad: 10,000
Observed bad: 12,500
Remaining: -2,500
Budget consumed: 125%
Window SLO is violated
```

Separate three tasks:
- **Stop ongoing errors:** rollback, toggle off, scale/capacity, fix dependency.
- **Reduce recurrence risk:** incident review, test gaps, contract validation, fault isolation.
- **Restore release policy:** define when normal releases can resume and under which guardrails.

In a rolling window, the budget can turn positive again as old incident data ages out and the system stabilizes. That **does not prove** the root cause was fixed. Therefore, require additional conditions such as implemented mitigations, assigned owners for key actions, stable burn, and recovered business SLIs.

Certain changes should be prioritized **even when budget is negative**:
- Fixing the bug causing ongoing errors.
- Critical security patches.
- Key/certificate rotations preventing an imminent outage.
- Improving idempotency, bulkheads, timeouts, and circuit breakers.
- Data-loss prevention migrations or restoring rollback capability.

A good policy restricts **unnecessary risk**, not risk-reducing work.

## 20. When Traffic Is Low or Highly Skewed

An admin API receiving only 20 requests per day should not share the same alerting policy as Checkout at 100,000 requests/minute without adjustment.

With 20 requests and one failure, the error rate is 5%. The burn rate relative to a 99.9% SLO is 50, yet a single sample can be noisy. Conversely, if that request is a large money transfer, a single failure can be critical despite low traffic.

Approaches:
- Choose an appropriate window and ensure sample size for statistical decisions.
- Alert on **absolute critical events** in addition to error-rate alerts.
- Use synthetic tests and business transaction checks when traffic is too low.
- Avoid hiding failures by aggregating endpoints of vastly different criticality.
- Consider request-weighted SLIs or tiered customer journeys if clearly agreed upon.
- Surface missing telemetry status; "zero errors seen" does not equal "all requests measured."
- Maintain manual guardrails for rare operations with major consequences.

A service-wide SLI can look great while 100% of an enterprise customer's requests fail. Slice by region, customer tier, or critical operation in diagnostics, without necessarily putting user IDs into time-series labels.

## 21. Impact of Latency and Partial Failures on Budgets

Not every outage produces HTTP 500. A service can:
- Return 200 after 30 seconds while the client times out after 3 seconds.
- Return 202 and leave the workflow stuck past its deadline.
- Return partial data that the UI cannot use.
- Retry and succeed, while double-charging the customer.
- Process duplicate events that corrupt reporting state.

For a latency SLO of "99% of valid requests complete under 500 ms," any request taking over 500 ms is a **bad event** for the latency SLO even with HTTP 200. For a correctness SLO, a fast but wrong response is also bad.

Multiple SLOs can coexist, for example:
- Availability ≥ 99.9%.
- Latency under 500 ms ≥ 99%.
- Order payment correctness ≥ 99.99% per business definition.
- Event-to-effect completion within 2 min ≥ 99.5%.

Do not arbitrarily combine these SLO budgets into a single number. Each SLO has its own population, target, and unit. One failure can violate multiple SLOs and should be viewed from each angle, while incident reviews still avoid double-counting impacted users.

## 22. Collecting Telemetry in Microservices Environments

### Where Should Good SLIs Be Measured?

- **Edge/Gateway:** suitable for user-facing request success/latency, though it may miss async outcomes.
- **Service ingress:** suitable for a single service's boundary, aiding failure breakdown.
- **Client/SDK:** reveals timeouts or errors the client actually observes.
- **Workflow state store:** suitable for orders/shipments/payments completing across multiple events.
- **Synthetic probes:** supplements low-traffic flows and deployment checks.
- **Partner telemetry:** helps diagnose external outages, though it does not replace user-journey SLIs.

Metrics require:
- Stable operation/route names, status/error classes, region, deployment version.
- Enough resolution to catch bursts, while retaining aggregates long enough for the SLO window.
- Proper sampling strategy: metrics must not rely solely on unadjusted sampled traces.
- Handling of ingestion delay, counter resets, and telemetry gaps.
- No secrets, bearer tokens, sensitive payment values, or user IDs in labels.

### Illustrative Counter Example

```text
checkout_requests_total{
  route="/checkout",
  outcome="good"
}

checkout_requests_total{
  route="/checkout",
  outcome="bad"
}
```

`outcome` must be assigned per defined SLI rules, not arbitrarily derived from HTTP status alone. For the same operation, `good + bad` must accurately reflect eligible requests in the chosen population. Label values must stay consistent so queries do not drop a traffic subset.

## 23. Illustrative PromQL for Request-Based SLIs

Suppose a metric exists:

```text
checkout_requests_total{outcome="good"}
checkout_requests_total{outcome="bad"}
```

Compute the bad ratio over a 5-minute window in illustrative PromQL:

```promql
sum(rate(checkout_requests_total{outcome="bad"}[5m]))
/
clamp_min(
  sum(rate(checkout_requests_total[5m])),
  1e-9
)
```

With a 99.9% SLO, the 5-minute burn rate is:

```promql
(
  sum(rate(checkout_requests_total{outcome="bad"}[5m]))
  /
  clamp_min(sum(rate(checkout_requests_total[5m])), 1e-9)
)
/
0.001
```

For a one-hour window, replace `[5m]` with `[1h]`. Multi-window alerts require appropriate recording rules and comparing **both long and short windows** per policy. Snippets here illustrate principles, not ready-to-paste production alert configurations.

Notes:
- `rate` on counters handles counter resets per Prometheus semantics, yet queries still must handle missing series and low traffic.
- The denominator must cover all **eligible requests**, without mixing in endpoints outside the SLO.
- If histograms/metrics carry region/route labels, aggregation must preserve or drop labels intentionally.
- If an interval has zero requests, dividing by epsilon can return `0` rather than "missing data"; handle that case in policy and alerting.
- 30-day Prometheus data requires sufficient retention/recording rules, and rolling budget reports must account for sampling/retention discrepancies.

### Latency Threshold SLI

With histogram `http_server_request_duration_seconds` and a 0.5-second threshold, the fraction of requests under the threshold can be computed using the histogram bucket:

```promql
sum(rate(http_server_request_duration_seconds_bucket{
  route="/checkout",le="0.5"
}[5m]))
/
clamp_min(
  sum(rate(http_server_request_duration_seconds_count{
    route="/checkout"
  }[5m])),
  1e-9
)
```

This only computes the latency histogram ratio. If the metric includes 5xx requests, adjust it to measure **good result AND within threshold**, rather than treating a fast error as a good request. Histogram instrumentation and label conventions depend on framework and version; verify against actual telemetry.

## 24. Designing SLO Recording and Decision Dashboards

A dashboard for operations/release teams should include:

| Component | Purpose |
| --- | --- |
| SLO name and owner | Clarifies accountability and population |
| Target + rolling window | Shows quantitative objective |
| Eligible events 30d | Shows actual volume |
| Good/bad events | Verifies calculation |
| Budget allowed/consumed/remaining | Shows risk headroom |
| Burn rate 5m/1h/6h | Detects error velocity |
| Current incident status | Distinguishes ongoing vs. ended errors |
| Recent deployments/change IDs | Correlates with incidents |
| Top offending operations/regions | Scopes blast radius |
| Dependency errors/latency | Identifies transitive causes |
| Release policy state | Surfaces guardrail-driven decisions |
| Telemetry health | Detects missing metrics and data delay |

Never show "budget remaining" without linking to the SLI specification. Teams cannot make sound decisions if they do not know what qualifies as bad.

For microservices, per-service dashboards are needed for diagnostics, alongside an overview of **critical journeys** such as checkout, login, refunds, and timely notifications.

## 25. Incident Response Driven by Budget Consumption Speed

When a burn-rate alert fires:

1. **Confirm user impact:** which SLI dropped, which operations/regions/tenants, how many requests or workflows are affected.
2. **Check recent changes:** deploys, configs, feature flags, DB migrations, certificate/secret rotations, DNS, provider releases.
3. **Contain blast radius:** rollback/halt canary/toggle flag off if safe; reduce retries, shed load, engage circuit breakers.
4. **Isolate cause:** upstream/downstream, DB saturation, message lag, auth failures, timeouts.
5. **Coordinate owners:** engage the right service owners and platform/dependency owners.
6. **Monitor burn recovery:** verify error rates and SLIs return to baseline, not just Healthy pods.
7. **Inspect async fallout:** backlogs, pending operations, DLQ, duplicate side effects, data inconsistencies.
8. **Record events and release decisions:** which version was halted and what criteria allow resuming.

A severe outage that has stopped can still leave the rolling budget negative. Incident reviews must capture both *whether rapid budget burn stopped* and *whether recurrence preventions were built*.

Never wait for the budget to hit 0% before responding to an active incident burning rapidly.

## 26. Blameless Error-Budget Reviews and Postmortems

Error budgets work best within a recurring review cadence:

```text
SLO results for last 30 days
          |
          v
Top user-impact incidents
          |
          v
What exhausted budget?
          |
          v
Action items by risk reduction
          |
          v
Release policy for next iteration
          |
          v
Owner + deadline + verification
```

A review session can ask:
- Which incidents consumed the most budget?
- How much came from new changes versus dependencies/infrastructure/capacity?
- Did the SLI accurately reflect user experience?
- Did burn-rate signals alert in time?
- Which guardrails were missing: contract tests, canaries, rollbacks, monitoring, timeouts, idempotency?
- Should investments target tail latency, availability, or correctness?
- After mitigation, what test proves the failure will not recur?
- Which reliability items should take priority before the next feature release?

Do not "punish" a team for spending error budget on valuable innovation within accepted bounds. Learn from failures, reduce probability and blast radius, and maintain transparent accountability for user impact.

## 27. Opportunity Cost: Which Reliability Investments Yield the Most Value?

When budget is low, not all reliability work is equally effective.

Examples:
- Adding end-to-end timeouts can stop thread pools from blocking when a provider slows down.
- Isolating a bulkhead for Recommendations API prevents it from breaking Checkout.
- Optimizing DB queries lowers p99 and connection saturation.
- Improving automated rollbacks shrinks incident duration from 20 minutes to 3 minutes.
- Adding idempotency/reconciliation reduces duplicate charge errors.
- Improving burn-rate alerting speeds up incident detection.
- Moving notifications to async if the business flow does not require synchronous delivery.
- Testing migrations before rollout prevents consumer-wide outages.

To prioritize, evaluate:
1. Frequency of the failure mode.
2. Blast radius and severity.
3. Current detection/recovery time.
4. Expected reduction in bad events.
5. Development cost, operational cost, and newly introduced complexity.
6. Risk introduced by the reliability change itself.

Do not default to "an extra week of infrastructure work" every time budget runs out. Prioritize actions based on incidents causing real user impact and measure outcomes after deployment.

## 28. When Reliability-Focused Changes Also Carry Risk

A circuit breaker fix can accidentally trip too early; an index migration can lock a table; a timeout tweak can cause excessive rejections. Therefore, "reliability changes" are not exempt from testing and canaries.

A mature policy distinguishes **intent** from **execution risk**:
- Permit fast-tracking a fix that mitigates an active incident.
- Require testing/fallback/rollback commensurate with blast radius.
- If rollback is impossible due to schema, require a forward-fix or migration strategy.
- Monitor SLIs after the change; do not declare success just because a PR merged.
- Assign an owner and escalation path in case the fix increases burn rate.

Change velocity during budget exhaustion does not necessarily drop to zero; it shifts focus toward **changes with high reliability benefit and controlled risk**.

## 29. Multi-Service Changes: Never Lock Down the Whole Organization on One SLO

If Payments is burning budget severely while Docs Service has a healthy SLO, banning all company-wide releases may be unnecessary. Conversely, if multiple services share a malfunctioning deployment platform, releasing any service on that platform carries risk.

A policy based on **blast radius and dependency graph**:
- Tie SLO policies to specific services or user journeys.
- When a shared dependency degrades, apply guardrails to services that actually depend on it.
- Changes outside the failing path can proceed with appropriate evidence.
- Changes to shared libraries, API Gateways, service meshes, or DB schemas require wider review scope.
- Never ignore a Journey SLO breach simply because individual service SLOs still pass.
- Encourage service ownership while maintaining cross-team incident coordination.

A safe change in service A can still add load to saturated dependency B; "A has a healthy budget" is insufficient reason to skip system-wide assessment.

## 30. Rolling Deploys, Contracts, and Budgets

Independent deployment helps velocity, yet live environments run old and new service versions simultaneously:

```text
Checkout v2 → Payment v1   (during canary)
Checkout v2 → Payment v2   (after provider rollout)
Checkout v1 → Payment v2   (during rollback)
```

If API/event contracts are incompatible, a single rollout can burn massive budget in minutes. Therefore:
- Run contract tests across supported versions.
- Follow expand–migrate–contract for schema migrations.
- Use feature flags to control when new fields/enums are emitted.
- Ensure canaries receive representative consumer traffic.
- Test rollbacks against already-emitted data/events.
- Release records should capture image digests, schema versions, and producer/consumer versions.
- Slice SLO monitoring by deployment version/cohort where cardinality budget permits.

Do not equate "a green commit" with "100% safe to deploy." CI proves specific properties; error budgets and canaries observe live system behavior.

## 31. Measurement Risks: Pretty Metrics Do Not Mean a Healthy System

Anti-patterns that strip metrics of value:

**Excluding 5xx from the denominator:** fewer requests counted and artificially inflated good ratios.

**Measuring only the backend:** gateway or DNS failures prevent clients from reaching the backend while backend SLIs stay green.

**Measuring only average latency:** p99 can be terrible despite a good average.

**Treating HTTP 200 as unconditional success:** incomplete workflows or corrupted data still fail users.

**Ignoring a failing tenant:** global aggregation hides a severely impacted small cohort.

**Reporting only remaining budget:** misses an active incident burning budget rapidly.

**Halting releases on missing metrics without a fallback plan:** telemetry outages need an "unknown" state and a guardrailed decision process, not arbitrary classification as good or bad.

**Redefining SLIs post-incident to "reclaim budget":** erodes trust in policy. If a definition is genuinely flawed, version it, record the timestamp, and adjust transparently.

**Using budgets to rank individuals:** incentivizes hiding incidents and skewing error classification.

The goal is measuring user experience and steering risk, not crafting a flattering scorecard.

## 32. A Sample SLO and Error-Budget Policy in Markdown

```markdown
# SLO: Checkout API

Owner: Commerce Platform / Checkout
Service: checkout-api
SLI:
  Good = eligible checkout request completes per contract
         within <= 2 seconds
  Bad  = timeout, 5xx, wrong business outcome, or slower than 2 seconds
Population:
  Valid user checkout requests at the API edge
  as defined, excluding clearly specified invalid client requests
Target: 99.9%
Window: rolling 30 days
Error allowance: 0.1% eligible requests

Alert policy:
  Fast burn: 14.4 over 1h AND 5m -> page
  Slow burn: 6 over 6h AND 30m -> page/ticket based on impact

Release policy:
  - Normal: healthy SLO, no severe burn alerts
  - Caution: rapid budget drop -> smaller canary + release review
  - Restricted: budget near/exhausted -> defer non-essential risky changes
  - Exceptions: urgent security/reliability fixes reviewed separately

Data sources:
  Edge request metrics
  Checkout workflow business metrics
  Distributed traces
Runbook:
  Links to dashboard, canary halt, and rollback procedure
```

This is an illustrative template; add specific owners, endpoints, query logic, evidence, and versioning. **The alert AND condition must reflect both windows crossing the threshold** and match actual traffic—do not deploy verbatim without validating telemetry.

## 33. Practice Exercises

### Exercise 1 — Request-Based Budget Calculation

SLO = 99.9%, window has 12,000,000 eligible requests and 7,200 bad requests. Calculate allowed bad requests, budget consumed, remaining budget, and explain why remaining budget alone is insufficient to approve a rollout.

### Exercise 2 — Time-Based Calculation

Time-based SLO of 99.95% over 30 days. Compute the downtime budget in minutes. Explain why these minutes cannot be converted directly into failed HTTP request counts without knowing traffic distribution.

### Exercise 3 — Burn Rate

With a 99.9% SLO, the error rate over the past 1 hour is 1.44%. Compute the burn rate and estimate the fraction of the 30-day budget consumed in 1 hour under uniform traffic. Compare this with an alert where the 5-minute short window has already returned to normal.

### Exercise 4 — Accurate SLI for Async

A shipment workflow accepts requests returning 202, then a consumer processes them within at most 2 minutes. Define good/bad events around the operation deadline without counting 202 as business completion. Describe how to measure backlog age and late completions.

### Exercise 5 — Making a Release Decision

Checkout has 8% budget left, 6h burn rate is 7, and Payments recently had an outage. The team proposes releasing a major pricing refactor. Make a conditional decision and list the evidence needed before a canary.

### Exercise 6 — Reasonable Exception

Budget is negative, yet Gateway's TLS certificate expires in two days. Draft a plan for staged certificate rotation, trust validation, canary, monitoring, and ownership rather than freezing all changes.

### Exercise 7 — Multi-Service Journey

Gateway, Orders, and Payments each meet their own SLOs, yet the checkout user journey misses its SLO. List at least three possible causes, design an edge SLI, and analyze cross-service correlation.

### Exercise 8 — Misleading Dashboard

A dashboard displays only pod uptime and Checkout backend HTTP 200s. Users still report being unable to pay. Add the signals and real good-event criteria needed.

### Exercise 9 — Canary Reducing Blast Radius

A new deployment might increase timeouts for 5% of traffic. Design cohort metrics, observation duration, rollback criteria, and how bad events from the canary count toward the shared budget.

### Exercise 10 — Organizational Policy

Write a brief policy covering normal/caution/restricted states. Specify owners, release exceptions, rollback authority, minimum metrics, and a blameless recurring review mechanism.

## 34. Key Takeaways

- **SLIs measure actual quality; SLOs set targets; error budgets quantify acceptable deviation within a window.**
- **Error budgets guide trade-offs between innovation and reliability**, not permission to intentionally break things.
- **Request-based and time-based budgets are not arbitrarily interchangeable**; always state the denominator and measurement window.
- **Burn rate is budget consumption speed, not remaining budget.** Track both to respond in time.
- **Multi-window alerts** distinguish sudden outages from sustained degradation; tune to traffic and real behavior.
- **Release policies must be agreed upon before incidents** with clear exceptions for security/reliability fixes.
- **Canaries, feature flags, rollbacks, and contract compatibility** reduce per-change risk; they do not replace business-logic correctness.
- **User-journey SLOs can differ from per-service SLOs**, especially with transitive timeouts and shared dependencies.
- **The goal is not 100% uptime at any cost**, but the quality users need alongside sustainable delivery velocity.
- **Use incidents and budget reviews to learn and invest in reliability**, never to punish individuals or conceal failures.

### References

- Google SRE Book — Service Level Objectives: https://sre.google/sre-book/service-level-objectives/
- Google SRE Book — Embracing Risk: https://sre.google/sre-book/embracing-risk/
- Google SRE Workbook — Implementing SLOs: https://sre.google/workbook/implementing-slos/
- Google SRE Workbook — Alerting on SLOs: https://sre.google/workbook/alerting-on-slos/
- Google SRE Workbook — Error Budget Policy: https://sre.google/workbook/error-budget-policy/
- Prometheus — Querying Functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — Metrics: https://opentelemetry.io/docs/concepts/signals/metrics/
- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/

The formulas, numeric examples, and release policies in this lesson illustrate principles. Before applying them as production gates, validate the SLI specification, traffic distribution, PromQL/query semantics, and operational needs of the actual system.

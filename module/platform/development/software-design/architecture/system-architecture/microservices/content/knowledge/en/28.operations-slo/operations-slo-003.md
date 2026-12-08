# Designing Impact-Based Alerts Instead of Resource-Only Alerts

## 1. Problem: A "Red" System Does Not Equal Impacted Users

In a multi-service system, dashboards often contain hundreds of metrics such as CPU, RAM, disk, connection pools, requests per second, queue depth, restart counts, and latency. Some teams set alerts like "page if CPU > 80%", "page if RAM > 70%", "page on Pod restart", or "page if Kafka consumer lag > 1,000." Those rules can be useful in certain contexts, yet **elevated resource utilization does not by itself prove users are affected**, and **normal resource levels do not guarantee the system is delivering business outcomes**.

For example:

- A replica's CPU rises to 90% while processing a legitimate batch, yet P99 latency, error rate, and business outcomes stay within SLO. Waking on-call at 2:00 AM may create zero value.
- All Pods sit at 20% CPU, yet Payment Service returns 503 because the payment provider refuses connections. Customers cannot place orders; a CPU-based dashboard stays "green."
- Notification queue backlog grows after a campaign, yet emails will finish within 10 minutes against a one-hour commitment. This can be normal behavior.
- §OrderPaid§ queue backlog grows over two minutes and 200 paid orders have not reserved inventory, exceeding a 30-second commitment. This is severe business impact even if queue depth has not hit a generic threshold.

**Impact-based alerting** starts with the question: which users, partners, or essential business processes are failing to receive which outcome, for how long, across what scope, and with what consequences? Resource and component metrics are then used to diagnose causes, prevent outages, or plan capacity.

This document belongs to the **Operations and SLO** track and focuses on designing actionable alerts for microservices, API applications, event-driven workflows, and dependencies. The running example is an e-commerce system with an API Gateway, Order, Payment, Inventory, Fulfillment, Notification, databases, and a message broker.

### Learning Outcomes

1. Distinguish user symptoms from resource metrics and technical causes.
2. Select Service Level Indicators (SLIs) anchored on critical outcomes rather than infrastructure utilization alone.
3. Translate SLOs into error budgets, burn-rate alerts, and actionable thresholds.
4. Classify severity by impact, affected user volume, financial risk, and urgency.
5. Design dashboards, alert routing, deduplication, inhibition, runbooks, and escalation.
6. Write illustrative PromQL queries for request reliability and asynchronous workflows.
7. Handle low traffic, missing data, long-running jobs, dependency outages, retry amplification, and false alarms.
8. Evaluate alert quality via noise, precision, recall, detection latency, and incident outcomes.

## 2. Signal Layering: Outcomes, Symptoms, Causes

Not every metric warrants the same urgency.

| Layer | Question | Examples | Typical Use |
|---|---|---|---|
| **User/business impact** | Are customers getting accurate outcomes on time? | Checkout success, payment outcome, paid orders stuck | Page or incident when violating SLO/risk |
| **Service symptoms** | Is the API or workflow failing its contract? | 5xx, timeouts, P99, queue age, stale projections | Page if reflecting service loss; investigate |
| **Saturation / headroom** | Is a component nearing its limit? | DB pool saturation, disk forecast, CPU throttling | Ticket/warning, sometimes page if imminent outage |
| **Technical causes** | Why is the system impacted? | OOM, lock waits, broker rebalances, network errors | Dashboards, linked alerts, runbooks |
| **Observability health** | Can we trust our metrics? | Metrics scrape failures, data freshness, missing events | Dedicated alert for observability blindness |

A good alert communicates both **impact** and **related evidence**: "Checkout requests failing at 5% over 10 minutes in APAC, 2,400 attempts impacted; Payment gateway 503s increased after release R42." That is far more useful than "CPU payment-service > 80%."

However, this does not mean **deleting all resource alerts**. Predictive signals can warrant early alerting: disk 10 minutes from full, TLS certificate about to expire, database replication lag exceeding RPO, payment quota nearly exhausted, or memory growing at a rate certain to OOM. The reason to alert is **predicted impact within an actionable window**, not abstract high utilization.

## 3. Defining Impact in Microservices

An order placement flow may look like:

~~~mermaid
flowchart LR
    U[Customer] --> G[API Gateway]
    G --> O[Order Service]
    O --> P[Payment Service]
    O --> I[Inventory Service]
    O --> B[(Message Broker)]
    B --> F[Fulfillment Service]
    P --> PSP[Payment Provider]
    I --> DB[(Inventory DB)]
    O --> T[(Workflow Projection)]
    P --> T
    I --> T
    F --> T
~~~

If §POST /orders§ returns §202 Accepted§, checkout cannot yet be considered complete. An §OrderPlaced§ event may lead to §PaymentAuthorized§, §InventoryReserved§, and subsequent terminal states. Alerts must track **the domain definition of success**.

### 3.1. From Journeys to SLIs

| Journey / Capability | What Users Need | Meaningful SLI |
|---|---|---|
| Sign in | Access valid account | % valid login attempts producing success or clear auth error on time |
| Browse catalog | Receive product data | % valid requests served successfully under latency threshold |
| Place order | Order created with clear status | % checkout workflows reaching accepted outcome within deadline |
| Payment | Safe charge, no double charge | % payment intents reaching terminal outcome on time; duplicate charge count |
| Reserve inventory | No overselling | % orders validly reserving inventory; oversell count |
| Refunds | Money returned within commitment | % refunds completed within SLA; overdue pending count |
| Delivery | Orders delivered by promised time | % eligible orders delivered within deadline |
| Notifications | Customers notified per commitment | % notifications delivered/accepted per provider semantics |

**An SLI must specify numerator, denominator, time window, and exclusion rules.** "Payment success" can be measured per HTTP request, per attempt, per payment intent, or per order; these counts are not equivalent.

### 3.2. User-Visible Failures vs. Legitimate Business Declines

A transaction declined by a bank for insufficient funds is not necessarily a reliability failure of the payment system. However, if Payment Service fails to return a clear decline status on time, that is a reliability failure. Separate:

- **Technical failure:** timeouts, 5xx, connection resets, dropped events.
- **Business decline:** expired card, out of stock, valid anti-fraud policy.
- **Uncertain outcome:** PSP accepted or processed, yet the application does not know success or failure.
- **Compensated outcome:** initial step failed and the system safely refunded/released reservations.
- **User success:** workflow reached the committed outcome.

Combine reliability SLIs with business quality metrics; do not force a single "success" ratio to carry every meaning.

## 4. SLI, SLO, SLA, and Error Budget

- **SLI (Service Level Indicator):** measurement of a service property, e.g., ratio of good requests.
- **SLO (Service Level Objective):** target for an SLI over a window, e.g., 99.9% of checkout requests handled on time over 30 days.
- **SLA (Service Level Agreement):** formal agreement with consequences if missed; not identical to internal SLOs.
- **Error budget:** fraction of requests/workflows allowed to miss the target within the SLO window.

Example request-based SLO:

\[
\text{AvailabilitySLI} =
\frac{\text{Good requests}}{\text{Eligible requests}}
\]

If the SLO target is 99.9% over 30 days, the allowed bad-request fraction is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

With 1,000,000 eligible requests in the window, the error budget corresponds to 1,000 bad requests. For a service with steady traffic, 99.9% availability over 30 days intuitively corresponds to about 43.2 minutes of full outage; **this conversion is only for intuition**, because a request-based SLO does not necessarily measure outage duration.

### 4.1. Why Alert on Error Budgets?

Whether a 1% error rate is small or large depends on the SLO. With a 99.9% SLO, a 1% error rate burns budget 10 times faster than allowed. With a 95% SLO, the same error rate may still meet the target. Burn rate reframes "is the error rate high?" into "if this continues, how fast will the budget be exhausted?".

\[
\text{BurnRate} =
\frac{\text{Observed bad-event ratio}}
{1-\text{SLO target}}
\]

Example with a 99.9% target:

| Observed Bad-Event Ratio | Burn Rate | Interpretation |
|---|---:|---|
| 0.05% | 0.5× | Slower than allowed budget pace |
| 0.1% | 1× | Equal to target budget pace |
| 0.6% | 6× | Consuming budget six times faster |
| 1.44% | 14.4× | Consuming budget very rapidly |
| 10% | 100× | Severe outage |

These ratios assume the same SLI and denominator. Do not apply this table to metrics like CPU utilization or P99 latency without first converting them into valid **good/bad event SLIs**.

## 5. Principles for Designing Actionable Alerts

An alert should answer:

1. **Who is affected?** Users, partners, customer segments, transaction flows, region, or tenant scope.
2. **What is the impact?** Unable to sign in, checkout failing, money captured without fulfillment, delayed order delivery.
3. **What is the scale?** Rate, absolute count, monetary/risk value, duration.
4. **How urgent is it?** Time remaining before SLA breach, data loss, or financial risk.
5. **What is the evidence?** SLI/burn rate, dashboards, related technical metrics.
6. **Who owns it?** Service/domain owner, on-call rotation, backup escalation.
7. **What is the first action?** Investigate, rollback, shed load, disable flag, activate DR.
8. **How do we know it recovered?** User outcomes and backlogs return to target, not just Pod Ready.

A **page** is justified only when urgent human intervention is needed, actionable steps exist, and risk is sufficiently high. If action can only happen during business hours or there is no useful runbook, the alert belongs in a ticket/email/report rather than a page.

### 5.1. Signs of Poorly Designed Alerts

- Named only §CPUHigh§ without service/region or impact.
- Missing owner, runbook, or dashboard.
- Flapping continuously because thresholds sit right near baseline.
- On-call routinely acknowledges and ignores it.
- Fires during expected behavior such as scheduled batch peaks.
- A single outage sends hundreds of pages across Pods/instances and dependencies.
- Severe incidents occur with zero alerts because only resources were monitored.
- An alert stays active after business outcomes recover due to lingering non-actionable metrics.

## 6. Page, Ticket, or Dashboard Only?

| Signal | Typically Appropriate Response | Reason |
|---|---|---|
| Checkout SLI burning fast, many customers unable to order | Page | Active impact requiring immediate response |
| Paid orders missing outcomes past deadline, charge risk | Page / domain escalation | Financial and trust risk |
| No serving endpoints in a critical region | Page | User-facing outage |
| API P99 violating SLO sustainably at sufficient traffic | Page or urgent depending on SLO | Degraded experience |
| Disk forecast to fill in 20 minutes | Page | Imminent impact requiring action |
| Certificate expiring in 20 days | Early ticket, deadline-based escalation | Time available to act |
| CPU at 85% during peak while SLIs healthy, with headroom | Dashboard or capacity ticket | No current impact or near-term limit |
| Single Pod restart after rolling deploy | Dashboard | Normal deployment behavior |
| Queue depth rising yet oldest age stays under SLA and draining | Dashboard/warning | Evaluate business lag, not item count alone |
| Notification delivery failure blocking OTPs | Page | Critical capability lost |
| Non-critical worker delayed 3 minutes against a multi-hour SLA | Ticket | No need to wake on-call |
| Telemetry lost on a Tier-1 service | Dedicated monitoring page | Blindness can hide an outage |

Severity depends on the system and policy. For example, "notification" could be low-urgency marketing email, whereas OTP or fraud alerts are critical capabilities; paging generically on §notification_failure§ is imprecise.

## 7. Classifying Severity by Impact

A severity model based on **blast radius, business criticality, duration, and recoverability**:

| Level | Illustrative Criteria | Response |
|---|---|---|
| **SEV1** | Region-wide checkout down, data integrity/duplicate charge, or major financial risk | Immediate incident, incident commander, page domain + platform |
| **SEV2** | Core capability failing for a substantial user segment, sustained high burn rate | Page owner, mitigate impact, post status updates |
| **SEV3** | Scoped failure with workaround and no immediate risk | Prioritized ticket, monitor |
| **SEV4** | Capacity warning, debt, trends not yet impacting SLO | Backlog/capacity planning |

Never assign severity solely from a raw metric threshold. A bug affecting 0.1% of traffic that causes **double charges** can be far more severe than 5% errors on an optional feature with no side effects. A change impacting a strategic tenant with special contractual terms may also require escalation despite a small global percentage.

### 7.1. Impact Matrix

A qualitative matrix can be used:

| Dimension | Minor | Moderate | Severe |
|---|---|---|---|
| Users | <1% secondary route | One segment/region | Core capability across a region |
| Duration | Seconds, self-recovering | Violating latency target | Violating SLA/RTO |
| Data/money | No side effects | Backlog needing reconciliation | Corrupted data, lost money, duplicate charges |
| Workaround | Automatic | Operational procedure available | No workaround |
| Recovery | Self-balancing system | Rollback required | Multi-team coordinated incident |

Thresholds must be approved by organizational policy; do not treat these examples as industry-wide standards.

## 8. Designing Multi-Window, Multi-Burn-Rate Alerts

Alerting solely on a 5-minute error rate flaps under low traffic. Alerting solely on a 1-hour window is slow to catch major outages. **Multi-window, multi-burn-rate** pairs a long window measuring budget consumption with a short window confirming the issue is still active.

For a 99.9% SLO over 30 days, illustrative thresholds:

| Tier | Long Window | Short Window | Burn Rate | Response |
|---|---|---|---:|---|
| Fast burn | 1 hour | 5 minutes | >14.4× in both | Page |
| Medium burn | 6 hours | 30 minutes | >6× in both | Page |
| Slow burn | 24 hours | 2 hours | >3× in both | Ticket/urgent review |

Fraction of budget consumed if that burn rate persists over the long window:

\[
\text{Budget fraction consumed} =
\text{burn rate} \times \frac{\text{window duration}}{\text{SLO duration}}
\]

With 30 days = 720 hours:

- 14.4× over 1 hour ≈ 2% of budget.
- 6× over 6 hours ≈ 5% of budget.
- 3× over 24 hours ≈ 10% of budget.

These are design examples; adjust for SLO, paging goals, volume, false-positive tolerance, and workflow maturity. The formulas hold when using the same good/bad-event definitions and compatible calendar/rolling windows.

### 8.1. Why "Both Windows"?

If an incident has ended, the long window's error rate may still be elevated while the short window has returned to normal; on-call should not be paged for an issue that is no longer happening. Conversely, a 10-second spike on low traffic can turn the short window red without burning substantial budget in the long window; wait for confirmation before paging, except for absolute invariants like double charges.

### 8.2. Burn Rate Does Not Replace Absolute Safeguards

Special failures warrant dedicated guardrails:

- Confirmed **duplicate charge**, even for a single transaction.
- Lost/corrupted data or cross-tenant data exposure.
- Any captured-payment order whose state cannot be traced.
- Imminently expiring certificates or credentials guaranteed to cause an outage.
- Total loss of telemetry for a Tier-1 capability.

Do not hide a rare but severe financial correctness bug behind a percentage error budget over millions of requests.

## 9. Defining Good/Bad Requests Before Writing PromQL

Suppose the Checkout API receives §POST /checkout§ requests. We can define:

- **Eligible:** valid requests passing auth/validation, representing real user traffic covered by the SLO.
- **Good:** service returns a contract-compliant outcome within 800 ms or the chosen latency target.
- **Bad:** 5xx, timeouts, failed outcomes, or responses exceeding the deadline.
- **Excluded:** health checks, synthetic probes, load-test traffic, or requests ineligible under published policy.
- **Business decline:** e.g., validly declined card; can be counted as good for reliability if answered accurately and on time.

Do not blindly treat every 4xx as good; some 4xx responses stem from faulty system auth/policy config. Nor should every 4xx count as failure; valid input rejections can be correct behavior.

### 9.1. Proposed Metrics

One instrumentation approach:

~~~text
sli_checkout_requests_total{service="checkout",outcome="good|bad",region="apac"}
sli_checkout_duration_seconds_bucket{service="checkout",le="..."}
sli_payment_outcomes_total{outcome="authorized|declined|error|unknown"}
workflow_terminal_total{workflow="checkout",outcome="completed|failed|cancelled"}
workflow_stuck_paid_active{region="apac",state="payment_pending"}
workflow_oldest_pending_seconds{workflow="checkout",state="inventory_wait"}
workflow_compensation_pending{workflow="checkout"}
observability_data_freshness_seconds{source="payment-events"}
~~~

These are illustrative names, not provided out of the box by Kubernetes/Spring Boot. Prefer **bounded-cardinality** labels such as environment, region, route template, service, outcome, and reason code. Never put §order_id§, §workflow_id§, email, tokens, user IDs, or raw URLs in metric labels due to cardinality and privacy.

## 10. PromQL for Request Reliability SLIs

Assuming §sli_checkout_requests_total§ is instrumented properly, each eligible request increments **once** under outcome §good§ or §bad§.

### 10.1. Bad Request Ratio over 5 Minutes

~~~promql
sum(rate(sli_checkout_requests_total{
  service="checkout",
  outcome="bad"
}[5m]))
/
sum(rate(sli_checkout_requests_total{
  service="checkout"
}[5m]))
~~~

The denominator can be 0 when there is no traffic, yielding NaN/no meaningful value. Do not force §0/0§ to 0% error and conclude the system is healthy; use a "no traffic" state or a separate condition.

### 10.2. Burn Rate with a 99.9% Target

~~~promql
(
  sum(rate(sli_checkout_requests_total{
    service="checkout",outcome="bad"
  }[5m]))
  /
  sum(rate(sli_checkout_requests_total{
    service="checkout"
  }[5m]))
)
/ 0.001
~~~

`0.001` is the budget fraction for a 99.9% SLO, not a universal threshold for every service. For production use, create recording rules for error ratios across 5m, 30m, 1h, 2h, 6h, and 24h windows so PromQL and alerts stay readable.

### 10.3. Fast Burn: Two-Window Condition

With hypothetical recording rules:

~~~promql
checkout:sli_bad_ratio:1h > 0.0144
and
checkout:sli_bad_ratio:5m > 0.0144
~~~

With a 99.9% target, a bad ratio of 0.0144 equals 14.4× the error budget pace. If recording rules carry region/payment_method labels, ensure both vectors align labels properly; use §on(...)§/§ignoring(...)§ where needed. Decide whether to aggregate globally or per region based on SLO and incident policy, avoiding over-aggregation that masks localized severe failures.

### 10.4. Example PrometheusRule

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-slo-alerts
spec:
  groups:
    - name: checkout-slo
      rules:
        - alert: CheckoutHighErrorBudgetBurn
          expr: |
            checkout:sli_bad_ratio:1h > 0.0144
            and
            checkout:sli_bad_ratio:5m > 0.0144
          for: 2m
          labels:
            severity: page
            service: checkout
            owner: checkout-team
          annotations:
            summary: "Checkout is burning error budget rapidly"
            description: "User-visible checkout failures exceed the 14.4x burn threshold."
            runbook_url: "https://runbooks.example.invalid/checkout-slo"
~~~

The manifest requires a compatible Prometheus Operator and existing recording rules. The URL is a placeholder. §for: 2m§ requires the condition to persist for at least two minutes; during severe outages you may lower delay, balancing against alert noise. This example omits routing, per-region labels, no-data handling, and low-traffic guards.

### 10.5. A Common Pitfall When Using §rate§

A request taking 10 seconds that has not yet finished may not increment the outcome counter until completion; during an outage where all requests hang, bad ratios measured from completed requests can **arrive late**. Supplement with timeout/cancellation events, in-flight age, queue age, or synthetic transaction SLIs. Never treat failure rates from completed responses alone as the full picture.

## 11. Experience-Based Latency Alerting Instead of CPU

Latency-based SLOs are commonly designed using **good/bad events**:

\[
\text{LatencySLI} =
\frac{\text{requests completed under threshold}}
{\text{eligible requests}}
\]

For example, 99% of eligible requests must receive an outcome within 800 ms. If the application exposes a latency histogram:

~~~promql
sum(rate(http_server_requests_seconds_bucket{
  uri="/api/checkout",le="0.8"
}[5m]))
/
sum(rate(http_server_requests_seconds_count{
  uri="/api/checkout"
}[5m]))
~~~

Metric/label syntax depends on the exporter/framework and configured histogram buckets. Only use bucket §le="0.8"§ if that exact bucket or an aligned threshold exists. If endpoints expose Prometheus/OpenTelemetry via Micrometer, verify actual metric names and route templates; never let raw URL paths create high cardinality.

### 11.1. Why Not Page Solely Because P99 Is High?

P99 is great for diagnostics, yet at low sample counts it swings wildly; one 20-second request out of 10 makes P99 look terrible. When users are genuinely impacted per the SLO, alerts based on the ratio of requests breaching the deadline plus volume are usually clearer. Use P99 on dashboards and alerts where it accurately reflects the experience contract, guarded by minimum sample/traffic thresholds.

### 11.2. When Throughput Is Low

An API with only 10 requests/hour can hit a 10% error rate from a single error, which does not necessarily indicate a widespread outage. Options include:

- A minimum eligible-events condition.
- Synthetic probes from multiple locations.
- Absolute bad-event counts and longer windows.
- State-based alerts for unfinished work.
- Dedicated alerts for high-value transactions/data integrity.
- An "unknown/no traffic" policy distinct from healthy.

Never "suppress all low-traffic alerts" if a single failure causes financial loss or breaches a critical commitment.

## 12. Alerting for Asynchronous Workflows

Event-driven systems can return 202 Accepted and do work asynchronously. Request 2xx metrics easily mislead on-call. For workflows, measure durable state:

- Distinct workflows started versus reaching terminal outcomes.
- Count of §PAID§ orders not yet §INVENTORY_RESERVED§ past deadline.
- §oldest_age§ of pending items, not just queue depth.
- Count of compensations/refunds pending past SLA.
- Whether backlog grows or drains as traffic changes.
- Event ingestion failure rates and dead-letter queues.
- Time from event emission to consumer application.
- Duration from start to terminal outcome by cohort.

### 12.1. Queue Depth Does Not Always Equal Impact

Suppose a queue holds 50,000 marketing emails, consumers process 5,000 emails/minute, delivery SLA is one hour (30-minute target), oldest age is 8 minutes, and throughput is steady. Queue depth is high, yet does not warrant a page.

Conversely, suppose a queue holds only 30 messages, yet all are §PaymentCaptured§ requiring inventory reservation within 15 seconds, and oldest age is 3 minutes: the impact is clear. Alerts should evaluate **work age, business state, deadlines, and drain capability**.

### 12.2. Track Age by State, Not Just Broker Lag

A message can be ACKed by a consumer while the workflow remains stuck because a DB transaction failed or a PSP callback never arrived. Falling §consumer_lag§ does not prove orders completed. Maintain a durable workflow projection to count §workflow_stuck_paid_active§ and §workflow_oldest_pending_seconds§; when Pods restart, gauges must reconstruct from durable storage.

### 12.3. Example Rule for Stuck Paid Orders

~~~yaml
- alert: PaidOrdersStuckAfterInventoryDeadline
  expr: workflow_stuck_paid_active{region="apac"} > 20
  for: 3m
  labels:
    severity: page
    service: checkout
    owner: order-team
  annotations:
    summary: "Paid orders are not reaching inventory outcome"
    description: "More than 20 paid orders exceed the inventory deadline."
    runbook_url: "https://runbooks.example.invalid/paid-orders"
~~~

The threshold of 20 and three minutes are illustrative. In low-volume or high-order-value systems, even one stuck order may qualify as an incident. Define whether "stuck" means non-terminal paid orders past age, workflows needing reconciliation, or cases already owned; avoid double-counting events.

### 12.4. Long-Running Workflow SLOs

Shipping can span multiple days. Do not divide orders delivered today by orders placed today and page on conversion. Use **matured cohorts** that have had sufficient observation time, or active-state metrics with deadlines. For journeys mixing second-scale user-visible latency with multi-day business completion, maintain two separate SLOs.

## 13. Alerting on Data and Financial Risk

Certain business invariants require dedicated alerts and can be critical regardless of global error ratios:

| Invariant | What to Measure | Response |
|---|---|---|
| No duplicate charge | Duplicate PSP charges for one logical payment intent | Page security/finance or Payment on-call |
| No oversell | Reservations exceeding available stock per contract | Incident, restrict writes, reconcile |
| No lost paid order | Captured payments lacking an order/recovery record | Page, reconciliation |
| Cross-tenant data isolation | Confirmed access to another tenant's data | Security incident |
| Audit log durability | Critical actions missing audit trail | Compliance/security escalation |
| Timely refunds | `RefundPending` exceeding deadline | Page/ticket per SLA and volume |
| Data freshness | Projection/ledger lag exceeding decision threshold | Alert when financial decisions are affected |

Alerts **must never automatically issue refunds or re-charge** without a safe protocol. Runbooks must verify payment intent, provider state, idempotency key, and ledger before acting; hasty actions can trigger double side effects.

## 14. Resource Alerts: When Should They Actually Wake Someone?

Resource alerts serve two roles:

1. **Supporting evidence:** CPU, memory, lock waits, and pool starvation explain an affected SLI.
2. **Predictive guardrails:** resources about to exhaust with insufficient lead time for a ticket.

### 14.1. Disk Usage

"Disk > 80%" says too little. A 1 TB drive with 200 GB free can last weeks, whereas a 10 GB drive growing 1 GB/minute will fill imminently even at 70%. Combine remaining free space with growth rate.

Example PromQL for node filesystems (filter appropriate mounts and exclude pseudo-filesystems):

~~~promql
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/app"
  }[2h],
  3600
) < 0
~~~

This query forecasts filesystem availability dropping below 0 in 1 hour based on a two-hour trend. This is a simple linear model that can be noisy under bursty workloads, changing mountpoints, or step-function disk spikes; combine with absolute free bytes and trend validation before paging.

### 14.2. Certificate and Secret Expiry

If a certificate expires within 24 hours and rotation failed, an outage is almost certain. Paging/urgent escalation is warranted even if current traffic looks fine. For early warnings (e.g., 30 days), use tickets and deadline-driven escalation. What matters is that the alert triggers specific action with enough lead time.

### 14.3. Memory and OOM

Memory at 85% is not necessarily bad if page cache or JVM heap is well-managed. Watch OOM risk, working set, GC pauses, allocation rate, limits, leak trends, and latency/errors. If repeated OOMKills are failing requests or rollouts lack capacity, page on availability/impact plus the OOM cause.

### 14.4. CPU

High CPU can mean efficient resource utilization. Observe throttling, request queue waits, latency, HPA headroom, node capacity, and errors. When CPU sits at 90% with stable throughput and SLOs, a capacity ticket may suffice; when CPU throttling pushes P99 past the SLO, it is a user-impact incident.

### 14.5. DB Connection Pools

95% pool utilization can be normal during brief bursts; when threads block waiting for connections and request latency breaches SLO, impact is clear. An overloaded shared DB can affect multiple services; group alerts by root cause while keeping impacted user journeys visible.

## 15. Dependency Outages and Common-Mode Failures

Suppose Payment Service calls a PSP. The PSP slows down/times out; Pods remain live, CPU stays low, DB looks normal, yet customers cannot check out. You need:

- Payment intent SLI: terminal outcomes on time.
- Error/timeout rates by provider and payment method.
- Circuit breaker state, retry attempts, backoff, and in-flight operations.
- Count of payment attempts with unknown outcomes.
- Availability of fallback providers/valid degradation paths.
- Impact on Order checkout success.
- Escalation to the PSP and reconciliation owners.

A shared DB outage can cause Order, Inventory, and Billing to page simultaneously; use grouping and inhibition to prevent an **alert storm**, without hiding per-capability impact visibility.

### 15.1. Do Not Restart Every Pod When a Dependency Fails

Liveness probes should not directly depend on DBs/PSPs. If a PSP fails and liveness fails, restarting all Pods merely creates cold starts, retry storms, and slower recovery. Readiness can reflect loss of a core dependency depending on design, yet applications still need timeouts, circuit breakers, and load shedding.

### 15.2. Alerts Can Derive from Multiple Signals

Examples:

- Page if checkout burn rate is fast and PSP timeouts spike.
- Still page on checkout burn rate even if PSP timeouts do not spike, since the cause may lie elsewhere.
- PSP timeouts rise yet checkout has a fallback provider and user SLIs stay healthy: ticket or warning depending on resilience headroom.
- PSP credentials expire in a few hours: urgent alert even while user SLIs are currently healthy.

Never make a user-impact alert **strictly conditional** on a single cause metric; if the cause hypothesis is wrong, the alert will miss the outage.

## 16. SLO Aggregation and Analysis Dimensions

System-wide aggregate metrics can mask outages in a region or small segment.

Example: global checkout success is 99.95%, yet the EU region is at 90% on 0.5% of traffic. The global aggregate remains nearly green while EU customers suffer severely. Design:

- Overall service/capability SLOs.
- Per-region SLOs where regions are failure domains.
- Per-payment-provider or method SLOs where operationally valuable.
- Per-tier/tenant SLOs when contracts differ and data is statistically reliable.
- Guardrails for high-value, fraud, or data-integrity risks.

Avoid creating thousands of arbitrary per-user/tenant alerts. High cardinality drives up cost, overwhelms on-call, and risks leaking sensitive data. Group by §region§, §channel§, or §payment_method_family§, and use warehouses/logs to drill down to specific IDs.

### 16.1. Traffic Mix and Simpson's Paradox

Overall conversion can drop simply because a lower-converting channel gained traffic share, even while conversion within every channel held steady. When using business outcomes for alerts, separate seasonal baselines, campaigns, payment-method distributions, and release cohorts. Design reliability SLIs to avoid confusing **business behavior shifts** with **platform unreliability**.

## 17. Low Traffic, Missing Data, and Synthetic Probes

### 17.1. Low Traffic

If a service receives only 20 requests per hour, one error yields a 5% bad ratio. Weigh failure risk and sample size. Use longer windows, synthetic checks, absolute counts, or state-based alerts for critical workflows. Never set a minimum traffic guard that silences every outage on low-volume services.

### 17.2. No Traffic Is Not No Errors

A service receiving zero requests could mean low demand, broken gateway routing, bad DNS, dead exporters, or a broken metric pipeline. Missing §http_requests_total§ series does not prove 100% availability. Combine traffic expectations, black-box probes, scraper health, and routing tests.

### 17.3. Synthetic Monitoring

An external synthetic transaction can detect broken DNS/ingress/auth/checkout even during low user traffic. Requirements:

- Dedicated test accounts/data, never generating real charges or shipments.
- Scenarios exercising critical paths, not just §GET /health§.
- Multiple locations/failure domains to avoid paging on one broken probe node.
- Quorum-based alerting or real impact correlation.
- Tracking quotas, rate limits, and sandbox dependencies.

Synthetic success does not guarantee all customer cohorts are healthy; combine with real-user metrics and durable business events.

### 17.4. Data Freshness

A stalled metrics pipeline can leave dashboards frozen on stale values. Monitor §last_successful_event_ingestion§, scrape failures, gaps, and workflow projection age. If observability goes blind on a Tier-1 capability, fire a dedicated alert and follow an alternate verification procedure.

## 18. Alert Noise: Deduplication, Grouping, Inhibition, Silence

A single outage can trigger:

- 20 alerts from individual Pod restarts.
- 5 alerts from CPU/connection pools.
- 3 alerts from timeouts in services A/B/C.
- 1 alert for checkout user impact.

If all of these page on-call simultaneously, the team wastes time separating symptoms from root causes. Structure alerts strategically.

### 18.1. Grouping

Group alerts sharing the same service, environment, region, incident class, or dependency. Send one notification listing affected capabilities and status, rather than paging per Pod instance.

### 18.2. Deduplication

While an incident continues, do not fire a fresh page on every scrape cycle. Use stable labels/fingerprints and notification policies. Changing alert labels every minute breaks deduplication; never put timestamps, order IDs, exception messages, or raw URLs in labels.

### 18.3. Inhibition

Once a reliable §RegionIngressDown§ alert is active, per-Pod §UpstreamRequestFailed§ alerts can be suppressed on paging channels while remaining visible on dashboards/incident details. Avoid overly broad inhibition rules that mask independent failures.

### 18.4. Silence / Maintenance Windows

During planned deployments, expected technical alerts can be silenced with bounded duration, owner, and scope. **Never broadly silence all business-impact alerts**: rollouts can cause real outages and must be halted. Every silence needs an expiration, reason, and audit trail.

### 18.5. Escalation and Routing

Every alert must have a service owner and backup on-call. Data/financial risks may route to Payment, Finance, or Security; capacity tickets may go to Platform. Define escalation rules when the first responder does not acknowledge, plus a fallback communication channel if the alerting system itself fails.

## 19. Designing Alert Payloads for On-Call

A notification should include:

~~~text
TITLE: Checkout fast error-budget burn – APAC
Severity: SEV2 / Page
Service: checkout
Impact: 6.2% eligible checkout attempts failed in past 10 min
Scope: APAC, mobile and web, primary payment path
Evidence: SLO 99.9%; burn rate >14.4x at 1h and 5m
Started: 02:14 UTC
Suspected context: PSP timeout increase, deploy R42 at 02:08 UTC
Dashboard: https://dashboards.example.invalid/checkout
Runbook: https://runbooks.example.invalid/checkout
Owner: checkout-oncall
First action: Confirm SLI freshness and whether R42 is a factor
Recovery: SLI burn falls, pending paid orders reconcile, backlog drains
~~~

URLs, numbers, and timestamps here are examples. Never include PII, raw tokens, order IDs, or secrets in notifications. If evidence is not yet confirmed, mark context as "suspected" rather than asserting cause.

### 19.1. Impact-Symptom Alert Titles

Names should be stable enough for grouping:

- §CheckoutHighErrorBudgetBurn§
- §PaymentsUnknownOutcomeBacklog§
- §PaidOrdersStuckBeyondDeadline§
- §InventoryReservationSLOBreach§
- §CriticalTelemetryMissing§
- §DiskWillFillBeforeResponseWindow§

Avoid names like §BadThingsHappening§ or §CPUOver80Pod-123§. The capability or impact should be obvious right from the title.

## 20. Runbooks: From Alert to Resolution Decision

A good runbook does not merely say "check logs." It provides **an inspection order, safety boundaries, and recovery criteria**.

### 20.1. Runbook Template

1. **Verify the signal:** are metrics fresh, are numerator/denominator samples sufficient, is maintenance underway?
2. **Quantify impact:** how many users/workflows/regions are affected, rising or falling, any data/money risk?
3. **Pinpoint onset:** correlate deploys, configs, flags, provider incidents, scaling, network changes.
4. **Isolate scope:** one route, one region, one provider, or all services?
5. **Inspect technical symptoms:** 5xx, timeouts, traces, queue lag, saturation, dependency health.
6. **Mitigate impact:** rollback, disable flag, failover, rate limit, or load shed per contract.
7. **Protect data:** never blindly retry payments; reconcile attempts and enforce idempotency.
8. **Monitor recovery:** SLIs stabilize, backlogs drain, terminal workflows complete, error-budget burn subsides.
9. **Update incident:** status, owner, timeline, next action, and impacted customers.
10. **Post-incident:** fix detection, docs, capacity, tests, alert noise, and root cause.

### 20.2. Different First Actions by Alert Type

| Type | First Action | Forbidden Hasty Assumption |
|---|---|---|
| Checkout burn | Check error trend, releases, PSP/DB dependencies | Low CPU means no outage |
| Paid orders stuck | Reconcile Payment/Inventory workflow states | Timeout means not charged |
| High DB lock wait | Inspect transactions/queries/slow requests | Adding API replicas will surely help |
| Queue age beyond SLA | Inspect producers/consumers/poison events | High queue depth always equals failure |
| Disk forecast | Check mount, growth, retention, safe cleanup | Randomly deleting logs or DB files |
| Certificate expiry | Verify owner, renewal path, expiry, rollout | Wait until expiration to act |
| Telemetry missing | Check collector, scrape, exporter, synthetics | No errors == healthy |

## 21. Alerting During Deployments

A new version can introduce regressions before CPU or memory shifts noticeably. Combine progressive delivery with impact SLIs:

~~~mermaid
flowchart TD
    A[Deploy canary revision] --> B[Route limited production traffic]
    B --> C[Measure user and business SLIs]
    C --> D{SLO / guardrails within bounds?}
    D -->|Yes| E[Increase canary exposure]
    E --> C
    D -->|No| F[Stop rollout]
    F --> G[Rollback / disable flag]
    G --> H[Verify SLI and workflow recovery]
~~~

A 1% traffic canary may lack enough samples to conclude within five minutes, especially on low-volume endpoints. Supplement with synthetic tests, functional assertions, or longer observation windows. Never auto-promote a rollout simply because "no alert fired" when metrics lack data.

### 21.1. Separate Deployment-Gate Alerts from Paging Alerts

A signal may justify **pausing a canary** without paging the whole company. For example, a 2% error spike in a 1% traffic cohort warrants fast automated rollback even while the global alert stays below paging thresholds. Tune separate thresholds for distinct decisions rather than forcing one alert to do everything.

### 21.2. Alert Context Needs Versions

Attach app version, config revision, feature-flag revision, region, and deployment generation to release events and dashboards. Avoid stuffing dynamic fields into every time-series label if it explodes cardinality; use annotations or incident context instead. When symptoms start after a release, treat that as a hypothesis, not proof of cause without verification.

## 22. Alerting for Dependencies and Shared Platforms

When a shared DB or gateway fails, dozens of services can be affected. Good paging requires:

- A clear root-level alert for the dependency.
- Impact SLIs for affected capabilities remain visible, not erased.
- Proper routing to both platform owners and domain owners.
- Grouping by failure domain: region/cluster/provider.
- Inhibition suppressing only duplicates, not hiding independent incidents.
- An incident view summarizing timeline and blast radius.

For example, a DB outage breaks checkout and inventory. Platform fixes the DB; Order/Payment handles stalled workflows, reconciles states, and surfaces outcomes to users. One incident commander coordinates instead of three teams paging independently without alignment.

## 23. Alert Timing: Delays, §for§, and Hysteresis

Short-term metrics can oscillate around thresholds, causing flapping. Techniques include:

- **§for§ duration:** condition must persist before firing.
- **Multi-window conditions:** both long and short windows exceed threshold.
- **Hysteresis:** distinct enter and exit thresholds if supported by alerting logic.
- **Min samples:** avoid 100% error ratios from a single unimportant request.
- **Grouping/dedup:** curb repeated notifications.
- **Seasonal baselines:** apply to throughput/conversion when traffic calendars vary.
- **Deadlines:** workflow state age exceeding true SLAs.

Never add arbitrary delays that make alerts arrive too late. If a certificate expires in 10 minutes or a double charge occurred, immediate urgent handling may be right. Balance detection delay against false positives based on impact.

### 23.1. Observability Latency

Detection time depends on:

\[
T_{\text{detect}} =
T_{\text{event}} + T_{\text{ingest}} + T_{\text{evaluate}} + T_{\text{for}} + T_{\text{notify}}
\]

Components may overlap depending on the pipeline; this is a mental model, not necessarily an exact sum. If events land in a warehouse after 15 minutes, you cannot expect 30-second real-time alerts from warehouse reports alone. Instrument operational SLIs on the fast path and use durable reconciliation/reporting for business correctness.

## 24. Cost and Reliability of the Alerting System

The alerting system itself needs operational SLOs:

- Is the Prometheus/metrics pipeline scraping all targets?
- Is Alertmanager delivering notifications?
- Are escalations reaching on-call responders?
- If the metrics pipeline fails, is there an independent black-box/synthetic monitor?
- Can alert floods hit notification rate limits?
- Are runbook URLs reachable during an internal network outage?
- Is there a fallback channel if the paging provider fails?

During a major outage, internal monitoring sharing the same cluster/DB can go down with the primary system. Depending on criticality, maintain external synthetic checks and independent notification paths.

### 24.1. Alert Fatigue Is a Real Risk

If on-call receives 80 pages a week and 70 require no action, the probability of missing a critical incident rises. Track and improve:

- Pages per shift.
- Actionable page rate.
- Repeated/flapping rate.
- Time-to-acknowledge and time-to-mitigate.
- User-impact incidents missed by early alerts.
- Alerts manually silenced.
- Ratio of monitoring/noise incidents versus real user-impact incidents.
- Stale or ownerless runbooks.

Reducing alert noise does not mean disabling alerts; the goal is **ensuring on-call trusts important signals**.

## 25. Designing Dashboards to Support Impact-Based Alerts

An effective dashboard has three layers:

### 25.1. User Experience and SLO Layer

- Eligible requests/workflows and bad-event ratio.
- Remaining error budget and burn rate.
- Latency/availability SLIs by key region/route.
- Business completions, stuck paid orders, pending refunds.
- Synthetic transaction success and data freshness.

### 25.2. Service / Workflow Layer

- Request/error rates, P95/P99.
- Oldest queue age, backlog, and terminal throughput.
- Retries/circuit breakers, failure reasons.
- Dependency latency/errors.
- Active workflow states and compensations.

### 25.3. Infrastructure Layer

- CPU, throttling, memory, OOM, GC.
- DB connections, lock waits, disk and IOPS.
- Broker lag/partition skew, DLQ.
- Pod/node status, autoscaling, restarts.
- Network and gateway health.

**Place impact at the top, causes below.** When opening from an alert, on-call should immediately see user impact and a short drill-down path to technical evidence.

## 26. Case Study: Checkout Outage While CPU Is Normal

### 26.1. Scenario

At 10:00, the PSP suffers connectivity failures. Payment Service times out calling authorize; API Gateway CPU stays at 25%; Order Pods remain Ready. Gateway may return §202§ for many requests, yet orders never reach terminal outcomes.

**Bad resource alert:** no page because CPU/memory stay below thresholds.

**Good impact alert:** within 5 minutes, payment intents missing outcomes past deadline spike, checkout bad ratio breaches fast burn, and stuck paid orders climb.

### 26.2. Actions

1. Verify metric freshness and traffic/eligible denominators.
2. Slice by payment method/region/provider.
3. Inspect PSP timeouts, circuit breakers, retry attempts, and error-budget burn.
4. Halt unbounded retries, apply budgets/backoff and failover if contract permits.
5. Never create new charges for payment attempts with unknown outcomes.
6. Engage PSP/reconciliation while communicating accurate pending status to users.
7. Track terminal outcomes and paid-order backlogs once the PSP recovers.
8. Verify completion, not merely HTTP 200 or CPU.

### 26.3. Lesson

Resource metrics cannot infer user impact when bottlenecks sit outside the app or inside async workflows. SLO-based paging and business-state metrics must be designed up front.

## 27. Case Study: 95% CPU Without Paging

### 27.1. Scenario

A recommendation service runs batch preprocessing at 2:00 AM. CPU hits 95%, memory is steady, no OOMs, online request latency and errors stay inside SLO, and the batch finishes in 20 minutes.

**CPU > 80% page alert:** creates a false positive, disrupts on-call sleep, and yields no useful action.

### 27.2. Better Design

- Keep resource metrics on dashboards and set capacity warnings by headroom.
- Page only if online recommendation latency/errors breach SLO, or the batch risks missing a critical deadline.
- If high CPU persists alongside memory pressure or bad forecasts, create a ticket or appropriate escalation.
- Separate batch and online workloads via quotas/bulkheads/scheduling if contention causes impact.
- Once the batch finishes, verify KPIs and resource trends.

**High CPU is a potential cause, not automatically an incident.**

## 28. Case Study: High Queue Depth While Customers Are Fine

### 28.1. Scenario

Notification Service has 100,000 marketing emails queued, yet throughput is 10,000/minute, oldest age is seven minutes, and delivery SLA is one hour. No OTP or transactional notifications are delayed.

A §queue_depth > 50_000§ alert would page unnecessarily. Alerts should evaluate §oldest_age§, per-message-class SLAs, drain rates, failure rates, and separate queues by criticality.

### 28.2. Dangerous Variant

If the same queue carries OTPs with a 30-second deadline and oldest age hits 90 seconds, users cannot log in. Isolate queues/workers or prioritize properly; alert on the OTP completion SLI, not aggregate queue depth.

## 29. Case Study: Few Errors Yet Major Financial Risk

A payment intent is captured twice due to client retries after a timeout. Even though the system handles one million requests/day and the bug is a single case, it is an **invariant violation** requiring escalation.

Design:

- Durable metrics/events for confirmed duplicate side effects.
- Cross-reconciliation of PSP, payment attempts, and ledger.
- Immediate alerts to Payment + Finance/Incident per policy.
- Runbooks locking down duplicate paths, avoiding blind refunds of both charges without checking state.
- Post-incident additions of idempotency tests, unique constraints, and replay checks.
- Never cite "error rate < 0.1%" to dismiss a data-integrity incident.

## 30. Governing Metric Definitions

An SLI used for paging must have an owner and documentation:

| Field | Content |
|---|---|
| Metric name | §checkout_request_reliability§ |
| Definition | Eligible attempts receiving technical outcome on time |
| Numerator | Good attempts |
| Denominator | All eligible attempts |
| Window | Rolling 30 days for SLO; 5m/1h/6h for alerts |
| Target | 99.9% illustrative |
| Exclusions | Health probes, internal synthetic traffic per policy |
| Low traffic behavior | Synthetics + minimum count + severity rules |
| Data source | Reconciled gateway/app metrics |
| Owner | Checkout team |
| Routing | Checkout on-call, backup platform |
| Runbook | URL and revision date |
| Change governance | Review whenever numerator/denominator or instrumentation changes |

Changing the definition of eligible requests can make metrics look better or worse without the system changing. Metric definitions therefore need versioning and dashboard annotations alongside schema/contract change timestamps.

### 30.1. Do Not Game Metrics to "Pass Alerts"

Common counterproductive practices:

- Dropping slow requests from the denominator.
- Turning 5xx into 200 with an error body and counting it as success.
- Pushing all requests into an async queue to return 202 fast without measuring completion.
- Increasing timeouts indefinitely to cut 5xx while making users wait longer.
- Muting alerts instead of fixing root causes.
- Mixing test traffic into the numerator to inflate ratios.
- Leaving cancelled/unknown outcomes unaccounted for.

SLOs must measure what users need, not a protocol trick that is easy to game.

## 31. Alert Design and Acceptance Checklist

### Before Creating a Rule

- [ ] Clear user journey or business capability identified.
- [ ] Real impact, risk level, and owner defined.
- [ ] SLI has numerator/denominator, unit, and window.
- [ ] SLO/Error budget approved with a baseline.
- [ ] Rules separating business declines from technical errors.
- [ ] State-based guardrails for data integrity/payments if needed.
- [ ] Page/ticket/dashboard matched to urgency and actionability.

### During Implementation

- [ ] PromQL/metric names grounded in real data; no-data handled.
- [ ] Low traffic and minimum samples do not hide critical incidents.
- [ ] Fast/medium/slow burn or mechanism suited to SLI type.
- [ ] Alert labels stable, free of PII or dynamic IDs.
- [ ] Grouping, dedup, inhibition, and silences have clear scopes.
- [ ] Severity, owner, dashboard, runbook, and escalation present.
- [ ] Synthetics/telemetry freshness covered if primary SLI can go blind.
- [ ] Drill-down from business impact to dependency/resource causes.
- [ ] Cardinality and telemetry costs bounded.
- [ ] Alert rules tested against simulated incidents and historical data.

### In Live Operation

- [ ] Measure actionable page rate, false positives/negatives, and alert fatigue.
- [ ] Periodically review thresholds, SLOs, and business impact.
- [ ] Missed incidents converted into test cases.
- [ ] Runbooks updated post-incident with assigned owners.
- [ ] Recovery verifies user outcomes and backlogs, not just green health.
- [ ] Release/config/feature-flag changes linked to timelines.
- [ ] No repeat alert storms when shared dependencies fail.
- [ ] Predictive capacity triggers routed to tickets before active impact.
- [ ] Data-integrity guardrails remain active even when aggregate error ratios stay low.

## 32. Practice Exercises

### Exercise A — Classifying 10 Alerts

Given signals: 95% CPU for 10 minutes; disk full in 30 minutes per forecast; 3% checkout bad ratio; search P99 elevated at very low volume; paid orders exceeding SLA; 200,000 marketing emails queued; OTP queue age 90 seconds; single Pod restart post-deploy; confirmed duplicate charge; missing metrics pipeline data for Payment.

Classify each into Page/Ticket/Dashboard, identifying impact, first action, and rationale. Pay special attention to "high CPU with healthy SLIs" and "single financial incident despite tiny ratio."

### Exercise B — Error Budget Calculation

Checkout SLO is 99.9% over 30 days. A 1-hour interval has 100,000 eligible requests with 1,500 bad requests. Calculate bad-event ratio and burn rate. If sustained for one hour, roughly what percentage of the 30-day budget is consumed under a constant-rate model?

**Hint:** bad ratio = 1,500/100,000 = 1.5%; burn = 0.015 / 0.001 = 15×; budget fraction ≈ 15/720 ≈ 2.08%.

### Exercise C — Writing PromQL

Using §sli_checkout_requests_total{outcome="good|bad",region="..."}§, write recording rules for 5m and 1h; alert when burn rate exceeds 14.4× across both. Explain how to avoid label mismatches between vectors and handle zero denominators.

### Exercise D — Designing Async Workflow Alerts

Order API returns 202 in 100 ms, yet 40 captured-payment orders still lack an Inventory outcome after 15 minutes. Design a workflow state projection and alert using §workflow_id§ in the data store without placing it in metric labels. Determine severity, owner, and recovery criteria.

### Exercise E — Reducing Post-Outage Noise

A shared DB fails, firing 150 alerts across Pods, pools, service errors, and queues. Propose grouping, inhibition, and an incident dashboard so on-call receives a handful of meaningful notifications while preserving visibility into Checkout/Inventory/Payments impact.

### Exercise F — Measuring Alert Quality

One month sees 80 pages, 12 of which are actionable. Three major user-impact incidents occurred, two discovered first by users. Calculate actionable page rate and discuss precision/recall, detection latency, and improvement targets.

**Hint:** 12/80 = 15% actionable. Do not simply delete alerts; investigate why the two major incidents were missed and add SLIs/synthetic checks.

### Exercise G — Writing a Runbook

Write a one-page runbook for §CheckoutHighErrorBudgetBurn§: impact, dashboard, sample count, traffic/freshness, dependencies to check, deployment correlation, safe rollback, payment idempotency, backlog verification, and incident communications.

## 33. Common Alert Design Mistakes

1. **Paging on absolute CPU/RAM:** fails to show whether users are impacted.
2. **Using only a short window:** prone to flapping on low traffic.
3. **Using only a long window:** slow to detect major outages.
4. **Missing denominators:** "100 errors" means nothing without traffic context.
5. **Ignoring no traffic/no data:** observability blindness mistaken for health.
6. **Mixing business 4xx and infra 5xx:** reliability SLI fails to reflect contract.
7. **Measuring only API 202s:** misses stalled async workflows.
8. **Not measuring data/money:** rare high-risk errors go unpaged.
9. **Giving every alert the same severity:** on-call cannot distinguish urgency.
10. **Missing runbooks/owners:** pages lead nowhere.
11. **No dedup/grouping:** one root cause spawns hundreds of notifications.
12. **Overly broad inhibition:** one outage masks independent incidents.
13. **Silences without expiry:** real failures stay muted for days.
14. **Metric labels with order/user IDs:** cardinality and privacy risk.
15. **Alerting only on global aggregate SLOs:** localized regional outages get hidden.
16. **Not checking data freshness:** dashboards mislead after pipeline outages.
17. **Looking at P99 without sample guards:** noisy at low traffic.
18. **Paging when no action is possible:** causes alert fatigue.
19. **Measuring recovery by Pod Ready:** ignores pending workflows and compensation.
20. **Not reviewing alerts post-incident:** repeatedly suffering the same false positives and missed incidents.

## 34. Core Takeaways

A good alerting system **wakes the right person when a critical capability is failing or about to fail its commitment and requires immediate action**. To achieve that, design in order:

1. **User journeys and business invariants:** what must work accurately?
2. **SLIs and SLOs:** which measurements show fulfillment?
3. **Error budgets/burn rates:** how fast is reliability eroding?
4. **Impact/severity/urgency:** who is affected, and is money or data at risk?
5. **Actionable routing and runbooks:** who acts and how is recovery verified?
6. **Technical signals:** CPU, RAM, DB pools, queue lag, and traces used for diagnosis, forecasting, and prevention.
7. **Continuous review:** catch missed incidents and cut alert fatigue.

Never ask "is CPU high?" before asking **"are users impacted, which outcomes are lost, and how long until commitments break?"**. Impact-based alerting does not ignore resources; it places resources in their proper role within operational decision-making.

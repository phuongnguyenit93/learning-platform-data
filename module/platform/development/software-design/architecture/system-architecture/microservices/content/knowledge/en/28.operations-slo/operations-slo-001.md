# SLI, SLO, and Their Relationship to User Experience

A microservices system can report every pod as Running, average CPU at only 30%, and the database with no connection errors, yet buyers still cannot place orders. An API returns HTTP 200 in 200 ms, but the response contains the wrong order status; a product page renders, but does not allow adding items to the cart; or a payment request succeeds in the backend, but the user sees an infinite loading spinner. Those phenomena show that **infrastructure health is not identical to user experience quality**.

A **Service Level Indicator (SLI)** is a measurement of service quality, a **Service Level Objective (SLO)** is a target placed on that measurement over a time period, and a **Service Level Agreement (SLA)** is an agreement on service level and the consequences when it is not met (usually contractual). When well designed, SLIs/SLOs turn the vague question "is the system okay?" into testable questions: *How many people can perform the action they need? Within an acceptable time? Is the data they receive accurate and fresh enough?*

This lesson uses an example e-commerce system with Catalog, Cart, Checkout, Order, Payment, and Inventory microservices. The SLO numbers, latency thresholds, and observation windows are only examples for learning how to think; they are not default targets to apply to every system.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish **SLI, SLO, SLA**, and error budget; avoid confusing infrastructure metrics with user-facing metrics.
- Select critical user journeys and translate them into measurable good/bad event definitions.
- Design SLIs for availability, latency, correctness, freshness, and durability depending on context.
- Define the **denominator**, **numerator**, eligible traffic, exclusions, and measurement window to avoid false conclusions.
- Explain why percentiles, request success ratio, time-based availability, and synthetic tests describe different perspectives.
- Calculate error budgets in the right units and use burn rate to prioritize incident response without equating minor issues with severe outages.
- Decompose end-to-end SLOs down to microservices without creating a forest of meaningless internal targets.
- Design instrumentation, dashboards, alerts, and SLO review processes tied to product changes and actual reliability.

## 2. SLI, SLO, SLA, and Error Budget

| Concept | Question Answered | Illustrative Example |
|---|---|---|
| SLI | What metric do we use to measure quality? | Ratio of valid checkout attempts completed |
| SLO | Over what time period must the measurement reach what level? | At least 99.9% of valid checkout attempts succeed over a rolling 30-day window |
| SLA | What have we committed to customers, and what are the consequences of missing it? | Contractual terms on service levels and remediation/credit mechanisms |
| Error budget | How much failure to meet the objective is allowed in an SLO window? | With a 99.9% target, at most 0.1% of eligible events fail |
| SLI specification | Detailed definition of calculation and data sources | Conditions for attempts, success, timeouts, bots, and measurement system |
| Monitoring/alert policy | When do we need to notify and take action? | High burn rate across short and long windows |

An SLO should be expressed as a complete statement:

> Over a **rolling 30-day window**, at least **99.9%** of customers' **valid checkout initiations** **complete with a valid confirmed order**, excluding intentional cancellations by the user.

This statement is better than "Checkout has 99.9% uptime" because it specifies the user, action, success criteria, window, and exclusion scope.

**Distinguishing SLO and SLA:** an engineering team may set internal SLOs that are tighter or different from commercial SLAs. Do not assume every SLO creates a legal obligation; nor should you use a single broad SLA figure as the sole metric for managing day-to-day operations.

## 3. Start from the User Journey, Not from the CPU Dashboard

To connect reliability to user experience, first identify the **value-creating journeys**:

~~~text
User:
  Search products -> View details -> Add to cart
       -> Checkout -> Pay -> View order status

Services that may participate:
  Search/Catalog -> Cart -> Checkout/Order
                         -> Inventory/Payment
                         -> Notification/Tracking
~~~

Not all journeys carry the same importance:

- **View product:** sensitive to latency, ability to find information, and price/inventory freshness.
- **Add to cart:** needs to record the right selection and give clear feedback.
- **Checkout:** critical for completion rate, idempotency, avoiding duplicate orders, and avoiding overselling inventory.
- **Payment:** needs accurate outcome confirmation; an unknown state can cause major harm even when the endpoint responds quickly.
- **View order status:** needs bounded eventual consistency, and status must not regress.
- **Notification:** needs to deliver the right content within an appropriate time, and may be less critical than the synchronous payment flow.

**Lesson:** do not copy a 99.9% / 300 ms SLO onto every endpoint. Select a small number of critical journeys, describe user expectations, and then design the measurements.

### From Complaints to Metrics

| User Feedback | Potentially Useful SLI | What the Measurement Must Cover |
|---|---|---|
| "I clicked pay and don't know if I was charged" | Checkout completion/correctness | Final outcome is displayed, no duplicate charge |
| "The search page keeps loading forever" | Search latency and success | From user interaction to useful results |
| "The price just changed, but the page still shows the old one" | Catalog freshness | Lag from source-of-truth update to visible data |
| "The order was created, but still doesn't show up after several minutes" | Order visibility freshness | Time from commit until the UI can query it |
| "One large customer slows everyone down" | Segmented latency/SLO | Slice by tenant/tier so impact is not masked |
| "Payments occasionally get charged twice" | Correctness invariant | Count actual charges per payment attempt |

Internal SLIs such as CPU, memory, queue length, thread count, and DB lock wait are still useful for **root-cause diagnosis**, but are rarely a complete description of what customers experience.

## 4. Experience Quality Has Multiple Dimensions

A request returning 200 does not necessarily mean a "good user event." Depending on the product, users care about different dimensions.

| Dimension | Example SLI | What to Avoid |
|---|---|---|
| Availability/success | Ratio of eligible operations that succeed | Only counting pods Up |
| Latency | Ratio of operations completing below an acceptable threshold | Looking only at mean latency |
| Correctness | Ratio of results that conform to the contract | Treating every HTTP 2xx as correct |
| Freshness | Ratio of data fresher than an acceptable threshold | Cache returning stale data with 200 |
| Durability | Ratio of confirmed data still intact after failures | Only checking ACK without checking persistence |
| Coverage/partial experience | Ratio of journeys completing with sufficient key functionality | Counting an empty rendered page as success |
| Consistency | Ratio of reads returning valid state per rules | Regressing writes or displaying contradictions |
| Time to recover | Time for functionality to recover after a failure | Looking only at pod restart time |

You do not necessarily need a separate SLO for every dimension. If a product has specific characteristics—for example, an analytics system where 5-minute data lag is acceptable—freshness may matter more than a 20 ms query API latency.

## 5. Defining "Good Event" and "Eligible Event"

For request/event-based SLIs, the conceptual formula is:

~~~text
SLI = number of good events / number of eligible events
~~~

Here, an **eligible event** is an event within the service quality scope defined by the team. A **good event** is an eligible event that meets the quality criteria. Classification rules must be written before calculating.

Example Checkout SLI:

| Scenario | Included in Denominator? | Counted as Good? | Explanation |
|---|---|---|---|
| Customer starts valid checkout, receives confirmed order | Yes | Yes | Journey completed |
| Customer does valid checkout, Payment times out and no result is shown | Yes | No | Experience failed |
| Payment charged, but UI returns error and customer sees no order | Yes | No | Displayed outcome failed; correctness check needed |
| Customer intentionally cancels before confirmation | By definition, usually excluded from forced completion | Not applicable | Voluntary choice should not be counted as a system error |
| Invalid payload from bot/abuse blocked by policy | Can be excluded if rules are clear and auditable | Not applicable | Do not use arbitrary exclusions to make SLIs look prettier |
| Customer performs valid action, but backend returns 4xx due to mapping bug | Yes | No | Cannot treat every 4xx as a "client error" |
| Customer retries with same idempotency key after lost response | Per logical attempt rule | Depends on final outcome | Do not count one user action as multiple independent requests |
| System returns 200 response, but records wrong amount | Yes | No | Correctness must outweigh status code |

**The denominator defines the meaning of the SLI.** If you only count requests reaching the HTTP handler and omit traffic rejected by the gateway, DNS failures, or clients unable to connect, you measure service-side success rather than end-to-end experience. If you only count completed orders and drop failed attempts, the SLI will always look artificially good.

### Logical Operation SLI vs. Transport Attempt SLI

A user clicks "Pay" once, but the client and gateway retry into three HTTP requests. An HTTP-request SLI has 3 events; a logical-checkout SLI has 1 attempt. Both can be useful, but they reflect two different meanings:

- **Transport request SLI:** good for HTTP service control and capacity planning.
- **User action/transaction SLI:** closer to the user; requires correlation/idempotency keys and final state.
- **Dependency attempt SLI:** measures the quality of an upstream/downstream dependency per call; helps pinpoint causes.

Name and document them clearly so different measurement types are not mistakenly compared.

## 6. Availability SLI: Getting the Job Done or Just Returning HTTP?

A simple SLI:

~~~text
Checkout success ratio =
  number of valid successful checkout attempts
  --------------------------------------------
  total number of eligible checkout attempts
~~~

Suppose over 30 days there are 1,000,000 valid checkout attempts and 998,800 successful attempts:

~~~text
SLI = 998,800 / 1,000,000 = 99.88%
~~~

If the SLO is 99.9%, the actual level **misses the target**. 99.88% may sound very high, but 1,200 failed checkouts can directly impact revenue and customer trust.

Conversely, a technical `/health` endpoint returning 100% success does not prove checkout succeeds; health checks may skip the database or third-party payment provider. An end-to-end SLI must choose a measurement point aligned with the journey.

### Choosing the Accurate Outcome

An API can return:

- 2xx when the order is confirmed.
- 202 Accepted when work is queued and the outcome is not yet known.
- 4xx when the user submits invalid input per the contract.
- 5xx when the system errors.
- Client timeout even if the server already committed.

Success definitions must follow the product contract. For example, 202 should only be counted as success for a **request-acceptance SLI** if the contract is queueing; it is not sufficient to count as success for a **checkout-completion SLI**, which requires a confirmed final outcome within an appropriate window.

## 7. Latency SLI: How Long Does the User Wait?

Latency can be measured from multiple locations:

~~~text
User click
  |-- Browser processing/network
  |-- CDN/API Gateway
  |-- Checkout API
  |-- Inventory + Payment + DB
  |-- Response propagation back
  |-- UI render/confirmation
User sees final state
~~~

**Server-side latency** measures what the application sees. **Client-side latency** or Real User Monitoring (RUM) can additionally include network and UI processing. The two measurements do not replace each other.

A threshold-based latency SLI:

~~~text
Checkout latency SLI =
  number of eligible checkout attempts succeeding within <= 1,500 ms
  ------------------------------------------------------------------
  total number of eligible checkout attempts
~~~

If you only measure latency on successful requests and drop timed-out requests from the denominator, the dashboard can show "99% of successful requests are fast" even while failed requests surge. You can separate the availability SLI and latency-on-success SLI, but you must clearly show their relationship, or use a combined **good event** that is both successful and fast enough to avoid misunderstanding.

### Percentiles vs. Threshold-Ratio

| Metric | Question Answered |
|---|---|
| p50 latency | Half of requests have latency no greater than what value? |
| p95 latency | 95% of requests have latency no greater than what value? |
| p99 latency | 99% of requests have latency no greater than what value? |
| Ratio of requests under 800 ms | What percentage of operations meet the 800 ms threshold? |

For example, a target of "99% of good requests under 800 ms" maps easily to an error budget because every eligible event is classified good/bad. A target of "p99 <= 800 ms" can express a similar idea over a time window, but percentile aggregation, traffic coverage, and error handling can differ. Do not average per-pod p99 values to infer system-wide p99.

### Timeouts and Incomplete Responses

If a browser waits 30 seconds and gives up while the server processes the request in 100 ms after receiving it, server-side histograms may miss queueing or delays before the server. Track gateway/client timeouts and actual user experience.

In particular, a fast response with a wrong result (e.g., marking a payment failed even though it was charged) is a correctness issue and must not be masked by a good latency SLI.

## 8. Correctness SLIs and Business Invariants

In e-commerce, correctness can be more important than response time for certain operations:

- Do not charge twice for the same payment attempt.
- Do not oversell beyond valid available inventory.
- Confirmed orders must not disappear or regress in state.
- Totals, taxes, and fees must match the contract.
- A `PaymentCompleted` event must not be processed twice to produce duplicate side effects.

An illustrative correctness SLI:

~~~text
Payment correctness ratio =
  number of payment attempts with accurately reconciled outcomes
  -------------------------------------------------------------
  number of eligible payment attempts settled/reconciled
~~~

Specify the **reconciliation outcome lag**: if confirming correctness takes hours, the correctness SLI may be a delayed measurement. Combine fast checks (idempotency, transactions, invariants) with periodic reconciliation.

An SLI like "0 duplicate charges" can fit better as an **invariant or zero-tolerance risk threshold**, rather than mechanically folding it into a 99.9% availability SLO. Do not turn "0.1% error allowance" into a license to accept duplicate charges or lost money.

### Correctness Measurement Sources

- Provider and internal ledgers/records reconciled against each other.
- Order and payment attempt tables with unique business keys.
- Event audit/outbox/inbox records and committed data.
- An independent reconciliation system.
- Business-outcome verification samples with a reliable oracle.

**Measurement sources must be sufficiently independent and trustworthy.** If the same buggy code logs a "success" metric before the database commits, the metric may report success for a transaction that is not actually durable.

## 9. Freshness SLI: Is the Data Fresh Enough?

A service can return 200 very quickly from a cache while the data is 20 minutes stale. If users need to see their order status within 10 seconds after payment, a fast but stale response is still a poor experience.

Example:

~~~text
Order visibility freshness SLI =
  number of order updates visible to users within <= 10 seconds
  --------------------------------------------------------------
  total number of eligible order updates
~~~

Relevant timestamps:

- `committedAt`: when the business update is committed at the authoritative source.
- `publishedAt`: when the event is emitted to the broker.
- `consumedAt`: when the consumer receives the event.
- `visibleAt`: when the data can be read by the user-facing surface.

Account for clocks, clock skew across services, and how durable data is tracked. In some systems, sequences/offsets or timestamps issued by a single trusted source can be used to avoid errors from clock skew.

### Ways to Measure Freshness

- End-to-end synthetic write followed by querying the read model until the update appears.
- Metrics on consumer lag + processing time and materialized view lag.
- Sampling updated entities and comparing source version against read-model version.
- Auditing update progress across hops via correlation.

Do not equate Kafka consumer lag in records with experience lag in seconds: 1,000 records of lag on a partition may represent a few seconds or many minutes depending on throughput and load.

## 10. Durability and Data-Loss SLIs

For confirmed orders or financial transactions, users expect data to survive restarts, failovers, and infrastructure failures.

An illustrative measurement:

~~~text
Order durability SLI =
  number of confirmed orders with readable/reconcilable records
  -------------------------------------------------------------
  number of confirmed orders in the evaluation period
~~~

Clarify the check timing, read location, and consistency conditions. An order created and acknowledged before durable commit can produce an artificially high success SLI and low durability.

Supporting tests:

1. Commit to DB then restart the service; verify data remains intact.
2. Crash after commit but before broker ACK; replay must not create duplicate orders.
3. Failover primary/replica; verify committed RPO.
4. Restore backup into an isolated environment; verify data integrity and recovery time.
5. Compare confirmed order counts against ledger and event logs.

Data durability typically requires dedicated assurance and testing processes; it cannot be inferred from uptime alone.

## 11. Choose SLO Targets Starting from Product Expectations

Do not pick 99.999% just because another team has that target. High SLOs bring cost, complexity, and constraints on release velocity; SLOs that are too low can expose users to unacceptable harm.

A target-selection process:

1. **Identify journeys:** what do users do, and what is the impact of failure?
2. **Collect baseline:** actual SLIs over representative windows, including peak hours.
3. **Consult expectations:** user research, support tickets, cart abandonment, conversion rates, and product terms.
4. **Classify harm:** minor annoyance, revenue loss, data violation, safety or legal risk.
5. **Select threshold:** the boundary beyond which users or business constraints are noticeably impacted.
6. **Select time window:** reflects usage cycles and is operationally actionable.
7. **Check feasibility:** is the SLI measurement reliable, is there an owner, a playbook, and a remediation path when violated?
8. **Publish and review:** targets can be adjusted via data and deliberate product decisions.

### Example SLO Catalog

| User Journey | Illustrative SLI | Hypothetical SLO |
|---|---|---|
| View product | Ratio of valid product views succeeding in <= 800 ms | >= 99.0% over 28 days |
| Add to cart | Ratio of cart write operations succeeding with accurate data | >= 99.9% over 30 days |
| Checkout | Ratio of eligible attempts completing with a valid order | >= 99.9% over 30 days |
| View order status | Ratio of updates visible within <= 10 seconds | >= 99.5% over 30 days |
| Payment | No duplicate charges, consistent reconciliation results | Strict invariant + dedicated monitoring |

These numbers are examples illustrating how to design multi-dimensional SLOs. **Do not turn them into universal standards** without measured data and product decisions.

## 12. Request-Based SLO vs. Time-Based SLO

Two types of SLOs are frequently confused:

**Request-based SLO:** evaluates the ratio of eligible user events.

~~~text
good requests / eligible requests
~~~

**Time-based SLO:** evaluates the ratio of time intervals during which the service meets conditions, e.g., good minutes / total minutes in 30 days.

~~~text
good minutes / total minutes
~~~

The two types produce different results when traffic varies over time.

Example: a 5-minute outage at 3:00 AM with 10 requests; a 5-minute outage during a flash sale with 100,000 requests. A time-based SLO may treat both outages as equal in failed minutes, whereas a request-based SLO reflects the vastly different number of impacted operations.

Neither type is right in all situations. Choose based on harm to users, traffic volume, continuity of the capability, and measurability. For low-traffic services, request-based SLIs may fluctuate heavily or lack sufficient samples; they can be supplemented with synthetic checks or a time-based measure.

### Common Pitfalls of "99.9% Uptime"

If you rely on pinging an endpoint once per minute, a brief failure between two pings can be missed. If you only measure pod readiness, users may still be unable to check out. If you probe from a single geographic region, results may not represent all user regions. Document the observation source and measurement coverage.

## 13. Measurement Windows: Rolling 30 Days vs. Calendar Month

An SLO requires a clear time window:

- **Rolling 30 days:** at any point in time, looks back over the most recent 30 days; convenient for continuous evaluation.
- **Calendar month:** from start to end of a month; easy to tie to monthly reporting, though day counts vary.
- **28-day rolling:** fixed four-week period, sometimes convenient for operational cadences.
- **Weekly/seasonal:** may suit certain workloads, but can fluctuate due to smaller sample sizes.

Do not state "99.9% per month" and then calculate with a 28-day month, take a 30-day error budget, and alert on a 31-day basis without normalization.

### Varying Request Volume

A request-based error budget also changes as traffic changes. A system with 1 million eligible requests in a window and a 99.9% SLO allows at most 1,000 bad events by percentage; if it has 10 million eligible requests, the budget in request count is 10,000. That does not mean 10,000 failures are equally harmless; consider impact severity, affected user groups, and invariants that must never be violated.

## 14. Error Budget: "The Cost of Allowable Failure"

For a request-based availability SLO:

~~~text
SLO target = 99.9%
Allowed bad ratio = 1 - 0.999 = 0.001 = 0.1%

Error budget (events) = total eligible events × 0.001
Budget consumed ratio = bad events / error budget
~~~

Example with 2,000,000 eligible checkout attempts over 30 days:

~~~text
Allowed bad events = 2,000,000 × 0.001 = 2,000
Actual bad events  = 1,200
Budget consumed    = 1,200 / 2,000 = 60%
Budget remaining   = 800 events, equivalent to 40% of budget
Current SLI        = 99.94%
~~~

Here, the 99.94% SLI meets the 99.9% objective. However, if a subsequent outage causes another 1,500 bad attempts before the rolling window shifts significantly, the team can exceed the budget.

### Time-Based Error Budget

If a capability is measured by **time-based availability** over exactly 30 days (30 × 24 × 60 = 43,200 minutes), a 99.9% SLO corresponds to at most:

~~~text
30 days × 24 hours × 60 minutes × 0.001
= 43.2 minutes
= 43 minutes 12 seconds
~~~

This is a **time-based conversion**, not an entitlement to "be down for 43 minutes" under a request-based SLO. When an SLO is defined by request ratio, you cannot convert it directly into outage minutes when traffic varies.

### Budget Policy for Decision-Making

An error budget is not a license to intentionally cause outages. It helps teams balance **reliability** with **rate of change**:

- Healthy remaining budget and stable SLI: rollouts can continue according to assessed risk.
- Fast budget burn: tighten rollout controls, address failure causes, and focus on reducing bad events.
- Exhausted budget: consider pausing high-risk changes, except for necessary bug/security fixes.
- Unreliable SLI measurement: fix the measurement system before using the budget for major decisions.

Do not apply a mechanical "freeze all releases" policy if a release is required to restore quality or patch a critical vulnerability. Decisions must be grounded in actual risk and impact.

## 15. Burn Rate and Alerting When Budget Is Consumed Too Fast

**Burn rate** is the rate at which bad events are generated relative to the rate allowed by the SLO.

With a 99.9% SLO, the allowed error ratio is 0.1%. If the bad-event ratio in the current window is 1%:

~~~text
Burn rate = observed bad ratio / allowed bad ratio
          = 1% / 0.1%
          = 10×
~~~

This means the budget is being consumed 10 times faster than the allowed rate, assuming traffic and error rate hold under the corresponding measurement conditions.

A multi-window alert typically observes simultaneously:

- **Short window:** detects recent incidents with a high rate of budget consumption.
- **Long window:** avoids paging on a very brief spike or overly small sample size.
- **Multiple tiers:** page when there is risk of losing significant budget rapidly; ticket when the issue is small but sustained.

For example, with a 30-day error budget, a 10× burn rate lasting 1 hour consumes approximately:

~~~text
10 × (1 hour / 720 hours) ≈ 1.39% of total budget
~~~

The estimate above applies to a **time-normalized constant-rate model**; for a request-based SLO, the actual budget consumed depends on the number of eligible events and traffic during that period. Do not interpret hourly budget percentages literally when traffic fluctuates sharply.

**Do not alert solely on p99 exceeding a threshold for one minute.** You may need low-traffic guards, sufficient sample sizes, long/short windows, and user-impact sizing. Alerts should represent the risk of violating an SLO and trigger clear operational actions.

## 16. SLOs Do Not Replace Technical Alerts

There are two layers of signals:

**Symptom signals:** checkout success ratio drops, users experience timeouts, data is too stale. Used to define SLIs/SLOs and alert on impact severity.

**Cause signals:** DB connection pool exhaustion, Kafka lag, CPU saturation, GC pauses, pod restarts, rising cache misses. Used for investigation and proactive prevention.

A useful dashboard places both layers side by side:

~~~text
User experience:
  checkout_good_ratio, checkout_latency_good_ratio,
  order_visibility_freshness, payment_correctness

Service and dependency health:
  HTTP 5xx, retry, timeout, queue lag,
  DB lock wait, pool wait, saturation, GC
~~~

A service experiencing frequent pod restarts without breaching its SLO is still worth investigating; however, its paging priority differs from a widespread checkout outage. Conversely, if the SLO degrades while all infrastructure metrics look green, inspect the measurement location or look for business-logic bugs.

## 17. Choosing End-to-End Measurement Points

A system consists of multiple hops:

~~~text
Browser -> CDN/Gateway -> Checkout -> Order
                           |           |
                           |           +-> Inventory
                           +--------------> Payment
                                     |
                                     v
                              Order confirmed
~~~

Different measurement points come with trade-offs:

| Location | What It Measures | What It Can Miss |
|---|---|---|
| Browser/RUM | From interaction to UI display; network and frontend | Users blocked before script runs, ad blockers, sampling |
| CDN/API Gateway | Requests entering the edge, status/latency at outer boundary | Client rendering, client-side network, UI correctness |
| Checkout application | Business outcome after service processing | Requests never reaching the app, UI/edge issues |
| Payment adapter | Payment dependency reliability | Overall checkout experience |
| Synthetic test | Active scripted journey probing | Real distribution of devices, networks, and data across all users |
| Business analytics/ledger | Accurate order/charge completion | May update with lag, requires data cleaning |

Use **one primary source** with a clear definition to compute the SLO; use other sources for cross-checking and finding blind spots. Do not take a client-side SLI source when data is missing and arbitrarily substitute prettier backend-side numbers without flagging the difference.

### RUM and Synthetic Checks Complement Each Other

- **RUM:** reflects real traffic on clients with telemetry; carries bias from devices, networks, browsers, privacy settings, and sampling rates.
- **Synthetic monitoring:** runs scheduled checks along fixed business paths; catches certain failures even when real traffic is low.
- **Server instrumentation:** helps classify statuses, routes, and dependency latencies; usually offers more consistent coverage for requests that reach the server.

All three can be combined to evaluate experience, while avoiding mixing denominators or inferring real-user failure rates solely from synthetic probes.

## 18. Instrumentation for Logical Checkout Attempts

Measuring user actions differs from counting every HTTP request. An example event:

~~~json
{
  "operationId": "checkout-42",
  "journey": "checkout",
  "eligible": true,
  "outcome": "success",
  "durationMs": 870,
  "completed": true,
  "source": "checkout-orchestrator",
  "environment": "production"
}
~~~

In practice, do not put payment tokens, card data, personal addresses, or sensitive information into metric labels. `operationId` has high cardinality, so store it in controlled traces/logs or business tables rather than as a Prometheus label per operation.

### Determining Completion Time

If checkout is synchronous, completion can be the valid confirmation response. If checkout is asynchronous, a terminal state or final outcome within a time window is needed: `confirmed`, `rejected`, `timed_out`, `cancelled_by_user` depending on the contract.

The tricky part: a Pending attempt must not be left out of the denominator forever, or the SLI will look artificially good. Rules are needed for when overdue pending becomes a bad event, how late success is reflected, and how duplicate counting is prevented.

### Deduplicating by Operation ID

Browsers may retry, gateways may retry, and workers may replay. If one logical checkout generates three transport attempts, business-layer measurement must collapse them into **one final outcome for one operation** if the SLI is defined per logical operation. Event logging with at-least-once delivery must deduplicate by a stable ID.

## 19. Java Example: Separating Business Outcome from Metric Recording

This illustrative example shows an adapter recording operations that have reached a **determined outcome**. It avoids tying to a specific metrics framework in order to clarify where the measurement is emitted.

~~~java
public enum CheckoutOutcome {
    SUCCESS,
    SERVER_FAILURE,
    USER_CANCELLED,
    TIMED_OUT
}

public record CheckoutObservation(
        String operationId,
        CheckoutOutcome outcome,
        long durationMillis
) {}

public interface CheckoutSliRecorder {
    void record(CheckoutObservation observation);
}
~~~

The business service invokes the recorder after determining the outcome per contract:

~~~java
// Architectural pseudocode, not a complete implementation.
long startedNanos = System.nanoTime();
CheckoutOutcome outcome = null;

try {
    CheckoutReceipt receipt = checkoutOrchestrator.execute(command);
    outcome = receipt.confirmed()
            ? CheckoutOutcome.SUCCESS
            : CheckoutOutcome.SERVER_FAILURE;
    return receipt;
} catch (TimeoutException e) {
    outcome = CheckoutOutcome.TIMED_OUT;
    throw e;
} finally {
    long elapsedMillis =
            java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedNanos);
    if (outcome != null) {
        sliRecorder.record(new CheckoutObservation(
            command.operationId(), outcome, elapsedMillis));
    }
}
~~~

**Important limitation:** the illustrative snippet does not automatically provide correctness for asynchronous flows or operations that committed despite a lost response. If the actual outcome is unknown when `finally` executes, do not blindly assign a definite business failure. You can record a transport timeout metric separately, and compute the logical-operation SLI from final state/reconciliation.

`System.nanoTime()` is suitable for measuring duration within the same process, not for comparing timestamps across multiple machines. For multi-service flows, use tracing/correlation and timestamps from trusted sources by design.

### Attaching Events to a Metrics Backend

A real recorder can emit counters with low-cardinality labels:

~~~text
checkout_attempts_total{outcome="success"}
checkout_attempts_total{outcome="server_failure"}
checkout_attempts_total{outcome="timed_out"}

checkout_duration_seconds_bucket{outcome="success",le="1.5"}
~~~

Metric names are illustrative and must be defined jointly with the observability team. If you only have a counter of HTTP request attempts, do not name it as if it measures logical checkout attempts.

## 20. PromQL Examples for Computing SLIs from Counters

Assume instrumentation has deduplicated logical attempts and the counter has the following outcomes:

- `success`: valid completion;
- `server_failure`: failure within SLI scope;
- `timed_out`: processing timeout;
- `user_cancelled`: voluntary cancellation, excluded from the eligible denominator.

Then a conceptual query for the ratio over a 30-day window is:

~~~promql
sum(increase(checkout_attempts_total{outcome="success"}[30d]))
/
sum(increase(checkout_attempts_total{
  outcome=~"success|server_failure|timed_out"
}[30d]))
~~~

This is an illustrative formula; syntax and metric sources must match the Prometheus backend in use. Handle zero denominators, missing scrapes, counter resets, and collection-timing drift. `increase()` is an estimate based on counter samples; it is not an exact audit of individual checkout records when scrapes are missing or retention is insufficient.

If the latency target is "eligible attempts must both succeed and complete in <= 1.5 seconds," you can separately instrument `checkout_good_total` when the final outcome is determined, and divide by the eligible denominator using the same rules:

~~~promql
sum(increase(checkout_good_total[30d]))
/
sum(increase(checkout_eligible_total[30d]))
~~~

The definitions of the two counters must be consistent: each eligible operation increments the denominator once and the numerator at most once. Do not increment the numerator on HTTP 200 if the transaction has not actually satisfied business criteria.

### Histograms and Percentiles

Histograms are suitable for measuring duration distributions across multiple instances. When using `histogram_quantile()`, aggregate buckets properly and account for bucket boundaries and approximation error. A threshold-based good-event ratio can be computed from a bucket, provided the bucket captures all valid events and failures are handled appropriately.

Do not take `avg(instance_p99)` as the service-wide p99: percentiles do not combine by simple averaging. Use histogram/distribution aggregation or appropriate raw data to aggregate across instances.

## 21. Latency, Retries, and Masked Failures

Suppose Checkout calls Payment. The first attempt times out after 800 ms; the second retry succeeds after 700 ms. The final HTTP response returns 200 with a total duration of 1,500 ms, excluding backoff.

If you only count the final HTTP status, availability appears to pass. Yet the user still waited a long time, and widespread retries can amplify dependency load and cause timeouts for other customers.

Measurements should work together:

- **User journey latency** including all retry and backoff time.
- **Service request latency** at each service.
- **Dependency attempts/error ratio** to detect a degraded downstream.
- **Retry attempts per logical operation** to monitor load amplification.
- **Business outcome correctness** to prevent duplicate charges and handle unknown outcomes.

Do not confuse a failed first attempt with a failed logical checkout if the system recovers within the contractual deadline. Conversely, do not allow unbounded retries to boost success ratios while breaking latency thresholds or creating duplicate side effects.

## 22. End-to-End SLOs and Per-Microservice SLOs

The checkout journey depends on multiple components:

~~~text
Checkout user journey SLO
    |
    +-- API Gateway
    +-- Checkout Orchestrator
    +-- Order DB
    +-- Inventory reservation
    +-- Payment provider / adapter
    +-- Read model displaying confirmation
~~~

Each component can have its own technical SLI, but users typically only care about the end-to-end outcome.

### Risks of Managing Solely by Service-Level SLOs

Suppose Order, Inventory, and Payment each achieve 99.9% availability on their own request sets. You cannot conclude checkout also achieves 99.9%. If three required steps are called sequentially and fail independently, the approximate product of their success rates is lower than each individual step's rate. When failures are correlated or the system uses retries/fallbacks, the model becomes even more complex.

The multiplication 0.999 × 0.999 × 0.999 ≈ 99.7003% is only an **illustration assuming independence and that all three steps are mandatory**, not a universal formula for deriving end-to-end availability.

### Useful SLO Decomposition

- End-to-end SLOs are placed at user-journey boundaries.
- Service SLIs help establish ownership, identify failing components, and allocate latency budgets.
- Dependency SLIs guide improvements to timeouts, retries, circuit breakers, or vendor selection.
- Priorities come from end-to-end impact, not from whichever service has more red metrics.

Not every service needs the same 99.99% target. A system might require strict Payment correctness while tolerating a few minutes of delay in Notification emails, provided users still see accurate transaction confirmation.

## 23. Distinguishing Degraded Mode from Failure

In microservices, a secondary dependency can fail while the primary journey still completes:

- Recommendations are down, yet Catalog still displays products.
- Notification emails are delayed, yet Order is confirmed and displayed.
- Search ranking falls back to a basic algorithm, yet results remain useful.
- One payment provider fails, and the system routes through an authorized alternative.

For each capability, define:

- **Core success:** the minimum acceptable result the user receives.
- **Degraded-but-acceptable:** secondary functionality is missing, but core expectations are met.
- **Bad event:** functionality is not useful enough or loses correctness.
- **Separate SLI:** if degraded mode has notable impact, measure it with a dedicated indicator rather than always counting it as full success.

For instance, Catalog showing accurate prices without recommendations may still be a good event for "view product." However, if it displays wrong prices, it cannot be counted as good merely because the page rendered successfully.

## 24. User Segments and Fairness

A service-wide average SLO can mask a subset of users consistently experiencing poor service.

Example:

~~~text
99% of requests from Region A: 99.99% success
 1% of requests from Region B: 90.00% success

Global success ≈ 99.8901%
~~~

Looking only at the global number can hide a severe outage in Region B. With a 99.9% global SLO this measurement might even fail, yet even if the aggregate passes, the harm in Region B still needs dedicated visibility.

Useful analysis dimensions:

- Region / availability zone.
- Mobile/web app and client version.
- Service tier / tenant tier.
- Journey, route, payment type.
- Connection type or supported API version.

Be careful with cardinality and personal data. You do not need a separate contractual SLO for every individual user; maintain **slice dashboards** and guardrails for critical cohorts or cohorts at risk of being overlooked.

### Weighted SLIs and Fairness

Traffic-weighted averages speak well to **total volume of impacted operations**, but can obscure small groups. Track global SLIs alongside per-segment SLIs, plus counts of unique impacted users. When applying weights, publish the methodology to prevent shifting definitions to fit desired outcomes.

## 25. Measurement Data Can Be Wrong

A green dashboard is not reliable evidence if the telemetry pipeline has gaps.

Checklist of questions to verify:

1. Are requests blocked before reaching the application measured?
2. Are client timeouts recorded?
3. Are counters lost if a process crashes before flushing?
4. Are events duplicated when the broker redelivers?
5. Is sampling biased by region/device or error type?
6. Do workers share the same definition of good/eligible?
7. Is production separated from staging and synthetic traffic?
8. When a new version deploys, do metric labels/outcomes change meaning?
9. Does the time window have enough retention and stable scrape data?
10. Is "no traffic" distinguished from "100% good"?

If there are zero eligible events, dividing good/eligible must not default to 100% success. Display **No data/Insufficient traffic** and supplement with synthetic checks. If telemetry sources are disrupted, trigger an alert on **observability health** itself.

### Measuring from Multiple Sources for Cross-Checking

A useful discovery: API metrics report 99.99% success, while completed order rates in the ledger drop. Likely the endpoint returns Accepted and background work fails, or instrumentation counts success too early. Cross-checking telemetry against business records reveals when an SLI specification no longer reflects actual experience.

## 26. Investigating a Violated SLO

Suppose the checkout SLO is 99.9% over a rolling 30-day window, and the dashboard reports a high burn rate.

**Step 1 — Verify user impact.** How many eligible attempts are bad? Which regions, payment types, and times? Are there severe correctness errors?

**Step 2 — Check the measurement.** Did a rollout alter instrumentation or introduce an outcome classification bug? Is there a telemetry gap? Do not delay response if user evidence is clear.

**Step 3 — Pinpoint the failure onset.** Compare changes in success ratio, latency, retries, timeouts, and deploy/feature-flag timestamps.

**Step 4 — Trace the critical path.** Find the hop causing timeouts/failures using traces/correlation, and inspect databases, gateways, providers, and queues.

**Step 5 — Mitigate harm.** Consider rollback, load shedding, circuit breaking, disabling risky features, failover, or safe fallback. Do not expand retries indefinitely to mask errors.

**Step 6 — Protect data.** If payment outcomes are unknown, use reconciliation and idempotency; do not initiate a new charge before knowing the previous result.

**Step 7 — Monitor recovery.** Confirm bad-event rate drops, budget consumption slows, backlogs drain, and affected user counts decline.

**Step 8 — Review and long-term action.** Document the incident timeline, fix root causes, add tests, tune alert thresholds, and assess whether the SLI accurately reflects the journey.

During an incident, an SLO dashboard helps the team answer "are users still affected?"; infrastructure metrics and traces help answer "why?".

## 27. Connecting SLOs to Product Development

SLOs are useful when they influence team decisions rather than merely appearing in reports:

- **Roadmap prioritization:** if users spend excessive time in checkout, improving latency may matter more than optimizing CPU on a low-impact service.
- **Architecture choices:** is a synchronous dependency required, or can async/outbox be used? How long will users accept a Pending state?
- **Graceful degradation design:** if recommendations fail, the Catalog page should keep working.
- **Release policy:** when budget is running low, expand canary ratios and tighten control over risky changes.
- **Resilience investments:** combine bounded retries, idempotency, circuit breakers, queues, caching, partitioning, or capacity.
- **Product-engineering alignment:** SLOs create a shared language for what experience must be protected and the cost of achieving it.

SLOs are not immutable numbers. When user behavior, traffic, market conditions, or features evolve, review them periodically. Keep a version history of any definition changes so comparisons do not break or conceal a period of violation.

## 28. Designing an Actionable SLO Dashboard

A Checkout dashboard should have a top section answering user-facing questions:

~~~text
CHECKOUT USER JOURNEY — rolling 30d

SLO target:           99.90%
Current good ratio:   99.94%
Error budget used:    60%
Recent burn rate:     over 5m / 1h / 6h / 1d windows
Affected attempts:    by volume and segment
Latency good ratio:   separate target if applicable

Below:
  Failures by outcome
  Trends by region, client type, and payment method
  End-to-end latency distribution
  Retries/timeouts and payment provider failures
  Database/queue/consumer lag
  Deploy markers and feature flags
  Incident/runbook/owner links
~~~

Note that if the current good ratio and error budget used come from the same dataset, they must be consistent in window and denominator. Mixing 7-day and 30-day numbers in the same block without labels can mislead viewers into wrong decisions.

### Dashboards for Leadership or Product

These can focus more on:

- Number of impacted users/checkout attempts.
- SLO attainment and error budget status.
- Which journeys are experiencing the greatest impact.
- Harmed segments, trend changes, and conversion impact.
- Major incidents, recovery levels, and investment priorities.

There is no need to display all JVM/GC metrics in product reports; those belong in technical diagnostics.

## 29. SLOs and Business Impact: Related but Not Identical

A failed checkout may lead to cart abandonment or a customer retry. However, you cannot simply multiply "bad events × average order value" and claim that is actual lost revenue; some customers retry successfully, some had no purchase intent, and some payments are merely Pending.

You can combine:

- Checkout bad-event rate.
- Cart abandonment rate by time/error.
- Segmented conversion funnels.
- Number of checkout attempts with unresolved outcomes.
- Retry success rate and recovery time.
- Where appropriate, causal studies or experiments to estimate revenue impact.

SLIs/SLOs answer **what level of technical quality was delivered**; product analytics connects it to **user behavior and value realized**. Both sources should be cross-referenced, not substituted for one another.

## 30. Practice: Calculating SLIs and Error Budgets

A team collects 30-day data for 2,000,000 eligible checkout attempts:

~~~text
Success:        1,998,800
Server failure:       700
Timeout:              500
Eligible total: 2,000,000

Success within <= 1,500 ms: 1,970,000
~~~

Assume outcome categories are mutually exclusive and deduplicated per logical operation.

### 30.1. Availability

~~~text
Availability SLI = 1,998,800 / 2,000,000 = 99.94%
SLO target       = 99.90%
Allowed bad      = 2,000,000 × 0.001 = 2,000
Observed bad     = 700 + 500 = 1,200
Budget consumed  = 1,200 / 2,000 = 60%
Budget remaining = 800 operations = 40%
~~~

The availability SLO **passes** in this hypothetical window.

### 30.2. Latency-Good

If "good" is defined as *eligible checkouts that both succeed and complete within <= 1,500 ms*:

~~~text
Latency-good SLI = 1,970,000 / 2,000,000 = 98.50%
~~~

If the latency SLO is 99.0%, the result **fails** even though availability passes at 99.94%. This is a key illustration: an API can rarely fail yet frequently be slower than users accept.

### 30.3. Checking Segments

Suppose one region has 10,000 attempts with 500 timeouts while other regions perform well. Inspect per-region SLIs alongside the global SLI. A small group can suffer severely without showing up in the overall average.

### 30.4. Operational Decisions

- Investigate why 30,000 attempts missed latency-good (1,200 failed; the rest succeeded slowly).
- Break down the critical path: Payment, Inventory, order DB, queue, frontend.
- Inspect retries and provider timeouts, avoiding speeding up latency by skipping payment verification.
- Alert on budget burn trends for both availability and latency, not just HTTP 5xx.
- Run canary tests and re-measure SLIs on sufficiently representative traffic.

Do not conclude you must scale up every pod before finding the bottleneck: the issue could be one dependency, a hot partition, a DB lock, or a mobile browser.

## 31. Drafting a Sample SLI Specification for a Service

A complete specification keeps measurements stable across teams:

~~~yaml
name: checkout_completion
owner: checkout-team
journey: checkout
environment: production

event_unit: logical_checkout_attempt
identity: checkout_operation_id

eligible:
  included:
    - user_initiated_valid_checkout
  excluded:
    - explicit_user_cancel_before_submission
    - approved_abuse_or_synthetic_test_traffic

good:
  - confirmed_order_exists
  - user_visible_confirmation_within_contract
  - no_known_invariant_violation

bad:
  - server_failure
  - terminal_timeout
  - outcome_unresolved_beyond_contract

measurement:
  primary_source: checkout_outcome_ledger
  supporting_sources:
    - gateway_metrics
    - payment_reconciliation
    - synthetic_checkout
  window: rolling_30_days

objective:
  good_ratio_at_least: 0.999

notes:
  - "Conceptual example; not a schema for a specific deployment tool"
  - "Pending must be classified once the contractual deadline is exceeded"
~~~

The SLI document should also specify rules for late events, replays, migrations, telemetry outages, owner reviews, and source reliability. For example, `confirmed_order_exists` does not automatically prove payment succeeded properly; if the checkout contract requires successful payment, check the corresponding ledger/provider as well.

## 32. Common Mistakes

**Choosing SLOs based on CPU, memory, or pod count.** Those metrics aid investigation but do not tell whether users completed their actions.

**Using HTTP 200 as the entire success criterion.** A 200 response can return a wrong payload, partial result, or confirmation prior to DB commit.

**Excluding timeouts from the denominator because requests lacked a response.** This makes SLIs look better as severe outages worsen.

**Measuring only requests that reach the application.** DNS/edge/network issues can cause user failures before the system records a trace.

**Taking mean latency and ignoring p99 or threshold ratios.** A small subset of very slow requests can be hidden in the mean.

**Setting SLOs only per microservice without measuring end-to-end.** Users experience the entire dependency chain, not individual services in isolation.

**Applying 99.99% uniformly to every service.** Criticality varies, and extra cost does not guarantee better experience.

**Computing time-based error budgets for request-based SLOs.** Request ratios do not convert directly into outage minutes when traffic fluctuates.

**Counting HTTP retries as multiple independent user checkouts.** This distorts the denominator and masks or amplifies bad events.

**Failing to distinguish user-cancel from server-failure.** Exclusions must be clearly defined, not applied arbitrarily to make dashboards look better.

**Alerting on per-pod 5xx instead of SLO burn rate.** Alerts can be overly noisy or miss business, latency, and freshness failures.

**Lacking owners and runbooks.** A red SLO with no one knowing what to do provides no real operational value.

**Using budgets to justify severe errors.** A system hitting 99.9% availability must still treat duplicate charges, data loss, or security incidents as emergencies.

**Failing to monitor telemetry quality.** Dropped metrics or changed outcome definitions must never turn into "SLO passed."

## 33. Practice Exercises

### Exercise A — Writing an SLI from a User Promise

The product promises that 99% of order-status views reflect updates within 10 seconds after an order changes. Define the event unit, commit and visible timestamp sources, numerator, denominator, handling of duplicate/late events, and reliable measurement sources.

### Exercise B — Never Drop Timeouts from the Denominator

Out of 10,000 attempts, 9,900 succeed, 50 return HTTP 500, and 50 are client timeouts. If a dashboard only counts responses with a status code, it yields a different ratio than a logical user-attempt SLI. Compute both ratios and explain which measurement accurately reflects the checkout contract.

### Exercise C — Error Budget

A request-based SLO is 99.95% over 30 days with 4,000,000 eligible requests. Calculate allowed bad events, remaining budget if 1,500 requests were bad, and explain why this budget cannot be converted directly into downtime minutes.

### Exercise D — Latency Differs from Availability

A service achieves 99.99% success, yet only 93% of eligible actions complete within 1 second while the latency-good target is 98%. Determine which SLO passes, which fails, and propose supporting metrics to diagnose the cause.

### Exercise E — Aggregating Multiple Services

Checkout calls Order, Inventory, and Payment. Each reports 99.9% availability. Explain why you cannot claim checkout achieves 99.9%; state the assumptions behind an approximation and describe how to measure end-to-end directly.

### Exercise F — SLI for an Asynchronous Workflow

Checkout returns 202 Accepted and processes payment via a queue. Design measurements distinguishing "request accepted" from "order confirmed," plus how to classify Pending past deadline, late success, and duplicate events.

### Exercise G — Alerting Strategy

A checkout service has a 30-day SLO of 99.9%. During a 10-minute traffic surge, the bad ratio hits 2%; over 6 hours, the bad ratio stays near baseline. Propose an alerting mechanism using short and long windows, sample-size conditions, and operational actions without jumping to conclusions from a single spike.

### Exercise H — Segmentation and Fairness

The global SLO looks healthy, yet customers in one region see 10× the error rate of another region. Propose segmented dashboards, alert thresholds, PII safeguards, and remediation prioritization criteria.

### Exercise I — Strict Correctness

A bug causes 2 payment attempts to be double-charged out of 2 million attempts; the availability SLO still passes. Design invariants, detection/reconciliation, and a dedicated incident response; explain why a 0.1% error budget cannot be used to tolerate this bug.

## 34. Conclusion

**An SLI defines the measurement; an SLO sets the quality target; an SLA is an agreement that may carry contractual consequences.** To make them useful in microservices architectures, start from user journeys: did an operation complete, fast enough, with accurate and sufficiently fresh data?

A healthy system does not necessarily have every pod green at every moment. It ensures users receive accurate results within product-accepted thresholds, and operations detect when that ceases to hold. Availability, latency, correctness, freshness, and durability are complementary lenses; never use a single metric to replace all quality dimensions.

With clear good/eligible definitions, trustworthy measurement sources, consistent windows, owned error budgets, actionable burn-rate alerts, and end-to-end testing, SLIs/SLOs become tools for deciding **where to invest in reliability and when to change the system**, rather than a set of pretty percentages on a dashboard.

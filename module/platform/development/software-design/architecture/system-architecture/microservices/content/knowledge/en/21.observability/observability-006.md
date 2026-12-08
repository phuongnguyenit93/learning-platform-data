# Business Metrics and Cross-Service Workflow Measurement

## 1. Why Measure by Business Workflow?

In a microservices system, every individual service can report `HTTP 200`, normal CPU, and low latency while **customers still fail to get the desired outcome**. Order Service created the order, Payment Service collected funds, Inventory Service failed to reserve stock, and Shipping Service never received the request: looking solely at per-service dashboards misses a stuck workflow.

**Business metrics** tell you whether users and the organization achieve required outcomes: can customers place orders, do payments succeed, are orders fulfilled on time, do transactions require refunds, and how many orders are lost between services. **End-to-end workflow metrics** track the journey from start to final outcome across synchronous APIs, asynchronous events, retries, compensations, and human steps.

Observability does not stop at identifying which service threw an error; it must also answer:

1. How many users or requests **started** a journey?
2. How many journeys **completed in a genuine business sense**?
3. How many journeys failed, cancelled, remain in progress, are stuck, or required compensation?
4. How long does it take from start to outcome, and which step waits the longest?
5. How do reliability, cost, and experience vary across releases, regions, sales channels, and payment methods?
6. When metrics degrade, can we drill down to affected workflow instances and services to take action?

This document uses an e-commerce platform spanning Checkout/Order, Payment, Inventory, Fulfillment, Shipping, and Notification. The same method applies to bank account opening, service subscriptions, loan approvals, insurance claims, reservations, or any distributed workflow.

## 2. Distinguishing Three Measurement Layers

| Layer | Core Question | Examples | Role |
|---|---|---|---|
| **Business outcomes** | Did the outcome deliver value? | Order completion rate, on-time delivery rate, recognized revenue | Measures user experience and organizational goals |
| **Workflow/process health** | What state is the workflow in, and where is it stuck? | Stuck-after-payment rate, `OrderPlaced → Delivered` time, compensation rate | Surfaces gaps between services |
| **Technical health** | Are components operating properly? | Error rate, P95 latency, queue lag, DB saturation, error traces | Diagnoses root causes and infrastructure capacity |

A `payment_authorization_success = 99%` does not imply `order_delivered_success = 99%`. An `HTTP 200` from the Order API may only mean "command accepted," not that inventory was picked or delivered.

Also distinguish:

- **Leading indicators:** early signals such as rising queue lag, rising Payment retries, or workflows waiting past thresholds.
- **Lagging indicators:** delayed outcomes such as delivered orders, refund rates, and repeat customers.
- **Guardrail metrics:** constraints that must not degrade when optimizing another metric—for example, conversion rising while fraud losses, chargebacks, or late deliveries also rise.
- **Operational metrics:** fast enough to trigger incident response; they may differ from end-of-day reconciled financial reports.

All three layers should tie together in a formal metric catalog so teams do not invent conflicting definitions of a "successful order."

## 3. Example Multi-Service Workflow

A customer clicks "Place Order." API Gateway forwards the command to Order Service. Order creates the order and asks Payment to charge or authorize. Inventory reserves stock, Fulfillment prepares the package, Shipping delivers it, and Notification sends updates. Some steps are synchronous; others run over an event broker.

~~~mermaid
flowchart LR
    U[Customer] --> G[API Gateway]
    G --> O[Order Service]
    O --> P[Payment Service]
    O --> B[(Event Broker)]
    B --> I[Inventory Service]
    B --> F[Fulfillment Service]
    F --> S[Shipping Service]
    B --> N[Notification Service]
    P --> PSP[Payment Provider]
    PSP --> P
    I --> B
    P --> B
    S --> B
~~~

Business milestones might look like:

~~~text
CheckoutStarted
    ↓
OrderPlaced
    ↓
PaymentAuthorized
    ↓
InventoryReserved
    ↓
FulfillmentAccepted
    ↓
ShipmentCreated
    ↓
Delivered
    ↓
OrderCompleted
~~~

Failure branches must also be modeled explicitly:

~~~text
OrderPlaced ── PaymentDeclined ──> OrderCancelled
PaymentAuthorized ── InventoryRejected ──> RefundRequested
RefundRequested ── RefundSucceeded ──> OrderCompensated
ShipmentCreated ── DeliveryFailed ──> ManualIntervention
Any pending state ── TimeoutExceeded ──> RecoveryOrEscalation
~~~

Event names are illustrative; production systems must define an exact **state machine and termination rules**. `PaymentAuthorized` may not mean funds are captured; `Delivered` may be reported by a carrier before internal reconciliation; `OrderCompleted` must be emitted by the domain owner only after every condition is satisfied.

### 3.1. Answering "Which Workflows Completed?"

Each workflow instance should have:

- A durable `workflow_id` or `order_id` preserved across services and retries.
- `workflow_type` and `workflow_version` to distinguish flow variants.
- `started_at`, `terminal_at`, and `terminal_status`.
- Clearly defined terminal states: `COMPLETED`, `FAILED`, `CANCELLED`, `COMPENSATED`; non-terminal states such as `IN_PROGRESS` or `NEEDS_ATTENTION`.
- Rules for edge cases: post-delivery refunds, customer returns, split orders, partial shipments, partial captures.
- A clear owner of the state machine: an orchestration service or process projection, avoiding having each consumer guess the final state.

**Never equate 2xx responses on an endpoint with completed orders.** If users retry requests or the gateway returns `202 Accepted`, one order can generate multiple requests while still representing a single valid workflow.

## 4. Starting from Invariants and Business Goals

Before instrumenting, write down **what must be true for the outcome to count as success**:

| Invariant / Goal | How to Turn It Into a Measurement |
|---|---|
| Every confirmed order has at most one valid payment chain | Count of orders with duplicate charges or unreconciled payment attempts |
| Paid orders must reach a clear outcome | Ratio of paid orders lacking a terminal outcome past threshold |
| One order never deducts stock twice on event redelivery | Count of duplicate inventory reservations per order/line |
| Eligible orders are delivered within promised deadlines | On-time delivery ratio across eligible orders |
| Failures must be compensated or escalated to support | Compensation completion rate; cases open past SLA |
| Customers receive an understandable outcome | Ratio of checkouts showing a final status to the customer |

Goals must be agreed upon by product/domain owners, engineering, operations, and data teams. For example, "success" for Checkout may mean "order created" in pay-later flows, yet "paid and stock reserved" in instant-pay flows. Those two definitions produce different ratios and cannot be merged without documenting semantics.

## 5. Metric Catalog: Names, Formulas, and Denominators

A decision-grade metric requires a **definition**, not just a name. Each metric needs:

- Name, description, and the decision it supports.
- Unit: count, %, currency, seconds, or orders.
- Numerator, denominator, and eligible population.
- Cohort anchor: start time, event time, or terminal time.
- Time window and observation maturity window.
- Handling of retries, duplicates, cancellations, partial completions, refunds, and late events.
- Owner and source of truth.
- Permitted breakdown dimensions: environment, region, channel, payment method, release.
- Data latency, reconciliation schedule, and quality criteria.

Example catalog:

| Code | Metric | Suggested Definition | Interpretation |
|---|---|---|---|
| B-01 | Checkout conversion | Eligible checkout attempts reaching `OrderPlaced` / eligible checkout attempts | Conversion effectiveness |
| B-02 | End-to-end completion rate | Cohort workflows reaching valid completed outcome / mature eligible workflows | Outcome attainment |
| B-03 | Payment authorization rate | Authorized payment intents / eligible payment intents | Payment effectiveness |
| B-04 | Inventory reservation success | Eligible orders reserved / orders requesting reservation | Stock fulfillment capacity |
| B-05 | Workflow completion time | `terminal_at - started_at` across completed workflows | End-to-end duration |
| B-06 | On-time fulfillment | Eligible orders completed before promised deadline / eligible orders with outcome | Timeliness |
| B-07 | Stuck workflow rate | Open workflows exceeding state-specific threshold / total active workflows | Stuck-workflow detection |
| B-08 | Compensation rate | Workflows needing compensation / workflows with committed impactful steps | Risk and recovery cost |
| B-09 | Duplicate side-effect rate | Actual duplicate charges/reservations / eligible transactions | Business safety |
| B-10 | Reconciliation mismatch | Payment/fulfillment records differing from external source / total reconciled records | Data correctness |
| B-11 | Net value completed | Value of completed orders after adjustments per finance rules | Confirmed output value |
| B-12 | Manual intervention burden | Workflows requiring manual action / total workflows; handling time per case | Operational cost |

Never use a name like `conversion_rate` without stating cohort, deadline, and event grain. "Payment success rate" must likewise specify **attempts**, **payment intents**, **orders**, or **users**. An order retried across three card attempts is one order, yet three attempts under an attempt-based definition.

### 5.1. Illustrative Formulas

For a workflow cohort starting in interval `T` that has had sufficient observation time:

\[
\text{CompletionRate}(T) =
\frac{\#\{\text{workflows in cohort } T \text{ with outcome } \text{COMPLETED}\}}
{\#\{\text{eligible workflows in cohort } T\}}
\times 100\%
\]

\[
\text{OnTimeRate}(T) =
\frac{\#\{\text{eligible orders with } \text{DeliveredAt} \leq \text{PromisedAt}\}}
{\#\{\text{eligible orders with a delivery outcome}\}}
\times 100\%
\]

\[
\text{StuckRate}(t) =
\frac{\#\{\text{open workflows exceeding state-specific timeout at } t\}}
{\#\{\text{open workflows at } t\}}
\times 100\%
\]

The "sufficient observation time" condition must be published. If delivery takes two days, never use all orders from the last 10 minutes as the completion-rate denominator and conclude conversion collapsed.

## 6. Cohorts, Time Windows, and Clocks

One of the biggest mistakes is taking numerator and denominator from **different populations**. For example, dividing orders delivered today by orders created today: most orders delivered today were likely created yesterday.

Three common time perspectives:

1. **Start cohort:** group workflows by start time, then track outcomes of those exact workflows. Suits conversion/completion and funnel analysis.
2. **Terminal/event window:** group by the day the final event occurred. Suits daily completion throughput and confirmed revenue.
3. **Snapshot at time:** inspect all currently open workflows and the age of each state at a point in time. Suits queues/backlogs, stuck workflows, and operations.

Keep timestamp concepts distinct:

| Timestamp Field | Meaning | Notes |
|---|---|---|
| `occurred_at` | When the event happened at the source | Subject to clock skew |
| `ingested_at` | When the pipeline received the event | Measures data delay |
| `started_at` | When the eligible workflow started | Cohort anchor |
| `terminal_at` | When the workflow reached a terminal state | Completion anchor |
| `promised_at` | Deadline promised to the user | Involves timezones, holidays, promise updates |
| `processed_at` | When a consumer finished processing | Not always equal to business occurrence time |

Store standardized timestamps (usually UTC) and apply timezones only in presentation/reporting layers. Event time and processing time differ; establish a late-arrival policy and watermarks or recomputation schedules for delayed events.

### 6.1. Mature Cohorts

Suppose checkout must finish within a 10-minute deadline. When reporting completion rate at 10:30, include only workflows started before 10:20 (or before a cutoff minus data-latency buffer). For shipping, maturity may require several days.

When processes allow cancellations or unbounded pending states, define explicitly:

- Do we wait until terminal state or cap the observation window?
- Do expired workflows count as failure or censored/pending?
- When late outcomes arrive, are historical reports updated?
- If a user opens checkout and abandons immediately, is that an eligible attempt?
- When a user refreshes or retries, is the dedup key `checkout_id` or `session_id`?

Never silently exclude "difficult" cases from the denominator to inflate percentages. Report pending/censored cases in their own category.

## 7. Event Contracts to Connect Multi-Service Journeys

Measuring workflows requires a key carried across events. `trace_id` is great for debugging requests, yet it can change when async jobs retry or workflows span days. Therefore you need a **durable business workflow ID**.

Example business event:

~~~json
{
  "event_id": "evt-5f31",
  "event_type": "PaymentAuthorized",
  "event_version": 2,
  "producer": "payment-service",
  "workflow_type": "checkout",
  "workflow_id": "wf-10492",
  "order_id": "ord-10492",
  "payment_intent_id": "pi-775",
  "attempt_id": "pay-attempt-3",
  "occurred_at": "2026-11-12T02:14:31Z",
  "correlation_id": "wf-10492",
  "causation_id": "evt-5f29",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "attributes": {
    "payment_method_family": "card",
    "region": "apac",
    "currency": "VND"
  }
}
~~~

IDs above are illustrative; production systems must enforce data security policies and omit tokens or card details from events. Producer names and event versions must be interpreted consistently. `causation_id` identifies the immediate triggering event; `correlation_id` ties a related chain together; `workflow_id` identifies the business process instance.

### 7.1. Suggested Minimum Field Set

| Group | Fields | Purpose |
|---|---|---|
| Identity | `event_id`, `event_type`, `event_version` | Deduplication and schema evolution |
| Process | `workflow_id`, `workflow_type`, `workflow_version` | Journey stitching |
| Domain | `order_id` / `payment_intent_id` | Linking business entities |
| Causality | `correlation_id`, `causation_id` | Causal chaining |
| Time | `occurred_at`, `ingested_at` | Timing and late-event detection |
| Origin | `producer`, `environment`, `region` | Source breakdown |
| Outcome | `status`, `failure_reason_code` | Outcome classification |
| Trace | `trace_id` / `span_id` if present | Technical drill-down |

Never put `user_id`, `order_id`, email, or `workflow_id` into **metric labels for every time series**: cardinality explodes rapidly and risks data leaks. Keep granular IDs in access-controlled traces, logs, and event stores; metrics use bounded dimensions such as outcome, service, region, and payment method family.

### 7.2. Name Events After Verified Facts

- `PaymentRequested` means a request was issued, not that it succeeded.
- `PaymentAuthorized` means the provider authorized the transaction.
- `PaymentCaptured` is a separate milestone if authorize and capture are split.
- `OrderCompleted` must satisfy strict business criteria.
- `OrderNotificationSent` only says the system sent it—not that the customer read it.
- `RefundRequested` differs from `RefundSucceeded`.

Metrics computed from ambiguously named events distort dashboards across teams.

## 8. Building Measurable Workflow State

Two common architectures:

**Orchestration:** a Workflow/Order orchestrator manages the state machine, commands services, and receives outcomes. Easy to maintain a central state table, though the orchestrator becomes critical infrastructure requiring high availability and replay support.

**Choreography:** each service emits and reacts to events. Less central coupling, yet requires a **workflow projection** consuming the event stream to derive overall state, handling late/duplicate events and reconciling against domain sources.

Either way, the state model needs valid transitions, timestamps, terminal conditions, and compensation evidence.

~~~text
CHECKOUT_STARTED
  -> ORDER_PLACED
  -> PAYMENT_AUTHORIZED
  -> INVENTORY_RESERVED
  -> FULFILLMENT_STARTED
  -> DELIVERED
  -> COMPLETED

PAYMENT_DECLINED -> FAILED
INVENTORY_REJECTED -> COMPENSATING -> COMPENSATED
DELIVERY_EXCEPTION -> NEEDS_ATTENTION -> COMPLETED | CANCELLED
~~~

Never count `COMPENSATED` as `COMPLETED` when measuring successfully delivered orders. You can, however, define a separate metric such as "safely recovered failure rate" that treats completed compensation as a good operational recovery outcome. Each KPI needs one unambiguous meaning.

## 9. Reliable Data Sources and Measurement Pipelines

A reference architecture:

~~~mermaid
flowchart LR
    A[Domain services] --> O[Transactional outbox]
    O --> B[(Event broker)]
    B --> C[Idempotent consumer]
    C --> W[(Workflow state projection)]
    W --> M[Operational metrics]
    W --> D[(Warehouse / mart)]
    D --> R[Business dashboards]
    M --> X[Alerts]
    C --> T[Trace and log linkage]
~~~

### 9.1. Avoiding Lost Events Between DB and Broker

If Order Service writes an order to the DB and crashes before publishing `OrderPlaced`, the measurement pipeline thinks no order exists. A **transactional outbox** writes domain changes and an outbox record in the same transaction. A publisher relays the event; consumers must be idempotent because events may be redelivered.

Without an outbox, CDC or durable workflow engines can serve a similar role, provided delivery guarantees and crash gaps are understood. Never rely solely on "emitting a metric or log" as the source of truth for financial transactions.

### 9.2. Deduplication and Business-Level Exactly-Once

- Brokers typically redeliver and producers retry, sending the same `event_id` multiple times.
- Consumers store processed event IDs or enforce unique constraints in the same transaction that updates the projection.
- A workflow can legitimately have multiple `PaymentAttempted` events: do not deduplicate solely by `order_id` when counting attempts.
- Completion of a workflow must be counted once per `workflow_id`, even if terminal events replay.
- When replaying history to rebuild a projection, metrics must not double-count; recompute or idempotently upsert rather than blindly incrementing counters.
- Sources of truth for money and transactions must reconcile against payment/accounting systems where required.

**"Exactly-once delivery" on a broker hop does not guarantee once-only side effects** across independent databases, brokers, and PSPs.

### 9.3. Late, Missing, or Out-of-Order Events

A `ShipmentDelivered` event may arrive before `ShipmentCreated` due to network or consumer delays. Projections should not blindly assume "no `ShipmentCreated` means not delivered"; use versions/sequences, buffering/reconciliation, or domain-specific source checks.

Maintain:

- `event_time` and `ingestion_time` to measure freshness and watermarks.
- An "unknown/pending" state when steps are missing—never guess success.
- Periodic reconciliation jobs against domain DBs or external providers.
- DLQ/dead-letter monitoring, event schema validation, and alerts on parsing failures.
- A late-arrival policy defining up to what cutoff historical reports are restated.

## 10. Defining Funnels Across Multiple Services

Illustrative funnel:

~~~text
CheckoutStarted  ->  OrderPlaced
                        -> PaymentAuthorized
                           -> InventoryReserved
                              -> OrderCompleted
~~~

To make funnels accurate:

1. Each step counts **distinct `workflow_id`s** (or a well-defined entity key), not raw event messages.
2. Steps must belong to the same cohort and follow valid state transitions—never mix events across different orders.
3. For alternate branches—such as COD without card authorization—build a separate funnel or define a unified milestone like `PaymentRequirementSatisfied`.
4. Use a sufficiently long observation window; report pending workflows separately.
5. Analyze drop-offs by step paired with standardized reason codes rather than watching only overall drops.
6. Distinguish conversion by user, session, attempt, and order; these populations are not interchangeable.

**Step conversion rate** and **end-to-end rate** convey different information:

\[
\text{PaymentStepRate}
= \frac{\text{distinct workflows reaching PaymentAuthorized}}
{\text{distinct workflows reaching OrderPlaced and eligible}}
\]

\[
\text{EndToEndRate}
= \frac{\text{distinct workflows reaching OrderCompleted}}
{\text{distinct eligible CheckoutStarted with sufficient observation time}}
\]

If an order supports Cash on Delivery (COD), it must not be classified as a "card payment failure" simply because `PaymentAuthorized` is absent; definitions must reflect business rules.

## 11. End-to-End Duration and Bottlenecks

Completion duration is `terminal_at - started_at`, which should be decomposed into:

- **Active processing:** actual execution inside services.
- **Queue waiting:** time sitting in brokers or job queues.
- **External dependencies:** waiting on PSPs, carriers, or partners.
- **Human waiting:** waiting on manual review or customer action.
- **Retry/backoff:** recovery delays between retries.
- **Business hold:** policy-mandated waits, such as holding inventory while awaiting customer payment.

Example workflow timeline:

~~~text
T0  10:00:00  CheckoutStarted
T1  10:00:01  OrderPlaced
T2  10:00:05  PaymentAuthorized
T3  10:00:07  InventoryReserved
T4  10:00:42  FulfillmentAccepted
T5  10:04:00  ShipmentCreated
T6  day+1     Delivered
~~~

Do not fold multi-day shipping transit into a "checkout API completes in under 2 seconds" SLO. You may need two SLOs: **checkout accepted/confirmed** within seconds and **delivery fulfilled** within promised days. Never conflate human wait time with CPU latency and choose the wrong optimization.

### 11.1. P50, P95, P99, and SLAs

- **P50** shows typical experience, hiding slow tails.
- **P95/P99** expose the slowest workflows; require adequate sample size.
- **Mean** is sensitive to outliers; useful for total-cost calculations, not as a substitute for percentiles.
- **% within deadline** is often more actionable than percentiles when explicit commitments exist.
- Report by cohort/case mix; comparing two weeks with different order mixes can shift charts even when performance is unchanged.

In parallel distributed flows, total end-to-end time **does not equal the sum of all span latencies**. If Inventory and Payment run in parallel, the critical path governs total duration. Span durations measure individual operations; use traces/correlation and event timestamps to separate queue waits, synchronization, and parallel branches.

## 12. Measuring Business SLIs and SLOs

An **SLI (Service Level Indicator)** is a quantitative measurement; an **SLO (Service Level Objective)** is a target over a window; an **SLA** is an agreement carrying consequences. For workflows, SLIs should closely track the user journey.

Illustrative examples:

| SLI | Assumed SLO | Window | Category |
|---|---|---|---|
| Ratio of checkouts receiving confirmation or clear error within 30s | ≥ 99.5% | Rolling 28 days | Checkout experience |
| Ratio of paid orders not stuck > 10m at inventory reservation | ≥ 99.9% | Rolling 28 days | Process health |
| Ratio of orders delivered before promised deadline | ≥ 97% | Mature delivery cohort | Fulfillment outcome |
| Ratio of refunds completed within committed time | ≥ 99% | Mature refund cohort | Recovery capability |

Numbers above are learning examples only; real SLOs must reflect user expectations, baselines, volume, cost, and support processes.

### 12.1. Defining Good and Valid Events

Example: "timely checkout confirmation":

- **Valid events:** legitimate checkout attempts, excluding bots, tests, and internal traffic per documented policy.
- **Good events:** checkouts receiving an understandable terminal outcome within 30 seconds per business contract.
- **Bad events:** no response, timeouts, or states stuck beyond 30 seconds.
- **Not applicable:** invalid attempts blocked at validation if policy excludes them as valid workflows.

Decide explicitly: do immediate user cancellations count as bad? Do legitimate PSP declines count as service unreliability? Typically, separate **valid unsuccessful business outcomes handled properly** from **system failures to deliver a timely outcome**.

### 12.2. Error Budget

With a 99.5% SLO over 100,000 valid workflows in a window, the error budget is 500 bad workflows. If 200 workflows hang due to Inventory, 40% of the budget is spent. Measuring by **affected users/orders**—not just one service's API error percentage—helps prioritize incidents by real impact.

With low traffic or multi-day workflows, burn-rate alerts can be noisy; combine absolute counts, baselines, and business criteria rather than forcing one formula everywhere.

## 13. Instrumentation from Application to Observability

Two complementary measurement paths:

**Operational instrumentation:** timers/counters/histograms emitted by services for latency, errors, queue lag, and steps, powering real-time alerts.

**Durable business events:** domain state events with IDs and timestamps, powering workflow state reconstruction, cohort analysis, reconciliation, and business reporting.

Never use an in-memory counter as the sole proof of revenue or collected payments: process restarts, scrape failures, replays, and state races distort counts.

### 13.1. Naming and Labels

Name metrics after stable semantics:

~~~text
workflow_attempts_total{workflow="checkout",channel="web",region="apac"}
workflow_terminal_total{workflow="checkout",outcome="completed|failed|cancelled",region="apac"}
workflow_step_transitions_total{workflow="checkout",step="payment",result="success|failure"}
workflow_step_duration_seconds_bucket{workflow="checkout",step="inventory",le="..."}
workflow_stuck_active{workflow="checkout",state="payment_pending",region="apac"}
workflow_compensation_total{workflow="checkout",result="success|failure"}
business_event_ingest_lag_seconds{producer="payment-service"}
~~~

Prometheus names above are illustrative; exported histogram names depend on registry and configuration. Include **units in metric names**, distinguish counters from gauges, and standardize outcome/reason codes. `order_id`, `user_id`, email, raw URLs, trace IDs, and payment intent IDs must not be metric labels due to cardinality and sensitivity; use exemplars or trace/log linkage instead.

### 13.2. Java / Spring Boot Example with Micrometer

Measuring a processing step from a service's perspective (illustrative code):

~~~java
package example.payment;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.concurrent.TimeUnit;

@Component
public class PaymentMetrics {
    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAuthorization(
        String methodFamily,
        String result,
        long durationNanos
    ) {
        String safeMethod = switch (methodFamily) {
            case "card", "bank_transfer", "wallet" -> methodFamily;
            default -> "other";
        };
        String safeResult = switch (result) {
            case "success", "declined", "timeout", "error" -> result;
            default -> "unknown";
        };

        Counter.builder("payment.authorization.attempts")
            .tag("method_family", safeMethod)
            .tag("result", safeResult)
            .register(registry)
            .increment();

        Timer.builder("payment.authorization.duration")
            .tag("method_family", safeMethod)
            .tag("result", safeResult)
            .publishPercentileHistogram()
            .register(registry)
            .record(durationNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

This code counts **attempts**, not uniquely paid orders. If a service retries, the counter increments multiple times per order; business completion must rely on deduplicated domain state. Only allow tags from bounded allowlists—never use exception messages or dynamic IDs as tags.

To track the same workflow across services, record `workflow_id` in events/logs/trace context rather than passing it as a metric label. Across async messaging, use context propagation/span links and always keep a durable workflow ID for long-term analysis.

## 14. Illustrative PromQL for Operational Metrics

### 14.1. Workflow Completion Throughput

~~~promql
sum(
  rate(workflow_terminal_total{
    workflow="checkout", outcome="completed"
  }[5m])
)
~~~

This measures completions/second by terminal event time. It is not directly the completion rate of the cohort that started in those same five minutes.

### 14.2. Completed Share Among Terminal Outcomes

~~~promql
sum(rate(workflow_terminal_total{
  workflow="checkout", outcome="completed"
}[15m]))
/
clamp_min(
  sum(rate(workflow_terminal_total{
    workflow="checkout"
  }[15m])),
  0.000001
)
~~~

This is the ratio **among workflows that terminated** during the window, not the end-to-end completion rate across all started attempts. Pending workflows are absent from the denominator. When traffic is zero, dashboards should display `no data` or a dedicated state instead of showing `0` or making forced-denominator division look meaningful.

### 14.3. P95 Latency from Histogram Buckets

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(workflow_step_duration_seconds_bucket{
      workflow="checkout", step="payment"
    }[10m])
  )
)
~~~

This example uses classic histograms with `le` buckets. Native histograms use different syntax and export behavior. The result reflects observed Payment step duration and excludes stuck workflows that never completed if the timer only records on completion.

### 14.4. Stuck Workflows

~~~promql
sum by (state, region) (
  workflow_stuck_active{workflow="checkout"}
)
~~~

This is a gauge emitted by the workflow projection; to stay accurate it must track current state rather than only incrementing on arrival without decrementing on exit. When the monitoring service restarts, rebuild from durable state so stuck counts are not lost.

PromQL excels at real-time observability. Complex distinct-workflow and cohort calculations belong in a state store or warehouse rather than forcing Prometheus to store one time series per workflow.

## 15. Reconstructing Metrics by Workflow ID in SQL

Suppose the warehouse has an event table:

~~~sql
CREATE TABLE workflow_events (
  event_id TEXT NOT NULL,
  workflow_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  ingested_at TIMESTAMPTZ NOT NULL,
  producer TEXT NOT NULL,
  event_version INTEGER NOT NULL,
  environment TEXT NOT NULL
);
~~~

This is an illustrative schema, not production-ready DDL. Real pipelines need data classification, indexing/partitioning, access controls, and uniqueness enforcement.

### 15.1. Deduplicating Before Cohort Aggregation

PostgreSQL example computing a cohort starting from `2026-11-01` to before `2026-11-02`, considering only workflows with at least 72 hours of observation (illustrative window; production chooses per SLA):

~~~sql
WITH dedup AS (
  SELECT *
  FROM (
    SELECT
      e.*,
      ROW_NUMBER() OVER (
        PARTITION BY event_id
        ORDER BY ingested_at ASC
      ) AS rn
    FROM workflow_events e
    WHERE environment = 'production'
  ) x
  WHERE rn = 1
),
per_workflow AS (
  SELECT
    workflow_id,
    MIN(occurred_at) FILTER (
      WHERE event_type = 'CheckoutStarted'
    ) AS started_at,
    MIN(occurred_at) FILTER (
      WHERE event_type = 'OrderPlaced'
    ) AS placed_at,
    MIN(occurred_at) FILTER (
      WHERE event_type = 'OrderCompleted'
    ) AS completed_at,
    MIN(occurred_at) FILTER (
      WHERE event_type IN ('OrderFailed','OrderCancelled')
    ) AS failed_or_cancelled_at
  FROM dedup
  GROUP BY workflow_id
),
cohort AS (
  SELECT *
  FROM per_workflow
  WHERE started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
    AND started_at <  TIMESTAMPTZ '2026-11-02 00:00:00+00'
    AND started_at < CURRENT_TIMESTAMP - INTERVAL '72 hours'
)
SELECT
  COUNT(*) AS checkout_started,
  COUNT(*) FILTER (
    WHERE placed_at IS NOT NULL
  ) AS order_placed,
  COUNT(*) FILTER (
    WHERE completed_at IS NOT NULL
  ) AS order_completed,
  COUNT(*) FILTER (
    WHERE failed_or_cancelled_at IS NOT NULL
  ) AS failed_or_cancelled,
  COUNT(*) FILTER (
    WHERE completed_at IS NULL
      AND failed_or_cancelled_at IS NULL
  ) AS still_pending,
  ROUND(
    COUNT(*) FILTER (WHERE completed_at IS NOT NULL)
    * 100.0 / NULLIF(COUNT(*), 0),
    2
  ) AS completion_rate_pct
FROM cohort;
~~~

In production systems, enforce state-transition validity and terminal status against the source of truth; the snippet above would count both `completed` and `cancelled` if conflicting events existed. Conflicting data must be flagged and repaired in the projection rather than treating dual terminal outcomes as normal. `MIN` selects the first timestamp; domains with legitimate retries/cycles require different logic.

### 15.2. Why Joining Raw Events Directly Breaks Counts

If a workflow has 2 `PaymentAttempted`, 3 `InventoryRetried`, and 2 `NotificationSent` events, joining raw event tables by `workflow_id` creates 2 × 3 × 2 = 12 rows. `COUNT(*)` inflates order counts and revenue. Instead:

1. Deduplicate events by identity.
2. Normalize to one row per workflow or one row per step/attempt at the proper grain.
3. Aggregate child tables before joining.
4. Count distinct `workflow_id`s whenever formulas are defined per workflow.
5. Reconcile order totals and monetary totals against the domain source of truth.

## 16. Measuring Step Effectiveness and Bottleneck Analysis

A funnel shows where conversion drops, but not **why**. Classify step outcomes:

| Step | Success | Failure / Decline | Pending | Timing to Watch |
|---|---|---|---|---|
| Create order | `OrderPlaced` | `ValidationRejected` | — | Request latency |
| Payment | `Authorized`/`Captured` | `ProviderDeclined`, `Timeout` | `AwaitingPSP` | PSP latency, retry wait |
| Inventory | `Reserved` | `OutOfStock`, `Conflict` | `ReservationPending` | Queue wait, DB conflict |
| Fulfillment | `Accepted` | `PickingFailed` | `Queueing` | Dispatch delay |
| Delivery | `Delivered` | `Lost`/`Returned` | `InTransit` | Lead time, promise adherence |
| Compensation | `RefundSucceeded` | `RefundFailed` | `RefundPending` | Recovery time |

**Legitimate business rejections** (insufficient funds, out of stock) differ from **platform failures** (timeouts, dropped events, duplicate charges). A good dashboard displays both outcome category and reason code so valid business decisions are not misattributed as technical bugs.

### 16.1. Decomposing E2E Latency

Measure intervals between state milestones:

- `time_to_order_placed`: start → `OrderPlaced`.
- `time_to_payment_authorized`: `OrderPlaced` → `PaymentAuthorized`.
- `time_to_inventory_reserved`: `PaymentAuthorized` → `InventoryReserved`.
- `time_to_fulfillment_started`: `InventoryReserved` → `FulfillmentStarted`.
- `time_to_shipment_created`: `FulfillmentStarted` → `ShipmentCreated`.
- `time_to_delivered`: `ShipmentCreated` → `Delivered`.

These are business-milestone intervals and commonly include waits and retries. To measure pure execution latency, use technical timers and traces. When branches execute in parallel, never add the durations of two parallel steps to compute total E2E time.

### 16.2. Measuring Queues, Retries, and Saga Compensation

Monitor:

- Queue depth, oldest message age, consumer lag, retry attempts.
- Workflows entering `COMPENSATING` and workflows waiting past SLA.
- Compensation cost: refunds, reservation releases, manual support.
- Workflows requiring replay or reconciliation to recover.
- Duplicate messages delivered vs. actual duplicate **side effects**—these two numbers differ.
- Manual intervention rate and time to close cases.

A consumer processing 10,000 messages/minute does not prove 10,000 orders completed/minute: most of them could be retries or technical events.

## 17. Role-Specific Dashboards

Do not cram every metric onto one screen. Three views reinforce one another:

### 17.1. Product and Business Dashboard

- Total eligible checkout attempts, cohort completion/conversion rates.
- Completed order value per financial definitions.
- Payment success by payment method and channel.
- On-time delivery and customer-visible errors.
- Daily/weekly trends, release or cohort views; annotate campaigns and definition changes.
- Separate "pending/immature" from "failed."

### 17.2. Workflow Operations Dashboard

- Active workflows by state and age bucket.
- Stuck workflows and oldest age, grouped by region and service.
- Pending compensations, pending refunds, reconciliation mismatches.
- Start/finish throughput, queue lag, and event freshness.
- On-call owner and runbook per stuck category.
- Controlled drill-down link to individual workflow instances.

### 17.3. Technical Dashboard

- Request/error/latency/saturation per service.
- Span waterfalls and async event lineage.
- Producer/consumer errors, DLQs, retries, backpressure.
- Dependency latency and timeouts, circuit-breaker states.
- Running deployment/config revisions to correlate anomalies.
- Correlation between degraded business KPIs and technical errors.

Every dashboard should display time range, timezone, cohort/window, data freshness, sampling notes, data source, owner, and definition version. If a chart line reflects only 20 orders, display the sample count.

## 18. User-Impact-Driven Alerting

A good alert answers "who is affected, how badly, who responds, and what to check first?" Never fire alerts simply because an arbitrary metric crossed an arbitrary number.

Illustrative operational rules:

| Signal | Example Condition | Action |
|---|---|---|
| Workflows stuck after payment | Paid orders > 10m without inventory outcome, ≥ 20 orders | Page on-call; check event backlog and PSP state |
| Checkout reliability | Bad outcomes rising, burning error budget across multiple windows | Declare incident; evaluate release/region |
| Payment mismatch | Any confirmed duplicate charge or severe financial mismatch | Escalate to Payment/Finance per policy |
| Compensation backlog | `RefundPending` exceeding commitment | Open case and reconcile with PSP |
| Event freshness | P95 ingest lag past threshold | Investigate pipeline; mark dashboard stale |
| Conversion drop | Significant drop vs. baseline with sufficient sample size | Investigate cohort, channel, release, campaign |

Thresholds must reflect real traffic volume and behavior. A system handling 10 requests/day cannot use the same percentage rule as one handling 100,000 requests/minute. Use debouncing, rolling windows, seasonality awareness, minimum sample gates, and missing-data rules.

### 18.1. Runbook When Completion Rate Drops Suddenly

1. Confirm metrics are fresh, dashboards are not stale, and the denominator uses the right cohort.
2. Segment impact by region, channel, payment method, and app/config version.
3. Inspect workflow states and step failure reasons to find where orders drop off.
4. Check broker lag, representative traces, downstream errors, and recent rollbacks/canaries.
5. If funds were collected, reconcile payment intents before retrying to prevent double charges.
6. Choose mitigation: halt rollout, shed load, tune bounded retries, fix consumers, safely replay, or open manual cases.
7. Verify recovery using business outcomes and stuck backlogs—not only CPU and HTTP 2xx.
8. Post-incident, add tests, detectors, and refine metric definitions if they missed the real impact.

Never consider workflows healthy merely because a queue alert cleared after queues drained. Verify the backlogged workflows actually reached valid outcomes.

## 19. Poor Data Quality Produces Bad Decisions

Metric-skewing failure modes commonly arise at service and pipeline boundaries:

| Issue | Consequence | Control |
|---|---|---|
| Event redelivery | Double-counts completions/payments | Deduplicate by `event_id` at proper grain |
| Missing events from crashes | Drops orders or steps | Transactional outbox, CDC, or reconciliation |
| Late events | Historical reports shift | Event time + watermarks / recomputation |
| Clock skew | Negative or wrong durations | Time sync, anomaly checks, sequence numbers |
| Producer changed event meaning | Trends break after release | Schema/version and metric-definition governance |
| Join fan-out | Inflates order/revenue counts | Aggregate per workflow before joining |
| Unstandardized timezones | Misaligned day/week boundaries | UTC internally + explicit reporting timezone |
| Missing correlation IDs | Broken journey stitching | Propagation conventions and completeness checks |
| Trace sampling | Misses journeys if traces used for counts | Rely on durable events for totals |
| Stale dashboards | False alarms or missed incidents | Freshness SLI and "delayed data" indicator |

### 19.1. Data Quality SLIs

Monitor the measurement pipeline like any production system:

- **Completeness:** % of workflows having valid start, terminal, or state events on time.
- **Uniqueness:** % of non-duplicate event IDs post-ingestion.
- **Validity:** % of events passing schema, enum, and required-field checks.
- **Freshness:** `ingested_at - occurred_at` lag at P95/P99.
- **Consistency:** divergence between workflow projections and Order/Payment sources of truth.
- **Timeliness:** % of reports updated before committed deadlines.
- **Lineage:** traceability of which version/schema/producer generated the numbers.

Untrusted data must display quality warnings or pause high-risk automated decisions rather than silently guessing missing values.

## 20. Access Control, Privacy, and Observability Cost

Business metrics can touch customer, payment, and tenant information. Balance investigative power with privacy:

- Never put emails, phone numbers, card numbers, tokens, addresses, or personal IDs into metric labels.
- Include workflow IDs in access-controlled events, traces, and logs with defined retention and auditing—not on open public dashboards.
- Use aggregated dimensions like channel, region, currency, and payment method family; guard against re-identification in tiny groups.
- Enforce role-based access control on raw events and warehouses; mask/tokenize sensitive columns appropriately.
- Retain data only as long as business/legal rules require, with clear deletion and archival policies.
- High metric cardinality inflates time-series costs; logs and traces also need sampling and retention policies.
- For financial events, ensure reconciliation and audit trails rather than relying on sampled dashboards.
- For tenant analysis, run access-controlled warehouse queries or aggregate by tier instead of creating a metric label per tenant when tenant counts are huge.

## 21. End-to-End Calculation Example with Consistent Data

Suppose a cohort of **1,000 valid checkout attempts** has matured past its observation window, each with a unique workflow ID. After deduplicating events and reconciling the state machine:

| Milestone | Workflows | Meaning |
|---|---:|---|
| `CheckoutStarted` | 1,000 | Cohort size |
| `OrderPlaced` | 800 | 200 attempts did not place an order |
| `PaymentAuthorized` | 760 | 40 placed orders not authorized |
| `InventoryReserved` | 740 | 20 authorized orders failed stock reservation |
| `OrderCompleted` | 710 | 710 orders reached terminal success |
| Post-reservation failed/cancelled | 30 | 30 reserved orders did not complete |

Assume every workflow has reached a terminal state or been categorized accordingly. Counts above are **distinct `workflow_id`s**, not raw event counts. Then:

\[
\text{CheckoutConversion}=800/1000=80\%
\]

\[
\text{PaymentAuthorizationRate}\mid_{\text{OrderPlaced}}
=760/800=95\%
\]

\[
\text{InventoryReservationRate}\mid_{\text{PaymentAuthorized}}
=740/760\approx97.37\%
\]

\[
\text{OrderCompletionRate}\mid_{\text{CheckoutStarted}}
=710/1000=71\%
\]

\[
\text{CompletionAfterOrderPlaced}
=710/800=88.75\%
\]

Someone looking only at 95% Payment authorization might assume the system is nearly flawless, yet only **71%** of checkout attempts yield completed orders. That gap directs the team to examine pre-payment drop-offs, Inventory, Fulfillment, and post-reservation cancellations.

If 690 of the 710 completed orders were delivered before the deadline, **on-time among completed** is `690/710 ≈ 97.18%`. Reported across all reserved orders with an outcome, it is `690/740 ≈ 93.24%`; those two numbers use different denominators and must never be labeled simply "on-time rate."

### 21.1. What the Funnel Table Does Not Yet Tell You

- How many refunds/compensations followed the 20 inventory failures?
- Were the 30 post-reservation failures voluntary cancellations, delivery failures, or technical incidents?
- Were checkouts that never placed orders user abandonments or system errors?
- Do channels and regions share the same rates?
- What are P95 end-to-end duration and queue wait times?
- How many workflows needed manual intervention before eventually completing?

Add outcome reasons, compensation metrics, E2E duration, and cohort breakdowns to answer these rather than jumping to conclusions from a single percentage.

## 22. Applying This to Saga Workflows

A Saga coordinates multiple local transactions and compensating actions when a step fails. Metrics must track both **primary goal attainment** and **recovery capability**.

Example flow:

~~~text
OrderPlaced
 -> PaymentCaptured
 -> InventoryReserveFailed
 -> RefundRequested
 -> RefundSucceeded
 -> OrderCompensated
~~~

What to measure:

1. **Primary success:** did the order reach its defined completed state?
2. **Recovery success:** when the primary flow failed, did compensation finish on time?
3. **Recovery latency:** time from failure detection to completed compensation.
4. **Residual risk:** are there workflows where funds were captured yet goods were neither shipped nor refunded?
5. **Manual intervention:** which cases required humans, and how long did resolution take?
6. **Cost:** extra transactions, refund fees, compute resources, and support load.

A successfully compensated flow is a positive resilience signal, yet **it does not turn the failed transaction into a completed order**. Present both metrics side by side.

## 23. Working with External Systems and Human Steps

Not every outcome occurs within your organization's microservices. Payment Providers, shipping carriers, human reviewers, and confirming customers can be slow or deliver callbacks out of order. Practices:

- Store external correlation IDs and reconcile against internal workflow IDs.
- Distinguish when your service sent the command, when the partner received it, and when the partner confirmed it.
- Implement retry/callback deduplication and independent polling/reconciliation when callbacks are lost.
- Model explicit `WAITING_EXTERNAL` or `WAITING_HUMAN` states when meaningful to the business.
- Track partner-specific SLAs alongside overall customer commitments.
- Measure external failures separately while keeping ownership of guiding the workflow to a clear outcome for the customer.

For instance, delivery KPIs should not start only when Shipping Service emits `ShipmentCreated` if customer expectations begin at order placement. Both metrics can coexist: logistics transit time and customer order-to-delivery time.

## 24. Version Comparisons and Root-Cause Isolation

Attach app version, config revision, or deployment generation to metadata so behavior shifts can be correlated, while guarding against bias in analysis.

Example after releasing Order Service v2:

- Completion rate drops in APAC but holds steady in EU.
- Payment step rate is unchanged; Inventory reservation drops.
- `order.placed` queue lag and event schema validation failures rise.
- Version 2 emitted a new field; older Inventory consumers in APAC rejected the event.
- Fix the contract/consumer or roll back the release, then re-measure completion on a fresh cohort.

This follows a data-driven chain: **business KPI → step metric → technical symptom → deployment/version context**. Correlation with a release does not prove causality on its own; compare cohorts, case mix, traffic, and verify via intervention.

### 24.1. Avoiding Simpson's Paradox

System-wide conversion can drop merely because traffic shifted toward a lower-converting channel, even if each channel's conversion stayed flat. When comparing periods, stratify at least by:

- Channel: web, mobile, partner.
- Region and timezone.
- Payment method family.
- New vs. returning customer where legally permitted and available.
- Order value band and product category.
- App/config revision and rollout timing.
- Eligibility criteria for the denominator.

Do not slice so finely that buckets contain only a handful of events, creating noisy swings or privacy leaks.

## 25. Implementing a Metric Catalog in a Team

A practical sequence:

**Step 1 — Pick one journey.** E.g., `CheckoutStarted → OrderCompleted`. Diagram services, brokers, DBs, external callbacks, failure paths, and compensations.

**Step 2 — Lock down outcomes.** Specify exact criteria for success, failure, cancellation, pending, compensated, exclusions, and denominators.

**Step 3 — Define event contracts.** Include workflow ID, event ID, version, timestamps, producer, outcome, and causation. Assign ownership per event.

**Step 4 — Build projections and reconciliation.** Handle deduplication, state transitions, terminal semantics, late events, and reconciliation against sources of truth.

**Step 5 — Specify metrics.** Document formulas, cohorts, windows, dimensions, units, owners, SLOs, data sources, and freshness.

**Step 6 — Instrument and test.** Unit/integration test events, duplicates, replays, out-of-order arrivals, timeouts, compensations, rolling versions, and correlation IDs.

**Step 7 — Build dashboards and alerts.** Cover business, workflow operations, and technical layers with workflow drill-downs, action-oriented alerts, and runbooks.

**Step 8 — Operate.** Monitor data quality, schema changes, review KPIs when business rules evolve, reconcile regularly, and train on-call responders.

Organizational metrics should have a **metric owner**, **technical owner**, and **data steward** consulted before changing definitions. Changing a denominator changes the KPI's meaning—publish and version it like an API contract.

## 26. Common Anti-Patterns

1. **Measuring only HTTP 200 per service.** Accepting a request does not mean the workflow finished; measure terminal outcomes.
2. **Counting raw event messages instead of business instances.** Retries and redeliveries inflate totals; deduplicate at the right grain (event/attempt/workflow).
3. **Dividing today's completions by today's starts.** Those are mismatched cohorts; use consistent start cohorts or event windows.
4. **Omitting pending states.** In-flight workflows get mislabeled as failed or vanish entirely.
5. **Instrumenting only the happy path.** Ignoring declines, timeouts, compensations, and manual steps hides real failures.
6. **Counting revenue from in-memory counters.** Restarts and sampling break accuracy; reconcile against financial records.
7. **Using `trace_id` as the sole business key.** Async and long-lived workflows span multiple traces; use a durable `workflow_id`.
8. **Putting `order_id` or `user_id` into Prometheus labels.** Drives high cardinality, security risk, and cost.
9. **Omission of data freshness indicators.** Delayed pipelines get mistaken for business crashes.
10. **Lumping legitimate declines with infrastructure errors.** Separate business outcomes from system reliability.
11. **Ignoring compensation tracking.** Lost orders awaiting refunds never show up on primary success charts.
12. **Changing metric semantics across releases without versioning.** Historical trends become incomparable; enforce contracts and annotations.
13. **Alerting on percentages under low traffic.** One failure out of two orders is 50%; enforce sample minimums and rolling windows.
14. **Looking only at average latency.** Long-stuck workflows disappear; track tail latency, age buckets, and stuck counts.
15. **Skipping post-rollback workflow checks.** APIs may recover while thousands of backlogged workflows remain; monitor through terminal outcomes.
16. **Prettifying numbers by dropping hard cases.** Keep denominators transparent and report exclusions separately.

## 27. Practice Exercises

### Exercise A — Designing Metrics for Checkout

A customer visits checkout, creates an order, authorizes payment, reserves inventory, and receives confirmation. Draw a state machine covering success, payment declined, inventory failed, cancelled, and pending. Create a catalog of at least six metrics with formulas, denominators, owners, and sources of truth.

**Hint:** Include checkout-start cohort completion rate, payment authorization over eligible intents, stuck paid orders, and compensation completion. Explain how `202 Accepted` and `200 OK` differ from business success.

### Exercise B — Computing a Funnel from Data

A cohort has 2,000 `CheckoutStarted`, 1,500 `OrderPlaced`, 1,425 `PaymentAuthorized`, 1,360 `InventoryReserved`, 1,300 `OrderCompleted`, and 60 post-reservation cancellations/failures. Compute step-by-step and end-to-end conversion rates, and specify which reason codes to inspect for the 75 placed orders that were not authorized.

**Hint:** Count distinct `workflow_id`s; every ratio must state its denominator and window.

### Exercise C — Handling Replays

A consumer receives `OrderCompleted(event_id=E1, workflow_id=W1)` three times. Later it receives `OrderCompleted(event_id=E2, workflow_id=W1)` because the producer re-emitted with a new ID. State the `event_id` deduplication rule, how to guarantee a single terminal outcome per `workflow_id`, and how to audit anomalous records.

### Exercise D — Latency and Stuck Work

Order waits 200 ms on Payment, 150 ms on Inventory, 20 minutes in the Fulfillment queue, and 2 minutes for Shipping label creation. Per-API P95 latencies are tiny. Explain why overall user experience is still poor and which metrics are needed for queue age, step duration, workflow state, and deadlines.

### Exercise E — Post-Release Regression

After deploying event schema v3, completion rate drops 8% while Order API 2xx remains steady. Outline a procedure to check freshness, cohorts, consumer schema errors, DLQs, lag, effective versions, and replay; state safe conditions for rolling back.

## 28. Production Checklist

- [ ] Clear definitions exist for workflow start, terminal success, failure, cancelled, compensated, and pending.
- [ ] Key events carry durable `workflow_id`, `event_id`, `event_version`, `occurred_at`, and `producer`.
- [ ] Metric catalog specifies numerators/denominators, cohorts/windows, units, exclusions, and owners.
- [ ] Business outcomes, workflow health, and technical health are separated with drill-down paths across layers.
- [ ] Retries, duplicates, timeouts, external callbacks, manual steps, and compensations are all measured.
- [ ] Event pipelines are idempotent with explicit late-arrival policies, watermarks, or reconciliation.
- [ ] Sources of truth exist for terminal states and financials; sampled traces/counters are never used for financial settlement.
- [ ] E2E latency, state age, stuck workflows, completion, and error reasons are tracked—not just HTTP latency.
- [ ] SLIs/SLOs track user impact with defined observation windows and trustworthy data.
- [ ] Alerts define thresholds, minimum samples, owners, runbooks, and concrete next actions.
- [ ] No PII or dynamic IDs appear in metric labels; access to events, traces, and dashboards is restricted.
- [ ] Event contracts and metric definitions are versioned; release/config revisions and data freshness are visible.
- [ ] Separate dashboards exist for business, workflow operations, and technical teams; pending/censored cases are clearly displayed.
- [ ] Tests cover duplicates, out-of-order arrivals, missing events, reconciliation, and version changes.
- [ ] After incidents or rollbacks, recovery verifies backlog drain and terminal outcomes—not just green service health checks.

## 29. Key Takeaways

A cross-service workflow is truly healthy only when **users receive the right outcome on time, and the system cleanly resolves failures and unfinished work**. To measure that, start from outcomes and denominators, propagate a `workflow_id` across every step, emit contract-governed events, maintain durable state projections, handle retries and late arrivals, and link business metrics to traces and technical indicators.

When a KPI shifts, the useful question is not merely "Which service is red?", but: **which workflows are affected, in which state, how many users or orders are impacted, what caused it, and how do we verify recovery through real business outcomes?**

# Dependency-Graph Incident Diagnosis in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Operations and SLO.
>
> **Lesson:** When users encounter errors, a system may comprise dozens or hundreds of microservices. A **dependency graph** shows which services call which, where critical data and resources flow, and which business journeys can be impacted by a failure at a node or edge. Combining the graph with **SLIs/SLOs, the Four Golden Signals, distributed traces, logs, deployment events, and operational knowledge** shifts diagnosis from "what is broken?" to "what triggered the incident, why did it propagate, how do we mitigate impact, and what proves recovery?".

## 1. Learning Objectives

After this lesson, you will be able to:

1. Represent microservices, databases, brokers, caches, external providers, and the API Gateway as nodes and edges with clear **dependency direction**.
2. Distinguish **upstream/downstream**, required/optional dependencies, sync/async calls, runtime dependencies, and deployment/config dependencies.
3. Read the graph alongside SLOs, traffic, error rates, p95/p99 latency, and saturation to narrow an incident from user journeys to likely dependencies.
4. Separate **where an error is observed** from its **root cause**; avoid claiming causation simply because two charts move together.
5. Use trace IDs, span hierarchies, status/outcomes, logs, and deployment events to verify the causal chain of a request or asynchronous workflow.
6. Build, update, and assign confidence levels to a dependency graph from tracing, service discovery, deployment configs, and infrastructure telemetry.
7. Analyze failure patterns such as downstream timeouts, retry amplification, connection pool exhaustion, queue lag, split-brain, and shared infrastructure failures.
8. Design dependency-graph-driven dashboards, alert routing, runbooks, and incident drills with evidence-based conclusions.
9. Recognize limits of auto-generated service maps: trace sampling, missing instrumentation, hidden edges, async causality, version/config drift, and incomplete data.

Service names, queries, data, and configs below are purely illustrative. For real systems, rely on your actual observability stack, library versions, SLO policies, and communication protocols.

## 2. Problem: A Failure at the End of the Chain Surfaces at the Front

Consider an order system:

~~~text
Web / Mobile
    │
    ▼
API Gateway
    │
    ▼
Order Service
    ├──► Inventory Service ──► Inventory Database
    │
    ├──► Payment Service ────► Payment Provider
    │
    ├──► Order Database
    │
    └──► Event Broker ──► Notification Worker ──► Email Provider
~~~

Users report: "Payment keeps spinning forever." The Gateway dashboard shows `POST /checkout` p99 jumping to 12 seconds. Order logs show requests timing out. Yet that **does not prove Order is the root cause**:

- Payment Provider may be responding slowly, causing Payment Service to hold HTTP connections.
- Payment Service may have an undersized connection pool.
- Inventory Database may be locked, slowing inventory reservation.
- Gateway may be retrying Order, multiplying load several times over.
- A newly deployed timeout config may cause every call to wait too long.
- IdP/JWKS or DNS may be failing across multiple services simultaneously.

Blindly restarting Order based on the visible symptom can drop more in-flight requests, amplify retries, and prolong the outage.

**Graph-based diagnosis:** start from the impacted business journey, follow the dependencies actually on the request or event path, locate the earliest point where behavior deviates from baseline, and verify with independent evidence before acting.

## 3. Defining a Dependency Graph

A dependency graph can be denoted:

\[
G=(V,E)
\]

Where:

- **V (vertices/nodes):** components such as Gateway, Order, Payment, Postgres, Kafka, Redis, IAM, and third-party APIs.
- **E (edges):** dependencies or calls, e.g., Order calls Payment over HTTP, Payment writes DB, Notification consumes Kafka.
- **Edge direction:** in this lesson `A → B` means **A depends on or calls B**. Thus B is **downstream** of A, and A is **upstream** of B.
- **Edge attributes:** protocol, operation, criticality, timeout, retry policy, failure semantics, region/AZ, traffic/error/latency, and evidence confidence.
- **Node attributes:** owner, environment, version, SLO, saturation, deploy/config, health status, data dependencies.

Example:

~~~text
Checkout Journey
        │
        ▼
Gateway ──HTTP──► Order ──HTTP──► Payment ──HTTP──► Provider
                      │
                      ├─SQL────► Order DB
                      │
                      └─HTTP───► Inventory ──SQL──► Inventory DB
~~~

A critical question:

> If Payment Provider fails, **which upstream nodes can be impacted**, and which user journeys actually depend on Provider along a mandatory branch?

Trace nodes that have paths to Provider (reverse reachability), then factor in fallbacks, caching, feature flags, routing, and criticality. **Having a dependency edge does not mean every request fails when downstream breaks.**

### 3.1. Dependency Graph vs. Call Graph and Architecture Diagram

| Representation | Subject | Purpose |
| --- | --- | --- |
| Architecture diagram | Intended module/service boundaries and infra components | Understand designed structure |
| Runtime service map | Observed service/endpoint calls | See live interactions within a data window |
| Distributed trace graph | Spans and parent/child/link relations per execution | Inspect path, timing, and errors of a specific request |
| Static call graph | Functions/classes/modules calling each other in code | Analyze code control flow |
| Operational dependency graph | Nodes/edges with criticality, SLOs, topology, and evidence | Analyze blast radius, root causes, and response priorities |
| CMDB/service catalog | Ownership, resources, versions, contacts, docs | Look up accountability and runbooks |

An architecture diagram may show edges "by design" that carried zero traffic today. A runtime map may omit a dependency invoked only nightly or during fallback. Reliable operations require **combining multiple sources** and tracking data freshness.

### 3.2. Distinguishing Edge Types

- **Synchronous request:** Order calls Payment and waits for a response. Downstream failures directly affect request latency/availability.
- **Asynchronous message:** Order emits an event; Notification processes it later. The initial HTTP request may return 202 successfully while notifications are delayed.
- **Data dependency:** service reads/writes a DB, object storage, or cache. Failures are not necessarily HTTP 5xx.
- **Control/config dependency:** DNS, secrets manager, IAM, certificates, service discovery. May surface only during startup, token refresh, or key rotation.
- **Scheduled/batch dependency:** nightly jobs; relationships absent from peak-hour traces.
- **Fallback dependency:** cache/alternate provider invoked only when the primary path fails.
- **Deployment/build dependency:** services sharing a release, base image, or feature flag; a config bug can hit multiple nodes simultaneously with no runtime call between them.

## 4. Edge Direction and Upstream/Downstream Analysis

With the convention `A → B` meaning "A calls/depends on B":

~~~text
Gateway → Order → Payment → External Provider
                ↘ Inventory → Inventory DB
~~~

When **Payment** fails:

- **Downstream from Payment:** External Provider; components Payment needs to complete its work.
- **Upstream to Payment:** Order, Gateway, and the checkout user journey; indirectly impacted.
- **Sibling dependency:** Inventory; not necessarily broken, yet may receive extra load if Order retries entire requests.

Finding the fault source differs from sizing blast radius:

- **Root-cause candidates:** follow dependency direction from symptomatic nodes toward anomalous edges/dependencies.
- **Blast radius:** from a suspected failing node, traverse **reverse edges** to find upstream consumers and dependent user journeys.
- **Recovery verification:** check both the source node and upstream journeys, not merely whether the fixed node reports `up=1`.

A common mistake: seeing all upstream nodes return 5xx and concluding "every service failed independently." A single shared database or Provider can trigger cascading errors.

## 5. Graphs Are Not Just Services: Include Shared Resources

Example:

~~~text
                ┌──► Catalog Service ──┐
Gateway ────────┤                      ├──► Shared Redis
                └──► Order Service ────┘
                           │
                           └────────────► Shared PostgreSQL
~~~

When Redis fails, both Catalog and Order spike in latency. If a service map only tracks HTTP edges, the shared cause disappears because Redis is not instrumented as an HTTP service.

Represent additional node types:

- Database clusters / writers / replicas.
- Cache clusters and keyspaces/tenants where operationally meaningful.
- Brokers/topics/queues/consumer groups.
- External providers/APIs/quotas.
- DNS, IdP, Secrets Manager, certificate authorities.
- Network zones, regions, node groups, or ingress.
- Object storage, blobs/containers, and CDNs.
- Shared libraries/config releases/feature flags when analyzing correlated changes.

You do not need to model every file and function. Keep granularity sufficient for operational decisions without exceeding metadata maintenance capacity.

## 6. Required, Optional, and Degradable Dependencies

Edges should carry criticality per **operation**, not only per service:

| Relationship | Operation | Role | If Downstream Fails |
| --- | --- | --- | --- |
| Checkout → Payment | authorize payment | Required | Checkout cannot confirm payment |
| Checkout → Inventory | reserve items | Required | Cannot confirm stock reservation |
| Checkout → Recommendation | related items | Optional | Omit recommendations if contract allows |
| Catalog → Redis | load cached product | Cache/fallback | Can read DB, though latency increases |
| Order → Notification Broker | publish OrderCreated | Event durability dependency | Can buffer via outbox to publish later |
| Profile → Avatar CDN | load image | Optional | Fallback placeholder image when CDN fails |

**Do not equate "required" with "no fallback."** A business workflow may return `PENDING` instead of `SUCCESS` while a dependency is unreachable; this preserves correctness while changing the user-facing SLI.

Graph metadata can capture:

~~~yaml
edge:
  caller: order-service
  callee: payment-service
  operation: authorize
  protocol: HTTP
  criticality: required
  timeoutBudgetMs: 1200
  retryPolicy: bounded-idempotent
  fallback: none
  owner: payments-team
  confidence: observed-and-declared
~~~

Keep this metadata updated as live policies change; stale static docs easily mislead diagnosis.

## 7. Starting from User Journeys and SLOs

Incidents typically surface through user symptoms:

- Customers cannot check out.
- Duplicate orders are created.
- Catalog pages load slowly.
- Confirmation emails arrive late.
- System returns 200 with wrong data.
- System returns 429 due to insufficient capacity.

SLOs must describe what customers consider good, not merely process health.

Example:

> Over 30 days, at least 99.9% of valid checkout requests complete successfully per business contract within 2 seconds.

An illustrative SLI:

\[
SLI_{checkout}=\frac{\#\{eligible\ checkout\ requests\ completed\ correctly\ in\ 2s\}}{\#\{eligible\ checkout\ requests\}}
\]

When the SLI drops, start diagnosing at the checkout measurement boundary (Gateway or business operation), then locate the slow or failing span/edge in the graph. If `Payment 5xx` occurs yet checkout falls back validly and the SLI stays healthy, investigation priority differs.

### 7.1. Never Substitute Health Endpoints for Business SLIs

`/health` returning 200 only indicates a component's local check passed. It does not prove Payment was called successfully or customers received accurate outcomes.

### 7.2. Error-Budget Analysis

With a 99.9% SLO, the bad-request budget is 0.1%. If over a 5-minute window the bad ratio hits 2%, the **illustrative burn rate** is:

\[
BurnRate = \frac{2\%}{0.1\%}=20
\]

Burn rate helps size urgency. Do not convert request-based error ratios directly into downtime minutes; units follow the SLO definition. Under low traffic, pair percentages with actual request counts, duration, and telemetry completeness.

## 8. Four Signals on Every Node and Edge

Graphs become diagnostic tools when paired with telemetry:

| Signal | On Node | On Edge A → B | Question |
| --- | --- | --- | --- |
| **Traffic** | Inbound RPS/messages/s | Outbound attempt rate, operation mix | Is there a burst or retry amplification? |
| **Errors** | 5xx/business bad events | Timeouts, 429s, response statuses, transport errors | Where do errors originate vs. merely propagate? |
| **Latency** | p50/p95/p99 server duration | Client duration, queueing, connection acquire | On which path is time spent? |
| **Saturation** | CPU, memory, in-flight, thread pools | Client pools, DB pools, queue depth/age | Which resource is nearing exhaustion? |

Add **change events**: deployments, configs, feature flags, secret rotations, network policies, database migrations, autoscaling.

### 8.1. Node Latency Differs from Edge Latency

Order takes 2 seconds, spending 1.8 seconds waiting on Payment. Order's CPU may be low. Looking only at Order server latency blames Order; looking only at CPU suggests Order is idle. Edge client duration and traces reveal that waiting on Payment dominates.

### 8.2. User Request Counts Differ from Downstream Attempts

One checkout may trigger one `Gateway→Order` request yet three `Order→Payment` calls due to retries. Looking at outbound RPS, the graph may show Payment traffic at 3× client traffic. That signals amplification to investigate, not necessarily a bot attack on Payment.

### 8.3. Percentiles Must Be Measured at the Right Boundary

Never add the p95s of Order, Payment, and Inventory to get checkout p95. Percentiles characterize distributions and do not add linearly. Measure checkout p95 at the Gateway/business boundary; inspect traces of slow requests to see component contributions.

## 9. Distributed Tracing: Per-Request Evidence

A trace shows the execution path and timing of a single request:

~~~text
traceId=abc123
Gateway POST /checkout                 2200 ms
└── Order POST /checkout               2150 ms
    ├── Inventory POST /reserve          85 ms
    ├── Payment POST /authorize        1800 ms
    │   └── PaymentProvider HTTP       1750 ms
    └── OrderDB INSERT                   30 ms
~~~

From this trace, **PaymentProvider HTTP** is a diagnostic candidate because it dominates duration. You cannot yet conclude Provider is the root cause if the wait actually occurred in Payment's connection pool or DNS lookup. Inspect child spans/metrics for client pools, networking, and statuses to separate them.

### 9.1. Useful Trace Attributes

- Trace ID, span ID, parent span ID.
- Service name, operation/route template, span kind (`CLIENT`/`SERVER`/`PRODUCER`/`CONSUMER`).
- Start/end timestamps, duration, error/status category.
- Target peer/service, protocol, status code, timeout/retry attempt where instrumented.
- Deployment version, environment, region/AZ in resource attributes.
- Business IDs or idempotency references in access-controlled logs if genuinely needed.

Never attach raw `Authorization` headers, access tokens, passwords, or full PII-bearing payloads to span attributes. Never turn request IDs or user IDs into high-cardinality metric labels.

### 9.2. Context Propagation

To connect spans across Gateway, Order, Payment, and Provider, calls must propagate context via HTTP/gRPC headers or message metadata using a controlled mechanism (e.g., W3C Trace Context).

If a service fails to propagate trace context, the graph breaks:

~~~text
Trace A: Gateway → Order
Trace B: Payment → Provider   (relationship lost)
~~~

Do not infer Payment is unrelated; instrumentation may simply be missing. Use HTTP client metrics, service discovery, log correlation, or configs to fill the gap.

### 9.3. Sampling Is a Blind Spot

Trace sampling cuts storage costs yet can drop rare errors or retain only partial spans. Runtime dependency graphs auto-built from traces may miss infrequent edges.

Never derive RPS/error ratios directly from sampled traces without proper sampling adjustments. Aggregated counters and histograms across all traffic are far more reliable for SLIs.

### 9.4. Asynchronous Span Links

With message brokers, producers and consumers may not sit in a single direct parent/child tree. An event may be processed minutes later, fan out to multiple consumers, or retry.

Capture:

- Stable operation/event IDs.
- Producer/consumer spans or span links as supported by the stack.
- Enqueue timestamp, dequeue timestamp, processing duration.
- Delivery count, retries/ack/DLQ.
- Correlation between user request and business operation.

Never treat an initial HTTP 202 acceptance as completion of the whole workflow.

## 10. Collecting and Maintaining the Dependency Graph

No single source is perfect. A sound graph merges multiple sources:

### 10.1. From OpenTelemetry Traces

Instrument inbound/outbound calls to extract `(caller, callee, operation)` tuples alongside latency, status, and frequency. This is valuable for **active runtime relationships** within the observation window.

**Limitation:** sees only traced requests; may miss async paths, DBs, external sources, or cold/fallback paths.

### 10.2. From Service Discovery and Orchestrators

Kubernetes Services, EndpointSlices, ingress routes, mesh configs, DNS names, and deployment manifests show **possible routing paths**.

**Limitation:** an existing route does not prove the app actively uses it; a Service may receive zero traffic or have non-Ready endpoints.

### 10.3. From Code and Configuration

HTTP client base URLs, gRPC stubs, environment variables, topic subscriptions, DB connection strings, scheduled jobs, and declared dependency files.

**Limitation:** may reflect dormant configs, disabled feature flags, or dependencies used only in specific versions.

### 10.4. From Service Catalog and Owners

CMDB/service catalogs record team ownership, criticality, contacts, runbooks, SLOs, and environments. Used to contact the right team and assess impact severity.

**Limitation:** governance metadata goes stale; integrate updates with deploys or owner reviews.

### 10.5. Tracking Timestamps and Confidence

An edge can carry metadata:

~~~json
{
  "caller": "order-service",
  "callee": "payment-service",
  "operation": "authorize",
  "protocol": "http",
  "evidence": ["trace", "http-client-metric", "config"],
  "firstSeen": "2026-11-10T10:00:00Z",
  "lastSeen": "2026-11-12T02:00:00Z",
  "environment": "production",
  "confidence": "high"
}
~~~

An edge last seen two months ago should not be treated identically to one observed during the current incident. Yet do not prune rare edges just because no trace hit them in 24 hours; they may be fallback or scheduled paths.

### 10.6. Versions and Environments

Filter graphs by production/staging, region, service version, or feature flag where data allows. If Order V1 calls Inventory directly while V2 routes through an Aggregator, a version-mixed graph leads to wrong conclusions during an incident.

## 11. Modeling an Operational Node/Edge

A node should capture:

~~~yaml
node:
  id: payment-service
  kind: application
  environment: production
  owner: payments-team
  region: region-a
  runbook: payments-incident-playbook
  criticalJourneys:
    - checkout
  metrics:
    - inbound_rps
    - failure_ratio
    - p95_latency
    - active_connections
  recentChange:
    version: "2.4.1"
    deployedAt: "2026-11-12T01:40:00Z"
~~~

An edge should capture:

~~~yaml
edge:
  from: payment-service
  to: external-provider
  operation: authorize
  criticality: required
  protocol: HTTPS
  timeoutMs: 1500
  maxRetries: 1
  requestRate: "observed-at-runtime"
  errorRatio: "observed-at-runtime"
  latencyP95: "observed-at-runtime"
  upstreamImpact:
    - checkout
~~~

Dynamic telemetry fields must be queried live from metrics/traces for the investigation window, never frozen as static numbers in YAML.

## 12. Diagnostic Workflow from SLO to Hypothesis

A pragmatic workflow consists of phases:

### Phase 1 — Confirm Symptom and Scope

Answer:

- Which journey is failing? `POST /checkout`, catalog, or notifications?
- When did it start? Does it affect a whole region or one tenant/zone/version?
- How many requests fail, and how much did p95/p99 climb?
- What are the error-budget burn rate and business impact?
- Is any telemetry missing? Are scrapes/traces/logs dropped?

Never open the graph first and chase random red nodes; start from **user impact**.

### Phase 2 — Anchor Symptoms on Corresponding Nodes/Edges

Start at boundaries like Gateway→Order, selecting affected request routes or business operations. Overlay them onto the graph and separate:

- Traffic surge?
- Error spike?
- Latency spike?
- Saturation spike?
- Recent deployment/config change?

Contrast against healthy journeys to narrow the search space.

### Phase 3 — Walk Down the Directed Graph

Follow edges **from caller to callee**, prioritizing edges that:

1. Lie on the critical path of the failing user journey.
2. Shifted in errors/latency prior to or concurrently with the symptom.
3. Show in-flight, queue, pool, or dependency bottlenecks.
4. Carry enough request volume to explain the impact.
5. Have supporting trace/log evidence close to incident onset.

If Order p99 climbs while the Payment edge stays healthy and Inventory p99 spikes sharply, pivot investigation to Inventory and its DB. Do not inspect all 100 services with equal priority.

### Phase 4 — Separate Fault Sources from Error Propagators

An upstream node may merely propagate downstream errors:

~~~text
Provider returns 503
    ↓
Payment returns 503
    ↓
Order returns 502
    ↓
Gateway returns 502
~~~

On the graph, all four nodes show errors. Yet **Provider** is a candidate origin of the error chain; Payment, Order, and Gateway are reacting per contract (possibly worsened by bad retry policies).

If Payment deployed a broken timeout config just before onset, the root cause may lie in Payment even while Provider is healthy. Inspect deployment/config changes to differentiate.

### Phase 5 — Verify Hypotheses

For each candidate, gather evidence:

- Per-edge metrics: timeouts/5xx/client duration.
- Traces from both failing and successful requests in the same window.
- Logs carrying correlation IDs, error classes, and dependency metadata.
- Database/broker/infra events or provider status.
- Recent deployments, feature flags, secret rotations.
- Controlled synthetic requests or safe probes.

Act on sufficiently supported links; during severe outages, apply safe mitigations before waiting for final root-cause proof.

### Phase 6 — Mitigate Impact and Recover

Options include:

- Rolling back a canary/new config.
- Shifting traffic away from a failing zone/replica.
- Capping retries and concurrency.
- Rate limiting/load shedding to protect downstream.
- Engaging valid fallback/degraded modes.
- Restoring DB/broker/identity dependencies.
- Adding capacity if the bottleneck is truly capacity and downstream can absorb it.

Post-intervention, **verify user-facing SLIs**, not merely one metric on the origin node.

### Phase 7 — Document and Update the Graph

Record the incident timeline, evidence, ruled-out hypotheses, final root cause, propagation path, blast radius, preventive recommendations, and owners.

Update the graph as well if hidden dependencies or undocumented fallback policies were discovered.

## 13. Ranking Fault Candidates

In large graphs, nodes must be prioritized. A **triage-aid score** can guide inspection without claiming automated root-cause certainty:

~~~text
candidate_score(v) =
    w1 × anomaly_strength(v)
  + w2 × temporal_precedence(v)
  + w3 × critical_path_relevance(v)
  + w4 × downstream_to_upstream_consistency(v)
  + w5 × recent_change_relevance(v)
  − w6 × telemetry_uncertainty(v)
~~~

Meaning:

- **Anomaly strength:** how far node/edge errors, latency, or saturation deviate from baseline.
- **Temporal precedence:** whether the shift preceded upstream symptoms, within clock-skew/metric-lag bounds.
- **Critical path relevance:** whether the node actually serves the failing journey.
- **Propagation consistency:** whether downstream failure explains upstream failures per contract.
- **Recent change:** deployments, configs, or infra shifts near onset.
- **Uncertainty:** sampled data, missing instrumentation, insufficient request counts, or stale graph.

Weights must be calibrated against operational data and human judgment. A high score does not prove causality. Never blame a deploy near an outage without corroborating evidence.

### 13.1. The Deepest Red Node Is Not Always the Root Cause

A DB can saturate because Gateway unleashed a retry storm after a misconfigured timeout. The DB shows the highest saturation, yet **fixing timeouts/retries at Gateway** addresses the initiating change.

Distinguish:

- **Trigger:** change or event that kicked off the chain.
- **Root cause:** underlying systemic flaw allowing the incident to occur or spread.
- **Contributing factors:** unbounded retries, shared pools, missing backpressure, low headroom.
- **Symptom:** manifestation at a service/user journey.
- **Mitigation:** immediate impact reduction, which may not fully resolve the root cause.

## 14. Failure Pattern A: Slow Payment Provider Raises Checkout Latency

### 14.1. Graph

~~~text
Gateway → Order ──► Inventory ──► Inventory DB
               └──► Payment ───► External Provider
~~~

### 14.2. Signals

| Location | Observation |
| --- | --- |
| Gateway checkout | p95 rises from 500 ms to 2.4 s |
| Order inbound | RPS steady, in-flight climbs |
| Order→Inventory | p95 stays 80 ms, low errors |
| Order→Payment | p95 rises from 250 ms to 1.9 s |
| Payment→Provider | p95 1.8 s, timeouts rising |
| Payment CPU | Low or normal |
| Payment client pool | Pending connections rising |

### 14.3. Hypotheses

Provider may be responding slowly; alternatively, Payment may lack connections, with wait time occurring **before** requests even leave for the provider. Inspect traces with connection acquisition, DNS, TLS, and HTTP wait spans if instrumented.

### 14.4. Actions

- Inspect provider status and edge errors.
- Compare upstream/downstream latencies and client pool pending counts.
- Curb retry amplification; enforce contractual timeouts and circuit breakers/bulkheads.
- If provider is slow, switch to a backup provider or return pending/fallback **only if the contract supports it**.
- Watch the checkout SLI, not just Payment p95.

**Mistake:** scaling Order 5× merely because Order latency rose; Payment/Provider is where time is spent.

## 15. Failure Pattern B: Slow Database Breaks Multiple Services Simultaneously

### 15.1. Graph

~~~text
Catalog Service ──► Shared PostgreSQL
Order Service ─────► Shared PostgreSQL
Profile Service ───► Shared PostgreSQL
~~~

Catalog, Order, and Profile spike in p99 simultaneously. Looking only at the application graph, they share no edges. The shared DB node explains the correlation.

### 15.2. Indicators

- DB active/pending connections climb.
- Slow queries or lock waits climb.
- Transaction durations lengthen.
- App CPUs may stay low while threads block waiting.
- Connections climb after HPA scale-up or deployment.
- A new query or migration holds locks.

### 15.3. Verification

- Inspect DB server metrics, queries, locks, and connection pools.
- Correlate deployment, traffic, HPA, and migration timelines.
- Identify the bottleneck query/top transaction rather than assuming "DB is too weak."
- Use SQL trace spans to map impacted journeys.

### 15.4. Mitigation

Depending on cause: roll back query/config, cap concurrency, trim pool sizes, tune indexes/locking, add valid caching, scale the database, or split workloads. **Adding app replicas can worsen DB load.**

## 16. Failure Pattern C: Retry Storm Cascading from Gateway Downstream

### 16.1. Scenario

Gateway receives 1,000 RPS from clients. A config change makes it retry slow requests to Order twice. Order also retries Payment. Downstream requests multiply many times even while user traffic holds steady.

~~~text
Client 1000 RPS
    │
    ▼
Gateway retries
    │  up to 3000 Order attempts
    ▼
Order retries Payment
    │  potentially > 3000 Payment attempts
    ▼
Payment / Provider
~~~

Do not treat these numbers as exact predictions: actual attempts depend on error rates, deadlines, circuit state, and per-layer policies.

### 16.2. Key Signals

- Offered RPS at Gateway **did not rise**.
- Outbound `Gateway→Order` attempts jumped.
- Payment attempt rate grew faster than Order business operation rate.
- CPU/DB pools, in-flight counts, and timeouts climb.
- Multiple attempts share the same operation ID or idempotency key.

### 16.3. Root Cause and Contributing Factors

An initial slow dependency may be the trigger; unbudgeted retries are the amplifier. Distinguish "Provider degraded" from "Gateway and Order turned a minor slowdown into massive load."

### 16.4. Actions

Bound retries by deadline and idempotency, add exponential backoff/jitter, apply circuit breakers/bulkheads, rate limiting, and load shedding. For mutating operations, never blindly retry after timeouts when outcome is unknown; rely on idempotency and reconciliation.

## 17. Failure Pattern D: Queue Slowdown While API Keeps Returning 202

### 17.1. Asynchronous Graph

~~~text
Order API → Order DB
         └→ Event Broker → Billing Worker → Payment Provider
                         └→ Email Worker → Mail Provider
~~~

Gateway returns 202 fast with near-zero 5xx. Yet invoices fail to send or payment reconciliation lags behind.

### 17.2. Signals

- Producer publish rate and broker acceptance.
- Consumer processed success rate.
- Consumer lag, queue depth, oldest message age.
- Retry/DLQ rates.
- Processing duration and external provider latency.
- Event ID/operation ID linking initial request to completion.

### 17.3. Graph Analysis

From the "receive invoice within 60 seconds" journey, trace `Order→Broker→Billing Worker`. The SLI must measure **enqueue-to-completion**, not merely HTTP 202 latency.

If queue depth grows while consumer count stays flat, scaling workers may help. However, if Payment Provider is returning 429s, scaling workers can worsen overload. Inspect downstream dependencies before increasing concurrency.

### 17.4. Eventual Consistency Pitfall

A request writes to the DB and returns 202 while a consumer processes it asynchronously. A read-after-write check may observe stale state for a valid interval. Use explicit `PENDING`/`COMPLETED` states, deadlines, and dedicated SLIs rather than labeling every delay an instant error.

## 18. Failure Pattern E: Identity/JWKS Outage

### 18.1. Hidden Graph

~~~text
Gateway ──► Identity Provider / JWKS
Order ─────► Identity Provider / JWKS (on certain verification paths)
Admin ─────► Identity Provider / JWKS
~~~

If key rotation or audience config breaks, multiple services return 401/403 simultaneously while CPU and DB stay normal.

### 18.2. Investigation

- Verified token issuer, audience, and key ID.
- JWKS endpoint reachability, cache expiry, and key rollover.
- Deployment/config/secret changes.
- Authn/authz error classes by version/region.
- Differences between newly issued tokens and existing sessions/tokens.

Never disable signature verification or switch authn to fail-open to "restore availability." Mitigations must preserve identity security; roll back bad trust configs or restore IdP/JWKS per runbook.

### 18.3. Why Trace-Derived Graphs Miss This

JWTs can be verified **offline** using cached JWKS; normal requests do not call the IdP. When the cache expires, the dormant dependency activates and triggers an outage. A graph built solely from 5 minutes of healthy traces misses this edge. Supplement with declared/config dependencies and failure-path testing.

## 19. Failure Pattern F: Deployment Causing Correlated Failures

### 19.1. Scenario

A shared base library is upgraded across three services. All three begin failing minutes after deployment. On the runtime graph they have no call edges between them, yet they share a **code/config dependency**.

### 19.2. Bringing the Change Graph into Diagnosis

~~~text
Shared library version X
    ├──► Gateway version 4
    ├──► Order version 9
    └──► Payment version 3
~~~

Or:

~~~text
Feature flag checkout-strict-mode
    ├──► Order
    └──► Payment
~~~

When multiple nodes shift around the same time, check release manifests, config repos, flag rollouts, and secret rotations. Do not default to blaming the database just because several services show shifting DB metrics simultaneously.

### 19.3. Beware Post Hoc Fallacy

"Failure happened after a deploy" is a prioritization cue, not absolute proof. Confirm via canary versus control comparison, controlled rollback, traces/error types, and reproduction.

## 20. Failure Pattern G: Availability-Zone Outage

### 20.1. Topology Graph

~~~text
Region
├── AZ-A ── Order A, Payment A, DB writer
├── AZ-B ── Order B, Payment B, DB standby
└── AZ-C ── Order C, Payment C, DB standby
~~~

Losing AZ-A leaves multiple services NotReady and forces database failover. If the graph only holds service-level nodes, total RPS may dip without revealing where failures live. Add zone/node/region overlays.

### 20.2. Analysis

- Nodes/Pods Ready per AZ.
- Endpoint health and load-balancer route weights.
- Cross-zone traffic and remaining capacity.
- DB writer election/failover and replication lag.
- Retries/connection resets during zone shift.
- SLIs per region/AZ/tenant where statistically reliable.

Do not declare recovery merely because the LB shifted traffic: DB writers and queues may still be recovering, and surviving AZs may lack sufficient headroom.

## 21. Failure Pattern H: Cache Failure Cascading Load to DB

### 21.1. Graph

~~~text
Catalog → Redis Cache
        ↘ Product Database
~~~

When Redis fails or cache hit rate plunges, Catalog falls back to the DB. Client traffic stays flat, yet DB QPS jumps severalfold.

### 21.2. Verification

- Redis errors, hits/misses, evictions, response times.
- `Catalog→DB` RPS and query latency.
- DB pool pending, CPU/I/O.
- Warm-up state after rollout.
- TTLs and invalidated hot keys.

### 21.3. Actions

Prevent cache stampedes, bound concurrency/rate, restore Redis, warm hot data safely, and optimize DB queries. Do not assume adding Catalog replicas will cure latency.

## 22. Failure Pattern I: Partial Failures and Fallbacks Masking Symptoms

Order returns HTTP 200 using cached/fallback inventory data that is stale. The 5xx dashboard stays flat and technical availability SLOs look green, yet placed orders are later cancelled.

Model explicitly:

- **Primary dependency:** Inventory service.
- **Fallback dependency:** Cache or read replica.
- **Outcome:** `SUCCESS`, `DEGRADED`, `PENDING`, `UNKNOWN`, `FAILURE`.
- **Data freshness:** data age, lag, and valid deadlines.

A dependency graph may show the primary edge red and the fallback edge green; the user journey can still fail if fallback violates business requirements. **Observability must measure what customers need, not merely HTTP statuses.**

## 23. Building Graph-Driven Dashboards

### 23.1. Layer 1 — User Journey / SLO

- Checkout availability and latency SLIs.
- Error-budget burn.
- RPS, 5xx/429, business failures.
- Slices by operation/region/tenant class where meaningful.

### 23.2. Layer 2 — Weighted Dependency Graph

- Nodes showing health and SLO status.
- Edges showing RPS/error ratio/p95 or a highlighted metric.
- Distinguishing required/optional and sync/async edges.
- Highlighting deployed versions or config changes.
- Filtering by incident time window and environment.

### 23.3. Layer 3 — Node/Edge Details

- Separated client/server latencies.
- HTTP error classes, retry counts, timeout rates.
- Connection pools, thread pools, queues, and DB metrics.
- Representative traces: success, slow, error.
- Correlated logs and linked runbooks.

### 23.4. Layer 4 — Ownership and Actions

- Service/team owner.
- On-call rotation and escalation path.
- Known failure modes.
- Last deploy/config change.
- Approved mitigation options.
- Incident timeline and evidence links.

If a dashboard merely colors a node red for high CPU without exposing user journeys and dependency relationships, it is a status diagram rather than a diagnostic tool.

## 24. Illustrative PromQL Queries

Verify metric/label names against your actual exporters. Examples below assume Micrometer/Prometheus-style HTTP server/client metrics with confirmed labels.

### 24.1. RPS per Service

~~~promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    namespace="production"
  }[5m])
)
~~~

Never sum Gateway RPS and downstream service RPS and call that user requests: the same request is counted at multiple boundaries.

### 24.2. Server 5xx Ratio

~~~promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    namespace="production",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      namespace="production"
    }[5m])
  ),
  1e-9
)
~~~

This is strictly the **HTTP 5xx ratio**, excluding business failures, missed deadlines, or partial successes. Numerator and denominator must share the same eligible request set.

### 24.3. Client p95 by Dependency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket{
      job="order-service"
    }[5m])
  )
)
~~~

`http_client_requests_seconds_bucket` and `client_name` are illustrative and not guaranteed in every version. Histograms must be instrumented with proper buckets, and aggregations must preserve `le`.

### 24.4. Retry Amplification

Assuming counters are instrumented:

~~~promql
sum(rate(dependency_attempts_total{
  caller="order-service",
  callee="payment-service"
}[5m]))
/
clamp_min(
  sum(rate(business_operations_total{
    operation="checkout"
  }[5m])),
  1e-9
)
~~~

A ratio above baseline may stem from retries or increased downstream calls per operation. Account for valid logic paths, batching, and fallbacks before concluding cause from a single ratio.

### 24.5. DB Pool Saturation

~~~promql
sum by (pool, instance) (
  hikaricp_connections_pending{
    job="order-service"
  }
)
~~~

HikariCP metrics vary by registry. When pending connections climb, inspect acquisition latency, active/max, DB locks, and traffic rather than assuming "enlarging the DB pool is enough."

### 24.6. Missing Telemetry

Exporter `up=0` or disappearing series must be treated as **diagnostic uncertainty**. You cannot claim a service has zero errors if logs/traces/metrics are not arriving from it.

## 25. Sketching Graph Traversal Algorithms

Suppose a graph uses an adjacency list directed caller→callee:

~~~text
deps["gateway"] = ["order"]
deps["order"] = ["inventory", "payment", "order-db"]
deps["payment"] = ["external-provider"]
deps["inventory"] = ["inventory-db"]
~~~

### 25.1. Finding Downstream Candidates for a Symptom

Pseudocode:

~~~text
function traverseDownstream(start, deps):
    seen = Set()
    queue = [start]
    while queue not empty:
        node = queue.popFront()
        if node in seen:
            continue
        seen.add(node)
        for child in deps[node]:
            queue.pushBack(child)
    return seen
~~~

This returns nodes to consider for diagnosis, not root causes. Filter by **operation, timeframe, and runtime evidence** to avoid over-expanding.

### 25.2. Finding Upstream Blast Radius

Reverse edges:

~~~text
reverse["payment"] = ["order"]
reverse["order"] = ["gateway"]
reverse["external-provider"] = ["payment"]
~~~

Walk reverse edges from a suspected failing node to potentially impacted callers/user journeys. Maintain `seen` to handle cycles without infinite loops.

### 25.3. Filtering by Critical Path

For checkout, follow only required operations:

~~~text
checkout → gateway → order → inventory → inventory-db
                            → payment → external-provider
                            → order-db
~~~

Recommendations and email sit on optional branches; do not investigate them at the same priority as Payment when the symptom is "unable to complete checkout."

### 25.4. Assessing Criticality and Blast Radius

Do not simply count upstream services. A node used by 2 payment-critical services can matter far more than a node used by 30 low-impact services. Weigh:

- User journeys with strict SLOs.
- Request volume and revenue/business value.
- Recovery time and fallback availability.
- Data/consistency impact.
- Multi-tenancy/regional exposure.
- Edge confidence.

Never treat an arrow-heavy diagram as quantitative risk proof without weighting traffic and criticality.

## 26. Time Correlation and Telemetry Lag

A subtle pitfall: metrics aggregate over windows rather than recording exact simultaneous instants. For example:

~~~text
10:00:00  Payment Provider begins timing out.
10:00:15  Payment HTTP client errors rise.
10:00:25  Order in-flight climbs.
10:00:35  Gateway p99 climbs.
10:01:00  Dashboard refreshes and plots red lines.
~~~

If metric ingestion/evaluation latencies differ, charts can make Order appear to fail "before" Provider even though the opposite happened.

Account for:

- Time synchronization and clock skew.
- Event `occurredAt` versus collector ingest time.
- Scrape intervals, metric windows, and query steps.
- Trace span timestamps and correlated logs.
- Change annotations with accurate timezones and versions.
- Potential metrics-pipeline disruptions during incidents.

**Temporal precedence is supporting evidence**, not automatic proof of causality. A shared network outage can break Provider and Order almost simultaneously without one causing the other.

## 27. Diagnosing Graphs with Cycles and Fan-Out

Microservices do not always form a pure DAG:

~~~text
A → B → C → A
~~~

Cycles arise from callbacks, service delegation, or event feedback loops; they complicate retries, circuit breakers, and root-cause navigation.

### 27.1. Strongly Connected Components

Nodes in a tight dependency cycle can be grouped for reachability analysis while preserving actual operation direction. When an incident hits inside the group, rely on trace/edge-level metrics to locate the origin.

### 27.2. Fan-Out

An Aggregator fans out concurrently to 10 downstream services. One slow downstream can dictate total latency if the Aggregator awaits all 10. If it only needs "at least 8/10" responses, blast radius differs.

Graph metadata should note **fan-out/fan-in semantics**, parallelism, quorums, deadlines, and result aggregation policies. Never sum per-edge p95s to predict Aggregator p95.

### 27.3. Fan-In and Shared Nodes

Many services share an IdP or Shared DB. When the shared node fails, upstream symptoms appear together. That is where graphs outperform reading isolated per-service dashboards.

## 28. Health Propagation and Readiness Policies

A service has multiple dependencies:

~~~text
Order
  ├── Payment (required)
  ├── Inventory (required)
  └── Recommendations (optional)
~~~

If Recommendations goes down, Order can stay Ready via graceful degradation. If Payment goes down, marking Order NotReady across the board could drop all requests—including `GET /orders` which does not need Payment. Define health per **capability and operation**, not a blind logical AND of all dependencies.

**Liveness** should check whether the process is wedged beyond recovery and needs restarting, never checking a remote DB in a way that triggers cluster-wide restart loops. **Readiness** governs endpoint eligibility yet must also be designed to prevent cascading failures.

Graphs help identify where required dependencies apply per route so health policies stay accurate.

## 29. Combining Deployment Events, Feature Flags, and the Graph

When an outage follows a change, inspect:

- Service versions serving each AZ.
- Canary weights and traffic splits.
- Config diffs, timeout/retry/pool settings.
- DB migrations and schema versions.
- Which user cohorts have feature flags enabled.
- Secret/certificate rotations.
- Node/ingress/mesh/network policy changes.

Highlight **changed nodes/edges** on the graph within the incident window. If only 10% of requests hitting Payment V2 fail, version-sliced graphs prevent lumping healthy Payment V1 into the problem.

### 29.1. Distinguishing Version from Identity

A service runs multiple replicas with old and new Pods coexisting. If an aggregated node shows rising p95, drill down by version/Pod/AZ to tell whether the regression belongs to one release or the entire service.

### 29.2. Change Annotations Are Not Proven Root Causes

A deploy may coincide with a Provider outage. If errors persist after rolling back, keep investigating. Edge telemetry and user impact establish the true link.

## 30. Instrumentation in Java / Spring Boot

A typical Java service includes:

- Inbound HTTP server instrumentation.
- Outbound HTTP client instrumentation for RestClient, WebClient, or other clients.
- Appropriate JDBC/DB instrumentation.
- Broker producer/consumer instrumentation.
- OpenTelemetry trace propagation and exporters.
- Micrometer counters/timers/gauges for errors, latency, pools/queues.
- Structured logs carrying trace IDs without secrets.

### 30.1. Clearly Identifying Operations

In metrics, use route templates like `/orders/{id}` rather than `/orders/123456`. For HTTP client dependencies, tag a service or logical peer name with **bounded cardinality**.

Never put per-request IDs, emails, tokens, raw URLs, or SQL containing sensitive data into metric labels.

### 30.2. A Service Client Adapter Recording Duration and Outcome

Illustrative Java example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class PaymentGateway {
    private final PaymentClient client;
    private final MeterRegistry registry;

    public PaymentGateway(
            PaymentClient client,
            MeterRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public AuthorizationResult authorize(AuthorizationCommand cmd) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return client.authorize(cmd);
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            Timer timer = Timer.builder("dependency.client.duration")
                    .tag("callee", "payment-provider")
                    .tag("operation", "authorize")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

`PaymentClient`, `AuthorizationCommand`, and `AuthorizationResult` are illustrative types. Production code needs finer outcome classification—success, timeout, rejected, valid 4xx, 5xx, unknown—while keeping retry/idempotency policies at the appropriate boundary.

**What this snippet does not prove:** this metric does not replace tracing, will not reveal server/provider statuses if the client wraps exceptions, and cannot isolate connection-pool wait times without additional instrumentation.

### 30.3. Correlated Logging

Sanitized log example:

~~~json
{
  "timestamp": "2026-11-12T02:05:12Z",
  "service": "order-service",
  "operation": "checkout",
  "traceId": "trace-example-123",
  "dependency": "payment-service",
  "errorType": "TIMEOUT",
  "requestId": "request-example-42",
  "durationMs": 1500
}
~~~

Never log `Authorization` headers, API keys, session cookies, payment card details, or full request payloads. In multi-tenant environments, log access permissions and retention are also design requirements.

## 31. Tracing Through Service Meshes and Proxies

Systems with Envoy/service meshes emit proxy spans:

~~~text
Order App → Order Sidecar → Payment Sidecar → Payment App
~~~

Understand which spans measure networking, connection queueing, retries, and application execution. Counting `Order→Payment` from both app instrumentation and sidecars can create **duplicate edges** or double-counted call volumes on the service map.

Recommendations:

- Define canonical identities for services, workloads, and proxies.
- Collapse technical proxy hops on business-level graph views while keeping drill-down for network diagnostics.
- Compare app-level client/server durations with proxy-level latencies.
- Separate proxy request attempts from logical business operations.
- Check proxy sampling and retry configurations before inferring traffic volumes.

## 32. Evidence Confidence

Not all red nodes carry equal certainty. Place observations in an evidence table:

| Evidence | Can Support | Limitation |
| --- | --- | --- |
| Edge timeout ratio rises | Call path to dependency has an issue | Could be client pool, network, or callee |
| Callee server latency rises | Callee is processing slowly | May miss network wait prior to ingress |
| Slow trace shows long provider span | Provider path dominated that sample | Sampling and one trace may not represent all traffic |
| DB lock waits rise | Contention exists in the DB | Still need the query/transaction causing the lock |
| Deployment near onset | Worth investigating as a trigger | Correlation is not causation |
| One AZ loses Ready nodes | Infrastructure fault domain issue | Must check traffic routing and data plane |
| Provider public status shows outage | External dependency may be degraded | Status pages often lag or omit tenant scope |
| No error logs seen | Not observed via current logs | Pipeline may be broken or log level too high |

A disciplined summary reads:

> "High probability that Payment Provider latency is slowing checkout: 85% of failing traces show the provider span dominating duration, edge timeouts rose prior to SLO burn, and provider status reports degraded. Connection pool contention in one AZ is not yet ruled out."

This phrasing is far more honest than "Provider is definitely the cause" when evidence remains incomplete.

## 33. Handling Missing Telemetry

Common scenarios:

- Trace context not propagated across an asynchronous queue.
- Tracing agent disabled on one service.
- Network outage prevents collectors from receiving logs/metrics.
- Service map relies only on sampled spans, missing rare routes.
- Node crashed before flushing telemetry.
- Metrics carry service name without version/AZ.
- Third-party providers expose no server-side metrics.

**How to compensate:**

1. Use available server metrics, outbound client metrics, and audit logs.
2. Check service discovery/config/declared dependencies.
3. Cross-check sanitized LB/proxy access logs.
4. Inspect infra telemetry from nodes, DBs, brokers, and network.
5. Note blind spots explicitly in the incident timeline.
6. Add instrumentation on critical edges post-incident.

Never assert "there is no call path A→B" simply because the graph omits the edge.

## 34. Multi-Layer Database and Broker Diagnostics

Application-only service graphs miss critical storage/broker states:

### 34.1. PostgreSQL/MySQL

- Writer/read replicas and replication lag.
- Connection pools by caller.
- Query latency and lock waits.
- Transaction commits/rollbacks.
- Schema migrations.
- Failovers and endpoint updates.

Losing a writer breaks every writing service while read-only journeys may stay healthy; graphs should distinguish **read edges** from **write edges**.

### 34.2. Kafka/RabbitMQ

- Topics/queues and partitions.
- Consumer group subscriptions.
- Producer publish/ack latency.
- Consumer lag and oldest message age.
- DLQs, retries, and poison messages.
- Quorum, leader/fencing, and availability.

A slow consumer does not necessarily trigger producer HTTP 5xx, yet can breach end-to-end workflow deadlines. Operational graphs therefore need business event edges, not just network calls.

### 34.3. External Providers

Track provider latency, HTTP statuses, quotas/rate limits, error classes, contractual timeouts, and status feeds. When a provider returns 429, scaling up workers or app replicas usually worsens failures. Apply rate limiting/backoff or bounded queueing ahead of the provider per policy.

## 35. Diagnostic Thinking: Total Latency Is Not Always the Sum of Span Durations

In traces with parallel calls:

~~~text
Order request 700 ms
├── Inventory 500 ms  ┐
└── Payment 600 ms    ┘ executed in parallel
~~~

End-to-end latency is roughly 700 ms, not 1,100 ms. The two spans overlap; adding their durations double-counts parallel time.

Conversely, if Order executes two sequential attempts after a timeout:

~~~text
Payment attempt #1: 600 ms timeout
Payment attempt #2: 600 ms success
~~~

The logical call takes 1,200 ms plus backoff. Graphs must track attempts and retry policies.

**Critical path analysis** examines start/end timestamps, dependency order, and concurrency rather than blindly picking the longest span or summing all durations.

## 36. Diagnosing by Blast Radius, Not Cluster-Wide Red

Suppose:

- Checkout fails in `region-a`.
- Catalog stays healthy in `region-a`.
- Checkout stays healthy in `region-b`.
- Payment client errors rise only on Pods in `AZ-a`.

Instead of rolling back every region, slice the graph by **journey → region → AZ → service version → operation**. This isolates a zone-specific network/secret issue or a faulty canary revision.

If only a global service-wide error ratio exists, a 5% failure in one AZ can be drowned out by cluster-wide volume. Preserve drill-down capability while avoiding metric-label cardinality explosions.

## 37. Alert Routing by Dependency and Ownership

A Provider outage can fire Gateway, Order, Payment, and Billing Worker alerts simultaneously. If each team gets paged independently without correlation, incident response turns chaotic.

Recommendations:

- User-facing SLO alerts set **priority**.
- Edge anomalies and the graph identify **teams likely needed to investigate**.
- Dedup/group by incident, dependency, timeframe, and environment.
- Attach owners, escalation paths, and runbooks.
- Open an incident bridge when multiple teams/dependencies must coordinate.
- Ensure on-call receives evidence and impact, never merely "CPU high."

**Never automatically silence all upstream alerts** on a downstream alert without checking user impact; upstream can still suffer independent defects or amplification bugs.

## 38. Graph-Driven Incident Investigation Runbook

### Step 1 — Capture a Situational Snapshot

Record:

- Incident ID, start time/window.
- Affected user journeys, regions, tenants.
- SLIs/SLOs: bad requests, p95/p99, error-budget burn.
- Dashboard/graph snapshot over the same window.
- Where telemetry is missing, incomplete, or delayed.

### Step 2 — Select the Critical Path

From `checkout`, identify mandatory edges, invoked operations, and serving versions. Skip unrelated services unless they are shared control/data dependencies.

### Step 3 — Find the Earliest State Deviation

Compare pre/post-incident traffic, errors, latency, and saturation. Prioritize edges with early onset, strong anomaly, and ability to explain upstream SLIs.

### Step 4 — Gather Independent Evidence

Failing and healthy traces, request IDs, structured logs, DB/broker/provider metrics, recent deployments, network events.

### Step 5 — Formulate Hypotheses and Note Uncertainties

Example:

- H1: Provider is slow.
- H2: Payment client connection pool is exhausted.
- H3: DNS resolution inside AZ-a is slow.
- H4: Recently changed retry policy causes request amplification.

Pick tests/observations that discriminate between hypotheses rather than only seeking confirmation for H1.

### Step 6 — Mitigate Impact

Route traffic away from failing zones, curb retries, cap concurrency, roll back changes, or engage valid fallbacks. Prioritize data safety and idempotency for transactions with indeterminate outcomes.

### Step 7 — Confirm Recovery

- Edge errors/latency return to baseline.
- User SLIs satisfy targets over an observation window.
- Queue backlogs drain or shrink as planned.
- Database/broker/state consistency verified.
- No duplicate side effects created by retries.
- Alerts and telemetry operating properly.

### Step 8 — Postmortem and Graph Maintenance

Capture root causes, contributing factors, timeline, evidence, architectural/instrumentation/runbook updates, owners, and deadlines. Add any newly discovered hidden dependencies to the graph.

## 39. Lab: Building a Graph from Telemetry

A lab setup can combine:

- API Gateway.
- Order Service.
- Inventory Service.
- Payment Service.
- PostgreSQL.
- A message broker and Notification Worker.
- OpenTelemetry Collector + tracing backend.
- Prometheus or time-series backend.
- Service/dependency graph dashboard.

### 39.1. Baseline Scenario

Send steady load to checkout and record:

- Observed edge list.
- Traffic/errors/latency per edge.
- Trace coverage across HTTP and broker.
- User-facing checkout SLI.
- DB/broker latency and health.

### 39.2. Fault Injection

Inject:

1. Payment 503 on 20% of calls.
2. Payment 1-second delay on 10% of requests.
3. Small DB pool limit to induce pending waits.
4. Paused broker consumer to build queue age.
5. Canary Order V2 with a bad timeout config.
6. Elevated network latency in one AZ.

Keep every scenario bounded in an authorized test environment with zero impact on production.

### 39.3. What to Observe

- Which user journeys are affected?
- Which node/edge deviates from baseline first?
- Do traces and metrics agree?
- Is there retry amplification, fallback, or queueing?
- Does the graph render DB/broker/control-plane dependencies adequately?
- Can you pinpoint root cause without inspecting every single service?
- Once the fault clears, does the SLI return to normal?

## 40. Scenario Exercises

### Exercise A — Identifying Upstream Blast Radius

Graph:

~~~text
Gateway → Order → Payment → Provider
                → Inventory → Inventory DB
Admin   → Payment
~~~

Provider fails. Identify nodes potentially impacted upstream and nodes without a direct dependency.

**Hint:** Payment, Order, Gateway, and Admin have dependency paths to Provider; Inventory and Inventory DB do not necessarily fail, though retries/load may affect them indirectly. Account for operations and fallbacks.

### Exercise B — Low CPU, High Latency

Order CPU is 15%, checkout p99 is 8 seconds. Payment client p99 is 7.5 seconds with rising pending connection pool waits. Provider server latency is normal.

**Question:** what should you inspect first?  
**Hint:** Payment HTTP client connection acquisition, pool sizing, long-lived requests, leaks, retries, and networking. Do not blame Provider when Provider's own server latency is normal and client pending waits are high.

### Exercise C — Shared Dependency

Catalog and Profile spike in 5xx simultaneously without calling each other. Both use Redis.

**Question:** how does the graph aid investigation?  
**Hint:** add the Redis node and data edges; check Redis errors, cache misses, networking, failovers, and recent configs. Do not rush to roll back both apps.

### Exercise D — Event-Driven SLO

Order API returns 202 fast, yet confirmation emails take 20 minutes. Broker lag climbs; Email Provider returns 429s.

**Question:** will scaling Notification Worker to 50 replicas definitely help?  
**Hint:** no. The provider is rate-limiting; adding workers can trigger even more 429s. Address valid throughput, backoff, queue deadlines, and enqueue-to-email SLIs.

### Exercise E — Retry Amplification

Gateway inbound is 1,000 RPS, `Gateway→Order` attempts are 2,400 RPS, and `Order→Payment` attempts are 4,500 RPS.

**Question:** can we conclude user traffic jumped 4.5×?  
**Hint:** no. Multi-layer retries or logical fan-out may explain it; count logical operations, idempotency keys, policies, and statuses.

### Exercise F — Missing Edge in the Graph

Service map shows no `Order→JWKS` edge, yet after a key rotation Order returns widespread 401s.

**Question:** why was the edge missing?  
**Hint:** JWKS may be cached and fetched only at cache expiry; trace sampling or missing instrumentation also hides edges. Add declared dependencies and control-plane events.

### Exercise G — Deploy Coinciding with Outage

Order V2 deploys at 10:00, and Provider 503s rise at 10:00. Rolling back Order does not reduce errors.

**Question:** what should you conclude?  
**Hint:** coincidence in time does not prove the deploy caused it. Inspect Provider evidence, Payment client errors, retry configs, and other concurrent changes.

### Exercise H — Zone Failure

AZ-a loses Ready nodes; Order still has Pods in b/c, yet the database writer in a takes 30 seconds to fail over.

**Question:** which graph layers explain the outage?  
**Hint:** dependency graph combined with node/AZ topology and DB writer roles; user-facing SLIs reflect write disruption even while app Pods stay running.

### Exercise I — Fallback Masking Bad Events

Inventory goes offline; Order returns 200 using stale cached stock and accepts overselling orders.

**Question:** does a dashboard with 5xx=0 prove health?  
**Hint:** no. You need business correctness SLIs, degraded/partial outcomes, cache freshness, and data consistency checks.

### Exercise J — Analyzing Parallel Traces

Order calls Inventory (400 ms) and Payment (500 ms) **in parallel**; total checkout takes 600 ms.

**Question:** why is it not 900 ms?  
**Hint:** overlapping spans. Analyze the critical path by timestamps and concurrency rather than summing all durations.

## 41. Checklist for Using Dependency Graphs in Operations

### Graph Quality

- [ ] Edge direction convention `A→B` applied consistently.
- [ ] Includes applications, databases, brokers, caches, providers, and key control dependencies.
- [ ] Captures required/optional, sync/async, operation, and fallback metadata.
- [ ] Graph includes environment, region/AZ, version, owner, and observation timestamps.
- [ ] Combines runtime traces with service discovery and declared/config dependencies.
- [ ] Marks confidence levels, sampling effects, and hidden or stale edges.

### Observability

- [ ] SLIs/SLOs exist for truly critical user journeys.
- [ ] Traffic, errors, latency, and saturation measured on appropriate nodes and edges.
- [ ] Inbound requests separated from outbound attempts and retries.
- [ ] Traces propagate context across HTTP/gRPC and event flows where feasible.
- [ ] Logs include correlation IDs, error types, and zero secrets.
- [ ] Database/broker/infra metrics cover non-HTTP dependencies.
- [ ] Recent deploy/config/feature-flag events overlaid on timelines.
- [ ] Dedicated alerts fire when telemetry pipelines lose data.

### Incident Process

- [ ] Start from user impact and SLOs, never an arbitrary high-CPU node.
- [ ] Walk the required critical path first instead of inspecting all services equally.
- [ ] Distinguish trigger, root cause, contributing factors, and symptom.
- [ ] Rank candidates by anomaly, timeline, relevance, and evidence quality.
- [ ] Verify using traces/logs/metrics and independent dependency data.
- [ ] Never assert causation solely from correlated curves or nearby deploys.
- [ ] Enforce safe mitigations for timeouts, retries, and data consistency.
- [ ] Verify recovery on user SLIs, queue age, business outcomes, and dependencies.
- [ ] Update runbooks, owners, and the graph post-incident.

## 42. Summary

A **dependency graph** turns a collection of microservices into a traceable model: from **user journeys** to **services**, from services to **databases/brokers/providers**, and from a failing dependency back up to **potentially impacted components**.

An effective workflow is: **confirm affected SLO → select critical path → trace anomalous nodes/edges → compare timelines and changes → verify via metrics, traces, logs, and infra → contain blast radius → verify user-facing recovery → update operational knowledge**.

Never confuse "many red nodes" with multiple independent root causes, nor trust a service map blindly when telemetry is sampled or misses edges. A graph is a **map of hypotheses**; incident conclusions must rest on evidence, sound understanding of business contracts, and verified recovery.

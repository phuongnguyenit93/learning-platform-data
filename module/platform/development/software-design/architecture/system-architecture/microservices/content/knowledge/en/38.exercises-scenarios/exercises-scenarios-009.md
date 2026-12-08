# Practicing Overload, Dependency Failure, and Controlled Recovery

**Knowledge Area:** Exercises and Scenarios in Software Design, System Architecture, and Microservices.

A distributed system must do more than work when every component is healthy. It must continue protecting data and user experience when traffic spikes, databases slow down, brokers build backlogs, partner services time out, a network zone fails, or a worker pool runs out of resources. **Overload and dependency-failure drills** let teams verify these assumptions under controlled conditions; **controlled recovery** ensures the system returns to normal step by step, without triggering a second overload wave the moment a dependency comes back.

A distributed incident rarely stops at the first failing component. APIs wait longer on databases, thread pools saturate, new requests queue up, clients retry, brokers accumulate messages, consumers restart together, and struggling dependencies get hammered by internal traffic. When every component tries to serve every request, cascading collapse can occur even if no individual service has a bug.

This lesson covers designing failure-drill scenarios, setting load limits, detecting saturation, applying timeouts, retry budgets, circuit breakers, bulkheads, rate limiting, admission control, load shedding, backpressure, and graceful degradation. The recovery section focuses on isolating blast radius, verifying dependencies, restoring in dependency order, ramping traffic incrementally, protecting data integrity, draining backlogs, and confirming SLOs post-incident. Examples use microservices, Java/Spring Boot, and common dependencies such as databases, brokers, caches, and partner APIs.

## 1. Objective of a Failure Drill

A failure drill is not a contest to crash the system. It is a controlled experiment with a hypothesis, scope, blast-radius boundary, stop conditions, and success criteria.

Example hypotheses:
- When database latency rises, the Checkout API rejects requests exceeding its timeout budget instead of holding threads indefinitely.
- When the Payment provider stops responding, Checkout still returns an in-progress status and never double-captures funds.
- When consumers slow down, queue backlogs trigger alerts without exhausting the Orders DB connection pool.
- When cache fails, the system degrades load cleanly without triggering a cache stampede.
- When the broker recovers, consumers ramp concurrency gradually instead of dumping a load spike onto the database.

A good drill answers four questions:
1. How early does the system detect the problem?
2. Do protective mechanisms contain the blast radius?
3. Can operators decide and execute recovery from runbooks?
4. After recovery, do data and business workflows converge accurately?

Deliverables are more than latency charts. Record the hypothesis, configuration, timestamps, traffic profile, metrics, impact, decisions, gaps, and follow-up action items.

## 2. Distinguishing High Load, Saturation, and Overload

**High load** can still sit within planned capacity. **Saturation** appears as a resource approaches its useful limit: CPU, memory, threads, connections, IOPS, network, broker partitions, or quotas. **Overload** occurs when demand exceeds serving capacity long enough that latency, errors, or backlogs grow uncontrollably.

| State | Signals | Action |
|---|---|---|
| Normal | Stable SLIs, ample headroom | Serve per normal policy |
| Busy | Rising utilization, latency/errors within budget | Monitor and scale per plan |
| Saturating | Rising queue waits, pool waits, or throttling | Bound concurrency, scale bottleneck |
| Overloaded | Degrading SLOs, rapid backlog growth, spreading timeouts/retries | Admission control, shed load, isolate |
| Recovering | Dependency healthy again, large backlog remains | Recover in staged waves |
| Stable | SLIs and data stable across verification window | Return to normal policy |

90% CPU does not automatically mean failure; a CPU-bound service can run fine there if latency and throughput meet SLOs. Conversely, 25% CPU can still be overloaded if the DB pool is exhausted, threads are blocked on sockets, or a downstream quota is capped.

Measure **resource wait latency and business completion**, not just average resource utilization.

## 3. Building a Dependency Graph Before Drilling

Every critical journey needs a dependency graph:

~~~mermaid
flowchart TD
    U["Client"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> D[("Orders DB")]
    O --> I["Inventory"]
    O --> P["Payment Provider"]
    O --> B[("Event Broker")]
    B --> N["Notification"]
    B --> A["Analytics"]
    I --> ID[("Inventory DB")]
    N --> M["Mail Provider"]
~~~

For each edge, document:
- Protocol and communication style: sync vs. async.
- Timeout and retry policy.
- Pool/concurrency limits.
- Dependency SLO.
- Can it be cached or degraded?
- Does it perform side effects?
- Is there a fallback or alternate provider?
- Owner and runbook.
- How slowness/failure of the dependency is detected.

Multiple services may share one dependency. For instance, Orders, Inventory, and Payment might share one PostgreSQL cluster. When the DB slows down, scaling APIs increases connection counts and worsens DB overload. The graph must capture shared dependencies, networking, identity, DNS, and platform infrastructure.

## 4. Selecting Meaningful Failure Modes

Do not drill only "kill a service." Real incidents take many forms:

| Failure Mode | Simulation | Question to Answer |
|---|---|---|
| Increased latency | Delay responses per distribution | Do timeouts prevent indefinite waiting? |
| Partial errors | Return 5xx for a percentage of requests | Do retries amplify load? |
| Connection resets | Drop sockets randomly | How do clients classify errors? |
| Dependency unavailable | Refuse connections | Does the circuit breaker open? |
| Quota/rate limit | Return 429 or throttle | Does backoff honor `Retry-After`? |
| Slow database | Increase query latency/locks | Do pools and threads exhaust? |
| Broker lag | Throttle consumers | Do backpressure and alerts trigger? |
| Cache unavailable | Timeouts/connection refused | Does fallback cause a DB stampede? |
| DNS failure | Return resolution errors in sandbox | Are retries reasonable? |
| Node/zone loss | Remove one test failure domain | Does remaining capacity suffice? |
| Memory pressure | Lower memory limits or apply controlled load | Do OOMs/restarts create loops? |
| Clock/credential issues | Simulate expired tokens in test env | Is it detected and recovered cleanly? |

Select faults from the dependency graph and incident history. A single drill need not inject every fault simultaneously; changing too many variables obscures root causes and widens blast radius.

## 5. Defining SLIs and Success Criteria

Before starting, define:
- **Availability:** rate of requests/transactions succeeding per business definition.
- **Latency:** p50, p95, p99, and timeouts.
- **Throughput:** requests/second, completed transactions/second.
- **Correctness:** duplicates, missing records, invalid states, and reconciliation mismatches.
- **Freshness:** event age, queue lag, workflow completion time.
- **Capacity:** CPU/RAM, pool utilization, queue waits, and headroom.
- **Recovery:** time to detect, isolate, recover, and converge data.

Illustrative criteria for an API:
- p95 under 300 ms at target load.
- p99 under 800 ms.
- Success rate at least 99.9% over the measurement window.
- Zero duplicate payments.
- Queue age under 60 seconds after dependency recovery.
- Never exceed DB connection limits.

These are examples; actual thresholds come from SLOs and business impact. A catalog read API and a payment capture step should not share identical error tolerances.

Specify minimum sample sizes and observation windows. One green minute at 20 requests proves nothing if peak traffic brings thousands of requests per minute.

## 6. Capturing a Baseline Before Fault Injection

Run normal load before injecting faults. Record:
- Request rate and concurrency.
- p50/p95/p99 latency.
- Success rate, 4xx, 5xx, timeouts.
- CPU, heap, RSS, GC, and thread counts.
- DB pool active/idle/pending, query latency, and lock waits.
- Broker publish/consume rates, lag, and DLQ depth.
- Cache hit ratio, evictions, and connections.
- Network throughput, retransmits, and DNS latency.
- Autoscaler events, replica counts, and node capacity.
- Business outcomes such as order completions or payment authorizations.

Baselines must cover warm-up and steady-state load. Without a baseline, natural workload variance cannot be separated from injected fault effects.

Record application versions, configs, datasets, topologies, and dependency versions. Results are comparable only when test conditions are known.

## 7. Capacity Planning and Saturation Points

System throughput is bounded by the bottleneck on the critical path. For example:
- API handles 2,000 requests/second.
- Database sustains 400 transactions/second.
- A provider limits calls to 100 requests/second.
- Consumers process 500 events/second.

If the API receives 1,000 requests/second and calls the provider once per request, the provider quota becomes the bottleneck even while the API has spare CPU. Adding API replicas adds zero provider capacity.

Simple estimation:

\[
\text{Required concurrency} \approx \text{Arrival rate} \times \text{Average service time}
\]

For 200 requests/second with an average service time of 0.25 seconds:

\[
200 \times 0.25 = 50
\]

Roughly 50 concurrent requests are in flight at steady state. This Little's Law estimate is not an optimal thread-pool cap. Measure latency distributions, bursts, queueing, and actual resources.

As utilization nears 100%, wait times climb steeply. Maintain headroom for peaks, autoscaling lag, and failure scenarios.

## 8. Overload Typically Starts With Growing Queues

When arrival rate exceeds service rate:
- Requests queue up.
- Wait times grow.
- Threads/connections stay tied up longer.
- Clients time out.
- Clients retry.
- Effective request load grows.
- Queues lengthen further, making recovery harder.

~~~text
Incoming rate > Processing rate
          |
          v
      Queue grows
          |
          v
   Wait time increases
          |
          v
   Client timeout/retry
          |
          v
  Effective load increases
          |
          +------> More saturation
~~~

Queues do not create capacity; they only defer processing. For interactive requests, long queues mostly retain work whose deadlines have already expired. Bound queue lengths/ages and reject early when work can no longer finish usefully.

For message queues, backlogs are acceptable if events remain valuable and retention suffices—provided freshness SLOs and recovery capacity exist so backlogs do not grow forever.

## 9. Timeouts: Bounding Wait Time at Every Boundary

Network calls must never wait forever. Set timeouts for:
- DNS/connect.
- TLS handshake.
- Connection pool acquisition.
- Request/response.
- Database queries/transactions.
- Broker publish/consume.
- Lock waits.
- Workflow deadlines.

Downstream timeouts must be smaller than the upstream request's remaining deadline. If the API gateway times out at 2 seconds while a service waits 10 seconds on Payment, threads remain blocked for 8 wasted seconds after the client gave up.

Example budget:
~~~text
Client deadline:              2.0 s
Gateway budget:               1.8 s
Order service processing:     1.5 s
  Inventory call:             0.4 s
  Payment authorize:          0.7 s
  Local DB and response:      0.4 s
~~~

Numbers are illustrative. Do not naively add independent p99s; measure latency distributions and concurrency. Propagate deadlines/cancellations where protocols support them.

Timeouts do not prove server-side failure. Providers may have processed the request before the response dropped. For side effects, timeouts must transition to `UNKNOWN`/`RECONCILIATION` when outcomes are uncertain.

## 10. Retries Can Rescue Transient Errors or Amplify Overload

Retries fit when:
- Errors are likely transient.
- Operations are idempotent or carry idempotency keys.
- Deadline budget remains.
- The dependency can recover.
- Retry budget is not exhausted.

Retries are dangerous when:
- Errors are permanent (validation/schema/auth).
- Clients retry while services also retry.
- All requests retry at the exact same instant.
- Timeouts occur after side effects committed.
- Dependencies are already overloaded and retries raise arrival rates.

A retry policy needs:
1. Retryable vs. non-retryable classification.
2. Maximum attempts.
3. Exponential backoff.
4. Random jitter to prevent synchronization.
5. Respecting `Retry-After` headers.
6. Overall deadline enforcement.
7. Idempotency for side effects.
8. Metrics on attempts and retry exhaustion.

Illustrative backoff:
~~~text
Attempt 1: immediate
Attempt 2: 200 ms + jitter
Attempt 3: 400 ms + jitter
Attempt 4: 800 ms + jitter
Then: stop or move workflow to remediation state
~~~

Never retry infinitely. Retries are real load, not free actions.

## 11. Retry Budgets and Avoiding Multi-Layer Retries

Suppose the client retries 3 times, the gateway retries 2 times, the service retries 3 times, and the provider SDK retries 2 times. Attempts can multiply dramatically for one original request.

Define explicitly:
- Which layer owns retries.
- Which dependencies are retryable.
- Maximum total attempts across the deadline.
- Whether connection errors are retried pre-send vs. post-send.
- Which tasks shift to async workflows instead of in-request retries.

For payment operations, retries must preserve the same idempotency key and provider reference. If the prior outcome is unknown, query status before sending a new operation.

## 12. Circuit Breakers: Stop Calling Failing Dependencies

A circuit breaker protects callers when a dependency fails or slows continuously.

States:
- **CLOSED:** permits requests and tracks failures.
- **OPEN:** fails fast or returns fallback without hammering the dependency.
- **HALF_OPEN:** allows limited probes to test recovery.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe success
    HALF_OPEN --> OPEN: Probe failure
~~~

Configure:
- Failure-rate or slow-call-rate thresholds.
- Sliding window and minimum call count.
- Open wait duration.
- Probe count in half-open.
- Which exceptions/statuses count as failures.
- Whether fallbacks are genuinely safe.

Do not count 4xx validation errors as dependency failures unless policy requires it. Avoid thresholds so sensitive that normal noise trips the breaker, or so high that thread pools exhaust before it opens.

A circuit breaker stops calls; it does not repair data or restore business workflows by itself.

## 13. Bulkheads: Isolating Resources Between Dependencies

Bulkheads cap concurrency or pools per workload so one failing dependency cannot consume the entire service's resources.

Examples:
- Payment calls capped at 30 concurrent requests.
- Inventory calls get a separate pool capped at 40.
- Analytics/background jobs get a low-priority pool.
- Health/status endpoints never queue behind batch jobs.

If Payment stalls, at most 30 slots block; remaining capacity continues serving other capabilities.

Implementation choices:
- Separate thread pools.
- Semaphore concurrency limits.
- Separate connection pools.
- Separate queues and workers.
- Separate processes/containers for high-risk workloads.
- CPU/memory quotas per workload.

Bulkheads must guard the truly shared resource. Splitting thread pools while sharing one DB pool does not prevent DB saturation.

## 14. Rate Limiting and Quotas

Rate limiting controls request rates by client, tenant, API key, route, or dependency.

Common algorithms:
- Fixed window.
- Sliding window.
- Token bucket.
- Leaky bucket.

**Token bucket** permits short bursts within accumulated tokens while capping long-term sustained rate—making it popular for bursty APIs.

Distinguish:
- Global limits protecting overall system health.
- Per-tenant limits preventing one customer from starving others.
- Per-user/API-key limits curbing abuse.
- Per-dependency limits honoring partner quotas.
- Concurrency limits capping active in-flight work.

When rejecting, return appropriate status codes with `Retry-After` where useful. Never share one global quota across all tenants if a single large tenant can starve everyone else.

Rate limits do not replace authorization or fraud controls. A legitimate request can still exceed capacity.

## 15. Admission Control and Load Shedding

**Admission control** decides which incoming requests enter the system based on current capacity, priority, and deadlines.

**Load shedding** proactively drops or defers lower-priority work during overload to protect critical functions.

Examples:
- Reject new requests if projected queue wait exceeds the deadline.
- Reduce dashboard auto-refresh rates.
- Temporarily suspend heavy exports/reports.
- Reject requests exceeding quotas.
- Drop non-essential debug telemetry/sampling.
- Prioritize payments and order status checks over recommendations.

Workload priority tiers:
1. Critical: payment state, order commits, inventory correctness.
2. Important: order status, customer support workflows.
3. Deferrable: emails, analytics, reports, recommendation refreshes.
4. Best effort: debug telemetry or tasks with no business-state impact.

Never arbitrarily shed already-committed transactions or durable messages. When rejecting requests, return clear statuses so clients know whether to retry or look up an idempotency key.

## 16. Graceful Degradation: Preserving Core Capabilities

Graceful degradation sacrifices non-essential features to keep core journeys alive.

Examples:
- Recommendation failure: show a default curated list.
- Slow analytics: serve stale dashboards with timestamps.
- Notification failure: queue events for later delivery without cancelling orders.
- Search failure: fall back to category browsing or caches where appropriate.
- Loyalty provider failure: record pending status or temporarily hide points per policy.
- Payment provider failure: never fake payment success; transition to pending/unknown and reconcile.

Fallbacks must be business-correct. Never use stale caches to verify account balances or payment authorization if freshness rules prohibit it.

Define explicitly:
- Which capabilities can degrade?
- Maximum acceptable fallback freshness?
- What messaging do users see?
- When does the fallback expire?
- How does the system return to full capability?
- Which metrics track active degradation?

## 17. Cache Fallbacks and Cache Stampedes

Caches offload dependencies, yet simultaneous expiration or cache loss can slam the database with all traffic at once.

Mitigations:
- Jittered TTLs to stagger expirations.
- Request coalescing/single-flight per cache key.
- Stale-while-revalidate when business allows slightly stale reads.
- Bounded negative caching.
- Concurrency limits toward the DB.
- Planned cache pre-warming.
- Circuit breakers around cache/DB.
- Safe fallbacks when cache is unavailable.

Never cache sensitive responses across tenants if keys omit tenant/user scope. Never serve stale cache entries where strong consistency is mandated.

## 18. Thread Pools, Connection Pools, and Queue Saturation

In Java services, overload surfaces in:
- Tomcat/Jetty request threads.
- Async task executors.
- HTTP client connection pools.
- JDBC connection pools.
- Kafka consumer concurrency.
- Scheduler threads.
- Common `ForkJoinPool` if used unchecked.

Monitor:
- Active threads, queued tasks, rejected tasks.
- Connection acquisition wait times and timeouts.
- Pool active/idle/max counts.
- Blocked/waiting threads.
- Request queue depth.
- GC pauses and allocations.
- CPU throttling.

Unbounded pools turn overload into memory exhaustion. Tiny pools cause queueing and latency spikes. Choose bounded queues, explicit rejection policies, and timeouts.

Do not blindly raise max threads or DB connections. If a DB handles 100 concurrent queries, raising the pool from 100 to 500 merely shifts the queue from the app into the database.

## 19. Database Overload and Lock Contention

Symptoms:
- Growing connection pool pending waits.
- Rising p95/p99 query latencies.
- Increasing lock waits/deadlocks.
- CPU/IOPS/storage saturation.
- Rising replication lag.
- Long-running transactions and `idle-in-transaction` connections.
- Increasing slow query counts.

Protections:
- Query timeouts and transaction timeouts.
- Proper indexes and query plans.
- Connection caps per service.
- Connection poolers/proxies where helpful.
- Read replicas for lag-tolerant read workloads.
- Bounded batch writes.
- Consumer backpressure.
- Isolating heavy reporting from OLTP.
- Minimal transaction scopes.
- Selective DB error retries (never retry blindly).

When the DB is overloaded, scaling up API replicas usually worsens the outage. Find the bottleneck first, throttle arrival rates, pause non-critical workloads, and reserve connections for critical transactions.

## 20. Broker Overload and Consumer Lag

Brokers may be healthy while consumers fall behind. Monitor:
- Publish rate vs. consume rate.
- Lag by partition/consumer group.
- Oldest message age.
- Consumer processing latency.
- Retries/DLQs.
- Partition skew.
- Rebalance frequency.
- Broker disk/retention/network.
- Outbox backlogs.

When lag grows:
1. Identify whether consumers are bottlenecked by CPU, DB, external APIs, or poison messages.
2. Never raise concurrency before confirming downstream can absorb it.
3. Separate event priorities if contracts support it.
4. Throttle producers or pause non-urgent workloads.
5. Ramp consumer capacity incrementally.
6. Verify ordering and idempotency.
7. Estimate backlog drain time.
8. Reconcile workflows past deadlines.

Backlogs are real data needing processing, not trash. Never purge critical messages just to make dashboards green.

## 21. External Dependency Failures

Partner APIs may return:
- `429` quota exceeded.
- `5xx` service unavailable.
- Timeouts with unknown outcomes.
- `401`/`403` token or permission failures.
- Schema-invalid responses.
- High latency while still returning `200`.
- DNS/TLS/network errors.

Classify accordingly:
- Retryable honoring `Retry-After`.
- Needs credential refresh.
- Permanent/business rejection.
- Unknown outcome requiring reconciliation.
- Contract violation requiring quarantine and alerting.

Never infinitely retry `401`/`403`. Never assume payment timeouts mean definite failure. Query the provider by reference/idempotency key before issuing new operations.

If an alternate provider exists, establish routing policies, credentials, data consistency, and failover drills. Switching providers is never just swapping a URL; understand each provider's idempotency and state semantics.

## 22. Cascading Failures and Retry Amplification

Typical failure chain:
1. Payment provider slows down.
2. Order Service holds request threads longer.
3. HTTP pools exhaust.
4. Clients time out and retry.
5. Gateway retries as well.
6. Payment receives multiplied attempts.
7. Circuit breakers open too late.
8. Notification/Inventory degrade via shared executors or DB.

Mitigations:
- Request-wide timeout budgets.
- Single clear retry layer with budgets.
- Per-dependency circuit breakers.
- Dedicated bulkheads.
- Concurrency/rate limits.
- Bounded queues.
- Admission control.
- Cancellation propagation.
- Graceful degradation.
- End-to-end business outcome monitoring.

The objective is **keeping local faults from becoming system-wide outages**. Not every service needs to go down; independent capabilities should continue operating when data and policies permit.

## 23. Failure Drills: Designing Bounded Scenarios

Every scenario needs:
- Hypothesis.
- Environment and scope.
- Facilitator and observer.
- Injected dependency/failure.
- Traffic profile and duration.
- SLIs/SLOs and stop conditions.
- Rollback/abort plan.
- Data safety constraints.
- Expected outcomes.
- Post-drill action items.

Template:

~~~yaml
drill:
  name: payment-latency-degradation
  environment: staging
  hypothesis: order-api-remains-responsive
  injection:
    dependency: payment-sandbox
    behavior: latency
    delayMillis: 1800
    percentage: 40
  traffic:
    requestsPerSecond: 80
    durationMinutes: 10
  guardrails:
    maxErrorRate: 0.02
    maxDbConnections: 70
    stopOnDuplicatePayment: true
  expected:
    circuitBreaker: open-after-threshold
    userState: payment-pending-or-unknown
    recovery: gradual-probe-and-drain
~~~

This is an illustrative YAML structure, not a specific chaos tool schema. Translate into the syntax of your testing tooling.

## 24. Progressive Drill Levels

Advance incrementally:

1. **Unit/component fault injection:** mock timeouts, 429s, 5xxs, and connection resets.
2. **Integration drills:** slow down or restart broker/DB containers.
3. **Staging load tests:** representative traffic combined with dependency faults.
4. **Pre-production resilience tests:** node/pod/zone loss in production-like topologies.
5. **Production canary drills:** small scope, operational approval, explicit stop conditions, instant rollback.
6. **Game days:** cross-role incident playbook rehearsals focusing on communication and decision-making.

Never jump straight from unit tests to killing production dependencies. Fault scale must match observability, control, and recovery maturity.

## 25. Stop Conditions and Kill Switches

Halt a drill immediately when:
- Impact spreads beyond the permitted cohort/scope.
- Critical journey SLOs breach abort thresholds.
- Duplicate or lost transactions occur.
- Data correctness can no longer be verified.
- Out-of-scope dependencies suffer impact.
- Fault injection fails to roll back.
- Monitoring or facilitators lose visibility.
- Production resources approach safety limits.
- Real customers experience unapproved impact.

Kill switches must:
- Be tested beforehand.
- Have clear owners and permissions.
- Stop injection independently.
- Not depend on the failing dependency itself.
- Emit metrics confirming injection stopped.

Never keep a drill running just to gather extra data once a guardrail has been breached.

## 26. Controlled Recovery: Recovering Layer by Layer

When a failure occurs:
1. Stop the fault injection or faulty change.
2. Preserve evidence and timelines.
3. Throttle incoming traffic if the system remains overloaded.
4. Verify which dependencies have recovered and which stay degraded.
5. Inspect queues, pools, DBs, and downstream capacity.
6. Restore priority workloads partially.
7. Probe dependencies with low concurrency.
8. Ramp traffic incrementally.
9. Drain backlogs at a safe rate.
10. Reconcile business states and side effects.
11. Confirm SLO stability over a verification window.
12. Close the incident/drill and document lessons learned.

Never open full traffic merely because `/health` returns 200. Basic health checks rarely verify quotas, DB capacity, queue lag, or end-to-end transaction health.

## 27. Why Recovering Dependencies Still Cause Secondary Outages

When a provider returns:
- Thousands of queued retries fire simultaneously.
- Half-open circuit breakers allow too many probes.
- Consumers scale concurrency up simultaneously.
- Queue backlogs trigger traffic spikes.
- Cold caches push 100% of reads onto the DB.
- Connection pools reconnect en masse.
- Autoscalers add instances faster than dependencies can absorb.
- Overdue scheduled jobs fire all at once.

This is a **recovery storm**. Recovery requires rate limits and staged ramp-up.

Example:
~~~text
0-2 min: probe 1-2 requests/second
2-5 min: open 5% traffic if metrics stay healthy
5-10 min: increase 10-20% per step
After each step: verify latency, errors, pools, and backlogs
If metrics degrade: dial back traffic, open breakers, or pause consumers
~~~

Rates and durations are illustrative. Adjust to actual capacity and business deadlines; never follow a rigid clock schedule when metrics fail to stabilize.

## 28. Recovery Ordering and Dependency Readiness

A typical recovery sequence:
1. Core networking, DNS, and identity.
2. Databases and storage.
3. Brokers and control planes.
4. Core domain services.
5. API gateways and ingress traffic.
6. Async consumers and background workers.
7. Non-critical notifications, analytics, and batch jobs.

Exact ordering follows the dependency graph. Some consumers need DBs before brokers; services may boot yet remain unready until credentials refresh.

Distinguish probes:
- **Liveness:** is the process alive and able to make progress?
- **Readiness:** can this instance serve business traffic?
- **Startup probe:** has the application finished booting?
- **Dependency health:** are dependencies healthy with capacity?
- **Business readiness:** can critical journeys complete correctly?

Never fail liveness probes and restart pods repeatedly just because an external dependency is down. Restart storms make incidents worse. Readiness can stop traffic routing while the process remains alive for recovery.

## 29. Health Checks Must Not Generate Overload

Orchestrators and load balancers call health endpoints constantly. Running heavy DB queries, pinging every downstream, or exercising full workflows on every health probe turns health checks into a self-inflicted overload.

Design rules:
- Liveness checks internal process/runtime health—fast with minimal dependencies.
- Readiness checks ability to serve the relevant traffic class.
- Dependency checks use cached intervals or separate diagnostic endpoints.
- Never substitute health endpoints for monitoring/SLOs.
- Never restart all instances when a shared DB fails.
- Distinguish degraded from dead.

A service can be process-healthy while not ready for Payment operations. Use capability-specific readiness where platform and policy support it.

## 30. Autoscaling During Incidents

Autoscaling adds capacity with lag and hard constraints:
- Image pulls and JVM startups.
- Node provisioning.
- External provider quotas.
- DB connection growth.
- Broker partition counts.
- Downstream capacity.
- Scale-down stabilization windows.

Never scale solely on CPU if the bottleneck is the DB or an external provider. Better signals include queue depth/age, request concurrency, latency, and saturation—paired with max-replica caps and downstream guardrails.

During recovery:
- Cap maximum replicas carefully.
- Bound aggregate connection pools.
- Scale workers incrementally.
- Preserve minimum capacity for critical paths.
- Never scale down prematurely before backlogs drain.
- Re-check costs and capacity once stabilized.

## 31. Data Correctness During Overload and Recovery

During failures, response timeouts happen after transactions commit. Never assume "client timeout = failed transaction."

Required safeguards:
- Idempotency keys on side-effecting requests.
- Stable event IDs.
- Inbox/outbox patterns.
- State machines with `UNKNOWN`/`PENDING` for uncertain outcomes.
- Provider reconciliation.
- Transaction status queries.
- Audit trails.
- Controlled deduplication and replays.

Payment example:
1. Send authorize with idempotency key `K`.
2. Provider processes it, but the response drops.
3. Service cannot tell if authorize succeeded.
4. Do not issue a new request with a different key.
5. Query provider using `K`/reference.
6. Update state from verified results.
7. Escalate to manual review per policy if past deadline.

Never let client retries generate fresh payment attempts just because the first response dropped.

## 32. Queue Draining and Backlog Recovery

Suppose a backlog holds 600,000 events, consumers process 1,000 events/second, and producers add 200 events/second. Net drain rate is 800 events/second:

\[
\text{Drain time} \approx \frac{600000}{1000-200}=750\text{ seconds}
\]

Roughly 12.5 minutes assuming steady rates. Real drains face partition skew, retries, varying payload sizes, downstream latencies, and heterogeneous events.

Before scaling consumers up:
- Measure true processing rates.
- Verify DB/HTTP dependencies can handle higher load.
- Check event priorities and deadlines.
- Check remaining broker retention.
- Inspect poison messages and retries.
- Cap max concurrency.
- Monitor oldest event age and business completion.

Separate stale events by partition/tenant or prioritize critical workflows where contracts preserve required ordering and fairness.

## 33. Half-Open Circuit Breakers and Controlled Probing

When a breaker transitions to `HALF_OPEN`, never unleash full traffic at once. Allow only a few probes:
- Lightweight requests.
- Side-effect-free where possible.
- Short timeouts.
- Measure latency and error rates.
- Ramp concurrency only after multiple consecutive probe successes.
- Re-open immediately on any failure signal.

If probes hit a `/health` endpoint while business endpoints remain quota-exhausted or DB-blocked, breakers close prematurely. Probes must test the real dependency capability needed.

Never use synthetic health probes that trigger live payments or mutate production data.

## 34. Java/Spring: Timeouts and Circuit Breakers

Illustrative Resilience4j example bounding calls:

~~~java
@Service
class PaymentClient {
    private final WebClient webClient;

    PaymentClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("https://payment.example")
            .build();
    }

    @CircuitBreaker(name = "payment", fallbackMethod = "fallback")
    @TimeLimiter(name = "payment")
    public CompletableFuture<PaymentResult> authorize(
        PaymentCommand command
    ) {
        return webClient.post()
            .uri("/authorizations")
            .bodyValue(command)
            .retrieve()
            .bodyToMono(PaymentResult.class)
            .toFuture();
    }

    private CompletableFuture<PaymentResult> fallback(
        PaymentCommand command,
        Throwable error
    ) {
        return CompletableFuture.completedFuture(
            PaymentResult.pendingReconciliation(command.id())
        );
    }
}
~~~

Illustrative example; tune `TimeLimiter`/`CircuitBreaker` settings and exception predicates to your library version. Returning `PENDING` in a fallback is valid only when the business supports unknown states and reconciliation. Never return `PaymentAuthorized` or `PaymentRejected` just to suppress errors.

### 34.1. Illustrative Configuration

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      payment:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 700ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
  timelimiter:
    instances:
      payment:
        timeoutDuration: 900ms
        cancelRunningFuture: true
~~~

Values are illustrative. Align with upstream deadlines, latency distributions, provider SLAs, and cancellation semantics. Cancelling a `Future` does not guarantee the provider aborted side effects.

## 35. Java: Bounded Executors and Bulkheads

An executor with a bounded queue and explicit rejection policy:

~~~java
@Bean
Executor paymentExecutor() {
    return new ThreadPoolExecutor(
        12,
        12,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(80),
        new ThreadPoolExecutor.AbortPolicy()
    );
}
~~~

When the queue fills, new tasks are rejected instead of exhausting memory. Catch rejections and return appropriate statuses (`503`/`429`), or defer to async workflows if already accepted.

Never run side effects and only discover task rejection afterward. Admission control must happen before recording transactions, or explicit recovery states must exist.

### 35.1. Semaphore Bulkhead

~~~java
final class DependencyBulkhead {
    private final Semaphore permits = new Semaphore(20);

    <T> T execute(Callable<T> operation) throws Exception {
        if (!permits.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException(
                "Dependency concurrency limit reached"
            );
        }
        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }
}
~~~

Caps concurrency at 20 calls and waits at most 50 ms for a permit. Production systems need metrics for active permits, rejections, wait times, and timeouts, scoped per dependency/tenant.

## 36. Java: Illustrative Token Bucket Rate Limiter

Simple in-process token bucket:

~~~java
final class TokenBucket {
    private final long capacity;
    private final double tokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    TokenBucket(long capacity, double tokensPerSecond) {
        this.capacity = capacity;
        this.tokensPerNano = tokensPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsed = now - lastRefillNanos;
        tokens = Math.min(
            capacity,
            tokens + elapsed * tokensPerNano
        );
        lastRefillNanos = now;

        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
~~~

Single-process learning implementation. It does not synchronize limits across instances, enforce distributed quotas, or persist state. Production typically uses gateway/distributed rate limiters or atomic stores, handling clock skew, bursts, fairness, and race conditions.

## 37. Java: Tracking Overall Deadlines

Deadline model preventing retries past remaining budget:

~~~java
record Deadline(long endNanos) {
    static Deadline after(Duration duration) {
        return new Deadline(
            System.nanoTime() + duration.toNanos()
        );
    }

    Duration remaining() {
        long left = endNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0, left));
    }

    boolean expired() {
        return endNanos - System.nanoTime() <= 0;
    }
}
~~~

Before calling a dependency, bound the timeout by `remaining()`. Never start a retry if insufficient budget remains for a useful attempt.

`System.nanoTime()` is monotonic within one JVM process; across network hops, use explicit duration budgets or synchronized wire protocols rather than passing raw `nanoTime` values between machines.

## 38. Load Testing vs. Stress Testing

**Load test:** tests the system at expected target traffic and profiles.

**Stress test:** pushes load beyond design limits to locate saturation and breaking points.

**Spike test:** injects sudden traffic surges to observe autoscaling, queues, and caches.

**Soak test:** sustains load over long durations to expose memory leaks, pool leaks, disk growth, or backlog drift.

**Capacity test:** finds maximum throughput while still satisfying SLOs.

**Resilience/failure test:** combines load with dependency faults or resource loss.

Strong test plans combine multiple styles, each with its own objective. Stress testing does not replace soak testing; a system can survive short peaks yet fail sustained moderate load due to leaks.

## 39. Tiered Overload Scenarios

Practice matrix:

| Scenario | Load | Failure | Expected Behavior |
|---|---|---|---|
| Baseline | 1x | None | SLOs met |
| Target | 1x target | None | Capacity sufficient |
| Peak | 2x short burst | None | Headroom/autoscaling handles |
| Spike | 1x to 4x rapidly | None | Admission/queues remain bounded |
| Dependency slow | 1x | DB +500 ms | Timeouts/bulkheads protect system |
| Dependency down | 0.5x | Payment unavailable | Degrades and preserves valid states |
| Broker lag | 1x | Consumers throttled 70% | Backlog bounded and alerted |
| Recovery storm | Large backlog | Dependency recovers | Safe staged ramp-up |
| Soak | 0.8x extended | None | Zero leaks or creeping backlogs |

Multipliers are illustrative. Choose based on real traffic and environment capacity. Never blast 4x traffic into a shared staging environment used by other teams.

## 40. Controlled Chaos Engineering

Chaos engineering is not randomly killing processes continuously. It tests explicit resilience hypotheses via bounded fault injection.

Principles:
- Start in staging or small canaries.
- Inject one primary failure mode at a time.
- Establish baselines and metrics.
- Enforce blast-radius boundaries.
- Maintain tested kill switches.
- Assign monitoring owners.
- Never inject faults into unapproved external systems.
- Prepare stop and recovery procedures.
- Document findings and remediations.

Once organizational maturity grows, expand into game days or controlled production experiments under explicit policy, scope, and accountability.

## 41. Incident Runbook: Detection and Triage

When alerts fire:
1. Assess customer and business impact.
2. Determine start time and affected tenants/regions.
3. Inspect critical-journey SLIs.
4. Locate the bottleneck on the dependency graph.
5. Compare traffic, latency, and errors against baseline.
6. Check recent deployments and config changes.
7. Classify as overload, dependency failure, or data-correctness issue.
8. Take action to bound blast radius.
9. Log timeline and decisions.

Never start by restarting every service. Restarts temporarily clear certain resources while triggering dropped connections, consumer rebalances, cold-cache warm-ups, and recovery storms.

## 42. Runbook: API Overload

Reference sequence:
1. Enable or tighten admission control.
2. Pause non-critical workloads.
3. Cap concurrency and queue lengths.
4. Check thread/connection pool saturation.
5. Identify slow dependencies.
6. Open circuit breakers if thresholds warrant.
7. Add capacity only if the bottleneck itself scales.
8. Reserve capacity for health/status checks and critical transactions.
9. Restore traffic incrementally once SLIs stabilize.
10. Verify rejected requests returned clear status/idempotency guidance.

Never scale caller replicas when the bottleneck is a provider quota or DB. Scaling callers hammers the struggling dependency harder.

## 43. Runbook: Slow Database

1. Check query latencies, locks, CPU/IOPS, and replication lag.
2. Inspect pool active/pending counts and long-running transactions.
3. Pause non-critical reports/batches.
4. Throttle DB-writing consumer concurrency.
5. Protect connections for critical workflows.
6. Check slow queries and recent changes.
7. Avoid running heavy migrations/index builds mid-incident without evaluation.
8. Scale DB or storage only when the bottleneck and path are clear.
9. Resume consumers step by step.
10. Reconcile timed-out/unknown transactions.

Never blindly purge backlogs or kill transactions without knowing which committed and which side effects ran.

## 44. Runbook: Growing Broker Backlog

1. Identify lagging topics, consumer groups, and partitions.
2. Measure producer rates, consumer rates, and oldest event age.
3. Check for poison messages/DLQs.
4. Locate downstream bottlenecks.
5. Throttle producers if business policy allows.
6. Ramp workers step by step within DB/provider capacity.
7. Prioritize workflows per policy.
8. Forecast drain time.
9. Track deadline-expired events and reconciliation.
10. Close the incident only once lag/freshness stabilize and business states converge.

A full broker disk and consumer lag are different problems; distinguish storage retention, partition skew, and worker throughput.

## 45. Runbook: Partner Dependency Timeout

1. Check provider status, latency, and quotas.
2. Stop retry storms; enforce retry budgets.
3. Open circuit breakers per policy.
4. For read-only calls, use cache/fallbacks if freshness allows.
5. For side effects, transition to `UNKNOWN`/`PENDING`.
6. Query the provider by idempotency key/reference before new retries.
7. Switch to an alternate provider only if semantics and routing are verified.
8. Monitor backlogs and outbox age.
9. When the provider recovers, probe and ramp up gradually.
10. Reconcile all ambiguous transactions.

Never report `PaymentFailed` solely from a timeout; never report `PaymentSucceeded` without verification.

## 46. Controlled Recovery: Post-Recovery Checklist

- Dependency health and capacity verified.
- Credentials, DNS, and networking stable.
- Small probes succeed along real business paths.
- Circuit breakers transition through half-open safely.
- Request rates ramp up by cohort.
- Consumer concurrency ramps step by step.
- DB pools/CPU/locks and provider quotas monitored.
- Queue ages and outbox backlogs shrink.
- Retries spread via backoff/jitter.
- Caches warmed in controlled batches.
- Zero duplicate or lost transactions.
- SLOs and business outcomes stable over a sufficient window.
- Runbooks and incident timelines updated.

A `200` health endpoint is just one signal; verify actual capability and business correctness.

## 47. Game Days: Roles and Decision Practice

A game day typically involves:
- Incident commander: coordinates and decides.
- Service owner: inspects application behavior.
- Data owner/DBA: protects data and databases.
- Platform/SRE: infrastructure, networking, and capacity.
- Observer: logs timelines, questions, and decision delays.
- Communications owner: updates stakeholders per org process.

Small teams need fewer people, yet someone must clearly hold abort authority and data-verification responsibility.

Script:
1. Establish baseline load.
2. Inject latency into Payment sandbox.
3. Observe timeouts, breakers, and user states.
4. Increase load in a controlled manner.
5. Stop injection.
6. Let provider recover while backlog remains.
7. Execute probes and ramp-up.
8. Reconcile payment states.
9. End once SLOs and data correctness pass.
10. Review what worked and what failed.

Observers should not intervene to fix the system during drills unless a stop condition triggers; otherwise test observations become hard to interpret.

## 48. Measuring Recovery Time and Response Quality

Key milestones:
- TTD: time to detect.
- TTA: time to acknowledge.
- TTM: time to mitigate.
- TTR: time to restore service.
- Time to data convergence.
- Time to drain backlog.
- Time to close customer impact.

Distinguish service restoration from business recovery. APIs may return `200` again while 30,000 orders remain `UNKNOWN` or notifications await dispatch.

After a drill, ask:
- Which alerts fired too late?
- Which dashboards were missing?
- Where was decision authority unclear?
- Which runbook steps failed to work?
- What widened the blast radius?
- What triggered recovery storms?
- Which records required manual reconciliation?
- Do improvements have owners and deadlines?

## 49. Error Budgets and Feature-Shedding Decisions

If error budgets burn rapidly, teams may need to:
- Freeze unrelated releases.
- Disable best-effort features.
- Suspend batch/reporting jobs.
- Reserve capacity for critical journeys.
- Move eligible work to asynchronous paths.
- Pause experiments.

Never automatically disable core features solely because CPU is high. Base decisions on user impact, SLOs, and policy. Error budgets balance change velocity against reliability rather than serving as excuses to ignore incidents.

## 50. Anti-Patterns in Overload and Recovery

| Anti-Pattern | Consequence | Better Practice |
|---|---|---|
| Infinite retries | Amplifies load | Retry budgets, backoff, jitter |
| Excessively long timeouts | Exhausts threads/pools | Request-wide deadline budgets |
| Unbounded queues | Unbounded memory/latency | Bounded queues and admission control |
| Scaling callers when dependency dies | Overloads dependency harder | Bulkheads, breakers, rate limits |
| Restarting all instances | Restart/reconnect storms | Selective restarts, readiness probes |
| Closing breakers on green health | Recovery storms | Small probes and gradual ramp-up |
| Scaling consumers unboundedly | Overloads DB/providers | Scale within downstream capacity |
| Serving stale fallbacks for everything | Wrong business decisions | Semantics- and freshness-aware fallbacks |
| Shedding committed transactions | Lost state | Idempotency and reconciliation |
| Watching CPU only | Misses pool/queue/lock bottlenecks | Multi-dimensional saturation monitoring |
| Health checks calling every dependency | Adds load and restart storms | Separate liveness/readiness probes |
| Deleting backlogs to clear dashboards | Lost business events | Drain, replay, and reconcile |
| Undrilled kill switches | Cannot abort injection | Test abort paths beforehand |
| Lacking an observer | Lost timelines/evidence | Record decisions and metrics |
| Opening 100% traffic at once | Recovery storms | Canaries and staged ramp-ups |
| Checking only HTTP 200 | Unconverged data | Business SLIs and reconciliation |

## 51. Case Study: Slow Payment Provider

**Context:** Checkout receives 300 requests/second. Payment provider latency shifts from 300 ms to 4 seconds. Gateway timeout is 2 seconds.

Impact without protections:
- Order threads block waiting on the provider.
- Connection pools and executors back up.
- Clients retry.
- Payment provider receives multiplied attempts.
- Authorization outcomes turn ambiguous.
- Orders stall or duplicate.

Controlled design:
1. Bound Payment timeout to remaining request budget.
2. Bulkhead caps concurrent authorizations.
3. Circuit breaker opens when slow-call/failure thresholds trip.
4. API returns `PENDING`/`UNKNOWN` per contract.
5. Idempotency keys stay unchanged.
6. Reconciliation queries provider before retrying.
7. Notification/Analytics continue operating independently.
8. When provider recovers: run small probes, ramp traffic by cohort.
9. Reconcile all unresolved payment attempts.
10. Close incident only once order/payment states converge.

Metrics to track: Checkout p99, thread/connection wait times, provider attempt counts, duplicate captures, pending ages, and reconciliation duration.

## 52. Case Study: DB Overload From Consumer Scale-Out

**Context:** Broker has a 2-million-event backlog. Team scales consumers from 10 to 100, each opening a 10-connection pool to Orders DB.

Potential connection demand jumps from 100 to 1,000. The DB saturates, query latency spikes, and synchronous APIs degrade too.

Recovery:
- Cap consumer concurrency.
- Separate consumers with differing write patterns.
- Use batching and bounded pools.
- Throttle analytics/background loads.
- Scale DB if workload and constraints allow.
- Drain backlogs at net sustainable throughput.
- Monitor API latency alongside consumer lag.
- Never restore high concurrency until the DB stabilizes.

Lesson: broker throughput is not downstream capacity. Scale to the end-to-end bottleneck.

## 53. Case Study: Cache Outage Causing a Stampede

**Context:** Redis disconnects. All Catalog reads hit the DB directly. DB CPU and connection waits spike rapidly.

Mitigations:
- Circuit breaker on cache calls.
- Single-flight coalescing per missed cache key.
- Stale-while-revalidate for lag-tolerant data.
- Rate limits on heavy queries.
- Concurrency caps toward the DB.
- Temporarily degrade heavy recommendations/filters.
- Restore cache and warm keys in batches.
- Prevent all instances from reconnecting in a synchronized burst.

Verify cache key scoping by tenant/locale/permission. Cache fallbacks must never leak cross-tenant data or serve stale values for pricing/payments when prohibited by semantics.

## 54. Case Study: Broker Recovery After Outage

**Context:** Consumers were down for 20 minutes. Producers kept writing outbox rows; once the broker recovers, publishers and consumers accelerate simultaneously.

Plan:
1. Verify broker, partitions, retention, and ACLs.
2. Start publishers with rate caps.
3. Verify event IDs and ordering.
4. Start consumers at low concurrency.
5. Monitor DB/provider health and queue age.
6. Ramp incrementally within net capacity.
7. Quarantine poison messages.
8. Handle expired deadlines per business policy.
9. Reconcile pending workflows.
10. Conclude only when backlogs stabilize and freshness SLOs pass.

Never purge outboxes or DLQs just to shrink storage. Account for which events ran, which did not, and which need manual handling.

## 55. Practice Exercises

**Exercise A — Timeout Budget:** Client deadline 2 s, gateway 1.8 s, Order Service calls Inventory and Payment. Allocate budgets across connect, pool wait, response, and local work; explain why each layer's timeout must remain strictly below remaining deadline.

**Exercise B — Retry Amplification:** Client retries 3 times, gateway retries 2 times, service retries 3 times. Compute worst-case attempts under multiplicative nesting and redesign to cap workflow-wide retries.

**Exercise C — Circuit Breaker:** Payment hits 20% errors over a 50-request window with a 700 ms slow-call threshold. Propose minimum calls, failure/slow thresholds, and half-open probes aligned with SLOs.

**Exercise D — Bulkheads:** Order calls Inventory, Payment, and Recommendation. Partition concurrency/pools and explain how status endpoints stay responsive if Recommendation stalls.

**Exercise E — DB Overload:** Connection pool pending waits climb, DB CPU hits 95%, and consumer lag grows. Sequence actions to protect Checkout and drain backlogs without worsening DB saturation.

**Exercise F — Cache Stampede:** Redis outage sends 8x queries to DB. Propose single-flight, stale caching, rate limiting, and rules forbidding stale data usage.

**Exercise G — Provider Timeout:** Payment times out after dispatch. Define `UNKNOWN` state, idempotency keys, provider lookups, and preventing double capture.

**Exercise H — Recovery Storm:** Dependency recovers while 5,000 requests retry and 300,000 messages wait. Design probes, ramp-up, retry jitter, and consumer caps.

**Exercise I — Load Shedding:** Rank Checkout, Payment, Notification, Analytics, Recommendation, and exports by priority. Define status codes when shedding incoming requests.

**Exercise J — Broker Lag:** Producer emits 1,200 events/s, consumer processes 900 events/s, backlog sits at 540,000. Compute backlog growth rate, then compute drain time if producer throttles to 500 events/s while consumer holds 900 events/s.

**Exercise K — Failure Drill:** Write a staging drill plan injecting +500 ms DB latency, including baseline, injection, guardrails, stop conditions, and required metrics.

**Exercise L — Game Day:** Assign incident commander, service owner, DBA, SRE, and observer roles. Draft a timeline from alert to recovery and reconciliation.

**Exercise M — Health Checks:** A shared DB outage fails liveness across 20 services, causing orchestrator restart loops. Redesign liveness, readiness, and dependency health checks.

**Exercise N — Soak Test:** Running at 0.8x peak for 8 hours, backlog creeps upward despite steady request latency. Propose metrics, leak hypotheses, and how to prove service rate fell below arrival rate.

**Exercise O — Capacity:** API serves 250 requests/s at 200 ms average service time. Estimate concurrency using Little's Law, then list measurements needed to size real thread pools.

## 56. Failure Drill Preparation Checklist

1. Formulate one clear hypothesis.
2. Map the critical journey and dependency graph.
3. Choose a safe environment and scope.
4. Capture baseline metrics and traffic profile.
5. Define SLIs/SLOs, minimum sample sizes, and measurement windows.
6. Select a single primary failure mode.
7. Specify fault injection parameters and duration.
8. Set stop conditions and test kill switches.
9. Ensure test data and side effects remain safe.
10. Assign facilitator, owners, and observer.
11. Verify dashboards and alerts before injecting.
12. Prepare rollback/abort paths.
13. Record versions, configs, seeds, and datasets.
14. Execute step by step.
15. Archive metrics, timelines, and decisions.

## 57. Controlled Recovery Checklist

- [ ] Fault injection and faulty changes halted.
- [ ] Dependency health and capacity verified.
- [ ] Network, DNS, credentials, and quotas verified.
- [ ] New traffic throttled while overloaded.
- [ ] Queues, pools, DBs, and consumer lag inspected.
- [ ] Small-concurrency probes succeeded.
- [ ] Circuit breakers governed by half-open probes.
- [ ] Traffic and consumer concurrency ramped incrementally.
- [ ] Retries spread using backoff and jitter.
- [ ] Caches warmed in batches without stampedes.
- [ ] Backlogs drained within downstream capacity.
- [ ] Uncertain requests, payments, and events reconciled.
- [ ] Checked for duplicates, missing records, and invalid business states.
- [ ] SLOs and freshness confirmed over a stable window.
- [ ] Timeline, owners, and lessons documented.

## 58. Key Takeaways

- **Overload is a systems and queueing problem**, not merely high CPU.
- **Timeouts need cross-dependency budgets**, preventing requests from tying up threads indefinitely.
- **Retries can amplify load**; enforce retry budgets, backoff, jitter, and idempotency.
- **Circuit breakers** stop hammering failing dependencies; **bulkheads** bound blast radius.
- **Rate limiting, admission control, and load shedding** protect critical capabilities when demand exceeds capacity.
- **Graceful degradation** is safe only when fallbacks preserve domain semantics and freshness.
- **Queues do not create capacity**; cap backlogs, watch age, and protect downstream systems.
- **Health checks must not restart the entire fleet because an external dependency failed.**
- **A recovering dependency does not mean the system is safe**; recovery storms trigger secondary outages.
- **Recover step by step**: probe, ramp up, drain backlogs, and reconcile.
- **Timeouts do not prove failed side effects**; use `UNKNOWN`/`PENDING` and provider reconciliation.
- **Failure drills need hypotheses, baselines, guardrails, kill switches, and observers.**
- **Measure business recovery**, not just HTTP `200` responses returning.
- **Runbooks need owners and rehearsal**; an untested document proves no recovery capability.

A resilient microservices system is not one that never fails. It is one that **bounds queued work, stops faults from crossing service boundaries, preserves valid business state under ambiguous outcomes, and restores capacity at a pace dependencies can absorb**.
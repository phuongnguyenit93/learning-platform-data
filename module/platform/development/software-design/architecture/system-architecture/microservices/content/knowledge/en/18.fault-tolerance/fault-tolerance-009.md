# Backpressure and Queue Control Under System Overload

> **Scope:** Software Design Architecture → System Architecture → Microservices → Fault Tolerance. This document explains how to recognize, design, and operate **backpressure** together with **bounded queues** so a system stays stable when arrival rates exceed processing capacity.

## 1. Why Can Overload Crash an Entire Microservices Chain?

A request flowing through API Gateway → Order Service → Payment Service → database consumes connections, threads, memory, CPU, and wait time across multiple layers. When the incoming request rate exceeds the completion rate, requests pile up in queues or keep holding resources while waiting.

Without controls, a downward spiral typically occurs:

1. A target service slows down, stretching in-flight request durations.
2. Concurrency and queues grow; memory, thread pools, and connection pools gradually exhaust.
3. p95/p99 latency exceeds caller timeouts.
4. Clients or upstream services retry, injecting extra load right when the downstream is weakest.
5. Failures spread across multiple services even though the initial cause lay in a single dependency.

**Backpressure** is a mechanism allowing a consumer to signal or enforce capacity limits back to the producer, forcing send/intake rates to slow down, pause, or be rejected. **Queue control** bounds how many items may wait, how they are scheduled, how long they may wait, and what happens when full. Both work alongside concurrency caps, timeouts, and load shedding.

A queue only **absorbs short-term traffic spikes**; it creates no extra processing capacity. If inflow persistently exceeds outflow, a bounded queue eventually fills, while an unbounded queue drives latency and memory consumption upward without bound.

## 2. Load Model and Key Quantities to Understand

Notation:

- **λ (lambda):** arrival rate of work items, in requests/second or messages/second.
- **μ (mu):** average processing rate of one worker, in items/second.
- **k:** number of concurrent workers; steady-state capacity is roughly **C = k × μ**.
- **Q:** items waiting in the queue; **I:** items currently executing (in-flight).
- **Wq:** queue wait time; **Ws:** service execution time; **W:** total time from intake to response.
- **D:** request deadline or latency budget.

In a steady-state system, **Little's Law: L = λ_effective × W**, where `L` is the average number of items in the system; for the queue alone, **Lq = λ_effective × Wq**. This is a long-run average relationship and **does not guarantee p99** under bursts or highly variable processing times.

Example: 8 workers, each averaging 10 requests/second → `C ≈ 80` requests/second. If 120 requests/second arrive continuously, the 40 requests/second surplus adds roughly 2,400 queued requests per minute unless rejected or throttled at intake. A 24-request queue absorbs only about **24 / 40 = 0.6 seconds** of excess before filling. To keep the system alive under sustained overload, you must **limit admitted requests**, reduce work per request, or expand the real capacity of the bottleneck.

Distinguish **queue depth** from **oldest item age**. A queue with 50 items draining at 500 items/second can be healthy; a queue with 5 items whose oldest item is 40 seconds old in a 1-second SLA flow can be a severe incident.

## 3. Related Mechanisms and Their Scope

| Mechanism | Direct Goal | Typical Behavior |
|---|---|---|
| Backpressure | Match upstream speed to downstream capacity | Reduce demand, pause consumers, signal callers to back off |
| Bounded queue | Cap queued work and memory | When full, reject, pause intake, or throttle |
| Concurrency limit / bulkhead | Keep parallel tasks within budget | 32-permit semaphore per dependency; reject when exceeded |
| Rate limiting | Cap rate over time, user, or tenant | Token bucket, quota of 100 requests/second |
| Load shedding | Proactively drop work under overload | Prioritize critical traffic; return 503 early |
| Circuit breaker | Stop calling failing or abnormally slow dependencies | Open circuit, fail fast during recovery cooldown |
| Timeout / deadline | Cap how long a request holds resources | Cancel or stop waiting when budget expires |
| Autoscaling | Add workers/instances when platform headroom exists | Scale consumers by backlog, capped to protect the DB |

These mechanisms **complement one another**. Rate limits do not stop queues from filling if service times suddenly spike. Circuit breakers do not replace capping active concurrent requests. Autoscaling cannot fix a bottleneck caused by a database with finite connection limits.

## 4. Where to Place Backpressure in the Architecture

~~~text
Client / Mobile
    |
    v
API Gateway  -- rate limit, request deadline, 429/503
    |
    v
Order Service -- admission control, concurrency limit
    |                      |
    | bounded wait queue   | queue full -> reject early
    v                      v
Payment Service -------> Database / external API
    |
    +---- events ----> Broker (Kafka/RabbitMQ)
                            |
                        Consumer Service
                        pause/prefetch + worker pool
                            |
                         Database
~~~

Place controls **immediately ahead of scarce resources** (connection pools, worker pools, CPU-bound processors, third-party APIs) and at **intake boundaries** (gateways, queue ingresses, event producers). One layer protecting only itself is not enough if it still forwards unbounded load downstream.

For synchronous HTTP, the signal is usually an early **`429 Too Many Requests`** (quota/rate limit exceeded) or **`503 Service Unavailable`** (no remaining service capacity), with retry guidance when appropriate. For async processing, consumers can shrink batch fetch sizes, pause partitions, or limit unacknowledged messages. With Reactive Streams, subscribers request exact item counts they can process.

**Crucial insight:** A broker with a deep backlog does not automatically slow producers down. If producers keep pushing and the broker hits storage limits, you need producer quotas, rate caps, controlled error responses, or upstream load reduction.

## 5. Design Principles for Bounded Queues

### 5.1. Specify an Explicit Budget

Every buffer point needs at least:

- **Capacity:** max items/requests waiting; track both in-flight and queued work.
- **Wait budget:** how long work may wait before losing business value.
- **Overflow policy:** when full, reject, shed, coalesce, drop oldest, or reroute; never drop critical data by default.
- **Ordering / fairness:** FIFO, keyed, priority, or tenant-fair; verify whether starvation is possible.
- **Ownership / durability:** in-memory queues vanish on process crash; durable brokers still require proper acks and duplicate handling.
- **Observability:** measure queue length, oldest age, enqueue/reject rates, and completion rate.

Queues should store **compact references, job IDs, or bounded envelopes** rather than huge payloads or entire HTTP request objects. A queue of 5,000 items × 200 KB payload consumes roughly 1 GB for payload alone; object graphs and metadata push real usage higher.

### 5.2. Choose Overflow Policies by Business Semantics

| Work Type | Typical Appropriate Policy | What Must Be Guaranteed |
|---|---|---|
| Fast-response synchronous HTTP | Reject early with 429/503 | Release permits; do not hang requests |
| Critical payments / orders | Persist durably first, cap ingress, return job ID | Idempotency, traceability, no lost/duplicated transactions |
| Coalescible dashboard updates | Coalesce by key, keeping only latest state | Never lose items requiring per-event processing |
| Low-priority telemetry | Sample/drop under control | Count dropped records so incident signals are not hidden |
| Deferrable batch work | Durable queue + capped throughput | Monitor backlog age and completion deadlines |

Do not apply one blanket drop policy across payments, audit logs, and metrics. Where data must not be lost, **refusing new intake** must be communicated clearly so upstreams can persist safely and retry later.

### 5.3. Bounded Queues and Admission Control

Admit a request only when allocated capacity remains. Bound separately:

- **Max in-flight:** cap executing requests, typically via semaphores or bulkheads.
- **Max waiting:** cap requests allowed to queue briefly—typically far smaller than one minute's traffic.
- **Max wait duration:** cap time spent in queue; drop expired items before spending downstream effort.

Never park thousands of HTTP threads waiting indefinitely on a semaphore. In synchronous systems, **`tryAcquire` with a very short or zero timeout** is usually safer than a deep wait queue. Wait time also counts against response budgets and occupied threads.

### 5.4. Use High/Low Watermarks to Prevent Rapid Toggling

For example, with queue capacity = 100, pause intake at **`HIGH = 80`** and resume only when depth drops to **`LOW = 30`**. The gap creates **hysteresis**, preventing consumers from oscillating between pause and resume at a single threshold. Watermarks must account for in-flight items plus any extra items arriving from the current poll batch.

## 6. Sizing Queues and Deadlines from Real Capacity

A preliminary workflow:

1. Measure sustainable completion throughput **`C`**, service time p50/p95/p99, connection counts, and worker counts under realistic load.
2. Derive **deadline `D`** from the end-to-end SLO. Subtract network, downstream, and processing times to find the max allowable **`Wq`**.
3. Estimate initial queue size **`Q ≈ C × Wq`** (Little's Law at steady state near capacity `C`), then refine using load tests and tail latency.
4. Set **max in-flight** from CPU, DB connections, and downstream quotas. Sum across all replicas, not just one instance.
5. Enforce bounded admission, timeouts, overload responses, and retry budgets before considering larger queues.

Illustrative example:

| Parameter | Assumed Value |
|---|---:|
| Concurrent workers | 8 |
| Steady throughput per worker | 10 jobs/second |
| Capacity `C` | 80 jobs/second |
| Wait-time budget `Wq` | 0.3 seconds |
| Initial estimated `Q` | 80 × 0.3 ≈ 24 jobs |
| Spike arrival rate | 120 jobs/second |
| Surplus (`input − capacity`) | 40 jobs/second |

Try a queue around **20–24 items** rather than 2,000 if fast HTTP responses are the main goal. Under sustained 120 jobs/second load, you still must throttle or reject the ~40 jobs/second surplus beyond ~80 jobs/second. **`Q = 24` does not guarantee p99 queue wait = 300 ms**: service-time variance, scheduling, locks, and head-of-line blocking must be measured directly.

A stable configuration must respect **end-to-end deadlines**, e.g.:

~~~text
End-to-end deadline: 1,000 ms
  Gateway/network:      100 ms
  Queue/admission:      100 ms
  Service work:         450 ms
  Downstream request:   250 ms
  Safety margin:        100 ms
~~~

These numbers are allocation examples only. When remaining deadline is too tight, reject or abort early rather than calling downstream only to time out late. Evict expired items waiting in queues; if already executing, propagate cancellation where libraries and business logic support it.

## 7. Synchronous HTTP Implementation: Bounding Resources and Failing Fast

The Java 17 snippet below shows a **bounded worker pool** with 8 active tasks and at most 24 queued tasks. `Command`, `Result`, `OverloadedException`, and `process` represent application domain types to define in your project.

~~~java
import java.util.concurrent.*;

public final class BoundedJobService {
    private final ThreadPoolExecutor workers = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(24),
        new ThreadPoolExecutor.AbortPolicy()
    );

    public CompletableFuture<Result> submit(Command command) {
        CompletableFuture<Result> answer = new CompletableFuture<>();

        try {
            workers.execute(() -> {
                try {
                    answer.complete(process(command));
                } catch (Exception ex) {
                    answer.completeExceptionally(ex);
                }
            });
        } catch (RejectedExecutionException full) {
            answer.completeExceptionally(
                new OverloadedException("Worker queue is full", full)
            );
        }

        return answer;
    }

    private Result process(Command command) {
        // Business logic: must have its own downstream deadline.
        throw new UnsupportedOperationException("Implement application logic");
    }

    public void shutdown() {
        workers.shutdown();
    }
}
~~~

At the HTTP adapter, map `OverloadedException` to **503** when out of serving capacity; if the cause is a client quota breach, return **429**. Do not return **202 Accepted** by default unless the job has been durably persisted: HTTP 202 implies the work was durably accepted for deferred execution. Use 2xx for completed operations, and 202 with a job ID and status API only for durably persisted async jobs.

Example overload response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 2

{"error":"temporarily_overloaded","retryable":true}
~~~

Only send **`Retry-After`** when a sensible retry estimate exists; the 2-second value above is illustrative. Clients must bound retry attempts and total duration, use exponential backoff with jitter, and only automatically retry safe or **`idempotency key`**-protected operations. If 1,000 clients all retry immediately after 1 second, the server faces another overload wave.

Limitations of this worker-pool example: queued tasks still occupy memory; `CompletableFuture` timeouts do not automatically cancel tasks already submitted to the executor. In production, add enqueue-time deadline checks, task cancellation policies, instrumentation, graceful shutdown, and size pools to downstream capacity. Never spin up 100 threads if the connection pool or dependency safely handles only 20 concurrent requests.

## 8. Backpressure in Async Pipelines and Message Brokers

### 8.1. Kafka: Pause/Resume Must Pair with Bounded Processing

Kafka consumers must bound **polled record count**, **in-flight tasks**, **locally buffered records**, and **offset commits**. A processing outline:

~~~text
poll -> receive bounded batch -> enqueue bounded -> process -> commit after success
            |
         high watermark
            v
       pause(partitions) -- keep polling periodically for heartbeats
            |
       in-flight <= low watermark
            v
       resume(partitions)
~~~

Execution rules:

1. Tune **`max.poll.records`** to fit available local queue room and concurrency limits. A single poll can still deliver multiple records before pause takes effect; ensure capacity to safely hold the entire batch.
2. When full, call **`consumer.pause(assignment)`** to stop fetching from overloaded partitions; **keep polling periodically** to maintain group membership and handle rebalances. Never freeze the poll loop waiting for workers to drain.
3. **Commit offsets only after successful processing** matching your delivery guarantee. When processing concurrently within a partition, track contiguously completed offsets; never commit past records still in flight.
4. Make consumers idempotent because crash or rebalance replays can redeliver messages. Scaling consumers does not automatically add partitions.
5. Route poison messages to retry topics/DLQs after bounded attempts; distinguish transient errors from invalid payloads. Track DLQ rate and causes.
6. During prolonged pauses, monitor consumer lag, lag age, **`max.poll.interval.ms`**, rebalance frequency, and business deadlines. Pausing protects local memory—it does not drain broker backlogs.

Control logic sketch (pseudocode, not full Kafka code):

~~~text
HIGH = 80; LOW = 30

loop:
    consumer.poll(shortTimeout)  // even when paused; maintain group activity
    if queuedPlusInFlight >= HIGH:
        consumer.pause(assignedPartitions)
    else if queuedPlusInFlight <= LOW:
        consumer.resume(assignedPartitions)

    dispatch only while local bounded capacity remains
    commit only offsets whose processing is durably complete
~~~

Production logic must safely handle records returned by the poll right before pausing, per-partition backpressure, rebalance callbacks, and ordering constraints; **never drop records** by discarding them when a local queue is full.

### 8.2. RabbitMQ: Prefetch, Manual Ack, and Requeue

With RabbitMQ, set **`basic.qos(prefetchCount)`** to cap unacknowledged deliveries held by a consumer—e.g., `prefetch = 16` when the worker pool handles 16 concurrent tasks. Use manual acks **only after business work succeeds**. On retryable failures, use bounded delayed redelivery/backoff; never create an infinite **`nack → immediate requeue → nack`** loop. Route unprocessable messages to a DLQ with error context while monitoring unacked counts, ready queue depth, redelivery rates, and message age.

### 8.3. Backpressure in Reactive Streams

In demand-driven pipelines, subscribers signal how many items they can accept via **`request(n)`**; publishers must not emit beyond outstanding demand. When composing operators, cap concurrency and prefetch:

~~~java
Flux.fromIterable(commands)
    .limitRate(32)
    .flatMap(command -> callDownstream(command), 8, 16);
~~~

In this Reactor snippet, **8** caps concurrent active inner publishers and **16** sets `flatMap` prefetch. Size these limits to downstream capacity. Internal stream backpressure **does not automatically cross HTTP endpoints, brokers, or external APIs** unless boundary adapters translate demand into intake limits.

If you invoke blocking downstream calls on an event-loop thread, backpressure cannot rescue a blocked event loop. Use proper non-blocking clients or offload blocking work to a dedicated bounded scheduler.

## 9. Load Shedding, Fairness, and Prioritization

Once over limits, **early rejection** yields higher successful throughput than accepting everything and letting all requests time out. Prioritize work by SLA while preventing low-priority traffic from starving indefinitely.

Example admission budget split for a critical API:

- 60% capacity reserved for low-deadline interactive requests.
- 30% capacity for high-reliability background business flows.
- 10% capacity for maintenance or best-effort tasks; can be throttled temporarily during incidents.

These ratios are illustrative only. Combine **per-tenant concurrency budgets**, weighted fair queues, and a shared reserve pool. If tenant A sends 10,000 requests, do not let a single FIFO queue force tenant B with 10 requests to miss its deadline. When using priority queues, add aging or quotas to avoid starvation.

Safe shedding tactics include serving approved cached responses, skipping non-essential enrichment, shrinking batch sizes, lowering refresh frequencies, and deferring non-urgent jobs. Never skip authentication, authorization, payment ledger writes, or mandatory audits just to shave latency.

## 10. Observability: Measuring Both Pressure and Outcomes

Minimal metrics per queue, dependency, and instance:

| Metric | Interpretation | Signal to Investigate |
|---|---|---|
| `queue_depth` | Waiting items | Climbing steadily despite constant arrival rate |
| `queue_oldest_age_seconds` | Wait time of the oldest item | Approaching or breaching SLA/deadline |
| `in_flight` | Currently executing work | Pinned near bulkhead limit for extended periods |
| `worker_utilization` | Worker busy ratio | Stuck at 100% or oscillating abnormally |
| `accepted_total` / `rejected_total` | Intake and rejection rates | Sharp jump in rejections, especially per tenant |
| `dequeue_rate` / `completion_rate` | Processing and completion capacity | Completion drops while traffic stays unchanged |
| `queue_wait_seconds` p95/p99 | Queue tail latency | Exhausting budget before execution even begins |
| `request_latency_seconds` p95/p99 | End-to-end latency | Breaching SLO as backlog grows |
| `timeout_total` / `retry_total` | Timeouts and retry amplification | Retries growing faster than original requests |
| `downstream_pool_active` / `pending` | Connection or client pool pressure | Pool saturated; operations waiting on connections |
| `consumer_lag` / `lag_age` | Kafka consumer backlog | Lag age rising faster than drain speed |
| `messages_unacked` / `DLQ` | RabbitMQ or job reliability | High unacked counts, recurring poison messages |

**Break down by service, endpoint, queue, and outcome**, avoiding raw request IDs, user IDs, or unique keys in metric labels to prevent cardinality explosions. Use sampled traces/logs for individual request debugging. Useful dashboards plot **incoming rate, accepted rate, completed rate, rejection rate, queue age, and p99 latency** on a shared timeline.

Alert on impact rather than a single arbitrary queue depth. For instance: oldest age exceeds 50% of budget for 5 minutes **and** completion rate lags ingress; or error budget/SLO burn is accelerating. For batch systems, alert on deadline risk or estimated backlog drain time; for sync APIs, monitor p99 latency alongside 503/429 rates.

## 11. Designing Retries and Timeouts Without Amplifying Load

A 3-layer call chain where each layer retries 3 times can generate **3 × 3 × 3 = 27 calls** to the leaf dependency in the worst case. Designate one retry owner instead of letting every layer retry independently. Apply:

1. **Bounded retries:** cap attempt count, total time, and system-wide retry budgets.
2. **Exponential backoff + full jitter:** avoid synchronized retry waves.
3. **Deadline propagation:** child requests must never run past the parent's remaining time.
4. **Idempotency:** payment/order `POST`s require keys or deduplication if retried; timeouts do not prove the server did not execute the transaction.
5. **Circuit breaker + admission:** fail fast on broken dependencies; when recovering, ramp retries gradually instead of draining the entire queue instantaneously.
6. **`Retry-After` / server hints:** honor where appropriate, without creating a fixed wake-up timestamp that synchronizes every client.

A client-side timeout alone may only stop waiting for the reply while server work continues. Enforce application-level cancellation, DB query timeouts, and deadline checks to genuinely reclaim resources.

## 12. Autoscaling and Recovering from Overload

Autoscaling should consider **queue age, backlog drain time, CPU, memory, and dependency saturation** rather than scaling solely on queue depth. Given backlog `B` and positive net drain rate (`completion − incoming`), approximate drain time is **`B / (completion − incoming)`**. If net drain is zero or negative, the backlog will never clear on its own.

When scaling consumers from 4 to 20 instances, account for Kafka partition count, aggregate DB connections, partner API quotas, cold starts, and rebalance pauses. If the DB supports at most 200 concurrent queries, scaling consumers endlessly just shifts the bottleneck to the DB. Cap aggregate concurrency at the DB tier while keeping sensible worker headroom within dependency limits.

Recovery sequence: stabilize the dependency → keep shedding/limits active → gradually restore admission → monitor oldest age and p99 → drain backlogs under control. Never throw open all intake gates the instant CPU dips; doing so can trigger a secondary overload wave.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded queues for fear of losing requests | OOM, unbounded latency growth | Bound queues; use explicit errors or durable storage |
| Queues oversized relative to deadlines | Requests expire before execution | Size by wait budget and oldest age |
| Immediate retry on 503 | Retry storm amplifies load | Backoff, jitter, retry budget, idempotency |
| Retrying at every layer | Call counts multiply exponentially | Assign a single retry owner |
| Worker pool larger than downstream connection capacity | Connection waits, cascading timeouts | Size bulkheads to actual dependency capacity |
| Stopping Kafka `poll` completely after `pause` | Lost group membership or rebalances | Keep polling periodically and manage poll intervals |
| Committing offsets right on enqueue | Crashes lose unfinished work | Commit only after durable completion |
| Infinite immediate RabbitMQ requeue | Poison-message loop | Delayed bounded retries and DLQ |
| Measuring only queue depth | Misses stalled old messages | Measure oldest age, throughput, and p99 |
| Autoscaling without checking the database | Drives heavier load onto the bottleneck | Cap cluster-wide concurrency and load-test |
| Dropping tasks with zero metrics | Silent data loss | Count dropped/rejected tasks by business class |
| Blocking an event loop in Reactive Streams | Stalls entire pipeline | Non-blocking I/O or bounded blocking schedulers |

## 14. Load and Failure Test Scenarios

Load tests must create **real overload** and verify overload behavior rather than only measuring peak throughput:

1. **Baseline:** run below capacity (e.g., 40 requests/second with `C ≈ 80`), recording p50/p95/p99, queue waits, and resource usage.
2. **Near saturation:** ramp to ~80 requests/second, watching queues and completion times; verify true sustainable capacity rather than relying on formulas.
3. **Sustained overload:** hold 120 requests/second long enough to confirm queues stay **bounded**, rejections rise cleanly, no OOM occurs, and admitted requests meet targets where possible.
4. **Burst:** inject high load for 1–2 seconds then drop to baseline; verify queues absorb the burst within latency budget and drain cleanly.
5. **Slow dependency:** deliberately inject DB/external API latency; confirm bulkheads, breakers, and deadlines isolate unrelated APIs.
6. **Retry storm:** have many clients hit 503 simultaneously; verify backoff/jitter and retry budgets prevent excessive traffic amplification.
7. **Worker crash / rebalance:** kill a consumer mid-flight; verify ack/commit and idempotency prevent data loss or duplicate effects.
8. **Recovery:** restore dependency health; verify backlog drain rate, p99, oldest age, and concurrency caps while reopening intake.

Exact pass criteria depend on SLOs, but at minimum prove: **resources stay bounded, nothing accumulates indefinitely, overload errors are explicit, critical tasks are not silently lost, and the system self-recovers as load drops**. Distinguish expected controlled shedding errors from uncontrolled timeouts or OOM crashes.

## 15. Quick Strategy Selection Guide

**For synchronous APIs:** prefer tight in-flight caps near dependencies, zero or tiny queues, explicit deadlines, and early HTTP 429/503 responses. Avoid holding requests in RAM longer than clients are willing to wait.

**For mandatory jobs:** accept work **only after durable persistence**; return a job ID, cap producer/consumer throughput, enforce proper acks/commits and idempotency. Track queue age rather than message counts alone.

**For data streams:** use demand/`request(n)`, cap per-operator prefetch and concurrency, and translate pressure across HTTP/broker boundaries. Define overflow policies per data type.

**For multi-tenant systems:** add per-tenant quotas and fairness, reserve critical capacity, and guard shared dependencies. Compute limits cluster-wide.

**If frequently overloaded:** before enlarging queues, profile the bottleneck with data; trim non-essential work, optimize the critical path, scale capacity within downstream limits, and implement explicit rejection/deferral policies.

## 16. Microservice Implementation Checklist

- [ ] Identified the scarcest dependency, sustainable throughput, max in-flight, and end-to-end deadline.
- [ ] Set finite capacity per queue and separate caps on active tasks; verified aggregate across all replicas.
- [ ] Defined business-aligned overflow policies; chose 429/503, durable jobs, or controlled shedding.
- [ ] Implemented timeouts, cancellation, and deadline propagation so expired work stops consuming resources.
- [ ] Isolated retry policies with backoff/jitter, retry budgets, and idempotency.
- [ ] For brokers, designed prefetch/pause/resume, manual ack/commit, replays, bounded retries, and DLQs.
- [ ] Added metrics for queue depth, oldest age, accepted/completed/rejected, in-flight, p99, lag, and dependency pools.
- [ ] Tested bursts, sustained overload, slow downstreams, crashes/rebalances, and backlog recovery.
- [ ] Wrote runbooks: when to shed ingress, when to scale, when to reopen, and who owns backlogs.
- [ ] Confirmed limits never silently drop mandatory data and keep critical services available.

**Principle to remember:** Accept only as much work as the system can complete within its **committed time and resource budgets**. During prolonged overload, bounded rejection or deliberate deferral protects the entire microservices chain far better than letting queues grow unchecked.

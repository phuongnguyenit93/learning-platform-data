# Rate Limiting and Backpressure When Receivers Are Slow in Microservices

## Learning Objectives

Asynchronous communication lets producers dispatch work without waiting for consumers to finish every task. Queues, topics, and message brokers absorb short traffic spikes; however, **accepting a message into a queue does not mean receivers have enough capacity to process it**. When producers generate work faster than consumers finish, backlogs grow, data turns stale, broker memory or storage can exhaust, retries can surge, and business tasks miss deadlines.

This lesson clarifies two closely related yet distinct mechanisms:

- **Rate limiting:** Setting or throttling the volume of requests/messages accepted, sent, or processed per unit time; e.g., 500 requests/second on an API or 200 messages/second to a dependency.
- **Backpressure:** A mechanism allowing receivers or intermediate layers to signal upstream that consumption capacity hit its limit, thereby **slowing, pausing, deferring, or rejecting** new work creation rather than piling up unbounded queues.

**Key takeaway:** Queues **buffer load**; backpressure **prevents ingress rates from outpacing end-to-end capacity and budgets**. An unbounded queue is not a backpressure solution.

After this lesson, learners can:

1. Distinguish **throughput**, **arrival rate**, **service rate**, **concurrency**, **queue depth**, **consumer lag**, **message age**, **latency**, and **backlog growth**.
2. Compute backlog growth/drain from arrival vs. processing rates and decide when admission control or worker scaling is needed.
3. Explain token bucket, leaky bucket, fixed/sliding windows, concurrency limiters, bounded queues, pull-based demand, prefetch, and consumer pause/resume.
4. Design backpressure across **producer → broker → consumer → database/external API**, not at a single point.
5. Distinguish **slowing down**, **bounded buffering**, **delayed retries**, **rejection**, **coalescing updates**, **intentional dropping**, and **dead-letter queues** by business meaning.
6. Analyze trade-offs in ordering, retries, ACKs, idempotency, TTLs, SLAs/SLOs, scalability, and fairness.
7. Use metrics, load tests, and failure injection to verify behavior under slow consumers, failing dependencies, or traffic bursts.

**Context:** Belongs to **Asynchronous Communication** in Microservices architecture. Examples use ordering, payment processing, notifications, and telemetry. Not every example suits every domain; in particular, **never silently drop messages representing financial transactions or customer entitlements**.

## 1. Why a Long Queue Does Not Prove a Healthy System

Suppose Order receives 900 order events per second and writes them to a broker. An Inventory consumer group sustainably processes only 600 events per second. For the first few minutes, the order creation API returns quickly, the broker accepts messages, and API dashboards look green. Yet 300 extra messages accumulate every second.

~~~mermaid
flowchart LR
    U["Client / Order"] -->|900 message/s| B[("Message Broker\nGrowing backlog")]
    B -->|600 message/s| I["Inventory Consumer"]
    I --> DB[("Inventory DB")]
    M["Metrics / Alert"] -. "queue age, lag, error" .-> B
    CTRL["Admission control"] -. "slow down or reject" .-> U
~~~

Sustained mismatch:

- Arrival rate **λ = 900 messages/s**.
- Sustainable processing rate **μ = 600 messages/s**.
- Backlog grows by roughly **λ − μ = 300 messages/s**, before counting retries and failed messages.
- After 5 minutes, backlog grows by roughly **300 × 300 = 90,000 messages**.
- At 2 KB average payload, raw message data alone totals roughly **180 MB** (decimal), excluding metadata, replication, indexes, log segments, and broker overhead.
- If the producer drops to 200 messages/s while the consumer maintains 600 messages/s, ideal drain speed is **400 messages/s**, needing roughly **90,000 / 400 = 225 seconds** to drain that backlog.

This is an idealized calculation: real throughput depends on partitions, error handling, database locks, I/O, payload sizes, and whether consumers hold steady speed. Yet the conclusion is clear: **even if zero messages are lost, users may receive outcomes too late to matter**.

### Three Goals to Separate

1. **Acceptance:** Does the system accept requests and persist them durably per contract?
2. **Processing:** Is work running fast enough and preserving invariants?
3. **Completion:** Does the business workflow reach a terminal state within user-acceptable deadlines?

An API returning `202 Accepted` in 20 ms while most orders take 30 minutes to confirm is not responsive if the product promises confirmation within seconds. Backpressure protects **completion SLOs**, not just CPU.

## 2. Core Concepts and Units

### 2.1. Arrival Rate vs. Processing Rate

**Arrival rate (λ):** Number of messages or requests crossing a boundary per unit time; measurable at API gateways, producers, broker topics, queues, or consumers.

**Service/processing rate (μ):** Number of messages **successfully completed** per unit time. Counting polls or reads is not equivalent to successful completions.

A service might poll 1,000 messages/s while committing only 300 messages/s. Mistaking poll rate for throughput reports green health while unACKed in-flight work balloons.

### 2.2. Queue Depth, Lag, Message Age, and End-to-End Latency

| Quantity | Meaning | Watch-Out |
|---|---|---|
| **Queue depth / ready messages** | Jobs waiting in a queue | Does not always include messages currently held by consumers |
| **Unacked / in-flight messages** | Messages delivered to workers awaiting completion confirmation | High unacked counts can reflect slow consumers or oversized prefetch |
| **Consumer lag** | How far behind log end a consumer sits in log-based systems | Offset lag does not directly equal remaining business work across all commit schemes |
| **Oldest message age** | Age of the oldest unfinished message | More important than depth when SLOs are deadline-driven |
| **Queue wait time** | Time from enqueue to processing start | Can be huge even when per-job execution time is tiny |
| **Processing latency** | Time a worker spends on one attempt | Excludes queueing waits and retries |
| **End-to-end completion time** | From initial request receipt to business completion | Metric tied directly to user experience and commitments |
| **Retry amplification** | Extra attempts generated by errors/retries | One logical operation can spawn many attempts |
| **Saturation** | CPU, memory, pools, locks, I/O, or dependencies nearing limits | Can hit a DB ceiling even while consumer CPU remains low |

A queue depth of 1,000 can be normal at 100,000/s throughput with tiny jobs, or catastrophic when consumers process 2/s and messages expire in 5 minutes. **Never judge health by queue length alone.**

### 2.3. Concurrency Does Not Equal Throughput

Concurrency is how many tasks execute simultaneously. Throughput is how many tasks complete per second. Raising concurrency helps when tasks are I/O-bound and dependencies have spare capacity; however, when databases lock, connection pools fill, or shared resources saturate, adding workers can **lower throughput** due to contention and timeouts.

For instance, suppose one worker averages 100 ms per independent task. Ideally, 10 slots yield ~100 tasks/s. Yet if all 10 contend on one DB lock or a provider caps at 20 requests/s, real throughput drops sharply.

### 2.4. When Does Little's Law Apply?

For a system near steady state, a useful relation is:

**L = λ × W**

Where:

- L is average number of jobs inside the system;
- λ is average completion throughput under those conditions;
- W is average time a job spends in the system.

At steady 100 requests/s with 0.25 seconds average residence time, roughly 25 requests are present on average.

**Do not apply Little's Law as a guarantee when queues grow unboundedly**: if arrival rate exceeds processing capacity over time, the system is not in steady state; both L and W grow over time. To assess overload, first compare arrival vs. completion rates and message age, then measure actual latency.

## 3. How Do Rate Limiting and Backpressure Differ?

**Rate limiting** typically enforces a fixed quantitative bound, such as:

- At most 100 requests/second per tenant.
- Send at most 50 payment commands/second to a payment provider.
- Each account can submit at most 20 export jobs/minute.
- Admit at most 200 events/second into a quota-constrained service.

**Backpressure** is a capacity-driven feedback loop that can dynamically adjust effective rates based on receiver state. When consumers slow down, queue age rises, or resource saturation appears, upstream throttles; when spare capacity returns, rates ramp back up.

A system with a **fixed 500/s rate limit** while consumers only sustain 100/s will still grow an unbounded backlog. Conversely, a consumer using **demand/credits** that requests more only as slots open achieves natural backpressure without relying on static numbers everywhere.

### 3.1. Response Levels

| What Upstream Sees | What Upstream Must Do |
|---|---|
| Consumer has spare capacity | Proceed within limits |
| Consumer in-flight filling up | Slow down or lower prefetch/concurrency |
| Broker queue nearing thresholds | Slow producers, pause intake, or fail admission |
| Dependency returns 429/rate limit | Honor `Retry-After`, cap send rate |
| Business deadline already passed | Stop pushing futile work; transition state appropriately |
| Unprocessable error messages | Quarantine via DLQ/runbook; no infinite hot retries |
| Contract permits lossy data | Drop/sample/coalesce per explicit policy |
| Data must never be lost | Never silently drop; persist durably, reject explicitly, or shift responsibility |

### 3.2. Pressure Propagation Diagram

~~~mermaid
flowchart LR
    P["Producer / API"] --> Q[("Bounded queue / broker")]
    Q --> C["Consumer workers"]
    C --> D[("Database / downstream")]
    D -. "429, latency, saturation" .-> C
    C -. "fewer credits / lower prefetch" .-> Q
    Q -. "queue age, capacity, publish throttle" .-> P
    P -. "429/503/conditional 202 or admission control" .-> U["Caller"]
~~~

In practice, brokers do not always propagate backpressure automatically to producers. Establish explicit conventions: producers monitor lag/oldest age, gateways enforce admission control, brokers enforce quotas or publisher confirms, workers pause intake when full, etc.

**Lesson:** Backpressure must cross the right boundaries; throttling only consumer concurrency makes queues grow longer unless producers slow down too.

## 4. Causes of Slow Receivers

Not every slowdown is "consumers need more replicas." Diagnose causes before scaling:

| Cause | Typical Symptoms | Mitigation |
|---|---|---|
| Heavy CPU-bound work | High CPU, rising processing time | Optimize algorithms, profile, scale workers if capacity exists |
| Database locks/contention | Low/moderate worker CPU, rising p99 query latency | Reduce concurrency, optimize transactions/indexes, shard workload |
| External API rate limits | Frequent 429s or `Retry-After` | Cap outbound rate, quotas, delays; avoid hot retries |
| Exhausted DB/HTTP pools | Rising pool wait queues and timeouts | Bounded concurrency, size pools to real capacity |
| Broker partition bottleneck | One partition lags heavily while others stay low | Key-based partitioning, handle hot keys, preserve needed order |
| Large message payloads | High serialization/I/O, saturated network | Cap payload sizes, pass references if needed, trim payloads |
| Event schema or poison messages | One group of events retries nonstop | DLQ per policy, fix data/contract, controlled replay |
| Consumer restarts/rebalances | Processing pauses, oscillating lag | Inspect lifecycle, partition assignment, avoid blocking poll loops |
| Downstream outage | Rising error rates, dense retries | Circuit breaker, backoff, curb intake, reconcile |
| Bad ACK policy | Rising unacked counts or duplicate loops | ACK after commit, cap prefetch, handle redelivery |

**Diagnose sustainable capacity** via completed business operations/s under steady load, not by counting broker reads.

## 5. Three Places to Apply Rate Throttling

### 5.1. At the Producer or API Ingress

This is the ideal spot to reject excess work before incurring downstream cost. For instance, expensive report generation can reject with **`429 Too Many Requests`** or **`503 Service Unavailable`** plus retry guidance once quotas/capacity are exceeded.

If an API returns **`202 Accepted`**, enforce matching durability and recovery commitments. Never return Accepted and silently drop the request because a queue is full.

Multi-tenant apps can rate-limit **per tenant**, **per customer**, **per operation type**, and **globally** so one customer cannot starve all capacity. Guard against callers bypassing limits across multiple connections or instances.

### 5.2. At the Broker/Queue

Tools available:

- Queue size caps or retention limits;
- Producer quotas, publisher flow control, or broker-side throttling;
- Dedicated queues/topics for distinct workloads;
- TTL, max age, and DLQs per contract;
- Partitions/consumer groups matching ordering needs;
- Telemetry for lag, oldest message age, and publish failures.

Brokers isolate producers and consumers **across bounded fluctuations**, yet if producers continuously outpace consumers, the broker eventually exhausts storage or retention windows.

### 5.3. At the Consumer and Downstream Dependencies

Consumers should accept only as much work as they have capacity for. Cap:

- Messages held **in-flight**;
- Active tasks inside executors;
- Concurrent calls to DB / payment providers;
- Batch sizes processed at once;
- Local buffers between poll loops and workers;
- Concurrent retry executions.

Raising concurrency when backends are already saturated worsens things. Lowering prefetch or pausing fetches keeps active work steady.

## 6. Rate-Limiting Algorithms

### 6.1. Fixed Window

Permits up to N requests within a fixed interval, e.g., 1,000 requests per minute.

**Pros:** Simple, easy to explain and store counters.  
**Cons:** Boundary bursts: 1,000 requests at the end of minute 1 plus 1,000 at the start of minute 2 creates 2,000 requests in a tiny window.

Suits coarse quotas where short bursts are tolerable.

### 6.2. Sliding Window

Estimates or counts requests over a rolling window (e.g., last 60 seconds) to smooth boundary spikes.

**Pros:** Fairer over rolling intervals.  
**Cons:** Higher storage/update cost; approximate vs. exact algorithms have distinct trade-offs.

### 6.3. Token Bucket

Bucket refills at **`r` tokens/second**, holding up to **`B` tokens**. Each request consumes tokens; if empty, requests wait or are rejected.

Example **`r = 300/s, B = 600`**:

- After being idle long enough, can admit a burst up to ~600 requests (at 1 token each).
- Once burst tokens drain, steady rate holds near 300 requests/s.
- Above limit, admission control rejects or queues with bounds.

**Pros:** Permits reasonable short bursts while capping long-term rate.  
**Watch-out:** `B` dictates burst pressure; `r` must match real capacity and downstream limits. An oversized bucket can still swamp a DB for several seconds.

### 6.4. Leaky Bucket / Paced Output

Requests enter a bucket/queue and drain at a nearly constant pace.

**Pros:** Smooths outbound traffic, helpful for provider rate limits.  
**Cons:** Must decide whether a full bucket waits or rejects; an unbounded queue simply shifts trouble to latency and memory.

Literature defines leaky bucket in two ways; specify clearly in designs whether you mean **shaping** or **policing**, and how large the buffer is.

### 6.5. Concurrency Limiter

Caps maximum **K concurrent tasks**, rather than requests/second. When every message consumes a DB connection or external API call, K directly bounds resource usage.

For instance, if a provider allows 20 concurrent requests while your consumer pool has 100 workers, enforce **outbound concurrency limit = 20** or lower. Never let 100 workers open 100 connections merely because messages sit in the broker.

**Rate and concurrency are complementary axes:** 20 concurrent slots at 50 ms latency yield very different throughput than 20 concurrent slots at 5 seconds. When dependencies slow down, concurrency caps naturally lower throughput.

### 6.6. Adaptive Limits

Limits adjust dynamically from CPU, p95/p99 latency, error rates, queue age, or downstream signals. Typically **ramp up gradually when healthy, drop quickly on overload**, using hysteresis to prevent oscillation.

Never let a controller automatically increase concurrency just because lag is high while the DB is overloaded. **Distinguish worker shortage from downstream saturation.** Complex algorithms need fallbacks and safety floors when metrics lag or go missing.

## 7. Bounded Queues: Buffers Must Have Limits

An unbounded local queue may seem to absorb spikes smoothly in short load tests, yet when producers outpace consumers for minutes, memory climbs until GC pauses or OOMs hit.

Good designs define:

- Caps on **message count**, and for large payloads, **byte size**.
- Maximum **in-flight + queued** items.
- Full-queue policy: **bounded block**, **reject**, **pause upstream**, or **intentional drop**.
- Maximum message age before work loses value.
- Priority/fairness and per-tenant queue caps.
- For in-memory buffers, what happens on process restart?
- For broker buffers, do broker quotas and recovery plans exist?

### Policies When Full

| Policy | When Suitable | Risk |
|---|---|---|
| Wait with timeout | Caller has time budget and waiting helps | Holds connections/threads; can propagate overload upstream |
| Pause poll/fetch | Consumer proactively slows intake | Must keep broker heartbeats/leases alive and manage assignments |
| Return 429/503 or busy signal | Upstream can back off and retry later | Must convey `Retry-After` and avoid retry storms |
| Offload to durable queue | Need durable intake and deferred execution | Queue still has quotas and age SLOs |
| Coalesce updates | Only latest state matters | Can drop critical intermediates if contract forbids |
| Sample/drop | Telemetry tolerates partial loss | Never use for orders/payments without explicit rights/contract |
| DLQ | Permanently broken or retry-exhausted messages | Do not misuse DLQ as a routine overflow queue without triage |

**Rule:** Never treat throwing messages away as a valid general backpressure strategy. Dropping high-frequency GPS updates per policy is fundamentally different from dropping `PaymentCaptured`.

## 8. Pull-Based Demand, Credits, and Reactive Streams

In **push** models, producers send whenever data exists; consumers can flood without controls. In **pull** or **credit-based flow control**, receivers advertise how many units of work they have room to process.

Suppose a consumer has 40 slots max:

1. Consumer requests at most 40 messages.
2. Broker delivers no more than the agreed in-flight limit.
3. As a worker finishes and ACKs, one slot frees up.
4. Consumer pulls more matching freed capacity.
5. When dependencies slow down, slots free slower and intake drops automatically.

This keeps **consumer processes from pulling faster than local capacity**, though it does not slow producers immediately: the broker can still accumulate backlog. Combine with **upstream rate/admission control** to protect message age and broker capacity.

In **Reactive Streams**, subscribers request items via `demand`, asking for more only after handling current items. However, boundaries with brokers, databases, external callbacks, or custom queues can **break backpressure signals** if adapters drain everything into unbounded internal buffers.

Do not confuse "reactive framework" with "end-to-end working backpressure." Trace real demand signals from consumers back to the source and verify every intermediate buffer is bounded.

## 9. Prefetch, Poll, ACK, and Offset Commits

### 9.1. How Many Messages Can a Broker Deliver Before Consumer Completion?

Push-based platforms often provide **prefetch** or max unACKed caps. High prefetch boosts throughput for fast handlers, yet lets slow consumers hoard excessive messages, raising memory and hurting fairness.

Tiny prefetch can underutilize capacity when per-message latency is high. Choose based on **measured throughput, real concurrency, processing time, and fairness**, never arbitrary replica counts.

### 9.2. RabbitMQ: ACK and Prefetch

With AMQP-style queues using manual acknowledgment, workers receive messages, complete durable work, and then ACK. Prefetch bounds unACKed deliveries within broker/client scope.

Notes:

- ACKing before business commit risks losing work if the process dies after ACK.
- Not ACKing on failures triggers redelivery.
- **Immediate continuous NACK/requeue** during downstream outages causes hot retry loops.
- Separate transient failures needing delayed retries from poison messages going to DLQ.
- Rising unacked counts signal inspecting latency, prefetch, and handlers.

### 9.3. Kafka: Lag, Partitions, Polling, and Offsets

Kafka uses logs and consumer offsets. Consumer lag generally measures the gap between log end and processed/committed offsets per tooling definitions. A consumer group cannot parallelize beyond the topic's assigned partition count under standard assignment.

Distinguish:

- Polling and receiving records;
- Dispatching records to workers;
- Committing business side effects;
- Committing offsets recording progress.

If **offsets commit before side effects persist**, crashes lose work. If offsets commit afterward, crashes before commit replay records, requiring idempotent handlers.

**Pause/resume partitions** lets a consumer stop pulling records when local buffers fill. Still manage poll loops, heartbeats, rebalances, and client processing timeouts properly; never block consumer threads indefinitely assuming the broker waits forever.

Exact settings and semantics vary across brokers, clients, and versions; check your platform documentation before deploying to production.

### 9.4. ACK Does Not Mean Cross-Domain Business Completion

If Inventory ACKs a command after saving a reservation and outbox event, it completed **Inventory's command responsibility**. The Order may still be `PENDING` because the event has not arrived yet or Payment is unfinished. Broker ACK, producer confirmation, and business completion are three distinct milestones.

## 10. Retries and Backpressure Can Collide

An overloaded system experiences frequent timeouts, 503s, and 429s. If every failure immediately triggers 3 retries, load multiplies. When overload causes errors, excessive retries create a **positive feedback loop**: higher load → higher latency → more timeouts → more retries → higher load.

### Safer Retry Policy

1. Retry only recoverable errors.
2. Retry only appropriately idempotent operations.
3. Use **exponential backoff + jitter** and cap total attempts.
4. Enforce a **retry budget** capping retry traffic relative to fresh traffic.
5. Honor **`Retry-After`**, provider quotas, and business deadlines.
6. Prevent producers, gateways, consumers, and SDKs from each retrying the same logical operation independently.
7. When downstream is overloaded, cut concurrency/dispatch before raising retries.
8. Once past business deadlines, follow contracts rather than silently dropping committed operations.

~~~text
Receive PaymentCommand
  ↓
Check idempotency key and deadline
  ↓
If capacity available: execute one attempt
  ├─ Succeeded → persist outcome, ACK, emit event
  ├─ Deterministic business failure → persist REJECTED, ACK, emit event
  ├─ Transient failure → schedule delayed retry; no hot spinning
  └─ Unknown outcome after timeout → query/reconcile by operationId
~~~

**DLQs are not meant for overload.** If a provider has a 10-minute outage, dumping every payment straight to DLQ turns a transient outage into massive manual cleanup. Define retry windows, `Pending`/`ReviewRequired` states, and completion deadlines.

## 11. Measuring Backlog and Deciding When to Throttle

A practical policy can combine multiple signals:

- **Oldest message age:** Are messages approaching business SLOs?
- **Arrival − completion rate:** Is backlog growing or shrinking?
- **Consumer lag per partition:** Is there a hot partition or key?
- **In-flight/queue capacity:** How many slots remain?
- **DB latency and connection utilization:** Which dependency is saturating?
- **Errors/timeouts/429s:** Slow from overload or bad data?
- **Retry amplification:** How many attempts per logical operation?
- **Dead-letter and stuck operations:** Are messages failing to reach terminal states?

### Example Control Thresholds

Suppose a notification service has:

- 60-second completion target;
- Normal throughput 5,000 notifications/s;
- Healthy message age under 15 seconds;
- Alert when oldest message age exceeds 30 seconds continuously;
- Throttle admission for low-priority traffic once oldest age exceeds 45 seconds;
- Reject new work (or defer per policy) before capacity/retention runs out.

These numbers are illustrative. To prevent controller flapping, apply **hysteresis**: throttle when age crosses a high watermark, and resume only after age drops below a lower watermark steadily. Predefine behavior when metrics go missing.

### Backlog Drain Time Formula

Given backlog **B**, ongoing arrival rate **λ**, and completion rate **μ** with **μ > λ**:

**Ideal drain time ≈ B / (μ − λ)**

If μ ≤ λ, the backlog never drains on its own. With a backlog of 60,000 and net drain of just 100 messages/s, draining takes roughly 600 seconds—excluding retries and changing rates.

That is why **boosting processing rate by 5% does not help** when arrival rate exceeds capacity by 50%. Under severe overload, apply admission control, shed/prioritize classes of work, or scale the **actual bottleneck**.

## 12. Sizing Concurrency with a Practical Example

Suppose Inventory consumer sustains 400 reservations/s; each attempt averages 80 ms under normal low-contention conditions. Simple approximation:

**Required concurrency ≈ throughput × processing time = 400 × 0.08 = 32 slots.**

Yet this does not guarantee 32 workers achieve 400/s. If reservations lock the same hot SKU, per-attempt duration climbs with concurrency; the DB may fail to sustain 32 concurrent lock contenders. Load-test to locate **peak throughput while latency and errors stay acceptable**.

### Why Adding Consumers Does Not Always Help

- Kafka consumer groups limit parallelism to partition counts.
- A hot key funnels traffic onto one partition.
- Databases serialize on the same stock rows.
- External APIs have quotas below total worker count.
- Adding workers expands connection pools and memory usage.
- Retries and duplicates can increase unless ACKs/offsets are controlled.

**Scale at the right point:** you may need workload sharding, transaction tuning, batching, sensible caching, hot-key throttling, or business spec adjustments—not merely more replicas.

## 13. Workload Isolation, Fairness, and Priorities

Mixing **`PaymentAuthorized`**, **`SendWelcomeEmail`**, and **`AnalyticsEvent`** in one queue creates risk: if the email provider stalls, backed-up emails occupy slots and delay critical work.

Organize via:

- Separate queues by **criticality/SLO**;
- Separate consumer groups for differing resource profiles;
- Per-tenant quotas preventing noisy neighbors;
- Priority queues with anti-starvation rules;
- Dedicated concurrency reserved for payments/reconciliation;
- Reserved capacity for health/recovery tasks;
- Bulkheads across dependencies (slow SMTP never drains DB connections needed for orders).

### Starvation and Priorities

Strict priority can starve low-priority tasks indefinitely. Enforce **fairness** via weighted round-robin, minimum shares for lower tiers, or maximum message-age promotion. Never optimize priorities while ignoring completion SLOs for remaining work.

### Hot Keys and Ordering

When updates for the same `orderId` need ordering, partitioning by `orderId` works. Yet a single huge account/tenant can create a hot partition. If changing partition keys to spread load, verify you do not break domain invariants and ordering rules.

## 14. Coalescing, Sampling, and Dropping: Only When Business Permits

Some streams can shed messages without corrupting outcomes:

- **Temperature telemetry:** if only the latest reading matters, coalesce updates per `sensorId` over short windows.
- **Continuous location pings:** sample at defined frequencies under explicit data-quality contracts.
- **Repeated "seen" markers:** keep highest state or merge events if product permits.
- **Index/search projections:** intermediate updates can coalesce if the final projection accurately reflects the latest version.

Conversely, for **`PaymentCaptured`**, **`RefundIssued`**, **`InventoryAdjusted`**, or auditable records, wrong dropping/coalescing corrupts balances, ledgers, or legal compliance. If work cannot be accepted, return errors or persist durably per contract and maintain reconcilable state.

### Decision Rules

Before shedding data, ask:

1. Is the message a **historically significant event** or merely a **latest-state update**?
2. If intermediate messages drop, is the final state still valid?
3. Who has authority to accept data loss rates?
4. Do consumers trigger side effects from that message?
5. Are there audit, replay, or reconciliation obligations?
6. What state should TTL expiration produce?

Never use "backpressure" as a euphemism for **silent data loss**.

## 15. TTL, Deadlines, and Stale Work

Messages can reach consumers after their business goal is pointless. For example, sending an OTP after 10 minutes when OTPs expire in 2 minutes wastes capacity and confuses users.

Distinguish:

- **Broker TTL/retention:** how long storage retains the message.
- **Business deadline:** cutoff for starting/completing the operation.
- **Reservation expiry:** business state expiring per rules.
- **Cancellation:** explicit signal stopping obsolete work.

For expired jobs, mark `EXPIRED`/`REJECTED` per state machine and ACK after saving status. However, for payments sent to providers, an expired wait does not prove no charge occurred; always query/reconcile instead of discarding.

### Watch Out When Brokers Drop Expired Messages

If the broker auto-expires messages on TTL, clarify who updates `PENDING` business records. A vanished message does not automatically move an Order to `FAILED`. You may need expiration events, dead-letter routing, scheduled reconciliation, or workflow timers.

## 16. ACK, Idempotency, and Uncertain Outcomes

When consumers slow down, increased retries and shifting ACK timing drive up duplicate deliveries.

A sound flow typically includes:

1. Receive message carrying **`eventId`/`messageId`** and **business `operationId`**.
2. Check whether the message was processed or the operation is running/completed.
3. Execute logic and side effects inside valid transaction boundaries.
4. Persist state along with idempotency markers.
5. Publish outcome events via outbox or matching durable mechanism.
6. ACK/commit offset only after completing local obligations.

### Crash-After-Commit Scenario

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Message M
    C->>D: Commit state + processedId
    D-->>C: Commit OK
    Note over C: Consumer crashes before ACK
    B->>C: Redelivery M
    C->>D: Check processedId
    D-->>C: Already processed
    C-->>B: ACK M
~~~

If the consumer is not idempotent, redelivery deducts stock or charges again. Guaranteeing **at-least-once delivery** does not automatically yield **exactly-once business effects**.

### Transactional Outbox

Producers or consumers may need to persist business state and outbound events in one local transaction:

~~~text
BEGIN TRANSACTION
  UPDATE order SET status = 'PENDING' WHERE id = 'O-101'
  INSERT INTO outbox(eventId, eventType, payload, state)
COMMIT

Relay:
  read unpublished outbox
  publish
  mark published
~~~

Relays can duplicate publishes if crashing after publish before marking sent, so downstream still needs dedup/idempotency. Outbox does not directly solve backpressure; outbox backlogs also need capacity limits, age metrics, and policies when brokers stop accepting messages.

## 17. Designing Admission Control for Async Job APIs

Async APIs commonly return **`202 Accepted`** for background tasks. This creates an obligation: the system must durably store the job and execute it within declared capacity bounds.

### Simple Model

~~~mermaid
flowchart TD
    R["POST /reports"] --> A{"Valid auth, quota, input?"}
    A -- "No" --> X["Appropriate 4xx"]
    A -- "Yes" --> C{"Capacity / deadline feasible?"}
    C -- "No" --> T["429/503 + appropriate Retry-After"]
    C -- "Yes" --> D["Commit PENDING job + outbox"]
    D --> O["202 Accepted + jobId/statusUrl"]
    O --> W["Worker processes when slots free"]
~~~

Do not base admission solely on instantaneous CPU. If the queue holds millions of overdue jobs while CPU sits low due to a DB outage, accepting unbounded new jobs is wrong.

### Per-Tenant and Global Rate Limits

Combine two tiers:

- **Per tenant:** e.g., max 50 report jobs/minute and max 5 concurrent jobs per tenant.
- **Global:** e.g., service-wide max 500 jobs/minute and 40 concurrent jobs.
- **Capacity-aware:** when oldest age or p99 crosses thresholds, throttle intake smoothly.

Numbers are illustrative. Fairness isn't only request counts—it's **cost per request**: exporting 10 million rows costs far more than 100 rows. Weighted quotas or cost-unit estimates may be needed.

### Idempotency When Callers Retry Admission

Clients can time out before receiving `202` even though the server saved the job. When retrying the same logical request, the server should return the same `jobId`/status instead of creating duplicate jobs. If the server never saw the first request, retry legitimately creates one. Idempotency contracts must separate these two cases.

## 18. Java Example: Bounded Executor for Consumers

One way to protect consumers is bounding workers and internal queues. Illustrative Java example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedConsumerWorkers {
    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
    );

    public boolean trySchedule(Runnable work) {
        try {
            pool.execute(work);
            return true;
        } catch (RejectedExecutionException full) {
            // Do not swallow messages or ACK unprocessed work.
            // Caller must pause intake / defer appropriately.
            return false;
        }
    }

    public void close() {
        pool.shutdown();
    }
}
~~~

In this example:

- At most 8 tasks execute concurrently in the pool.
- At most 200 tasks wait in the in-memory queue.
- When full, **`AbortPolicy`** rejects instead of growing buffers endlessly.
- Returning `false` never implies dropping the message. The broker adapter must **pause, defer, delayed-requeue, or signal overload** per transport semantics.

**Key point:** Bounded executors only protect one process. If the broker still takes millions of messages, pair with broker policies and producer/admission control. On process crash, in-memory queued tasks vanish; brokers only redeliver properly when ACKs and offsets are managed right.

### Consumer Adapter Pseudocode

~~~text
onBrokerMessage(message):
    if businessDeadlineExpired(message):
        persistBusinessExpiryIfApplicable(message)
        ackOnlyAfterDurableHandling(message)
        return

    admitted = boundedWorkers.trySchedule(() => {
        try:
            processIdempotently(message)
            ackOnlyAfterDurableHandling(message)
        catch TransientFailure:
            scheduleDelayedRetryWithBudget(message)
        catch PermanentInvalidMessage:
            quarantineOrDLQ(message)
    })

    if not admitted:
        pauseOrReduceFetch()
        deferDeliverySafely(message)
        recordBackpressureMetric()
~~~

This snippet expresses responsibilities, not a literal API. Depending on the broker, **`deferDeliverySafely`** may require NACK without hot requeue, pausing partitions, capping unacked counts, or not pulling upfront. Avoid premature ACKs that lose messages, and avoid workers synchronously retrying overloaded dependencies nonstop.

### Why `CallerRunsPolicy` Is Not Always Right

In Java executors, `CallerRunsPolicy` runs tasks directly on **the thread calling `execute`** when pools/queues are full. That applies backpressure if the caller can safely block. Yet if the caller is a **Kafka poll loop**, heartbeat thread, or short-deadline request thread, running heavy work inline triggers rebalances, timeouts, or blocked requests. Never pick rejection policies by name alone; inspect caller thread roles and source semantics.

## 19. Token Bucket Rate Limiter Pseudocode

~~~text
config:
    refillRate = 300 tokens per second
    capacity = 600 tokens
    tokens = 600
    lastRefillAt = monotonicNow()

tryAdmit(cost = 1):
    now = monotonicNow()
    elapsed = max(0, now - lastRefillAt)
    tokens = min(capacity, tokens + refillRate * elapsed)
    lastRefillAt = now

    if tokens >= cost:
        tokens -= cost
        return ADMITTED

    return THROTTLED
~~~

For real implementations:

- Use a monotonic clock to measure elapsed time within one process.
- With multiple API instances, decide between **per-instance** vs. **shared/distributed** limiters; giving every instance the full global quota exceeds the global target.
- Make token updates thread-safe/atomic within scope.
- Expensive requests can consume multiple tokens rather than 1 token per request.
- When `THROTTLED`, return **reject / brief queue / `Retry-After`** per API contract.
- Static limits need tuning as downstream capacity and p99 latency shift.

This sketches the algorithm, not a production-ready library. Distributed quota sharing, restarts, clock behavior, bursts, fairness, and observability still require careful engineering.

## 20. Autoscaling Consumers on Backlog: Benefits and Traps

Consumer scaling can use CPU, queue depth, consumer lag, oldest age, or pending counts. For async workloads, CPU often misses backlog growth: workers waiting on external APIs sit at low CPU even with huge queues.

### Preliminary Strategy

1. Measure sustainable processing throughput per replica under steady load.
2. Set completion SLOs and maximum message age.
3. Calculate backlog and capacity needed to drain before deadlines.
4. Scale within what **DBs and external APIs** can actually absorb.
5. Add cooldown/hysteresis to avoid replica thrashing.
6. Reserve capacity for retries/reconciliation and high-priority workloads.
7. If processing capacity cannot scale further, **throttle producer admission**.

### Practical Limits

- A 6-partition Kafka topic caps active parallel consumers per group at 6; scaling to 20 replicas leaves extras unassigned.
- If consumers contend on a DB lock, extra replicas worsen lock contention.
- If a provider enforces a 100 req/s quota, extra consumers cannot legally bypass it.
- Autoscalers react with delay. Short bursts still demand bounded queues and admission control.
- Scaling must preserve idempotency and per-aggregate ordering.

**The goal is not `queue depth = 0` at any cost**, but keeping completion times and costs bounded while ensuring clean recovery after anomalies.

## 21. Protecting Downstream Services and Databases

Suppose a Payment provider permits 200 API calls/s while consumers receive 1,000 `PaymentCommand`/s. Sending all immediately triggers 429s; retries then multiply load. You need outbound limiters and a state machine.

~~~mermaid
flowchart LR
    Q[("Payment Commands")] --> C["Payment Consumer"]
    C --> L{"Rate + concurrency permits?"}
    L -- "Yes" --> P["Payment Provider"]
    L -- "Not yet" --> D["Delay / pause, keep PENDING"]
    P --> R["Persist result + outbox"]
    P -. "429 / Retry-After" .-> D
~~~

Points to specify clearly:

- **Provider quotas:** per merchant/tenant/API key or account-wide? Both rate and concurrency may be capped.
- **Business ordering:** an attempt may need an outcome before launching another.
- **Idempotency:** retries of the same logical charge reuse the same key/contract.
- **Uncertain outcomes:** post-commit timeouts must query/reconcile rather than minting new charges.
- **Deadlines/expiry:** long-pending payments may require explicit business resolution rather than command drops.
- **Shedding load:** throttle dispatch and admission instead of scaling workers past provider quotas.

**Bulkheads** isolate resource pools per dependency so one slow provider never exhausts all threads/connections. **Circuit breakers** stop futile calls during outages, yet cannot manage millions of queued messages alone—backpressure and recovery remain essential.

## 22. Backpressure Across Different Application Types

### 22.1. Notifications / Email

Usually tolerates reasonable deferral. Cap outbound rate to SMTP/provider quotas, retry with backoff, monitor oldest age. Prioritize transactional confirmations over marketing emails. Expired notices may still need status updates instead of arbitrary drops.

### 22.2. Report Exports

Fits durable job queues and `202` APIs. Enforce per-user quotas and cap concurrent jobs by CPU/DB headroom so a few users cannot submit thousands of heavy reports. Workers report progress and support canceling unstarted steps.

### 22.3. Analytics / Telemetry

Some telemetry supports sampling or coalescing per contract. When overloaded, report drop/sample rates transparently; events tied to audits, billing, or security forensics carry stricter retention needs. Never apply one blanket drop rule across every topic just because they are all "events."

### 22.4. Inventory Reservation

Never silently discard `ReserveInventory` accepted by Ordering. Bound new order admission, shard by SKU/warehouse, maintain `PENDING` states, guard invariants, and handle expirations per policy. Hot SKUs may require serialized updates or contention-aware schemas.

### 22.5. Payment Processing

Limits typically tie to provider quotas and financial risk. Require idempotency, reconciliation, expiry, and intermediate states. When out of capacity, Order admission control should weigh rejecting vs. accepting `PENDING` with honest commitments rather than queuing infinitely out of control.

### 22.6. CDC and Projections

If projection consumers lag, read models go stale. Measure staleness, optimize bulk applies or scale consumers appropriately, and watch retention so unread events do not expire. Coalescing updates must preserve stream semantics and rebuildability.

## 23. Observability: Finding Where Overload Starts

A useful dashboard includes at minimum:

| Metric Group | Examples | Question Answered |
|---|---|---|
| Producer | `accepted/s`, `rejected/s`, pending admissions | Are we accepting too much work? |
| Broker | publish rate, queue depth, retention usage | Is the broker filling or slowing? |
| Consumer | `processed-success/s`, `failures/s`, in-flight | Are consumers actually completing work? |
| Message timing | oldest age, enqueue-to-start, completion latency | Is work finishing on time? |
| Retries | attempts, retry budget used, backoff queue | Are retries amplifying load? |
| External dependency | p95/p99, 429, timeouts, connection pool | Is the bottleneck at provider/DB? |
| Processing distribution | lag per partition/key/tenant | Hot partition or noisy neighbor? |
| Reliability | DLQ, duplicate detections, reconciliation pending | Where is work getting stuck? |
| Capacity | CPU, memory, GC, DB locks, disk/broker storage | Which resource is saturated? |

### Traces and Correlation

Every logical operation needs an `operationId`/`correlationId`; messages carry `eventId`/`messageId`, attempt numbers, and producer/consumer info. Async tracing may use span links or broker context propagation. Never put `orderId`/`customerId` into high-cardinality metric labels; keep them in access-controlled structured logs/traces.

### Illustrative Log Sequence

~~~text
correlationId=O-101 event=ORDER_ACCEPTED state=PENDING
correlationId=O-101 event=RESERVE_INVENTORY_ENQUEUED
consumer=inventory event=BACKPRESSURE_ACTIVE inFlight=40 queueAgeMs=18000
consumer=inventory event=RESERVATION_STARTED operationId=O-101
consumer=inventory event=RESERVATION_COMMITTED operationId=O-101
correlationId=O-101 event=INVENTORY_RESERVED
correlationId=O-101 event=ORDER_PROGRESS_UPDATED
~~~

Logs distinguish "message published," "consumer started," "business commit," and "Order observed outcome." Avoid logging secrets or full sensitive payloads.

## 24. Controlled Testing Scenarios

Every test run should record **accepted count**, **completed count**, **rejected count**, **queue age**, **retry attempts**, **side effects**, and **recovery time**—not just CPU or queue length.

| Scenario | How to Inject | Expected Behavior |
|---|---|---|
| Producer faster than consumer | Spike arrival from 300 to 900/s | Backlog stays bounded/monitored; admission responds per policy |
| Short burst | Sudden burst of 2,000 messages | Buckets/buffers absorb allowed spike without OOM |
| Downstream 429 | Provider returns rate limits | Consumer slows dispatch and honors `Retry-After` |
| Database lock contention | Concurrent updates on same SKU | Concurrency does not scale blindly; invariants hold |
| Worker crash post-commit pre-ACK | Kill process right in window | Redelivery creates no extra side effects |
| Broker publish failure | Sever broker connection | Outbox/job stays durable; no false Accepted |
| Poison message | Malformed schema or invalid data | Bounded retries, DLQ, and owner alert |
| Single-partition consumer lag | Hot partition/key | Skew detected while preserving valid ordering |
| Expired TTL | Slow processing past business deadline | Business state updated/reconciled |
| Retry storm | Mass timeouts during outage | Jitter, retry budget, concurrency, and circuit breaker block amplification |
| Full in-memory queue | Pause workers, keep enqueuing | Bounded queue rejects/pauses cleanly without swallowing messages |
| Consumer scale-up | Add matching replicas/partitions | Throughput rises if bottleneck allows without extra errors |

### Phased Load Testing

**Phase A — Baseline:** Measure steady completion throughput, latency, and resource limits.

**Phase B — Burst:** Raise arrival rate briefly; verify buffers, token buckets, admission, and drain time.

**Phase C — Sustained overload:** Run producer faster than consumer for minutes; observe oldest-message age and throttle activation.

**Phase D — Dependency slowdown:** Throttle DB or provider; confirm concurrency caps tighten instead of spawning retries.

**Phase E — Recovery:** Drop producer rate, restore dependency, measure backlog drain time. Prove business operations reach clear terminal states.

## 25. Hands-On Exercise: Designing Backpressure for Inventory

**Problem:** Order receives up to 900 `ReserveInventory` commands/s at peak. Inventory completes roughly 600 commands/s in current tests; one hot SKU slows down DB locks. Product wants 95% of orders to get reservation outcomes within 30 seconds.

### Step 1 — Define Invariants and Contracts

- Inventory owns reservations; Order never mutates stock directly.
- `ReserveInventory` carries `operationId` and an idempotency key.
- Order has states `INVENTORY_PENDING`, `RESERVED`, `REJECTED`, `REVIEW_REQUIRED`.
- Order creation API separates Accepted from completed.
- Define deadlines, retries, and behavior when Inventory lacks capacity.

### Step 2 — Compute Backlog

Using **arrival 900/s, completion 600/s**, estimate backlog growth after 2, 5, and 10 minutes. Compare against broker storage, retention, and the 30-second business deadline.

From those numbers alone, answer: "Without lowering intake or increasing completion rate, is 95% within 30 seconds mathematically feasible?"

### Step 3 — Place Multi-Layer Limits

- API/admission: per-tenant and global rates/quotas.
- Broker: capacity, oldest-age alerts, and publisher throttling if available.
- Consumer: in-flight caps, bounded workers, appropriate batching/partitions.
- DB: concurrency limits and hot-SKU contention controls.
- Retries: exponential backoff, jitter, stable `operationId`.

### Step 4 — Design Feedback Loops

Sketch `NORMAL`, `DEGRADED`, `THROTTLED`, and `RECOVERING` states driven by backlog age, DB latency, and error rates. Include hysteresis, cooldowns, and fail-safes when metrics go missing.

### Step 5 — Fault Injection

Slow down the DB, inject duplicate messages, crash consumers before ACK, send bad schemas, and disrupt broker publishing. Verify zero erroneous stock deductions, zero premature ACKs, and zero silent drops.

### Step 6 — Measure Outcomes

Plot `completed/s`, `arrival/s`, oldest age, p95 completion latency, reject rate, retries, and DB contention. Measure recovery time when producers drop to 200/s.

### Step 7 — Write an ADR

Compare:

1. Adding consumer replicas alone;
2. Expanding broker capacity alone;
3. Ingress limiting + bounded consumers + throttled outbound + bottleneck-targeted scaling.

Explain why option (3) stays sustainable when producers exceed steady capacity, while weighing rejection costs, UX, and business policy.

**Deliverables:** Capacity table, backpressure diagram, rate-limit policy, error/expiry semantics, load test, recovery plan, and measurement-backed ADR.

## 26. Review Questions

1. How does rate limiting differ from backpressure? How do they complement each other?
2. Producer 900/s, consumer 600/s: how much does backlog grow after 5 minutes? At 2 KB per message, how much payload is that?
3. When arrival rate exceeds processing rate persistently, can Little's Law be applied as a steady-state system?
4. Why can a queue depth of 1,000 be harmless in one case and critical in another depending on throughput and message age?
5. If the DB hits lock contention, will adding consumer replicas increase throughput?
6. How does a token bucket with refill 300/s and capacity 600 handle bursts? When can it still cause excessive bursts?
7. How do concurrency limiters and requests/second limiters protect different resources?
8. Why do unbounded buffers mask overload instead of providing backpressure?
9. How does overly high prefetch affect unacked messages, memory, and fairness?
10. Why does ACKing before business commit risk lost work? Why does ACKing after commit still need idempotency?
11. How does Kafka lag differ from queue depth in push brokers? When do extra replicas stop helping due to partitions?
12. Why does immediate requeue on provider 429 cause retry storms?
13. Which error classes belong in DLQs? Why should transient overload not dump every message into DLQs by default?
14. When are coalescing/dropping allowed? Why not for `PaymentCaptured`?
15. If a message expires past TTL while an Order remains `PENDING`, what business steps are still needed?
16. Why can a fast `202` API response still violate completion SLOs?
17. How do you pinpoint whether the bottleneck is consumer CPU, DB locks, partitions, or external APIs?
18. Why does oldest message age matter more than raw waiting counts?
19. What happens when users retry a job-creation POST after a timeout? What does idempotency fix?
20. In multi-tenant systems, how do you protect fairness and contain noisy neighbors?
21. If sources only throttle 5 minutes after an alert fires, where can the feedback loop be too slow?
22. Why must cancellations, deadlines, and uncertain outcomes be explicitly checked in async workflows?
23. Distinguish poll throughput, ACK throughput, and business completion throughput.
24. Why are fixed rate limits insufficient when dependency capacity fluctuates over time?
25. Which metrics, thresholds, rollbacks, and tests prove recovery after overload?

## 27. Implementation Checklist

- [ ] Defined **business completion SLOs**, not just request acceptance latency.
- [ ] Track arrival rate, completion rate, queue depth, consumer lag, and oldest message age.
- [ ] Separate queued, in-flight, and durably completed work.
- [ ] Bounded queues, bounded concurrency, and quotas enforced where needed.
- [ ] Producers/admission know when to throttle or reject instead of accepting infinitely.
- [ ] Brokers have capacity/retention/lag metrics and full-state policies.
- [ ] Consumer prefetch, poll, pause/resume, and ACK/offset commits match the transport.
- [ ] Never ACK/commit progress before durable processing completes.
- [ ] Idempotency enforced per logical business operation for duplicates/redeliveries.
- [ ] Retries carry budgets, max attempts, backoff, jitter, and honor `Retry-After`.
- [ ] Never raise concurrency during downstream saturation without capacity evidence.
- [ ] Per-tenant/workload fairness stops secondary queues from starving critical resources.
- [ ] Coalescing/sampling/dropping used only when business contracts allow and observed.
- [ ] TTL/broker expiry never strands `PENDING` states needing reconciliation.
- [ ] State machines cover `UNKNOWN`, `EXPIRED`, `RETRYING`, `COMPENSATION_PENDING` where fit.
- [ ] Metrics and traces link `operationId`/`messageId`/`correlationId` without high-cardinality labels.
- [ ] Tested bursts, sustained overload, provider 429s, poison messages, pre-ACK crashes, and recovery.
- [ ] Measured backlog drain time when arrival slows or capacity scales.
- [ ] Runbooks exist for SLO breaches on queue age, stuck backlogs, DLQ growth, or full brokers.
- [ ] Limits and thresholds reflect costs, priorities, security needs, and user impact.

**Conclusion:** In asynchronously communicating Microservices, queues do not remove capacity limits; they merely cause overload to surface **later**. Sound designs combine **ingress admission control, dependency rate/concurrency limits, bounded buffers, backpressure signals, controlled retries, idempotent handlers, clear business states, and end-to-end metrics**. When receivers slow down, systems must throttle, defer with bounds, or reject by contract—never accumulate infinitely hoping consumers will somehow catch up.
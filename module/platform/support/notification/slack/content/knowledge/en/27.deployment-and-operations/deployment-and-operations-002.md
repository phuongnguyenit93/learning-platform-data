# Provisioning Resources for Workers, Executors, Connection Pools, and Queues

A Slack notification system often receives events faster than it can deliver them to Slack. A deployment rollout, widespread error alert, or batch of ticket updates can generate hundreds of notifications in a short window. If each web request sends to Slack synchronously, the application can easily hold threads too long, exhaust connections, bottleneck the database, or exceed Slack rate limits.

Decouple event ingestion from notification delivery. A background worker pulls jobs from a queue, checks state, applies rate limits, and then calls Slack. The executor bounds concurrent tasks; the connection pool bounds HTTP/DB connections; and the queue absorbs bursts for a finite duration. All four components must be sized together, because increasing workers without increasing downstream capacity only shifts the bottleneck elsewhere.

## 1. Four Resource Types Have Distinct Roles

| Component | Role | If Undersized | If Oversized |
|---|---|---|---|
| Worker | Executes a notification job from claim to recording result | Queue grows, notifications arrive late | Increases contention, pressure on Slack/DB, and tasks waiting on I/O |
| Executor/thread pool | Manages concurrent workers and task queueing | Insufficient threads for normal load | Thread context, memory, and context-switching overhead increase; downstream can be overloaded |
| HTTP connection pool | Reuses and limits connections to Slack API/webhooks | Workers wait for connections, latency increases | Increases sockets/file descriptors and can generate too many concurrent requests |
| Queue | Stores jobs awaiting processing, retry, or scheduled send | Bursts are rejected or lost if not durable | Aging backlog, consumes storage/memory, and notifications expire before sending |

Additionally, the application has a database connection pool, scheduler, CPU, memory, rate limiter, and threads for receiving HTTP/Socket Mode payloads. Do not treat all of them as a single pool.

## 2. Separating the Event Ingestion Path from the Slack Delivery Path

A common architecture in Java/Spring:

```mermaid
flowchart LR
    A[Slack Events / HTTP API / Business Event] --> B[Ingress Controller or Socket Handler]
    B --> C[Validate + Persist Inbox/Outbox]
    C --> D[Durable Queue]
    D --> E[Dispatcher / Worker Executor]
    E --> F[Rate Limiter]
    F --> G[Slack HTTP Client]
    G --> H[Slack Web API / Incoming Webhook]
    E --> I[Delivery State Store]
    H --> I
    E --> J[Retry / Delayed Queue]
```

Ingress should only authenticate requests, validate basic data, and persist events/jobs durably. For the Events API or button interactions, acknowledge Slack within the protocol deadline; do not wait for a worker to finish sending a notification before acking. In Socket Mode, ack the envelope via WebSocket response; in HTTP mode, return HTTP 2xx on time.

Workers perform the time-consuming steps: rendering templates, checking installation and recipients, rate limiting, calling Slack, classifying responses, saving state, and scheduling retries. Separating the two paths prevents a Slack slowdown from stopping event ingestion.

Do not ack success before an important event is durably persisted. If the queue or database cannot accept the job, return an appropriate error so the delivery mechanism can retry; do not acknowledge receipt and then drop the notification.

## 3. Estimating Concurrency from Throughput and Latency

Do not pick worker counts by gut feeling or CPU count alone. Sending to Slack is primarily network I/O; the right worker count depends on job arrival rate, Slack call duration, rate limits, and connection limits.

Little's Law for a stable system:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of tasks in the system (or concurrent tasks within the scope under consideration).
- `λ` is the average throughput, in jobs/second.
- `W` is the average time a job spends in that scope, in seconds.

For workers holding one Slack call at a time, estimate the required concurrency:

\[
C_{needed} \approx \lambda_{target} \times W_{send}
\]

For example, if the target is 4 sends/second and average request time is 0.5 seconds, roughly 2 concurrent requests are needed to sustain that throughput. This is only an initial estimate; add headroom for latency variance and re-measure in a realistic environment.

However, worker count must not exceed what Slack allows. Actual throughput is bounded by the smallest capacity:

\[
\lambda_{actual} \leq \min(\lambda_{Slack},\ C/W_{send},\ C_{http}/W_{http},\ \lambda_{database})
\]

`λSlack` depends on the method, workspace, and sometimes channel; there is no single universal quota for all Slack APIs. Use `429` responses with `Retry-After` and the method documentation as the basis for tuning.

### Initial Sizing Example

Suppose a service receives an average of 2 notifications/second, peaking at 8/second during bursts. Average send time is 400 ms, with a p95 of 1.2 seconds. You can start by testing 4–6 workers across multiple independent channels, while applying bucket-based rate limiters and monitoring p95 queue wait, 429s, HTTP pool pending, and DB pool pending. If all 8 notifications target the same channel, adding more workers will not increase the allowed send rate for that channel.

This is an illustrative example, not a default configuration. Measure real traffic, Slack latency, workspace/channel counts, and notification criticality before finalizing.

## 4. Accounting for Replica Count in Multi-Instance Deployments

Executor limits usually apply per JVM. If each replica has 8 workers and the deployment runs 5 replicas, the system can generate up to 40 concurrent requests, not 8. When autoscaling adds replicas, total concurrency rises further.

For limits that must apply system-wide, use a distributed rate limiter or quota coordinator keyed by workspace/method/channel. A limiter residing solely in each pod's memory cannot enforce the total rate of the whole deployment.

Distinguish between:

- **Local limits:** worker count, HTTP connections, and DB connections on a single instance.
- **Global limits:** Slack send rate per workspace/method/channel, business quotas, and count of notifications of the same type.
- **Infrastructure limits:** replica count, CPU, memory, sockets/file descriptors, and broker/database capacity.

When scaling horizontally, compute maximum total workers as per-replica configuration multiplied by the autoscaler's maximum replica count. Ensure the distributed limiter still keeps total throughput within bounds even as replicas scale up or restart.

## 5. Configuring a Bounded Executor in Spring

With `ThreadPoolTaskExecutor`, explicitly configure core size, max size, queue capacity, thread names, and rejection policy. Do not let an unbounded default queue absorb every burst; an unbounded queue can steadily grow memory while Slack is rate limiting.

Example configuration:

```java
@Configuration
public class SlackWorkerConfiguration {

    @Bean("slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

The numbers in the example only illustrate configuration structure. Replace them with values measured and calculated across replica counts. The Spring container automatically invokes lifecycle initialization for a `ThreadPoolTaskExecutor` bean; there is no need to call `initialize()` manually inside the `@Bean` method. With Spring Boot, you can define a dedicated `@Bean` or configure the executor according to the conventions of your Spring version.

### Choosing Queue Capacity

`queueCapacity` is the number of tasks waiting inside the executor, not the system-wide durable job count. A queue that is too large increases wait time and can cause old notifications to exceed their TTL before being sent. A queue that is too small can reject tasks during brief bursts.

Initial estimate:

\[
Q \approx \lambda_{peak} \times T_{buffer}
\]

Where `Tbuffer` is the burst duration the system should absorb before backpressure kicks in. For example, 6 jobs/second for 20 seconds corresponds to roughly a 120-job backlog if workers do not increase throughput during that burst. Next, verify queue drain time and notification TTLs.

Do not use this formula to justify an infinite queue. If the long-term arrival rate exceeds the service rate, the queue will keep growing regardless of initial capacity. When the queue fills, take an explicit action such as rejecting ingress, keeping jobs in a durable broker, coalescing alerts, or dead-lettering according to policy.

### Task Rejection Policies

`AbortPolicy` throws `RejectedExecutionException`; the caller must handle it by leaving the job in a durable queue, retrying dispatch later, or recording an overload state. Do not swallow the exception and treat the job as accepted.

`CallerRunsPolicy` can create backpressure in some worker pipelines, but if a task is submitted from an HTTP request or Socket Mode handler, it may run the Slack send task directly on the thread responsible for acknowledging the payload. That easily breaches the 3-second window. Do not use `CallerRunsPolicy` on ingress paths requiring fast acks.

Avoid `DiscardPolicy` and `DiscardOldestPolicy` for critical notifications because tasks can be dropped without an explicit status. If the business allows dropping or coalescing lower-priority alerts, implement it via an explicit policy and record metrics/audits.

## 6. Using Separate Executors for Different Workload Types

Do not let all work share a single pool. One slow task type can exhaust threads and block other notification types.

You can separate:

- `slack-ingress-executor`: handles very short tasks if transport requires internal dispatch; do not use for long send tasks.
- `slack-critical-executor`: processes high-priority alerts with controlled concurrency and quota.
- `slack-bulk-executor`: sends periodic or batch notifications that can be paused when Slack rate limits.
- `slack-retry-scheduler`: only wakes up due jobs; does not keep threads sleeping during wait intervals.
- `slack-maintenance-executor`: cleans up expired-TTL jobs, reconciles, and updates state.

Do not create too many tiny pools without a specific isolation need; every pool consumes threads and complicates operations. Typically, start with one Slack send worker pool with a bounded queue, one small scheduler, and split out priority lanes only when metrics prove it is needed.

## 7. Never Use Request Threads to Wait on Slack

Controllers or event handlers should not execute the sequence: receive request → call Slack → retry → sleep → call again. This ties up inbound threads during network instability and can exhaust the servlet thread pool.

Instead:

1. Validate the request/event.
2. Persist the notification job into an outbox or durable queue.
3. Ack HTTP/Socket Mode within the deadline.
4. A worker claims the job and performs delivery.
5. Save the result or `next_attempt_at`.
6. Another worker handles retries when due.

Example endpoint that only persists the job:

```java
@RestController
@RequestMapping("/internal/notifications")
public class NotificationController {
    private final NotificationOutbox outbox;

    @PostMapping
    public ResponseEntity<Void> create(@RequestBody NotificationCommand command) {
        outbox.enqueue(command);
        return ResponseEntity.accepted().build();
    }
}
```

This is an illustrative internal endpoint; endpoints receiving the Slack Events API must follow Slack signature verification and schemas. For Slack ingress, persist the event before returning ack. `202 Accepted` is only appropriate once the application has durably recorded the work.

## 8. Choosing a Queue: In-Memory vs. Durable

Executor queues only hold tasks in JVM memory. When a pod restarts, a process crashes, or an autoscaler terminates an instance, tasks can be lost. Therefore, do not use the executor's internal queue as the sole storage for important notifications.

| Queue Type | Suitable For | Limitations |
|---|---|---|
| `ThreadPoolTaskExecutor` queue | Short-lived task buffering within one JVM | Lost when the process dies; not shared across replicas |
| Database outbox | Ensuring jobs commit alongside business state changes | Requires polling/claiming, indexing, and data cleanup |
| Durable message broker | Fan-out, delayed delivery, multiple consumers, horizontal scaling | Requires operating the broker, ack/visibility timeouts, and dead-letter handling |
| Redis queue with proper persistence | Fast dispatch and coordination | Requires proper persistence/HA configuration; do not assume every Redis list is durable |

For critical alerts, use a transactional outbox or durable broker. The executor is only the consumer execution layer. If the broker queue builds a backlog, worker count can increase within rate limiter and connection pool limits.

### Outbox Pattern

Write the business event and notification job in the same database transaction. A dispatcher reads the outbox, publishes to a broker, or lets workers claim rows directly. If the process crashes after transaction commit but before publishing, the dispatcher may publish again; therefore consumers must still be idempotent.

A job should include:

- A unique `notification_id`.
- Source `event_id`/correlation ID.
- `installation_id`, workspace, and channel alias.
- `delivery_mode` and method.
- `priority`, `created_at`, `expires_at`.
- `attempt_count`, `next_attempt_at`.
- `status` and `last_error_code`.

Do not store Bot Tokens or Incoming Webhook URLs in the job. Workers resolve credentials from the installation/secret store at send time.

## 9. Throttling Workers According to Slack Rate Limits

Worker concurrency and request rate are two distinct parameters. Eight workers can send faster than Slack allows if each request returns very quickly. Conversely, two workers may suffice for target throughput if latency is high and the rate limit is low.

Apply a rate limiter before calling Slack. Bucket keys must reflect the limit scope, such as workspace + method, plus channel for message-posting flows that have per-channel limits. Multiple replicas need a distributed limiter or broker partition/coordinator so aggregate rate stays within quota.

When receiving HTTP 429:

1. Read `Retry-After` from the HTTP response header.
2. Compute the earliest allowed retry timestamp.
3. Update `blocked_until` on the corresponding bucket.
4. Place the job into a delayed queue or persist `next_attempt_at`.
5. Other workers check the bucket before sending subsequent requests.

Do not hold a worker in `Thread.sleep()` for the wait duration. Workers should return the job to a scheduled queue; the scheduler only wakes the job when due. Do not retry immediately or ignore `Retry-After`.

## 10. HTTP Connection Pool to Slack

Slack APIs and Incoming Webhooks use outbound HTTP. Connection pooling reuses TCP/TLS connections, bounds in-flight socket usage, and avoids opening a new connection per notification.

Parameters to observe/configure depending on the HTTP client used by the Slack Java SDK or application:

- Maximum total connections.
- Maximum connections per route/host.
- Connection acquisition timeout: time waiting to borrow a connection from the pool.
- Connect timeout: time to establish a connection.
- Read/response timeout: time waiting for a response.
- Idle connection eviction and keep-alive.
- TLS/proxy configuration when running inside a corporate network.

Do not assume every Slack Java SDK version uses the same HTTP transport or exposes the same configuration API. Inspect the actual dependencies and HTTP client in your application; configure pooling at the exact transport layer in use.

### Aligning the HTTP Pool with Workers

If 8 workers can send to Slack simultaneously but the HTTP pool only has 2 connections, the remaining 6 workers will wait to acquire a connection. Hidden queueing inside the HTTP pool increases latency and is hard to spot if you only inspect the executor.

If the HTTP pool has 100 connections but only 8 workers, the oversized pool does not increase throughput; it only raises potential socket resource usage. Start by aligning available Slack connections with actual outbound send concurrency, then measure pending connections, leased connections, and pool wait time.

If one worker holds at most one Slack request at a time, `maxConnectionsPerRoute` should be sufficient for that route's target concurrency. If the app calls multiple Slack hosts/routes or uploads files via another endpoint, analyze each route and prevent uploads from starving connections needed for urgent messages.

### Timeouts Must Be Bounded

Set finite connect and response timeouts. Timeouts that are too long tie up workers and connections, growing the backlog; timeouts that are too short cause false failures while Slack is responding normally. Choose values based on measured latency percentiles, network/proxy conditions, and notification SLAs.

A timeout after the request body has been sent can produce an `UNKNOWN` outcome: Slack may have received the message while the client missed the response. Do not automatically retry sending a new message without a duplicate/reconciliation policy.

## 11. Database Connection Pool

Workers often need the database to claim jobs, read installation/token metadata, record delivery state, and schedule retries. However, do not hold a DB connection or transaction while waiting for a Slack HTTP response.

Good pattern:

1. Open a short transaction to claim the job and fetch the required snapshot.
2. Commit the transaction, releasing the DB connection.
3. Call Slack via the HTTP client.
4. Open another short transaction to record accepted/failure/retry state.

The DB pool can be smaller than the worker pool if each worker only accesses the DB in brief bursts and does not hold connections concurrently. If every worker holds a connection throughout the Slack request, the pool becomes occupied by network wait time and database throughput drops sharply.

With HikariCP in Spring Boot, monitor active, idle, pending, acquisition time, and timeouts. Do not simply raise `maximumPoolSize` to silence pending alerts; first check for slow queries, long transactions, lock contention, or too many workers hitting the DB simultaneously. Total connections across all replicas must stay within the database budget.

## 12. Keeping Pools and Executors Independent from Other Workloads

Slack notifications should not completely share resources with critical business APIs. If a bulk notification burst exhausts HTTP connections or worker threads, order-processing or authentication requests could be impacted.

Isolate using:

- A dedicated executor for notifications.
- A dedicated HTTP client/connection pool for Slack.
- Short database transactions and an explicitly allocated pool budget.
- Dedicated rate limiters per workspace/method/channel.
- Separate queues/consumers for high-priority vs. bulk notifications.
- Dedicated timeouts and circuit breakers for Slack.

Do not duplicate every resource mechanically. Each separate pool increases the total connection/thread budget. Calculate totals across replicas and keep them within infrastructure limits.

## 13. Backpressure When the Queue Grows

Backpressure is the mechanism of slowing down or rejecting new work when downstream cannot keep up. If the queue grows continuously, adding more workers is not always the right answer because Slack may be rate limiting or the HTTP connection pool may be saturated.

Ways to respond:

- Reject or defer low-priority jobs when the queue exceeds a threshold.
- Batch multiple similar events into a summary notification.
- Coalesce state updates: if the same incident receives 20 consecutive updates, send only the latest state per policy.
- Prioritize critical alerts and keep periodic reports in a bulk lane.
- Limit concurrent claimed jobs per installation/channel.
- Pause consumers when the broker/DB/downstream is overloaded.
- Enforce TTLs; do not send stale alerts just because the queue finally drained.

Do not drop jobs silently. Every suppression or coalescing action needs a recorded reason and metric so operators can distinguish policy-based drops from error-induced loss.

## 14. Retry Queue and Scheduler

Retries are part of system load. If retries are pushed straight back to the head of the queue, failing jobs can monopolize workers and starve new jobs.

Retry design should:

- Persist `attempt_count` and `next_attempt_at`.
- Use exponential backoff + jitter for transient errors without an explicit wait duration.
- For HTTP 429, obey `Retry-After`.
- Use a delayed queue or durable scheduler; do not sleep inside workers.
- Bound attempt count, total elapsed time, and notification TTL.
- Move jobs exceeding their retry budget to a dead-letter queue.
- Do not retry payload, scope, or revoked-token errors as if they were network errors.
- Treat post-send timeouts as `UNKNOWN` if Slack may have received the message.

The retry scheduler does not need many threads. Its job is to find due jobs and dispatch them to the worker executor. Separating the scheduler from the worker pool keeps send workers from being tied up by tasks merely waiting on timers.

## 15. Priority Queues and Fairness Across Workspaces

A high-volume workspace should not starve workers needed by other workspaces. Distribute capacity using partitions or quotas:

- Limit concurrent running jobs per workspace.
- Rate-limit by workspace/method/channel.
- Use weighted fair scheduling to rotate across workspaces instead of strictly global FIFO.
- Dedicate a priority lane for critical incidents while still respecting Slack rate limits.
- Enforce separate quotas for bulk/periodic notifications.

Do not let high priority bypass authorization, rate limits, or TTLs. Priority only decides which job goes first when multiple jobs are eligible.

Example classification:

| Priority | Notification Type | Policy |
|---|---|---|
| Critical | Production incidents, security, outages | Dedicated queue or high weight; escalate if undeliverable |
| Normal | Ticket assignments, workflow updates | Processed in order within workspace quota |
| Bulk | Periodic reports, event digests | Bounded concurrency; may be deferred when Slack throttles |
| Suppressible | Repeated or obsolete status updates | Coalesced or dropped per audited policy |

## 16. Graceful Shutdown and Rolling Updates

When a pod receives SIGTERM, do not kill the process immediately while workers are sending to Slack or updating state. A safe shutdown requires:

1. Stop accepting new jobs or pause queue consumers.
2. Do not claim new jobs once shutdown begins.
3. Wait for in-flight jobs to complete within a grace period.
4. Return unstarted jobs to the queue or let leases expire safely.
5. Mark/reconcile in-flight jobs whose outcome is unknown per policy; do not assume failure.
6. Close the HTTP client, connection pool, scheduler, and executor in proper order.
7. Exit the process before the orchestrator forcibly kills the container.

For example, `ThreadPoolTaskExecutor` with `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(...)` waits for active tasks. However, broker consumers must also pause/stop on the proper lifecycle hook; configuring the executor alone is not enough to guarantee queues do not ack prematurely or lose jobs.

In Kubernetes, set `terminationGracePeriodSeconds` larger than expected drain time and configure readiness so the pod stops receiving new work before shutdown. The grace period should not be infinite; durable queues and job leases allow another instance to resume work if a pod is killed.

## 17. Java Virtual Threads Support

On JDK 21+, virtual threads can lower thread overhead for I/O-bound workloads and make blocking code simpler to write. However, virtual threads do not increase Slack's rate limits, do not create infinite HTTP connections, and do not solve queueing or backpressure.

If using virtual threads:

- Still bound concurrent Slack requests via semaphores/rate limiters.
- Still bound HTTP connection pools and database pools.
- Do not spawn a virtual thread for every backlogged job if the queue is unbounded.
- Verify HTTP/database libraries behave properly with virtual threads and avoid long pinning.
- Use a durable queue to control how many jobs are dispatched.

Virtual threads are an executor implementation choice, not a substitute for capacity planning. If throughput is capped by Slack `429` responses, spawning more virtual threads only creates more waiting or retrying tasks.

## 18. Example Configuration and Parameters to Align

An initial configuration needs to define the following parameters:

| Parameter | Example Config Key | How to Choose |
|---|---|---|
| Worker core/max | `slack.worker.core`, `slack.worker.max` | From target throughput, latency, and Slack quota |
| Executor queue | `slack.worker.queue-capacity` | From burst to absorb and max wait time |
| HTTP max connections | `slack.http.max-connections` | Aligned with outbound concurrency and routes |
| HTTP timeouts | `slack.http.connect-timeout`, `slack.http.response-timeout` | Based on latency percentiles, network, and SLA |
| DB pool | `spring.datasource.hikari.maximum-pool-size` | Based on total DB budget and connection hold time |
| Queue consumer concurrency | `slack.queue.concurrency` | Not exceeding worker/HTTP/rate-limit capacity |
| Per-workspace quota | `slack.rate-limit.workspace` | Per Slack method and installation |
| Per-channel quota | `slack.rate-limit.channel` | Per Slack message posting guidelines |
| Job TTL | `slack.notification.ttl` | Based on how long the notification stays useful |
| Retry budget | `slack.retry.max-attempts`, `slack.retry.max-age` | Based on criticality and recoverability |

Illustrative YAML configuration example:

```yaml
slack:
  worker:
    core: 4
    max: 8
    queue-capacity: 200
  http:
    max-connections: 8
    connect-timeout: 2s
    response-timeout: 5s
  queue:
    concurrency: 6
  retry:
    max-attempts: 5
    max-age: 30m
  notification:
    ttl: 2h
```

The values above are purely illustrative of configuration structure, not production recommendations. `queue.concurrency` should not exceed truly available workers; the HTTP pool must suffice for concurrency without exceeding socket budgets; and retry max-age and TTL must fit business needs. When running multiple replicas, calculate system-wide total concurrency and quotas.

## 19. Observing Executors, Connection Pools, and Queues

You cannot size effectively by looking only at CPU. Metrics are needed at every layer:

### Worker/Executor

- Active thread count.
- Pool size, core/max size.
- Executor queue depth and remaining capacity.
- Task rejected count.
- Task execution duration and queue wait time.
- Worker exceptions and retried/dead-lettered job counts.

### HTTP Connection Pool

- Total, leased, available, and pending connections (metric names depend on HTTP client).
- Connection acquisition wait time.
- Connect timeouts, response timeouts, and connection resets.
- HTTP request duration by Slack method/host.
- Concurrent request count and 429/5xx rates.

### Database Pool

- Active/idle/pending connections.
- Connection acquisition time and timeouts.
- Query duration, transaction duration, and lock wait.
- Failed job claim/commit counts.

### Queue and Delivery

- Queue depth and oldest job age.
- Arrival rate, completion rate, and drain rate.
- Job counts by priority, workspace, status, and age.
- Expired-TTL, suppressed, coalesced, and dead-lettered job counts.
- Time from event occurrence until Slack accepts the request.
- Retry count, `Retry-After`, and bucket blocked duration.

Do not use tokens, webhook URLs, or message contents as metric labels. Use workspace alias, method, delivery mode, and priority with bounded cardinality.

## 20. How to Pinpoint the True Bottleneck

| Symptom | Possible Bottleneck | Where to Investigate |
|---|---|---|
| Executor queue grows, active threads pinned at max | Workers cannot keep up or Slack responses are slow | Measure request latency, 429s, timeouts, and worker duration |
| High HTTP pool pending, leased near max | Insufficient connections or requests holding connections too long | Check pool size, timeouts, response body consumption, and routes |
| Workers idle but queue does not shrink | Consumers/dispatchers not claiming jobs or rate limiter is blocking | Check broker lag, `blocked_until`, scheduler, and consumer health |
| High DB pool pending | Long queries/transactions or too many workers hitting DB simultaneously | Check Hikari metrics, locks, and transactions wrapping HTTP calls |
| 429s increase during autoscaling | Total rate scales with replicas while limiter is local-only | Switch to distributed limiter with workspace/method/channel quotas |
| High CPU with normal HTTP latency | Template rendering, serialization, logging, or JSON processing is CPU-heavy | Profile CPU and reduce redundant processing |
| Large queue with many expired-TTL jobs | Backlog exceeds useful notification lifetime | Coalesce, increase capacity cautiously, or reduce arrival rate |
| Shutdown drops jobs | Ack/claim/lease not coordinated with graceful shutdown | Check durable queues, visibility timeouts, and job state transitions |

Do not increase every pool at once. Adjust one parameter group, run a representative load, and observe throughput, latency, queue age, and errors to see whether the bottleneck shifted.

## 21. Capacity and Overload Testing

Load tests should reflect realistic distributions: multiple workspaces, multiple channels, bursts, and Slack error rates—not just a steady single stream.

Scenarios to include:

- Normal sustained load long enough to establish steady-state throughput.
- Short bursts to verify queue capacity and backpressure.
- Slow Slack responses to observe worker/HTTP pool saturation.
- HTTP 429 with `Retry-After` to verify delayed queues and distributed limiters.
- HTTP 5xx or network timeouts to verify retry budgets and `UNKNOWN`.
- One workspace throttled while other workspaces continue via separate buckets.
- Slow or unavailable database to verify ingress does not ack and drop jobs.
- Full executor queue to confirm rejections are handled rather than silently dropped.
- Rolling shutdown with both in-flight and queued jobs.
- Autoscaling up replicas to confirm aggregate rate limit stays within quota.
- Notifications expiring TTL in backlog to verify stale jobs are suppressed.

Measure p50/p95/p99 queue wait, send latency, delivery latency, queue age, 429 rate, rejection rate, and dead-letter count. Define pass criteria before testing, such as the queue not growing unbounded at target load and critical alerts remaining within SLA. Never run stress tests against production credentials or channels.

## 22. Implementation Checklist

- [ ] Ingress authenticates and persists events/jobs before acknowledging.
- [ ] Worker pool has explicit core/max sizes and a bounded queue.
- [ ] Rejection policy never slows down HTTP/Socket Mode acknowledgments.
- [ ] Important queues are durable; the executor queue is only a local buffer.
- [ ] HTTP connection pool has max total/per-route limits and finite timeouts.
- [ ] DB transactions are released before making Slack HTTP calls.
- [ ] Rate limiter uses proper buckets and coordinates across replicas.
- [ ] Retry queue respects `Retry-After`, backoff, jitter, TTL, and retry budgets.
- [ ] Jobs have idempotency keys, priorities, expirations, and explicit states.
- [ ] Graceful shutdown pauses consumers, drains workers, and returns unstarted jobs to the queue.
- [ ] Metrics cover executors, HTTP pools, DB pools, queues, and deliveries.
- [ ] Capacity tests cover bursts, 429s, timeouts, slow DB, and autoscaling.
- [ ] Total workers/connections across all replicas stay within infrastructure budgets.

## 23. References

- [Spring Framework: Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Boot: Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [HikariCP: Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)
- [Java: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)

## 24. Key Principles to Remember

Workers, executors, connection pools, and queues are distinct limits. Estimate concurrency from throughput and latency, then constrain it by Slack rate limits, HTTP connections, database capacity, and replica count. Use an executor with a bounded queue, an explicit rejection policy, and a durable queue for important notifications. Never let ingress threads call Slack or sleep waiting for retries.

Align the HTTP pool with actual send concurrency, configure finite timeouts, and never hold DB transactions during network calls. Coordinate rate limiters across the entire deployment, and use delayed queues for `Retry-After`, TTLs, and dead-lettering so backlogs do not emit stale notifications. Monitor queue age, executor saturation, pending connections, DB pools, and 429 rates; capacity-test bursts, timeouts, and autoscaling before finalizing settings. These principles help Java/Spring systems absorb sudden load spikes while keeping Slack delivery rates within limits and protecting application resources.

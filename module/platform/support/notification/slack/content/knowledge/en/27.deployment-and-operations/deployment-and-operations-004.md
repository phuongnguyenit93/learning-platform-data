# Graceful Shutdown and Preserving In-Flight Work

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application can receive business events, persist notifications to an outbox, pull work from a queue, and send messages to Slack via Incoming Webhooks or the Slack Web API. During a new version deployment, scale-down, or Kubernetes pod replacement, the process may receive a stop signal while a worker is actively sending a message. If the application exits immediately, notifications can be lost, processed twice, or inaccurately marked as succeeded or failed.

Graceful shutdown is a controlled stop procedure: stop accepting new work, let in-flight tasks finish within an allowed deadline, persist results durably, and leave unfinished work so another worker can resume it. This is the responsibility of the entire notification pipeline, not just the HTTP server. Spring Boot's graceful shutdown configuration drains in-flight HTTP requests, but it does not automatically stop custom pollers, queue consumers, schedulers, or Slack delivery workers.

## Goals of Graceful Shutdown

A safe stop must guarantee:

- The application stops accepting new requests or notifications once draining starts.
- Workers stop claiming new jobs while giving in-flight jobs a chance to finish.
- Slack delivery results are written to the database before the process exits.
- Unstarted or unacknowledged jobs remain eligible for reassignment.
- Jobs with uncertain outcomes after timeouts are not arbitrarily marked as failed.
- Dead workers' leases or locks have expirations so other instances can recover them.
- Shutdown has a deadline; once expired, the process exits and recovery mechanisms take over the rest.

Graceful shutdown cannot guarantee Slack receives a message exactly once. The database and Slack do not participate in the same transaction. If Slack processed a request before the process died prior to persisting the response, the outcome may be unknown and retries could create duplicate messages. The system must combine business-level idempotency, attempt state, and reconciliation to handle this scenario.

## Overall Stop Sequence

A common operational sequence:

```text
SIGTERM / drain command
        |
        v
Mark instance NOT_READY
        |
        v
Stop accepting new requests / events / jobs
        |
        v
Stop claiming new notifications
        |
        v
Wait for in-flight tasks to finish within deadline
        |
        +--> Certain outcome -> persist SENT / FAILED / PENDING
        |
        +--> Uncertain -> persist UNKNOWN or let lease expire
        |
        v
Release unstarted leases and close resources
        |
        v
Process exits before termination deadline
```

Do not start by immediately closing the HTTP client, database pool, or Redis connections, because active workers may need them to save results. Stop intake and claiming first, drain workers next, and close dependencies last.

## Distinguishing Types of Work to Stop

A Slack sender application often has multiple sources of work. Each source needs its own stop strategy:

| Component | What to Do on Shutdown | Recovery Mechanism |
|---|---|---|
| Outbound-request HTTP endpoint | Reject new requests after readiness flips to not ready; finish accepted requests within deadline | Client retry or outbox already recorded the request |
| Message broker consumer | Pause/stop receiving new messages; finish or allow redelivery for in-flight messages | Broker redelivery when unacknowledged |
| Outbox poller | Stop claiming new rows | Unclaimed rows remain in the outbox |
| Slack delivery worker | Wait for in-flight attempts; save results or unknown state | Lease timeout/reconciliation and retry policy |
| Retry scheduler | Stop scheduling new retry turns in the stopping process | `next_attempt_at` is durably stored for another instance to pick up |
| Internal scheduled task | Stop triggering new schedules and persist job state | Another scheduler resumes from the database or job store |
| Slack scheduled message already accepted by Slack | No need to keep the process alive waiting for Slack to send | The schedule lives in Slack; manage/cancel via Web API if needed |

The last point is crucial: once `chat.scheduleMessage` is accepted by Slack and the app has saved `scheduled_message_id`, the send schedule belongs to Slack's platform. The Java process can shut down while the schedule remains intact. If the application holds an in-memory timer and calls a webhook when the time arrives, that is an internal schedule and must be persisted durably; never treat in-memory timers as reliable scheduling sources.

## Decoupling Ingestion from Sending with a Transactional Outbox

To avoid losing notifications when the app stops, business requests should write notification intents/outbox rows to the database within the same transaction as the business state change. The HTTP endpoint can return accepted once the transaction commits; workers deliver to Slack afterward.

```text
Business request
      |
      v
Database transaction
  - update business state
  - insert notification outbox row
      |
      v
Commit durable
      |
      v
Outbox worker claims row
      |
      v
Slack Web API / Incoming Webhook
      |
      v
Persist delivery result
```

If the process dies before a worker picks up the row, the notification stays safely in the database. If a worker is actively sending, claim/lease state lets the system track ownership and recover after lease expiration.

Abbreviated table example:

```sql
CREATE TABLE slack_notification_outbox (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    recipient_key VARCHAR(160) NOT NULL,
    purpose VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, event_id, recipient_key, purpose)
);
```

The unique constraint prevents creating duplicate intents for the same event, recipient, and purpose. `lease_owner`/`lease_until` tell other workers when an abandoned row can be recovered. Payloads should be constructed from sanitized data; never store bot tokens or Incoming Webhook URLs in the row.

## Stopping New Job Claims Before Draining

Workers need a status flag to stop picking up new work. Once the drain flag is set:

- Pollers execute no more claim queries.
- Consumers accept no new messages or pause subscriptions.
- Callbacks queued in the executor must not start processing if they have not been durably claimed.
- Active workers are allowed to continue until completion or deadline.

Do not merely call `executor.shutdown()` while forgetting to stop the poller. The poller could keep submitting tasks while the executor is shutting down, throwing `RejectedExecutionException` or leaving rows claimed but unprocessed.

An interface to separate intake from workers:

```java
public interface NotificationIntake {
    void stopAccepting();
}

public interface NotificationDrain {
    int inFlightCount();
    boolean awaitCompletion(Duration timeout) throws InterruptedException;
    void releaseUnstartedClaims();
}
```

`stopAccepting()` must be idempotent: calling it multiple times keeps it stopped. `releaseUnstartedClaims()` must only release jobs guaranteed not to have sent a request to Slack yet. Never release an attempt mid-HTTP request just because shutdown started.

## Configuring Graceful Shutdown in Spring Boot

Spring Boot can enable graceful shutdown for its embedded web server:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s
```

`server.shutdown: graceful` tells the server to stop accepting new connections and allow active requests to finish up to the server's capabilities. `spring.lifecycle.timeout-per-shutdown-phase` caps the maximum duration for a single lifecycle phase during context stop. This does not guarantee all custom workers finish; you must design `SmartLifecycle` beans and application deadlines accordingly.

With Spring Boot/Spring Framework, beans implementing `SmartLifecycle` participate in ordered start/stop phases. During shutdown, higher phases stop before lower phases; assign phases so intake stops before worker draining, and dependencies like connection pools close only after workers finish. If using `@PreDestroy`, perform only brief, repeatable cleanup; avoid placing complex drain orchestration inside callbacks without explicit deadlines.

## Orchestrating Worker Lifecycle

The example below illustrates a coordinator managing intake flags and drain timeouts. Interfaces like `NotificationIntake` and `NotificationDrain` are internal components that must wire into your actual queue/poller:

```java
@Component
public class SlackWorkerLifecycle implements SmartLifecycle {
    private final NotificationIntake intake;
    private final NotificationDrain drain;
    private final Executor shutdownCoordinator;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public SlackWorkerLifecycle(
            NotificationIntake intake,
            NotificationDrain drain,
            @Qualifier("shutdownCoordinator") Executor shutdownCoordinator) {
        this.intake = intake;
        this.drain = drain;
        this.shutdownCoordinator = shutdownCoordinator;
    }

    @Override
    public void start() {
        running.set(true);
    }

    @Override
    public void stop(Runnable callback) {
        if (!running.compareAndSet(true, false)) {
            callback.run();
            return;
        }

        intake.stopAccepting();
        shutdownCoordinator.execute(() -> {
            try {
                boolean drained = drain.awaitCompletion(Duration.ofSeconds(30));
                if (!drained) {
                    drain.releaseUnstartedClaims();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                drain.releaseUnstartedClaims();
            } finally {
                callback.run();
            }
        });
    }

    @Override
    public void stop() {
        intake.stopAccepting();
        try {
            boolean drained = drain.awaitCompletion(Duration.ofSeconds(30));
            if (!drained) {
                drain.releaseUnstartedClaims();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            drain.releaseUnstartedClaims();
        }
        running.set(false);
    }

    @Override public boolean isRunning() { return running.get(); }
    @Override public boolean isAutoStartup() { return true; }
    @Override public int getPhase() { return 100; }
}
```

This example illustrates structure, not a drop-in implementation for every queue. Ensure `shutdownCoordinator` remains active while lifecycle callbacks wait and is not shut down before the coordinator finishes. Phase `100` is an example value; design relative phases among intake, workers, and dependencies in your application. `stop()` and `stop(Runnable)` must share the same drain rules so the two shutdown paths do not diverge.

In production, deadlines should be injected from configuration and shared across components. Never give a worker a 60-second timeout when the pod only has 30 seconds before being killed.

## Managing Thread Pools and In-Flight Tasks

With `ThreadPoolTaskExecutor`, configure it to wait for submitted tasks to complete:

```java
@Bean
public ThreadPoolTaskExecutor slackDeliveryExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("slack-delivery-");
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(25);
    return executor;
}
```

Enabling task waiting does not automatically stop pollers or prevent code from submitting new tasks. Therefore, stop intake before executor shutdown begins. Bound queue capacity so shutdown does not have to drain a massive backlog; unstarted jobs should stay in a durable outbox/queue for another instance to handle.

If `awaitTermination` expires, `shutdownNow()` may interrupt threads. Slack-sending code must handle interruption properly:

```java
try {
    sendSlackRequest(notification);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    deliveryStateService.recordInterrupted(notification.id());
}
```

Do not swallow `InterruptedException` and keep retrying. If interruption occurred before sending the HTTP request, the job can return to pending. If the request was already sent without receiving a response, the state must be treated as unknown and left to reconciliation/retry policy.

## Acknowledging Message Brokers at the Right Time

If notifications arrive via Kafka, RabbitMQ, or another broker, ACK controls whether messages are redelivered when a consumer stops. Never ACK before work is durably stored.

Two common patterns:

**Pattern A — broker message only triggers intent creation:** the consumer persists the notification intent/outbox row in the database, commits, and then ACKs the broker. Workers deliver to Slack from the outbox. If the process stops after commit but before ACK, the broker may redeliver; the unique constraint prevents duplicate intents.

**Pattern B — consumer handles delivery directly:** ACK only after durably persisting the delivery result or a deferred/retry state. If the process is killed before ACK, the broker redelivers; handlers must be idempotent to avoid duplicate side effects.

During graceful shutdown, pause/stop consumers so the broker delivers no new messages. Wait for active handlers to finish within the deadline. Unfinished handlers must never emit fake ACKs. With manual acks, verify the exact semantics of your client library and broker; consumer `stop()` does not always automatically wait for every callback to finish.

## Leases and Recovering Abandoned Jobs

Workers can die abruptly due to OOM, node failure, or `SIGKILL`, so graceful shutdown is only an additional safeguard. Every claim requires a lease:

```text
status       = SENDING
lease_owner  = instance-7
lease_until  = 2026-12-13T12:40:00Z
attempt      = 3
```

A worker may only claim a row if no active lease exists or the prior lease has expired. Upon completion, update results conditionally on `lease_owner`/version so a stale worker cannot overwrite a newer worker's outcome.

PostgreSQL claim example:

```sql
WITH candidate AS (
    SELECT id
    FROM slack_notification_outbox
    WHERE status IN ('PENDING', 'RETRY')
      AND (next_attempt_at IS NULL OR next_attempt_at <= now())
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_outbox AS job
SET status = 'SENDING',
    lease_owner = :instance_id,
    lease_until = now() + interval '45 seconds',
    attempt_count = attempt_count + 1,
    updated_at = now()
FROM candidate
WHERE job.id = candidate.id
RETURNING job.*;
```

Lease duration must exceed normal processing time or be extended by heartbeats while the job runs. Never set a lease shorter than the HTTP request timeout, or a second worker can claim the same job while the first is still sending. During shutdown, if a job has not started sending, its lease can be conditionally released. If the request has left the process, do not clear the lease and hand it straight to another worker without handling outcome uncertainty.

The claim query above selects only `PENDING` and `RETRY`; it does not automatically pick up expired-lease `SENDING` rows. A recovery/reaper job should find `SENDING` rows with `lease_until < now()`, transition them to `OUTCOME_UNKNOWN` via conditional lease/version updates, and run reconciliation. If it verifies the prior attempt never reached Slack, it can move to `RETRY`; if it finds the posted message, mark `SENT`; if undetermined, apply your duplicate-handling policy. Never drop every expired `SENDING` row straight back to `PENDING`, because Slack may have already accepted the previous request.

## Distinguishing Delivery States During Shutdown

Workers should persist state according to certainty:

| Situation at Shutdown | State to Handle |
|---|---|
| Job unclaimed | Keep `PENDING`; another instance picks it up |
| Claimed but request not yet sent | Release lease or let lease expire; keep `PENDING` |
| Received HTTP `200` and webhook body `ok` or Web API `ok=true` | Save `SENT` before closing database connection |
| Slack returned permanent error | Save `FAILED` with sanitized error code |
| Slack returned `429` | Save `RETRY`/`PENDING` and `next_attempt_at` per `Retry-After` |
| Slack returned transient retryable error | Save `RETRY` with backoff and attempt count |
| Request sent but process stopped before response | `OUTCOME_UNKNOWN` or let lease expire then reconcile |
| Response received but not yet committed to DB | Needs reconciliation; do not assume DB persisted |

Do not convert all `SENDING` jobs to `FAILED` upon SIGTERM. Doing so risks resending messages Slack already posted. Similarly, do not mark everything `SENT` merely because the worker invoked the HTTP client.

## Shutdown Deadlines and Time Budgets

In Kubernetes, `terminationGracePeriodSeconds` bounds the time from pod termination start until the container is forcibly killed. The `preStop` hook also consumes time from this grace period. Application drain time must be shorter than the time remaining after `preStop` and other shutdown steps.

Illustrative time budget:

| Phase | Expected Duration |
|---|---:|
| Readiness flips not ready and endpoints leave service routing | 5 seconds |
| Stop consumers/pollers and halt new claims | 3 seconds |
| Drain active requests/workers | 25 seconds |
| Persist results, close pools, and flush telemetry exporters | 5 seconds |
| Runtime/OS margin | 7 seconds |
| Example total grace period | 45 seconds |

These are not default numbers. Measure p95/p99 Slack request times, database commits, and worker drain times to pick deadlines. If a notification has a 20-second HTTP timeout, you cannot set a 10-second drain timeout and expect every request to finish. Conversely, do not let one worker stall a pod for 10 minutes waiting on a slow Slack endpoint; after the deadline, let queues/leases recover.

## Kubernetes: Readiness, preStop, and SIGTERM

Kubernetes typically marks a pod terminating, runs `preStop` if configured, sends `SIGTERM` to the process, and waits `terminationGracePeriodSeconds` before sending `SIGKILL`. Coordinate readiness with application lifecycle:

1. When draining starts, readiness flips to `REFUSING_TRAFFIC` so Services stop routing new requests to the pod.
2. Stop intake/consumers and pollers.
3. Drain in-flight requests and workers.
4. Close dependencies after work needing them has stopped.
5. Exit before the grace period expires.

Example configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 35s

management:
  endpoint:
    health:
      probes:
        enabled: true

terminationGracePeriodSeconds: 50
```

`terminationGracePeriodSeconds` actually belongs in the Pod spec, not `application.yml`; the snippet above combines both groups for illustration and must be placed in the right files. Abbreviated Pod spec example:

```yaml
spec:
  terminationGracePeriodSeconds: 50
  containers:
    - name: notification-service
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
```

`/internal/drain` is an internal endpoint implemented by the application; protect it with network policies or proper authentication. It should flip readiness to not ready and stop intake idempotently. If using `preStop`, remember hook time comes out of the grace period; avoid long sleeps just waiting for endpoint routing updates. Readiness propagation and endpoint removal are asynchronous, so the app must still handle late-arriving requests during the transition window.

Without `preStop`, the application can react to `SIGTERM` and begin draining in lifecycle callbacks. Test your actual runtime/container entrypoint; the Java process must receive `SIGTERM` directly rather than having a shell wrapper swallow the signal.

## Readiness vs. Liveness

Readiness answers whether the pod should receive new traffic; liveness answers whether the process is still healthy. During draining:

- Readiness should transition to `REFUSING_TRAFFIC`.
- Liveness must not fail just because the app is draining, or Kubernetes may prematurely restart/kill the pod.
- Startup probes still reflect initial startup readiness and are not used to control shutdown.

With Spring Boot Actuator, publish the readiness state:

```java
AvailabilityChangeEvent.publish(
    applicationContext,
    this,
    ReadinessState.REFUSING_TRAFFIC);
```

Once startup finishes and intake is ready, Spring Boot normally sets readiness to `ACCEPTING_TRAFFIC`; if managing state manually, ensure it only re-enables when dependencies and workers are ready. Protect the drain endpoint so external callers cannot arbitrarily take pods out of rotation.

## Stopping Retry Schedulers and Internal Scheduled Jobs

Retry schedulers must stop creating new tasks once draining starts. Scheduled retries must live in the database via `next_attempt_at`, not solely in `ScheduledExecutorService` memory.

On shutdown:

- Stop triggering schedulers/pollers.
- Do not delete `RETRY` rows or reset `next_attempt_at`.
- Wait for active retry tasks to finish or handle per outcome certainty.
- Preserve pending future schedules for another instance to resume after restart.
- For cron jobs generating digests, persist checkpoints or use distributed locks to prevent two instances from generating the same digest.

If using Quartz or a scheduler with a persistent job store, verify misfire policies and cluster modes. If using `@Scheduled` with in-memory state only, schedules can be lost on process stop. For important notifications, store schedules and state in a database/broker.

## Protecting In-Flight Messages and Unknown Outcomes

Shutdown can occur after an HTTP request has been sent to Slack. If the process receives `SIGTERM`, a thread is interrupted, or a connection closes, you cannot conclude Slack did not process the request.

Handling rules:

- If no request bytes were sent: safe to return the job to pending.
- If the request was sent and a response received: persist the response classification.
- If the request was in transit or awaiting response: record `OUTCOME_UNKNOWN` when possible; if the process dies before writing, another worker's lease expiry will detect the stale `SENDING` row.
- Recovery workers must run reconciliation or apply the chosen retry policy; never assume the prior request definitely failed.

To reduce duplicates, include a notification reference in messages when appropriate, retain attempt history, and maintain a lookup procedure for sent messages if Slack APIs/scopes allow. Never claim exactly-once delivery based solely on graceful shutdown or outbox unique constraints.

## Closing Resources in Order

Dependencies needed during draining must stay up until the last worker finishes:

1. Readiness and ingress admission.
2. Broker consumers, pollers, and scheduler intake.
3. Worker executors and in-flight HTTP requests.
4. Database/Redis clients used to persist state, leases, and retries.
5. HTTP client/connection pool to Slack.
6. Metrics/tracing/logging exporters.

Exact order depends on bean lifecycle phases and the dependency graph. Never close the database pool before workers persist `SENT`/`RETRY`; never close loggers/exporters before flushing required shutdown metrics. Also do not keep exporters open indefinitely; set flush timeouts shorter than the final deadline.

## Testing Graceful Shutdown

Unit tests for coordinators and integration tests for the application must verify both stopping intake and preserving jobs:

| Scenario | Expected Result |
|---|---|
| Shutdown with no jobs | Intake stops and process exits quickly |
| Pending unclaimed jobs exist | Jobs remain in outbox for another instance to process |
| Worker sending and Slack returns success before deadline | `SENT` result is committed before DB closes |
| Worker sending and Slack returns `429` | `next_attempt_at` is persisted before exit |
| Worker sending and Slack returns permanent error | `FAILED` with sanitized error code is saved |
| Request times out during shutdown | Not marked `SENT`; handled as unknown/reconciliation |
| Poller ticks during shutdown | Claims no new jobs after intake stops |
| Consumer processing broker message | ACK only after state is durable; otherwise broker redelivers |
| Worker crashes abruptly | Lease expires and another instance reclaims |
| Two instances recover same lease | Only one claims it via atomic lock/condition |
| Shutdown exceeds deadline | Unstarted claims released; in-flight outcomes not assumed failed |
| Kubernetes readiness | Pod flips not ready before drain completes |
| Liveness during drain | Does not trigger unwanted early restart |
| Slack scheduled message already accepted | Schedule persists on Slack after app stops |
| Internal scheduled notification | Schedule is durably persisted and resumes after restart |

Include integration tests that boot the Spring context, use a mock worker with a latch to hold an active job, trigger shutdown, and verify new jobs are not claimed. Then release the latch, let the worker persist its result, and assert the lifecycle callback completes only after draining. Add process-level tests sending `SIGTERM` inside a test container to confirm the real entrypoint and termination timeouts.

Do not rely only on `context.close()` tests; test the real `SIGTERM`/Kubernetes path because `preStop`, readiness propagation, and process wrappers can alter timing and ordering.

## Observing the Shutdown Process

Emit bounded metrics/logs to verify whether drains complete cleanly:

- `shutdown_started` and elapsed time from start to process exit.
- In-flight notification count when drain begins.
- Counts of pending, claimed, released, and outcome-unknown jobs.
- Count of consumers/pollers stopped from accepting work.
- Workers finishing before the deadline vs. timing out.
- Active leases remaining at process exit.
- Recovery/reconciliation counts after restart.

Logs should include instance reference, operation ID, notification reference, and state; omit bot tokens, webhook URLs, or full payloads. If shutdowns frequently hit the deadline, reduce claim batch sizes, adjust drain timings reasonably, or tighten HTTP timeouts per SLA rather than infinitely increasing the termination grace period.

## Implementation Principles

- Use a transactional outbox or durable queue so notifications do not depend on process memory.
- Transition readiness to not ready and stop intake/claiming before draining workers.
- Allow in-flight tasks to finish within a deadline; persist results before closing DB/Redis.
- Configure `server.shutdown: graceful` for the HTTP server with matching lifecycle timeouts, while still managing custom workers/pollers explicitly.
- Use `SmartLifecycle` or an explicit coordinator to order stops; avoid stuffing orchestration into `@PreDestroy`.
- ACK brokers only after intents/results are durably saved; never issue fake ACKs on shutdown.
- Use leases, owners/versions, and expirations to recover abandoned jobs after crashes.
- Never convert all `SENDING` jobs to `FAILED`; distinguish unsent requests from unknown outcomes.
- Store retries/schedules in the database; do not rely on in-memory timers for critical notifications.
- Set drain times shorter than the Kubernetes termination grace period and test real `SIGTERM`.
- Close dependencies after workers; keep DB, HTTP clients, and telemetry alive during drain.
- Test pending jobs, in-flight jobs, `429`s, timeouts, broker redelivery, lease recovery, and scheduled messages.

Graceful shutdown and preserving in-flight work allow Java/Spring applications to deploy, scale down, and restart without losing pending notifications. When intake stops first, workers drain under a deadline, states are durably persisted, and leases enable crash recovery, the system preserves continuity even when Slack deliveries are interrupted mid-flight.

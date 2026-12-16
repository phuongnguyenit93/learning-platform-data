# Closing Resources, Executors, and Awaiting In-Flight Tasks on Application Shutdown

Java/Spring applications sending Slack notifications typically manage HTTP clients, executors, schedulers, and background work queues. When the process shuts down, these components must be closed in order so in-flight requests have time to finish, unprocessed work is not lost, and connection pools are released. Simply calling `System.exit`, killing threads, or closing the HTTP client immediately upon receiving a shutdown signal can drop notifications or leave delivery states ambiguous.

With the Slack Java SDK, distinguish the Web API client, the underlying HTTP transport, and executors created by the application to run async tasks. `MethodsClient` is a method-calling facade; transport lifecycle ownership depends on how the Slack SDK was initialized and the library version. Do not create and close clients for every message. Let Spring manage shared beans and only close resources the application truly owns.

```mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Stop accepting new events]
    B --> C[Pause consumers and schedulers]
    C --> D[Await running Slack tasks]
    D --> E{Drain window expired?}
    E -->|No| F[Complete and update status]
    E -->|Yes| G[Persist or return unfinished tasks to queue]
    F --> H[Shutdown executor]
    G --> H
    H --> I[Await executor termination]
    I --> J[Close application-owned HTTP client]
    J --> K[Close Spring context]
```

## 1. Why Is Graceful Shutdown Needed?

A Slack send operation may be in various states when the application receives a shutdown signal:

- A worker has not started yet, with the job sitting in the executor queue.
- A worker has started calling `chat.postMessage` but has not yet received a response.
- Slack has created the message, but the connection drops before the application receives `ok: true`.
- The message succeeded and the worker is calling another API to fetch a permalink or update status.
- A retry has been scheduled but its execution time has not yet arrived.

If executors or HTTP clients close too early, workers can be rejected, interrupted, or throw mid-flight exceptions. Marking all jobs as failed and replaying them immediately can cause a Slack message to appear twice. Marking them succeeded before confirmation risks dropping alerts that were never actually sent.

Graceful shutdown is the process of stopping new work intake, giving running tasks a bounded window to finish, persisting state for remaining work, and then closing resources. It does not guarantee every request succeeds; the goal is controlled termination and preserving enough state to resume after restart.

## 2. Distinguishing Resources to Manage

In a Spring application using the Slack Java SDK, resources may include:

| Component | Role | Who Should Manage Lifecycle? |
|---|---|---|
| `MethodsClient` | Calls the Slack Web API using a token | Spring bean or service owning client configuration |
| `Slack` SDK facade | Creates clients per SDK configuration | Shared bean or singleton depending on initialization |
| HTTP client/connection pool | Manages network connections and requests | Transport owner; close only once |
| `ExecutorService` | Executes async Slack send tasks | Spring bean or component that created the executor |
| `ThreadPoolTaskExecutor` | Executor integrated with Spring lifecycle | Spring container |
| `ScheduledExecutorService`/scheduler | Schedules retries or periodic jobs | Spring scheduler or bean owning the scheduler |
| Consumer/message listener | Receives events from broker | Container/listener lifecycle |
| Outbox/retry store | Persists unfinished work | Database; not closed like a thread pool |

Not every application creates all of the above itself. For example, if the Slack Java SDK manages its HTTP client internally, the application should not attempt to close a pool the SDK does not expose publicly. Conversely, if the application passes a custom-built HTTP client into SDK configuration, clearly designate which bean owns that client and which bean closes it.

An important rule is that each resource has a single lifecycle owner. Avoid having both a service's `@PreDestroy` and a Spring bean destroy method call `shutdown()` or `close()` on the same object.

## 3. Using the Slack Java SDK as a Shared Bean

Do not initialize `Slack.getInstance()` or `MethodsClient` per notification. Creating shared clients reuses configuration, transport, and connection pools. Tokens can be bound per workspace; with multiple workspaces, keep clients isolated per configuration without mixing tokens.

Basic configuration example:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    Slack slackSdk() {
        return Slack.getInstance();
    }

    @Bean
    MethodsClient slackMethodsClient(Slack slack, SlackProperties properties) {
        return slack.methods(properties.botToken());
    }
}
```

`SlackProperties` is application configuration holding the bot token from a secret manager or environment variables. This example illustrates sharing clients; configuration types and SDK signatures may vary by dependency version. Never log `SlackProperties`, tokens, or authorization headers.

If using `Slack.getInstance()` as the library's shared singleton, do not close it after every send or within a request scope. If the application creates a dedicated Slack instance with its own HTTP client, check lifecycle APIs supported by your SDK version and close that instance only after all requests finish. Do not assume every version of `Slack` or `MethodsClient` implements `AutoCloseable`; verify against the actual dependency before writing closing code.

## 4. Who Owns the HTTP Client and Connection Pool?

The Slack Java SDK uses an HTTP transport to call the Web API. Some configurations allow supplying custom settings or HTTP clients. Lifecycle depends on where the transport was created:

- If the SDK creates and manages the transport internally, follow shutdown guidance for your exact SDK version; do not manually close a client the application does not own.
- If the application creates an HTTP client and passes it into the SDK, the application usually owns it and must close it after all requests using it have stopped.
- If multiple beans or services share one HTTP client, close it only from the shared owning bean; never close it from individual child services.
- If the transport is managed by another library or container, follow that container's lifecycle.

Do not close the connection pool immediately upon receiving a shutdown signal while workers are still sending to Slack. Doing so can abort in-flight requests. The safe sequence is stopping task intake, draining the executor, and only then closing application-owned transport.

When configuring timeouts, align connect timeout, read/response timeout, and call timeout with the drain window. A request without a finite timeout can keep shutdown waiting indefinitely. Configuration property names depend on the HTTP client and Slack SDK version; configure them on the exact transport layer actually in use.

## 5. Managing Executors with Spring `ThreadPoolTaskExecutor`

If the application uses `@Async` or submits Slack tasks to a thread pool, declare the executor as a Spring bean. Spring can initialize and shut down the bean according to the application context lifecycle.

Example executor configuration with a bounded queue and shutdown wait:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.ThreadPoolExecutor;

@Configuration
@EnableAsync
public class SlackExecutorConfiguration {
    @Bean(name = "slackNotificationExecutor")
    ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

`setWaitForTasksToCompleteOnShutdown(true)` instructs the executor to wait for accepted tasks to process when Spring shuts down the bean. `setAwaitTerminationSeconds(30)` sets a finite wait window. A bounded queue limits memory usage and makes clear when the system must reject or persist new work.

Do not call `executor.shutdown()` yourself inside another service when Spring manages `ThreadPoolTaskExecutor`. Let the container run the destroy lifecycle. When using `@Async`, specify which executor to use:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class SlackAsyncNotifier {
    private final SlackNotificationSender sender;

    public SlackAsyncNotifier(SlackNotificationSender sender) {
        this.sender = sender;
    }

    @Async("slackNotificationExecutor")
    public CompletableFuture<SendResult> send(NotificationCommand command) {
        return CompletableFuture.completedFuture(sender.send(command));
    }
}
```

This example assumes `sender.send` returns `SendResult` and handles errors per internal contract. In real applications, if exceptions escape an `@Async` method, ensure errors are observed and job state updated; avoid `void` return types when tracking per-send outcomes.

## 6. Using a Self-Managed `ExecutorService`

If not using a Spring executor, the component creating the `ExecutorService` is responsible for stopping it. The basic sequence is calling `shutdown()` to stop accepting new tasks, waiting for running and queued tasks to finish, and only calling `shutdownNow()` once the timeout expires.

Example with a service-owned executor:

```java
import jakarta.annotation.PreDestroy;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class SlackWorkerPool {
    private final ExecutorService executor;

    public SlackWorkerPool(ExecutorService executor) {
        this.executor = executor;
    }

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @PreDestroy
    public void stop() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(25, TimeUnit.SECONDS)) {
                List<Runnable> notStarted = executor.shutdownNow();
                recordTasksForRecovery(notStarted);

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    recordShutdownTimeout();
                }
            }
        } catch (InterruptedException interrupted) {
            List<Runnable> notStarted = executor.shutdownNow();
            recordTasksForRecovery(notStarted);
            Thread.currentThread().interrupt();
        }
    }

    private void recordTasksForRecovery(List<Runnable> tasks) {
        // Unstarted work must remain in the outbox or be rescheduled.
    }

    private void recordShutdownTimeout() {
        // Record that the executor did not stop within the allotted time.
    }
}
```

This is an illustrative pattern. `shutdownNow()` returns unstarted tasks and attempts to interrupt running ones; it does not guarantee all I/O stops immediately. Do not ignore the returned task list if those tasks exist solely in memory. Better yet, have executors hold only IDs of work already durably persisted in an outbox or queue so another worker can resume after restart.

If an executor is created and registered as a bean with a `destroyMethod`, let Spring invoke shutdown. Do not configure both a destroy method and a `@PreDestroy` on the same executor unless there is a clear reason and the behavior has been tested.

The example uses `jakarta.annotation.PreDestroy`, appropriate for modern Spring versions based on Jakarta EE. For Spring Boot 2/Spring 5 applications still using the Java EE namespace, the import may be `javax.annotation.PreDestroy`; use the namespace matching your platform version.

## 7. Stopping New Work Intake Before Draining

Waiting for an executor to finish only works when producers stop submitting new tasks. During shutdown, execute in order:

1. Stop accepting new requests or events that generate notifications.
2. Stop schedulers creating new send batches and new retries.
3. Pause consumers or stop polling message brokers.
4. Let handlers that already received events finish durable persistence or follow ack policies.
5. Wait for running Slack tasks to finish within the drain window.
6. Close executors and transports last.

If consumers keep accepting messages after the executor shuts down, submissions will be rejected. If schedulers keep generating retries while queues are draining, shutdown can drag on or leave work stranded in memory. Therefore, coordinate producers and consumers alongside executors.

With brokers, acknowledge messages only after the application has durably persisted the work to an outbox or completed processing per system semantics. If acknowledged too early while the task exists only in executor memory, shutdown can lose notifications. If acknowledged after Slack confirms, the broker may redeliver if the consumer dies before acking; deduplicate using event IDs in that case.

## 8. Coordinating Shutdown Order with Spring Lifecycle

Spring provides `SmartLifecycle` to manage components requiring start/stop ordering. Higher phases start later and stop earlier. You can configure executors to start before consumers, so consumers stop before executors and no new tasks are submitted while executors drain.

Conceptual example:

```java
import org.springframework.context.SmartLifecycle;

public class SlackEventConsumerLifecycle implements SmartLifecycle {
    private volatile boolean running;

    @Override
    public void start() {
        startPolling();
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        pausePolling();
        waitForCurrentDeliveryToBePersisted();
        running = false;
        callback.run();
    }

    @Override
    public void stop() {
        pausePolling();
        running = false;
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 100;
    }

    private void startPolling() { /* start broker listener */ }
    private void pausePolling() { /* stop receiving new events */ }
    private void waitForCurrentDeliveryToBePersisted() { /* bounded wait */ }
}
```

This example only illustrates lifecycle structure; broker methods are placeholders to replace with real consumer APIs. Set the consumer phase higher than the executor phase so consumers stop first. Invoke `stop(Runnable)`'s callback only after the listener has stopped accepting work and completed durable handoff. Do not invoke the callback immediately upon issuing a pause request if the listener is still receiving messages.

If using Spring Kafka, Rabbit listener containers, or another broker, prefer the container's built-in pause/stop and graceful shutdown mechanisms. Do not write a competing consumer lifecycle to control the same listener if the container already owns its lifecycle.

## 9. Awaiting Slack Tasks Within a Bounded Window

Never wait indefinitely for all tasks. Set a clear drain time budget, such as 30 seconds, and ensure HTTP timeouts and retries stay within that budget.

Timing configurations must be considered together:

| Parameter | Example | Role |
|---|---|---|
| HTTP connect timeout | 2 seconds | Limits connection establishment time |
| HTTP response/read timeout | 5 seconds | Limits time waiting for response |
| Single Slack call | 7 seconds max per config | Caps a single request |
| Drain window | 30 seconds | Time the app gives running tasks to finish |
| Platform shutdown grace | 45 seconds | Time container/process manager gives process to stop |

The numbers above are examples illustrating relationships. Measure actual latency, including DNS, TLS, retries, and pending task counts. The drain window must be shorter than the platform's termination grace period, leaving margin for Spring to close its context and flush final logs.

If a task retries multiple times, total retry duration must not stretch past the drain window. Once shutdown begins, stop scheduling new retries and persist `nextAttemptAt` so workers resume after restart. Never block threads waiting on backoff via `Thread.sleep` while the application is shutting down.

## 10. Handling `CompletableFuture` and Asynchronous Clients

When using the Slack Java SDK async client or APIs returning `CompletableFuture`, track futures to know which requests are still running. Never call unbounded `get()` in a shutdown hook; a hung request can keep the process from exiting.

Example awaiting a group of futures with a bounded timeout:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class SlackAsyncDrain {
    public void awaitPending(List<CompletableFuture<?>> pending) {
        CompletableFuture<Void> all = CompletableFuture.allOf(
            pending.toArray(CompletableFuture[]::new)
        );

        try {
            all.get(20, TimeUnit.SECONDS);
        } catch (TimeoutException timeout) {
            recordPendingCount(pending.stream().filter(f -> !f.isDone()).count());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (Exception failure) {
            recordAsyncFailure(failure);
        }
    }

    private void recordPendingCount(long count) { /* structured log/metric */ }
    private void recordAsyncFailure(Exception failure) { /* error handling */ }
}
```

This illustrates waiting mechanics, not a replacement for executor or HTTP client lifecycles. A completed future does not necessarily mean sending succeeded; inspect the Slack API result and update each job's status. If a future times out, never assume Slack did not create the message.

When using `MethodsAsyncClient`, identify which executor executes callbacks and which transport performs HTTP requests. Do not close the callback executor before futures complete; do not close the transport before network requests finish. Follow the documentation of your exact SDK version when closing publicly exposed SDK resources.

## 11. Recovering Unfinished Work

Executor queues exist only in memory. If the application stops or is killed after the grace period, unstarted tasks are lost without a durable record. For critical alerting systems, persist jobs to an outbox or message broker before submitting to an executor.

A notification record might include:

| Field | Meaning |
|---|---|
| `event_id` | Deduplication key from the business event |
| `recipient_key` | Logical recipient |
| `status` | `PENDING`, `SENDING`, `SENT`, `RETRY_WAIT`, `UNKNOWN`, `FAILED` |
| `attempt_count` | Number of attempts executed |
| `next_attempt_at` | Next retry timestamp |
| `lease_until` | Worker lease expiration if using claim/lease |
| `last_error_code` | Most recent error code |
| `slack_channel_id` | Slack channel if confirmed |
| `slack_message_ts` | Slack timestamp if confirmed |

During shutdown, unstarted tasks remain `PENDING`; transient errors move to `RETRY_WAIT`; confirmed successes move to `SENT`. If a request times out when Slack may have created the message but the app never received the response, use `UNKNOWN` to represent an uncertain outcome. Do not mark `FAILED` and immediately replay without evaluating duplicate-message risk.

When the application restarts, workers read `PENDING`, due `RETRY_WAIT`, and `UNKNOWN` records per reconciliation policy. Use `event_id` and unique constraints to prevent creating multiple internal jobs for the same event. Slack `chat.postMessage` must not be assumed idempotent under application-chosen keys.

## 12. Distinguishing Shutdown from Cancelling a Request

`ExecutorService.shutdown()` stops accepting new tasks while letting accepted tasks continue running. `shutdownNow()` attempts to interrupt running tasks and returns unstarted ones. `Future.cancel(true)` requests interrupting the executing thread, but does not guarantee an HTTP client or network library stops immediately if the I/O operation does not respond to interrupts.

Therefore:

- Use `shutdown()` first to drain normally.
- Use `shutdownNow()` only after timeout expiration or for emergency stops.
- Configure finite HTTP timeouts so requests do not hang indefinitely.
- Never swallow `InterruptedException`; restore the interrupt flag via `Thread.currentThread().interrupt()` when needed.
- Never treat an interrupted task as definitely failed on Slack's side.
- Persist unknown status and reprocess safely after restart.

If a task is interrupted while sending a message, Slack may already have received the request. Do not automatically resend immediately just because the thread was interrupted. Retain the event ID, request state, and trace metadata for reconciliation.

## 13. Configuring Graceful Shutdown in Spring Boot

Spring Boot can instruct its web server to stop accepting new requests and wait for in-flight requests to finish. Configure:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`server.shutdown: graceful` applies to the embedded web server. `spring.lifecycle.timeout-per-shutdown-phase` sets the wait timeout per `SmartLifecycle` phase; it is not a single global timeout across all requests and hooks. Executors, listeners, and HTTP clients must still be configured according to their respective lifecycles.

When running in containers, the orchestrator sends SIGTERM and waits a termination grace period before killing the process. The application's drain time must fit within that limit. If the platform gives only 30 seconds while the application waits 60 seconds for an executor, the process may be killed before shutdown completes.

Do not use shutdown hooks to perform long operations like making new Slack API calls or sending large digests. Hooks should only coordinate stopping intake, awaiting accepted tasks, recording final state, and closing resources. Unsent work should stay in the outbox for the next run to process.

## 14. Observing the Shutdown Process

Logs and metrics should show how the application shut down without exposing tokens or message contents.

Useful details:

- Timestamp shutdown signal was received and drain time used.
- Number of running tasks and queued tasks when stopping began.
- Counts of tasks completed, errored, timed out, or deferred for later processing.
- Number of futures still pending when the drain window expired.
- Counts of jobs persisted as `PENDING`, `RETRY_WAIT`, or `UNKNOWN`.
- Duration to close executors and transport.
- Reason for shutdown timeout if one occurred.

Never log bot tokens, webhook URLs, temporary upload URLs, `Authorization` headers, or raw payloads with sensitive data. Use `event_id`, method, recipient key, error code, and request ID for tracing.

A structured shutdown log might look like:

```json
{
  "event": "slack_notification_shutdown",
  "runningTasks": 3,
  "queuedTasks": 12,
  "completedDuringDrain": 10,
  "rescheduled": 5,
  "unknownResults": 0,
  "drainDurationMs": 24800,
  "executorTerminated": true
}
```

Numbers in this example are illustrative. Metric labels should have low cardinality; event IDs and message timestamps belong in logs or traces rather than metric labels.

## 15. Testing Graceful Shutdown

Shutdown tests should prove running tasks get time to finish, unstarted tasks are preserved, and transport closes only after no requests remain using it.

**Executor unit test:** Submit a task with a latch to control timing; call shutdown; verify the executor rejects new tasks while letting the current task complete within bounds.

**Timeout test:** Hold a task longer than the drain window; verify the application logs the timeout, requests interruption per policy, and recovers unstarted work from the outbox.

**Lifecycle ordering test:** Verify consumers pause before executor shutdown and HTTP clients close after the executor finishes.

**Async future test:** Produce succeeded, failed, and incomplete futures; verify bounded waiting and accurate job state updates.

**Slack send test:** Mock `MethodsClient` or the HTTP adapter to confirm `ok: true` responses save as `SENT`; error responses save by error code; unknown-outcome timeouts are neither marked succeeded nor blindly retried.

**Integration test:** Boot the Spring context, dispatch simulated tasks, trigger context close, and verify bean lifecycles, listeners, and executors stop in order.

Scenarios to include:

| Scenario | Expected Result |
|---|---|
| No tasks at shutdown | Executor and transport close promptly |
| One task actively sending to Slack | Task has time to finish within the drain window |
| New task submitted after shutdown | Rejected while work remains durable in outbox |
| Queue holds unstarted tasks | Tasks are not lost; another worker can resume |
| HTTP request times out | Shutdown does not hang indefinitely |
| Drain window expires | Remaining tasks logged and recovered safely |
| Consumer actively receiving messages | Consumer pauses before executor closes |
| Async future incomplete | Times out cleanly with appropriate unknown state |
| Transport shared across multiple services | Only the owner closes it last |

## 16. End-to-End Example: Stopping a Spring Notification Application

Suppose an application has a listener receiving `PaymentFailed`, an outbox persisting notifications, a `ThreadPoolTaskExecutor` running the Slack sender, and a shared `MethodsClient`. When Spring Boot receives SIGTERM, the web server stops accepting new requests in graceful mode. The listener pauses intake so no further events enter; in-flight handlers finish writing to the outbox. Schedulers stop creating new retries and only persist `nextAttemptAt` for future runs.

The executor continues running accepted tasks during the drain window. Each task calls Slack with a finite timeout, checks `ok`, and saves `channel` and `ts` on success. If a timeout leaves the outcome unclear, the record moves to `UNKNOWN` for workers to reconcile after restart. Unstarted work remains in the outbox without relying on in-memory queues.

Once the drain window ends, Spring shuts down `ThreadPoolTaskExecutor` per configured wait settings. After tasks stop, the application closes any custom HTTP client it owns. The shared `MethodsClient` is never closed inside individual services or per send. If the SDK manages transport internally, the application follows the lifecycle published by its SDK version.

Upon restart, workers read `PENDING`, due `RETRY_WAIT`, and `UNKNOWN` notifications according to their respective workflows. Confirmed successes are never resent; requests with uncertain outcomes are reconciled before replaying. Consequently, shutdown does not need to force every job through at any cost, yet preserves state so the system continues delivering alerts without dropping or arbitrarily duplicating messages.

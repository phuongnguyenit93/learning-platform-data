# `@Async`, Bounded Executors, and Background Task Exception Handling

## Why Slack Delivery Should Run in a Background Task

When a business flow creates a ticket, logs an incident, or completes a scheduled job, sending a Slack notification usually does not need to block the user's HTTP request waiting for Slack's response. Calling Slack directly in the main processing flow makes application response times depend on network latency, the Slack API, rate limits, and retries.

Spring Boot can execute methods asynchronously using `@Async`. A dedicated executor receives the notification job and runs it on a background thread. The business flow can proceed once the work is accepted, while the application tracks delivery outcomes via `CompletableFuture`, persisted state, or error handlers.

For a Slack notification system, three parts must be designed together:

1. **Asynchronous dispatch:** `@Async` offloads calls to an appropriate executor.
2. **Resource bounds:** finite thread pools and queues so the application does not accept unbounded work when Slack slows down.
3. **Error handling:** distinguishing task submission errors, exceptions inside the task, and Slack API errors returned in responses.

```mermaid
flowchart TD
    A[Business service emits event] --> B[Slack async sender]
    B --> C{Executor has capacity?}
    C -->|Yes| D[Queue or worker thread]
    C -->|No| E[TaskRejectedException]
    D --> F[Call Slack gateway]
    F --> G{Delivery result}
    G -->|Success| H[Record SENT]
    G -->|Exception or ok=false| I[Classify error and persist status]
    E --> J[Move to outbox/durable queue or report overload]
```

`@Async` only changes execution within the current process. It does not create a durable queue, guarantee work survives application restarts, or confirm Slack received the message. Those requirements demand separate delivery state and work-persistence mechanisms.

## Enabling Asynchronous Support in Spring

To let Spring process `@Async`, enable the feature with `@EnableAsync` on a configuration class:

```java
@Configuration
@EnableAsync
public class AsyncConfiguration {
}
```

Then annotate the method to run in the background with `@Async`. When calls pass through the Spring proxy, Spring dispatches method execution to the executor. Call async methods from a different bean—such as a listener or orchestration service—so the call goes through the proxy.

### Notes on Proxies and Self-Invocation

In default mode, Spring uses proxies to apply `@Async`. If one method in a class directly calls another `@Async` method in the same class, that internal call bypasses the proxy and does not run on the executor as expected.

Example that does not behave as many expect:

```java
@Service
public class SlackService {
    public void notifyTicket(SupportAlert alert) {
        sendAsync(alert); // Internal call, bypasses proxy.
    }

    @Async("slackNotificationExecutor")
    public void sendAsync(SupportAlert alert) {
        // Send to Slack.
    }
}
```

Move the async method into a separate bean and inject that bean into the calling service:

```java
@Service
public class SlackAsyncSender {
    private final SlackGateway gateway;

    public SlackAsyncSender(SlackGateway gateway) {
        this.gateway = gateway;
    }

    @Async("slackNotificationExecutor")
    public void send(SupportAlert alert) {
        gateway.send(alert);
    }
}
```

```java
@Component
public class SupportAlertListener {
    private final SlackAsyncSender sender;

    public SupportAlertListener(SlackAsyncSender sender) {
        this.sender = sender;
    }

    @EventListener
    public void on(SupportAlert alert) {
        sender.send(alert);
    }
}
```

In this example, the listener calls a separate bean, allowing the Spring proxy to dispatch delivery to the executor. With default proxy mode, prefer `public` methods invoked from outside the bean and avoid self-invoking async methods within the same instance.

## Configuring a Bounded Executor

Do not let Slack tasks use an unbounded executor. When Slack slows down or a workspace returns rate limits, waiting tasks can accumulate rapidly. An unbounded queue can pile up objects, retain data in memory, and exhaust application resources.

`ThreadPoolTaskExecutor` allows configuring:

| Property | Meaning |
|---|---|
| `corePoolSize` | Number of core worker threads kept alive |
| `maxPoolSize` | Maximum workers allowed when the queue is full |
| `queueCapacity` | Maximum tasks held waiting in the queue |
| `keepAliveSeconds` | Idle time before threads above core size are reclaimed |
| `threadNamePrefix` | Prefix identifying threads in logs and thread dumps |
| `rejectedExecutionHandler` | Policy when both pool and queue cannot accept more tasks |
| `waitForTasksToCompleteOnShutdown` | Tells the executor to wait for accepted tasks to finish on shutdown |
| `awaitTerminationSeconds` | Maximum wait time for executor termination |

An illustrative starter configuration:

```java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration {

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

Spring manages the `ThreadPoolTaskExecutor` bean lifecycle and initializes the executor when the context is created. Specify the bean name in the annotation so Slack tasks always go to the right pool:

```java
@Async("slackNotificationExecutor")
public void send(SupportAlert alert) {
    slackGateway.send(alert);
}
```

The numbers `4`, `8`, and `200` are examples only. Tune them based on Slack call latency, event traffic, workspace count, rate limits, and application resources. Never copy this configuration into production blindly without load testing.

### How the Thread Pool Uses the Queue

With `ThreadPoolExecutor`, task acceptance generally follows this order:

1. Create workers up to `corePoolSize`.
2. When core workers are busy, enqueue new tasks if queue capacity remains.
3. When the queue is full, spawn extra workers up to `maxPoolSize`.
4. When both the pool is at max and the queue is full, apply the rejection policy.

Thus, `maxPoolSize` does not immediately scale threads as tasks arrive; the queue is used first. If the queue is unbounded, the pool may keep queuing tasks and never grow toward `maxPoolSize`. Set a finite `queueCapacity` if the goal is bounding memory and creating backpressure.

### Choosing an Overload Rejection Policy

`AbortPolicy` rejects new tasks with an exception. In Spring, this is typically surfaced to the caller as `TaskRejectedException`. This is an explicit choice because the system knows the task was not accepted by the executor and can persist it for later processing.

Other policies:

| Policy | Behavior | Impact on notifications |
|---|---|---|
| `AbortPolicy` | Throws an error when rejecting a task | Caller can log, save to outbox, or return an overload status |
| `CallerRunsPolicy` | Runs the task on the calling thread if the executor is still active | Applies backpressure, but can slow down HTTP requests or event publishers |
| `DiscardPolicy` | Drops the new task silently | Risks losing alerts without notice |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries submission | Can drop waiting alerts and invert priority |

For support or operational alerts, avoid policies that silently discard tasks unless business rules explicitly define which notifications are disposable. `CallerRunsPolicy` also requires caution because a slow Slack call can stall the calling request or processing thread. If choosing `AbortPolicy`, catch submission failures and handle saving or reporting them; never let rejected tasks vanish from the business flow.

## Distinguishing Submission Errors from In-Task Errors

Errors happen at two distinct times:

- **Submission errors:** the executor refuses the task, usually because the pool is full or shutting down. The caller may receive `TaskRejectedException` immediately when calling through the proxy.
- **Execution errors:** the executor accepted the task, but Slack delivery throws an exception or receives a failed API result. By then the original caller has usually moved on; how the error is observed depends on the async method's return type.

Handle both. Wrapping an async call in a `try/catch` does not automatically catch exceptions thrown later on a worker thread.

## Handling Exceptions in `void` Methods

An `@Async` method returning `void` fits when the caller does not need a direct result. However, exceptions occurring after the task begins cannot be thrown back to the caller because the caller has already returned.

Spring provides `AsyncUncaughtExceptionHandler` for uncaught exceptions in `void` async methods. It can be configured via `AsyncConfigurer`:

```java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration implements AsyncConfigurer {

    private static final Logger log = LoggerFactory.getLogger(SlackAsyncConfiguration.class);

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }

    @Override
    public AsyncUncaughtExceptionHandler getAsyncUncaughtExceptionHandler() {
        return (exception, method, params) ->
            log.error("Async method {} failed", method.toGenericString(), exception);
    }
}
```

This handler only catches exceptions escaping a `void` async method. It does not handle submission errors, nor does it replace retry logic, delivery state updates, or handling `ok=false` in Slack responses. For important notifications, the handler should record the event ID or invoke a safe failure recorder; logging alone may not be enough to recover the alert.

Inside a `void` method, explicitly check the Slack SDK response:

```java
@Async("slackNotificationExecutor")
public void send(SupportAlert alert) {
    ChatPostMessageResponse response = slackGateway.post(alert);
    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }
}
```

If `post` throws `IOException` or `SlackApiException`, the exception also escapes the method and reaches `AsyncUncaughtExceptionHandler`. Still, the handler does not automatically know when to retry or whether Slack received the message; the delivery layer must classify outcomes and update state per policy.

## Using `CompletableFuture` When Tracking Outcomes

If the caller needs to know whether delivery succeeded or failed, use `CompletableFuture` instead of `void`. Exceptions thrown inside the async method complete the future exceptionally. Callers can attach `whenComplete`, `handle`, or `exceptionally` to process the outcome.

Example sender:

```java
@Service
public class SlackAsyncSender {
    private final SlackGateway gateway;

    public SlackAsyncSender(SlackGateway gateway) {
        this.gateway = gateway;
    }

    @Async("slackNotificationExecutor")
    public CompletableFuture<SlackDeliveryResult> send(SupportAlert alert) {
        SlackDeliveryResult result = gateway.send(alert);
        return CompletableFuture.completedFuture(result);
    }
}
```

If `gateway.send` throws an exception before returning, Spring completes the proxy-returned future with that exception. If the gateway returns a normal failure result object, the caller must inspect the status inside `SlackDeliveryResult`; normal future completion alone does not mean Slack accepted the message.

Example listener tracking outcomes:

```java
@Component
public class SupportAlertListener {
    private final SlackAsyncSender sender;
    private final DeliveryTracker tracker;

    public SupportAlertListener(SlackAsyncSender sender, DeliveryTracker tracker) {
        this.sender = sender;
        this.tracker = tracker;
    }

    @EventListener
    public void on(SupportAlert alert) {
        try {
            sender.send(alert).whenComplete((result, error) -> {
                try {
                    if (error != null) {
                        tracker.markFailed(alert.eventId(), error);
                    } else {
                        tracker.record(alert.eventId(), result);
                    }
                } catch (RuntimeException callbackError) {
                    log.error("Cannot record Slack delivery result for event {}",
                        alert.eventId(), callbackError);
                }
            });
        } catch (TaskRejectedException rejected) {
            tracker.markDeferred(alert.eventId(), rejected);
        }
    }
}
```

`whenComplete` usually runs on the thread completing the future, which may be an executor worker thread. Callbacks should be short, avoid slow work, and handle errors when persisting state. If a callback accesses the database, use an appropriate separate transaction; never assume the caller's transaction propagates to the async thread.

If waiting for results, `get()` can throw `ExecutionException` or `InterruptedException`, while `join()` can throw `CompletionException`. Avoid calling `get()` or `join()` directly on a request thread just to wait for Slack; doing so negates async benefits and increases latency.

### Distinguishing Exception Handlers from Future Callbacks

| Method return type | Where execution exceptions arrive |
|---|---|
| `@Async` returning `void` | `AsyncUncaughtExceptionHandler` |
| `@Async` returning `Future`/`CompletableFuture` | Future completes exceptionally; caller handles via callback or result retrieval |
| Submission rejected by executor | Caller may receive `TaskRejectedException` immediately on proxy invocation |

Do not rely on `AsyncUncaughtExceptionHandler` to catch errors from methods returning `CompletableFuture`; attach callbacks or store future results in a tracking workflow.

## Handling Slack Errors Inside Background Tasks

An async executor only determines where a task runs. It does not change Slack API handling rules. Inside the worker, still distinguish:

- Response with `ok=true`: record success and store `channel`/`ts` if needed.
- Response with `ok=false`: classify errors like `missing_scope`, `not_in_channel`, `channel_not_found`, or invalid payload; generally do not retry unchanged requests.
- HTTP `429`: read `Retry-After` and schedule a retry after that interval.
- HTTP `5xx`: bounded retries with backoff where appropriate.
- `IOException` or timeout: assess whether the request might have reached Slack; if uncertain, mark `UNKNOWN` and reconcile to prevent duplicates.

Do not block a worker thread with `Thread.sleep()` while waiting out a rate limit. Doing so reduces the workers available for other notifications and can fill the queue. Persist the retry timestamp and hand the task to a scheduler, outbox, or durable queue so the worker is freed.

## Catching Task Rejections from the Executor

With `AbortPolicy`, when both pool and queue are full, task submission fails. The caller must catch `TaskRejectedException` around the async call:

```java
try {
    slackAsyncSender.send(alert);
} catch (TaskRejectedException ex) {
    outboxRepository.markPending(alert.eventId(), "SLACK_EXECUTOR_FULL");
}
```

This is an illustrative example. If an outbox is the durable work source, persist the event and status in an appropriate transaction before or alongside submission; do not just write a log line. Another worker can read the outbox and retry once the executor has capacity.

If the caller is an HTTP request, avoid falling back to synchronous Slack delivery on that thread when the pool is full. Doing so can abruptly slow requests and add load right when the system is already overloaded. Rejection policies must translate into observable, recoverable state.

## Transactions and Business Events

Async threads do not inherit an active transaction from the calling thread. If a listener sends to Slack immediately when an entity is saved but the originating transaction later rolls back, the channel may receive an alert for a change that was never committed.

To send only after transaction commit, use `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` to receive the event post-commit, then hand delivery off to the async bean. Example:

```java
@Component
public class SupportAlertAfterCommitListener {
    private final SlackAsyncSender sender;

    public SupportAlertAfterCommitListener(SlackAsyncSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(SupportAlert alert) {
        sender.send(alert);
    }
}
```

This is a simple way to combine events and async execution. If alerts must never be lost when the process stops between commit and task submission, use a transactional outbox or durable message broker. `AFTER_COMMIT` ensures listener timing relative to the transaction, but does not by itself make the event durable work.

## Thread Context, Logging, and Tracing

Thread pools reuse worker threads. `ThreadLocal` values such as MDC logging context, certain trace contexts, or security contexts are not automatically propagated from the calling thread to background threads in all configurations.

If correlation IDs must be preserved, use a `TaskDecorator` or the context propagation mechanism supported by your observability stack. Simple example with MDC:

```java
public class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> submittedContext = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previousContext = MDC.getCopyOfContextMap();
            try {
                if (submittedContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedContext);
                }
                task.run();
            } finally {
                if (previousContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousContext);
                }
            }
        };
    }
}
```

Attach the decorator to the executor via `executor.setTaskDecorator(new MdcTaskDecorator())`. This example propagates only MDC; do not blindly copy every `ThreadLocal` or security context. Propagate only necessary context and clear context after each task so prior request data does not leak into subsequent tasks.

Logs should include event ID, sanitized workspace/channel, attempt count, send duration, and error category. Do not log bot tokens, webhook URLs, Signing Secrets, or payloads containing customer data.

## Monitoring Load and Tuning the Executor

A bounded executor is useful only when operations can observe its health. Monitor at minimum:

- Pool size and active thread count.
- Queue size, remaining queue capacity, and rejected task count.
- Completed tasks, failed tasks, and queue wait time.
- Slack call latency, `ok=false` rate, HTTP 429 count, and retry count.
- Number of events in `PENDING`, `RETRY_WAIT`, `UNKNOWN`, or dead-letter queues.

If the queue stays near full, investigate whether Slack is slow, rate-limiting, experiencing network issues, or facing increased traffic. Mechanically raising `maxPoolSize` can increase concurrency and worsen rate limits. Tune concurrency to API limits and workspace requirements, not just CPU count.

With multiple notification channels, use a dedicated executor for Slack so email or other tasks do not starve Slack workers. If ordering per ticket or incident is required, partition by key or use an ordered queue; a standard thread pool does not guarantee related messages complete in submission order.

## Shutdown and Work Durability

When the Spring `ApplicationContext` shuts down, the executor needs time to finish accepted tasks. `waitForTasksToCompleteOnShutdown` and `awaitTerminationSeconds` support graceful shutdown within the configured timeout. However, if the process is force-killed, loses power, or exceeds the termination timeout, in-memory tasks can still be lost.

If notifications can be replayed from source events, persist the event ID and delivery state for recovery. If alerts are critical and must not be lost, write them to a transactional outbox or durable broker before workers process them. The executor should only be an execution engine, not the sole store of work.

## Testing `@Async`, Overload, and Exceptions

Tests should cover proxies, executor bounds, and failure paths:

| Scenario | Expected result |
|---|---|
| Calling async sender from another bean | Method executes on a thread prefixed with `slack-notify-` |
| Calling async method via self-invocation | Test proves internal call is not proxied as expected |
| `void` async throws an exception | `AsyncUncaughtExceptionHandler` receives the exception |
| `CompletableFuture` async throws an exception | Future completes exceptionally and callback receives the error |
| Executor full under `AbortPolicy` | Caller catches `TaskRejectedException` and outbox/tracker records pending/rejected |
| Slack returns `ok=false` | Task records method failure; does not mark `SENT` |
| Slack returns HTTP 429 | Task schedules retry per `Retry-After`, without sleeping the worker |
| Slack times out after sending | Records `UNKNOWN` and reconciles before resending |
| Transaction rolls back | `AFTER_COMMIT` listener does not send an alert |
| Shutdown with active tasks | Executor waits within configured bounds and remaining work recovers if needed |

To test rejection, configure a tiny pool in tests, hold workers busy with a latch, and fill the queue before submitting an extra task. Avoid long `Thread.sleep()` calls that cause flaky tests. Mock `SlackGateway` to return success, `ok=false`, or throw exceptions deterministically.

Testing tips:

- Wait on futures or use latches with bounded timeouts; do not rely on arbitrary sleeps.
- Assert thread names or async execution evidence, not just that a method was called.
- Test submission failures separately from in-task execution failures.
- Verify the uncaught exception handler applies only to `void` methods.
- Verify the queue has finite capacity and the rejection policy is configured properly.
- Never call a production Slack workspace from unit tests.

## Pre-Deployment Checklist

- [ ] `@EnableAsync` is enabled and methods are invoked via Spring proxy.
- [ ] Slack has a dedicated executor explicitly selected via `@Async("slackNotificationExecutor")`.
- [ ] `corePoolSize`, `maxPoolSize`, and `queueCapacity` are sized from measured load; queue is bounded.
- [ ] Rejection policy is chosen intentionally and `TaskRejectedException` is handled.
- [ ] `void` methods have `AsyncUncaughtExceptionHandler` or appropriate internal error handling.
- [ ] `CompletableFuture` methods attach callbacks/consumers to record results and exceptions.
- [ ] Slack responses check `isOk()`; HTTP 429 honors `Retry-After`.
- [ ] Timeouts are treated as potentially uncertain outcomes; event IDs and reconciliation prevent duplicates.
- [ ] Retry logic does not block workers with `Thread.sleep()`.
- [ ] Transactions and post-commit dispatch timing are defined; outbox/broker is used when durability is needed.
- [ ] MDC/trace context is propagated cleanly and cleared after each task.
- [ ] Metrics exist for queue depth, active threads, rejected tasks, latency, and Slack errors.
- [ ] Graceful shutdown has an appropriate timeout and incomplete work can recover.

## Conclusion

`@Async` decouples Slack delivery from business flows, but is only safe when paired with a bounded executor and proper error handling at each stage. Use `ThreadPoolTaskExecutor` with a finite queue, choose an explicit rejection policy, catch `TaskRejectedException` at submission, and distinguish `void` exceptions from `CompletableFuture` failures. Inside the worker, still validate Slack responses, respect rate limits, and reconcile timeouts. For critical alerts, store work in a durable outbox or broker; never treat an in-memory thread pool as a zero-loss queue.

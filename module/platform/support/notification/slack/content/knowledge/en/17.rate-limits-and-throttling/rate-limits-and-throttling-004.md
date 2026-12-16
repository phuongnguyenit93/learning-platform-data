# Rate Limits, Concurrency, and Queue Capacity

A Java/Spring Slack notification system can generate many alerts at the same time: mass deployments, multi-service incidents, or an error spike producing hundreds of events. If workers send everything immediately, Slack may return HTTP 429, users receive too many messages, and internal queues grow faster than they can be drained.

Three distinct dimensions must be coordinated:

- **Send rate**: how many requests or messages are started within a time interval.
- **Concurrency**: how many HTTP requests are awaiting a response at the same instant.
- **Queue capacity**: how many jobs are held waiting to be processed.

These three quantities are related but do not replace one another. Limiting concurrency does not automatically guarantee rate limits; increasing queue size does not increase the speed at which Slack accepts messages; adding more workers does not create extra workspace quota.

This lesson explains how to interpret Slack's limits, design throttlers by workspace, method, and channel, use the Java Slack SDK `AsyncMethodsClient`, bound concurrency, and choose an appropriate queue capacity. The examples focus on Incoming Webhooks, the Web API, and notification-sending workers in Java/Spring applications.

## 1. Distinguishing Rate Limit, Concurrency, and Queue Capacity

The three concepts must be designed independently:

| Concept | Question to answer | Example |
|---|---|---|
| Rate limit | How many requests may start per second or per minute? | Do not flood the same channel |
| Concurrency limit | How many requests are allowed to run simultaneously? | At most 8 HTTP calls awaiting Slack |
| Queue capacity | What is the maximum number of waiting jobs that can be held? | Outbox can hold 2,000 unprocessed delivery jobs |

For example, if workers have 20 threads but may only send one message per second to a channel, all 20 threads calling `chat.postMessage` to that channel simultaneously can still exceed the limit even though concurrency is explicitly configured.

Conversely, if the rate limiter allows starting 10 requests/second but HTTP responses take 5 seconds, the number of in-flight requests can grow very large without a semaphore or worker cap.

Queue capacity solves a different problem: when work arrives faster than Slack accepts it, the system needs a place to store waiting jobs. Queues must be bounded so backlogs do not grow indefinitely and exhaust memory, database resources, or broker storage.

A solid design needs all three layers:

~~~text
Business events
      |
      v
Durable outbox / queue
      |
      v
Bounded worker concurrency
      |
      v
Rate limiter
  | workspace + API method
  | channel + message posting
      |
      v
Slack Web API / Incoming Webhooks
~~~

The queue persists jobs durably; workers bound parallel execution; the rate limiter decides when a request is permitted to start.

## 2. Slack's Rate Limit Scopes

There is no single number that applies to every Slack API. Limits depend on the feature and API method.

### 2.1. Limits by Web API Method and Workspace

Slack evaluates Web API requests by **app + workspace + API method** scope. Methods are grouped into tiers:

| Tier | Slack reference baseline | Characteristics |
|---|---:|---|
| Tier 1 | 1+ request/minute | Used for low-limit methods |
| Tier 2 | 20+ requests/minute | Allows more requests |
| Tier 3 | 50+ requests/minute | Common for collection-reading and paginated methods |
| Tier 4 | 100+ requests/minute | Higher quota |
| Special Tier | Varies by method | Has custom rules; read method documentation |

The numbers above are minimum reference levels published by Slack per tier, not a promise that every workspace always gets a fixed exact quota. Slack may adjust limits and burst tolerance.

Examples:

- `conversations.info` may have its own tier.
- `conversations.list` may have its own tier.
- `chat.postMessage` belongs to the Special Tier with message-posting-specific limits.
- `chat.update` has its own tier distinct from posting new messages.

Do not take one method's limit and apply it to all others. When using a new API, check the **Rate Limits** section on that method's documentation page.

### 2.2. Message Posting Limits

Slack states typical posting rates:

- Roughly **1 message/second/channel** for posting messages.
- Short bursts above this rate may be tolerated, but there is no guarantee every message in a burst will be persisted or displayed.
- `chat.postMessage` is also subject to an overall workspace-level limit.
- Incoming Webhooks also have a typical posting rate of roughly **1 message/second**.

Therefore, do not design workers around burst capability. Treat burst tolerance as a platform buffer, not a quota to exploit continuously.

If an application sends to multiple channels, it can process across channels in parallel within the overall workspace limit. However, multiple workers sending to the same channel still need to share a per-channel throttler.

### 2.3. App-Type-Dependent Limits

Slack documentation also notes differences by app distribution model. For instance, apps that are unlisted and not approved on the Slack Marketplace may be subject to Tier 1 for certain Web API methods, and have specific caps on the number of messages returned by `conversations.history` and `conversations.replies`. Internal apps and Marketplace-approved apps are not subject to those same restrictions.

When estimating throughput, determine the app installation type and read current method documentation. Do not use test results from one workspace to assert quotas for all other workspaces.

## 3. Understanding HTTP 429 and Retry-After

When exceeding limits on HTTP-based APIs, including the Web API and Incoming Webhooks, Slack may return:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
~~~

`Retry-After` specifies how many seconds to wait before retrying. For example, `Retry-After: 30` means waiting at least 30 seconds per Slack's directive.

For the Web API, when a method is rate-limited in a specific workspace:

- Pause requests to that method for the corresponding workspace.
- Do not halt all API methods for that workspace by default.
- Do not halt the same method in other workspaces by default.
- After the specified timestamp, allow workers to resume sending in a controlled manner.

This is crucial when building a distributed throttler. If `conversations.info` is rate-limited in workspace A, you should not block `chat.postMessage` in workspace B just because both requests pass through the same worker pool.

For message posting, a separate per-channel throttler is still required because posting limits have specific rules at both channel and workspace levels.

### 3.1. Do Not Retry Immediately on 429

Wrong:

~~~java
while (true) {
    try {
        sendToSlack();
        break;
    } catch (RateLimitedException ex) {
        // Retry immediately
    }
}
~~~

The loop above keeps firing requests while Slack is asking the client to wait. It increases load and can prolong the rate-limited period.

Better:

1. Read `Retry-After`.
2. Compute the eligible retry timestamp.
3. Persist the job's `available_at`.
4. Release the current worker.
5. Process other eligible jobs.
6. Claim this job only once the allowed timestamp is reached.

Do not use `Thread.sleep()` inside each worker to wait tens of seconds. Persist the retry schedule in the database/queue so the thread is freed.

## 4. Designing Multi-Scope Throttlers

A Slack-sending system should apply multiple rate-limiter layers rather than one global counter.

### 4.1. Buckets by Workspace and API Method

A bucket key can be:

~~~text
appId : workspaceId : apiMethod
~~~

Examples:

~~~text
support-notifier:T012ABCDEF:conversations.info
support-notifier:T012ABCDEF:chat.postMessage
support-notifier:T098XYZ123:chat.postMessage
~~~

Each bucket tracks:

- Number of requests started in the time window.
- Next eligible send timestamp.
- Rate-limit expiration timestamp returned by Slack.
- Whether it is paused or operating normally.

When HTTP 429 is received for a method in a workspace, update `not_before` on that exact bucket. Other workers must also see this timestamp.

### 4.2. Per-Channel Buckets for Message Posting

For `chat.postMessage` and Incoming Webhooks, add a channel/destination limit layer:

~~~text
workspaceId : channelId
~~~

Examples:

~~~text
T012ABCDEF:C01SUPPORT
T012ABCDEF:C02PAYMENT
T098XYZ123:C01SUPPORT
~~~

Two jobs targeting the same channel must be scheduled so they do not start sending too close together. Jobs targeting different channels can run in parallel as long as they remain within the workspace's overall limit.

For Incoming Webhooks, the webhook URL is already bound to a channel when created. The application can store a `destination_key` corresponding to the channel and apply the limiter per destination.

Do not rely solely on the webhook URL to distinguish destinations. Use the workspace ID and an application-managed destination key; a webhook URL is a secret and should not become a log or metric key.

### 4.3. Combining Overall and Specific Limits

Each message-posting request must pass both checks:

1. The workspace still has message-posting quota.
2. The target channel has reached its next eligible send time.

If either condition is not met, the job must wait.

~~~text
                  Message job
                      |
                      v
            Workspace message bucket
                      |
               allowed now?
                 /       \
               no         yes
               |           |
             wait          v
                  Channel bucket
                      |
               allowed now?
                 /       \
               no         yes
               |           |
             wait          v
                    Send to Slack
~~~

Do not try to speed up sending by creating multiple `MethodsClient` instances or multiple workers. Those clients and workers still send on behalf of the same app/workspace and face the same platform limits.

## 5. Token Bucket and Leaky Bucket Rate Limiters

There are multiple throttling algorithms. Two common options are token bucket and leaky bucket.

### 5.1. Token Bucket

A token bucket holds a finite number of tokens. Each request must acquire one token before sending. Tokens are replenished at a configured rate up to a maximum capacity.

Example:

- Bucket capacity is 5 tokens.
- 1 token is replenished every second.
- One request consumes 1 token.
- When the bucket has no tokens, requests must wait.

Token buckets allow short bursts because the bucket can accumulate tokens during idle periods. This works well when the system wants to absorb bounded bursts while maintaining an average rate.

However, do not set a large burst capacity just because Slack allows brief bursts. The platform does not publish every burst threshold and can change them. Use conservative settings with headroom below published limits.

### 5.2. Leaky Bucket

A leaky bucket places requests into a queue and releases them at a steady pace.

For example, a channel may only send one message per second:

~~~text
Incoming jobs: A B C D E
       |
       v
  Channel queue
       |
       | 1 message/second
       v
    A -> B -> C -> D -> E
~~~

Leaky buckets fit Slack notifications well because they smooth out bursts, preventing a channel from receiving too many messages in a short window.

### 5.3. Choosing an Algorithm

| Requirement | Suitable approach |
|---|---|
| Allow small bursts, bound average rate | Token bucket |
| Send evenly at fixed intervals | Leaky bucket or paced queue |
| Honor `Retry-After` | Per-bucket cooldown / not-before |
| Multiple instances sharing a quota | Distributed counter or shared datastore |
| Message ordering within an incident | Sequential queue per incident/thread |

You can combine approaches: a token bucket at the workspace level, a paced queue at the channel level, and a cooldown when Slack returns 429.

## 6. Bounding Concurrency

Rate limits control how fast requests start. Concurrency limits control how many requests are awaiting responses simultaneously.

If a worker sends a request to Slack and the response takes 2 seconds, that request occupies one concurrency slot for that duration. When many slow requests happen simultaneously, thread pools and HTTP connection pools can be exhausted.

Use a semaphore or bounded thread pool to control the number of in-flight requests.

Example:

~~~java
import java.util.concurrent.Semaphore;

public class SlackConcurrencyGate {
    private final Semaphore permits;

    public SlackConcurrencyGate(int maxConcurrentCalls) {
        if (maxConcurrentCalls < 1) {
            throw new IllegalArgumentException(
                "maxConcurrentCalls must be positive"
            );
        }
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public void execute(Runnable action) throws InterruptedException {
        permits.acquire();
        try {
            action.run();
        } finally {
            permits.release();
        }
    }
}
~~~

This is an illustrative example for a single JVM. With multiple instances, a local semaphore does not bound total cluster-wide concurrency. If a cluster-wide quota is needed, use partitioned worker pools or a distributed semaphore with leases.

Do not hold a permit while a job is waiting for `Retry-After`. Hold permits only while the request is actually being executed.

### 6.1. Estimating Concurrency from Throughput and Latency

Little's Law can be used to estimate active in-flight requests:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): average throughput, in requests/second.
- \(W\): average time from start to completion, in seconds.

For example, if workers send an average of 4 requests/second and average response time is 0.5 seconds:

\[
L = 4 \times 0.5 = 2
\]

On average, about 2 requests are in flight. You can configure concurrency slightly higher to absorb latency fluctuations, but do not raise it without bound.

This is only a steady-state estimate. During bursts, timeouts, or rate limits, observe p95/p99 latency and queue age to tune further.

### 6.2. Concurrency Does Not Replace Channel Pacing

Suppose there are 10 workers and a semaphore allowing 10 concurrent requests. If all 10 requests target the same channel, the concurrency limit still does not ensure they are spaced one second apart.

You need to combine:

- An overall sender semaphore to bound active HTTP calls.
- A workspace limiter to honor overall quotas.
- A channel limiter to space out messages to the same destination.
- A keyed queue when ordering must be preserved.

## 7. Using `AsyncMethodsClient` from the Java Slack SDK

The Java Slack SDK provides two main clients for the Web API:

| Client | Behavior | Rate limit support |
|---|---|---|
| `MethodsClient` | Synchronous calls; requests are sent immediately | Does not proactively queue for rate limits |
| `AsyncMethodsClient` | Asynchronous calls; returns `CompletableFuture` | Has internal queue and rate-limit support |

`AsyncMethodsClient` can delay requests to reduce the chance of exceeding limits based on metrics recorded by the SDK. It is a useful choice for applications making many API calls.

The SDK's internal queue is an in-process Web API request coordinator. Do not treat it as the application's outbox or durable broker: business jobs still need to be persisted in a database/queue before sending, and `current_queue_size` must be monitored to avoid pushing too much work into the client.

Example:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

public class SlackAsyncSender {
    private final AsyncMethodsClient methods;

    public SlackAsyncSender(Slack slack, String botToken) {
        this.methods = slack.methodsAsync(botToken);
    }

    public CompletableFuture<ChatPostMessageResponse> send(
            String channelId,
            String text
    ) {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
~~~

`CompletableFuture` completes once the SDK receives a response or error. Do not call `join()` immediately inside a worker if the goal is asynchronous processing; attach callbacks or integrate with your existing processing pipeline.

### 7.1. SDK Auto-Retry on HTTP 429

Under default configuration, requests through `AsyncMethodsClient` are queued and automatically retried when HTTP 429 is received. The SDK reads `Retry-After` to wait before retrying.

If using this mechanism, do not add a second 429 retry loop at the service layer without accounting for total attempts. Letting both the SDK and the worker retry can cause a job to wait twice or create nested retries.

### 7.2. Self-Handling HTTP 429

If you want workers to decide retries themselves, configure:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
~~~

When `rejectRateLimitedCalls` is enabled, HTTP 429 causes the future to complete exceptionally. The SDK still retains queueing and proactive rate limiting of `AsyncMethodsClient`; this option changes how 429 responses are handled, without disabling queueing altogether.

You can extract the `Retry-After` header from the exception:

~~~java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;

import java.util.concurrent.CompletionException;

future.whenComplete((response, failure) -> {
    if (failure == null) {
        if (response.isOk()) {
            markSent(response.getTs());
        } else {
            handleSlackApiError(response.getError());
        }
        return;
    }

    Throwable cause = failure instanceof CompletionException
        ? failure.getCause()
        : failure;

    if (cause instanceof MethodsCompletionException completionFailure) {
        SlackApiException apiException =
            completionFailure.getSlackApiException();

        if (apiException != null
                && apiException.getResponse().code() == 429) {
            String retryAfter =
                apiException.getResponse().header("Retry-After");

            scheduleRetry(retryAfter);
            return;
        }
    }

    handleTransportFailure(cause);
});
~~~

`markSent`, `handleSlackApiError`, `scheduleRetry`, and `handleTransportFailure` are application-defined logic. You must also handle HTTP success responses whose JSON has `ok: false`; those are API business errors, not HTTP 429s.

Choose one place responsible for retries so two layers do not both retry. If the SDK retries automatically, the worker layer must know the future may complete only after the wait duration. If the application retries itself, persist `available_at` and free the worker during the wait.

## 8. `MetricsDatastore` and Limits in Multi-Instance Environments

`AsyncMethodsClient` uses metrics to track traffic. The Java Slack SDK provides `MetricsDatastore`; the default is an in-JVM-memory implementation.

Tracked metrics can include:

| Metric | Meaning |
|---|---|
| `all_completed_calls` | Total completed requests per method |
| `successful_calls` | Number of responses with `ok: true` |
| `unsuccessful_calls` | Number of responses with `ok: false` |
| `failed_calls` | Number of requests failed due to exceptions or I/O |
| `current_queue_size` | Number of requests currently in queue per method/channel |
| `last_minute_requests` | Number of requests in the last 60 seconds |
| `rateLimitedMethods` | Rate-limited methods/channels and suggested timestamp from `Retry-After` |

Use metrics to see whether queues are growing, which methods frequently hit rate limits, and which channels have high traffic.

### 8.1. Single JVM

For a single Spring Boot instance, the in-memory metrics datastore may be sufficient to track traffic generated by the SDK from that instance.

~~~java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

### 8.2. Multiple JVMs or Multiple Pods

If the same Slack app/workspace receives calls from multiple instances, each JVM cannot see traffic from other JVMs if using only a local datastore.

There are two approaches:

- Configure the node count so the SDK calculates more conservatively when splitting quotas across instances.
- Use `RedisMetricsDatastore` or a shared datastore to unify metrics across nodes.

Example declaring node count:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();

// Example: app running on 3 nodes.
config.getMethodsConfig().setMetricsDatastore(
    new MemoryMetricsDatastore(3)
);

Slack slack = Slack.getInstance(config);
~~~

Example using Redis:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import redis.clients.jedis.JedisPool;

SlackConfig config = new SlackConfig();
JedisPool jedis = new JedisPool("redis-host");

config.getMethodsConfig().setMetricsDatastore(
    new RedisMetricsDatastore("support-notifier", jedis)
);

Slack slack = Slack.getInstance(config);
~~~

Manage the `JedisPool` lifecycle as a Spring bean and close the pool when the application shuts down. The Redis configuration must be shared across the appropriate app/workspace scope and meet the system's operational fault-tolerance standards.

Use a shared metrics datastore when multiple instances must coordinate quotas. Setting `MemoryMetricsDatastore(3)` alone does not mean three JVMs share the same memory; the node parameter lets the SDK account for node count in its internal logic, whereas Redis provides an actual shared datastore.

### 8.3. Executor Name Scope

`MethodsClient` instances sharing the same executor name can share rate-limit configurations and metrics. If a group of clients needs an independent policy, you can configure a separate executor name per the SDK version's API.

Do not create a separate executor name per request or per message. That fragments statistics and prevents the limiter from seeing the shared traffic of the same workspace.

## 9. Queue Bounds and Backpressure

Queues must not grow without bound. When producers generate jobs faster than Slack processes them, backlogs build up.

Example:

- Producers create 100 jobs/second.
- Workers can only send 20 jobs/second.
- The backlog grows by 80 jobs/second.

If this lasts 10 minutes, waiting jobs increase by roughly 48,000. If the queue lives only in the JVM heap, the system can run out of memory; if it lives in a database, wait times and storage usage climb.

**Backpressure** is the mechanism by which a system reacts when consumers cannot keep up with producers. Its goal is to control load before resources are exhausted.

Common measures:

- Use a database outbox or durable broker instead of an unbounded in-memory queue.
- Limit how many jobs a worker claims per batch.
- Bound the executor's internal queue.
- Stop accepting or defer new jobs when the backlog exceeds thresholds.
- Coalesce duplicate alerts.
- Apply TTLs or useful lifetimes to notifications.
- Prioritize queues so critical jobs are not crowded out by periodic notifications.

Do not use a huge queue capacity to hide the fact that worker throughput stays below producer rate over a long period.

## 10. Estimating Queue Size

You can start from arrival rate, processing rate, and expected burst duration.

Let:

- \(\lambda\): job arrival rate, in jobs/second.
- \(\mu\): actual processing rate, in jobs/second.
- \(T\): burst duration, in seconds.
- \(B\): backlog to buffer.

If the arrival rate during a burst exceeds the processing rate:

\[
B \approx \max(0, \lambda - \mu) \times T
\]

Example:

- Job arrival rate during burst: 12 jobs/second.
- Worker processing rate: 5 jobs/second.
- Burst lasts 60 seconds.

\[
B = (12 - 5) \times 60 = 420
\]

The queue needs capacity for at least roughly 420 jobs to absorb this burst, before counting existing backlog and safety margin.

After the burst ends, if the normal arrival rate is 2 jobs/second and workers still process 5 jobs/second, draining the 420-job backlog takes roughly:

\[
T_{drain} = \frac{420}{5 - 2} = 140 \text{ seconds}
\]

If the normal arrival rate remains equal to or greater than the processing rate, the backlog will not drain on its own. In that case, you need to increase processing capacity within Slack limits, reduce generated notifications, or apply aggregation/coalescing.

### 10.1. Estimating Memory Footprint

If the queue lives in memory, estimate the average size of a deserialized job, including object overhead, strings, payloads, and metadata.

Example:

- Average job occupies 4 KB on the heap.
- Queue capacity is 2,000 jobs.
- Estimated payload memory is around 8 MB, excluding object overhead and queue structures.

Do not use on-the-wire JSON size as the exact heap size. Java objects typically require more memory. For large queues or heavy Block Kit payloads, measure with a profiler or load test.

For a database outbox, also account for index size, transaction logs, retention of sent jobs, and cleanup costs. History can be partitioned or archived per retention policy.

### 10.2. Setting Alert Thresholds

Do not monitor job counts alone. Track:

- Counts of `PENDING` and `RETRY_WAIT` jobs.
- Age of the oldest waiting job.
- Job arrival rate and completion rate.
- Counts of `BLOCKED`, `FAILED`, and `UNKNOWN` jobs.
- Database/broker storage utilization.
- Number of executor task rejections.
- Queue wait time and Slack API latency.

A queue of 1,000 jobs might be acceptable if drained in a few seconds; a queue of 100 jobs can be an incident if critical jobs have been waiting 20 minutes. Queue age usually reflects real user impact better than queue depth alone.

## 11. Bounding Executors and Thread Pools in Spring

For self-managed workers, use a thread pool with bounded queue capacity. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.ThreadPoolExecutor;

@Configuration
public class SlackWorkerExecutorConfiguration {

    @Bean("slackWorkerExecutor")
    public ThreadPoolTaskExecutor slackWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);

        executor.initialize();
        return executor;
    }
}
~~~

The numbers `4`, `8`, and `200` are initial examples, not optimal settings for every system. Derive them from actual throughput, latency, Slack limits, JVM resources, and running instance count.

When the executor queue is full, `AbortPolicy` rejects tasks with an exception. The caller must catch the rejection and keep the job in the durable outbox/queue to retry later. Never catch the exception and drop the job.

Do not blindly use `CallerRunsPolicy` on business HTTP request threads. When the pool is full, this policy can force the calling thread to run the Slack-sending task directly, stalling business requests.

If a durable outbox already exists, the internal executor should hold only a small batch of claimed jobs. Do not claim thousands of jobs from the database and push them into an executor with only a few threads; leases may expire before the jobs are processed.

## 12. Prioritizing and Coalescing Notifications to Reduce Load

Not every event needs its own Slack message. When the system produces many similar events, they can be coalesced or updated.

For example, instead of sending 100 messages for 100 failed health checks:

~~~text
Service payment-api error
  - 10:01:02 timeout
  - 10:01:03 timeout
  - 10:01:04 timeout
  ...
  - 10:02:41 timeout
~~~

You can send a single summary notification:

~~~text
:warning: payment-api is experiencing connection errors
Failure count in 2 minutes: 100
Status: Investigating
Dashboard: https://status.example.com/payment-api
~~~

Load-reduction techniques:

- **Deduplication**: the same incident and same state create only one notification within a time window.
- **Coalescing**: combine multiple events into a single summary.
- **Debounce**: wait briefly to see if an error self-recovers before sending.
- **Throttling**: send at most one notification for the same event group within an interval.
- **Update message**: update the original message if business semantics fit and the app has `chat:write` permission.
- **Priority queue**: prioritize severe incidents over periodic reports.

Do not merge events with different business meanings. For example, "service started failing" and "service recovered" alerts should be represented clearly; improper merging can cause recipients to miss the latest state.

## 13. Separate Coordination for Incoming Webhooks and Web API

The two transports authenticate differently, yet both require pacing and backpressure.

| Criterion | Web API | Incoming Webhooks |
|---|---|---|
| Credential | Bot token | Webhook URL |
| Destination | Channel/conversation ID in request | Channel bound to the webhook |
| Rate control | Per method/workspace and per channel when posting | Per webhook destination/channel |
| HTTP 429 | Read `Retry-After` | Read `Retry-After` |
| `AsyncMethodsClient` | Yes | No; webhooks need their own HTTP client |
| Send result | JSON with `ok`, usually includes `ts` | Usually body `ok` |
| Retry | Classify response and transport errors | Classify HTTP status and body |

With the Web API, you can leverage `AsyncMethodsClient` so the SDK assists with queueing and rate limits for API methods.

With Incoming Webhooks, build a dedicated sender:

1. Fetch the webhook URL by destination key from the secret store.
2. Check the destination's limiter.
3. Send HTTP POST via a shared HTTP client.
4. Check the status code and response body.
5. If 429 is received, read `Retry-After` and reschedule.
6. If a revoked credential/webhook error is received, move the job to a state requiring configuration repair.

Do not put webhook URLs into logs or metric labels. Do not fall back to another webhook when the current URL fails unless the alternative target channel is verified.

## 14. Example Job Coordination in a Worker

A worker can check conditions before sending:

~~~java
public class SlackDeliveryCoordinator {
    private final WorkspaceRateLimiter workspaceLimiter;
    private final ChannelPacer channelPacer;
    private final Semaphore concurrency;
    private final SlackSender sender;

    public SlackDeliveryCoordinator(
            WorkspaceRateLimiter workspaceLimiter,
            ChannelPacer channelPacer,
            Semaphore concurrency,
            SlackSender sender
    ) {
        this.workspaceLimiter = workspaceLimiter;
        this.channelPacer = channelPacer;
        this.concurrency = concurrency;
        this.sender = sender;
    }

    public DeliveryDecision trySend(NotificationJob job) {
        if (!workspaceLimiter.isAllowed(
                job.workspaceId(),
                job.apiMethod()
        )) {
            return DeliveryDecision.defer(
                workspaceLimiter.nextAllowedAt(
                    job.workspaceId(),
                    job.apiMethod()
                )
            );
        }

        if (job.isMessagePosting()
                && !channelPacer.isAllowed(
                    job.workspaceId(),
                    job.destinationKey()
                )) {
            return DeliveryDecision.defer(
                channelPacer.nextAllowedAt(
                    job.workspaceId(),
                    job.destinationKey()
                )
            );
        }

        if (!concurrency.tryAcquire()) {
            return DeliveryDecision.deferShortly();
        }

        try {
            sender.send(job);
            return DeliveryDecision.sent();
        } catch (SlackRateLimitedException ex) {
            workspaceLimiter.blockUntil(
                job.workspaceId(),
                job.apiMethod(),
                ex.retryAt()
            );
            return DeliveryDecision.defer(ex.retryAt());
        } finally {
            concurrency.release();
        }
    }
}
~~~

The interfaces `WorkspaceRateLimiter`, `ChannelPacer`, `SlackSender`, `NotificationJob`, `DeliveryDecision`, and `SlackRateLimitedException` are application-defined components.

The snippet illustrates a synchronous decision flow. In an asynchronous implementation, release the semaphore only when the HTTP request finishes, not immediately after creating the `CompletableFuture`. Furthermore, checking and scheduling on limiters must be atomic if multiple workers send concurrently.

Do not claim a job too early and leave it waiting on a limiter for a long time. Either pick jobs eligible at the right time before claiming, or hold sufficiently long leases with controlled renewal.

## 15. Handling Multiple Instances Sending Together

If the application runs multiple pods and each pod has only a local limiter, total send rate can exceed quota.

For example, 4 pods each configured to send 1 message/second to a channel without shared state could send nearly 4 messages/second to that channel.

Solutions:

- Use Redis or a shared datastore for the limiter.
- Divide quotas conservatively per node based on active node count.
- Partition channels so only one worker group owns a channel at a time.
- Use broker partition keys by workspace/channel.
- Combine time-bounded leases or distributed locks to prevent two pods from posting to the same channel simultaneously.

Never use distributed locks without timeouts. If a worker dies while holding the lock, other workers could be blocked forever. Leases need an expiry, an ownership token, and renewal mechanisms when required.

With the Java Slack SDK, `RedisMetricsDatastore` can share metrics across nodes. However, business queues and delivery state still need separate durable management; the metrics datastore does not replace an outbox or broker.

## 16. Load Testing and Tuning Parameters

Do not choose concurrency and queue capacity based solely on worker count. Test with workloads close to production reality.

A load-testing procedure:

1. Create a test channel and dedicated bot/webhook.
2. Generate steady workload, then short bursts.
3. Send simultaneously to one channel and multiple channels to observe the difference.
4. Measure job arrival rate, successful send rate, and p50/p95/p99 latency.
5. Track HTTP 429 counts and `Retry-After`.
6. Track queue depth, queue age, and rejected task counts.
7. Increase concurrency incrementally while keeping the rate limiter enabled.
8. Stop the load test and measure how long it takes the backlog to drain.
9. Verify no jobs are lost during worker restarts.
10. Check for duplicate notifications during timeouts or redeliveries.

Suggested monitoring table:

| Metric | What to watch |
|---|---|
| `slack_jobs_pending` | Is the backlog growing continuously? |
| `slack_jobs_oldest_age_seconds` | Is the oldest waiting job exceeding the SLA? |
| `slack_sender_in_flight` | Number of active HTTP requests |
| `slack_sender_rejected_total` | Number of jobs rejected by the executor |
| `slack_api_429_total` | Rate-limiting frequency |
| `slack_retry_after_seconds` | Wait duration requested by Slack |
| `slack_delivery_latency_seconds` | Send duration |
| `slack_delivery_success_total` | Number of jobs sent successfully |
| `slack_delivery_unknown_total` | Number of jobs with uncertain outcomes |

Do not add workers just because queue depth is high. If the queue is growing due to rate limits, adding workers can cause more 429s. First identify whether the bottleneck is Slack quota, network latency, overly low concurrency, slow database claims, or heavy payload processing.

## 17. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Limiting only thread pools | Many requests can still start too fast | Add rate limiters by workspace/method/channel |
| Limiting rate without limiting concurrency | Many slow requests pile up in flight | Add a semaphore or bounded executor |
| Using unbounded queues | Backlog exhausts memory or storage | Bounded queue capacity and backpressure |
| Using local limiters across multiple pods | Combined rate exceeds quota | Shared datastore or per-node quota split |
| Retrying immediately after 429 | Continues violating limits | Honor `Retry-After` |
| Using one bucket for the entire workspace | Other methods get blocked unnecessarily | Bucket by app/workspace/method |
| Using only method buckets for messages | A single channel can receive large bursts | Add per-channel buckets |
| Adding workers when queues grow | Generates more requests and more 429s | Analyze throughput and quotas first |
| Claiming too many jobs before getting permits | Leases expire while jobs wait | Claim in small batches and renew leases |
| Dropping jobs when executor rejects | Lost notifications | Keep jobs in durable outbox/queue |
| Retrying all errors identically | Infinite loops on permission or payload errors | Classify transient vs. intervention-needed errors |

## 18. Pre-Deployment Checklist

- [ ] Identified API methods and tiers for every method called.
- [ ] Applied limiters per app/workspace/method.
- [ ] Applied per-channel pacing for message posting.
- [ ] Applied per-destination limiters for Incoming Webhooks.
- [ ] Read and honored `Retry-After` when Slack returns HTTP 429.
- [ ] Clearly chose whether SDK auto-retries or the application manages retries.
- [ ] Bounded the number of concurrent in-flight HTTP requests.
- [ ] Set finite queue capacity.
- [ ] Implemented backpressure when queues fill up.
- [ ] Monitored queue depth and oldest job age.
- [ ] Used an appropriate metrics datastore when running multiple instances.
- [ ] Avoided holding semaphores or threads during retry wait times.
- [ ] Avoided claiming more jobs than can be processed within the lease duration.
- [ ] Added deduplication or aggregation for repeated events.
- [ ] Tested bursts, 429s, timeouts, restarts, and redeliveries.
- [ ] Kept bot tokens and Incoming Webhook URLs out of logs.

## 19. Implementation Principles

Separate rate limit, concurrency, and queue capacity into three distinct mechanisms. For the Web API, enforce limits per app/workspace/method and add per-channel pacing for message posting. For Incoming Webhooks, enforce per-destination limits and always read `Retry-After` if HTTP 429 is returned.

In the Java Slack SDK, `AsyncMethodsClient` provides an internal queue, metrics, and rate-limit handling support for the Web API. You can use the in-memory `MetricsDatastore` for a single JVM or a shared datastore like Redis when multi-instance coordination is needed. If managing retries yourself, configure HTTP 429 behavior explicitly and avoid nested retries with the SDK.

Keep queues bounded, measure backlog and queue age, and tune workers based on actual throughput. When Slack cannot process faster, defer, coalesce, or prioritize notifications by business value. Do not raise concurrency to bypass quotas, and do not drop jobs when queues are full.

## 20. Official References

- [Slack API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [chat.postMessage rate limits and arguments](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Java Slack SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Java Slack SDK API client installation](https://docs.slack.dev/tools/java-slack-sdk/guides/api-client-setup/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Spring Boot task execution and scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)

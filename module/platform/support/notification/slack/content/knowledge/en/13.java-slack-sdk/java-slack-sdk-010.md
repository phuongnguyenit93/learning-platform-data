# SDK Queuing, Rate Limits, and `MetricsDatastore`

## 1. Why Does the SDK Need a Queue and Rate-Limit Data?

A Java/Spring application can generate many notifications at the same time: multiple workers finish tasks, multiple services detect errors, or a single business event is sent to multiple channels. If every Slack request is dispatched immediately, traffic can exceed Slack's limits, increasing `429 Too Many Requests` errors and delaying critical alerts.

The Slack Java SDK provides two ways to invoke the Web API with different behaviors. `MethodsClient` sends requests synchronously and does not queue traffic to throttle throughput. `AsyncMethodsClient` has an internal queue, tracks sent request counts, and can delay requests when necessary. Both clients record data into `MetricsDatastore`, allowing the SDK to estimate traffic by API method and workspace.

In the `SUPPORT_NOTIFICATION_SLACK` module, this mechanism supports sending operational alerts, job results, and business updates via the Slack Web API/Slack SDK. Queuing helps smooth sending cadence; Slack's rate limits determine when requests are accepted; and `MetricsDatastore` supplies data so both the SDK and operations teams understand traffic conditions.

## 2. At What Scope Does Slack Enforce Rate Limits?

Slack Web API rate limits are primarily evaluated per **app, workspace, and API method**. Each method belongs to a specific tier; limits can vary over time and across method types. Never assume every API allows the same number of requests per minute or hard-code a single global number for all of Slack.

In addition to per-method limits, certain operations have dedicated rules. For example, `chat.postMessage` is generally recommended at roughly one message per second per channel; Slack allows short bursts but may throttle if an application sustains high volume. Therefore, a system posting many messages to a single channel must throttle per channel, even if total requests to other channels remain low.

When limits are exceeded, Slack returns HTTP `429 Too Many Requests` with a `Retry-After` header indicating how many seconds to wait before retrying. This response must be respected. Continuing to send requests during a rate-limit window only increases errors and can flag the application as noisy.

| Scope | Design Implication |
| --- | --- |
| App + workspace + API method | Traffic for a method is counted within the workspace the app is calling. |
| Channel for message posting | A single channel can have its own posting limit; multiple workers targeting one channel must coordinate. |
| Different workspaces | Limits on one workspace do not mean all other workspaces using the same app are halted. |
| Different API methods | Being rate-limited on one method does not necessarily block other methods. |

Consult Slack's rate limits documentation and the specific page for each method in use to verify current tiers and rules. Do not build algorithms around unpublished burst maximums.

## 3. Distinguishing `MethodsClient` and `AsyncMethodsClient`

The Slack SDK creates two Web API client types from the `Slack` object:

| Client | Invocation | Rate-Limit Behavior |
| --- | --- | --- |
| `MethodsClient` | `slack.methods(token)` | Sends requests synchronously upon invocation; has no proactive throttling queue. |
| `AsyncMethodsClient` | `slack.methodsAsync(token)` | Returns `CompletableFuture`, has an internal queue, and uses metrics to delay requests when necessary. |

Initialization example:

```java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

MethodsClient syncMethods = slack.methods(botToken);
AsyncMethodsClient asyncMethods = slack.methodsAsync(botToken);
```

Both clients can share configuration and metrics data. If an application uses `MethodsClient` on a send path, the SDK does not automatically queue that path to prevent bursts. Synchronous calls can still receive HTTP 429, and the application must handle the error per its own policy.

`AsyncMethodsClient` fits when the application can handle results asynchronously and wants the SDK to throttle Web API requests. However, calling asynchronously does not mean requests are always dispatched immediately: the SDK may hold requests in its queue prior to execution.

## 4. Internal Queue of `AsyncMethodsClient`

When calling a method through `AsyncMethodsClient`, the SDK creates an asynchronous task and manages dispatch based on rate-limit data. If traffic approaches the threshold estimated by the SDK, requests can be held back until an appropriate time. This prevents bunching many requests together and reduces the chance of hitting 429s.

Example:

```java
CompletableFuture<ChatPostMessageResponse> future =
    slack.methodsAsync(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text("Report export job completed."));
```

The `future` variable represents the eventual outcome of the call. If the request is queued, the future does not complete until the SDK sends the request and receives a response or error. Thus, total completion time can exceed the method invocation time in Java code.

The SDK maintains queues structured appropriately by method and workspace; statistics may show keys like `chat.postMessage_C01ABC123` to track per-channel traffic. Use SDK metrics to observe queue depth and add upstream admission limits if job creation can outpace Slack's acceptance rate.

### The SDK Queue Is Not a Durable Business Queue

The SDK's internal queue throttles requests inside the application process. It does not replace a durable queuing system or a Transactional Outbox. If the application must guarantee notifications survive process termination, persist outgoing events to a database or dedicated queue before handing them to workers calling Slack.

A sound pattern is:

1. Business service writes the notification event to the Outbox in the same transaction as the data change.
2. Worker reads the event and builds the Slack request.
3. Worker invokes `AsyncMethodsClient`; the SDK throttles requests according to metrics.
4. Worker updates delivery status when the future completes.
5. If the application stops, unfinished events remain in the Outbox for workers to resume after startup.

This way, the business queue handles durability and work distribution; the SDK's internal queue handles pacing requests to Slack.

## 5. How the SDK Uses `MetricsDatastore`

`MetricsDatastore` stores traffic data generated by Web API clients in the SDK. `AsyncMethodsClient` uses this information to estimate recent request volume and decide whether to delay the next request. `MethodsClient` also updates metrics, so synchronous sends are accounted for in the traffic observed by the async client.

By default, `SlackConfig` enables an in-JVM memory datastore. Default configuration can be initialized as follows:

```java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);
```

Generally, share a single metrics configuration across Web API clients belonging to the same Slack app so traffic data is not unnecessarily fragmented across clients. Metrics support multiple workspaces; data is segmented by executor name and workspace ID (`team_id`). If one process operates multiple independent Slack apps, separate `MethodsConfig` instances can be organized per app to avoid mixing traffic.

## 6. Metrics Available in `MethodsStats`

The SDK records several metric groups useful for throttling and diagnostics:

| Field | Meaning |
| --- | --- |
| `all_completed_calls` | Total completed requests per API method. |
| `successful_calls` | Number of responses with `ok: true`. |
| `unsuccessful_calls` | Number of responses with `ok: false`, even if the HTTP response succeeded. |
| `failed_calls` | Number of requests failed due to exceptions such as `SlackApiException` or `IOException`. |
| `current_queue_size` | Number of requests currently waiting in the queue per method or queue key. |
| `last_minute_requests` | Number of requests in the last 60 seconds. |
| `rateLimitedMethods` | Rate-limited methods and the epoch millisecond timestamp suggested by Slack for retrying per `Retry-After`. |

Metrics are grouped by executor name, then by workspace ID. Abbreviated example:

```json
{
  "DEFAULT_SINGLETON_EXECUTOR": {
    "T012ABCDEF": {
      "all_completed_calls": {
        "chat.postMessage": 120,
        "users.info": 2
      },
      "successful_calls": {
        "chat.postMessage": 110
      },
      "unsuccessful_calls": {
        "chat.postMessage": 7
      },
      "failed_calls": {
        "chat.postMessage": 3
      },
      "current_queue_size": {
        "chat.postMessage_C012ABCDEF": 5
      },
      "last_minute_requests": {
        "chat.postMessage_C012ABCDEF": 100
      },
      "rateLimitedMethods": {
        "chat.postMessage_C012ABCDEF": 1780000000000
      }
    }
  }
}
```

The numbers above illustrate the structure. `unsuccessful_calls` and `failed_calls` represent two distinct situations: one request may receive an `ok: false` response, while another may fail to complete due to an HTTP or connection error. When monitoring integration quality, do not merge these two groups into a single pass/fail metric.

## 7. Configuring `MemoryMetricsDatastore` for Multiple Nodes

By default, the datastore uses JVM memory. If the same application is deployed across multiple nodes, the SDK lets you declare the node count via `MemoryMetricsDatastore`. Example for a three-node application:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.MemoryMetricsDatastore;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(
    new MemoryMetricsDatastore(3)
);

Slack slack = Slack.getInstance(config);
```

The parameter `3` declares the number of nodes running the same application; the default is `1`. This helps the SDK factor deployment scale into throttling. However, an in-memory datastore does not automatically become a shared store across JVMs. Each node still has an independent memory lifecycle; if a single aggregated store across nodes is needed, consider the Redis datastore.

When node counts change due to autoscaling, update configuration to match deployment topology. If an inaccurate node count is configured, the SDK's traffic estimation may not reflect actual scale.

## 8. Using `RedisMetricsDatastore` to Share Metrics Across Nodes

When a unified datastore is needed to collect metrics across multiple nodes, the Java Slack SDK documentation recommends using a Redis cluster. The SDK provides `RedisMetricsDatastore` and examples integrating with Jedis.

Example:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.metrics.RedisMetricsDatastore;
import redis.clients.jedis.JedisPool;

JedisPool jedisPool = new JedisPool("redis-host", 6379);

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setMetricsDatastore(
    new RedisMetricsDatastore("support-notification-slack", jedisPool)
);

Slack slack = Slack.getInstance(config);
```

The string `support-notification-slack` is an example namespace to isolate the application's data. In real environments, configure Redis endpoints, authentication, TLS, connection pooling, and ACLs per infrastructure policy. Never commit Redis passwords or Slack tokens to source code.

The Redis datastore allows nodes to share metrics so traffic estimation is not limited to a single JVM. It stores metrics for the SDK; it does not store notification contents, replace an Outbox, or guarantee exactly-once delivery.

## 9. Sharing Scope by Executor and Workspace

Metrics are recorded by Web API client executor name and workspace ID. The default executor is `DEFAULT_SINGLETON_EXECUTOR`. Clients sharing an executor name share the corresponding rate-limit configuration. If client groups need independent configuration, assign separate executor names using the configuration mechanism of your SDK version.

Conceptual design separation example:

| Client Group | Workspace | Executor Context | Purpose |
| --- | --- | --- | --- |
| Operational Slack app | Production workspace | `support-ops` | Production alerts and operational tasks. |
| Reporting Slack app | Reporting workspace | `reporting` | Export results and report synchronization. |
| Staging Slack app | Test workspace | `support-staging` | Integration testing and staging notifications. |

These are illustrative names for partitioning. Never create a separate executor per message or per request, as doing so fragments metrics and prevents the SDK from seeing overall traffic. Partition only when genuinely independent apps or rate-limit contexts exist.

## 10. Default HTTP 429 Retry in `AsyncMethodsClient`

By default, queued asynchronous Web API requests automatically retry when Slack returns HTTP 429. The SDK reads the `Retry-After` header, waits for the duration requested by Slack, and resumes processing. The future typically completes only once an actual response arrives after retrying or another error occurs.

This default behavior is convenient when the application tolerates slightly delayed notifications. However, monitor queue size and future latency; if incoming traffic continuously exceeds processing capacity, the queue can grow and notifications will arrive late.

Automatic HTTP 429 retry does not mean the SDK automatically retries every error. Configuration errors like `invalid_auth`, `missing_scope`, `channel_not_found`, or HTTP 200 responses with `ok: false` must be handled according to the error content. Connection errors, timeouts, and other HTTP errors also require application-level policies.

## 11. Handling HTTP 429 Yourself with `rejectRateLimitedCalls`

If the application needs to decide how to handle 429s itself, enable `rejectRateLimitedCalls` before creating the Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
```

When this option is enabled, HTTP 429 causes the future to complete exceptionally rather than waiting and retrying automatically. The outer exception may be `CompletionException`, wrapping `MethodsCompletionException`, which contains the underlying `SlackApiException` along with the HTTP status and `Retry-After` header.

Example reading 429 details:

```java
import com.slack.api.methods.MethodsCompletionException;
import com.slack.api.methods.SlackApiException;

import java.util.concurrent.CompletionException;

future.whenComplete((response, failure) -> {
    if (failure == null) {
        if (response.isOk()) {
            markDelivered();
        } else {
            recordSlackError(response.getError());
        }
        return;
    }

    Throwable cause = failure instanceof CompletionException
        ? failure.getCause()
        : failure;

    if (cause instanceof MethodsCompletionException completionFailure) {
        SlackApiException apiFailure = completionFailure.getSlackApiException();
        if (apiFailure != null && apiFailure.getResponse().code() == 429) {
            String retryAfter = apiFailure.getResponse().header("Retry-After");
            scheduleRetry(retryAfter);
            return;
        }
    }

    recordDeliveryFailure(cause);
});
```

`markDelivered`, `recordSlackError`, `scheduleRetry`, and `recordDeliveryFailure` are application logic. In production, verify `retryAfter` exists and parses cleanly, enforce a maximum retry count, apply suitable backoff, and persist state before rescheduling.

`rejectRateLimitedCalls=true` only alters how `methodsAsync` handles HTTP 429. Queuing and proactive throttling continue to run. It does not change synchronous `MethodsClient` behavior, handle other HTTP errors automatically, or turn `ok: false` responses into 429 errors. Nor does this option configure the SCIM client or Audit Logs client.

## 12. Handling `CompletableFuture` in Spring Applications

Do not call `get()` or `join()` immediately after each request if the goal is asynchronous processing, as doing so blocks the current thread waiting for the result and negates the async client's benefits. Instead, attach callbacks or route outcomes to a delivery management component.

Service example:

```java
@Service
public class SlackNotificationService {
    private final AsyncMethodsClient methods;
    private final DeliveryRepository deliveries;

    public SlackNotificationService(
            AsyncMethodsClient methods,
            DeliveryRepository deliveries) {
        this.methods = methods;
        this.deliveries = deliveries;
    }

    public void send(String eventId, String channelId, String text) {
        deliveries.markQueued(eventId);

        methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text))
            .whenComplete((response, failure) -> {
                if (failure != null) {
                    deliveries.markFailedOrRetryable(eventId, failure);
                } else if (response.isOk()) {
                    deliveries.markSent(eventId, response.getChannel(), response.getTs());
                } else {
                    deliveries.markRejected(eventId, response.getError());
                }
            });
    }
}
```

This outlines how to wire futures to delivery status. Database operations inside callbacks must execute within appropriate transactions and must never write tokens or sensitive content to logs. If callbacks run on SDK-managed threads, avoid running blocking or heavy work directly on those threads; offload to an application executor instead.

If the application sets `rejectRateLimitedCalls=true`, the `failure` branch needs to inspect `MethodsCompletionException` to read `Retry-After`. With the default behavior, 429s are retried automatically by the SDK; the callback may only receive the outcome once retries finish.

## 13. Distinguishing Three Outcome Types When Calling the API

Do not lump every unsuccessful attempt under "rate limit." There are at least three groups:

| Group | Examples | Handling |
| --- | --- | --- |
| Valid API response with `ok: false` | `channel_not_found`, `missing_scope`, `invalid_auth` | Fix configuration, permissions, or request data; do not retry infinitely. |
| HTTP 429 | Slack returns `Too Many Requests` and `Retry-After` | Let SDK auto-retry by default or enable rejection for app-managed scheduling. |
| Other transport/HTTP errors | Timeout, `IOException`, HTTP 5xx | Classify transient failures, retry within bounds, and watch for unknown outcomes. |

`AsyncMethodsClient` automatically retries HTTP 429 by default; that does not mean it automatically fixes `ok: false` responses. For example, a missing scope will not be resolved by waiting a few seconds. Likewise, a timeout after sending `chat.postMessage` can occur even though Slack received the message; uncontrolled retries can create duplicates.

## 14. Observing Queues and Rate Limits with Metrics

SDK metrics can be used to build dashboards and operational alerts. Key signals to monitor include:

- `current_queue_size`: Which method or channel is accumulating queued work.
- `last_minute_requests`: Traffic volume over the last 60 seconds.
- `rateLimitedMethods`: Which methods Slack has asked to wait and when they may retry.
- `successful_calls` and `unsuccessful_calls`: Distinguish business-level response success from failure.
- `failed_calls`: Number of transport errors or HTTP exceptions.
- Latency from event creation to future completion: Indicates how long notifications sit in the queue.

Signals worth investigating:

| Signal | Likelihood | Action |
| --- | --- | --- |
| Queue size steadily rising | Event generation rate exceeds Slack's accepted send rate. | Throttle ingestion, deduplicate/coalesce alerts, scale workers carefully, or adjust schedules. |
| `rateLimitedMethods` appears frequently | Application repeatedly hits thresholds. | Inspect high-traffic methods/channels and reduce bursts. |
| `unsuccessful_calls` rising | Slack returns `ok: false` for requests. | Analyze error codes such as missing scopes or wrong channels. |
| `failed_calls` rising | Connection failures, timeouts, or unsuccessful HTTP responses. | Check network, timeouts, Slack API health, and retry policy. |
| Futures complete slowly despite few 429s | Queue depth or network latency may be growing. | Cross-check queue size, processing time, and transport latency. |

Do not put tokens, webhook URLs, or full sensitive payloads into metric labels. You can use `eventType`, permitted workspace IDs, method names, and controlled channel IDs to analyze traffic.

## 15. Enabling or Disabling Statistics

The SDK enables statistics by default. If the application does not need traffic metrics data, it can be disabled at the `SlackConfig` level:

```java
SlackConfig config = new SlackConfig();
config.setStatsEnabled(false);
```

Or disabled solely for Web API methods:

```java
SlackConfig config = new SlackConfig();
config.getMethodsConfig().setStatsEnabled(false);
```

When disabled, the application loses the corresponding statistics for observability and `AsyncMethodsClient` loses the traffic data it relies on to estimate current load. Therefore, disable it only after assessing the impact on throttling and ensuring another observability system meets requirements. For production notification systems, metrics are usually worth the small overhead of maintaining statistics.

## 16. Designing Business Queues to Avoid Noise

The SDK helps throttle requests, but it does not decide which notifications are worth sending. The application still needs business-layer policies:

- Coalesce repeated alerts by `eventKey` or incident.
- Limit messages per channel within a time window.
- Send progress updates only at meaningful milestones.
- Prioritize severe alerts and actionable notifications.
- Route low-urgency notifications to a separate queue or summarize them in digests.
- Preserve ordering of related events when required, such as ensuring `STARTED` appears before `COMPLETED`.
- Persist delivery state to avoid retries creating duplicates after timeouts.

Work can be categorized by priority, provided the queue does not starve normal notifications. For `chat.postMessage`, per-channel throttling is necessary because one channel can hit its limit while other channels still have headroom.

## 17. Configuration Example for Multi-Node Applications

The following example creates a `Slack` instance using a Redis metrics datastore and provides an async client to Spring services:

```java
@Configuration
public class SlackSdkConfiguration {

    @Bean
    Slack slack(JedisPool jedisPool) {
        SlackConfig config = new SlackConfig();
        config.getMethodsConfig().setMetricsDatastore(
            new RedisMetricsDatastore("support-notification-slack", jedisPool)
        );
        return Slack.getInstance(config);
    }

    @Bean
    AsyncMethodsClient slackMethods(Slack slack, SlackProperties properties) {
        return slack.methodsAsync(properties.botToken());
    }
}
```

`JedisPool` must be configured and lifecycle-managed as an infrastructure bean. `SlackProperties` should load the bot token from a secret manager or environment variables; never hard-code tokens. If running on a single node without needing shared metrics, the default in-memory datastore or `MemoryMetricsDatastore` can be used.

An `AsyncMethodsClient` can be injected into notification services. If the system serves multiple Slack installations, select the right token and workspace per tenant; never use one default token for all tenants. Executor/metrics configuration must reflect the app and workspace boundaries managed by the application.

## 18. Testing Queuing, Rate Limits, and Metrics

Testing should not rely on intentionally spamming a production workspace. Use mocks, HTTP stubs, or a test workspace to simulate behavior:

- **Queueing:** Submit multiple asynchronous requests and verify the service processes futures as they complete.
- **Default 429:** Simulate HTTP 429 with `Retry-After` and verify the async client waits and retries under default settings.
- **Reject rate limited:** Enable `rejectRateLimitedCalls`, verify the future completes exceptionally, and check that the app reads status 429 and `Retry-After`.
- **API `ok: false`:** Simulate `missing_scope` or `channel_not_found`, and verify the app classifies it as a business/config error rather than a rate limit.
- **Transport failure:** Simulate timeouts or IOExceptions, and verify bounded retries without policy-violating duplicates.
- **Metrics:** Verify success, unsuccessful, failed, queue size, and workspace context are recorded as configured.
- **Multi-node:** Test node-count settings or shared Redis datastore in staging environments.
- **Backpressure:** Generate load exceeding send speed and verify business queues remain bounded, queue-growth alerts trigger, and priority policies hold.

Integration tests should send only small volumes of messages to a test channel. Never test rate limits by intentionally exceeding limits in a production channel.

## 19. Implementation Checklist

- [ ] Selected `MethodsClient` or `AsyncMethodsClient` based on synchronous and throttling needs.
- [ ] Understood `MethodsClient` has no proactive queue; do not assume it avoids 429s automatically.
- [ ] Used `AsyncMethodsClient` when internal queuing and `CompletableFuture` handling are needed.
- [ ] Selected 429 policy: default SDK auto-retry or `rejectRateLimitedCalls` enabled for app-level handling.
- [ ] Application distinguishes HTTP 429 from HTTP 200 `ok: false` responses and transport errors.
- [ ] `MetricsDatastore` is shared appropriately per executor and workspace.
- [ ] Node count or Redis configuration matches multi-node deployment topology.
- [ ] Queue metrics, 60-second requests, success, unsuccessful, failed, and rate-limited metrics are monitored.
- [ ] Business queue/Outbox has its own durability and backpressure; never rely on the SDK's internal queue for job persistence.
- [ ] Policies exist for coalescing, prioritization, and rate-limiting to avoid channel spam.
- [ ] Retries are bounded, honor `Retry-After`, and address duplicate risk after timeouts.
- [ ] Tokens and Redis credentials are managed by a secret manager and never appear in logs.

## 20. Key Principles to Remember

`AsyncMethodsClient` includes an internal queue and uses `MetricsDatastore` to estimate Web API traffic; synchronous `MethodsClient` sends requests directly. Both update metrics, but only the async client provides queuing and proactive throttling. By default, the async client automatically retries HTTP 429; enable `rejectRateLimitedCalls` if the application wants to receive 429 failures and schedule retries itself.

`MetricsDatastore` tracks requests by executor and workspace, including successes, `ok: false` responses, failures, queue size, 60-second request counts, and rate-limit timestamps. JVM memory fits simple setups; `MemoryMetricsDatastore(nodes)` declares node count; `RedisMetricsDatastore` fits when unified metrics across multiple nodes are needed. Redis metrics are not a durable message queue. Combine the SDK with an Outbox/business queue, backpressure, alert coalescing, and delivery observability so notifications reach Slack at the right pace without creating noise.

## References

- [Slack Java SDK — Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack API — Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)

# Limits by Method, App, Workspace, and Channel

## 1. Why Must You Understand the Exact Scope of Rate Limits?

A Java/Spring application can send notifications from multiple services, workers, and instances at the same time. One worker sends error alerts, another reports job completions, while a scheduler sends periodic summaries. If each component counts requests on its own without sharing state, the actual combined traffic can exceed Slack's limits even though each component thinks it is sending very little.

Slack enforces rate limits across multiple scopes. For the Web API, base limits are calculated per **API method, app, and workspace**. Message posting also has throttling rules per **channel**. Therefore, limiting only the total number of requests for the entire application is not enough; nor can each bot token be treated as an independent quota.

In the `SUPPORT_NOTIFICATION_SLACK` module, the application sends operational alerts, job results, and business updates via Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit. Understanding the exact scopes helps you design a shared throttler, coordinate work across multiple workers, honor `Retry-After`, and keep channels from being flooded with notifications.

## 2. Rate Limits by API Method

Each Web API method has its own tier or limit rule. For example, `chat.postMessage`, `users.info`, and `conversations.history` are different methods and do not share a single simple limit figure.

Slack describes Web API tiers by the minimum baseline throughput typically allowed, such as Tier 1, Tier 2, Tier 3, Tier 4, and Special. The numbers in tier descriptions represent minimum requests per minute (`1+`, `20+`, `50+`, `100+`); the `+` sign has an important meaning. You should not interpret these levels as a hard quota guaranteed in every situation, nor should you assign a method to a tier based solely on its name or popularity.

When designing, look up the tier and rate limit notes directly on the documentation page of the method being called. Some methods have special rules or vary by app type, app distribution model, and current Slack policies. If an application calls multiple methods, each method needs to be tracked separately.

For example, `chat.postMessage` being rate-limited does not necessarily mean `users.info` has also hit its limit. However, if the application uses a single shared queue without classifying by method, unrelated requests may be blocked behind the same queue and experience unnecessary delays.

## 3. App and Workspace Scope

For the Web API, Slack evaluates limits by the combination of app, workspace, and method. You can think of the key for a basic bucket as follows:

```text
appId + teamId + apiMethod
```

Where:

- `appId` identifies the Slack app calling the API.
- `teamId` identifies the workspace targeted by the request.
- `apiMethod` is the specific method, for example `chat.postMessage`.

Important implications:

- Two bot tokens belonging to the same Slack app and the same workspace do not automatically have two independent quotas for the same method.
- Multiple instances of the same application sharing one app installation must coordinate their traffic.
- The same app installed in two workspaces has separate workspace scopes; do not sum all requests across all workspaces into a single bucket and treat that as Slack's limit.
- Two different Slack apps should not be treated as the same app bucket just because they post to the same workspace.

With Slack Enterprise Grid, do not assume a single workspace limit is a shared limit for the entire organization. Use the exact workspace context targeted by the API request and check the documentation for the corresponding method and app installation.

A token is an authentication credential, not the identifier of a rate limit bucket. Rotating or swapping tokens while still using the same app and workspace does not give the application a new quota. That is why the throttler must key by app/workspace/method rather than solely by the token string.

## 4. Specific Rules When Posting Messages to a Channel

`chat.postMessage` has its own message-posting rules in addition to the Web API tier. Slack recommends roughly **one message per second per channel**. Slack may allow short bursts, but bursts are not a stable limit for the application to rely on. Beyond the per-channel limit, the application must also respect the overall workspace-wide limit applied to message posting.

Therefore, a system can run into two situations:

1. One channel receives too many messages in a short period even while total workspace traffic is still low.
2. Many channels receive messages at a high frequency simultaneously, causing the workspace's total message-posting volume to hit its limit.

A channel bucket can be represented by:

```text
appId + teamId + channelId + messageMethod
```

This is an application-layer throttling key. It complements the method/app/workspace bucket; it does not replace that bucket. A message-posting request must pass both conditions: the method/workspace quota and the target channel's pacing.

Incoming Webhooks are also subject to similar per-channel message-posting limits. Because a webhook URL is bound to a chosen channel, multiple workers or multiple webhooks posting to the same channel still need to coordinate to avoid exceeding the pace. Do not assume that each webhook URL has an independent quota sufficient to post faster to the same channel.

## 5. Multi-Bucket Model for a Single Request

A `chat.postMessage` request needs to be checked through at least two throttling layers:

| Bucket | Reference key | Purpose |
| --- | --- | --- |
| Method/workspace | `appId + teamId + chat.postMessage` | Limits total calls to the method within the workspace. |
| Channel posting | `appId + teamId + channelId` | Maintains message pacing for a single channel. |

If the application calls another method such as `conversations.history`, that request uses the corresponding method/workspace bucket. Do not apply `chat.postMessage`'s one-message-per-second limit to all Slack methods.

```mermaid
flowchart TD
    A[Notification ready] --> B[Resolve app and workspace]
    B --> C[Acquire method/workspace permit]
    C --> D{Posting a message?}
    D -->|No| G[Dispatch API request]
    D -->|Yes| E[Acquire channel pacing permit]
    E --> F{Both permits available?}
    F -->|No| H[Queue until eligible]
    H --> C
    F -->|Yes| G
    G --> I[Record response and rate-limit signal]
```

When multiple conditions apply, a request is dispatched only when all relevant buckets allow it. If the method bucket is paused due to a 429, requests for the same method/workspace must wait. If only one channel is being throttled, other channels can continue if the method/workspace bucket still has capacity and Slack has not requested a broader pause.

## 6. Understanding HTTP 429 Responses and `Retry-After`

When a rate limit is exceeded, Slack returns HTTP `429 Too Many Requests` and a `Retry-After` header indicating how many seconds to wait before retrying. This is an instruction from Slack and must take precedence over any wait interval chosen by the application.

Illustrative response example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

A value of `30` means waiting at least 30 seconds before retrying the rate-limited request. The application may add positive jitter after this time so multiple workers do not retry simultaneously, but must never send earlier than the time Slack requested.

Do not:

- Ignore `Retry-After` and retry immediately.
- Retry continuously in a tight loop with no wait interval.
- Use a single fixed delay for every method and every workspace.
- Mark 429 as a permanent failure when Slack has provided a time when you can try again.
- Have a worker wait using `Thread.sleep` while holding a database transaction or an important request-handling thread.

Instead, record `retryAt`, release the worker, and return the job to the scheduler/queue at the appropriate time. If multiple workers share the rate-limited bucket, update the shared pause state so other workers also respect `Retry-After`.

## 7. Applying `Retry-After` to the Right Scope

A Slack 429 indicates that the request was rate-limited, but the application must determine which jobs should be paused. For the Web API, the safe approach is to update the rate-limit state for the relevant method/app/workspace bucket. For `chat.postMessage`, also manage the posting pace of the affected channel.

Do not stop the entire system or every workspace just because one channel received a 429. Likewise, do not stop only the worker that just received the response while other workers keep sending to the same method/workspace or the same channel.

Policy examples:

| Situation | Throttling scope to consider |
| --- | --- |
| `chat.postMessage` receives 429 when posting to channel A | Pause the relevant method/workspace bucket and channel A under a conservative policy. |
| A history-reading method receives 429 | Pause the bucket for that read method in the corresponding workspace. |
| Workspace A is rate-limited | Do not automatically pause workspace B if there is no rate-limit signal on B. |
| Another app token for the same app/workspace continues calling the same method | Share the logical bucket; do not treat another token as a new quota. |
| A webhook to channel A receives 429 | Throttle subsequent posts to channel A, including from other workers using webhooks to the same destination. |

The `Retry-After` header does not expose every internal detail of the quota system. If you cannot determine whether Slack is limiting a narrower or broader bucket, apply a conservative pause for the request's method/workspace scope and avoid assuming that unrelated buckets are also blocked.

## 8. Designing an Application-Layer Rate Limiter

A system that sends multiple types of notifications should have a centralized `RateLimitCoordinator` instead of each service counting requests on its own. This component accepts request metadata, checks the relevant buckets, and either grants a permit or returns when the request becomes eligible to send.

Example data types:

```java
public record MethodRateLimitKey(
    String appId,
    String teamId,
    String method
) {}

public record ChannelRateLimitKey(
    String appId,
    String teamId,
    String channelId
) {}

public record DispatchRequest(
    String notificationId,
    String appId,
    String teamId,
    String method,
    String channelId,
    String payloadReference
) {}
```

`channelId` can be null for methods that do not post messages. Do not include tokens or webhook URLs in rate-limit keys. For Incoming Webhooks, the application can use a dedicated transport key while still throttling by workspace and target channel.

An internal port might look like:

```java
public interface RateLimitCoordinator {
    PermitDecision acquire(DispatchRequest request, Instant now);

    void defer(MethodRateLimitKey key, Instant retryAt);

    void defer(ChannelRateLimitKey key, Instant retryAt);
}

public record PermitDecision(
    boolean allowed,
    Instant nextEligibleAt
) {}
```

This is an illustrative contract, not a Slack SDK API. The implementation can use a token bucket, leaky bucket, sliding window, or time-based scheduler. For per-channel limits, a sequential queue per channel is often easier to reason about and preserves ordering better than having multiple threads contend on a single counter.

## 9. Token Bucket and Per-Channel Pacing

A token bucket is well suited for modeling a limit that can accumulate a small burst. The bucket has a token refill rate and a maximum capacity; each request consumes one token. If the bucket has no tokens available, the request waits until the next token is refilled.

However, do not configure the bucket to exploit maximum bursts that Slack has not committed to. For `chat.postMessage`, you can use per-channel pacing to schedule at most roughly one message per second while applying a separate method/workspace bucket for total traffic. When Slack returns 429, the `Retry-After` timestamp must override any earlier scheduled send time.

Example pseudocode for one channel:

```text
nextAllowedAt[channel] = max(now, nextAllowedAt[channel])
dispatchAt = nextAllowedAt[channel]
nextAllowedAt[channel] = dispatchAt + channelInterval
```

`channelInterval` can be set to roughly one second for normal message streams, then tuned according to policy and observed responses. This is application-side pacing, not an assertion that Slack always allows exactly one message per second in every circumstance.

If a channel receives multiple types of messages, all of them must go through the same channel throttler. Do not create one limiter for alerts, another for job results, and a third for business updates if they all post to the same channel.

## 10. Throttling Across Multiple Application Instances

A limiter stored in JVM memory only sees requests sent by that instance. If four instances each allow themselves one message per second to the same channel, the combined rate can become four messages per second.

For multi-node deployments, a shared coordination mechanism is required:

- Redis with atomic operations or Lua scripts to issue permits and store `nextAllowedAt`/`retryAt`.
- A database with atomic updates or a bucket table if load is modest and durability is required.
- A queue partitioned by `teamId + channelId` so only one consumer processes a channel's messages sequentially.
- A central scheduler distributing permits to workers.

Distributed locks must have a TTL or recovery mechanism so a crashed worker does not hold a lock forever. If using Redis, configure authentication, TLS, ACLs, and appropriate key expiration. Do not store Slack tokens or webhook URLs in rate-limit records.

The Slack Java SDK provides `AsyncMethodsClient` and `MetricsDatastore` to assist with Web API throttling inside the SDK. `MemoryMetricsDatastore` lives inside the JVM; if shared metrics across multiple nodes are needed, you can configure a Redis datastore according to the SDK version's guide. However, a metrics datastore does not replace a durable business queue, and the application must still coordinate per-channel limits as well as webhook transports.

## 11. Combining with `AsyncMethodsClient` and Handling 429

`AsyncMethodsClient` has an internal queue and tracks metrics to throttle Web API calls. By default, the SDK automatically retries when Slack returns HTTP 429 based on `Retry-After`. The future may complete only after the request has been retried and received a final response.

The application can choose one of two approaches:

**Let the SDK handle 429s:** suitable when the default retry policy meets requirements. The application still monitors completion time, queue size, and final errors; do not wrap another blind retry loop around the same request.

**Enable `rejectRateLimitedCalls`:** the SDK turns 429s into exceptional completions so the application can read `Retry-After` itself and return the notification to the scheduler/queue. The async client's internal queue and throttling mechanism remain active; this option does not disable the queue.

With the synchronous `MethodsClient`, requests are sent directly and the application must handle responses and exceptions under its own policy. Do not assume `MethodsClient` throttles automatically like `AsyncMethodsClient`.

Do not simultaneously let the SDK auto-retry 429s and have the application treat every failed future as requiring a full notification retry. That approach can create two layers of retries, increasing latency and causing duplicate sends when outcomes are uncertain. Choose a single layer primarily responsible for scheduling retries and recording attempts.

## 12. Business Queue, Backpressure, and Notification Ordering

A rate limiter only decides which request can be sent at the current moment. It does not decide which events are worth sending, nor does it persist work when the process stops.

A reliable architecture typically includes:

1. **Outbox or durable queue:** persists notifications within the business transaction.
2. **Dispatcher:** picks up due work and resolves the installation, method, and channel.
3. **Rate limit coordinator:** grants permits by method/workspace and channel.
4. **Transport adapter:** calls the Slack Web API or Incoming Webhook.
5. **Delivery tracker:** stores outcomes, `Retry-After`, errors, and attempt counts.

When the queue grows, apply backpressure:

- Deduplicate or merge repeated alerts by incident key.
- Drop or coalesce heartbeats and progress updates with no significant change.
- Prioritize critical alerts and actionable notifications.
- Bound the number of pending messages per tenant and channel.
- Set a useful expiration time (TTL) for notifications; do not send an old alert after it has lost its value.
- Preserve ordering of related messages, for example `STARTED` before `COMPLETED`.

Do not let a channel with a large backlog block all other channels. You can partition queues by workspace/channel and use a method/workspace coordinator at the upper layer to still comply with overall limits.

## 13. Example Throttling Flow in Java/Spring

The example below illustrates a dispatcher checking for a permit before calling the transport. The repositories, coordinator, and transport are internal application components:

```java
public void dispatch(QueuedNotification item) {
    DispatchRequest request = new DispatchRequest(
        item.notificationId(),
        item.appId(),
        item.teamId(),
        "chat.postMessage",
        item.channelId(),
        item.payloadReference()
    );

    PermitDecision decision = rateLimits.acquire(request, clock.instant());
    if (!decision.allowed()) {
        queue.defer(item.notificationId(), decision.nextEligibleAt());
        return;
    }

    deliveryTracker.markInFlight(item.notificationId());
    slackTransport.postMessage(item)
        .whenComplete((result, error) -> {
            if (error == null && result.success()) {
                deliveryTracker.markSent(item.notificationId(), result.messageTs());
            } else if (result != null && result.isRateLimited()) {
                Instant retryAt = clock.instant().plus(result.retryAfter());
                rateLimits.defer(request.methodKey(), retryAt);
                rateLimits.defer(request.channelKey(), retryAt);
                queue.defer(item.notificationId(), retryAt);
            } else {
                deliveryTracker.recordFailure(item.notificationId(), error, result);
            }
        });
}
```

This is architectural pseudocode: `methodKey()`, `channelKey()`, `isRateLimited()`, and `retryAfter()` must be defined in the internal model. Handling the `result == null` case when `error != null` needs further classification; a timeout after dispatch may represent an uncertain outcome and must not be retried by default as if it were definitely not sent.

In a real implementation, granting permits and claiming/marking jobs need appropriate atomic operations so two workers do not pick up the same notification simultaneously. Do not hold a database transaction open while waiting for a Slack response.

## 14. Rate Limits for Incoming Webhooks

Incoming Webhooks do not call a Web API method like `chat.postMessage`, but they still post messages to a channel and are subject to the corresponding message-posting limit rules. Because a webhook URL is bound to a channel, the pacing key should be based on the configured workspace and target channel.

Key points to keep in mind:

- Multiple webhook URLs may post to the same channel; coordination is required at the channel level.
- A webhook does not allow arbitrarily changing the channel via a `channel` field in the payload.
- If a webhook returns HTTP 429 with `Retry-After`, you must wait according to the header.
- If a timeout occurs after the POST, the outcome may be uncertain just like with the Web API; do not retry blindly.
- A webhook URL is a secret; do not use it as a metric key or write it to logs.

If the system uses both webhooks and the Web API to post to the same channel, both transports must still share channel pacing state. If they use separate limiters, actual total messages can exceed the pace that each limiter thinks it is obeying.

## 15. Distinguishing Rate Limits from Other Errors

Not every HTTP error is a rate limit. Errors must be classified so the wrong policy is not applied:

| Situation | Meaning | Handling |
| --- | --- | --- |
| HTTP 429 with `Retry-After` | Slack is asking to wait due to rate limiting. | Pause the relevant bucket and schedule a retry after the specified time. |
| HTTP 200, JSON `ok: false` such as `missing_scope` | Request reached Slack but was rejected due to permissions or data. | Fix scope, channel, or payload; do not treat as 429. |
| HTTP 5xx | Temporary server or service error. | Retry with backoff; for message-creation operations, consider uncertain outcomes. |
| Connect timeout definitely before dispatch | Request has not been sent to Slack. | Can retry with a bounded limit. |
| Read timeout after dispatch | Unclear whether Slack processed the request. | Mark as `UNKNOWN`, reconcile before retrying. |
| HTTP 400 due to invalid payload | Request is invalid. | Fix payload; retrying the same request does not help. |

A rate-limit error with an explicit response clearly indicates the request was rejected due to limits. A timeout after sending is a different situation: it does not tell you whether Slack processed the request or not. Do not put both types into the same retry counter.

## 16. Monitoring Rate Limits and Throttling Effectiveness

An operations dashboard should observe both usage levels and queue-induced latency:

- Request counts by `appId`, `teamId`, and method.
- Message counts per channel over short time windows.
- Number of 429 responses and total `Retry-After` wait time.
- Queue size by workspace, method, and channel.
- Age of the oldest waiting notification and end-to-end latency from creation to send.
- Delivery success rate, `ok: false` responses, transport errors, and `UNKNOWN` outcomes.
- Number of notifications coalesced, expired, or dropped by policy.

Metric labels should use controlled IDs or method names; do not put tokens, webhook URLs, full payloads, or personal data into labels. Avoid creating excessive cardinality by attaching `notificationId` as a metric label; that ID belongs in logs/traces instead.

Alerting thresholds can include continuously growing queues, frequent 429s in the same workspace, a channel with a large backlog, or notifications exceeding their useful lifetime. Alerts about the Slack sender should have a fallback channel in case the Slack integration itself is experiencing issues.

## 17. Testing Limits by Method, Workspace, and Channel

Do not test rate limits by intentionally exceeding thresholds in a production channel. Use unit tests for the limiter and HTTP stubs to simulate responses:

- **Method isolation:** a 429 on `chat.postMessage` does not automatically pause other read methods if there is no related signal.
- **Workspace isolation:** a 429 in workspace A does not halt workspace B.
- **App scope:** two tokens for the same app/workspace share a logical bucket; two different apps are kept distinct.
- **Channel pacing:** multiple workers posting to the same channel must be serialized through a shared throttler.
- **Channel isolation:** a backlog in channel A does not necessarily block channel B when the method/workspace bucket still has capacity.
- **Retry-After:** workers do not send before the time Slack requested; jitter only adds wait time.
- **Webhook coordination:** a webhook and Web API posting to the same channel must share channel pacing.
- **Multi-node:** two instances cannot jointly issue permits exceeding the limit because each instance only counts locally.
- **Backpressure:** the queue is bounded and has coalescing/prioritization policies when the input rate exceeds the send rate.
- **Unknown outcome:** a post-dispatch timeout is handled differently from HTTP 429 and is not retried blindly.

Integration tests can use a test workspace with low traffic to verify credentials, channels, and responses. 429 scenarios should be simulated with stubs rather than generating heavy load against live Slack.

## 18. Rate Limit Design Checklist

- [ ] Each Web API method has its own bucket per app and workspace.
- [ ] Multiple tokens for the same app/workspace are not treated as independent quotas.
- [ ] Channel posting has separate pacing, especially for `chat.postMessage`.
- [ ] Both total workspace traffic and per-channel traffic are controlled.
- [ ] Incoming Webhooks and Web API posting to the same channel share a channel limiter.
- [ ] HTTP 429 is handled according to `Retry-After`, optionally adding positive jitter.
- [ ] Pause state is shared across workers/instances within the same bucket scope.
- [ ] The durable business queue is separate from the SDK's internal queue.
- [ ] `AsyncMethodsClient` and `MethodsClient` are used with accurate expectations regarding queueing and retries.
- [ ] `ok: false` responses are not retried as if they were 429s.
- [ ] Post-dispatch timeouts are classified separately as uncertain outcomes.
- [ ] Backpressure, alert coalescing, prioritization, and notification TTLs are in place.
- [ ] Metrics do not contain tokens, webhook URLs, or sensitive payloads.
- [ ] Unit tests cover method, app, workspace, channel, and multi-node behavior.

## 19. Key Principles to Remember

Base Web API rate limits apply per combination of app, workspace, and method; message posting adds per-channel rules. Therefore, a message-posting request must be checked against both the method/workspace bucket and channel pacing. Multiple tokens belonging to the same app and workspace do not create independent quotas; multiple instances must coordinate through a shared limiter or queue.

When receiving HTTP 429, honor `Retry-After`, pause the exact bucket scope, and return work to the queue for the appropriate time. Use `AsyncMethodsClient` to leverage its default queue and 429 retries when appropriate, or enable `rejectRateLimitedCalls` when the application wants to coordinate retries itself; avoid stacking multiple retry layers. Combining rate limiters with an Outbox, backpressure, alert coalescing, and metrics enables a Java/Spring system to send messages at the right pace without overloading channels or dropping critical alerts.

## References

- [Slack API — Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack API — chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack API — Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)

# HTTP 429, Retry-After, and Eligible Retry Timing

Slack uses HTTP `429 Too Many Requests` to signal that an application is sending requests faster than allowed. This response typically includes a `Retry-After` header indicating the minimum number of seconds to wait before retrying. A Java/Spring application must read the header, schedule a retry after the time Slack allows, and throttle subsequent requests belonging to the same limit scope.

Do not retry immediately upon receiving a 429. If multiple workers resend right away, they will continue exceeding the limit and create a synchronized spike of requests. Likewise, do not keep an HTTP thread or business-processing thread sleeping while waiting. Record the next retry time in the queue/scheduler and let other workers proceed with unblocked work.

## 1. What Does HTTP 429 Mean?

HTTP 429 is an HTTP-layer rate-limit response. Slack is asking the client to slow down calls to an API or message posting. It is a throttling signal, not necessarily an authentication error or payload error.

When calling the Slack Web API, the response may look like:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

The Web API response body typically has a JSON structure with `ok: false` and an error code such as `ratelimited`. The `Retry-After` header is what determines the wait duration. Do not hardcode a fixed number in code or infer retry timing solely from the error text.

For Incoming Webhooks, inspect the HTTP status and response headers of the webhook request. A webhook body is usually plain text such as `ok` or an error code, not a standard Web API JSON response. Do not assume every SDK response object preserves headers; if the abstraction you use only exposes status and body, capture the header in an HTTP transport/interceptor or HTTP client layer so retries are executed accurately.

## 2. Reading `Retry-After` and Computing Eligible Retry Time

Slack uses the `Retry-After` header to specify the number of seconds to wait. For example, `Retry-After: 30` means the rate-limited request must not be retried until 30 seconds have elapsed since receiving the 429 response.

If the time the 429 is received is `T0`, the earliest eligible retry time is:

\[
T_{retry} = T_0 + RetryAfterSeconds
\]

Examples:

| Time 429 received | Header | Earliest eligible time |
|---|---:|---|
| 10:00:00 | `Retry-After: 5` | 10:00:05 |
| 10:00:12 | `Retry-After: 30` | 10:00:42 |
| 10:15:00 | `Retry-After: 120` | 10:17:00 |

Treat the value Slack provides as the minimum wait interval. You may add a small positive jitter to spread out workers, but you must never subtract jitter and cause a request to run earlier than the time Slack allowed.

### Header Processing Rules

1. Read the `Retry-After` header case-insensitively.
2. Parse the integer seconds value according to Slack's contract.
3. Reject negative, blank, or unparseable values; do not interpret them as waiting 0 seconds.
4. Compute `retryAt` by adding the header's seconds to the response reception timestamp.
5. Optionally add positive jitter after `retryAt`.
6. Persist `retryAt` and place the job into the scheduler/queue; workers may claim the job only once it is due.

Slack normally provides `Retry-After` along with 429. If the header is missing or invalid due to a proxy, transport, or integration bug, apply a bounded fallback backoff and log the anomaly. Do not default to retrying immediately.

## 3. Scope of the Limit: Not Every Request Has to Stop

The Slack Web API enforces rate limits per method and workspace/team. When one method receives a 429, other methods are not necessarily rate-limited at the same time. Therefore, the throttler should bind to the appropriate bucket rather than locking down the entire Slack integration because of one rate-limited request.

Key principles:

- **Web API:** track limits per Slack method and workspace/installation. A 429 on `conversations.history` does not automatically mean `chat.postMessage` is also rate-limited.
- **Message posting:** `chat.postMessage` also has a per-channel rate limit; Slack documentation guides roughly one message per second per channel, with possible permitted bursts and additional workspace-level limits. Do not use this baseline in place of `Retry-After` once Slack has returned a 429.
- **Incoming Webhooks:** track send rates per webhook/channel and handle 429s according to the header. Multiple webhooks pushing to the same channel can still push that channel over its posting threshold.
- **Multiple workspaces:** do not collapse all installations into one global bucket; the workspace identifier is part of the throttling key.
- **Multiple workers:** all instances must share bucket state or coordinate via a queue/distributed limiter. A rate limiter living solely in one instance's memory will not stop other instances from exceeding the limit together.

For example, a Web API bucket key might be `workspaceId + methodName`; for message posting, include `channelId` to manage per-channel pacing. The exact key structure must reflect the limit scope of the method being called.

## 4. What Happens When a 429 Is Received?

When a request is rate-limited, you should not merely delay the current job and let other workers keep calling the same method and workspace as usual. If the bucket is rate-limited, subsequent requests in that same bucket also risk getting 429s.

The flow should be:

1. Receive the 429 response and read `Retry-After`.
2. Identify the affected bucket: workspace, method, and channel if the method has per-channel limits.
3. Update the bucket's `blockedUntil` to at least `now + Retry-After`.
4. Return the failed request to the queue with `nextAttemptAt` no earlier than `blockedUntil`.
5. Workers must check the bucket before sending; if not yet due, defer the job without calling Slack.
6. Once the wait time expires, resume sending at a controlled pace; if another 429 is received, update the new block time.

```mermaid
flowchart TD
    A[Worker sends Slack request] --> B{HTTP status}
    B -->|2xx and API ok| C[Mark accepted]
    B -->|429| D[Read Retry-After]
    D --> E[Resolve rate-limit bucket]
    E --> F[Update blockedUntil]
    F --> G[Set job nextAttemptAt]
    G --> H[Queue waits until due]
    H --> I[Check bucket before sending]
    I -->|Still blocked| H
    I -->|Due| A
    B -->|Other error| J[Classify by error type]
```

Bucket-based throttling lets unrelated jobs keep running. For instance, a workspace being rate-limited while reading channel history does not necessarily have to halt another method if that method has an independent bucket and has not been rate-limited.

## 5. Calculating `retryAt` in Java

For Slack's seconds-based header, you can parse it as a `long` and use `Instant` to calculate the timestamp:

```java
public final class RetryAfterPolicy {
    private RetryAfterPolicy() {}

    public static Instant retryAt(
            String retryAfterHeader,
            Instant receivedAt) {

        if (retryAfterHeader == null || retryAfterHeader.isBlank()) {
            throw new IllegalArgumentException("Retry-After is missing");
        }

        final long seconds;
        try {
            seconds = Long.parseLong(retryAfterHeader.trim());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Retry-After must be a number of seconds", ex);
        }

        if (seconds < 0) {
            throw new IllegalArgumentException("Retry-After cannot be negative");
        }

        return receivedAt.plusSeconds(seconds);
    }
}
```

`receivedAt` should be captured as soon as the client receives the 429 response, not when the job started sending. `Instant` uses UTC and avoids calculations depending on local time zones. If the header exceeds the scheduling horizon supported by the system, keep the job in a waiting/blocked state and alert operations; never shorten the wait time and send early.

In general HTTP, `Retry-After` syntax can be either a number of seconds or an HTTP-date. Slack's rate-limit guidance specifies a seconds value; if a reverse proxy or HTTP client normalizes the header into another format, handle it explicitly per that layer's contract without misinterpreting Slack's response.

## 6. Adding Jitter Without Violating the Wait Window

If multiple workers receive 429s at the same time with `Retry-After: 30`, all of them may schedule retries for the exact same second. This creates a synchronized wave of requests and can immediately trigger another limit.

You can add positive jitter:

\[
T_{scheduled} = T_{retry} + U(0, J_{max})
\]

Where `U(0, Jmax)` is a random interval from 0 up to the configured maximum jitter. Jitter only makes the attempt later than the minimum timestamp. For requests with strict SLAs, choose a small jitter range and measure its latency impact.

Java example:

```java
public static Instant addPositiveJitter(
        Instant retryAt,
        Duration maxJitter,
        RandomGenerator random) {

    long maxMillis = maxJitter.toMillis();
    if (maxMillis <= 0) {
        return retryAt;
    }

    long extraMillis = random.nextLong(maxMillis + 1);
    return retryAt.plusMillis(extraMillis);
}
```

This example uses Java's `RandomGenerator`; on older JDKs you can use `ThreadLocalRandom`. Do not use negative jitter or randomize around `Retry-After` in a way that could produce a timestamp earlier than Slack requested.

## 7. Scheduling Retries with Spring Instead of `Thread.sleep`

Do not write:

```java
Thread.sleep(retryAfterSeconds * 1000L);
sendAgain();
```

In a web application, this occupies a thread for the entire wait duration, reducing capacity to handle other requests and potentially exhausting the thread pool if many jobs are rate-limited simultaneously. `Thread.sleep` is also not durable across process restarts.

Instead, store `nextAttemptAt` in a database/queue or use a scheduler capable of deferring jobs. Example using Spring `TaskScheduler` for a small job:

```java
@Service
public class SlackRetryScheduler {
    private final TaskScheduler taskScheduler;
    private final SlackDeliveryWorker worker;

    public SlackRetryScheduler(
            TaskScheduler taskScheduler,
            SlackDeliveryWorker worker) {
        this.taskScheduler = taskScheduler;
        this.worker = worker;
    }

    public void schedule(String notificationId, Instant retryAt) {
        taskScheduler.schedule(
            () -> worker.process(notificationId),
            retryAt
        );
    }
}
```

The example above illustrates single-process scheduling. For important notifications or multi-instance setups, persist the retry timestamp in a durable queue/database instead of holding tasks only in memory. When the application restarts, pending jobs must still be recovered and not lost.

## 8. Example of Handling 429 at the Web API Sending Layer

Calling Slack, reading the response, and deciding the retry schedule should be separated. The pseudocode below illustrates the processing flow; how HTTP headers are extracted depends on the Slack Java SDK version and configured HTTP client:

```java
public void handleSlackResponse(
        SlackHttpResult result,
        NotificationJob job,
        Instant receivedAt) {

    if (result.statusCode() == 429) {
        String header = result.header("Retry-After");
        Instant retryAt = RetryAfterPolicy.retryAt(header, receivedAt);

        rateLimitStore.block(
            job.workspaceId(),
            job.methodName(),
            job.channelId(),
            retryAt
        );

        deliveryQueue.reschedule(job.id(), retryAt);
        return;
    }

    if (result.statusCode() >= 500) {
        retryPolicy.scheduleTransientFailure(job, receivedAt);
        return;
    }

    // For Web API, after reading the HTTP response you still must check JSON ok/error.
    handleNonRateLimitedResult(result, job);
}
```

`SlackHttpResult`, `rateLimitStore`, and `deliveryQueue` are application abstractions, not built-in Slack SDK classes. The goal is to clarify where headers must be read and where bucket state is updated. For the Web API, an HTTP 200 response can still contain `ok: false`; classify the `error` code before marking the delivery accepted.

### SDKs May Hide Headers Behind High-Level Abstractions

Some response models only expose `ok`, `error`, or the body, whereas rate-limit logic needs the HTTP status and `Retry-After`. Check your exact SDK version to see whether the response retains HTTP headers. If not, configure an HTTP client/interceptor to capture status and headers or use a controlled transport wrapper. Never hardcode a default `retryAfterSeconds` and pretend it is the value Slack sent.

## 9. Incoming Webhooks and `Retry-After`

Incoming Webhooks have a different request/response flow than the Web API. The Java SDK may return a `WebhookResponse` with code, reason phrase, and body text; this abstraction may not expose all HTTP headers in every version.

If you need to retry webhooks after HTTP 429:

1. Ensure the HTTP layer preserves response headers, especially `Retry-After`.
2. Do not check only the body text; inspect the HTTP status.
3. Schedule resending to that URL after the specified time.
4. Throttle other requests targeting the same webhook/channel to avoid continuing to breach limits.
5. If the transport does not provide the header, log the missing metadata and use a safe fallback backoff; do not retry immediately.

A webhook URL is a credential and must not be written to logs when persisting retry jobs. Store an alias such as `support-alerts-prod` or an internal webhook configuration ID, then resolve the URL from the secret store when the worker performs the next send attempt.

## 10. Coordinating Multiple Workers and Multiple Instances

If the application runs multiple replicas, each instance may receive 429s at the same time. An in-memory rate limiter inside a single instance is insufficient to coordinate the entire system. You can use Redis, a database, or a queue supporting delayed delivery to store shared bucket state.

A rate-limit bucket record might include:

| Field | Meaning |
|---|---|
| `bucket_key` | Workspace + method (+ channel if applicable) key |
| `blocked_until` | Earliest timestamp when the bucket may be called again |
| `last_429_at` | Most recent time a 429 was received |
| `retry_after_seconds` | Received header value for investigation |
| `updated_at` | State update timestamp |

When a worker receives a 429, update `blocked_until` using a maximum operation so an older response does not accidentally shorten a wait time set by a newer response. Other workers must check this record before sending. With Redis, you can use a TTL or sorted set to wake jobs when due; with a database, use `next_attempt_at` and query due jobs.

Do not use a single global lock for all Slack requests if methods have independent buckets. Overly broad locking reduces throughput unnecessarily; overly narrow locking allows multiple workers to keep hitting the same rate-limited bucket.

## 11. Coordinating 429s with Retry Budgets and Other Error Types

HTTP 429 is a transient error with an explicit wait directive, yet you still need limits on attempt counts and notification useful lifetimes. An old alert may no longer be valid by the time its retry comes due.

| Result | Action |
|---|---|
| 429 with valid `Retry-After` | Schedule no earlier than the header allows; update bucket |
| 429 with missing/invalid header | Log anomaly; use bounded fallback backoff, do not send immediately |
| 5xx | Exponential backoff + jitter within retry budget |
| `ok:false` with `missing_scope` | Stop and fix OAuth scope/installation; do not retry |
| `ok:false` with `not_in_channel` | Stop and fix membership/destination; do not retry |
| `ok:false` with `invalid_blocks` | Fix payload/template; do not retry as-is |
| Timeout after sending body | Mark `UNKNOWN`, reconcile or perform controlled retry since message may have been created |

Before a worker resends, verify the job has not exceeded its TTL, has not been canceled, has not already succeeded, and still matches the business context. If a "service is down" alert has already recovered, do not send the stale error notification late just because the queue wait expired.

## 12. Monitoring Rate Limits and Retry Timing

Monitoring rate limits helps identify where the application is sending too fast and whether wait times are being respected. Useful metrics:

- HTTP 429 response counts by method, workspace, and channel alias.
- Total blocked duration (`blocked_until - received_at`).
- Number of jobs waiting for retry and age of the oldest job.
- Average retry attempts per notification.
- Number of times a job immediately receives another 429 right after its wait time expires.
- Rate of jobs expiring TTL or exhausting retry budgets before being accepted.
- Elapsed time from event generation until Slack accepts the request.

Logs should include notification ID, method, workspace alias, channel alias, status code, parsed `Retry-After`, `retryAt`, and attempt count. Do not log tokens, webhook URLs, or sensitive payloads. Do not use confidential channel IDs or credentials as unbounded metric labels.

If 429s recur frequently, consider reducing throughput, grouping notifications, deduplicating messages, using priority queues, and sending only on state changes. Adding more workers does not solve rate limits; it can make the situation worse.

## 13. Testing `Retry-After` Handling

Tests should verify both header parsing and actual retry execution timing:

- `Retry-After: 30` yields a retry timestamp at least 30 seconds after receiving the response.
- The header is read case-insensitively.
- Empty, negative, or non-numeric headers are not interpreted as immediate retry.
- Jitter only adds time, never pulling the timestamp earlier.
- Workers do not call Slack while `now < blockedUntil`.
- A 429 updates the appropriate workspace/method bucket without mistakenly locking independent methods.
- For `chat.postMessage`, per-channel throttling prevents bursts after the wait period expires.
- Multiple instances read the shared bucket and do not fire simultaneously before due time.
- HTTP 429 from the Web API is distinguished from HTTP 200 with `ok:false` from other errors.
- Incoming Webhook retries capture response headers; if the SDK does not expose them, test the transport wrapper.
- Expired-TTL or canceled jobs are not sent when `retryAt` arrives.
- No thread is held in `Thread.sleep` during the wait window.

Example unit test with a fixed `Clock`:

```java
@Test
void schedulesNoEarlierThanRetryAfter() {
    Instant receivedAt = Instant.parse("2026-12-13T10:00:00Z");

    Instant retryAt = RetryAfterPolicy.retryAt("30", receivedAt);

    assertEquals(
        Instant.parse("2026-12-13T10:00:30Z"),
        retryAt
    );
}
```

In scheduler tests, use a fake clock or test scheduler to advance time without actually waiting 30 seconds. Rate-limit integration tests should use mock HTTP responses; do not generate heavy load to intentionally rate-limit production channels.

## 14. Operational Runbook When Slack Returns 429

1. Identify the request's method, workspace/installation, and target channel.
2. Read the HTTP status and `Retry-After`; record the response reception time.
3. Update the corresponding rate-limit bucket with `blockedUntil`.
4. Persist the job with `nextAttemptAt` and attempt count.
5. Ensure all workers sharing the bucket check the block timestamp.
6. When due, check TTL, notification status, and retry budget.
7. Resend at a controlled rate; if 429 continues, update the new block time.
8. If headers are missing/malformed or 429s persist unusually long, alert operations and inspect transport/proxy/rate policies.
9. Track metrics to find root causes such as duplicate sends, bursts, excessive fan-out, or missing batching.

## 15. Key Principles to Remember

HTTP 429 means Slack is telling the application to wait. `Retry-After` is the minimum time before the next attempt; calculate `retryAt` from response reception, add positive jitter if needed, and never send earlier than the header specifies. Read the header at the HTTP response layer, because the body or SDK response model may not contain wait-time details.

Rate limits must be managed at the right bucket granularity: method and workspace for the Web API, plus per-channel for message-posting flows with dedicated limits. When receiving 429, update shared state so other workers do not keep sending to the locked bucket. Use a durable queue/scheduler instead of `Thread.sleep`, respect retry budgets and TTLs, and resume only once due. This allows a Java/Spring system to recover from rate limits without creating request storms or losing important notifications.

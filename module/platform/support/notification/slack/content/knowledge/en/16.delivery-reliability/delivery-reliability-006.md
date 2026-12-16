# Retrying with Exponential Backoff, Jitter, and Time Limits

When a Java/Spring application sends notifications via Slack Incoming Webhooks or the Slack Web API, a request can fail due to rate limits, transient service faults, dropped connections, or timeouts. Retrying immediately often makes matters worse: multiple workers retrying together create extra load, keep hitting rate limits, and risk sending duplicate notifications.

For the `SUPPORT_NOTIFICATION_SLACK` system, retries require increasing wait intervals, jitter to spread out attempts, a cap on attempt counts, and a deadline for the entire operation. For Slack HTTP 429 responses, `Retry-After` must be honored. For timeouts where it is unclear whether Slack received the message, duplicate risk must be considered before resending.

## 1. Why are controlled retries needed?

Retries recover transient failures without requiring manual operator resends. However, retries are not suitable for every error. If a token is wrong, a scope is missing, or a channel does not exist, sending the same request multiple times will not make the error disappear.

Common scenarios:

| Scenario | Characteristics | Handling |
| --- | --- | --- |
| Slack returns HTTP `429` | Request exceeded rate limit | Wait at least the duration in `Retry-After`, then retry |
| Slack returns HTTP `5xx` | Fault on service or intermediary component | Bounded retry with backoff and jitter |
| Connection reset or timeout | May be unknown whether request reached Slack | Classify outcome; consider `UNKNOWN` state and duplicate risk |
| HTTP `400` due to invalid payload | Request must be fixed | Do not retry the same payload |
| `invalid_auth`, `token_revoked`, `missing_scope` | Invalid credentials or permissions | Stop automatic retries and fix configuration |
| `channel_not_found`, `not_in_channel` | Invalid target or bot not in channel | Fix route/channel membership before resending |

A solid retry policy answers four questions: which errors are retryable, how long to wait, how many attempts at most, and when to stop because processing time has expired.

## 2. What is exponential backoff?

Exponential backoff increases the wait time after each failure. Instead of retrying continuously at a fixed interval, the application progressively increases the pause and applies a ceiling.

A common formula for the maximum wait of the $n$-th retry:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

Example with `baseDelay = 1 second`, `maxDelay = 30 seconds`:

| Retry attempt | Ceiling before jitter |
| --- | ---: |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | 30 seconds |

The ceiling prevents wait times from growing unboundedly. The values above are examples; choose them according to alert SLA, Slack client timeouts, and how long the event remains useful.

## 3. Why is jitter needed?

If multiple workers fail at the same moment and all follow a `1, 2, 4, 8` second schedule, they will retry almost simultaneously. When Slack recovers or a rate-limit window resets, a fresh wave of requests arrives all at once. This phenomenon is commonly known as a *thundering herd*.

Jitter adds randomness to the wait time to spread out requests. A popular choice is **full jitter**:

\[
delay_n = random(0, cap_n)
\]

For example, if the ceiling is 8 seconds, each worker picks a random wait between 0 and 8 seconds. Workers therefore do not wake up together at a fixed mark.

Other variants:

| Strategy | How delay is chosen | Characteristics |
| --- | --- | --- |
| No jitter | `cap_n` | Predictable, but easily synchronizes workers |
| Full jitter | Random from 0 to `cap_n` | Spreads well; usually suited for distributed workers |
| Equal jitter | Half of `cap_n` plus random remaining half | Preserves a minimum wait floor |
| Decorrelated jitter | Random based on previous delay and base delay | Varies across retries; requires persisting previous delay |

For alerting systems, full jitter is a simple starting point. Jitter must never cause a request to be sent earlier than the timestamp Slack requested in the `Retry-After` header.

## 4. Honoring `Retry-After` when Slack returns HTTP 429

The Slack Web API returns HTTP `429 Too Many Requests` when requests exceed rate limits and provides a `Retry-After` header indicating how many seconds to wait before calling again. The application must read this header and not retry before that time.

For example, if the response includes `Retry-After: 30`, the worker must wait at least 30 seconds. You can add a small positive jitter so workers do not all retry at the exact 30th second:

\[
delay = retryAfter + random(0, extraJitter)
\]

Do not apply `maxDelay` in a way that truncates `Retry-After`. If Slack asks to wait 60 seconds while the application's `maxDelay` is 30 seconds, you must still wait at least 60 seconds. If that wait exceeds the notification's deadline, mark it expired or escalate to manual handling instead of violating `Retry-After`.

`Retry-After` is the minimum wait time for the rate-limited request. In multi-worker systems, coordinate retries across the appropriate limit scope—such as workspace, API method, or target—so other workers do not keep sending the same request type while rate-limited. Do not assume a single 429 affects only the thread that sent the request.

When using the Slack Java SDK, determine whether your SDK version exposes HTTP status and response headers via exceptions/responses. If the adapter cannot access `Retry-After`, add an appropriate HTTP transport/interceptor layer or use a client that reads headers; do not guess a wait duration instead of Slack's returned value.

## 5. Classifying errors before deciding to retry

Do not retry broadly based on "an exception occurred." The Slack sender adapter should translate outcomes into meaningful error categories for the orchestration layer:

| Outcome category | Examples | Retry? |
| --- | --- | --- |
| Success | Web API returns `ok: true`; Incoming Webhook returns HTTP `200` and body `ok` | No |
| Rate limited | HTTP `429`, with `Retry-After` | Yes, after Slack's specified duration |
| Transient error with response | HTTP `5xx`; service errors identified as transient | Bounded |
| Configuration/permission error | `invalid_auth`, `token_revoked`, `missing_scope`, `not_in_channel` | No automatic retry until root cause is fixed |
| Payload error | `invalid_payload`, invalid parameters | Do not retry same payload |
| Unknown outcome | Timeout after request may have been sent, connection reset while awaiting response | Conditional retry because duplicates may occur |

For the Slack Web API, inspect both HTTP status and the `ok`/`error` fields in the JSON response. An API response can carry a business error in its body; a transport-level HTTP success must not be assumed to mean Slack accepted the notification. For Incoming Webhooks, verify its specific contract: HTTP `200` with plain-text body `ok`.

Connection errors occurring before sending the request (such as failing to open a connection) can be safer to retry than timeouts after the body was sent. However, many HTTP clients do not provide sufficiently precise proof of when Slack received the request; when indeterminate, handle as `UNKNOWN`.

## 6. Capping attempts and total processing time

Backoff does not replace a deadline. An alert notification can lose its value if sent after an incident has ended or after the window in which an on-call responder needed to act.

Establish at least two limits:

- **`maxAttempts`:** total maximum send attempts, including the initial send. For example, `maxAttempts = 5` means one initial attempt and up to four retries.
- **`maxElapsedTime` or deadline:** maximum duration from when the notification was created until retries must stop. For instance, an alert has a 3-minute deadline.

Before scheduling a retry, compute remaining time:

\[
remaining = deadline - now
\]

Schedule only if `delay + requestTimeout` still fits within the remaining time. If insufficient time remains, transition the job to `EXPIRED`, `DEAD`, or a manual handling queue per policy. Do not keep retrying merely because attempts remain.

Example Spring configuration:

```yaml
notification:
  retry:
    max-attempts: 5
    base-delay: 1s
    max-delay: 30s
    max-elapsed-time: 3m
    request-timeout: 10s
    retry-after-jitter: 1s
```

Values are examples. A `CRITICAL` alert can have a different SLA than an `INFO` notification; the deadline must reflect criticality and operational workflows.

## 7. Implementing full jitter delays in Java

The snippet below calculates the exponential backoff ceiling with a factor of 2 and applies full jitter. `retryNumber` starts at 1 for the first retry after the initial send.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    private RetryDelay() {}

    public static Duration fullJitter(
        int retryNumber,
        Duration baseDelay,
        Duration maxDelay
    ) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }
        if (baseDelay.isNegative() || baseDelay.isZero()
            || maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid retry delay configuration");
        }

        long capMillis = maxDelay.toMillis();
        long upperBound = baseDelay.toMillis();

        for (int i = 1; i < retryNumber && upperBound < capMillis; i++) {
            upperBound = upperBound > capMillis / 2
                ? capMillis
                : Math.min(capMillis, upperBound * 2);
        }

        long delayMillis = ThreadLocalRandom.current().nextLong(upperBound + 1);
        return Duration.ofMillis(delayMillis);
    }
}
```

In real applications, cap `maxDelay` at a sensible value so `upperBound + 1` does not overflow. Configuration must also ensure `baseDelay` and `maxDelay` have appropriate millisecond precision. If very large durations must be supported, use saturating arithmetic and a random generator suited to that range.

## 8. Applying `Retry-After` without retrying early

`Retry-After` from Slack should take precedence over self-calculated backoff. The method below takes a parsed duration from the header and adds a small positive jitter. When the header is absent, it falls back to full jitter:

```java
public static Duration nextDelay(
    int retryNumber,
    Optional<Duration> retryAfter,
    Duration baseDelay,
    Duration maxDelay,
    Duration retryAfterJitter
) {
    if (retryAfter.isPresent()) {
        Duration minimum = retryAfter.get();
        if (minimum.isNegative()) {
            throw new IllegalArgumentException("Retry-After cannot be negative");
        }

        long extraMillis = retryAfterJitter.isNegative()
            ? 0
            : retryAfterJitter.toMillis();
        long jitterMillis = extraMillis == 0
            ? 0
            : ThreadLocalRandom.current().nextLong(extraMillis + 1);

        return minimum.plusMillis(jitterMillis);
    }

    return RetryDelay.fullJitter(retryNumber, baseDelay, maxDelay);
}
```

In production code, guard against overflow when adding durations and parse headers safely. Slack typically provides seconds in `Retry-After`; convert with `Duration.ofSeconds(value)` only after validating the value. If the adapter receives an invalid header, record a protocol error and apply a controlled fallback policy instead of producing a negative delay or retrying immediately.

Jitter after `Retry-After` must only be added, never subtracted. If the deadline does not allow waiting the full duration plus executing another request, do not schedule a retry.

## 9. Asynchronous retries via queues without blocking threads

Do not call `Thread.sleep()` in a controller or hold a request-processing thread just to wait out backoff. When a send fails, the worker should persist the next attempt timestamp and release resources:

1. Record `status = RETRY_WAIT`.
2. Record `nextAttemptAt = now + delay`.
3. Save `attempts`, sanitized error code, and deadline.
4. Return the worker to the pool to handle other jobs.
5. Scheduler/queue only reclaims the job when `nextAttemptAt <= now` and the job has not passed its deadline.

Example job schema:

```sql
ALTER TABLE notification_job
    ADD COLUMN next_attempt_at TIMESTAMPTZ,
    ADD COLUMN deadline_at TIMESTAMPTZ,
    ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 5,
    ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;

CREATE INDEX idx_notification_job_retry
    ON notification_job (status, next_attempt_at);
```

Workers must check the deadline and attempt count in the same claim operation to prevent two workers from both deciding a job is still eligible. If a job has expired, transition it to an appropriate terminal state and emit metrics. With a transactional outbox, keep events durable in the database so retries continue across process restarts.

## 10. Retry budgets and preventing retry storms

`maxAttempts` bounds each individual job, yet during a widespread Slack outage, thousands of jobs could all retry up to their limits simultaneously. A retry budget caps the total traffic generated by retries within a time window.

Ways to apply this:

- Use a token bucket for retries per workspace or API group; each retry consumes a token.
- Cap concurrent Slack sender workers and queue depth.
- When budget is exhausted, defer jobs to the next window or move them to a waiting queue; do not silently drop critical alerts.
- Partition budgets by severity if business requirements give critical alerts higher priority.
- Combine with a circuit breaker to pause requests when Slack or the network is continuously failing; when half-open, allow only a small number of probe requests.

Retry budgets and circuit breakers are distinct mechanisms: a budget caps retry volume, while a circuit breaker stops calling a failing dependency. Do not allow the HTTP client, Slack adapter, service, and queue worker to all retry independently; multi-layer retries can multiply request volume drastically. Choose one primary retry orchestration layer and have the remaining layers return structured errors.

## 11. Idempotency considerations and duplicate risk

Retries are safer when operations are idempotent. `chat.update` with the same `channel`, `ts`, and content snapshot can usually be resent without creating a new message. Conversely, `chat.postMessage` creates a new message; if Slack posted the message but the response was lost, retrying can create a second message.

Principles to apply:

- Attach a stable `eventId` to each business event and persist it with attempt history.
- Do not assume Slack automatically deduplicates `chat.postMessage` simply because the payload includes `eventId`.
- For timeouts with unknown outcomes, use `UNKNOWN` and reconcile before deciding to resend if business rules require avoiding duplicates.
- When `chat.postMessage` retries are accepted, include a recognizable reference code in the message so operators can spot duplicate notifications.
- For status updates to a root message, use versions and a serialized publisher so retries of an old snapshot do not overwrite a newer snapshot.
- Do not retry messages already confirmed successful (`ok: true` or webhook `200` + `ok`).

Transactional outbox prevents losing send intents across process restarts, but does not by itself provide exactly-once delivery between the database and Slack. When a response is lost after Slack processed the request, the application still has to choose between potential duplicates and manual reconciliation.

## 12. Example retry policy for a Slack notification worker

An orchestration policy can be illustrated with the pseudo-code below. `SlackResult` is an internal type produced by the adapter containing HTTP status, API error, Retry-After, and outcome certainty:

```java
void handleFailure(NotificationJob job, SlackResult result, Instant now) {
    if (result.isSuccess()) {
        repository.markSent(job.id(), result.channelId(), result.messageTs());
        return;
    }

    if (result.isPermanentFailure()) {
        repository.markDead(job.id(), result.safeErrorCode());
        return;
    }

    if (job.attempts() >= job.maxAttempts()) {
        repository.markDead(job.id(), "MAX_ATTEMPTS_EXCEEDED");
        return;
    }

    Duration delay = retryPolicy.nextDelay(job, result);
    Instant nextAttempt = now.plus(delay);
    Instant minimumCompletion = nextAttempt.plus(job.requestTimeout());

    if (!minimumCompletion.isBefore(job.deadlineAt())) {
        repository.markExpired(job.id(), result.safeErrorCode());
        return;
    }

    repository.scheduleRetry(
        job.id(),
        nextAttempt,
        result.safeErrorCode()
    );
}
```

This example illustrates decision logic rather than a complete compilable class. In a multi-worker environment, `markSent`, `markDead`, `markExpired`, and `scheduleRetry` must verify lease owner/fencing token or version so an old worker cannot overwrite a newer worker's outcome. When `result` is `UNKNOWN`, apply a dedicated policy before calling `scheduleRetry`.

## 13. Testing retry policies

Do not test by sleeping for many real seconds. Decouple delay and deadline calculation from the HTTP client, and inject a fixed clock and controllable random source in tests.

| Case | Expected result |
| --- | --- |
| Transient error on first try | Produces delay in the full-jitter range from 0 to base delay |
| Multiple retries | Ceiling grows exponentially and stops at `maxDelay` |
| HTTP 429 with `Retry-After: 30` | Does not schedule before 30 seconds; jitter is strictly additive |
| `Retry-After` longer than `maxDelay` | Still honors Slack's value, without truncating |
| `maxAttempts` reached | Transitions to terminal state, creates no new retry |
| Remaining deadline less than delay + request timeout | Marks expired or moves to manual handling |
| `missing_scope` or `invalid_auth` | Does not retry with same credentials |
| HTTP 5xx | Bounded retry with backoff |
| Timeout after sending request | Handles `UNKNOWN` and accounts for duplicate risk |
| Retry budget exhausted | Defers or prioritizes per policy, preventing a retry storm |
| Two workers handle one job | Only the valid owner can change retry state |

In integration tests, mock the Slack Web API/Incoming Webhook to emit 429, 5xx, permission errors, and timeouts. Use a real database or Testcontainers to test `next_attempt_at`, deadlines, claims, and fencing tokens. A mocked `Clock` can advance time without `Thread.sleep()`.

## 14. Metrics to monitor

Monitoring retries reveals Slack or network problems and shows whether policies are creating unnecessary load:

- Retry count by workspace, API method, channel, and error code.
- Rate of 429 requests and `Retry-After` wait durations.
- Counts of `RETRY_WAIT`, `UNKNOWN`, `EXPIRED`, and `DEAD` jobs.
- Latency from notification creation to Slack acceptance.
- Average attempts and count of jobs hitting `maxAttempts`.
- Remaining retry budget and circuit breaker state.
- Number of duplicate messages detected or requiring reconciliation.

Logs should include `eventId`, `attempt`, `nextAttemptAt`, `deadlineAt`, HTTP status, and sanitized error code. Do not log bot tokens, webhook URLs, or sensitive payloads. If retry rates spike suddenly, check Slack rate limits, network, token/scope, channel membership, and queue depth before adding more workers.

## 15. Application principles

- Retry only transient errors; fix payload, permission, and route errors before resending.
- Use capped exponential backoff to reduce pressure on Slack.
- Use jitter to spread out requests across multiple workers.
- For HTTP 429, honor `Retry-After` and never shorten Slack's requested wait time.
- Cap both `maxAttempts` and total processing time via deadlines.
- Retry asynchronously via queues/outbox; do not hold request threads or database locks while waiting.
- Enforce retry budgets and circuit breakers to prevent retry storms.
- Treat timeouts as potentially ambiguous outcomes; account for `chat.postMessage` duplicate risk.
- Maintain a single primary retry orchestration layer to prevent multiplying attempts across layers.
- Monitor retries, backlog, deadlines, and terminal failures with actionable metrics.

Exponential backoff lowers retry frequency, jitter prevents worker synchronization, and attempt limits plus deadlines ensure notifications do not linger indefinitely. Combining these mechanisms with `Retry-After`, outbox, and idempotency handling allows Java/Spring systems to deliver alerts reliably without adding load or channel noise during Slack disruptions.

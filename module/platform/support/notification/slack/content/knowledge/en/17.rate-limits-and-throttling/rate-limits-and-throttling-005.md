# Coordinating Multiple Instances with Shared Throttling State

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application may run multiple instances to increase availability and alert-processing capacity. If each instance limits its Slack send rate using an in-memory counter, the aggregate traffic from the cluster can still exceed the rate limit. For instance, four instances each allowing one request per second can emit roughly four requests per second toward the same limit scope.

To throttle properly at the cluster level, instances must coordinate through shared state. Redis is typically well suited for counters, token buckets, cooldown timestamps, and short-lived leases; a database or message broker can hold durable queues and delivery states. The goal is for every instance to see the current limits, honor Slack's requested wait times together, and avoid firing simultaneously when a cooldown ends.

## Why Are In-Memory Limiters Not Enough?

A local limiter only knows about requests sent by that specific instance. When the system scales horizontally, each instance maintains its own counter:

```text
                    Slack API
                       ^
            total cluster requests
             /       |       \
        Instance A Instance B Instance C
           |          |          |
        local      local      local
        limiter    limiter    limiter
```

Local limiters do not share request counts, `Retry-After` timestamps, or pause states. As a result, one instance may keep sending while another instance just received HTTP `429`.

Local limiters are still useful for protecting CPU, thread pools, and capping concurrent requests per node. However, Slack's limits must be coordinated at the scope Slack enforces, typically tied to the app installation/workspace and Web API method; Incoming Webhooks also have their own limits. Do not assume a single global counter for all workspaces or all methods is accurate.

## Determining the Right Scope for Throttling Keys

Before choosing an algorithm, determine which requests share a quota. For the Web API, build keys from the app/installation identity, workspace, and API method. Example:

```text
slack:rate:{app-installation-id}:{team-id}:{api-method}
slack:cooldown:{app-installation-id}:{team-id}:{api-method}
```

For Incoming Webhooks, use a stable internal identifier for the webhook configuration or webhook destination:

```text
slack:webhook-rate:{webhook-config-id}
slack:webhook-cooldown:{webhook-config-id}
```

Do not include bot tokens, signing secrets, or webhook URLs in Redis keys, metric labels, or logs. `webhook-config-id` is a non-secret internal ID linked to the URL in the secret store.

| Scope | Key components to consider | Reason |
| --- | --- | --- |
| Web API | App/installation, `team_id`, method name | Prevents one workspace's limiter from affecting another workspace; separates methods with different quotas |
| Incoming Webhook | Webhook config ID or destination | Different webhook URLs may need separate state |
| Retry cooldown | Same quota key that received `429` | All instances calling the same scope must see the wait timestamp |
| Local concurrency | Instance ID and worker pool | Bounds local resources, complementing the shared limiter |

Slack may adjust rate limits by method, workspace, app type, and platform policy. Use live responses and current API documentation to refine key scopes; do not hardcode a single fixed quota number for every method. If a `429` response indicates a specific wait scope, update shared state for that exact scope.

## Two Layers of Control: Shared Quota and Local Concurrency

A practical architecture typically has two layers:

1. **Shared rate limiter:** coordinates total throughput across all instances, such as a token bucket or GCRA in Redis.
2. **Local concurrency limiter:** bounds in-flight concurrent requests on a single instance, avoiding holding too many threads and connections.

The two layers solve different problems. Limiting concurrency does not replace time-based quotas; a time-based limiter also does not stop an instance from opening too many simultaneous requests. Apply both at the sender or worker layer before calling Slack.

```text
Outbox / notification queue
            |
            v
      Worker instance
            |
            v
     Local concurrency
            |
            v
     Shared limiter (Redis)
            |
      permit granted?
        /       \
      yes        no
       |          |
       v          v
   Slack API   reschedule job
       |
       v
  response / 429
       |
       v
 update shared cooldown
```

If no permit is available, the worker should not wait using `Thread.sleep` on the processing thread. Return the notification to the queue with `next_attempt_at` or reschedule the job. That way, the worker can handle other notifications and the cluster does not tie up threads during cooldowns.

## Storing Shared Cooldowns from HTTP `429`

When Slack returns HTTP `429`, the response typically includes a `Retry-After` header indicating how many seconds to wait before calling again. The instance receiving the response must update `cooldown_until` in the shared store. Every instance using the same quota key must check this value before sending.

The safe update rule is to take the maximum of the existing cooldown and the new timestamp:

\[
cooldownUntil = \max(existingUntil, now + retryAfter)
\]

Do not overwrite a longer cooldown with a shorter value from a later-arriving response. Updates must be atomic so two instances receiving `429` at the same time do not clobber each other's wait times.

Condensed Redis Lua example storing cooldown as Unix epoch milliseconds:

```lua
-- KEYS[1]: cooldown key
-- ARGV[1]: proposed cooldown-until epoch milliseconds
-- ARGV[2]: TTL milliseconds, long enough to keep key through the wait period
local current = redis.call('GET', KEYS[1])
local proposed = tonumber(ARGV[1])

if current then
  proposed = math.max(tonumber(current), proposed)
end

redis.call('SET', KEYS[1], tostring(proposed), 'PX', ARGV[2])
return proposed
```

The script executes atomically in Redis. The application computes `proposed` from current time plus `Retry-After`, adding a small buffer if needed to account for clock skew and network latency. The TTL must extend at least past `cooldown_until`; if the TTL is shorter, the key may vanish before the wait period ends.

When checking cooldowns, use Redis server time (`TIME`) or a well-synchronized clock source. Avoid comparing epochs across machines with large clock skew whenever possible. If using Redis server time, the script can read `TIME` and return the current time alongside the cooldown to decide whether to grant a permit.

## Shared Token Bucket or GCRA

Cooldowns only handle the pause phase requested by Slack after a `429`. To proactively throttle before getting rate-limited, you need a shared permit-issuing algorithm. Two popular options:

- **Token bucket:** the bucket has a maximum capacity; tokens are replenished at a configured rate. Each request consumes one token. Allows brief bursts while keeping average throughput within limits.
- **GCRA (Generic Cell Rate Algorithm):** stores the earliest theoretical arrival time for the next request. Compact and well suited for enforcing distributed rate limits.

With a token bucket, stored state includes remaining tokens and last refill timestamp. Every read-modify-write must be atomic. If each instance reads the token count and writes back separately, two instances can consume the same token.

Conceptual token bucket logic:

```text
elapsed = now - last_refill
tokens = min(capacity, tokens + elapsed * refill_rate)

if tokens >= 1 and now >= cooldown_until:
    tokens = tokens - 1
    grant permit
else:
    calculate next_available_at
    defer notification
```

This is pseudocode, not a safe Redis implementation if executed as multiple independent commands. In production, place the entire refill, cooldown check, token consumption, and retry-time calculation inside a single Lua script or equivalent atomic primitive. Use consistent time units and round conservatively so permits are not issued earlier than intended.

`capacity` and `refill_rate` should be configured based on verified quotas, below expected thresholds to leave headroom. Do not use one default configuration for all Slack methods. After receiving a `429`, the shared cooldown has authority to block permits even if the bucket still holds tokens.

## Example Service Structure in Java/Spring

Separate the limiter interface from the Slack sender so Redis can be swapped out for test implementations:

```java
public interface SlackRateLimiter {
    PermitResult tryAcquire(String quotaKey);

    void deferUntil(String quotaKey, Instant cooldownUntil);
}

public record PermitResult(
    boolean granted,
    Instant nextAvailableAt
) {}
```

The sender checks for a permit before calling the Web API:

```java
public DeliveryReceipt send(
        String teamId,
        String methodName,
        String channelId,
        String text) throws IOException, SlackApiException {

    String quotaKey = quotaKeyFactory.webApi(teamId, methodName);
    PermitResult permit = rateLimiter.tryAcquire(quotaKey);

    if (!permit.granted()) {
        throw new SlackDeferredException(permit.nextAvailableAt());
    }

    try {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text));

        if (!response.isOk()) {
            throw slackErrorMapper.map(response.getError());
        }

        return new DeliveryReceipt(response.getTs());
    } catch (SlackRateLimitedException e) {
        rateLimiter.deferUntil(quotaKey, clock.instant().plus(e.retryAfter()));
        throw new SlackDeferredException(clock.instant().plus(e.retryAfter()));
    }
}
```

This is an illustrative skeleton. `methods`, `clock`, `quotaKeyFactory`, and the mapper are injected dependencies; the rate-limit exception must be built from the response/exception of the Slack SDK version in use. If the SDK does not expose `Retry-After` through its exception type, the HTTP adapter must extract the header before mapping to an internal error. Do not assume every `SlackApiException` contains the same headers.

In practice, avoid consuming a permit and discarding it if an error happens before the request is sent. However, returning permits must also be done cautiously: only refund when certain the request never left the application. On timeouts, it is unknown whether Slack received the request; leaving the token consumed is usually safer than refunding a token that could push traffic over quota.

## Rescheduling Instead of Waiting on a Thread

When the limiter denies a permit, `nextAvailableAt` indicates the earliest time to retry. The worker can update the notification/outbox:

```java
public void defer(Notification notification, Instant nextAvailableAt) {
    notificationRepository.reschedule(
        notification.id(),
        nextAvailableAt,
        "SLACK_RATE_LIMITED");
}
```

When Slack returns `429`, prioritize `Retry-After` from the response. If adding jitter, only add positive jitter after the time Slack requested—never subtract to send early. Jitter prevents instances from waking up together and firing simultaneous requests when a cooldown expires.

A simple calculation is:

\[
nextAttempt = cooldownUntil + U(0, jitterWindow)
\]

If the notification has `expires_at`, check `nextAttempt` against the deadline. If there is no useful time left to send, transition the status per policy such as `EXPIRED` instead of keeping it in the queue indefinitely.

## Avoiding Thundering Herd When Cooldown Ends

If 100 workers wait until the same timestamp and retry simultaneously, the cluster can immediately receive another `429`. You can mitigate this by:

- Adding positive jitter to retry timestamps after `Retry-After`.
- Using token bucket/GCRA to pace permits after cooldown.
- Limiting how many workers claim jobs simultaneously and capping per-instance concurrency.
- Sharing cooldowns at the exact quota key rather than setting one pause flag for the whole system.
- Prioritizing alerts by severity or notification age so critical alerts are not buried under backlogs.

Do not delete the cooldown key the instant it expires. The token bucket or GCRA must continue regulating rate afterward; the cooldown is simply an additional blocking condition.

## Multiple Instances and Atomicity

A shared limiter is only trustworthy if state updates are atomic. These operations must execute as a single unit:

1. Read the current cooldown.
2. Check whether the cooldown is still active.
3. Recompute token bucket/GCRA state.
4. Grant or deny the permit.
5. Write the updated state and next eligible time.

Do not implement these five steps as separate Redis commands without transaction or script protection. If using a database, you can lock a quota row with `SELECT ... FOR UPDATE`, update state, and commit; this is straightforward but may increase contention under high traffic.

Redis Lua is typically well suited for short, atomic, high-frequency operations. When using Redis Cluster, place related keys in the same hash slot if a script touches multiple keys; you can use hash tags like `{team-id:method}` in key names. Never put secrets into keys or tags.

## Redis Disconnection or Unavailable Shared State

When Redis fails, each instance no longer knows the cooldowns or permit counts of other instances. If all instances independently fall back to local limiters, total throughput can exceed quotas right while Slack is rate-limiting.

For an alerting system, the safer approach is usually:

- Defer sending and keep notifications in the durable outbox/queue.
- Emit metrics and operational alerts indicating the shared limiter is unavailable.
- Retry reconnecting with backoff; do not hammer Redis with rapid polling.
- Use local fallback only if a conservative rate reduction, total node cap, and quota-overrun risk tolerance have been explicitly designed.

Do not assume a local fallback is equivalent to a shared limiter. If choosing to fail closed, ensure the queue has sufficient capacity, TTLs, and expiration policies so notifications are not trapped forever. Once Redis recovers, workers resume according to existing shared cooldown and rate state.

## Synchronizing Cooldowns and Configuration on `429`

A `429` response on any instance must make the cooldown visible to all relevant instances. Flow:

1. The Slack adapter extracts `Retry-After` from the response.
2. Computes `cooldownUntil` using a reliable clock.
3. Calls the atomic `deferUntil(quotaKey, cooldownUntil)` operation.
4. Reschedules the current notification after that timestamp.
5. Other instances check the shared limiter and do not obtain permits before the cooldown expires.

If an instance receives `429` but fails to update Redis, do not treat a local update as sufficient. Keep the current notification in a deferred/unknown state and trigger cluster protection; other instances may not yet know Slack requested a pause. Metrics should distinguish `slack_429_received` from `shared_cooldown_update_failed`.

## Testing Multi-Instance Coordination

Unit tests for the limiter algorithm should use a mock clock and check time boundaries. Integration tests with real Redis or Testcontainers verify atomic operations. Required scenarios:

| Scenario | Expected outcome |
| --- | --- |
| Two instances request permits for the same quota key | Combined permits do not exceed configured rate/capacity |
| Instance A receives `429` | Instance B is also blocked during the shared cooldown |
| Two `429`s with different wait durations | Cooldown retains the later timestamp, never shortened |
| Cooldown ends | Token bucket/GCRA still paces permits at the configured rate |
| Multiple workers wake up simultaneously | Jitter and limiter prevent synchronized bursts |
| Two different workspaces | Quota keys are isolated per workspace/installation |
| Two different Web API methods | Keys are separated by method when quota scopes require it |
| Different webhook configs | State is not accidentally shared across independent webhook destinations |
| Redis unavailable | Senders defer/fail closed per policy; nodes do not open full speed independently |
| Timeout calling Slack | Permit is not refunded unless certain the request was not sent |
| Notification expires during cooldown | No new send attempt is made past deadline |
| Redis key TTL expires | Key does not disappear before `cooldown_until` |

A multi-instance test should launch two independent senders pointing to the same Redis, using the same quota key, and record permit timestamps. Mocking `SlackRateLimiter` alone is not enough to prove Lua scripts or database transactions coordinate properly.

## Observing and Operating the Limiter

Track low-cardinality metrics:

- Permits granted and denied by method/installation class.
- HTTP `429` counts and observed `Retry-After` durations.
- Number of shared cooldown updates and failed updates.
- Remaining cooldown time, number of deferred notifications, and backlog age.
- Redis error counts, script latency, and rejections by the local concurrency limiter.
- Success rate after retries and rate of notifications expiring while waiting.

Logs should record allowed workspace IDs, method names, route keys, notification IDs, retry timestamps, and error codes. Do not log bot tokens, webhook URLs, or keys containing secrets. Avoid using channel IDs, notification IDs, or user IDs as metric labels if they cause high cardinality; use route groups or alert categories instead.

When changing configured quotas, roll out versioned configs or update in a controlled manner. Do not let one instance run a new refill rate while another runs the old value without a rollout plan. If the Redis state format changes, version the keys to avoid misinterpreting old data.

## Implementation Principles

- Do not rely on local in-memory limiters to throttle cluster-wide Slack quotas.
- Key quotas by app/installation, workspace, and API method; use webhook config IDs for Incoming Webhooks.
- Do not include tokens or webhook URLs in Redis keys, logs, or metrics.
- Store shared cooldowns and update atomically with `max(existing, now + Retry-After)`.
- Use a token bucket or GCRA in Redis to grant permits before calling Slack.
- Combine the shared rate limiter with a local concurrency limit.
- Return notifications to the queue with `next_attempt_at`; avoid sleeping on request threads.
- Add positive jitter after cooldowns to prevent thundering herds.
- When Redis fails, do not let every instance fall back to an independent limiter without a conservative policy.
- Test with multiple instances against Redis, covering `429`, cooldowns, key expiry, and outages.

Shared throttling state lets Java/Spring instances behave as a unified sender when calling Slack. When quota keys reflect actual limit scopes, permits and cooldowns are updated atomically, and notifications are rescheduled instead of blocking threads, the cluster can regulate traffic, honor `Retry-After`, and reduce the risk of triggering further rate limits during recovery.

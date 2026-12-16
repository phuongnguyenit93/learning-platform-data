# Persistent 429 errors due to nested retries or per-instance local limiters

## Why 429s persist even after adding retries

When Slack returns HTTP 429, the request has hit a rate limit within a specific scope. The application must honor the `Retry-After` header and delay the next send. If 429 errors persist after adding retry logic, the root cause usually lies in how multiple retry layers and rate limiters interact.

Two common design mistakes:

1. **Nested retries:** the HTTP client, Slack SDK, resilience wrapper, and delivery scheduler each retry independently. One business message generates far more HTTP requests than intended.
2. **Per-instance local limiters:** each JVM maintains its own local counters. When running multiple replicas, every pod assumes it still has remaining quota and sends concurrently, pushing total traffic over the limit.

Both mistakes frequently occur together. A single pod multiplies attempts via nested retries, while multiple pods multiply total throughput because limiters share no state.

With `SUPPORT_NOTIFICATION_SLACK`, you must define explicitly which single layer owns retries, which buckets are shared, and how every worker honors a unified cooldown after a 429.

~~~mermaid
flowchart TD
    A[Business delivery] --> B[Scheduler retry]
    B --> C[Slack SDK retry]
    C --> D[HTTP client retry]
    D --> E[Slack API]
    E -->|429 Retry-After| F[Cooldown]
    F --> B
    G[Pod A local limiter] --> E
    H[Pod B local limiter] --> E
    I[Pod C local limiter] --> E
    J[Shared distributed limiter] --> D
~~~

## Identify retry amplification

### Multiple retry layers multiply request volume

Suppose a delivery flows through three layers:

- The delivery scheduler allows up to 4 gateway invocations.
- The Slack SDK can attempt up to 3 tries per invocation.
- The HTTP transport can retry up to 2 tries per request.

If every layer retries independently, a single delivery can generate up to:

\[
4 \times 3 \times 2 = 24
\]

HTTP requests. This is the maximum attempt count when each number already includes the initial attempt. If configurations specify "retry count" instead of "total attempts," add 1 for the initial attempt before multiplying.

When 100 deliveries fail simultaneously, 2,400 HTTP requests can erupt from 100 send intents. Those extra requests trigger additional 429s, fueling further retries in a self-reinforcing amplification loop.

### Measure retry budgets accurately

Clearly separate:

- **Logical delivery:** one business intent to deliver a notification for an event/destination.
- **Gateway invocation:** one call from business/scheduler services into the adapter.
- **HTTP attempt:** one actual request sent across the network.
- **Retry count:** number of retries after the first attempt.

Never overload a single `attempt_count` column for all four concepts. Store logical delivery ID, gateway invocation ID, and attempt number so you can tell which layer originated each retry.

Example:

| Layer | Configuration | Meaning |
|---|---:|---|
| Delivery scheduler | 4 attempts | Up to 4 scheduled delivery executions |
| SDK | 3 attempts | Each SDK call may emit up to 3 HTTP requests |
| HTTP client | 2 attempts | Each SDK transport call may repeat twice |
| Theoretical total | 24 HTTP attempts | 4 × 3 × 2 for one logical delivery |

This is the worst-case amplification model; some libraries do not retry every error class or nest retries in this exact way. Inspect the exact configuration and behavior of your pinned Slack SDK, HTTP client, and resilience library versions.

### Symptoms in logs and metrics

Typical indicators:

- A single delivery ID produces multiple HTTP requests within seconds.
- SDK attempt counts disagree with scheduler attempt counts.
- One 429 response triggers multiple closely spaced retries.
- Outbound HTTP requests spike while Slack-accepted messages stagnate.
- Multiple pods simultaneously log 429s for the same workspace and method.
- Retries fire earlier than the `Retry-After` deadline.
- One pod thinks cooldown expired while another pod is still throttled.

Measure the amplification ratio:

\[
A = \frac{\text{Total HTTP attempts}}{\text{Logical deliveries}}
\]

When deliveries normally succeed on the first try, $A$ stays near 1. As retries occur, $A$ rises. If $A$ surges while accepted throughput stalls, investigate retry amplification before adding workers.

## Assign a single layer as retry owner

### Delivery scheduler retry fits asynchronous workloads

For outbox/queue-backed notifications, the delivery scheduler is usually the right retry owner because it can:

- Durably persist `next_attempt_at`.
- Apply error-specific retry budgets.
- Honor `Retry-After`.
- Share cooldowns across replicas.
- Record attempt history and `UNKNOWN` states.
- Route permanent failures to a DLQ.
- Survive restarts without sleeping worker threads.

When the scheduler owns retries, lower layers should execute exactly one HTTP attempt per gateway invocation. Disable or constrain automatic retries in the SDK, HTTP client, and resilience wrappers whenever they duplicate retries on the same error.

If an SDK mandates internal retries or provides a built-in rate limiter, understand its exact behavior and avoid wrapping a second retry loop around the same errors. You can let the SDK own retries only if it offers the required durability and multi-replica coordination; in multi-replica queue architectures, scheduler ownership is typically easier to observe and control.

### Never retry at every layer

Target responsibility split:

| Component | Responsibility | Policy |
|---|---|---|
| HTTP client | Connections, TLS, timeouts, and transport | Single attempt; never auto-retry 429 |
| Slack SDK adapter | Request serialization and response parsing | Never introduce a second retry loop |
| Delivery scheduler | Retry decisions, delays, and budgets | Single retry owner |
| Distributed limiter | Permit issuance and shared cooldowns | Does not send requests; only paces |
| Business service | Emits logical deliveries | Never retries HTTP directly |

Do not blindly toggle off every dependency retry setting without verifying library behavior. The goal is one authoritative policy governing attempt count and retry timing per logical delivery.

### Distinguish 429 retries from timeout retries

An HTTP client might automatically retry connection resets when request bytes were never sent or pooled connections went stale. For message-creating `POST` calls, a timeout after the request may have reached Slack is ambiguous: Slack may have created the message while the app lost the response.

Therefore, timeouts must not be lumped with 429 retries. When side effects are indeterminate, mark the delivery `UNKNOWN` and reconcile before re-sending. On HTTP 429, Slack explicitly stated the request was rate-limited and rejected; rescheduling after `Retry-After` per policy is safe.

## Understand Slack's rate-limit scopes

### Web API limits apply per method and workspace

The Slack Web API enforces rate limits per method within a workspace; exact tiers and thresholds depend on the method, app type, and current Slack policies. Never extrapolate one method's quota to another or enforce a single global requests/second cap across the entire Web API.

When returning HTTP 429, Slack provides a `Retry-After` header indicating how long to wait before retrying the limited scope. Treat this runtime signal as authoritative over static internal quota estimates.

For a method like `chat.postMessage`, bucket keys should reflect the actual app/installation and workspace. Example:

~~~text
slack:{app_id}:{workspace_id}:method:chat.postMessage
~~~

Never use workspace names instead of workspace IDs. Never use channel ID alone as the key for a workspace/method bucket.

### Per-channel message pacing is a separate layer

Slack publishes a general guideline of roughly one message per second posted to a channel. Treat this as a planning baseline; short bursts and real conditions may differ. Verify current Slack documentation and always handle 429 responses.

A dedicated channel bucket can use:

~~~text
slack:{app_id}:{workspace_id}:channel:{channel_id}:message-post
~~~

Channel limiters do not replace workspace/method limiters. A request proceeds only when both layers permit it. If the workspace/method quota is throttled, multiple channels feel the impact; if a single channel is hot, other channels in that workspace can still use their own capacity.

### Never mix transports

Incoming Webhooks, Web API message methods, file upload methods, and scheduled message methods have distinct contracts and rate limits. Never reuse a single bucket across unrelated transports.

For webhooks, routing and pacing should align with the contract of the webhook in use. For file uploads, requesting upload URLs, transferring bytes, and completing uploads are separate requests. Measure and pace by method/transport, and never use webhook URLs as log or metric keys.

## Why per-JVM limiters fail under horizontal scaling

### Every pod sees its own isolated world

Suppose a deployment runs 4 replicas, each maintaining an in-memory token bucket allowing 1 message/sec/channel.

If all 4 pods post to the same channel, aggregate throughput reaches 4 messages/sec. Each pod faithfully obeys its local limit, yet the system as a whole violates Slack's pacing.

The exact same breakdown hits cooldowns. Pod A gets a 429 and waits 30 seconds; Pod B has not seen a 429 and keeps sending; Pod C restarts and wipes its cooldown state; Pod D tracks a separate timer. Slack still sees aggregate traffic from the same app/workspace.

### Restarts wipe local state

In-memory limiters lose state whenever:

- Pods restart or roll during deployments.
- Autoscalers add new replicas.
- Worker processes crash.
- Another pod claims a delivery after lease expiration.
- Multiple microservices share one Slack installation.

You cannot rely on local process memory to enforce shared cooldowns or quotas across instances.

### Visualizing throughput multiplication by replica count

If each replica permits $r$ requests/sec and there are $N$ replicas, theoretical aggregate throughput reaches:

\[
R_{total} = N \times r
\]

For example, 6 pods each permitting 0.8 requests/sec to the same channel:

\[
R_{total} = 6 \times 0.8 = 4.8\text{ requests/sec}
\]

This vastly exceeds the ~1 message/sec channel baseline. Scaling up pod count to drain a backlog can therefore worsen 429 storms.

## Distributed limiter and shared cooldown architecture

### Maintain shared state

Store limiter state in Redis or use a central dispatcher. With Redis, all pods read/write the same bucket keys and observe unified cooldown deadlines.

At minimum, manage:

- Workspace/method buckets.
- Channel posting buckets.
- Cooldown deadlines updated from `Retry-After`.
- Token buckets or next-permit timestamps.
- TTLs to clean up idle keys.
- Policy version/metadata for observability.

Keys must isolate the exact app/workspace/method/channel scope. If multiple apps are installed in one workspace, do not conflate their quotas. If multiple services share one installation, they must share limiter state.

### Update cooldowns atomically via `max`

When any pod receives `Retry-After`, all pods must observe a cooldown at least as late as the new deadline. If one pod already recorded a later deadline, another pod must never overwrite it with an earlier one.

Rule:

\[
cooldown_{new} = \max(cooldown_{existing}, now + retryAfter)
\]

This operation must be atomic. Avoid non-atomic `GET` followed by `SET`, as concurrent pods will clobber each other's updates.

Condensed Redis Lua script example using Redis server time:

~~~lua
local t = redis.call('TIME')
local now_ms = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)
local retry_ms = tonumber(ARGV[1])
local candidate = now_ms + retry_ms
local current = tonumber(redis.call('GET', KEYS[1]) or '0')

if candidate > current then
  redis.call('SET', KEYS[1], candidate, 'PX', retry_ms)
  return candidate
end

return current
~~~

This snippet illustrates extending a cooldown; production implementations must also manage TTLs when `current` exceeds `candidate`, key expiry, `retry_ms` bounds, and policy keys. A complete Lua script can manage both cooldowns and permits atomically in one round trip.

Using Redis `TIME` or a centralized clock avoids clock skew across pods. Relying on each pod's local clock allows a lagging node to conclude cooldown expired early.

### Acquire permits across multiple buckets atomically

Before sending, a worker needs permits from:

1. The workspace/method bucket.
2. The channel/message-posting bucket.
3. Any additional transport or app-policy buckets defined by your architecture.

Acquiring permits via separate commands risks consuming a channel permit only to be denied by the workspace bucket. To prevent waste and races, evaluate and update all relevant buckets atomically inside a single Lua script or serialize permit grants via a central dispatcher.

Never block holding a permit while waiting long periods. If a bucket denies capacity, return the delivery to the scheduler with `next_attempt_at` rather than tying up worker threads.

### Behavior when Redis is unavailable

Define explicit fail-safe behavior:

- For non-critical notifications, pause/defer sends until shared limiter state recovers.
- For critical alerts, apply an approved fallback policy, but never let every pod fall back to full local production quota.
- Consider a singleton dispatcher or persistent control plane.
- Emit metrics and alerts whenever the distributed limiter is unavailable.
- Never silently degrade to uncoordinated local limiters mimicking full production capacity.

Fail-open risks burst 429s; fail-closed grows backlogs. Base the choice on alert criticality and document it in runbooks rather than relying on implicit fallbacks.

## Handle `Retry-After` accurately

### Parse headers and persist retry deadlines

On HTTP 429, parse `Retry-After` per Slack's contract. Slack typically returns delay in whole seconds. The adapter converts this into a deadline and records it in the shared bucket.

If the header is missing or malformed, apply a conservative fallback backoff per policy and flag the response anomaly; never retry immediately.

Never round down so retries fire early. Never substitute untrusted JSON body fields for the HTTP header.

### Never retry before the deadline

If Slack specifies `Retry-After: 30`, the scheduler must not retry after 2 seconds merely because a local exponential backoff step is shorter. Positive jitter may be added after the deadline to stagger waiting workers; never subtract from Slack's requested wait time.

Formula:

\[
nextAttemptAt = cooldownUntil + U(0, jitterWindow)
\]

Here `cooldownUntil` already honors `Retry-After`. Jitter only pushes attempts slightly later.

### Apply cooldowns to the right bucket

When a 429 targets a method/workspace bucket, update that bucket for all deliveries sharing that scope—never delay only the single delivery that happened to observe the 429. If the 429 stems from channel pacing, update the corresponding channel bucket per contract and observed evidence.

Do not freeze all workspaces or all Slack methods when a single bucket is limited. Conversely, do not defer only a single channel when the response indicates a workspace/method-wide throttle.

## Classify errors so config bugs never spark retry storms

| Outcome | Action |
|---|---|
| HTTP 429 with `Retry-After` | Extend shared cooldown; defer all matching-bucket requests |
| HTTP 5xx | Bounded retry with backoff and jitter; reconcile side effects if unclear |
| Timeout or connection reset | `UNKNOWN` if request may have reached Slack; reconcile before retry |
| HTTP 200, `ok=false`, `not_in_channel` | Fix membership or destination; do not keep retrying |
| HTTP 200, `ok=false`, `channel_not_found` | Fix channel config; do not retry same target |
| HTTP 200, `ok=false`, `invalid_blocks` | Fix payload; do not retry unchanged payload |
| `invalid_auth` or `token_revoked` | Halt deliveries for the installation; require reauthorization |
| `msg_too_long` | Truncate or split per policy; do not retry verbatim |
| Slack accepted, DB save failed | Record `UNKNOWN`/persistence failure evidence and reconcile |

HTTP 200 with `ok=false` is not HTTP 429. Never apply workspace-wide rate-limit cooldowns for payload or membership bugs. Never infinitely retry permanent failures.

## Java/Spring: retry owner and single-attempt adapter

### Represent rate-limit failures explicitly

~~~java
public record SlackRateLimitFailure(
    String appId,
    String workspaceId,
    String method,
    String channelId,
    Duration retryAfter,
    Instant retryNotBefore
) {}
~~~

Adapters should return structured failures rather than throwing generic `RuntimeException` wrappers containing raw responses. Never include tokens, `Authorization` headers, webhook URLs, or capability URLs in exception messages.

### Single-attempt HTTP adapter without internal retries

~~~java
public SlackApiResult postMessage(SlackMessage message) {
    ResponseEntity<String> response = restClient.post()
        .uri("/chat.postMessage")
        .body(message.toRequest())
        .retrieve()
        .onStatus(
            status -> status.value() == 429,
            (request, httpResponse) -> {
                Duration retryAfter = parseRetryAfter(
                    httpResponse.getHeaders().getFirst("Retry-After")
                );
                throw new SlackRateLimitedException(retryAfter);
            }
        )
        .toEntity(String.class);

    return parseSlackResponse(response);
}
~~~

This is a Spring `RestClient` skeleton; production adapters must configure tokens, timeouts, 4xx/5xx status handlers, and JSON parsing. Ensure the underlying HTTP client disables automatic retries for these requests. If using the Slack SDK, verify your pinned version's automatic retry/rate-limit behavior.

### Scheduler owns retry scheduling

~~~java
public void handleRateLimit(
        Delivery delivery,
        SlackRateLimitedException failure) {

    Instant retryAt = clock.instant().plus(failure.retryAfter());

    limiter.extendCooldown(
        delivery.appId(),
        delivery.workspaceId(),
        "chat.postMessage",
        retryAt
    );

    deliveryRepository.deferUntil(
        delivery.id(),
        retryAt,
        "SLACK_RATE_LIMITED"
    );
}
~~~

This condensed snippet uses an application `Clock` for illustration. In multi-instance deployments, let the shared limiter compute deadlines via centralized time/Redis `TIME` and return a normalized deadline. Every delivery sharing the bucket must observe the common deadline.

### Workers never sleep during cooldowns

~~~java
public void dispatch(Delivery delivery) {
    PermitResult permit = limiter.acquire(
        delivery.appId(),
        delivery.workspaceId(),
        delivery.channelId(),
        "chat.postMessage"
    );

    if (!permit.granted()) {
        deliveryRepository.deferUntil(
            delivery.id(),
            permit.nextAllowedAt(),
            "RATE_LIMIT_WAIT"
        );
        return;
    }

    try {
        SlackApiResult result = slackGateway.postMessage(delivery.message());
        resultHandler.record(delivery, result);
    } catch (SlackRateLimitedException ex) {
        retryHandler.handleRateLimit(delivery, ex);
    }
}
~~~

This skeleton omits claim leases, transaction boundaries, and exception mappings that production requires. Never call `Thread.sleep` waiting out `Retry-After`; store `next_attempt_at` so workers handle other deliveries while waiting.

## Sample retry and limiter configuration

An internal configuration can clearly designate the retry owner and limiter backend:

~~~yaml
slack:
  delivery:
    retry-owner: SCHEDULER
    max-attempts: 5
    base-backoff: 2s
    max-backoff: 5m
    jitter: true
  limiter:
    backend: REDIS
    fail-mode: PAUSE
    channel-pacing-enabled: true
    workspace-method-limits-enabled: true
  http:
    automatic-retries: false
~~~

These are sample properties, not mandatory defaults. `max-attempts`, `base-backoff`, and `max-backoff` should align with SLOs, notification tiers, and retry budgets. When using a Slack SDK with built-in retries, replace `automatic-retries` with the real SDK or adapter property; never assume one generic flag controls every library.

In multi-replica deployments, mode, rate factors, and cooldowns must be shared. Never let individual pods run with divergent limiter settings.

## Step-by-step diagnosis for persistent 429s

When 429s persist, diagnose in sequence:

1. **Identify scope:** workspace, app, method, channel, and transport of the 429 responses.
2. **Measure amplification:** compare logical deliveries against HTTP attempts, SDK invocations, and scheduler attempts.
3. **Check `Retry-After`:** verify retries never fire ahead of the deadline.
4. **Audit every retry layer:** HTTP client, Slack SDK, resilience library, service layer, and queue scheduler.
5. **Audit the limiter:** local memory vs. Redis/central dispatcher; verify all replicas use the exact same bucket key schema.
6. **Audit scale:** replica count, worker concurrency, and other services sharing the installation.
7. **Audit clocks:** check pod clocks and Redis synchronization; confirm no pod prematurely clears cooldowns.
8. **Check retry storms:** check whether many deliveries share identical `next_attempt_at` values and wake simultaneously.
9. **Verify error type:** confirm genuine 429s rather than HTTP 200 `ok=false` errors from scopes/channels/payloads.
10. **Throttle smoothly:** disable redundant retry layers, enforce shared cooldowns, and slowly drain backlogs.

Never increase worker count before inspecting the limiter. When the bottleneck is Slack quota, adding workers only increases concurrent requests and deepens 429 throttling.

## Essential metrics and logs

Track these metrics:

| Metric | Purpose |
|---|---|
| `slack_http_attempt_total` | Total actual HTTP requests sent to Slack |
| `slack_logical_delivery_total` | Number of business send intents |
| `slack_retry_total{owner,reason}` | Retry count by owning layer and reason |
| `slack_rate_limited_total{method,transport}` | HTTP 429 count |
| `slack_retry_after_seconds` | Wait durations requested by Slack |
| `slack_shared_cooldown_seconds` | Remaining bucket cooldown duration |
| `slack_limiter_denied_total{scope}` | Permit denials by channel/workspace bucket |
| `slack_delivery_queue_age_seconds` | Age of waiting deliveries |
| `slack_delivery_unknown_total` | Deliveries with indeterminate side effects |
| `slack_http_accepted_total` | Requests accepted by Slack |

Avoid putting workspace ID, channel ID, delivery ID, or message `ts` in metric labels when doing so creates high cardinality. Use controlled logs/traces for per-delivery lookups.

Logs should include:

- `delivery_id` and `attempt_id`.
- Normalized app/workspace context.
- Method and transport.
- Pod/instance ID.
- HTTP status and sanitized Slack error code.
- `Retry-After`, cooldown deadline, and `next_attempt_at`.
- Limiter backend and bucket scope.
- HTTP attempts per logical delivery.

Never log bot tokens, `Authorization` headers, webhook URLs, or `response_url`.

## Tests proving nested retries are eliminated

Use WireMock or MockWebServer to test without hitting live Slack:

| Scenario | Expected outcome |
|---|---|
| HTTP 429, `Retry-After: 30` | Scheduler defers at least 30s; adapter does not retry internally |
| HTTP client retry accidentally enabled | Test detects > 1 request per gateway invocation |
| SDK auto-retries 429 | Contract test catches extra HTTP attempts; reconfigure SDK or drop scheduler retries per architecture |
| 4 delivery workers on same bucket | All share the same cooldown deadline |
| 4 pods posting to same channel | Aggregate permits never exceed shared channel pacing |
| Pod A gets 429, Pod B does not | Pod B is still blocked by shared cooldown |
| Pod restarts mid-cooldown | Redis state persists; new pod does not send early |
| Concurrent Redis cooldown extensions | Newer deadline is `max(old, new)` |
| Missing or malformed `Retry-After` | Conservative fallback used; no immediate retry |
| HTTP 200 with `ok=false` | Does not trigger 429 cooldown |
| Timeout after server received request | Delivery becomes `UNKNOWN`; reconciled before retry |
| Many deliveries share deadline | Positive jitter staggers retries, never earlier than `Retry-After` |
| Redis unavailable | Enforces configured fail mode; never opens full-rate local limiters |
| Two services share one installation | Share bucket keys and quota |

### Test retry amplification

A crucial test counts HTTP requests per logical delivery:

1. Stub the server to return HTTP 429.
2. Invoke the scheduler/dispatcher once.
3. Assert the adapter issued exactly one HTTP request.
4. Assert the delivery is persisted as `RETRY_WAIT` with the proper deadline.
5. Advance the fake `Clock` past the deadline and trigger the scheduler.
6. Assert exactly one new attempt occurs.
7. Confirm neither SDK nor HTTP client fires extra unscheduled requests.

Avoid long `Thread.sleep` calls. Inject `Clock` and schedulers to control virtual time.

### Test the distributed limiter

Use a Redis Testcontainer or shared test Redis instance across multiple limiter clients:

1. Instantiate two limiter clients simulating two pods.
2. Acquire permits concurrently for the same bucket.
3. Assert total permits within the window never exceed quota.
4. Extend cooldown via client A.
5. Assert client B is denied until the deadline.
6. Restart one client and verify state persists.
7. Send two competing cooldown updates and assert the larger deadline wins.

In-memory fakes do not prove atomicity of Redis Lua scripts or transactions. Run real-Redis integration tests in CI to verify race and expiry behavior.

## Safe production rollout

When production is suffering persistent 429s, roll out fixes incrementally:

1. Capture baseline: pod count, attempts/delivery, 429 rate, `Retry-After`, and queue age.
2. Identify which retry layers multiply requests; enforce a single retry owner.
3. Enable the shared limiter/cooldown in staging and test with multiple clients.
4. Deploy the shared limiter before scaling workers; ensure all pods use identical key schemas.
5. Start with low concurrency and enable cooldown handling.
6. Monitor accepted rate, 429 rate, and amplification ratio.
7. Drain the backlog gradually with priority/fairness and `UNKNOWN` reconciliation.
8. Increase concurrency only after the shared limiter confirms headroom below quota.
9. Retain a kill-switch to pause dispatchers if 429s or duplicates resurge.

Never change Redis key schemas without a migration plan. If old and new pods write to separate namespaces during a rolling deployment, they split into two independent limiters and blow past quota. Use coordinated versioned key schemas or pause senders during schema transitions.

## Pre-release checklist

- [ ] Only one layer owns retries per logical delivery.
- [ ] HTTP client and Slack SDK do not duplicate scheduler retry loops.
- [ ] Total HTTP attempts are measured separately from logical deliveries.
- [ ] `Retry-After` is read from HTTP headers and never shortened.
- [ ] HTTP 429 is separated from HTTP 200 `ok=false`.
- [ ] Workspace/method limiters and channel pacing are scoped accurately.
- [ ] All replicas/services share distributed limiter state.
- [ ] Cooldown updates are atomic and retain the maximum deadline.
- [ ] Shared time source or Redis `TIME` prevents clock skew issues.
- [ ] Pod restarts do not wipe cooldowns.
- [ ] Redis outages follow an explicit fail mode; never fail-open per pod.
- [ ] Retries persist `next_attempt_at`; workers never sleep while waiting.
- [ ] Ambiguous timeouts transition to `UNKNOWN` and reconcile before retry.
- [ ] Retry budgets, DLQ, and positive jitter after `Retry-After` are configured.
- [ ] Metrics track amplification ratio, 429s, cooldowns, limiter denials, and queue age.
- [ ] Integration tests verify multiple limiter clients sharing Redis.
- [ ] Rollout/rollback plans cover shared key schemas and retry ownership.

## Conclusion

Persistent 429 errors are rarely fixed by increasing retry counts. Nested retries across the scheduler, Slack SDK, and HTTP client multiply requests per logical delivery, while per-JVM local limiters multiply aggregate traffic across replicas. Designate a single retry owner, keep adapters to a single HTTP attempt, honor `Retry-After`, and persist shared cooldowns per workspace/method bucket alongside separate channel-posting buckets. Back this with Redis or a central dispatcher using atomic updates, shared time, and explicit fail-safe policies. Measure logical deliveries separately from HTTP attempts, test across multiple instances, and roll out with a slow start so every pod honors a unified limit and retries stop amplifying rate limits.

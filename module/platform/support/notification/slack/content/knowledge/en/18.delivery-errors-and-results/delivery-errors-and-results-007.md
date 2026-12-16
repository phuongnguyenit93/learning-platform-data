# `ratelimited`, HTTP 429, and temporary Slack service errors

When a Java/Spring application sends notifications via the Slack Web API or Incoming Webhooks, Slack may reject requests because the application is sending too fast or is temporarily unable to process requests. Two groups of situations must be distinguished: **rate limiting** signals that the application must slow down and wait per Slack's instructions; **temporary service errors** indicate requests may have failed due to issues on Slack's side or in transit.

For the `SUPPORT_NOTIFICATION_SLACK` system, do not retry immediately upon receiving an error. Read the HTTP status, response body, and `Retry-After` header, determine the failure type, and then schedule retries via a queue/outbox. Proper handling complies with Slack limits, avoids retry storms, and reduces the risk of duplicate notifications.

## 1. Distinguishing rate limits from temporary service errors

Rate limiting is a service protection mechanism triggered when an application calls APIs faster than the enforced rate or quota. Temporary service errors usually occur when Slack or an intermediary component encounters a fault and may recover after a period of time.

| Error group | Common signals | Meaning | Handling approach |
| --- | --- | --- | --- |
| Rate limited | HTTP `429`, body may contain `ratelimited` | Slack asks the client to slow down and wait | Read `Retry-After`, defer requests within the limited scope |
| Temporary service error | HTTP `5xx`, e.g., `500`, `502`, `503`, `504` | Slack or gateway could not process the request | Bounded retry with exponential backoff and jitter |
| Network/timeout error | No response received, connection reset, or timeout | Unclear whether Slack received the request | Mark `UNKNOWN` if outcome is undetermined; assess duplicate risk |
| Configuration/permission error | `invalid_auth`, `token_revoked`, `missing_scope`, `channel_not_found` | Request cannot succeed until root cause is fixed | Do not auto-retry continuously; fix token, scope, or route |

HTTP `429` and the `ratelimited` error code often appear together in Slack Web API rate-limit responses. The HTTP status signals the request was throttled; the body provides the error code for recording and diagnostics. Do not confuse `ratelimited` with an HTTP status code: it is the error value inside the response body.

`5xx` errors are not rate limits. Do not rely on `Retry-After` as the sole mechanism for every service error; for `5xx`, applications normally need dedicated backoff unless the response provides explicit retry guidance required by the endpoint contract.

## 2. Understanding the scope of Slack rate limits

There is no single rate-limit number covering all Slack APIs. Limits can depend on the Web API method, workspace, app type, and message-posting action. For message-posting methods, there are also per-channel limits and overall workspace limits.

Therefore, do not design a single global counter for all Slack requests. Identify throttling buckets matching the operation being called:

| Request type | Throttling key to track |
| --- | --- |
| General Slack Web API | `teamId + apiMethod` |
| Message posting such as `chat.postMessage` | `teamId + apiMethod + channelId`, while also tracking workspace quotas if needed |
| Incoming Webhook | Webhook configuration/target channel and owning workspace |
| Multiple workspaces | Each workspace/installation maintains isolated rate-limit state |

These keys are an implementation model to isolate throttling streams; exact rate-limit boundaries remain defined by Slack per API. When receiving a 429, record workspace, method, channel if applicable, and `Retry-After` to adjust the exact bucket. Never let one throttled channel halt notifications across other workspaces.

For `chat.postMessage`, Slack publishes per-channel message rate-limit guidance and may enforce broader workspace-level limits. Use live rate-limit responses and documentation for the invoked method as the control source; never hard-code a single number as a guarantee for every workspace.

## 3. Reading HTTP 429 and the `Retry-After` header

When the Slack Web API returns HTTP `429 Too Many Requests`, the response may include a `Retry-After` header indicating how many seconds to wait before retrying. For example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json
```

The Web API body may be JSON with `ok: false` and `error: "ratelimited"`. For Incoming Webhooks, the body is plain text and the error content may differ from the Web API. Always read responses according to the delivery mechanism's contract.

If `Retry-After: 30`, do not resend requests for the throttled bucket before 30 seconds have elapsed. You can add small positive jitter so multiple workers do not wake up at the exact same instant:

\[
delay = retryAfter + random(0, extraJitter)
\]

Do not subtract jitter from `Retry-After`, do not cap it below `maxDelay`, and do not use a shorter backoff merely because the notification has an approaching deadline. If the wait time exceeds the notification's deadline, mark it expired or route to manual handling; never violate the wait time requested by Slack.

If a 429 response lacks `Retry-After` because a proxy or intermediary stripped the header, log the anomaly and use a conservative backoff fallback. Do not retry immediately. Also inspect the transport path/proxy to ensure headers are forwarded intact.

## 4. Distinguishing Web API and Incoming Webhook responses

The two delivery mechanisms have different response formats:

| Mechanism | Success | When throttled or errored |
| --- | --- | --- |
| Slack Web API | Usually JSON with `ok: true`; fields like `channel`, `ts` may appear | Read HTTP status, JSON `ok`/`error`, and `Retry-After` header |
| Incoming Webhooks | Usually HTTP `200` with text body `ok` | Read HTTP status, text body, and headers if present; do not parse body as Web API JSON |

For the Web API, do not treat HTTP 2xx as success if JSON returns `ok: false`. For Incoming Webhooks, treat only HTTP `200` with body `ok` as proof of success per the webhook contract. A 429 response must be classified before success-handling logic regardless of body shape.

If the Slack Java SDK version in use does not expose the `Retry-After` header on responses or exceptions, inspect that version's API or configure an HTTP transport/interceptor to capture status and headers. Never ignore the header simply because the current adapter only returns the body error code.

## 5. Storing delivery outcomes in an internal type

The orchestration layer should not depend directly on multiple HTTP client exception classes. The adapter can map responses into an internal structure containing status, error code, retry-after, and outcome kind:

```java
record SlackSendResult(
    int httpStatus,
    boolean apiOk,
    String errorCode,
    Duration retryAfter,
    String responseId
) {}

enum DeliveryFailureKind {
    ACCEPTED,
    RATE_LIMITED,
    TEMPORARY_SERVICE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN
}
```

The classifier should prioritize HTTP 429 and the `ratelimited` error code:

```java
DeliveryFailureKind classify(SlackSendResult result) {
    if (result.httpStatus() == 429
        || "ratelimited".equals(result.errorCode())) {
        return DeliveryFailureKind.RATE_LIMITED;
    }

    if (result.httpStatus() >= 500 && result.httpStatus() <= 599) {
        return DeliveryFailureKind.TEMPORARY_SERVICE_FAILURE;
    }

    if (result.httpStatus() >= 200 && result.httpStatus() < 300
        && result.apiOk()) {
        return DeliveryFailureKind.ACCEPTED;
    }

    if (result.httpStatus() >= 400 || !result.apiOk()) {
        return DeliveryFailureKind.PERMANENT_FAILURE;
    }

    return DeliveryFailureKind.UNKNOWN;
}
```

This is a minimal classification skeleton. In real applications, distinguish Web API success responses from Incoming Webhooks, since webhooks lack a JSON `apiOk` field. For timeouts or connection errors without a response, produce a dedicated `UNKNOWN` result instead of fabricating an HTTP status. Specific transient error codes can be added if a Slack endpoint defines them in its contract.

Never place access tokens, webhook URLs, or full payloads inside `errorCode` or `responseId`. Store only normalized error codes and safe response identifiers if provided by the API.

## 6. Scheduling retries by error group

Rate limits and temporary service errors require different retry schedules:

| Result | Handling schedule |
| --- | --- |
| HTTP 429 / `ratelimited` with `Retry-After` | Use `Retry-After` as the minimum wait; add positive jitter if needed |
| HTTP 429 missing header | Conservative backoff, emit missing-header metric, and inspect proxy/transport |
| HTTP 500/502/503/504 | Exponential backoff with full jitter and a cap |
| Network error before establishing connection | Bounded retry with backoff; confirm request was not sent if client proves it |
| Timeout after body was sent | Mark `UNKNOWN` if unclear whether Slack processed it; evaluate duplicate risk before retrying |
| Token/scope/channel/payload errors | Do not retry the same request; fix configuration or data first |

Example exponential backoff with full jitter for service errors:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

\[
delay_n = random(0, cap_n)
\]

If a request is rate-limited, `Retry-After` sets the minimum wait and takes precedence over the backoff formula. Do not combine the two policies in a way that sends earlier than the header allows. For 5xx, use bounded backoff to reduce load while Slack recovers.

## 7. Do not block threads waiting for retry

Do not call `Thread.sleep()` in controllers, transactions, or worker threads holding database resources to wait out `Retry-After`. Persist the next attempt timestamp and release the worker:

```sql
UPDATE notification_job
SET status = 'RETRY_WAIT',
    next_attempt_at = :retry_at,
    last_http_status = :http_status,
    last_error_code = :error_code,
    updated_at = clock_timestamp()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token;
```

Another worker may claim the job only when `next_attempt_at <= now()` and lease/state permit. Updates must verify claim ID or version so stale workers cannot overwrite newer worker state.

If multiple workers send to the same workspace or channel, store cooldowns in shared storage such as a database or Redis. When one worker receives a 429, other workers sharing that bucket must also know when sending is allowed again; if each worker keeps `Retry-After` only in local memory, remaining replicas may keep sending and prolong the rate limit.

## 8. Using shared cooldowns and proactive throttling

Retries react after Slack has already rejected a request. To reduce 429 responses, combine them with proactive throttling before sending.

A bucket can store:

| Field | Purpose |
| --- | --- |
| `bucket_key` | Workspace + API method + channel or appropriate rate-limit scope |
| `not_before` | Earliest timestamp allowed to send next after a 429 |
| `tokens` / `last_refill_at` | Token bucket state if using a proactive rate limiter |
| `updated_at` | Timestamp when cooldown was last updated |

When receiving a 429, atomically update `not_before = max(not_before, now + retryAfter)`. Every worker checks the cooldown before claiming or sending requests in that bucket. While `not_before` is in the future, workers defer jobs instead of sending and incurring further 429s.

Proactive rate limiters can use a token bucket or leaky bucket. Token buckets allow small bursts within capacity; leaky buckets emit requests at a steady rate. Choose configurations based on API behavior and notification SLAs. Never treat an application-side limiter as an exact replica of Slack's limits; live 429 responses remain the authoritative signal to obey.

For `CRITICAL` alerts, you can prioritize jobs in the queue, but you must never bypass a throttled bucket's `Retry-After`. Priority governs job ordering; it does not grant permission to violate rate limits.

## 9. Handling temporary service errors and circuit breakers

When Slack returns HTTP 5xx, retrying after an increasing delay makes sense. However, if all requests are failing, having every worker keep sending adds load to a degraded dependency.

A circuit breaker adds three states:

- `CLOSED`: requests are allowed through; error rates are monitored.
- `OPEN`: pause calling Slack for a period and route jobs to the retry queue.
- `HALF_OPEN`: allow a few probe requests; close the circuit on success or reopen on failure.

Circuit breakers and rate limiters solve two different problems. Rate limiters control request pace; circuit breakers shed load when a dependency exhibits sustained failures. For 429s, update cooldowns per `Retry-After` rather than relying solely on a circuit breaker. For consecutive 5xx responses, a circuit breaker can prevent retry storms while backoff continues managing individual jobs.

Never trip a circuit breaker for permanent configuration errors like `missing_scope` and then auto-retry a few seconds later. Flag configuration errors, notify operations, and recover only after the token, scope, or route is fixed.

## 10. Timeouts and duplicate send risk

HTTP 429 is an unambiguous signal that the request was rate-limited. Conversely, a timeout can occur after Slack already received and processed the request while the response never reached the application.

For `chat.postMessage`, retrying a timed-out request can produce a second message. Slack does not automatically deduplicate simply because a payload contains an application-assigned `eventId`. Therefore:

- Store a stable `eventId` for each notification job.
- Store attempt, send timestamp, channel, and `ts` upon receiving a successful response.
- On timeout after sending, mark `UNKNOWN` and reconcile per policy before retrying if duplicates carry high impact.
- If retries are acceptable, include an event ID or incident key in content to help spot duplicates.
- For `chat.update` on the same target message, retry the latest snapshot; do not resend an older snapshot if a newer version exists.

A transactional outbox ensures the intent to send survives process restarts, yet does not provide exactly-once delivery between the database and Slack. Design for at-least-once attempts or include a reconciliation step when outcomes are undetermined.

## 11. Adapter example reading status, body, and `Retry-After` with Spring WebClient

`exchangeToMono` lets the adapter inspect response headers and body before classifying. The following example illustrates capturing status, body, and headers from the Slack Web API:

```java
record SlackHttpResponse(
    int status,
    String body,
    String retryAfter
) {}

Mono<SlackHttpResponse> postMessage(String botToken, String payloadJson) {
    return webClient.post()
        .uri("https://slack.com/api/chat.postMessage")
        .headers(headers -> headers.setBearerAuth(botToken))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(payloadJson)
        .exchangeToMono(response -> response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(body -> new SlackHttpResponse(
                response.statusCode().value(),
                body,
                response.headers().asHttpHeaders()
                    .getFirst(HttpHeaders.RETRY_AFTER)
            ))
        );
}
```

After receiving the response, parse the Web API JSON for `ok` and `error`, while preserving HTTP status and `Retry-After`. When calling Incoming Webhooks, use the webhook URL as the POST target and read the plain-text body; do not apply Web API JSON parsing logic.

In production code, configure connection timeouts, response timeouts, connection pooling, and body size limits. Never log `botToken`, Authorization headers, or webhook URLs. If using the Slack Java SDK instead of raw WebClient, ensure the adapter still retrieves rate-limit headers from the HTTP response using APIs/transports compatible with your SDK version.

## 12. Worker retry scheduling decision example

The delivery layer can translate results into retry schedules without blocking threads:

```java
void handleRateLimit(
    NotificationJob job,
    Duration retryAfter,
    Instant now
) {
    Duration positiveJitter = Duration.ofMillis(
        ThreadLocalRandom.current().nextLong(0, 1001)
    );

    Instant retryAt = now.plus(retryAfter).plus(positiveJitter);

    if (!retryAt.plus(job.requestTimeout()).isBefore(job.deadlineAt())) {
        repository.markExpiredIfOwned(job, "RATE_LIMIT_DEADLINE_EXCEEDED");
        return;
    }

    repository.scheduleRetryIfOwned(
        job,
        retryAt,
        429,
        "ratelimited"
    );
    cooldownStore.extend(job.rateLimitBucket(), retryAt);
}
```

This example assumes `retryAfter` was parsed and validated from the header, `cooldownStore.extend` atomically updates `not_before` via max, and the repository verifies lease owner/fencing token. In real code, check for overflow, deadlines, and missing headers. If a job expires before Slack allows retrying, transition it to `EXPIRED` or manual handling; never send earlier.

## 13. Testing HTTP 429 and service errors

Tests should simulate status, body, and headers together, rather than checking only a single error code:

| Scenario | Simulated response | Expected outcome |
| --- | --- | --- |
| Web API rate limit | HTTP `429`, `Retry-After: 30`, JSON `error: ratelimited` | Record cooldown of at least 30 seconds; job moves to `RETRY_WAIT` |
| Webhook rate limit | HTTP `429`, plain-text error body | Do not parse as JSON; apply `Retry-After` if present |
| Missing header | HTTP `429`, no `Retry-After` | Apply conservative backoff fallback and emit metric |
| Invalid header | HTTP `429`, unparseable `Retry-After` | Do not retry immediately; log anomaly and use safe fallback |
| Slack service error | HTTP `503` | Backoff with jitter and bounded attempt count |
| Gateway timeout | HTTP `504` or client timeout | Treat as transient/undetermined depending on request evidence |
| Revoked token | Web API `ok: false`, `error: invalid_auth` or `token_revoked` | No continuous retries; report configuration failure |
| Missing scope | `missing_scope` | No retries until proper permissions are granted |
| Wrong channel | `channel_not_found` or `not_in_channel` | Fix route/membership |
| Multiple workers on same bucket | One worker receives 429 | Other workers on the same bucket honor shared cooldown |
| Timeout after `chat.postMessage` | No response received | Mark `UNKNOWN`, evaluate duplicate risk |

In unit tests, use a fixed `Clock` so `retryAt`, deadlines, and jitter remain deterministic. In integration tests, use a mock HTTP server returning 429/5xx to verify WebClient reads `Retry-After` properly. Use a real database or Testcontainers to test atomic cooldowns, leases, and multi-worker retry updates. Never spam requests to a production workspace to test rate limits.

## 14. Metrics and operations

Track these metrics by workspace, API method, and channel:

- Count of HTTP 429 responses and `ratelimited` error bodies.
- Distribution of `Retry-After` values and remaining cooldown duration.
- Count of requests deferred by proactive limiters before calling Slack.
- Count of 5xx responses by status and API method.
- Counts of `RETRY_WAIT`, `UNKNOWN`, `EXPIRED`, and `DEAD` jobs.
- Count of circuit breaker `OPEN`/`HALF_OPEN` transitions.
- Latency from notification creation to Slack acceptance.
- Count of timeouts with duplicate risk and reconciliation volume.

Logs should include `eventId`, `workspaceId`, `apiMethod`, `channelId` if applicable, HTTP status, error code, `Retry-After`, attempt, and `nextAttemptAt`. Never log bot tokens, webhook URLs, or sensitive content. If a workspace frequently hits 429s, review burstiness, worker concurrency, grouping/digests, and bucket keys before scaling worker count up.

## 15. Operational principles

- Treat HTTP 429 and `ratelimited` as rate-limit signals; distinguish them from 5xx service errors.
- Read and honor `Retry-After`; add only positive jitter, never sending earlier than Slack permits.
- Throttle at appropriate scopes such as workspace, API method, and channel; share state across replicas.
- Use exponential backoff and jitter for temporary service errors.
- Do not retry unfixed token, scope, route, or payload errors.
- Schedule retries via queue/outbox; never hold threads or database locks while waiting.
- Combine shared cooldowns, token/leaky buckets, and circuit breakers according to their roles.
- Treat timeouts as potentially undetermined outcomes; account for `chat.postMessage` duplicates.
- Monitor 429s, 5xxs, cooldowns, backlogs, and deadlines with actionable metrics.

`ratelimited` and HTTP 429 require the application to slow down, read `Retry-After`, and coordinate cooldowns across the appropriate scope. Temporary service errors require bounded backoff to avoid amplifying load. Combining proactive throttling, asynchronous retries, and undetermined-outcome tracking lets Java/Spring applications recover gracefully from rate limits and Slack outages without flooding channels or sending duplicates.

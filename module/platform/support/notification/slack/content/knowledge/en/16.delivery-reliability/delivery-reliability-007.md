# Coordinating HTTP Client, SDK, and Worker Retries to Avoid Multiplying Attempts

A Slack send call can pass through multiple layers: a worker pulls a job from an outbox, the Slack Java SDK builds the request, an HTTP client transmits it, and a proxy or service mesh may intervene on the connection. If each layer retries independently without knowing another layer is also retrying, a minor disruption can trigger a flood of requests. With `chat.postMessage`, it can also produce multiple identical messages because Slack does not provide a universal idempotency key to deduplicate all repeated sends automatically.

This lesson belongs to the **Delivery Reliability** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit; covering routing to channels or threads, token protection, rate-limit handling, retries, delivery failures, and testing. The focus here is coordinating retry policies across HTTP transport, SDK, workers, and intermediary infrastructure, distinguishing logical attempts from actual HTTP requests, and bounding both total duration and send counts.

After this lesson, you will be able to:

- Identify nested retries across HTTP clients, the Slack SDK, workers, and proxies.
- Estimate actual request counts when multiple layers retry together.
- Designate a single retry owner for each error type, especially HTTP 429.
- Configure `AsyncMethodsClient` for either SDK-managed retries or worker-scheduled retries.
- Distinguish safely retryable errors from ambiguous delivery outcomes.
- Set appropriate retry budgets, deadlines, timeouts, leases, and concurrency limits.
- Write tests proving the system does not multiply attempts or create unintended duplicate messages.

## 1. What problems do nested retries cause?

Suppose a worker sends an alert with `chat.postMessage`. The worker has a policy allowing up to three attempts. Inside each attempt, the HTTP client may also retry three times; the SDK in turn retries certain rate-limit responses. If each layer independently decides to retry, the number of requests reaching Slack can grow multiplicatively rather than additively.

As a simple example, if each layer makes up to three attempts for the same operation:

| Layer | Maximum attempts per layer |
|---|---:|
| Worker | 3 |
| SDK inside each worker call | 3 |
| HTTP client inside each SDK call | 3 |
| Total potential HTTP requests | 27 |

With $A_i$ as the maximum calls at layer $i$, the theoretical bound for nested retries is:

\[
N_{HTTP} \leq \prod_{i=1}^{k} A_i
\]

This is an illustrative bound when every layer can retry the same operation. The actual number depends on error types, retry conditions, and whether one layer propagates errors upward. Even so, having just two or three layers retrying independently can rapidly inflate request counts.

Nested retries introduce four risks:

- **Amplified load during outages:** multiple clients retrying add requests to Slack or network links right when load needs to drop.
- **Extended processing time:** workers can hold leases while the SDK and HTTP client wait through internal retries.
- **Duplicate messages:** an earlier request may have been processed by Slack, yet the calling layer misses the response and resends.
- **Poor observability:** the worker's `attempt_count` might read 1 while Slack has already received multiple HTTP requests.

Therefore, you cannot simply set `maxAttempts` on the worker and treat it as a global cap. You must know which layer retries which error type and what limits each layer enforces.

## 2. Distinguishing logical attempts from HTTP attempts

A **logical attempt** is one worker execution of a delivery job—for example, picking up an outbox row and invoking the Slack sender service. An **HTTP attempt** is an actual HTTP request transmitted over the network. A single logical attempt can generate multiple HTTP attempts if the SDK, HTTP client, or proxy retries on its own.

Track two separate metrics:

| Counter | Incremented when | Purpose |
|---|---|---|
| `delivery_attempt` | Worker starts a durable job execution | Cap processing attempts and decide dead-lettering |
| `http_attempt` | An actual HTTP request is sent | Measure load, diagnose hidden retries, and correlate rate limits |
| `sdk_rate_limit_retry` | SDK reschedules after HTTP 429 | Observe internal SDK retries |
| `proxy_retry` | Proxy/service mesh replays a request | Detect retries outside the application |

Do not merge these counters into a single `attempt_count`. The worker may not know exactly how many requests the SDK or proxy sent; use HTTP client, SDK, and infrastructure metrics to supplement visibility. If actual HTTP attempt counts cannot be captured, explicitly document that `delivery_attempt` counts worker dispatches only, not total requests to Slack.

A delivery can be traced through markers such as:

```text
event_id = INC-2026-0042
delivery_attempt = 2
sdk_rate_limit_retry = 1
http_attempt = 3
delivery_deadline = 2026-12-13T12:00:30Z
```

These numbers only illustrate observability. Do not include tokens, upload URLs, or sensitive content in logs to explain retries.

## 3. Assigning retry ownership to each layer

An operable policy clearly assigns which layer owns retries for each error type. One layer does not have to handle every single case; what matters is that the same failure is not replayed independently by multiple layers.

| Layer | Expected role | Recommended rule |
|---|---|---|
| HTTP client | Transmit requests and enforce timeouts | Disable automatic retries for `chat.postMessage`; do not replay POSTs with unknown outcomes |
| Slack Java SDK | Build requests, manage queues, and handle rate limits per config | Explicitly choose either SDK-managed 429 retries or handing 429 back to the worker |
| Worker/outbox | Durable retries across runs and restarts | Own long-term retry schedules, budgets, and dead-lettering; retry only safely classified errors |
| Proxy/service mesh | Route and protect connections | Disable transparent retries for Slack POSTs or bound strictly per verified policy |
| Circuit breaker | Stop calling when a dependency is failing | Open circuit to defer jobs; do not add an independent retry loop |

A typical configuration for alerting systems is:

- The HTTP client does not automatically retry message-send requests.
- Either the SDK or the worker is designated as the owner of HTTP 429, never both.
- The worker/outbox owns durable retries for known transient errors and dead-lettering.
- Timeouts or 5xx responses after sending `chat.postMessage` enter `UNKNOWN` for reconciliation when it cannot be proven the request never reached Slack.
- Proxies/service meshes do not automatically retry POSTs to Slack.

If using Incoming Webhooks instead of the Web API, the same principles apply. A webhook POST can also create a new message; retrying after a timeout can post a duplicate message.

## 4. HTTP client: controlling retries at the transport layer

The HTTP client handles connections, timeouts, body transmission, status reading, and propagating network errors. Many HTTP stacks have options to retry or issue follow-up requests for certain connection errors. Some proxies or service meshes also enforce independent retry policies.

For `chat.postMessage`, do not enable generic automatic retries for all POSTs. It is a side-effecting operation: Slack may have created the message before the connection dropped. If the HTTP client resends without a way to verify the first request, the channel can receive two messages.

Recommended practices:

- Set finite connect timeout, write timeout, and read/call timeout.
- Disable automatic retries on POST requests that create messages.
- Do not retry merely because the client received no response; first classify the error and check whether the request may already have been sent.
- Only retry at transport when the client has proof the request was never sent to the server, such as a DNS resolution failure or a connection failure before writing any request bytes.
- Never forward the bot token in the `Authorization` header to upload URLs or non-Slack API hosts.
- Emit metrics on actual request counts if the HTTP stack supports interceptors or event listeners.

For read APIs without side effects, such as certain GET calls, retrying connection errors or 5xx responses is usually safer. Even so, cap attempt counts and deadlines. Do not share the exact same retry policy between read GETs and message-creating POSTs.

If the SDK uses a preconfigured HTTP client, inspect the SDK version and actual HTTP transport configuration before adding a retry interceptor. Do not assume a retry configuration for Spring `RestClient`, WebClient, OkHttp, or a proxy behaves identically across every adapter.

## 5. Slack Java SDK and HTTP 429

`AsyncMethodsClient` maintains an internal queue and rate-limit tracking mechanism. Under default configuration, the async client can automatically reschedule retries when Slack returns HTTP 429, honoring the `Retry-After` header. This is useful when you want the SDK to throttle requests at the API layer.

The `rejectRateLimitedCalls` option changes this behavior. When `rejectRateLimitedCalls=true` is enabled, async calls do not wait for the SDK to retry 429s automatically by default; the future completes exceptionally so the application learns about the rate limit and handles it. The application can inspect the HTTP response and `Retry-After` from the SDK-wrapped exception.

Example configuration for SDK-owned 429 retries:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
// Keep rejectRateLimitedCalls at false (default).
AsyncMethodsClient methods = Slack.getInstance(config).methodsAsync(botToken);
```

In this mode, the worker calls the API and awaits the future until the SDK completes or fails. The worker must not catch a 429 that the SDK already handled internally and schedule another retry for the same request. The worker still needs to cap overall wait time, manage its lease, and handle terminal errors if the SDK cannot finish.

Example configuration for worker-owned 429 retries:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);
AsyncMethodsClient methods = Slack.getInstance(config).methodsAsync(botToken);
```

In this mode, the worker receives the rate-limit error, reads `Retry-After`, saves `next_attempt_at`, and ends the current execution. The worker does not sleep a thread to wait; it releases its lease and lets a later poll pick up the job when due. The HTTP client and proxy must still keep POST retries disabled so no extra retry layer is introduced.

These two modes are alternative coordination choices. Do not enable worker 429 retries while leaving the SDK to retry the same 429s without an explicitly designed combined budget. Exact behavior can depend on the Slack Java SDK version; verify your dependency's configuration and observe actual request counts in a test environment.

## 6. Worker/outbox as the owner of durable retries

The worker is suited to own long-term retries because it can persist retry timestamps in the database, survive restarts, and route failed jobs to dead-letter. Workers should never hold request threads or database transactions open merely to wait for a retry.

A delivery record can store:

```text
event_id: INC-2026-0042
destination_key: support-alert
status: RETRY
delivery_attempt: 2
next_attempt_at: 2026-12-13T12:00:30Z
last_error_category: RATE_LIMIT
last_http_status: 429
```

The worker claims a job in a short transaction, commits the claim, calls Slack outside the transaction, and updates the outcome in another transaction. For HTTP 429, set `next_attempt_at` from `Retry-After`. For configuration errors like `missing_scope` or `not_in_channel`, stop retrying and wait for permission fixes. For timeouts or 5xx responses with unclear outcomes, use `UNKNOWN` and reconcile before replaying.

Workers need limits on:

- Maximum logical dispatches for a delivery.
- Maximum lifetime of a delivery before dead-lettering or operational handling.
- Number of concurrently executing jobs.
- Batch size per poll.
- Number of in-flight requests to the same workspace and API method.

Worker limits do not replace SDK or HTTP client limits. They bound the durable work the application takes on; SDK/transport layers still need explicit settings to prevent hidden retries.

## 7. Classifying errors before deciding to retry

You cannot apply a single "retry on any exception" rule to every response. For message-creation operations, distinguish at least these groups:

| Outcome | Retryable? | Appropriate action |
|---|---|---|
| HTTP 429 with `Retry-After` | Yes, after Slack's specified duration | One chosen layer owns retry; save wait schedule or let SDK handle |
| Slack response `ok:true` with `ts` | No | Mark `SENT`, save channel and timestamp |
| HTTP 200 with `ok:false`, e.g., `missing_scope` | No until cause is fixed | Mark config/permission error, do not keep retrying |
| `not_in_channel` or `channel_not_found` | No until route/membership is fixed | Preserve target; ask admin to verify |
| `invalid_auth` or revoked token | No until secret is updated | Stop sending and fix auth config |
| DNS or connect error before request is sent | Usually retryable | Bounded retry with backoff since evidence shows request did not reach Slack |
| Read timeout after body was sent | Cannot conclude safely | Mark `UNKNOWN`, reconcile before resending |
| HTTP 5xx calling `chat.postMessage` | Outcome may be unknown | Mark `UNKNOWN` if unable to prove request was not processed |
| Malformed payload or content exceeding limits | No | Route to data failure/dead-letter, fix payload then replay with control |

The Slack Web API can return HTTP 200 with `ok:false`. That is a valid HTTP-level response representing a business-level failure. Do not let an HTTP client retry policy mistake `ok:false` for a network error.

HTTP 429 is a rate-limit response with `Retry-After`. Honor this duration. If the header cannot be read, use a conservative fallback wait and cap attempts; do not retry immediately.

## 8. Building retry budgets and deadlines

A retry budget caps the total resources allowed to complete a delivery. It is not just attempt count. A job might be dispatched only once while the SDK waits in a rate-limit queue for too long; conversely, many rapid attempts can create high load.

Clearly define:

- `max_delivery_attempts`: maximum worker dispatches.
- `max_delivery_age`: maximum time from event creation until completion or dead-lettering.
- `max_sdk_wait`: maximum time the worker allows a future to stay in the SDK queue.
- `connect_timeout`, `write_timeout`, `read_timeout`: transport time limits.
- `lease_duration`: time a worker owns a job before renewal is needed or another worker can reclaim it.
- `max_concurrency`: maximum active concurrent calls.

Illustrative policy parameters:

| Parameter | Example value | Meaning |
|---|---:|---|
| `max_delivery_attempts` | 6 | Up to six worker dispatches |
| `max_delivery_age` | 20 minutes | After this deadline, escalate to operational handling |
| `connect_timeout` | 3 seconds | Limit on establishing connection |
| `call_timeout` | 15 seconds | Limit on one transport call excluding queue time |
| `lease_duration` | 30 seconds | Worker must finish or renew before lease expires |
| `max_concurrency` | 10 | Up to ten requests actively processing at once |

These are illustrative numbers, not defaults for every system. If the SDK can hold a future in a queue waiting for `Retry-After`, `max_sdk_wait` and `lease_duration` must account for queue time, not just HTTP time. A worker cannot let its lease expire while the SDK might still send the request; another worker could claim the same job and create a duplicate message.

When the SDK retries 429s automatically, there are two ways to manage leases:

1. Set the lease longer than the configured maximum wait and periodically renew the lease while the future is pending.
2. If you prefer not to hold leases while the SDK waits, set `rejectRateLimitedCalls=true` so the SDK returns 429 to the worker; the worker saves `next_attempt_at`, releases the lease, and processes later.

Do not set a lease shorter than timeout/queue deadlines without a heartbeat mechanism. Do not hold leases indefinitely while Slack is rate-limiting.

## 9. Backoff, jitter, and `Retry-After`

For transient errors that the application is allowed to retry, exponential backoff increases the spacing between attempts. Full jitter prevents multiple workers from waking up and sending at the exact same instant.

Example:

\[
delay_n = U(0, \min(cap, base \times 2^{n-1}))
\]

Where $U(0, x)$ is a uniformly distributed random value between 0 and $x$, `base` is the initial wait, `cap` is the maximum ceiling, and $n$ is the retry count.

For HTTP 429, `Retry-After` is the minimum floor. Positive jitter can be added on top of Slack's requested duration:

\[
delay_{429} = retryAfter + U(0, jitterWindow)
\]

Do not apply full jitter starting from 0 to a 429 if the result could be shorter than `Retry-After`. For example, if Slack asks to wait 30 seconds, the worker must not retry after 5 seconds simply because its backoff formula rolled 5 seconds.

Example wait calculation utility for workers:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelayPolicy {
    private RetryDelayPolicy() {}

    public static Duration forTransientFailure(
            int retryNumber,
            Duration base,
            Duration cap) {
        int exponent = Math.min(Math.max(retryNumber - 1, 0), 20);
        long multiplier = 1L << exponent;
        long upperBound;
        try {
            upperBound = Math.min(cap.toMillis(),
                    Math.multiplyExact(base.toMillis(), multiplier));
        } catch (ArithmeticException overflow) {
            upperBound = cap.toMillis();
        }
        long delay = ThreadLocalRandom.current().nextLong(
                Math.max(1L, upperBound + 1L));
        return Duration.ofMillis(delay);
    }

    public static Duration afterRateLimit(
            Duration retryAfter,
            Duration jitterWindow) {
        long extra = ThreadLocalRandom.current().nextLong(
                Math.max(1L, jitterWindow.toMillis() + 1L));
        return retryAfter.plusMillis(extra);
    }
}
```

This is an illustrative example; production code should guard against negative values, configuration overflows, and header parsing issues. `Retry-After` typically represents seconds. If the header is missing or invalid, log that condition and apply a conservative policy-defined fallback.

## 10. Choosing between two HTTP 429 handling modes

The following two modes prevent both the worker and the SDK from retrying the same 429 response:

### Mode A: SDK manages 429

- Use `AsyncMethodsClient` with `rejectRateLimitedCalls=false`.
- The SDK uses its internal queue and rate-limit logic to reschedule requests.
- The worker treats one SDK call as one logical dispatch and awaits the future.
- The worker renews its lease or sets a sufficiently long deadline so another worker does not claim the job while the SDK waits.
- The worker does not schedule a separate retry job for the same 429 the SDK is already handling.
- If the future ultimately fails or exceeds the deadline, classify the outcome and handle per operational policy.

This mode fits when you want the SDK to throttle requests and workers can manage a pending future within bounded time.

### Mode B: Worker manages 429

- Enable `rejectRateLimitedCalls=true` on `SlackConfig` before creating the client.
- The SDK returns the rate-limit error to the application rather than holding the request for default retries.
- The worker unwraps the exception, reads HTTP status 429 and the `Retry-After` header.
- The worker persists `status=RETRY` along with `next_attempt_at`, releases the lease, and finishes the current dispatch.
- A poller later claims the job when due.

This mode fits transactional outboxes that require durable retry schedules and do not want to hold worker leases across long waits.

Do not combine both modes for the same request without an explicit aggregate budget. If the SDK is configured to retry 429s automatically, do not add a worker retry layer for the very 429s handled by the SDK. If the worker owns 429s, do not let the HTTP client or proxy retry POSTs underneath.

## 11. Example worker scheduling retries instead of sleeping threads

When a worker gets a rate-limit outcome, persist the retry timestamp in the database instead of calling `Thread.sleep`. This frees the thread, allows the worker to process other jobs, and preserves retry schedules across restarts.

Java pseudo-code example:

```java
public void process(ClaimedDelivery delivery) {
    SlackSendOutcome outcome = slackGateway.send(delivery.command());

    switch (outcome.kind()) {
        case SENT -> outbox.markSent(
                delivery.id(), delivery.lockToken(),
                outcome.channelId(), outcome.messageTs());

        case RATE_LIMITED -> {
            Duration delay = retryDelayPolicy.afterRateLimit(
                    outcome.retryAfter(), Duration.ofSeconds(2));
            outbox.scheduleRetry(
                    delivery.id(), delivery.lockToken(),
                    clock.instant().plus(delay), "RATE_LIMITED");
        }

        case PERMANENT_FAILURE -> outbox.markDead(
                delivery.id(), delivery.lockToken(), outcome.errorCode());

        case UNKNOWN -> outbox.markUnknown(
                delivery.id(), delivery.lockToken(), outcome.diagnosticCode());
    }
}
```

`ClaimedDelivery`, `SlackSendOutcome`, `outbox`, and `clock` are illustrative interfaces/domain models. `scheduleRetry` must conditionally update the row by `lockToken`, clear the active lease, and save `next_attempt_at` in a short transaction. Never hold a database transaction open while calling Slack or computing wait durations.

If using SDK-managed 429 retries, `slackGateway.send` only returns `SENT`, terminal failure, or unknown once the future settles; it does not emit `RATE_LIMITED` for each internal 429. If the worker owns 429s, the gateway translates 429 responses into `RATE_LIMITED` and surfaces `Retry-After`.

## 12. Proxies, service meshes, and out-of-process retries

Retries can also happen outside the Java process. Service meshes, API gateways, or egress proxies are sometimes configured to replay requests when upstream returns 5xx, connection reset, or timeout. If the worker already retries and the proxy also retries, actual requests will exceed `max_delivery_attempts`.

For Slack `chat.postMessage` and Incoming Webhook POSTs:

- Disable automatic retries on routes/proxies unless it can be proven the request was never transmitted to Slack.
- Do not use one blanket retry policy across all HTTP methods; configure by host, path, and method where infrastructure supports it.
- If retries are desired for read-only GETs, separate their policy from message-creating POSTs.
- Record a request ID or trace ID at each hop if supported, without logging tokens or full bodies.
- Verify service mesh configurations during deployment; application settings do not disable proxy retries.

Do not assume a proxy can safely determine that a POST request was never processed by Slack just because it received no response. A connection reset after sending a request can happen after Slack already received and processed the body.

## 13. Timeouts, leases, and `UNKNOWN` state

An HTTP-level timeout does not mean the request never reached Slack. For `chat.postMessage`, if the client started sending the body or does not know whether the request reached the server, the outcome must be treated as unknown.

A sequence that can occur:

1. Worker claims the outbox row and begins sending.
2. HTTP client sends the request to Slack.
3. Slack creates the message.
4. Response is lost or arrives after the client times out.
5. Worker sees only a timeout, without `ts`.
6. If the worker retries immediately, Slack may create a second message.

When this happens:

- Set status to `UNKNOWN`; do not move straight to `RETRY`.
- Retain `event_id`, destination key, dispatch timestamp, and trace info for reconciliation.
- Check message history or metadata if the app has appropriate scopes and permissions.
- If the message is found, save `channel` and `ts`, and transition to `SENT`.
- If the message is proven not created, transition to `RETRY` within budget.
- If unable to verify, escalate to an operator or apply an approved business policy.

Leases must be renewed while a request is still running. If a lease expires, another worker can claim the same row while the first worker is still waiting on the SDK or HTTP client. Use a heartbeat tied to `lock_token` or configure queue/timeout limits shorter than the lease. When an old claim token is no longer valid, the stale worker must not update rows now owned by a new worker.

## 14. Circuit breakers and concurrency limits

Retries are not the answer for every Slack outage. If many requests repeatedly return 5xx or connection failures, a circuit breaker can pause new calls and let workers reschedule later. While the circuit is open, do not run a tight retry loop inside the circuit breaker; jobs should return to waiting with controlled next attempt times.

Bulkheads or concurrency limits prevent a failing workspace from exhausting all threads and connection pools. You can cap active calls per workspace or destination alongside outbox batch size. These limits must align with `AsyncMethodsClient`'s internal queue.

Slack rate limits can depend on API method and workspace. Do not assume one global concurrency cap fits all methods. If multiple request types share a client, monitor metrics per method and tune workers to avoid bursts exceeding limits.

## 15. Observing total attempts across all layers

To detect whether retries are multiplying, monitor these metrics:

| Metric | Appropriate source | Operational question |
|---|---|---|
| Worker dispatch count | Outbox/worker | How many times was one delivery processed? |
| HTTP request count | HTTP client metrics or egress telemetry | How many requests did Slack actually receive from the app? |
| SDK 429 handling count | SDK metrics/sanitized logs | How many times did the SDK internally defer or retry? |
| Proxy retry count | Service mesh/gateway metrics | Is an infrastructure layer replaying requests? |
| Total delivery duration | Outbox timestamps | How long does an event take from commit to outcome? |
| Age of `UNKNOWN` | Outbox | Are ambiguous delivery outcomes being neglected? |
| Duplicate message rate | Reconciliation/audit | Are post-timeout retries creating duplicates? |

Logs should carry `event_id`, delivery ID, destination key, worker attempt, and error category. Do not log bot tokens, webhook URLs, payloads with customer data, or upload URLs. Use low-cardinality metric labels such as destination, API method, and error category; specific event IDs belong in logs or traces.

If `delivery_attempt` is low while HTTP request counts are high, investigate the SDK, HTTP client, and proxy. If processing durations are unusually long without high request counts, inspect the SDK queue, `Retry-After`, lease heartbeats, and deadlines.

## 16. Testing retry coordination

Tests should verify not just whether the worker retries, but that layers do not duplicate retry responsibilities.

Scenarios to test:

1. HTTP 200 with `ok:true`: only one logical send and one `SENT` outcome.
2. HTTP 200 with `ok:false` such as `missing_scope`: request is not replayed.
3. HTTP 429 in SDK-owned retry mode: SDK throttles the request, worker does not schedule an extra retry job for the same internal 429.
4. HTTP 429 in worker-owned retry mode: SDK rejects rate limits, worker saves `Retry-After`, releases lease, and only dispatches again when due.
5. HTTP client hits a connect failure before sending the body: retries strictly per defined policy and limits.
6. Read timeout after sending the body: transitions to `UNKNOWN`, does not retry immediately.
7. HTTP 5xx from `chat.postMessage`: reconciles per policy.
8. Proxy retries disabled for Slack POSTs; HTTP request counts stay within expected budget.
9. Worker lease expires while future is pending: heartbeat or timeout prevents another worker from sending the same delivery.
10. Total elapsed time exceeds `max_delivery_age`: moves to operational/dead-letter state, does not retry indefinitely.
11. 429 retry does not happen before `Retry-After`.
12. `delivery_attempt` and `http_attempt` are recorded separately and not conflated.

Use a mock HTTP server to generate 429 responses with `Retry-After`, 5xx responses, timeouts, and connection resets. Use test configurations of the Slack Java SDK to verify both `rejectRateLimitedCalls=false` and `true`. Never trigger rate-limit storms on a production workspace to test retries.

## 17. Complete policy example for a support system

A worker picks up an `INCIDENT_UPDATED` event from the transactional outbox. Upon claiming the job, the worker increments `delivery_attempt`, acquires a lease, and calls `AsyncMethodsClient.chatPostMessage`.

The system chooses worker-owned HTTP 429 handling by setting `rejectRateLimitedCalls=true`. The HTTP client and proxy have POST retries disabled. If Slack returns 429, the SDK completes the future exceptionally; the gateway unwraps `MethodsCompletionException`, reads `SlackApiException`, extracts status 429 and `Retry-After`, and returns `RATE_LIMITED`. The worker saves `next_attempt_at` and releases the lease. No thread sleeps while waiting.

If Slack returns HTTP 200 with `ok:false` due to `not_in_channel`, the worker moves the delivery to a state awaiting a membership fix. If the HTTP client times out after sending the request, the worker marks `UNKNOWN`; reconciliation searches the conversation for a message with `event_id` if read permissions exist. If found, it saves `ts` and marks `SENT`; if unverifiable, it escalates to an operator rather than resending immediately.

The worker enforces a cap of six dispatches over at most twenty minutes. These numbers are configured by alert priority. When the budget is exhausted, the delivery moves to `DEAD` or a manual handling queue. Metrics track worker dispatches, HTTP requests, 429 counts, and `UNKNOWN` age. Because each layer has one clear responsibility, retries never multiply silently and operators can explain why any message was resent.

## References

- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Java: CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Spring Framework: HTTP clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

## Conclusion

Retries across the HTTP client, Slack SDK, worker, and proxy can multiply request counts exponentially if each layer independently replays the same operation. Distinguish logical attempts from HTTP requests, assign one owner per error type, and disable hidden POST retries at transport/proxy layers. For HTTP 429, explicitly choose either SDK-managed handling or worker-persisted `Retry-After` scheduling; never let both retry together. For timeouts or 5xx responses after sending `chat.postMessage`, use `UNKNOWN` and reconcile before replaying. Retry budgets, deadlines, leases, concurrency limits, and metrics must cover the entire path so delivery remains reliable without creating unintended load or duplicate messages.

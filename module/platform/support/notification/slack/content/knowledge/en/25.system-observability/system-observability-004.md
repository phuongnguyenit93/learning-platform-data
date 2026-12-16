# Tracking 429, Retry-After, Retries, Dead-Letter, and Quota Usage

When Slack returns HTTP 429, the application has hit the rate limit of the corresponding API method or limit scope. If the worker keeps calling immediately, the system generates additional rejected requests, inflates the backlog, and masks real errors. If retries are managed by sleeping in a thread, workers also get pinned while waiting. Rate limits should be observed as an operational signal, retry timestamps persisted durably, transient errors separated from non-recoverable errors, and quota usage tracked per tenant/workspace.

With SUPPORT_NOTIFICATION_SLACK on Java/Spring, each send attempt should produce observability data including tenant/installation, API method, destination, HTTP status, Slack error code, attempt, wait duration, and final outcome. Upon receiving 429, read the Retry-After header and do not call again before the time Slack permits. When the retry budget is exhausted or an error cannot self-recover, move the delivery to dead-letter with a clear reason so operators can investigate and perform controlled replays.

## 1. Distinguishing Slack rate limits from internal quotas

These two limits have different origins and handling strategies:

| Type | Who enforces it? | Example | Application response |
|---|---|---|---|
| Slack rate limit | Slack | Method limited to a number of requests within a time window | Respect HTTP 429 and Retry-After |
| Channel/message pacing | Slack | Sending too fast to a single conversation | Throttle by destination and method |
| Tenant quota | Your product | Tenant allowed up to a maximum number of notifications per plan policy | Throttle or reject per product contract |
| Worker capacity | Your infrastructure | Maximum concurrent deliveries or queue depth | Backpressure, fairness, and worker scaling |
| Retry budget | Delivery system | Allowed attempt count or total retry duration | Stop retrying and transition to dead-letter/expired |

Do not hardcode a single fixed number for all Slack API methods. Rate limits can vary by method, app type, workspace, and Slack policy at the time of the call. Rely on actual responses and current Slack documentation. Specifically, HTTP 429 is a response from Slack; TENANT_QUOTA_EXCEEDED is an application decision. The two cases need separate error codes, metrics, and dashboards.

A tenant exceeding its internal quota does not mean Slack returned 429. Conversely, Slack can rate-limit an installation even when the tenant has not hit its product quota. Separating the two layers helps operations know whether to adjust customer settings or throttle requests to Slack.

## 2. Reading responses properly when Slack rate-limits

For the Web API, check both HTTP status and response body. Some Web API errors return HTTP 200 with JSON containing ok: false; rate limits are typically indicated by HTTP 429. Do not rely solely on exceptions or only on checking the ok field.

When receiving HTTP 429:

1. Record the method and installation/workspace being called.
2. Read the Retry-After header; the value is the number of seconds to wait before retrying.
3. Compute the earliest retry timestamp from the current time plus those seconds.
4. Persist the retry schedule to the database/queue instead of putting the worker thread to sleep.
5. Do not issue new requests for the same limited scope before that timestamp.
6. Still allow workers to process independent deliveries if they belong to a different bucket and do not violate its limits.

Response example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"ok": false, "error": "rate_limited"}
~~~

In the example, 30 is the minimum number of seconds to wait. Do not interpret this as 30 milliseconds, do not ignore the header because internal exponential backoff is shorter, and do not retry immediately just because a worker restarted.

If the header is missing or unparseable, apply a bounded fallback backoff and record the anomaly. Do not guess an exact Retry-After value when the response does not provide one. If the API client/SDK does not expose headers directly, add an HTTP instrumentation layer or adapter to extract status and headers from the raw response.

### Web API and Incoming Webhook

The Web API typically returns JSON with error codes such as rate_limited or ok: false. Incoming Webhooks have a different response contract; check HTTP status and body per endpoint. Keep transport-specific parsers inside the adapter, then normalize the result into an internal delivery model:

~~~java
public record SlackCallResult(
    int httpStatus,
    boolean accepted,
    String errorCode,
    Integer retryAfterSeconds,
    String requestId
) {}
~~~

Do not assume Incoming Webhooks return the same JSON schema as the Web API. Normalize responses in the adapter layer so the retry engine does not need to know transport details.

## 3. Building an observable retry policy

A retry policy needs to combine error type, attempt count, useful deadline, backoff, and guidance from Slack. Not every error is retryable:

| Result | Retry? | Action |
|---|---|---|
| HTTP 429 with Retry-After | Yes, after allowed time | Schedule next attempt and update rate-limit bucket |
| HTTP 429 without header | Bounded retry with fallback backoff | Record header missing/invalid metric |
| HTTP 5xx | Bounded retry | Exponential backoff with jitter |
| Connection error before sending request | Can retry | Confirm request never left client if transport provides sufficient evidence |
| Timeout after sending request | Possibly UNKNOWN | Do not assume Slack did not create the message; apply idempotency/reconciliation |
| HTTP 400, invalid_blocks, invalid_arguments | Do not retry stale payload | Fix payload or parameters |
| missing_scope, invalid_auth, token_revoked | Do not retry repeatedly | Update permissions or credentials |
| channel_not_found, not_in_channel | Do not retry repeatedly | Fix destination or membership |
| Tenant quota exceeded | Per internal policy | Throttle/reject with dedicated error code |

Backoff for transient errors can use exponential delay with jitter:

~~~text
backoff = min(base_delay * 2^(attempt - 1), max_backoff)
retry_at = max(now + backoff_with_jitter, now + retry_after)
~~~

With HTTP 429, Retry-After is the minimum wait duration. You can add jitter after the minimum threshold so multiple workers do not wake up and send simultaneously; do not subtract jitter in a way that causes requests to run earlier than Slack instructed.

Bound retries by both attempt count and useful time:

- max_attempts prevents a delivery from retrying infinitely.
- useful_until or a delivery deadline prevents sending stale alerts.
- max_backoff prevents internal wait times from growing unbounded.
- Per-tenant retry budgets prevent one tenant from causing a retry storm.

If retry_at plus request budget exceeds useful_until, do not schedule a new send. If the previous attempt was clearly rejected by Slack, mark it EXPIRED or the appropriate state. If the previous attempt timed out and Slack may have received it, keep UNKNOWN/UNKNOWN_EXPIRED for reconciliation rather than concluding it was definitely not sent.

## 4. Persisting retry schedules instead of sleeping

Do not call Thread.sleep(retryAfter * 1000) inside a delivery worker. That ties up threads, cuts throughput, and loses wait schedules on restart. Instead, persist next_attempt_at alongside the RETRY_WAIT state.

Data structure example:

~~~sql
ALTER TABLE slack_notification_outbox
    ADD COLUMN next_attempt_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN last_http_status INTEGER,
    ADD COLUMN last_error_code VARCHAR(100),
    ADD COLUMN last_retry_after_seconds INTEGER,
    ADD COLUMN dead_letter_reason VARCHAR(200);
~~~

When Slack returns 429, update the record in a short transaction:

~~~sql
UPDATE slack_notification_outbox
SET status = 'RETRY_WAIT',
    attempts = attempts + 1,
    last_http_status = 429,
    last_error_code = 'rate_limited',
    last_retry_after_seconds = :retry_after,
    next_attempt_at = :retry_at
WHERE tenant_id = :tenant_id
  AND notification_id = :notification_id
  AND status = 'IN_FLIGHT';
~~~

Workers only claim deliveries that are due:

~~~sql
SELECT tenant_id, notification_id
FROM slack_notification_outbox
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY next_attempt_at, created_at
FOR UPDATE SKIP LOCKED;
~~~

Locking syntax depends on the database. Proper transactions/leases are needed so multiple workers do not claim the same record. Commit the transaction before the network call; do not hold row locks while calling Slack. After claiming, verify that the installation is still active, the destination is still valid, the deadline has not passed, and the rate-limit bucket is open.

If retry schedules are stored in a delayed queue instead of a database, the message queue must support durable delivery and redelivery. Regardless of the mechanism, the source of truth for delivery state must remain consistent so worker restarts do not lose Retry-After.

## 5. Tracking rate limits at the right scope

Avoid a global flag like slackRateLimited = true that halts all tenants when one workspace receives 429. Throttling scope should reflect the scope Slack applies to the method/request.

A coordination key can typically start from:

~~~text
slack-rate-limit:{installation_id}:{api_method}:{destination_id}
~~~

Adjust key components based on the method and actual policy:

- For workspace/installation and method limits, the bucket needs the installation or workspace plus the method.
- If a method has per-channel limits, include the destination/channel key.
- If there are app-level limits, maintain a separate app-level bucket.
- Do not use tenant_id as a complete substitute for installation when one tenant has multiple workspaces.
- Do not put high-cardinality channel IDs or tenant IDs as uncontrolled metric labels; use those keys in storage/locks, while metrics aggregate by group.

For example, workspace A receives 429 for chat.postMessage while workspace B can still send. Workers should keep A's jobs in RETRY_WAIT and continue processing B's jobs if B's bucket is open. If every request shares a single semaphore or global sleep, one problematic workspace creates a noisy-neighbor effect for the entire system.

### Fair scheduling across tenants

To prevent one tenant with a large backlog from monopolizing batches:

- Pick a maximum number of jobs per tenant in each poll cycle.
- Use a weighted fair queue or round-robin across tenants.
- Limit concurrent deliveries per installation.
- Prioritize jobs still within their useful window and with appropriate severity.
- Separate queues/buckets for throttled tenants from tenants with available quota.
- Monitor oldest job age and backlog ratio per tenant.

If a tenant quota is exceeded, return an internal throttled status or coalesce notifications per policy. Do not turn an internal decision into a fake Slack 429.

## 6. Measuring quota usage

Observing rate limits is not just counting 429 responses. You need to know request usage, growth rate, limited scopes, and the resulting backlog.

Suggested metrics:

| Metric | Type | Meaning |
|---|---|---|
| slack_api_requests_total | Counter | Requests by method and outcome |
| slack_api_rate_limited_total | Counter | Times Slack returned HTTP 429 |
| slack_retry_scheduled_total | Counter | Deliveries scheduled for retry |
| slack_retry_delay_seconds | Histogram | Distribution of retry wait durations |
| slack_retry_attempts | Histogram | Attempts before completion |
| slack_outbox_pending | Gauge | Waiting deliveries count |
| slack_outbox_oldest_age_seconds | Gauge | Age of the oldest waiting delivery |
| slack_dead_letter_total | Counter/Gauge | Deliveries moved to dead-letter |
| slack_tenant_quota_rejected_total | Counter | Times internal quota rejected a request |
| slack_rate_limit_wait_seconds | Histogram | Time workers were delayed due to closed buckets |

Labels can include api_method, transport, outcome, http_status, and tenant/installation group if cardinality permits. Do not use notification ID, request ID, user ID, channel ID, or tokens as metric labels; they create very high cardinality or expose data. Use structured logs/traces to investigate a specific delivery.

### Calculating the 429 ratio

A dashboard can show the rate-limited request ratio:

~~~promql
sum(rate(slack_api_rate_limited_total[5m]))
/
clamp_min(sum(rate(slack_api_requests_total[5m])), 1)
~~~

Metrics must be consistently defined: slack_api_requests_total increments once per request actually sent to Slack, and slack_api_rate_limited_total increments when the HTTP response is 429. If counting by retry attempt, document that clearly so it is not confused with logical notifications.

Track both total requests and the 429 ratio. A small percentage on very high volume can still cause substantial delivery delays; a high percentage across a handful of test requests may not be a production incident.

## 7. Instrumentation in Java/Spring with Micrometer

Micrometer can record counters, timers, and gauges for senders/workers. Keep tags low-cardinality and do not put personal IDs in tags.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample startRequest() {
        return Timer.start(registry);
    }

    public void recordRequest(
        Timer.Sample sample,
        String method,
        String outcome,
        int httpStatus
    ) {
        sample.stop(registry.timer(
            "slack.api.request",
            "method", method,
            "outcome", outcome,
            "status", Integer.toString(httpStatus)
        ));

        registry.counter(
            "slack.api.requests",
            "method", method,
            "outcome", outcome
        ).increment();

        if (httpStatus == 429) {
            registry.counter(
                "slack.api.rate_limited",
                "method", method
            ).increment();
        }
    }

    public void recordRetry(String method, Duration delay, String reason) {
        registry.counter(
            "slack.retry.scheduled",
            "method", method,
            "reason", reason
        ).increment();

        registry.timer(
            "slack.retry.delay",
            "method", method,
            "reason", reason
        ).record(delay);
    }
}
~~~

This snippet illustrates common Micrometer APIs; verify dependency versions and project metric conventions. When using Prometheus naming conventions, exported metric names can be normalized with underscores and unit suffixes. Do not increment counters in both the sender and the worker for the same request, or counts will be doubled.

With Spring Boot Actuator, expose the metrics endpoint over a secured management network. Do not make endpoints containing internal metrics, tenant tags, or sensitive operational details public to external users.

## 8. Structured logging and tracing for each attempt

Each Slack call should emit a log event linkable to the notification/outbox record:

~~~json
{
  "event": "slack_delivery_attempt",
  "tenant_id": "tenant-42",
  "installation_id": "install-17",
  "notification_id": "notif-1042",
  "attempt": 3,
  "api_method": "chat.postMessage",
  "transport": "web_api",
  "http_status": 429,
  "slack_error": "rate_limited",
  "retry_after_seconds": 30,
  "retry_at": "2026-12-13T10:00:30Z",
  "outcome": "retry_scheduled"
}
~~~

The IDs above are synthetic data. Production logs must never contain bot tokens, refresh tokens, signing secrets, app tokens, Incoming Webhook URLs, response_url, or full payloads. If payload inspection is needed, store a redacted copy in access-controlled storage and log only a reference.

Traces should connect:

- The internal event or request that created the notification.
- The transaction writing the outbox entry.
- Each attempt calling Slack.
- The wait interval and subsequent retry.
- The final outcome or dead-letter transition.

Do not keep a single trace span open across multi-hour queue waits. Create a separate span per attempt and propagate trace context through job metadata if your tracing backend supports it.

## 9. Dead-letter: when to stop retrying?

A dead-letter queue (DLQ) holds deliveries that have stopped retrying for investigation or manual handling. It is not a trash bin and should not hold records lacking diagnostic data.

Common reasons to move to dead-letter:

- Exhausting max_attempts after transient errors.
- Passing the retry deadline or useful window.
- Unrecoverable payload/configuration errors such as invalid_blocks or invalid_arguments.
- Revoked credentials or missing scopes requiring administrator action.
- Non-existent destination or bot lacking access permissions.
- Tenant retry budget exhausted per policy.
- Data errors that cannot be fixed automatically and require operator review.

Not every expired record belongs in the same DLQ. You can distinguish EXPIRED, FAILED_PERMANENT, REAUTH_REQUIRED, and DEAD_LETTER so dashboards do not conflate configuration errors with notifications that have expired by business rules.

A DLQ record should retain:

- tenant_id, installation_id, notification_id, and destination reference.
- Redacted payload or safe payload reference.
- Attempt count, creation time, and last attempt time.
- Last error code, HTTP status, and most recent Retry-After.
- DLQ transition reason and template/config version.
- Correlation/trace reference.
- The operator or process executing any replay and the replay timestamp.

Restrict DLQ access by tenant and operational role. Do not allow one tenant's administrators to read another tenant's payloads or logs.

## 10. Controlled dead-letter replay

Replaying means creating a new processing run for a failed delivery; it is not bulk-flipping statuses and hoping workers resend. Before replaying:

1. Confirm the root cause has been fixed: scope, token, channel, template, payload, or quota.
2. Verify the installation is still active and workspace mappings are still accurate.
3. Confirm the notification is still useful and has not been superseded/cancelled.
4. Confirm the previous attempt is not in an unreconciled UNKNOWN state.
5. Check the idempotency key and attempt history to avoid creating duplicate messages.
6. Select a single record or a small batch using explicit filters.
7. Emit an audit event containing operator, reason, and record count.
8. Schedule according to the current rate-limit bucket rather than dumping the entire DLQ into Slack at once.

If the payload/template was fixed, create a new payload version and link the replay to the old delivery. Preserve the original error history for auditing. Do not delete dead-letter records before the replay finishes with a clear outcome.

### UNKNOWN must be handled before replay

If the final attempt timed out after the request may have reached Slack, the message may already exist even though the app received no response. Replaying immediately can create duplicates. Reconcile using message references, correlation IDs, or appropriate operational workflows; if it cannot be determined, clearly document the duplicate risk and require a decision per business policy. With Incoming Webhooks, reconciliation capabilities may be more limited than with the Web API.

## 11. What questions should an operations dashboard answer?

A useful dashboard should show where rate limits are occurring, whether the backlog is growing or shrinking, and whether deliveries can recover or need human intervention.

| Panel | Data | Question |
|---|---|---|
| API request rate | Requests/second by method and transport | Which methods carry heavy traffic? |
| HTTP 429 rate | 429 count and ratio over time | Where are rate limits spiking? |
| Retry delay | Retry-After and backoff histogram | How long are workers waiting? |
| Outbox backlog | Pending/retry-wait by tenant or installation | Where are jobs accumulating? |
| Oldest pending age | Age of oldest job | Is there a risk of missing deadlines? |
| Attempt distribution | Attempt counts before success/failure | Are retries happening too often? |
| Dead-letter | Count by reason/error code | Which errors require intervention? |
| Tenant quota | Usage compared to internal quota | Which tenants are nearing product limits? |
| Token/installation health | Active, reauth required, revoked | Are credential failures stalling deliveries? |
| Delivery success latency | Time from notification creation to accepted | How delayed are alerts reaching recipients? |

Include filters by method, transport, environment, and appropriate tenant scope. With large tenant counts, overview dashboards should show top tenants or groups; drilling down into a specific tenant requires access control checks.

## 12. Alerting: alerting on the right problem

Do not fire an alert on a single 429 response. Rate limiting can be a normal condition during traffic spikes. Alerts should combine ratios, sustained duration, backlog, and delivery impact:

- **Sustained 429 increase:** 429 ratio exceeds threshold over a time window and impacts multiple deliveries.
- **Continuous backlog growth:** both pending count and oldest age exceed thresholds.
- **Deadline misses:** rising number of notifications expiring before send.
- **DLQ spike:** permanent errors or retry exhaustions exceed baseline.
- **Tenant noisy neighbor:** one tenant consumes most of worker capacity or queue space.
- **Credential failure:** multiple requests hitting invalid_auth, token_revoked, or missing_scope.
- **Retry storm:** attempts/request rises rapidly while success rate drops.

Alerts should include a runbook link, redacted method/installation scope, common error codes, and initial action. Do not put tokens or secret URLs into alert messages. Per-tenant alerts can go to authorized support teams; overall on-call alerts should aggregate without exposing customer content.

## 13. Runbook for rising 429s

When dashboards report rising 429s, follow these steps in order:

1. Identify the affected method, transport, and installation/workspace.
2. Check Retry-After response headers and confirm workers scheduled retries properly.
3. Review request rates by method and destination; look for bursts or retry loops.
4. Check queue age, attempt distribution, and useful deadlines.
5. Verify rate-limit buckets are not scoped too broadly, pausing unrelated tenants.
6. Check whether replay jobs or recent deploys created unusual traffic.
7. Temporarily reduce producer rate or concurrency for the affected scope if needed.
8. Let workers drain the queue according to retry schedules; do not bulk-delete records.
9. Monitor 429s, success rate, backlog, and deadline misses after adjustments.
10. Document the root cause and update quota/backoff policies if supported by evidence.

Do not increase concurrency to clear a backlog if Slack is rate-limiting the same scope; doing so can trigger even more 429s. Also do not shorten Retry-After to shrink the backlog faster. Prioritize fairness so non-limited tenants continue receiving notifications.

## 14. Testing rate limits, retries, and dead-letter

Tests should mock responses and time so they do not depend on live Slack:

1. **429 with Retry-After:** worker schedules next_attempt_at accurately from header seconds.
2. **429 missing header:** fallback backoff applies and metric records anomalous header.
3. **Invalid header:** worker does not crash and does not retry immediately in a tight loop.
4. **Backoff/jitter:** retry is never earlier than Retry-After and never exceeds max backoff.
5. **Worker restart:** retry schedules survive process restarts.
6. **Bucket isolation:** 429 on workspace A does not block workspace B.
7. **Channel pacing:** a rate-limited destination does not halt other channels when buckets are independent.
8. **Tenant quota:** internal quota emits its own error code and does not increment the Slack 429 counter.
9. **Permanent error:** invalid_blocks or missing_scope does not retry infinitely.
10. **Retry exhaustion:** exhausting attempts moves the record to DLQ with reason and attempt history.
11. **Deadline:** retry time exceeding useful_until expires the record or moves it to reconciliation.
12. **Timeout UNKNOWN:** no automatic replay when the prior send may have succeeded.
13. **DLQ replay:** only eligible records are replayed, with audit logging and respecting current rate limits.
14. **Metrics:** each HTTP request increments the counter once; tags contain no high-cardinality IDs.
15. **Redaction:** logs/DLQ/alerts contain no tokens, webhook URLs, or response URLs.
16. **Fair scheduling:** a tenant with a large backlog does not consume all worker slots.

Unit test example using a fake clock:

~~~java
@Test
void schedulesRetryAfterFromSlackHeader() {
    Instant now = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    RetryScheduler scheduler = new RetryScheduler(clock);

    Instant retryAt = scheduler.retryAt(
        3,
        Duration.ofSeconds(5),
        30,
        Duration.ZERO
    );

    assertEquals(
        Instant.parse("2026-12-13T10:00:30Z"),
        retryAt
    );
}
~~~

This illustrative test assumes a 30-second Retry-After and zero jitter to verify the minimum timestamp. Other tests should verify jitter only pushes the timestamp later, never causing a request to run earlier than the header specifies.

## 15. Observability and operations checklist

- Each Slack request records method, transport, status, error code, and attempt.
- HTTP 429 is detected from status and the Retry-After header is parsed in seconds.
- Web API and Incoming Webhook have separate parsers, while results are normalized.
- Retry schedules are persisted durably via next_attempt_at; workers do not sleep while holding threads.
- Rate-limit buckets are properly separated by installation/workspace, method, and destination when needed.
- One tenant receiving 429 does not stop other tenants from sending if they do not share the same limit scope.
- Tenant quota, Slack rate limit, worker capacity, and retry budget have separate metrics.
- Dashboards display request rate, 429, retry delay, backlog, oldest age, and dead-letter.
- Alerts combine rate limits with delivery impact, backlog, and deadlines.
- Dead-letter stores reason, attempt history, error code, and redacted payload reference.
- Replays verify root cause fixed, useful window, UNKNOWN state, and idempotency.
- Metrics do not use notification/user/channel/request IDs as labels.
- Logs, traces, dashboards, and alerts do not expose tokens or secret URLs.
- Runbooks and tests exist for 429, Retry-After, restarts, tenant isolation, and retry exhaustion.

Tracking 429s and Retry-After shows where Slack is asking the application to slow down; durable retry schedules let workers wait appropriately without holding threads; dead-letter retains deliveries that cannot self-recover; and quota and backlog metrics show how each tenant is consuming resources. When these signals are linked via notification IDs and attempt history, operations can distinguish normal rate limiting, retry storms, configuration errors, and internal quotas, then restore deliveries without generating more failed requests or slowing down other tenants.

# Classifying Transient Errors, Permanent Errors, and Configuration Fixes

Not every failed Slack send should be retried. A network error may clear after a few seconds; an invalid token or missing permission error will keep failing until configuration is fixed; an invalid payload requires fixing the data before resending. If a Java/Spring application retries all errors the same way, it can increase load, create duplicate notifications, mask configuration issues, and create channel noise.

Reliable delivery design requires classifying errors by root cause and recoverability: **transient retryable errors**, **permanent errors for the current request**, and **errors requiring configuration or permission fixes before proceeding**. Transport layer, HTTP status, Slack response content, and business state must all be examined together. HTTP 200 does not always mean a Web API call succeeded; conversely, a timeout does not prove Slack never received the message.

## 1. Three error categories and how to respond

| Category | Characteristics | Appropriate action | Examples |
|---|---|---|---|
| Transient | Likely to self-recover after a wait or when the service stabilizes | Bounded retry with backoff and jitter; honor `Retry-After` | HTTP 429, certain 5xx errors, connection reset, temporary DNS error, reconcilable timeout |
| Permanent for the request (permanent/request error) | Resending the exact same data will not make the error disappear | Do not retry as-is; mark failed and fix payload or business data | `invalid_payload`, `invalid_blocks`, `no_text`, `invalid_arguments`, file exceeding size limit |
| Requires configuration/permission fix (configuration or authorization) | App or installation is misconfigured, token is invalid, or destination is unauthorized | Stop retrying, alert owner/admin, fix secret/scope/membership/channel, then resend in a controlled manner | `invalid_auth`, `token_revoked`, `missing_scope`, `not_in_channel`, `channel_not_found`, revoked webhook |

These three categories describe operational actions, not merely a list of HTTP codes. A `channel_not_found` error can be fixed by correcting the channel ID or installation; it is not a temporary network error. An HTTP 500 error can usually be retried, but if the same request repeatedly fails due to payload issues or service limits, stop and investigate. A request timing out after sending the body may be in an unknown state and should not automatically be treated as a definite failure.

## 2. Reading Slack outcomes accurately

### Slack Web API: check both HTTP and `ok`

Methods such as `chat.postMessage`, `chat.update`, and `files.completeUploadExternal` return responses following the Web API contract. Many business errors are expressed in JSON with `ok: false` and an `error` field, even when the HTTP status is 200. Therefore, checking that the HTTP call did not throw an exception is not enough.

Example API-level error response:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

In the Slack Java SDK, inspect the response object with `isOk()` and read the error code with `getError()`:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(message));

if (!response.isOk()) {
    String slackError = response.getError();
    // Classify slackError before deciding whether to retry.
}
```

Different methods and response models may expose distinct metadata. When you need to read HTTP headers such as `Retry-After`, use the response metadata capabilities of your SDK version or an HTTP transport/interceptor configured to preserve headers. Do not assume every response model exposes the same getter.

### Incoming Webhooks: check HTTP status and plain-text body

Incoming Webhooks typically return an HTTP status with a plain-text body, such as `200 OK` with body `ok`. Error bodies may be codes like `invalid_payload`, `no_text`, `no_service`, `no_team`, or `action_prohibited`. Do not parse a webhook body as JSON `{"ok":false}` unless that mechanism's specification explicitly states it.

With the Slack Java SDK, `WebhookResponse` provides status code, reason phrase, and body. You can check:

```java
WebhookResponse response = slack.send(webhookUrl, payload);

boolean accepted = response.getCode() == 200
    && "ok".equalsIgnoreCase(response.getBody());

if (!accepted) {
    // Classify by HTTP status and body; do not log webhookUrl.
}
```

Connection errors like `IOException` can happen before Slack receives the request or after Slack processed it before the client received the response. In the latter case, the delivery outcome is unknown; blind retries can create duplicate messages.

## 3. Transient errors: retry with justification

Transient errors are errors that may clear after waiting, throttling down, or retrying once the service recovers. However, retries must be bounded and rooted in cause.

### HTTP 429 and rate limits

Slack can return HTTP `429 Too Many Requests` when the application exceeds rate limits. The response may include a `Retry-After` header indicating how many seconds to wait before retrying. Honor this value; do not retry immediately, do not ignore the header, and do not use a shorter fixed delay.

Example rules:

1. Read `Retry-After` from response headers.
2. Convert seconds to the next retry timestamp.
3. Enqueue the job into a scheduler/queue to resend after that timestamp.
4. While waiting, reduce the send rate for the same method/workspace and prevent workers from firing new requests against the same limit.
5. If the header is absent, apply bounded backoff per application policy and method documentation.

Slack enforces limits per method, workspace, and other conditions. Do not hard-code a single global requests-per-second number for every API method. Isolate rate limiters by method type and installation, and monitor 429 counts to tune throughput.

### HTTP 5xx and service errors

Statuses such as 500, 502, 503, or 504 can indicate issues with Slack, a proxy, or intermediary infrastructure. Retrying is possible if appropriate for the request, but both attempt count and overall duration must be bounded. If errors persist, trip a circuit breaker or pause the queue instead of adding pressure to the service.

### Network errors and timeouts

`UnknownHostException`, `ConnectException`, connection resets, or DNS errors can be infrastructure faults. If the request was definitely never sent, controlled retries are usually reasonable. If a timeout occurs after the body was sent, the application does not know whether Slack created the message. Record `UNKNOWN`, then reconcile or apply a duplicate-aware retry policy.

### Backoff and jitter

When `Retry-After` is absent, use bounded exponential backoff. A common formula is:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Where `n` is the number of retries already performed. Random jitter prevents multiple workers from waking up and resending at the exact same instant. Cap both the number of attempts and total retry duration; once exhausted, move the job to a failure state requiring attention or a dead-letter queue.

Do not block a controller's HTTP thread by sleeping for seconds to wait for a retry. In a Spring application, schedule the next send using a scheduler, message queue, or delayed-job worker.

## 4. Permanent request errors: fix content before resending

This category is usually caused by an invalid payload or invalid input data. Resending the exact same request will not make it valid.

| Error code or symptom | Common cause | Action |
|---|---|---|
| `invalid_payload` | Malformed JSON or Incoming Webhook payload | Fix serializer/schema and test payload |
| `no_text` | Payload lacks appropriate content when no valid blocks exist | Add `text` or supported blocks structure |
| `invalid_blocks`, `msg_blocks_too_long` | Block Kit violates schema or exceeds limits | Validate block types, fields, and lengths |
| `invalid_arguments` | Malformed method parameters | Fix request builder and input data |
| `too_many_attachments` | Exceeded attachment limit | Reduce count or migrate to appropriate Block Kit |
| `file_upload_size_restricted` | File exceeds workspace upload limit | Reduce file size or use another approved storage location |
| `file_type_not_allowed` | File type disallowed by workspace | Pick an allowed format; do not rename extensions to bypass controls |
| `message_too_long` or equivalent length error | Content exceeds method/block limits | Truncate and link back to the source system |

Record the request ID/correlation ID, payload type, method, and normalized error code. Do not store full sensitive data just for investigation. If the payload is generated from a template, tag the template version to identify the exact version needing fixes.

A job failing due to payload errors should move to `FAILED_PERMANENT` or a dead-letter queue with a specific reason. After the code/template is fixed, replay only eligible jobs; do not automatically replay the entire dead-letter queue without inspecting content.

## 5. Errors requiring fixes to configuration, tokens, or permissions

This is typically the most wasteful category if continuously retried. Stop sending to the broken destination or with the broken credential and have the responsible party fix the configuration.

| Error code or symptom | Possible cause | Remediation |
|---|---|---|
| `invalid_auth`, `not_authed` | Token missing, incorrect, improperly sent, or invalid | Check secret source, token type, and authorization config |
| `token_revoked`, `account_inactive` | Token was revoked or account/installation is inactive | Reinstall app, issue new credentials, or verify workspace status |
| `missing_scope` | Token lacks required scope | Add minimal required scope, reinstall app per process, and use the new token |
| `channel_not_found` | Wrong channel ID, workspace mismatch, or app cannot access channel | Verify Team/Workspace ID, channel ID, and installation |
| `not_in_channel` | Bot is not a member of the channel | Have channel owner/admin add the bot; do not retry before membership is restored |
| `is_archived` | Channel has been archived | Switch to an active destination after owner approval |
| `restricted_action`, `posting_to_channel_denied`, `action_prohibited` | Workspace/channel policy blocks the action | Have admin/owner check app approval and posting permissions |
| `no_service`, `no_team`, `no_active_hooks` | Incoming Webhook URL is wrong, revoked, or installation is invalid | Reissue webhook URL for the right workspace/channel and update secret |
| HTTP 401/403 | Auth or permission denied at HTTP/proxy/API layer | Check token, scope, policy, and gateway; do not retry as-is |

Not every 403 error comes from Slack OAuth scopes; proxies, WAFs, or workspace policies can also reject requests. Record the layer where the error originated to route to the right team.

### Once configuration is fixed

After a token, scope, channel, membership, or webhook URL is fixed, it is not always appropriate to replay all pending jobs. Reopen only jobs that are still valid, have not expired by business rules, and were not already sent. Record who or which process confirmed the change, when, and which environment is cleared to resume sending.

## 6. Practical classification matrix

| Error class | Examples | Default classification | Automatic retry? |
|---|---|---|---|
| DNS/connect before sending request | Temporary DNS failure, connection refused | Transient if infrastructure can recover | Yes, bounded with backoff |
| Read timeout after sending body | Client did not receive response | Ambiguous outcome | Only after considering duplicates/reconciliation |
| HTTP 429 | Rate limit | Transient | Yes, after `Retry-After` |
| HTTP 5xx | Temporary service/proxy fault | Transient, requires monitoring | Yes, bounded with circuit breaker |
| Web API HTTP 200, `ok:false`, `ratelimited` | Rate limit expressed in response | Transient | Per `Retry-After` if present; do not send immediately |
| Web API HTTP 200, `ok:false`, `invalid_blocks` | Invalid payload | Permanent for current payload | No |
| Web API HTTP 200, `ok:false`, `missing_scope` | Token lacks permission | Needs config/permission fix | No, until proper permission granted |
| Web API HTTP 200, `ok:false`, `not_in_channel` | Bot is not a channel member | Needs membership/destination fix | No, until membership fixed |
| Webhook HTTP 200, body `ok` | Slack accepted webhook request | Accepted | Not needed |
| Webhook HTTP 400, `invalid_payload` | Invalid JSON/payload | Permanent for current payload | No |
| Webhook HTTP 403, `action_prohibited` | Blocked by policy | Needs permission/policy fix | No |
| Webhook HTTP 404, `no_service` | Webhook URL invalid/revoked | Needs secret/config fix | No |

These are default classifications. Always rely on the actual response and the documentation of the method being called; do not guess the cause from status code alone. For example, HTTP 404 from a proxy could be a bad route, whereas a `no_service` body from an Incoming Webhook indicates the webhook/service is no longer valid.

## 7. Designing delivery states in a Spring application

A reliable sender should persist per-notification state rather than just writing a log line. The following states can be used:

| State | Meaning |
|---|---|
| `PENDING` | Job created, not yet sent |
| `SENDING` | Worker is executing the request |
| `ACCEPTED` | Slack confirmed request acceptance per transport contract |
| `RETRY_SCHEDULED` | Transient error; next attempt scheduled |
| `FAILED_PERMANENT` | Payload or request data cannot be resent as-is |
| `CONFIG_BLOCKED` | Token, scope, installation, membership, or target must be fixed |
| `UNKNOWN` | Unknown whether Slack received the request |
| `DEAD_LETTER` | Retry budget exhausted or operator intervention required |

Example flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENDING
    SENDING --> ACCEPTED: success response
    SENDING --> RETRY_SCHEDULED: transient / 429
    SENDING --> FAILED_PERMANENT: invalid payload
    SENDING --> CONFIG_BLOCKED: token / scope / channel
    SENDING --> UNKNOWN: ambiguous timeout
    RETRY_SCHEDULED --> SENDING: due and retry budget remains
    RETRY_SCHEDULED --> DEAD_LETTER: retry budget exhausted
    UNKNOWN --> ACCEPTED: reconciliation confirms sent
    UNKNOWN --> RETRY_SCHEDULED: controlled retry decision
    FAILED_PERMANENT --> [*]
    CONFIG_BLOCKED --> PENDING: config fixed and reopened
    ACCEPTED --> [*]
    DEAD_LETTER --> [*]
```

Persist at minimum: notification ID, event/correlation ID, Slack method or delivery mode, workspace, logical destination channel, attempt count, last attempt timestamp, next retry timestamp, error classification, Slack error code, and status. Do not store bot tokens, webhook URLs, or Signing Secrets in job records.

### Example classifier in Java

Retry decisions can be decoupled from the Slack calling code:

```java
enum FailureKind {
    TRANSIENT,
    PERMANENT_REQUEST,
    CONFIGURATION,
    UNKNOWN
}

static FailureKind classifySlackApiError(String error) {
    if (error == null || error.isBlank()) {
        return FailureKind.UNKNOWN;
    }

    return switch (error) {
        case "ratelimited", "internal_error", "fatal_error",
             "service_unavailable" -> FailureKind.TRANSIENT;

        case "invalid_payload", "invalid_blocks", "invalid_arguments",
             "no_text", "msg_blocks_too_long" -> FailureKind.PERMANENT_REQUEST;

        case "invalid_auth", "not_authed", "token_revoked", "missing_scope",
             "channel_not_found", "not_in_channel", "is_archived",
             "restricted_action", "posting_to_channel_denied" ->
            FailureKind.CONFIGURATION;

        default -> FailureKind.UNKNOWN;
    };
}
```

This list of error codes covers common cases only; update it according to the Slack method and current responses. `UNKNOWN` does not mean infinite retries. Record it and route to reconciliation or operational handling.

### Example Web API response handling

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(message));

if (response.isOk()) {
    deliveryRepository.markAccepted(notificationId);
} else {
    FailureKind kind = classifySlackApiError(response.getError());
    switch (kind) {
        case TRANSIENT -> retryScheduler.schedule(notificationId);
        case PERMANENT_REQUEST ->
            deliveryRepository.markPermanentFailure(notificationId, response.getError());
        case CONFIGURATION ->
            deliveryRepository.markConfigBlocked(notificationId, response.getError());
        case UNKNOWN ->
            deliveryRepository.markForReview(notificationId, response.getError());
    }
}
```

This illustrates separation of concerns, not a complete retry scheduler implementation. In production, `retryScheduler` must account for wait duration, retry budget, `Retry-After`, concurrency, and job state. Do not immediately re-invoke the API inside the `TRANSIENT` branch without a delay.

## 8. Safe retries and duplicate risks

Slack Web API and Incoming Webhooks do not provide a universal idempotency key across all message send operations. Thus, retrying a message-send request can create a second message if Slack received the first one while the response was lost.

### Distinguishing pre-send from post-send errors

- If DNS or connection fails before the request is sent, the chance Slack created a message is low; bounded retries are usually reasonable.
- If the client times out waiting for a response after sending the body, the outcome is `UNKNOWN`. Do not assert the request failed.
- If Slack returns `ok: true` or webhook `200/ok`, mark `ACCEPTED` and do not resend merely because an internal logging step failed.
- If Slack returns an explicit error like `invalid_blocks` or `missing_scope`, do not retry as-is.

### Using outbox and application-side deduplication

For critical business events, write the notification to an outbox in the same transaction as the business change. Workers read the outbox, claim jobs via lock/lease, send to Slack, and update state. A unique key by event ID and notification type prevents two workers from creating the same job multiple times.

Database deduplication only protects job creation and processing on the application side; it cannot guarantee Slack creates only one message when the prior request's outcome is unknown. Include a short reference code in the content to help operators reconcile, without treating that code as a Slack-enforced deduplication feature.

For status updates via `chat.update`, retrying the same content against the same message is generally easier to control than creating a new message. Still, verify permissions, timestamp, and method outcomes; do not assume idempotency holds universally for every Slack method.

## 9. Circuit breakers, queues, and retry limits

When Slack or the network suffers prolonged outages, continuously retrying individual jobs can build up huge queues and increase pressure. Useful mechanisms include:

- **Retry budget:** cap attempt count and total retention duration for a job. Choose values based on criticality and useful lifetime of the notification.
- **Circuit breaker:** pause new requests when transient error rates exceed a threshold; allow probe requests after a cooldown.
- **Bulkhead:** cap concurrent workers calling Slack so one notification type does not exhaust all resources.
- **Scheduled queue:** support `next_attempt_at`, delay jobs per `Retry-After`, and redistribute work after abnormal worker termination.
- **Dead-letter queue:** retain jobs that exhaust retry budgets or require human fixes, along with reason and correlation ID.
- **Rate limiter:** throttle per method/workspace and prioritize higher-severity notifications if policy permits.

Do not hold a servlet thread or user request open while waiting for Slack to recover. Notification sending should run in background workers with dedicated timeouts and observable metrics.

## 10. Do not retry errors in ways that amplify noise

Some retry behaviors cause harm:

- Retrying immediately on 429 extends rate-limit penalties and can cause workers to fail in lockstep.
- Retrying `missing_scope` cannot grant the OAuth scope automatically.
- Retrying `not_in_channel` cannot add the bot to a private channel automatically.
- Retrying `invalid_payload` cannot fix malformed JSON or Block Kit.
- Retrying a revoked webhook URL cannot recreate the URL.
- Retrying timeouts indiscriminately can post multiple identical messages in a channel.
- Replaying the entire dead-letter queue after fixing one bug can resend expired or irrelevant notifications.

For alerts that have already resolved, old jobs may no longer be valuable. For example, sending a "service is down" alert after the service has recovered causes confusion. Enforce a validity window (TTL), check current state before replaying, and consider replacing stale alerts with a recovery summary notification.

## 11. Observability and operations

Track delivery quality by method type and logical destination, without using secrets as metric labels. Key metrics to track:

- Counts of accepted, retry-scheduled, config-blocked, permanent-failure, and unknown notifications.
- Rates of HTTP 429, 5xx, `ok:false` errors, and `IOException`.
- Average retry count, consumed retry budget, and age of the oldest job in queue.
- Latency from event creation to Slack acceptance.
- Dead-letter job counts and jobs expiring TTL before sending.
- Errors by Slack method, workspace/environment, and normalized channel target code.

Logs should include notification ID, correlation ID, method, environment, channel alias, attempt number, HTTP status, Slack error code, and decision state. Do not log tokens, webhook URLs, Signing Secrets, upload URLs, file contents, or full payloads containing sensitive data.

Create operational alerts for prolonged configuration blocks, growing dead-letters, queue age exceeding thresholds, or anomalous 429/5xx rates. Avoid sending alerts to the very channel being overloaded if a fallback operations channel exists.

## 12. Reference retry policy example

| Condition | Action | State |
|---|---|---|
| Web API `ok:true` | Do not retry; record accepted | `ACCEPTED` |
| Webhook HTTP 200/body `ok` | Do not retry; record accepted | `ACCEPTED` |
| HTTP 429 with `Retry-After` | Schedule at or after Slack's required wait time, adding small positive jitter after the minimum if appropriate | `RETRY_SCHEDULED` |
| HTTP 5xx | Exponential backoff + jitter, up to N attempts per policy | `RETRY_SCHEDULED` or `DEAD_LETTER` |
| DNS/connect failure before sending | Bounded retry, check infrastructure health | `RETRY_SCHEDULED` |
| Timeout after sending body | Reconcile or controlled retry per duplicate tolerance | `UNKNOWN` |
| `invalid_payload` / `invalid_blocks` | Do not retry; fix template/payload | `FAILED_PERMANENT` |
| `missing_scope` / `invalid_auth` | Stop sending, fix credentials/scope and verify installation | `CONFIG_BLOCKED` |
| `not_in_channel` / `channel_not_found` | Stop sending to that target, fix membership/channel mapping | `CONFIG_BLOCKED` |
| Retry budget or TTL exhausted | Move to dead-letter; require manual handling or drop per policy | `DEAD_LETTER` |

`N`, `delay_base`, `delay_max`, and TTL must be configured per business requirements. No single set of numbers fits every notification type. Critical alerts may require priority queues and escalation paths distinct from periodic reports.

## 13. Testing classification and retries

Unit tests should cover all error categories and verify wrong categories are not retried:

- Web API `ok:true` is marked `ACCEPTED`.
- HTTP 200 with `ok:false` and `missing_scope` is marked `CONFIG_BLOCKED` without retry.
- `ratelimited`/HTTP 429 reads `Retry-After` and does not re-invoke before the allowed time.
- HTTP 500/503 uses backoff and stops when the retry budget is exhausted.
- `invalid_blocks` and `invalid_payload` transition to `FAILED_PERMANENT`.
- `not_in_channel` does not retry until membership is fixed.
- Webhook 404/body `no_service` is classified as a secret/configuration error.
- Pre-send `IOException` and post-send timeout follow two distinct policies.
- Timeouts where Slack may have received the request do not cause infinite retries or false accepted states.
- TTL-expired jobs are not replayed as current alerts.
- Two workers claiming the same notification do not create two independent send jobs.
- Logs and metrics do not contain tokens, webhook URLs, or sensitive content.

Integration tests should use a sandbox workspace/channel to verify real responses for credentials, scopes, and channels. Mock HTTP transports can simulate 429, 5xx, timeouts, and error response bodies. Do not intentionally generate heavy load or spam production channels to test rate limits.

## 14. Procedure for handling a delivery failure

When a notification fails, an operator or worker should follow this sequence:

1. Identify delivery mode and method: Incoming Webhook or Slack Web API.
2. Collect HTTP status, Slack error/body, `Retry-After` header, exception type, and correlation ID.
3. Determine whether the request was sent to Slack or failed pre-send; if unclear, mark `UNKNOWN`.
4. Classify as transient, permanent request error, or configuration/authorization.
5. For transient errors, schedule a bounded retry not earlier than `Retry-After`.
6. For permanent request errors, fix payload/template/data and then create a controlled new send.
7. For configuration errors, pause the failing destination, fix token/scope/installation/channel/membership, and verify with a smoke test.
8. Before replaying, verify the notification is still valid, unsent, and will not emit stale information.
9. Record outcomes and root causes to improve policies, dashboards, and runbooks.

## 15. Key principles to remember

Retries are only for recoverable errors. HTTP 429 must honor `Retry-After`; 5xx or temporary network errors can be retried with backoff, jitter, and a retry budget. Invalid payloads must be fixed before resending. Incorrect tokens, scopes, installations, webhook URLs, channels, and memberships require configuration or permission fixes; retrying as-is only generates more errors.

For the Slack Web API, inspect both HTTP status and `ok`/`error`; for Incoming Webhooks, inspect `WebhookResponse` code and body text. Treat post-send timeouts as unknown outcomes, because Slack may already have received the message. Persist delivery state, use application-side outbox/deduplication, set notification TTLs, and route budget-exhausted jobs to a dead-letter queue. Clear classification helps Java/Spring systems recover from Slack or network disruptions without causing duplicates or channel noise.

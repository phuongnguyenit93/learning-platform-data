# Distinguishing HTTP Status from the `ok` Text Body or Error Codes

When a Java/Spring application sends notifications via Slack Incoming Webhooks, the response has two parts that must be read together: the **HTTP status** and the **response body**. The HTTP status indicates the outcome at the HTTP transport layer; the body indicates what Slack says in response to the webhook request. For a successful delivery, Slack normally returns `HTTP 200 OK` and the plain-text body `ok`.

Checking only the HTTP status can cause an application to record the wrong outcome. For example, `200 OK` paired with an unexpected body is not proof under the webhook contract that Slack accepted the message. Conversely, when Slack returns an error status alongside a body like `invalid_payload`, the body helps identify the root cause so configuration or payload issues can be fixed. This article explains how to read, classify, log, and test both parts of the response.

## 1. HTTP Status and Response Body Answer Different Questions

| Component | Question Answered | Examples |
| --- | --- | --- |
| HTTP status | How was the request handled at the HTTP layer? | `200`, `400`, `403`, `404`, `429`, `500` |
| Response body | What content did Slack return for the webhook request? | `ok`, `invalid_payload`, `action_prohibited` |
| Response headers | Is any control or diagnostic metadata included? | `Retry-After` when rate limited |

Incoming Webhooks have a simple response contract: success is typically HTTP `200 OK` with the text body `ok`. This body is plain text, not Slack Web API JSON. Therefore, do not parse a webhook response as `{"ok": true}` or reuse a `chat.postMessage` response DTO to handle it.

The Slack Web API uses a different response format. For example, `chat.postMessage` typically returns JSON containing `ok: true` or `ok: false`, along with data or error fields. Do not apply Web API JSON parsing logic to Incoming Webhooks.

## 2. Identifying a Successful Delivery Result

The confirmation condition for Incoming Webhooks should check both simultaneously:

1. The HTTP status equals `200`.
2. The body after trimming leading and trailing whitespace equals the exact string `ok`.

| HTTP Status | Body | Interpretation |
| --- | --- | --- |
| `200` | `ok` | Slack confirmed it accepted the webhook request to post the message |
| `200` | Empty or other than `ok` | Response does not match the success contract; mark abnormal or unknown and investigate |
| `2xx` other than `200` | `ok` or other content | Do not assume success; inspect the response contract and intermediaries |
| `4xx` | Error code or text message | Request was rejected; read the body to identify the error |
| `429` | May include error details | Rate limit hit; read `Retry-After` before resending |
| `5xx` | May have an error body or empty body | Service or intermediary failure; requires a controlled retry policy |

HTTP `200` only states that the server returned a successful HTTP response. The `ok` body is the signal that the webhook accepted the request. Even together, this pair only confirms Slack accepted the message at the delivery layer; it does not prove channel members read or acted on the alert.

If you receive `200` with an empty body, HTML from a proxy, or an unexpected string, do not automatically transition the status to `SENT`. Record `UNEXPECTED_RESPONSE` or `UNKNOWN`, preserve the status and necessary request traces, and inspect proxies, gateways, the webhook URL, and the actual response.

## 3. Understanding Error Bodies and Not Confusing Error Codes with HTTP Status

Slack may return a plain-text body describing why a webhook was rejected. Some common error bodies include:

| Example Body | Common Meaning | Recommended Action |
| --- | --- | --- |
| `invalid_payload` | Invalid payload or unacceptable structure | Check JSON, encoding, Block Kit, and payload limits |
| `action_prohibited` | Workspace or admin policy prohibits the action | Check Slack policies and app configuration with an administrator |
| `channel_is_archived` | The channel bound to the webhook has been archived | Select an active channel and update the webhook configuration |
| `channel_not_found` or similar destination error | Target channel or webhook is no longer valid | Verify the webhook URL and configured channel |
| `no_active_hooks` or similar webhook error | The webhook is inactive or has been revoked | Reissue the webhook and update the secret in the backend |

The strings above are body contents, not HTTP status codes. The accompanying HTTP status may vary depending on the error type and how Slack responds. Record both values rather than inferring status solely from the body or vice versa. The actual body is what must be inspected; the example list is not an exhaustive error catalog.

Not every error body is JSON. Keep the body in text form to classify against known contracts. If the body does not match recognized values, treat it under a general error category and keep safe diagnostic details for investigation. Do not use `contains("ok")` to determine success because error strings or HTML could contain those characters.

## 4. Reading the Response in a Java/Spring Application

When using an HTTP client, capture status, body, and headers before deciding the notification's state. With Spring `WebClient`, `exchangeToMono` lets you read the response without letting the default mechanism turn every 4xx/5xx status into an exception before the application classifies the body.

The following example illustrates retaining the three needed parts:

```java
record WebhookResponse(
    int statusCode,
    String body,
    String retryAfter
) {}

Mono<WebhookResponse> postWebhook(String webhookUrl, String payloadJson) {
    return webClient.post()
        .uri(webhookUrl)
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(payloadJson)
        .exchangeToMono(response -> response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(body -> new WebhookResponse(
                response.statusCode().value(),
                body,
                response.headers().asHttpHeaders()
                    .getFirst(HttpHeaders.RETRY_AFTER)
            ))
        );
}
```

`WebhookResponse` stores the HTTP status as an integer, the text body, and the `Retry-After` value if present. In a real application, configure timeouts, connection pooling, and body size limits. Do not log `webhookUrl` because the URL is a credential that permits posting messages.

### Classifying the Outcome

After receiving the response, you can classify it with a dedicated function:

```java
enum WebhookOutcome {
    ACCEPTED,
    RATE_LIMITED,
    REJECTED,
    RETRYABLE_FAILURE,
    UNKNOWN,
    UNEXPECTED_RESPONSE
}

WebhookOutcome classify(WebhookResponse response) {
    String body = response.body() == null
        ? ""
        : response.body().trim();

    if (response.statusCode() == 200 && "ok".equals(body)) {
        return WebhookOutcome.ACCEPTED;
    }

    if (response.statusCode() == 429) {
        return WebhookOutcome.RATE_LIMITED;
    }

    if (response.statusCode() == 408) {
        return WebhookOutcome.UNKNOWN;
    }

    if (response.statusCode() >= 500) {
        return WebhookOutcome.RETRYABLE_FAILURE;
    }

    if (response.statusCode() >= 400) {
        return WebhookOutcome.REJECTED;
    }

    return WebhookOutcome.UNEXPECTED_RESPONSE;
}
```

This is a minimal classification policy. You can add specific error categories for `invalid_payload`, `action_prohibited`, or invalid channels to make dashboards and operational alerts clearer. For timeouts, DNS errors, TLS errors, or connection drops before reading a response, there is no `WebhookResponse` to classify; record `UNKNOWN` because there is insufficient evidence to determine whether Slack received the request.

If using `retrieve()` instead of `exchangeToMono`, Spring WebClient throws `WebClientResponseException` by default containing status and body for 4xx/5xx responses. You can catch that exception to extract `getStatusCode()` and `getResponseBodyAsString()`. However, ensure both the success path and error path are handled consistently; do not ignore the body just because the client threw an exception.

## 5. Deciding on Retries Based on Status, Body, and Headers

Not all errors should be retried. Distinguish payload or configuration errors from transient errors:

| Result | Recommended Action | Auto-Retry? |
| --- | --- | --- |
| `200` + `ok` | Mark `SLACK_ACCEPTED`, store timestamp and event ID | No |
| `200` + abnormal body | Mark `UNEXPECTED_RESPONSE`, investigate response or proxy | Do not retry blindly |
| `400` with `invalid_payload` | Fix payload, Block Kit, or encoding | Do not retry the same payload |
| `403` or policy error | Check workspace permissions and policies | Do not retry until configuration is fixed |
| `404` or invalid destination | Verify URL, webhook, and channel | Do not retry repeatedly |
| `429` | Read `Retry-After`, enqueue request to wait | Yes, after the duration specified by Slack |
| `408` | Mark `UNKNOWN`; check whether the request may have reached Slack | Retry only after assessing duplicate risk |
| `5xx` | Bounded backoff and record the attempt | Yes, while accounting for uncertain delivery outcomes |
| Timeout or connection drop | Mark `UNKNOWN`, investigate or retry per deduplication policy | Conditional |

When Slack returns HTTP `429`, read the `Retry-After` header and wait the full duration before resending. Do not hardcode a short retry interval for all rate-limited responses. You can add jitter after the minimum time required by Slack so multiple workers do not resend simultaneously.

For `5xx` errors or timeouts, note that the request may have already reached the server before the connection failed. Incoming Webhooks do not provide an application-supplied idempotency key for Slack to deduplicate automatically. Therefore, each notification should have a stable `eventId`; persist attempt history, cap retry counts, and accept that retrying in uncertain situations may produce duplicate messages. For critical events, include a reference ID in the message content so operators can recognize duplicates.

## 6. Persisting Delivery State Faithful to the Evidence

Do not rely on a single `sent` boolean flag. A minimal state model can be:

| State | When to Use |
| --- | --- |
| `PENDING` | Event has been recorded and is waiting to be sent |
| `SENDING` | Worker is currently sending the request |
| `SLACK_ACCEPTED` | Received HTTP `200` and body `ok` |
| `RETRY_WAIT` | Slack returned `429` or transient error; waiting for the next attempt |
| `REJECTED` | Slack rejected due to payload, permissions, or destination |
| `UNKNOWN` | Timeout or abnormal response makes a conclusion impossible |

Store fields such as `eventId`, `webhookConfigId`, `httpStatus`, `responseBodyCode`, `attemptCount`, `retryAfter`, `lastAttemptAt`, and `nextAttemptAt`. Do not store the webhook URL directly in log tables or notification records. Instead, use an internal configuration key referencing the secret store.

Transition to `SLACK_ACCEPTED` only when you have full evidence of `200` and `ok`. Do not transition to this state when the request has merely been enqueued, when the HTTP client just started sending, or solely because the status is in the 2xx range. This state also does not mean recipients have read or acted on the message.

## 7. Logging and Protecting Response Data

Logs should help identify which request failed and why, without exposing credentials. A structured log entry might look like:

```json
{
  "eventId": "evt-2026-00125",
  "webhookConfigId": "prod-payments-alerts",
  "httpStatus": 400,
  "responseBodyCode": "invalid_payload",
  "attempt": 1,
  "outcome": "REJECTED"
}
```

This is an internal log example, not an Incoming Webhooks JSON response. Avoid logging the full body if its contents may include unnecessary information; prefer logging recognized error codes, status, request ID if available, and a bounded body snippet stripped of sensitive data. Never log webhook URLs, tokens, transaction contents, personal data, or full payloads.

When the body is not a familiar error code, record a sanitized truncated version to aid investigation. Bound body length, strip control characters, and avoid interpolating responses directly into log formats in a way that could cause log injection. Protect logs with appropriate access permissions and retention periods.

## 8. Testing Every Status and Body Pair

Tests must confirm the application does not inspect only the status or only the body. Use a mock HTTP server to return deterministic response pairs:

| Scenario | Mocked Response | Expected Result |
| --- | --- | --- |
| Successful delivery | `200`, body `ok` | `SLACK_ACCEPTED` |
| Success status but empty body | `200`, empty body | `UNEXPECTED_RESPONSE`, not marked accepted |
| Success status but error body | `200`, body `invalid_payload` | `UNEXPECTED_RESPONSE` or protocol error, not marked accepted |
| Invalid payload | `400`, body `invalid_payload` | `REJECTED`, fix payload before resending |
| Blocked by policy | `403`, body `action_prohibited` | `REJECTED`, escalate permission/policy check |
| Rate limited | `429`, header `Retry-After: 30` | `RETRY_WAIT`, do not resend before 30 seconds |
| Server-side request timeout | `408`, body may be empty | `UNKNOWN`, assess whether request was processed before retrying |
| Service error | `500`, empty body or error message | Bounded retry with backoff and attempt logging |
| Redirect or unexpected status | `3xx` or `204` | Not treated as accepted |
| No response received | Timeout or connection reset | `UNKNOWN`, handle per duplicate-prevention policy |

Beyond unit tests for the classification function, integration tests are needed to confirm the HTTP client reads the body properly once, extracts `Retry-After`, enforces configured timeouts, and keeps secret URLs out of logs. Run live delivery tests in a test workspace with a dedicated webhook; do not use production webhooks for test payloads.

## 9. Incident Handling Workflow When a Webhook Errors

When a notification fails, investigate in the following sequence:

1. Locate the record using `eventId` and `webhookConfigId`.
2. Inspect HTTP status, body code, send timestamp, and retry count.
3. If `invalid_payload`, check JSON, Block Kit, Unicode characters, field types, and size limits.
4. If it is a policy or destination error, check which workspace/channel the webhook was issued for, whether the channel is still active, and whether the app's permissions were revoked.
5. If `429`, check `Retry-After` and the worker's retry schedule.
6. If `5xx` or timeout, check network logs, gateways, and request history; assess whether Slack may have received the message before retrying.
7. After fixing the root cause, resend using the same `eventId` to preserve traceability.

If a webhook repeatedly fails due to configuration errors, pause the corresponding queue or move items to a dead-letter queue to avoid infinite retries. Notify operators via an approved backup channel if the primary alerting pipeline is down.

## 10. Operating Principles

- Read HTTP status, body, and headers as three parts of a single response.
- Treat only `HTTP 200` paired with the text body `ok` as proof that Slack accepted the webhook.
- Do not parse webhook bodies as Slack Web API JSON.
- Classify errors by status and body; fix payload or permission issues before retrying.
- Respect `Retry-After` on HTTP `429`; use bounded backoff for transient failures.
- Mark `UNKNOWN` when timeouts or abnormal responses leave the outcome unclear.
- Attach a stable `eventId`, record delivery history, and never log webhook URLs or sensitive data.

By clearly distinguishing HTTP status from the `ok` body or error codes, a Java/Spring application can accurately record whether Slack accepted or rejected a request, choose the right remediation, and avoid retries that cause duplicates or channel noise.

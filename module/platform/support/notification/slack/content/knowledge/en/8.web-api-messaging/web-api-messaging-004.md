# Distinguishing HTTP 200 from `ok=false` in Web API JSON

## HTTP Status and Business Outcome Are Two Separate Layers

When a Java/Spring application calls the Slack Web API, the response has at least two layers to check:

1. **HTTP status** indicates how the request was handled at the HTTP protocol level. For example, `200` indicates Slack returned a successful HTTP response; `429` indicates the request was rate-limited; `5xx` generally indicates a server-side error.
2. **The `ok` field in JSON** indicates whether the Slack API method executed the requested operation. For standard Web API methods, Slack can return HTTP `200 OK` while the JSON contains `"ok": false` to report that the operation failed.

Therefore, checking HTTP `200` alone is insufficient to conclude a notification was sent. The sender must read and inspect the JSON response as well. For `chat.postMessage`, consider the send successful only when `ok` is `true` and the response contains required result data such as `channel` and `ts`.

```mermaid
flowchart TD
    A[Receive HTTP response from Slack] --> B{HTTP status?}
    B -->|429| C[Read Retry-After and schedule retry]
    B -->|5xx or network error| D[Classify transient error and evaluate if already sent]
    B -->|2xx| E[Read and parse JSON]
    B -->|Other 4xx| F[Classify HTTP and configuration error]
    E --> G{JSON has ok=true?}
    G -->|Yes| H[Verify method result and save channel/ts if present]
    G -->|No| I[Classify error; do not retry by default]
```

## HTTP 200 but JSON Reports Failure

For example, the application calls `chat.postMessage` to send an alert to a channel:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

The HTTP request reached Slack and Slack returned a valid HTTP-level response. However, the Slack API did not execute the operation because the bot is not a member of the channel. If the application only checks status `200`, it will mistakenly record a failed notification as successful.

Another example:

```json
{
  "ok": false,
  "error": "missing_scope"
}
```

This case indicates the token lacks the scope required for the invoked method. Retrying with the same token and same request will not grant permissions. The operations team needs to check OAuth scopes, approvals, and app installation status.

`ok=false` is a Slack API method-level result, not necessarily a network or HTTP error. Read `error` to classify the root cause. Do not treat all JSON errors as the same type, and do not retry all errors under a single uniform policy.

## HTTP 200 and JSON `ok=true`

When the operation is accepted, a `chat.postMessage` response typically has the following structure:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 requires attention"
  }
}
```

For this method, `ok: true` indicates Slack accepted the post message operation. `channel` identifies the conversation Slack posted to; `ts` is the message timestamp. Store these two values if the system needs to post thread updates, reconcile delivery status, or link the source event to the Slack message.

A successful response does not prove members read, received push notifications for, or acted on the alert. It only confirms the Slack API accepted the operation according to the method's response. If business logic requires acknowledgement, the application must implement a separate acknowledgement mechanism.

Not all Slack Web API methods return the same set of fields. Check the specific response structure of the method being called. For `chat.postMessage`, check `channel` and `ts`; for other methods, check the result fields described in the method's documentation.

## HTTP 429 and the `Retry-After` Header

Rate limits are typically represented by Slack using HTTP `429 Too Many Requests`. Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "rate_limited"
}
```

In this case, the HTTP status indicates the request was rate-limited. `Retry-After` indicates how many seconds to wait before retrying. The sender should:

- Read and obey `Retry-After`; do not resend immediately.
- Enqueue the task or schedule it rather than blocking business threads.
- Limit retry attempts, track throttling counts, and avoid thundering-herd retries.
- If the header is absent or unreadable, apply a bounded backoff per operational policy while logging the anomaly.

Do not rely solely on `ok` to handle rate limits. HTTP `429` is an important signal from the HTTP layer and must take priority in response classification. Do not assume every `ok=false` is a rate limit, and do not assume every HTTP `200` is a successful send.

## Classifying Responses Before Deciding on Retries

A well-designed sender classifies by HTTP status, JSON body, and the method invoked. The table below shows typical handling guidance:

| HTTP status / JSON | Meaning | Typically appropriate action |
|---|---|---|
| `2xx` and `ok: true` | Method accepted the operation | Record success; store `channel`/`ts` for `chat.postMessage` |
| `2xx` and `ok: false`, `missing_scope` | Token lacks scope | Stop retrying; review scopes and authorize/reinstall workflow |
| `2xx` and `ok: false`, `not_in_channel` | Bot is not present in channel | Check channel and membership; request inviting bot if permitted |
| `2xx` and `ok: false`, `channel_not_found` | Destination does not exist or token cannot access it | Check channel ID, workspace, and access rights |
| `2xx` and `ok: false`, `invalid_auth`/`token_revoked` | Invalid or revoked credentials | Stop retrying; inspect secrets and app installation status |
| `2xx` and `ok: false`, input errors like `msg_too_long` | Payload does not meet method requirements | Fix data or formatting; do not resend the unchanged payload |
| `429` | Rate-limited | Wait according to `Retry-After`, bounded retry |
| `5xx` | Server or temporary service error | Retryable with backoff and limit; evaluate possibility request was already processed |
| Timeout or connection loss | No response received | Outcome may be unknown; reconcile before retrying to avoid duplicates |
| Other `4xx` | Request, authentication, or policy error at HTTP layer | Read response body and fix cause; do not retry by default |

Specific error codes depend on the API method and may change. Rely on current Slack API documentation and actual method responses rather than solely on error names in an example table.

### Why timeouts require separate handling

Suppose the application sends `chat.postMessage`, Slack posts the message, and the connection drops before the response returns. The application only sees a timeout and cannot be sure whether Slack processed the request. Retrying immediately can create duplicate messages.

This is an **unknown outcome** state, distinct from an explicit `ok=false` returned by Slack. For critical alerts, attach an event ID from the source system, persist delivery state, and reconcile per policy before resending. You may consider the `client_msg_id` field if supported by the method and use case, but do not treat it as an exactly-once guarantee for every request.

## Checking Responses in Java/Spring

### When using Slack SDK for Java

The Slack SDK helps invoke the Web API and deserialize responses into method-specific objects. For `chat.postMessage`, check `isOk()` and read `getError()` on failure. Also handle transport/API-layer exceptions, as not all failures appear as a response with `ok=false`.

Illustrative example:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );

    if (!response.isOk()) {
        String error = response.getError();
        throw new SlackApiOperationException(error);
    }

    String postedChannel = response.getChannel();
    String messageTs = response.getTs();
    deliveryRepository.markSent(eventId, postedChannel, messageTs);
} catch (IOException e) {
    deliveryRepository.markOutcomeUnknown(eventId);
    throw new SlackTransportException("Unable to receive Slack response", e);
} catch (SlackApiException e) {
    deliveryRepository.markApiFailure(eventId);
    throw new SlackTransportException("Slack API returned an HTTP error", e);
}
```

This illustrates the categories of outcomes to handle; exact exception constructors and methods may vary by Slack SDK version. In real implementations, extract HTTP status and headers when provided by the SDK, especially `Retry-After` for HTTP `429`. Do not lump all exceptions into retryable errors.

### When calling the Web API directly via HTTP client

If using Spring `RestClient` or another HTTP client, do not let the client's default error handling discard the response body when Slack returns a non-`2xx` status. Read status, headers, and body to classify. Simplified DTO example for `chat.postMessage`:

```java
public record SlackPostMessageResponse(
    Boolean ok,
    String error,
    String channel,
    String ts
) {}
```

Using `Boolean` for `ok` distinguishes `false` from a missing field or malformed JSON. A classifier can follow this order:

```java
DeliveryDecision classify(
        int httpStatus,
        HttpHeaders headers,
        SlackPostMessageResponse body) {

    if (httpStatus == 429) {
        return DeliveryDecision.retryAfter(headers.getFirst("Retry-After"));
    }
    if (httpStatus >= 500) {
        return DeliveryDecision.retryableServerError();
    }
    if (httpStatus < 200 || httpStatus >= 300) {
        return DeliveryDecision.httpFailure(httpStatus);
    }
    if (body == null || body.ok() == null) {
        return DeliveryDecision.invalidResponse();
    }
    if (!body.ok()) {
        return DeliveryDecision.apiFailure(body.error());
    }
    if (body.channel() == null || body.ts() == null) {
        return DeliveryDecision.invalidSuccessPayload();
    }
    return DeliveryDecision.sent(body.channel(), body.ts());
}
```

This snippet focuses on classification order rather than a complete implementation. Read the body even for `4xx` or `5xx` statuses if Slack returns error details; handle timeouts and parse errors separately; only check `channel`/`ts` as above for `chat.postMessage`. For other methods, use dedicated DTOs and success conditions.

## Storing Send Results and Designing Safe Retries

Do not merely record a boolean `sent` as soon as the HTTP status is `200`. A simple state model might include:

| Status | Meaning |
|---|---|
| `PENDING` | Event accepted, not yet sent |
| `SENT` | Slack returned `ok: true` and the application persisted required result metadata |
| `RETRY_WAIT` | Transient error or rate limit; waiting until the next eligible retry time |
| `FAILED_PERMANENT` | Permission, configuration, or payload error requiring operator intervention |
| `UNKNOWN` | Timeout/connection loss leaving the application unsure whether Slack processed it |

For each send attempt, store event ID, method, destination, timestamp, attempt count, HTTP status, sanitized API `error`, and `channel`/`ts` results if present. Do not store access tokens, webhook URLs, or sensitive payloads in state tables or logs.

Retry rules should be separated by root cause:

- **429:** wait per `Retry-After`, then retry within bounds.
- **5xx and transient network errors:** exponential backoff with jitter, bounded attempts, and track `UNKNOWN` status if the request may have reached Slack.
- **`ok=false` due to scope, membership, auth, or data:** do not auto-retry the same request; transition to an error requiring configuration/permission or payload fixes.
- **Timeout after sending:** reconcile by event ID and business rules before replaying, as a message may already exist in Slack.

If using a queue, ensure an event cannot be replayed infinitely. When attempts are exhausted, move the event to a dead-letter queue or an intervention-required state and emit an appropriate operational signal.

## Web API Response Testing Checklist

- [ ] HTTP `200` with `ok: true` is recorded as success.
- [ ] HTTP `200` with `ok: false` is recorded as an API error, not success.
- [ ] `missing_scope`, `not_in_channel`, `channel_not_found`, and payload errors are classified separately.
- [ ] HTTP `429` reads `Retry-After` and does not resend before that time.
- [ ] HTTP `5xx` and timeouts follow a bounded retry policy.
- [ ] Timeouts after the request is sent are marked as unknown outcome to prevent duplicates.
- [ ] For `chat.postMessage`, `channel` and `ts` are persisted when `ok: true`.
- [ ] Error response bodies are still read when HTTP status is outside `2xx`.
- [ ] Logs do not contain tokens, webhook URLs, or sensitive content.
- [ ] Tests cover malformed JSON or missing `ok` field.

## Conclusion

HTTP status and the `ok` field answer two different questions. HTTP `200` only indicates the request received a successful HTTP-level response; JSON `ok: false` still means the Slack API method failed. A Java/Spring sender must read status, headers, and JSON body, classify errors by cause, honor `Retry-After` on `429`, and treat timeouts as unknown outcomes. Only mark `chat.postMessage` as sent when Slack returns `ok: true` with the required result fields, then store `channel` and `ts` for reconciliation or thread updates.

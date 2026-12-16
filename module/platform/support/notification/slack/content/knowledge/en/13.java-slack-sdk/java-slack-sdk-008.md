# Distinguishing IOException, SlackApiException, and Responses with ok=false

## Why Distinguish These Three Outcomes

When a Java/Spring application calls the Slack Web API using the Slack SDK for Java, a notification send can end in three common ways: an I/O error preventing the application from receiving a reliable response, an HTTP/API error represented by the SDK as `SlackApiException`, or Slack returning a normal response where the `ok` field is `false`.

These three cases differ in root cause and handling. If you collapse all of them into a single Slack send error and retry them identically, the application may futilely retry permission errors, ignore `Retry-After`, or create duplicate messages when the request reached Slack but the response was lost.

For `chat.postMessage`, outcomes must be inspected at both layers:

1. **HTTP and transport layer:** Whether the request reached Slack and received an HTTP response; whether status, headers, and connectivity had issues.
2. **Slack API method layer:** Whether the JSON response has `ok: true` or `ok: false`; on failure, the `error` field indicates the business cause.

```mermaid
flowchart TD
    A[Application calls Slack SDK] --> B{Response received?}
    B -->|No, I/O error| C[IOException]
    B -->|Yes, HTTP error| D[SlackApiException]
    B -->|Yes, normal HTTP response| E[ChatPostMessageResponse]
    E --> F{isOk()?}
    F -->|true| G[Save channel and ts, mark SENT]
    F -->|false| H[Read getError and classify API error]
    C --> I[Assess UNKNOWN outcome or transport error]
    D --> J[Read HTTP status, headers, and response body]
```

## `IOException`: Errors at the I/O or Transport Layer

`IOException` indicates that communication or reading/writing data encountered a problem. Depending on the HTTP client and SDK configuration, scenarios may include:

- Hostname resolution failure or inability to connect to Slack.
- Connection closed prematurely, reset, or TLS failure.
- Timeout while opening a connection or waiting for a response.
- Inability to read the response body due to connection drop.
- An I/O error occurring while processing response data.

In this case, the application may not have a complete Slack API response from which to read `ok` or `error`. Do not fabricate a Slack error code such as `not_in_channel` if Slack never returned that code.

### A Timeout Does Not Mean Slack Never Received the Request

A particularly important point with `chat.postMessage`: the request may have reached Slack and Slack may have posted the message, yet the connection dropped before the application received the response. The application observes an `IOException` or timeout while the message may already have appeared in the channel.

Therefore, a post-send timeout must be treated as an **unknown outcome** until reconciled. Retrying immediately can cause recipients to receive two identical alerts.

You should persist a delivery status such as `UNKNOWN`, associate the request with the source system's event ID, and reconcile per policy before replaying. If the method supports `client_msg_id`, a stable ID can be used for the corresponding send attempt; however, do not treat that field as an exactly-once guarantee for all scenarios.

### Example Catching `IOException`

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );

    // Check response.isOk() here.
} catch (IOException e) {
    deliveryRepository.markUnknown(eventId);
    logger.warn("Did not receive I/O response from Slack for event {}", eventId, e);
}
```

This code illustrates marking an unknown status. For errors that definitely occurred before the request was sent, the application may classify them as retryable connection errors; however, do not infer this solely from the exception type. Examine the failure phase, HTTP client behavior, and observable details.

Never log tokens, `Authorization` headers, webhook URLs, or full sensitive payloads in exception logs. If the logger prints stack traces, ensure the HTTP client does not include credentials in exception messages or request URLs.

## `SlackApiException`: The SDK Received an HTTP/API-Layer Error

`SlackApiException` is used by the Slack SDK for Java to represent an HTTP/API response that the SDK cannot process as a normal successful call. In typical usage, the exception holds HTTP response information so the application can inspect the status, headers, and body.

For example, Slack may return HTTP `429 Too Many Requests` when the application exceeds rate limits. The SDK may throw `SlackApiException` rather than returning a method response object. In that case, inspect the response attached to the exception to read the HTTP status and `Retry-After`.

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(messageText)
    );
    handleMethodResponse(response);
} catch (SlackApiException e) {
    // Inspect HTTP status, headers, and body from the response attached to the exception.
    // For HTTP 429, read Retry-After before scheduling a retry.
    handleHttpApiFailure(e);
} catch (IOException e) {
    handleTransportFailure(e);
}
```

Exact accessor names and response types depend on the Slack SDK version in use. Check the API of your pinned version to extract the response from `SlackApiException`; do not assume the exception always has the same structure or headers across all versions.

### Classifying by HTTP Status

When a raw response is available, inspect the status first before deciding on an action:

| HTTP Status | Common Meaning | Action |
|---|---|---|
| `429` | Slack rate limiting | Read `Retry-After`, enqueue the request, and retry after that interval |
| `5xx` | Transient service or gateway error | Bounded retry with backoff; for send operations, assess unknown-outcome risk |
| `401` or `403` | Authentication or access denied at the HTTP layer | Check token, app installation, scopes, and workspace policies; do not retry continuously |
| `400` | Invalid request or data fails endpoint requirements | Inspect body and parameters; fix request before resending |
| Other statuses | Unexpected HTTP response | Record status and sanitized response; consult method and SDK docs |

The Slack Web API may return an additional JSON body explaining the error. For diagnostics, retain the error code and necessary sanitized details, without logging tokens or customer data. For `429`, the `Retry-After` header is the basis for scheduling retries; never replace it with an immediate retry loop.

## Response with `ok=false`: Method Call Failed Even Though the SDK Returned an Object

The Slack Web API commonly uses the `ok` field in JSON to express method outcomes. For many business errors, Slack still returns HTTP `200 OK` with a body containing `ok: false`. In such cases, the SDK can deserialize the body into a response object, such as `ChatPostMessageResponse`, without throwing `SlackApiException`.

Example when the bot has not joined the channel:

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

A successful HTTP status only indicates that Slack returned a valid HTTP-layer response. The message posting operation failed. The application must check `response.isOk()` and read `response.getError()`.

### Example Inspecting the Response Object

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    String error = response.getError();
    handleSlackMethodError(error);
    return;
}

deliveryRepository.markSent(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

For `chat.postMessage`, mark `SENT` only after `isOk()` is `true`. Store the `channel` and `ts` returned by Slack so threads can be updated, or the exact message edited or deleted later. Never mark success merely because the method did not throw an exception.

### Common `ok=false` Errors

| `error` | Possible Cause | Resolution |
|---|---|---|
| `missing_scope` | Token lacks required OAuth scope for the method | Review scopes, approve, and authorize/reinstall the app per process |
| `not_in_channel` | Bot is not a member of the target channel | Verify channel and request bot invitation if policy permits |
| `channel_not_found` | Wrong channel ID, workspace mismatch, or token lacks access | Check destination configuration and token's workspace |
| `invalid_auth` or `token_revoked` | Invalid or revoked token | Check secrets and app installation state; do not retry with the same credential |
| `msg_too_long` | Content exceeds limit | Truncate or split content by design; do not resend unchanged payload |
| `invalid_blocks` | Block Kit payload has invalid schema or structure | Check payload, block types, and Slack limits |
| `is_archived` | Channel is archived | Select an active destination per routing policy |

Error codes depend on the method and may change. Use the Slack API documentation for the specific method as the authoritative reference; the table above is an illustrative classification guide, not an exhaustive list.

Permission, channel, or payload errors typically do not resolve themselves after a few seconds. Do not automatically retry these errors with the same request. Fix the root cause or escalate to operations.

## Comparing the Three Cases

| Indicator | `IOException` | `SlackApiException` | `ok=false` Response |
|---|---|---|---|
| Is there a complete Slack response? | Usually no; connection may drop before reading finishes | Usually has a raw HTTP response attached to the exception | Has a method response object |
| How to detect | Java I/O-layer exception | Slack SDK Java exception | `response.isOk()` returns `false` |
| Where to get error info | Exception and available transport details | HTTP status, headers, body in the response attached to the exception | `response.getError()` |
| Examples | DNS, TLS, timeout, connection reset | HTTP 429 or unsuccessful HTTP status | `missing_scope`, `not_in_channel`, `invalid_blocks` |
| Should retry immediately? | No; assess whether the request reached Slack | No; base decision on status and `Retry-After` | Usually no; fix permissions, destination, or payload first |

Key takeaway: `SlackApiException` is not a catch-all name for every `ok=false`. A method error returned in JSON with HTTP `200` usually resides inside the response object; an HTTP error may be thrown by the SDK as an exception. Inspect the right result layer.

## Building a Slack Sender Gateway with Error Classification

In a Spring application, consolidate SDK calls and outcome classification into a gateway. Business services should not need to understand every detail of HTTP client exceptions.

An internal result might include these statuses:

| Status | Meaning |
|---|---|
| `SENT` | Slack returned `ok=true`; channel and timestamp stored |
| `RETRY_WAIT` | Transient error or rate limit; next retry time determined |
| `FAILED_PERMANENT` | Permission, configuration, or payload error requiring a fix |
| `UNKNOWN` | Unclear whether Slack performed the operation, typically after timeout or lost response |

Abbreviated gateway example:

```java
public DeliveryResult send(String eventId, String channelId, String text) {
    try {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            return classifyMethodError(response.getError());
        }

        return DeliveryResult.sent(response.getChannel(), response.getTs());
    } catch (SlackApiException e) {
        return classifyHttpFailure(e);
    } catch (IOException e) {
        return DeliveryResult.unknown(eventId);
    }
}
```

This is an illustrative skeleton; `classifyMethodError` and `classifyHttpFailure` must read error codes, status, and headers matching your SDK version. In real implementations, do not turn every `IOException` into retryable or every `SlackApiException` into a permanent failure. Classify by request phase and the likelihood that Slack executed the operation.

### Retry Policy

- **HTTP 429:** Honor `Retry-After`; use a queue or scheduler, cap attempts, and prevent multiple workers from retrying simultaneously.
- **HTTP 5xx:** Can retry with exponential backoff and jitter; for `chat.postMessage`, account for the possibility Slack processed the request before failing.
- **Connection error before sending:** Can retry with backoff if certain the request never left the client.
- **Timeout or connection reset after sending:** Mark `UNKNOWN`, reconcile via event ID or business workflow before resending.
- **`ok=false` due to scope, membership, auth, or payload:** Do not retry unchanged requests; fix configuration, permissions, destination, or content.

Cap the number of attempts and maximum time an event stays in the queue. Once limits are exhausted, move it to a dead-letter queue or attention-required state with appropriate operational alerts.

## Safe Error Logging and Observability

Logs should help identify the error category without exposing credentials or sensitive content in observability data.

Log:

- Source system event ID or correlation ID.
- Slack API method, workspace ID, and permitted channel ID.
- Outcome category: `IO_ERROR`, `HTTP_ERROR`, `API_ERROR`, `SENT`, or `UNKNOWN`.
- HTTP status, sanitized `error` code, and `Retry-After` timestamp if present.
- Attempt count, processing duration, and final status.

Do not log bot tokens, user tokens, Signing Secrets, Incoming Webhook URLs, `Authorization` headers, `response_url`, or payloads containing personal data. If saving response bodies for diagnostics is necessary, store only filtered excerpts with restricted access and retention limits.

## Testing the Three Outcome Categories

Unit tests should simulate each outcome category to prove the gateway does not confuse transport errors with business errors.

| Test Scenario | Expected Outcome |
|---|---|
| SDK returns `ChatPostMessageResponse` with `ok=true` | Record `SENT`, save `channel` and `ts` |
| SDK returns `ok=false`, `missing_scope` | Record config/permission error; do not auto-retry |
| SDK returns `ok=false`, `not_in_channel` | Record destination/membership error; require config fix |
| SDK throws `SlackApiException` with HTTP 429 | Read `Retry-After`, transition to `RETRY_WAIT` |
| SDK throws `SlackApiException` with HTTP 5xx | Apply bounded backoff and evaluate unknown status |
| SDK throws `IOException` before request sent | Record transport error; retry per policy |
| SDK throws `IOException` after request may have reached Slack | Record `UNKNOWN`, reconcile before resending |
| Response JSON missing `ok` or unparseable | Record invalid response error; do not mark `SENT` |
| Exception log contains Authorization header | Test must fail; credentials must be redacted |

Use a mocked `MethodsClient` or gateway interface in unit tests to control responses and exceptions. Add integration tests against a staging workspace to verify tokens, scopes, channels, rate limits, and actual responses of the SDK version in use.

## Slack SDK Error Handling Checklist

- [ ] Check `response.isOk()` after every method call returning a response object.
- [ ] Read `response.getError()` when `ok=false`; do not treat HTTP 200 as business success.
- [ ] Catch and classify `SlackApiException`; inspect HTTP status, headers, and body.
- [ ] Read `Retry-After` when Slack returns HTTP 429.
- [ ] Catch `IOException` and distinguish pre-send connection failures from timeouts with unknown outcomes.
- [ ] Do not infinitely retry scope, auth, membership, channel, or payload errors.
- [ ] Mark `chat.postMessage` as succeeded only after `ok=true`; save `channel` and `ts`.
- [ ] Maintain event ID/correlation ID and `UNKNOWN` state to prevent duplicate sends after timeouts.
- [ ] Never log tokens, webhook URLs, Signing Secrets, or sensitive data.
- [ ] Test all three branches separately: IOException, SlackApiException, and `ok=false`.

## Conclusion

`IOException` reflects an I/O or transport failure and can leave the delivery outcome unknown. `SlackApiException` indicates the SDK received an HTTP/API response that must be handled as an error, such as HTTP 429 or 5xx; inspect the attached response for status and headers. A response with `ok=false` is a Slack method-level failure, commonly returned as an object even with HTTP 200; read `getError()` and fix the root cause. Properly distinguishing these three cases helps Java/Spring applications perform controlled retries, avoid duplicates, persist accurate states, and diagnose Slack incidents clearly.

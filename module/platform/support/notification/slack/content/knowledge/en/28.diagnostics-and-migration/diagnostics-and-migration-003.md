# HTTP 200 yet notification fails due to `ok=false`

When calling the Slack Web API, HTTP `200 OK` only indicates that Slack returned a successful HTTP response at the transport protocol layer. It does not guarantee that the business API method succeeded. The Slack Web API typically represents method outcome in the JSON body via the `ok` field: `true` means the method succeeded, whereas `false` indicates the method failed and is usually accompanied by an `error` code.

Consequently, a Java/Spring application that checks only the HTTP status code can mistakenly record a failed notification as delivered. For example, `chat.postMessage` returning HTTP 200 with `{"ok":false,"error":"not_in_channel"}` means the request reached Slack and received a normal HTTP response, yet the message was not posted. You must verify the API-level result before updating delivery state, and classify the error to decide whether to fix configuration, fix the payload, or retry.

## 1. Distinguish HTTP success from Slack API success

A Slack Web API call has at least two result layers:

| Layer | Question | Example |
|---|---|---|
| HTTP transport | Did the request receive a valid HTTP response? | `200`, `429`, `500` |
| Slack API method | Did the method complete successfully per Slack's contract? | JSON `ok: true` or `ok: false` |

Example of a successful method call:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1797163200.000100",
  "message": {
    "text": "Release completed."
  }
}
```

Example of a failed method despite HTTP success:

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

In the second example, no new message was confirmed as posted. If the application only checks `statusCode == 200`, it will record the wrong delivery state, skip retries, or fail to notify the owner.

The handling rule is:

1. Check the HTTP status and headers.
2. If the body is Slack Web API JSON, parse the body and check `ok`.
3. Consider the method successful only when `ok == true` and the response includes the fields required by the method.
4. If `ok == false`, read `error` and classify by root cause.
5. Retry only if the error is determined to be transient and the retry policy permits it.

Do not collapse both layers into a single boolean such as `httpSuccess`. Store the HTTP status and API result separately for diagnostics.

## 2. `ok` is the primary outcome of the Slack Web API

In a Slack Web API JSON response, `ok` is a boolean indicating whether the method succeeded or failed:

- `ok: true`: Slack confirms the method succeeded per the API contract.
- `ok: false`: the method failed; the `error` field usually contains the error code.

Some methods also return helpful details such as `channel`, `ts`, `file`, `message`, `needed`, `provided`, or `response_metadata`. Those fields are method-dependent. Do not assume all responses share the same schema.

For `chat.postMessage`, when `ok: true`, the application usually needs to store `channel` and `ts` to reference the message later. If `ok: false`, do not write a dummy `ts` or mark the notification as sent. If the response succeeds yet lacks mandatory fields per the method contract, treat it as a response anomaly requiring investigation rather than guessing data.

### `warning` does not turn `ok: true` into a failure

Slack can return a successful response accompanied by a warning. For example:

```json
{
  "ok": true,
  "warning": "missing_charset",
  "response_metadata": {
    "warnings": ["missing_charset"]
  }
}
```

This method still succeeded. The application should log the warning so the request or header can be fixed, but must not transition the delivery to failed or retry merely because of a warning.

## 3. Common `ok=false` errors when sending notifications

Exact `error` codes depend on the method and may evolve. The table below lists common error groups when posting messages or interacting with Slack:

| `error` | Common cause | Action |
|---|---|---|
| `not_in_channel` | Bot/user token lacks permission to post to that conversation or the bot has not joined the channel | Check channel membership and scopes; invite the bot to the channel if needed |
| `channel_not_found` | Wrong channel ID, workspace mismatch, or the app cannot access the conversation | Check installation, channel ID, and access permissions |
| `missing_scope` | Token lacks the OAuth scope required for the method | Inspect `needed`/`provided`, add the scope, and complete reauthorization/reinstall |
| `invalid_auth`, `not_authed` | Token missing, invalid, or not sent properly | Check token type, secret store, and `Authorization` header |
| `token_revoked` | Token has been revoked | Stop using that token; handle revocation or re-run OAuth for the installation |
| `invalid_arguments` | Invalid method parameters | Fix request builder and input data |
| `invalid_blocks` | Invalid Block Kit JSON or schema violation | Validate block types, text objects, elements, and limits |
| `msg_too_long` | Text or message content exceeds limits | Shorten content or move details to an application link |
| `is_archived` | Conversation is archived | Select an active channel per policy |
| `no_permission`, `restricted_action` | Workspace or resource policy prohibits the operation | Check admin permissions, app policies, and membership |
| `internal_error`, `service_unavailable` | Potentially transient server-side error | Bounded retry per policy and per method |
| `ratelimited` | Method is rate-limited | Check HTTP status/headers and honor `Retry-After` if returned |

Do not treat this list as exhaustive. Consult the specific method reference to understand the error codes supported by that method. Some errors share the same HTTP appearance while having different root causes and recovery paths.

## 4. Classify errors before deciding to retry

Retries only help when the cause can resolve on its own. Resending a request will not fix a bad token, missing scope, nonexistent channel, or malformed Block Kit payload.

You can classify errors into internal categories:

| Category | Examples | Retry? | Action required |
|---|---|---|---|
| Authentication | `invalid_auth`, `not_authed`, `token_revoked` | Do not retry with same credential | Retire token, check rotation/revocation and reauthorization |
| Authorization/configuration | `missing_scope`, `not_in_channel`, `no_permission` | Do not retry until configuration changes | Fix scopes, membership, or workspace policy |
| Destination | `channel_not_found`, `is_archived` | Do not retry as-is | Fix channel mapping or target destination |
| Payload | `invalid_arguments`, `invalid_blocks`, `msg_too_long` | Do not retry as-is | Fix template, data, or Block Kit structure |
| Rate limit | HTTP 429, method-returned rate-limit error | Yes, after permitted delay | Read `Retry-After`, update bucket, and use delayed queue |
| Transient service | `internal_error`, `service_unavailable` | Bounded | Backoff, jitter, retry budget, and TTL |
| Unknown | Unrecognized error code | Do not retry infinitely | Record, dead-letter, or escalate for analysis |

The classifier must preserve the original error code. Do not treat every unknown error as transient; doing so causes workers to endlessly retry requests that can never succeed.

### Example classifier in Java

```java
public enum SlackFailureKind {
    AUTHENTICATION,
    AUTHORIZATION,
    DESTINATION,
    INVALID_PAYLOAD,
    RATE_LIMIT,
    TRANSIENT,
    UNKNOWN
}

public final class SlackErrorClassifier {
    private SlackErrorClassifier() {}

    public static SlackFailureKind classify(String error) {
        if (error == null || error.isBlank()) {
            return SlackFailureKind.UNKNOWN;
        }

        return switch (error) {
            case "invalid_auth", "not_authed", "token_revoked" ->
                SlackFailureKind.AUTHENTICATION;
            case "missing_scope", "not_in_channel", "no_permission",
                 "restricted_action" -> SlackFailureKind.AUTHORIZATION;
            case "channel_not_found", "is_archived" ->
                SlackFailureKind.DESTINATION;
            case "invalid_arguments", "invalid_blocks", "msg_too_long" ->
                SlackFailureKind.INVALID_PAYLOAD;
            case "ratelimited" -> SlackFailureKind.RATE_LIMIT;
            case "internal_error", "service_unavailable" ->
                SlackFailureKind.TRANSIENT;
            default -> SlackFailureKind.UNKNOWN;
        };
    }
}
```

This example uses a Java 17 switch expression. If the project targets Java 8/11, write an equivalent switch statement or map. Error codes must be verified against the Slack method in use; add method-specific codes as needed rather than copying this classifier as an immutable universal list for all methods.

## 5. Read `ok` using the Slack Java SDK

The Slack Java SDK provides dedicated response models for each Web API method. For example, `chat.postMessage` returns `ChatPostMessageResponse`, which typically exposes `isOk()`, `getError()`, `getChannel()`, and `getTs()`.

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text(messageText));

if (!response.isOk()) {
    String error = response.getError();
    SlackFailureKind kind = SlackErrorClassifier.classify(error);

    deliveryRepository.markApiFailure(
        notificationId,
        200,
        error,
        kind.name()
    );

    retryPolicy.handleApiFailure(notificationId, kind, error);
    return;
}

if (response.getChannel() == null || response.getTs() == null) {
    deliveryRepository.markResponseAnomaly(notificationId);
    return;
}

deliveryRepository.markAccepted(
    notificationId,
    response.getChannel(),
    response.getTs()
);
```

`deliveryRepository` and `retryPolicy` are internal abstractions. The example intentionally passes HTTP status `200` into the failure record to highlight that HTTP success can still be an API failure; in production code, capture the status from transport metadata if needed instead of hardcoding it. Accessors and response types can vary across SDK versions, so verify against the Javadoc of your pinned dependency.

Do not write:

```java
if (httpResponse.getStatusCode().is2xxSuccessful()) {
    deliveryRepository.markAccepted(notificationId);
}
```

That code checks only the HTTP layer and will erroneously mark `ok:false` responses as delivered.

## 6. Separate API errors from transport errors in Java

An SDK call can encounter two distinct failure modes:

- Slack returns an HTTP response with parseable JSON where `ok` is `false`.
- The request fails to receive a valid response due to timeout, DNS, TLS, connection reset, or an HTTP status outside the success range.

With the Slack Java SDK, a method call can return a response model when Slack responds with HTTP 200—including `ok:false`—while unexpected transport/HTTP errors may be represented as exceptions such as `IOException` or `SlackApiException`, depending on the method and SDK version.

General skeleton:

```java
try {
    ChatPostMessageResponse response = methods.chatPostMessage(req -> req
        .channel(channelId)
        .text(messageText));

    if (!response.isOk()) {
        handleSlackApiFailure(response.getError());
        return;
    }

    markAccepted(response.getChannel(), response.getTs());
} catch (SlackApiException e) {
    // HTTP/API transport response not handled by the SDK as a normal response model.
    handleHttpFailure(e);
} catch (IOException e) {
    // No definitive response received: may require UNKNOWN state.
    handleTransportFailure(e);
}
```

This is a general handling pattern; exact exception signatures depend on the method and SDK version. If the transport layer exposes status/headers/body from the exception, store redacted copies. Never log full exceptions or response bodies if they may contain tokens or sensitive content.

### Timeouts differ from `ok:false`

When Slack returns `ok:false`, the application received a definitive method failure and can classify it by error code. When a request times out after sending, the application cannot know for sure whether Slack received and processed the request. That is an `UNKNOWN` state and should not immediately be lumped into `FAILED_PERMANENT` or `RETRY_SCHEDULED`.

With `chat.postMessage`, retrying a timed-out request can create duplicate messages if Slack posted the message and only the response was lost. Use an internal correlation ID, record attempt state, and establish a reconciliation procedure when the method supports reading history/replies. Do not assume the Web API provides a universal idempotency key for all message posts.

## 7. Check raw JSON when not using the SDK

If the application calls the Web API using `WebClient`, `RestClient`, or a custom HTTP client, parse the body and explicitly verify `ok`.

Example using Jackson:

```java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode okNode = root.get("ok");

if (okNode == null || !okNode.isBoolean()) {
    throw new SlackProtocolException("Slack response is missing boolean 'ok'");
}

if (!okNode.booleanValue()) {
    String error = root.path("error").asText(null);
    handleSlackApiFailure(error);
    return;
}

handleSlackApiSuccess(root);
```

Do not use `root.path("ok").asBoolean(true)` because defaulting to `true` turns a response missing the field into a false success. If `ok` is absent, has the wrong type, or the body fails to parse, treat it as an anomalous response requiring a protocol/unknown outcome.

Never construct JSON by string concatenation. Use a serializer for requests and a parser for responses to properly handle quotes, backslashes, newlines, and Unicode.

## 8. Distinguish Slack Web API from Incoming Webhooks

Do not apply the Web API `ok` parser to every Slack sending mechanism.

| Characteristic | Slack Web API | Incoming Webhooks |
|---|---|---|
| Example endpoint | `chat.postMessage` | Webhook URL issued upon app installation |
| Typical success body | JSON `{"ok":true,...}` | Text body `ok` |
| API failure | JSON `{"ok":false,"error":"..."}` which may arrive with HTTP 200 | Error HTTP status and text body like `invalid_payload` or a specific webhook code |
| Parser | JSON response model and `isOk()` check | HTTP status/text body per webhook contract |
| Response data | May include `channel`, `ts`, `response_metadata` | Does not share the Web API `ok/error` schema |

Example successful Incoming Webhook response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
```

```text
ok
```

For webhooks, validate HTTP status and plain-text body per the webhook contract. Do not deserialize the text body `ok` as a Web API JSON response. Likewise, do not expect an Incoming Webhook to return `channel` and `ts` like `chat.postMessage`.

## 9. Read `needed`, `provided`, and `response_metadata`

Some errors include extra diagnostic fields. For example, `missing_scope`:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

`needed` specifies the required scope; `provided` reports the scopes the token currently holds per the response. Use these fields to determine how to fix permissions. Simply adding the scope in Slack app configuration is not enough for an existing token to gain the new permission; OAuth consent/reinstallation may be required by the workflow.

`response_metadata` can contain `warnings`, `messages`, or method-specific fields. It supplements diagnostics and does not replace `ok` and `error`. Check for nulls before reading metadata since not every response includes this object.

If `ok:true` arrives with a warning, mark the method successful and record the warning separately. If `ok:false` arrives with messages, keep the error code as the primary classification signal; messages only provide extra context.

## 10. Delivery state model to prevent false success

Store delivery state using an explicit lifecycle instead of a single `sent=true/false` column.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT
    IN_FLIGHT --> ACCEPTED: HTTP response + ok true
    IN_FLIGHT --> FAILED_PERMANENT: ok false, config/payload error
    IN_FLIGHT --> RETRY_SCHEDULED: transient error or 429
    IN_FLIGHT --> UNKNOWN: timeout / indeterminate response
    RETRY_SCHEDULED --> IN_FLIGHT: due and retry budget remaining
    RETRY_SCHEDULED --> DEAD_LETTER: retry budget or TTL exhausted
    UNKNOWN --> ACCEPTED: reconciliation confirms posted
    UNKNOWN --> RETRY_SCHEDULED: confirmed no side effect and retry allowed
```

State meanings:

- `ACCEPTED`: Slack confirmed the method succeeded. For `chat.postMessage`, persist the returned `channel` and `ts`.
- `FAILED_PERMANENT`: non-self-healing error such as payload, scope, or destination; requires human intervention.
- `RETRY_SCHEDULED`: recoverable error with a scheduled retry timestamp and retry budget.
- `UNKNOWN`: insufficient evidence to conclude whether Slack processed the request.
- `DEAD_LETTER`: job exhausted its retry policy or requires manual investigation.

`ACCEPTED` does not mean recipients read or saw the message. It only means Slack accepted the operation per the API response. If business workflows require confirmation that a user received or read a message, build a dedicated interactive workflow.

## 11. Retry policy for `ok=false`

Do not retry simply because the HTTP status is 200 or because `ok` is false. Use the error classifier:

### Do not retry as-is

- `invalid_auth`, `not_authed`, `token_revoked`.
- `missing_scope`, `not_in_channel`, `no_permission`.
- `channel_not_found`, `is_archived`.
- `invalid_arguments`, `invalid_blocks`, `msg_too_long`.

These errors require fixing tokens, permissions, destinations, or payloads. Once the underlying cause is fixed, the job can be intentionally retried/replayed; never let workers repeatedly resend the exact same failing request.

### Bounded retry allowed

- HTTP 429: read `Retry-After` from the HTTP response headers and do not call again before the requested time.
- Transient service errors such as `internal_error` or `service_unavailable`, when the method reference and response indicate the operation can be retried.
- Connection errors occurring before the request is sent, if the transport can determine with certainty that the request never reached Slack.

For HTTP 200 + `ok:false` with a rate-limit error, use any rate-limit details and headers present in the response. Do not assume every `ratelimited` error carries identical headers or semantics across methods; verify against method documentation and observed responses.

### Use backoff and a retry budget

For transient errors without `Retry-After`, use exponential backoff with jitter and cap both attempt count and total duration. Store `attempt_count`, `next_attempt_at`, `expires_at`, and `last_error`. Never block workers in `Thread.sleep()`; place jobs in a delayed queue so workers can process other work.

For message creation, weigh duplicate risk when outcomes are unclear. Only retry once errors are classified or an appropriate idempotency/reconciliation workflow is in place.

## 12. How to log for diagnosing HTTP 200 / `ok=false`

Logs must allow operators to pinpoint root causes without exposing credentials or customer data.

Record structured fields:

- Slack method, e.g., `chat.postMessage`.
- HTTP status.
- `ok` if parseable.
- `error` code and failure kind.
- Request ID from response headers if exposed by the transport.
- Internal workspace/channel alias.
- Notification ID/correlation ID.
- Attempt number, retry decision, and `next_attempt_at`.
- SDK version and app release version.
- Delivery state before/after.

Do not log:

- Bot Token, User Token, App-level Token, Signing Secret, or `Authorization` header.
- Incoming Webhook URL.
- Full message content if it contains customer/sensitive data.
- Unredacted raw response/request bodies.
- File bytes, upload URLs, or session secrets.

Do not use arbitrary `error` strings or message bodies as high-cardinality metric labels. Metrics should use method, delivery mode, error class, HTTP status, and priority with controlled value sets.

## 13. Metrics and alerts for API-level failures

Track HTTP success separately from Slack API success:

| Metric | Purpose |
|---|---|
| `slack_http_responses_total{method,status}` | Count responses by HTTP status |
| `slack_api_results_total{method,ok,error_class}` | Count method success/failure |
| `slack_delivery_accepted_total{method}` | Count notifications accepted by Slack |
| `slack_delivery_failed_total{method,error_class}` | Count undeliverable failures |
| `slack_delivery_retry_total{method,reason}` | Count retry attempts |
| `slack_delivery_unknown_total{method}` | Indeterminate outcomes |
| `slack_queue_oldest_age_seconds` | Age of the oldest waiting job |
| `slack_api_warning_total{method,warning}` | Warnings recorded |

Configure alerts when HTTP 2xx coincides with a rising `ok:false` rate. That is the exact signal missed by dashboards that inspect only HTTP status. Slice by method and installation alias to distinguish a single workspace's scope issue from a system-wide payload bug.

Do not place tokens, personal user IDs, message text, or webhook URLs into metric labels. For workspaces/channels, use aliases or IDs bounded by cardinality and data policies.

## 14. Testing to prevent false success marking

Unit and contract tests must cover at least:

- HTTP 200 + `ok:true` is marked `ACCEPTED`.
- HTTP 200 + `ok:false` + `not_in_channel` is not marked accepted.
- HTTP 200 + `ok:false` + `missing_scope` is classified as configuration/authorization.
- HTTP 200 + `ok:false` + `invalid_blocks` is not retried as-is.
- HTTP 200 + `ok:false` + `internal_error` goes through bounded transient policy.
- HTTP 429 reads `Retry-After` and does not retry early.
- HTTP 5xx and `IOException` are distinguished from API-level `ok:false`.
- Non-JSON bodies, malformed JSON, or responses missing boolean `ok` are never marked accepted.
- `ok:true` with warnings still succeeds and records the warning.
- `ok:true` missing mandatory method-specific fields is recorded as a response anomaly.
- Incoming Webhook `200` + body `ok` is handled per the webhook contract.
- Incoming Webhook body `invalid_payload` is not parsed as Web API JSON.
- Timeouts after sending are not marked definitively failed or blindly retried.
- Logs and metrics contain no tokens, webhook URLs, or sensitive content.

Example test for HTTP 200 with API failure:

```java
@Test
void http200WithOkFalseMustNotBeMarkedAccepted() {
    ChatPostMessageResponse response = new ChatPostMessageResponse();
    response.setOk(false);
    response.setError("not_in_channel");

    deliveryHandler.handle(response, notificationId);

    verify(deliveryRepository).markApiFailure(
        notificationId,
        200,
        "not_in_channel",
        "AUTHORIZATION"
    );
    verify(deliveryRepository, never()).markAccepted(any(), any(), any());
}
```

Setter names and direct instantiation of response models depend on the SDK version. You can deserialize JSON fixtures into `ChatPostMessageResponse` to test closer to the real serializer. `deliveryHandler` is an internal service where both state transitions and retry decisions should be verified.

## 15. Investigation workflow when dashboards show HTTP 200 but no message

1. Look up the notification ID/correlation ID in the delivery store.
2. Identify the Slack method and delivery mode (Web API or Incoming Webhook).
3. Read HTTP status, response content type, and request ID if available.
4. If Web API JSON, check boolean `ok` before reading `error`.
5. If `ok:false`, classify the error code and inspect `needed`, `provided`, or metadata if present.
6. Check workspace, token type, scopes, channel membership, and channel state.
7. If the payload is invalid, reproduce the template in a test and validate Block Kit before resending.
8. If rate-limited, inspect `Retry-After`, buckets, and retry timing.
9. If a transient service error occurred, inspect retry budget, TTL, and dead-letter status.
10. If timed out or indeterminate, reconcile before sending a new message.
11. Update status and tickets with redacted error code, method, and request ID.

Never write "HTTP 200 so Slack delivered it" in an incident report without checking `ok`. Use precise phrasing: "HTTP response succeeded, Slack API method returned error `...`" or "Slack confirmed method success (`ok:true`)."

## 16. Runbook for resolving common errors

| Error | Check | Remediation |
|---|---|---|
| `not_in_channel` | Is the bot in the channel? Is the right workspace token used? | Invite the bot to the channel or update routing/membership per policy |
| `channel_not_found` | Does the ID match the workspace? Is the channel archived? | Fix mapping and check access permissions |
| `missing_scope` | What are `needed` and `provided`? | Update scopes, OAuth consent/reinstall, and token store |
| `invalid_auth`/`token_revoked` | Token version, expiry, revocation events, and installation status | Retire the bad token; refresh or reauthorize via proper workflow |
| `invalid_blocks` | Are block types, text objects, actions, and limits valid? | Fix template and run contract tests |
| `msg_too_long` | Which text/blocks exceed limits? | Shorten and move details to an application link |
| `ratelimited`/429 | `Retry-After` header, method/workspace/channel bucket | Set `blocked_until` and place job in delayed queue |
| `internal_error` | Failure rate by method, Slack request ID, and timestamp | Bounded retry; watch for duplicates and dead-letters |

After remediation, replay jobs only when the notification is still relevant, the installation remains active, and the prior state was not already accepted. Never blindly replay an entire dead-letter queue.

## 17. References

- [Slack: Web API](https://docs.slack.dev/web-api/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Java SDK: Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 18. Key takeaways

HTTP `200 OK` does not prove a Slack Web API method succeeded. With the Web API, always verify boolean `ok`; if `false`, read `error` and classify by authentication, authorization, destination, payload, rate limit, or transient service. Do not retry configuration/payload errors as-is. On 429, honor `Retry-After`; on timeouts after sending, transition to `UNKNOWN` and reconcile to avoid duplicates.

In Java/Spring, use `isOk()`/`getError()` on Slack Java SDK response models or parse JSON explicitly rather than checking only HTTP status. Separate API-level failures from transport errors, keep `warning` separate when `ok:true`, and use a distinct parser for Incoming Webhooks. Record delivery state, metrics, and logs by method/error code without exposing credentials. This approach prevents false-success recording and ensures notifications are fixed or retried for the right reason.

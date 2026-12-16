# Reading HTTP status, error, warnings, and response_metadata

When calling the Slack Web API from Java/Spring, results must be read across multiple layers. The HTTP status indicates how the request was handled at the HTTP layer; the `ok` and `error` fields in JSON indicate whether the Slack API method executed successfully; `warning` and `response_metadata` provide diagnostic information or additional data. If you only check for HTTP 200, the application can mark a failed operation as successful. Conversely, if you treat every warning as an error, the application may retry unnecessarily and generate noise.

The core rule is **check transport first, then check the API result, and only then handle warnings and metadata**. Do not collapse these fields into a single boolean. Each field answers a different question and must be recorded according to its exact semantics.

## 1. Four layers of information in a response

A Slack Web API response may contain the following information:

| Component | Question it answers | Examples |
|---|---|---|
| HTTP status | Did the HTTP request/response succeed at the transport/protocol layer? | `200`, `429`, `500` |
| `ok` | Did the Slack API method complete successfully? | `true` or `false` |
| `error` / `warning` | If the method failed or produced a warning, which code was returned? | `missing_scope`, `invalid_arguments`, `missing_charset` |
| `response_metadata` | Is there additional information for diagnostics, warnings, or pagination? | `warnings`, `messages`, `next_cursor` |

The fields in the table do not always appear together. For example, a successful response may omit `error`; a non-paginated method may omit `next_cursor`; a response without warnings may omit `warning` and `response_metadata` altogether.

## 2. HTTP status does not replace `ok`

The Slack Web API usually returns a JSON response with `ok` and `error`. Many method-level errors are represented in JSON even when the HTTP status is `200 OK`.

Example of a successful operation:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000200",
  "message": {
    "text": "Release completed."
  }
}
```

Example of an API error where HTTP is still 200:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Therefore, checking `statusCode == 200` is not enough. For the Slack Web API, you must also confirm that the response body has `ok: true`. If `ok: false`, handle the `error` code according to its root-cause category even when the HTTP status is 200.

Conversely, HTTP `429` is a rate-limit signal at the HTTP layer. Read the `Retry-After` header and schedule a retry according to the duration Slack requests. HTTP `5xx` errors are usually service or intermediary errors that may be transient; retry with bounds. HTTP `4xx` may come from Slack, a reverse proxy, an API gateway, or a WAF, so inspect the response body and origin before classifying.

### Quick HTTP status reference table

| HTTP status | Meaning at the HTTP layer | Initial action |
|---|---|---|
| `2xx` | The server returned a successful HTTP response | For Web API, parse JSON and check `ok`; do not automatically mark as accepted |
| `400` | Invalid request at the HTTP or gateway layer | Read the body; inspect method, parameters, and payload |
| `401` | Request rejected due to authentication at the HTTP layer | Check token/headers and gateway layer; do not retry as-is |
| `403` | Request forbidden by permissions or policy | Check scopes, membership, workspace policy, or proxy |
| `404` | Endpoint/target does not exist or is hidden due to permissions | Check URL, method, workspace, channel, and installation |
| `429` | Rate limit | Read `Retry-After`, delay requests, and throttle the bucket |
| `5xx` | Server-side or intermediary infrastructure error | Retry with bounds, backoff, and jitter |

This is general guidance for HTTP. Slack may return certain business errors as HTTP 200 with `ok: false`; do not infer Slack error codes solely from the status.

## 3. Reading `ok` and `error` in the Slack Web API

`ok` is the primary result at the Slack API method level:

- `ok: true`: the method executed successfully according to the API contract.
- `ok: false`: the method did not complete; the `error` field usually provides an error code for classification.

Some common errors:

| `error` | Common meaning | Handling approach |
|---|---|---|
| `invalid_auth` / `not_authed` | Token is missing, wrong, or not sent properly | Check token type and secret source |
| `token_revoked` | Token has been revoked | Reinstall the app or issue new credentials per workflow |
| `missing_scope` | Token lacks the required OAuth scope | Add the minimum scope, reinstall the app, and load the new token |
| `channel_not_found` | Wrong channel ID, workspace mismatch, or app lacks access | Check installation, channel ID, and membership |
| `not_in_channel` | Bot is not a member of the channel | Ask channel owner to add the bot; stop retrying until permissions are fixed |
| `invalid_arguments` | Invalid parameters | Fix request builder or input data |
| `invalid_blocks` | Invalid Block Kit payload | Check schema, block types, and length limits |
| `ratelimited` | Method is rate-limited | Read HTTP 429/`Retry-After`; do not resend immediately |
| `internal_error` / `service_unavailable` | Potentially transient service error | Retry with bounds and monitor error rate |

Specific error codes depend on the method and may change across APIs. Use the documentation of the method being called as the authoritative source, store the original error code for diagnostics, and maintain an updatable classifier. Do not assume the list above is exhaustive.

### Example `ok: false` response

```json
{
  "ok": false,
  "error": "not_in_channel",
  "response_metadata": {
    "messages": [
      "The app is not a member of the conversation."
    ]
  }
}
```

In this example, `response_metadata.messages` provides additional information; the decisive code for error classification remains `error: not_in_channel`. Metadata does not turn an error into a warning, nor does it replace fixing membership.

## 4. `warning` does not mean `error`

Slack may return a warning in a response even when the method succeeds. Warnings usually indicate something in the request that needs attention, such as suboptimal headers or parameters, a soon-to-be-deprecated field, or legacy compatibility behavior.

Example:

```json
{
  "ok": true,
  "warning": "missing_charset",
  "response_metadata": {
    "warnings": [
      "missing_charset"
    ]
  }
}
```

Here `ok: true` indicates the method succeeded. `warning` and `response_metadata.warnings` indicate the request has a warning. Do not change the delivery status to `FAILED` solely because of a warning; also do not ignore warnings indefinitely.

Some warnings may simply be request formatting issues, such as a missing or extra charset. Other warnings may signal a deprecated method/field or an upcoming behavior change. Record warnings, classify their severity, and create work items to fix the request or upgrade the integration when needed.

### Do not retry solely because of a warning

Retrying the same request does not eliminate the cause of a warning and can cause side effects if the method creates messages or files. Only retry when there is a genuinely recoverable error, such as HTTP 429 or a transient service error. For an `ok: true` response with a warning, normally record the successful outcome and emit the warning to telemetry/diagnostic logs.

## 5. What does `response_metadata` contain?

`response_metadata` is an auxiliary object in some Slack responses. Its contents depend on the method and situation; not every response contains the same fields.

Common fields include:

| Field | Purpose | Usage |
|---|---|---|
| `warnings` | List of warning codes | Record and treat as diagnostics; do not automatically treat as a delivery failure |
| `messages` | Additional diagnostic details | Use to aid investigation; does not replace `ok`/`error` |
| `next_cursor` | Cursor to fetch the next page of results | Pass the exact cursor to the next request if the method supports pagination |

Example metadata for a paginated response:

```json
{
  "ok": true,
  "channels": [
    {"id": "C0123456789", "name": "support"}
  ],
  "response_metadata": {
    "next_cursor": "dGVhbTpDMDYxRkE1UEI="
  }
}
```

`next_cursor` is neither an error code nor a numeric offset. Keep the cursor string intact and pass it in the cursor parameter of the next call. The cursor may be empty when there are no more pages. Do not decode or construct cursors by concatenating strings.

### Metadata may be absent

Do not write code assuming `response_metadata` is always present. If a method is not paginated or has no warnings, this object may be `null` or absent from the JSON. Check for null before accessing `warnings`, `messages`, or `next_cursor`.

### Metadata is not HTTP headers

`response_metadata` lives in the Slack API JSON body. Headers such as `Retry-After`, `Content-Type`, `X-Slack-Req-Id`, or proxy headers live in the HTTP response. These two data sources are distinct:

- Read `Retry-After` from HTTP headers for rate-limit throttling.
- Read `ok`, `error`, `warning`, and `response_metadata` from the JSON body to understand the API result.
- Record the request ID from headers if present to correlate investigations with Slack/infrastructure logs.

Do not look for `Retry-After` inside `response_metadata`, and do not treat `next_cursor` as an HTTP header.

## 6. Distinguishing Web API from Incoming Webhooks

Do not apply the same response parser to every Slack delivery mechanism.

| Characteristic | Slack Web API | Incoming Webhooks |
|---|---|---|
| Request | Call a method such as `chat.postMessage` with a token | POST JSON to a configured webhook URL |
| Typical success response | HTTP 200 and JSON `ok: true` | HTTP 200 and text body `ok` |
| Business error | Usually JSON `ok: false`, `error` | Usually HTTP status and text body such as `invalid_payload` |
| Warning/metadata | May include `warning`, `response_metadata` | Does not use Web API `ok/error/response_metadata` structure |
| Rate limit | HTTP 429 and `Retry-After` | Check HTTP status/headers of the webhook response |
| Java SDK model | Method-specific response model, e.g., `ChatPostMessageResponse` | `WebhookResponse` with code, message, body |

For Incoming Webhooks, the Java SDK `WebhookResponse` provides status code, reason phrase, and body text. Do not look for `isOk()`, `getError()`, or `getResponseMetadata()` on this model as you would when reading a Web API response. Check the code/body according to the webhook contract.

## 7. Reading responses with the Slack Java SDK

The Slack Java SDK generates a dedicated response model for each method. For example, `chat.postMessage` returns `ChatPostMessageResponse`; Web API models typically expose `isOk()` and `getError()`, along with method-specific fields.

Example result handling:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Release completed."));

if (!response.isOk()) {
    String error = response.getError();
    // Pass error through classifier: transient, permanent, or configuration.
    throw new SlackDeliveryException(error);
}

// The API accepted the operation. Warnings, if any, must be recorded separately.
String warning = response.getWarning();
if (warning != null && !warning.isBlank()) {
    log.warn("Slack API returned warning: {}", warning);
}

var metadata = response.getResponseMetadata();
if (metadata != null) {
    var warnings = metadata.getWarnings();
    var messages = metadata.getMessages();
    var nextCursor = metadata.getNextCursor();
    // Handle per method: diagnostics, pagination, or telemetry.
}
```

This is an illustrative pattern based on accessors commonly found in current Slack Java SDK response models. Class names, metadata types, and getters may vary by dependency version or method. Check the Javadoc of your pinned version; do not assume every response model has `getNextCursor()` or that every method returns a cursor.

For Java 8, replace `var` with the concrete types declared in the SDK. Do not log the entire response object if it contains user content or sensitive data.

### When the SDK does not expose HTTP headers

Method-level response models usually focus on the JSON body. To handle 429s, obtain the HTTP status and `Retry-After` from the HTTP transport layer if the SDK abstraction does not expose these headers. You can configure an HTTP client/interceptor or wrapper via the SDK version's extension points. Do not infer `Retry-After` from `response_metadata`.

If the call throws `SlackApiException` or `IOException`, distinguish API/response errors from transport errors. Capture status, body, and headers if available; if a timeout occurs after the request was sent, the outcome may be `UNKNOWN` rather than a confirmed failure.

## 8. Handling warnings responsibly

Warnings should not be ignored completely. The application needs to collect warnings to detect outdated request formats or behaviors that may change in the future.

An appropriate workflow:

1. Read top-level `warning` if present.
2. Read `response_metadata.warnings` if metadata exists.
3. Normalize warnings into a list of codes for easy counting and tracking.
4. Log warnings at an appropriate level without logging tokens or sensitive payloads.
5. Group warnings by Slack method and application version.
6. Create remediation tasks when warnings relate to deprecated behavior, incorrect headers, or legacy parameters.
7. Do not retry a request solely for a warning if `ok: true`.

Illustrative helper example:

```java
static List<String> collectWarnings(SlackApiResponse response) {
    List<String> result = new ArrayList<>();

    if (response.getWarning() != null && !response.getWarning().isBlank()) {
        result.add(response.getWarning());
    }

    ResponseMetadata metadata = response.getResponseMetadata();
    if (metadata != null && metadata.getWarnings() != null) {
        result.addAll(metadata.getWarnings());
    }

    return result.stream().distinct().collect(Collectors.toList());
}
```

`SlackApiResponse` and `ResponseMetadata` here represent SDK response/metadata types; package names and availability of a common interface depend on the version. If response models do not share a base type in the project, write per-method adapters or create an internal interface to normalize the data.

Do not convert warnings into exceptions just to share a single error-handling branch. If serious warnings must block a release, define an explicit policy per warning code and method instead of treating every warning as fatal.

## 9. Using `response_metadata` for pagination

Some methods return large lists across multiple pages. In such cases, `response_metadata.next_cursor` contains the cursor for the next page. The application must keep calling the method with this cursor until the cursor is empty or no next page remains.

Logic example:

```java
String cursor = null;
do {
    String pageCursor = cursor;
    ConversationsListResponse page = methods.conversationsList(req -> req
        .limit(200)
        .cursor(pageCursor));

    if (!page.isOk()) {
        throw new SlackDeliveryException(page.getError());
    }

    processChannels(page.getChannels());

    ResponseMetadata metadata = page.getResponseMetadata();
    cursor = metadata == null ? null : metadata.getNextCursor();
} while (cursor != null && !cursor.isBlank());
```

This snippet illustrates the pagination idea; in real Java code, builder lambdas may require the cursor variable to be effectively final on each iteration. You can assign a final `pageCursor` variable per call. Method and response model must be chosen appropriately for the goal; `conversations.list` is an example for listing conversations, not a message-sending method.

Do not assume the final page always has fewer items than `limit`. Use `next_cursor` as the navigation signal. A cursor is an opaque token—store and pass it verbatim, and do not use it as a long-term business key.

## 10. Normalizing results in a Spring application

So that services do not have to understand every detail of Slack responses, you can define an internal result object:

```java
public record SlackCallResult<T>(
        boolean accepted,
        T data,
        String errorCode,
        List<String> warnings,
        List<String> diagnosticMessages,
        String requestId) {
}
```

The adapter layer calling the Slack API will:

1. Collect HTTP status and response headers at the transport layer.
2. Parse the JSON body into a response model.
3. Check `ok` before marking as accepted.
4. Collect `error`, top-level `warning`, and `response_metadata` if present.
5. Extract `next_cursor` into a separate pagination field when the method supports it.
6. Normalize transport exceptions into clearly typed internal results or exceptions.
7. Redact tokens, webhook URLs, and sensitive content before logging.

It is not necessary to expose all of `response_metadata` in every result object. Keep only the fields the application needs; unpredictable or method-varying metadata can be retained inside the adapter layer for diagnostics.

### Result classification

| Condition | Suggested internal state | Action |
|---|---|---|
| HTTP 2xx, `ok: true` | `ACCEPTED` | Persist result and handle warnings separately |
| HTTP 2xx, `ok: false`, payload error | `FAILED_PERMANENT` | Fix request/template |
| HTTP 2xx, `ok: false`, scope/auth/channel error | `CONFIG_BLOCKED` | Fix token, scope, installation, or membership |
| HTTP 429 | `RETRY_SCHEDULED` | Honor `Retry-After` |
| HTTP 5xx | `RETRY_SCHEDULED` | Backoff, jitter, and retry budget |
| Timeout after send | `UNKNOWN` | Reconcile or perform controlled retry |
| `ok: true` with warning | `ACCEPTED_WITH_WARNING` or `ACCEPTED` + diagnostics | Do not retry; create remediation task if needed |

The `ACCEPTED_WITH_WARNING` status is an internal convention, not a field returned by Slack. What matters is preserving warning information while keeping the successful outcome.

## 11. Protecting logs and diagnostic data

Response bodies and metadata may contain channel names, user IDs, message content, cursors, or permission details. Do not log full JSON responses in production without a clear need and proper retention policies.

Log in a structured format with these minimum fields:

- Slack method and delivery mode.
- HTTP status and `error` code if present.
- Normalized list of warnings.
- Request ID from HTTP headers if present.
- Internal workspace/channel alias, not necessarily all identifying data.
- Notification ID/correlation ID and attempt number.
- Outcome: `accepted`, `failed`, `retry_scheduled`, or `unknown`.

Do not log:

- Bot token, App-level Token, Signing Secret, or Incoming Webhook URL.
- `Authorization` header.
- Full payloads containing personal data, customer information, or confidential content.
- Temporary upload URLs or file bytes.
- Cursors if policy treats them as sensitive operational data.

If raw responses must be stored for investigation, restrict access, retention duration, and retained fields. Redact data before sending it to log aggregation or tickets.

## 12. Testing responses and metadata

Tests should verify that the application does not confuse HTTP success with API success and does not lose warnings/metadata:

- HTTP 200 + `ok: true` is marked accepted.
- HTTP 200 + `ok: false` + `missing_scope` is classified as a permission error, not accepted.
- HTTP 200 + `ok: false` + `invalid_blocks` is classified as a payload error.
- HTTP 429 reads `Retry-After` from the HTTP header, not from JSON metadata.
- HTTP 5xx is retried with bounds.
- `ok: true` + top-level `warning` remains a success and warnings are recorded.
- `response_metadata.warnings` is collected without triggering retries.
- `response_metadata.messages` is preserved as diagnostics, not replacing `error`.
- `response_metadata.next_cursor` is passed verbatim to the next page.
- Responses missing `response_metadata` do not cause a `NullPointerException`.
- Non-JSON responses or unparseable bodies are not marked accepted.
- Incoming Webhook responses are read via status/body text, not using the Web API parser.
- Logs do not contain tokens, webhook URLs, or sensitive content.

Unit test example verifying a warning does not fail a request:

```java
@Test
void warningDoesNotTurnSuccessfulApiCallIntoFailure() {
    ChatPostMessageResponse response = new ChatPostMessageResponse();
    response.setOk(true);
    response.setWarning("missing_charset");

    assertTrue(response.isOk());
    assertEquals("missing_charset", response.getWarning());
}
```

Setter names and direct instantiation of response models depend on the SDK version; you can deserialize JSON fixtures into models in tests if models are generated without convenient constructors.

## 13. Procedure for reading a response during a production incident

1. Identify the delivery mechanism: Slack Web API or Incoming Webhook.
2. Record the HTTP status and request ID from headers if present.
3. If Web API, parse JSON and check `ok` before reading `error`.
4. If `ok: false`, classify the error under payload, auth/scope, channel/membership, rate limit, or service error.
5. If `ok: true`, inspect `warning` and `response_metadata.warnings` for issues that need fixing.
6. Read `response_metadata.messages` as supplementary diagnostic information.
7. If the method is paginated, read `next_cursor` and continue per the contract.
8. If HTTP 429, read `Retry-After` from headers and schedule a retry.
9. If a timeout occurs or the body cannot be read, mark the result as undetermined when you cannot prove the request was not processed.
10. Persist the result and redacted diagnostics, then route the issue to the appropriate owner.

## 14. Key principles to remember

HTTP status indicates the outcome at the HTTP layer; `ok` and `error` indicate the Slack method result; `warning` and `response_metadata` add diagnostic or pagination details. HTTP 200 is not sufficient to conclude a Slack API call succeeded. For the Web API, verify `ok: true`; for warnings, record them without retrying if the method already succeeded; for metadata, check for null and use only fields supported by the method.

`Retry-After` is an HTTP header, not `response_metadata`. Incoming Webhooks use HTTP/plain-text body responses and `WebhookResponse`, and do not share the Web API JSON `ok/error/warnings` structure. In Java/Spring, normalize responses in a single adapter, classify errors before retrying, retain necessary diagnostics, and redact secrets. Reading responses layer by layer ensures the system reports delivery states accurately, fixes root causes properly, and avoids duplicate notifications or channel noise.

# `response_metadata`, Warnings, and Diagnostic Information

When calling the Slack Web API, the application needs to read the entire request result to determine whether the operation succeeded, whether any warnings need attention, and what information aids incident investigation. The `ok` field indicates the Slack API-level outcome; `error` describes the error when the operation fails; `response_metadata` may contain warnings, explanatory messages, or pagination cursors depending on the method. These pieces of information serve different purposes and should not be collapsed into a single pass/fail flag.

In a Java/Spring application sending Slack notifications, the integration layer should map responses into a structured internal result. That result enables logging, metrics, retries, and operations support to make consistent decisions without exposing bot tokens or sensitive payloads.

```mermaid
flowchart TD
    A[HTTP response from Slack] --> B[Check HTTP status]
    B --> C[Read JSON response]
    C --> D{ok?}
    D -->|true| E[Read channel, ts, and metadata]
    D -->|false| F[Read error and permission details]
    E --> G[Collect warnings/messages]
    F --> H[Classify error]
    G --> I[Build internal result]
    H --> I
    I --> J[Log, metrics, and retry decision]
```

## 1. Distinguishing HTTP Status from Slack API Outcome

A request to Slack has at least two result layers to verify:

1. HTTP status indicates how the HTTP transport layer handled the request.
2. The JSON response indicates whether the Slack API executed the method successfully.

For many Slack Web API methods, Slack can return HTTP 200 while the JSON contains `"ok": false`. Therefore, checking status 200 alone and marking a notification as sent is wrong. Conversely, HTTP 429 is an HTTP-layer rate-limit signal and must be handled according to the `Retry-After` header.

Successful response example:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "message": {
    "text": "Payment PAY-1042 failed."
  }
}
```

Example of a Slack API-level error even though the HTTP request returned a success status:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "incoming-webhook"
}
```

In the error example, `error` is the code the application uses for classification. `needed` and `provided` may appear to explain the missing scope or the scopes the token currently holds. These are response-dependent diagnostic fields; not every error includes all of them.

Basic handling rules:

- HTTP success and `ok: true`: API operation succeeded; proceed to save required metadata.
- HTTP success and `ok: false`: API operation failed; classify by `error`.
- HTTP 429: read `Retry-After` and delay the request for the duration Slack specifies.
- HTTP 5xx or network error: treat as potentially transient and retry within policy limits.
- Other HTTP 4xx: inspect status and response body; do not automatically retry every error.

## 2. Understanding the Structure of `response_metadata`

`response_metadata` is an additional object present in some Slack Web API responses. Which fields appear depends on the method and return condition. Do not assume every method includes this object or that every response shares the same metadata schema.

Common fields include:

| Field | Meaning | How to use |
|---|---|---|
| `warnings` | List of warning codes returned by Slack | Record and categorize for review; usually does not mean the request failed |
| `messages` | Additional explanatory messages | Use as diagnostic context; avoid using free-form text as a logic key |
| `next_cursor` | Cursor for fetching the next page of certain paginated methods | Pass back into the `cursor` parameter of the next request |

Example metadata with warnings:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "response_metadata": {
    "warnings": ["example_warning_code"],
    "messages": ["Some optional data was not processed."]
  }
}
```

The code in the example is an illustrative placeholder. Applications should record the actual warning codes Slack returns and consult the corresponding method documentation to understand their meaning. `messages` are generally intended for human readers; their text can change and should not be used for hard-coded business branching.

A paginated response might contain:

```json
{
  "ok": true,
  "members": ["U0123456789", "U0987654321"],
  "response_metadata": {
    "next_cursor": "dXNlcjpVMDYxTkZUVDI="
  }
}
```

`next_cursor` is an opaque string issued by Slack. Do not decode it, fabricate it, or treat it as a page number. If the cursor has a value, send the next request with that cursor. When the cursor is absent or empty, pagination has finished according to the method's response.

Some older responses or methods may provide a top-level `warning` field. If the SDK or API version in use returns this field, record it under the same warnings category; do not read only `response_metadata.warnings` and overlook warning information returned elsewhere.

## 3. Warnings Are Not Errors

Warnings typically indicate that the request was processed, but there is a condition or behavior worth noting. For instance, Slack may warn about a header, data field, or non-recommended API usage. When `ok` is `true`, a warning does not automatically turn the operation into a failure.

Distinguishing three cases:

| Response | Interpretation | Action |
|---|---|---|
| `ok: true`, no warnings | Request succeeded per response | Save result and continue |
| `ok: true`, with warnings | Request succeeded with items to review | Save result; log warnings and address technically if needed |
| `ok: false`, with `error` | Method failed | Classify error; decide to fix config, fix payload, or retry |

Do not retry solely because of a warning. Retrying a request that already succeeded can create duplicate Slack messages. Address warnings by reviewing the specific method, request, and warning code; if payload or header adjustments are needed, apply them to future sends.

Conversely, do not ignore `ok: false` simply because the response includes `response_metadata.messages` or an explanatory message that sounds mild. API status and diagnostic messages are two separate things.

## 4. Using `response_metadata` for Pagination

Some methods return large lists across multiple pages. Slack uses cursors rather than having the application compute offsets. `response_metadata.next_cursor` indicates whether a next page can be requested.

Typical pagination flow:

1. Call the method the first time without passing a cursor.
2. Process the items in the current response.
3. Read `response_metadata.next_cursor`.
4. If the cursor is non-empty, call the same method again with that cursor.
5. Stop when the cursor has no value or upon reaching an application-defined operational limit.

Example follow-up request with cursor:

```json
{
  "limit": 200,
  "cursor": "dXNlcjpVMDYxTkZUVDI="
}
```

A cursor is meaningful only for the specific method and pagination flow for which Slack issued it. Do not store a cursor and reuse it for another method or another workspace. When syncing a channel or user directory, handle full pagination; when merely sending a message via `chat.postMessage`, there is no cursor to read.

General Java example with the Slack Java SDK:

```java
String cursor = null;
do {
    final String pageCursor = cursor;
    var response = methods.usersList(request -> {
        request.limit(200);
        if (pageCursor != null && !pageCursor.isBlank()) {
            request.cursor(pageCursor);
        }
        return request;
    });

    if (!response.isOk()) {
        throw new IllegalStateException("Slack users.list failed: " + response.getError());
    }

    processUsers(response.getMembers());

    var metadata = response.getResponseMetadata();
    cursor = metadata == null ? null : metadata.getNextCursor();
} while (cursor != null && !cursor.isBlank());
```

This is an illustrative example for a cursor-based method; getter signatures or response types may differ by SDK version. Check whether a specific method supports cursors and what `limit` bounds apply. In production, add limits on total page count or execution duration, handle mid-pagination errors, and save checkpoints if a sync job needs to resume after process restart.

Do not treat `next_cursor` as proof of new data. It only indicates there are more pages to read per the method's snapshot/contract. Nor should you assume the final page's item count equals `limit`.

## 5. Reading Metadata with the Slack Java SDK

The Slack Java SDK maps JSON responses into method-specific Java types. For a `chat.postMessage` response, you can inspect `isOk()`, `getError()`, channel, and timestamp details; additional metadata is accessible if the response provides it.

Example collecting warnings and messages:

```java
import java.util.List;

import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackResponseInspector {
    public SendInspection inspect(ChatPostMessageResponse response) {
        if (!response.isOk()) {
            return new SendInspection(
                false,
                response.getError(),
                null,
                null,
                List.of(),
                List.of()
            );
        }

        var metadata = response.getResponseMetadata();
        List<String> warnings = metadata == null || metadata.getWarnings() == null
            ? List.of()
            : List.copyOf(metadata.getWarnings());
        List<String> messages = metadata == null || metadata.getMessages() == null
            ? List.of()
            : List.copyOf(metadata.getMessages());

        return new SendInspection(
            true,
            null,
            response.getChannel(),
            response.getTs(),
            warnings,
            messages
        );
    }

    public record SendInspection(
        boolean success,
        String errorCode,
        String channelId,
        String messageTs,
        List<String> warnings,
        List<String> diagnosticMessages
    ) {}
}
```

The `ChatPostMessageResponse` type, getters, and metadata types must be verified against the Slack Java SDK version in the project. If the SDK version in use does not yet map a particular metadata field, inspect the response JSON in the appropriate HTTP adapter; do not force every response into a DTO that assumes all fields are always present.

In production code, perform null checks on responses and metadata, and keep lists immutable when constructing internal results. Do not use `messages` as error codes; `error` is the Slack API-level error code when present.

## 6. Creating a Structured Internal Result Model

If every service reads responses in its own way, the same error code can end up classified differently. Normalize responses in the Slack adapter so upper layers receive a unified model.

Example:

```java
import java.util.List;

public record SlackApiResult(
    boolean httpSuccess,
    int httpStatus,
    boolean apiSuccess,
    String errorCode,
    String channelId,
    String messageTs,
    List<String> warnings,
    List<String> diagnosticMessages,
    String nextCursor,
    String requestId,
    Long retryAfterSeconds
) {}
```

Not every method has `channelId`, `messageTs`, or `nextCursor`. Non-applicable fields can be `null`; warnings and messages should be empty lists when absent. `httpSuccess` and `apiSuccess` are separated to represent the case where the HTTP request succeeded yet the Slack API returned `ok: false`.

From an SDK-parsed response, the adapter can construct a similar internal result:

```java
public SlackApiResult toResult(ChatPostMessageResponse response) {
    var metadata = response.getResponseMetadata();
    var warnings = metadata == null || metadata.getWarnings() == null
        ? List.<String>of()
        : List.copyOf(metadata.getWarnings());
    var messages = metadata == null || metadata.getMessages() == null
        ? List.<String>of()
        : List.copyOf(metadata.getMessages());

    return new SlackApiResult(
        true,
        200,
        response.isOk(),
        response.isOk() ? null : response.getError(),
        response.getChannel(),
        response.getTs(),
        warnings,
        messages,
        null,
        null,
        null
    );
}
```

This example assumes the adapter received an HTTP 200 response and the SDK deserialized the body. If you need to store HTTP status, request ID, or `Retry-After`, the HTTP adapter must supply those values; do not infer them from the JSON response object.

## 7. Classifying Errors and Choosing Actions

Slack error codes usually indicate configuration, permission, data, or rate-limit issues. Do not retry all errors with the same policy.

| Category | Examples | Appropriate action |
|---|---|---|
| Authentication | `invalid_auth`, `token_revoked` | Inspect secrets, app installation, and token state; stop continuous retries |
| Scope | `missing_scope` | Compare required vs. granted scopes; update OAuth config and reinstall app if needed |
| Channel/permissions | `channel_not_found`, `not_in_channel` | Check workspace, channel ID, and bot membership |
| Payload | `invalid_arguments`, `msg_too_long` | Check fields, types, and content limits; fix payload before resending |
| Rate limit | HTTP 429 or rate-limit code | Honor `Retry-After` and throttle send rate |
| Transient errors | HTTP 5xx, timeout, or connection error | Bounded retry with exponential backoff and jitter |

Specific error codes depend on the method and response. Use the actual `error` code for classification and consult method documentation to confirm its meaning. Do not assume all methods return the exact same list of errors.

If Slack returns `ok: false` with `missing_scope`, increasing retry attempts will not grant the token new permissions. If `not_in_channel` is returned, the bot must be added to the channel or routing must be fixed. These errors should transition to an intervention-required state rather than spinning in a retry loop.

## 8. Using Warnings and Messages in Diagnostics

Warning codes and diagnostic messages help pinpoint why a request deviated from recommendations or why part of the data was not processed as expected. However, do not log entire responses or request bodies just to capture context.

A structured log entry might contain:

- Internal `eventId` to correlate with the business event.
- Method name, e.g., `chat.postMessage`.
- Internal `workspaceKey` and recipient key.
- Channel ID if logging policy permits.
- HTTP status and `ok`.
- `error` and warning codes.
- Length-bounded `response_metadata.messages`.
- Request ID provided by Slack, if available.
- Attempt count and processing duration.

Do not log bot tokens, `Authorization` headers, webhook URLs, full secrets, or payloads containing sensitive data. If diagnostic messages could contain user-supplied content, truncate their length and apply filtering policies before logging. Do not use free-form messages as metric labels because varying values can cause high cardinality.

Example structured JSON log:

```json
{
  "eventId": "evt-2026-00142",
  "method": "chat.postMessage",
  "workspaceKey": "production",
  "recipientKey": "support-on-call",
  "httpStatus": 200,
  "apiSuccess": false,
  "errorCode": "missing_scope",
  "warnings": [],
  "requestId": "req-example-123",
  "attempt": 1
}
```

Values are illustrative. If the Slack response includes an `x-slack-req-id` header, store it for cross-referencing when contacting support. For rate limits, record the received `Retry-After` and the scheduled next retry time. Do not log raw response headers containing credentials.

## 9. Handling HTTP 429 and the `Retry-After` Header

Rate limiting is typically indicated via HTTP 429. Slack sends a `Retry-After` header specifying how many seconds to wait before retrying. This is HTTP response header information, not a substitute for `response_metadata`.

Handling workflow:

1. Read the HTTP status and `Retry-After` value.
2. Convert the value into the next eligible send timestamp.
3. Re-enqueue or schedule the task instead of blocking a thread for a long time.
4. Bound retry attempts and total wait duration.
5. Coordinate send rates across workers calling the same method/workspace to avoid repeatedly exceeding limits.

If the `Retry-After` header is absent, fall back to a conservative application policy and backoff with jitter. Do not inspect `response_metadata.warnings` to deduce wait times. Warnings do not replace rate-limit headers.

For timeouts after sending `chat.postMessage`, Slack may have created the message without the client receiving a response. The state is then unknown. Use an event ID to deduplicate on the application side and reconcile before retrying to minimize duplicate sends.

## 10. Observability and Alerting from Diagnostic Data

Track operationally meaningful metrics, such as:

- Successful and failed request counts by method.
- `ok: false` response counts by error code category.
- Warning counts by warning code.
- HTTP 429 counts and retry wait durations.
- 5xx error counts, timeouts, and send latency.
- Number of notifications in unknown or dead-letter states.
- Pages read and pagination failure counts for sync jobs.

Keep metric labels bounded, such as method, environment, and error category. Do not use event ID, request ID, channel ID, or diagnostic messages as labels for general metrics because cardinality can grow unbounded. Detailed identifiers belong in logs or traces.

When warnings spike suddenly, check recent changes to formatters, SDK versions, HTTP headers, and invoked methods. A warning does not necessarily break delivery, but an increase can signal an upcoming breaking integration change or improper API usage.

## 11. Testing `response_metadata` and Warnings

You do not need to call live Slack to test response-parsing logic. Create sample responses or mock the Slack Java SDK to cover success, warning, error, and pagination cases.

Scenarios to cover:

| Scenario | Expected outcome |
|---|---|
| `ok: true`, no metadata | Marked successful, empty warning/message lists |
| `ok: true`, with `warnings` | Succeeded with warnings; do not retry solely for warnings |
| `ok: true`, with `messages` | Persist length-bounded diagnostic messages |
| `ok: false`, with `error` | Marked failed and classified by error code |
| Missing `response_metadata` | Parser does not throw a null pointer exception |
| Metadata without `next_cursor` | Pagination terminates |
| With `next_cursor` | Next request sent with exact cursor |
| HTTP 429 with `Retry-After` | Retry scheduled according to requested delay |
| HTTP 200 with `ok: false` | Not marked as successfully sent |
| Warning with `ok: true` | Does not create a second send attempt |

In unit tests, mock `ChatPostMessageResponse` to verify the adapter reads `isOk()`, `getError()`, and metadata. In HTTP adapter tests, use mock responses to verify status, body, `Retry-After`, and `x-slack-req-id` map into the result model. Do not include tokens or webhook URLs in test fixtures.

For pagination tasks, test empty cursors, null cursors, multi-page responses, and mid-run errors. Ensure the job does not loop infinitely if Slack returns the same cursor repeatedly due to data or processing issues; track seen cursors or enforce a page limit to protect workers.

## 12. Complete Example: Diagnosing an Alert Send

Suppose the application receives `PaymentFailed` and calls `chat.postMessage` to the on-call channel. The Slack adapter receives the HTTP response, verifies status, and checks `ok`. If `ok: true`, the adapter extracts `channel` and `ts`, reads `response_metadata.warnings` and `messages` if present, and creates a `SlackApiResult` with `apiSuccess = true`. The service persists the timestamp for future thread replies. Warnings are logged for engineering review without triggering a resend.

If Slack returns HTTP 200 with `ok: false` and `error = missing_scope`, the adapter returns a failure result with the error code. The worker transitions the notification to a configuration-fix state, logs `eventId`, method, recipient key, and error code, and stops retrying. An administrator adds the `chat:write` scope and reinstalls the app per process. After verifying the new token, the worker can replay the event according to policy.

If the request is rate-limited, the adapter reads HTTP 429 and `Retry-After`, returning the job to the queue with the next eligible send time. If it times out, the worker marks the outcome as unknown and checks whether the message was already created before resending. When Slack support assistance is needed, operations can provide the request ID from the `x-slack-req-id` header along with method, timestamp, and error code, after stripping all secrets.

When responses are normalized, each layer in the application knows its responsibility: the sender supplies results, the notification service updates status, the worker decides retries, and observability records warnings and diagnostics. This separation helps Java/Spring applications catch errors early, investigate with evidence, and avoid duplicate or dropped alerts.

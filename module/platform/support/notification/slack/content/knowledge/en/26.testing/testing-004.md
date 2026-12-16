# Testing Web API HTTP 200 with ok=false

When calling the Slack Web API, the HTTP status and the method's business outcome are two distinct layers of signals. An HTTP 200 response only indicates that the request was handled at the HTTP layer; the JSON body can still contain `"ok": false` along with an error code such as `channel_not_found`, `missing_scope`, or `invalid_blocks`. If a sender only checks for status 200 and marks delivery successful, the system will record a false success, skip retries, or fail to report errors even though Slack never performed the operation.

For `SUPPORT_NOTIFICATION_SLACK` in Java/Spring, check both the HTTP transport result and the Slack Web API `ok` field. When using the Java Slack SDK, check `response.isOk()` and read `response.getError()` on failure. Tests must prove that HTTP 200 with `ok=false` is classified as an API failure, not a delivery success, while also distinguishing it from HTTP 429, HTTP 5xx, network errors, and invalid response bodies.

## 1. Two result layers of a Slack API call

A Web API call can yield different combinations of outcomes:

| HTTP status | JSON `ok` | Meaning | How the application handles it |
|---|---|---|---|
| 200 | `true` | Slack accepted the operation at the method level | Mark accepted and store message reference if present |
| 200 | `false` | HTTP request reached Slack but the method returned an error | Read `error`, classify, and record failure |
| 429 | May lack standard JSON | Slack rate-limited the request | Read `Retry-After`, schedule retry |
| 5xx | May or may not have error body | Server/gateway error | Bounded retry per policy |
| No HTTP response | No body | Timeout, DNS, TLS, or connection error | Handle unknown outcome and retry safely |
| 200 | Missing `ok` or malformed schema | Response violates expected contract | Do not treat as success; record protocol/parse error |

Example Slack API-level error response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "ok": false,
  "error": "channel_not_found"
}
~~~

HTTP 200 in this example is only the transport result. Slack has not posted the message because the method returned `ok=false`. The application must keep the delivery in a failed state and classify the error code.

Example success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1734000000.000100"
}
~~~

Even when `ok=true`, do not interpret it as meaning a user has read the message. It is confirmation that Slack accepted the method and returned a message reference; application delivery semantics should use a state such as `ACCEPTED_BY_SLACK`, not `READ_BY_USER`.

## 2. Common causes of ok=false

Slack returns an error code in the body to indicate why the method could not execute. Some common examples:

| Error code | Common cause | Handling direction |
|---|---|---|
| `channel_not_found` | Channel ID does not exist, wrong workspace, or app cannot access it | Check installation, workspace mapping, and channel ID |
| `not_in_channel` | Bot has not joined the target conversation | Invite bot to channel or adjust destination |
| `missing_scope` | Token lacks required OAuth scope | Check token type and grants; request admin permission |
| `invalid_auth` | Credential is invalid | Resolve token for the right installation and verify credential |
| `token_revoked` | Token has been revoked | Mark installation as requiring reauthorization |
| `invalid_blocks` | Invalid Block Kit payload | Fix block schema or limits |
| `invalid_arguments` | Invalid method parameters | Check request builder and input data |
| `is_archived` | Conversation has been archived | Pick an active destination |
| `cant_post_message` | Conversation policy or permissions disallow posting | Check permissions and conversation type |

These are examples, not a complete list for every method. Error codes and recoverability depend on the API method, token type, workspace, and Slack configuration. Do not write a single catch-all branch for all `ok=false` errors.

Some responses may include metadata such as `response_metadata`, warnings, or other diagnostic fields. Only rely on fields that the method actually provides; do not assume every error contains `needed`, `provided`, or the same metadata structure.

## 3. Reading responses with the Java Slack SDK

The Java Slack SDK deserializes a method's JSON response into a response model. For `chat.postMessage`, check `isOk()` before reading success fields:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("A new alert requires inspection.")
);

if (!response.isOk()) {
    String errorCode = response.getError();
    throw new SlackDeliveryException(errorCode);
}

String messageTimestamp = response.getTs();
String postedChannel = response.getChannel();
~~~

Do not use HTTP 200 from the HTTP client as a substitute for `response.isOk()`. When the SDK parses a response body with `ok=false`, the response object can still be returned normally; the caller must inspect the method status.

Across API methods, each response class has its own result fields. For example, `chat.postMessage` may return `channel` and `ts`; another method may return a user, view, or other resource reference. Only read success fields after verifying `isOk()`.

### Separating delivery results from exceptions

In a delivery system, results can be normalized:

~~~java
public record SlackDeliveryResult(
    boolean accepted,
    String errorCode,
    String channelId,
    String messageTs
) {
    public static SlackDeliveryResult accepted(
        String channelId,
        String messageTs
    ) {
        return new SlackDeliveryResult(true, null, channelId, messageTs);
    }

    public static SlackDeliveryResult rejected(String errorCode) {
        return new SlackDeliveryResult(false, errorCode, null, null);
    }
}
~~~

The sender marks accepted only when the Slack response has `ok=true`:

~~~java
public SlackDeliveryResult postMessage(
    MethodsClient methods,
    String channelId,
    String text
) throws IOException, SlackApiException {
    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
    );

    if (!response.isOk()) {
        return SlackDeliveryResult.rejected(response.getError());
    }

    return SlackDeliveryResult.accepted(
        response.getChannel(),
        response.getTs()
    );
}
~~~

This example focuses on the Slack method-level response. Exceptions thrown by transport/SDK still need to be handled at the caller layer; they are not the same as a JSON `ok=false` response. Depending on SDK and HTTP client versions, specific exception signatures may differ, so adapt to your pinned dependency.

## 4. Do not equate ok=false with an HTTP exception

There are three main branches to separate:

1. **API-level rejection:** HTTP response received with JSON `ok=false`. Read `error` to know why Slack rejected the method.
2. **HTTP/transport failure:** non-2xx status, timeout, DNS/TLS, or socket error. There may be no Slack error code in JSON.
3. **Parsing/protocol failure:** response body is not valid JSON, lacks `ok`, or does not match the expected schema.

When using the SDK, API-level rejections usually appear in the response object; HTTP/transport failures may surface as exceptions. Never catch all exceptions and return `accepted=true` simply because a request was constructed.

An internal classifier can represent the states:

| Internal outcome | Condition | Suggested delivery state |
|---|---|---|
| `ACCEPTED_BY_SLACK` | HTTP 2xx and `ok=true` | `SENT` or `ACCEPTED` |
| `SLACK_API_REJECTED` | HTTP 200 and `ok=false` | `FAILED` or `RETRY_WAIT` depending on error code |
| `RATE_LIMITED` | HTTP 429 | `RETRY_WAIT` per `Retry-After` |
| `HTTP_SERVER_ERROR` | HTTP 5xx | Bounded `RETRY_WAIT` |
| `TRANSPORT_UNKNOWN` | Timeout or disconnect after sending | `UNKNOWN` for reconciliation |
| `INVALID_RESPONSE` | Unparseable body or missing contract fields | `FAILED_PROTOCOL` and investigate adapter |

Internal state names can vary, but keep clear boundaries between Slack accepted, Slack rejected, and application cannot determine the outcome.

## 5. Classifying ok=false before deciding to retry

`ok=false` does not mean every error is permanent, nor does it mean retrying will automatically succeed. Map error codes to policy:

| Error code/group | Retry old payload? | Action |
|---|---|---|
| `channel_not_found`, `not_in_channel` | Do not retry continuously | Fix channel mapping or membership |
| `missing_scope` | Do not retry until permissions change | Reauthorize installation and verify scopes |
| `invalid_auth`, `token_revoked` | Do not retry continuously | Refresh if token expired under rotation; if revoked, reauthorize |
| `invalid_blocks`, `invalid_arguments` | Do not retry old payload | Fix payload or method arguments |
| `is_archived` | Do not retry continuously | Choose an active conversation |
| Transient error code defined by method | Bounded | Back off per policy and check response contract |
| Unrecognized error code | Do not blindly retry by default | Record, route to investigation or explicit fallback policy |

HTTP 429 is a separate case because Slack provides `Retry-After`; do not try to infer 429 solely from an `error` string inside an HTTP 200 response. If a method returns an apparently transient error code inside `ok=false` JSON, retry only when method documentation and application policy confirm it is recoverable.

## 6. Unit testing HTTP 200 with ok=false

The most important unit test proves that the sender does not mark success when the SDK returns a response with `isOk() == false`.

To avoid directly mocking a lambda-based request that is hard to control, wrap `MethodsClient` behind a small port:

~~~java
public interface SlackMessageApi {
    ChatPostMessageResponse postMessage(String channelId, String text)
        throws Exception;
}

public class SlackMessageApiAdapter implements SlackMessageApi {
    private final MethodsClient methods;

    public SlackMessageApiAdapter(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public ChatPostMessageResponse postMessage(String channelId, String text)
        throws Exception {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
~~~

Then test the sender with the mocked port:

~~~java
@Test
void http200WithOkFalseIsNotMarkedAsDelivered() throws Exception {
    ChatPostMessageResponse rejected = ChatPostMessageResponse.builder()
        .ok(false)
        .error("channel_not_found")
        .build();

    when(slackMessageApi.postMessage("C012ABCDEF", "Alert"))
        .thenReturn(rejected);

    SlackDeliveryResult result =
        sender.send("C012ABCDEF", "Alert");

    assertFalse(result.accepted());
    assertEquals("channel_not_found", result.errorCode());
    verify(slackMessageApi).postMessage("C012ABCDEF", "Alert");
}
~~~

This test focuses on application logic. It does not prove JSON is parsed correctly from HTTP; add contract tests or adapter tests for the HTTP layer.

## 7. Contract testing for response bodies

Contract tests confirm that the parser/adapter understands Slack's responses correctly. With a self-managed HTTP client adapter, use WireMock or MockWebServer to stub the Slack endpoint:

~~~java
stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "ok": false,
              "error": "missing_scope"
            }
            """)));
~~~

Assertions should confirm:

- The adapter records HTTP status 200.
- The JSON parser reads `ok` as false.
- The error code is `missing_scope`.
- The normalized outcome is `SLACK_API_REJECTED`.
- The sender does not persist `channel` or `ts` as a created message.
- The delivery record does not transition to `SENT`.

If the application uses the Java Slack SDK directly, you can unit-test the response model and add adapter/SDK integration tests according to the endpoint configuration mechanism of the version in use. Do not assume every SDK version exposes the same endpoint override; avoid hardcoding a configuration API that does not exist in your dependency.

### Essential response fixtures

Keep fixtures small and free of real credentials:

~~~json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1734000000.000100"
}
~~~

~~~json
{
  "ok": false,
  "error": "channel_not_found"
}
~~~

~~~json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
~~~

The fixture with `needed` and `provided` is only an example of a response with extra metadata; the parser must not require those fields to appear in every error.

## 8. Testing responses missing ok or malformed JSON

An HTTP 200 response without an `ok` field must not be treated as success merely because the status is 2xx. If the adapter parses JSON itself, fail closed:

- `ok` is boolean true: method success.
- `ok` is boolean false: method rejection, read error code if present.
- `ok` is missing, null, or not a boolean: invalid response.
- Empty body or malformed JSON: parse/protocol failure.

Parser logic example:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode okNode = root.get("ok");

if (okNode == null || !okNode.isBoolean()) {
    return SlackApiOutcome.invalidResponse("missing_or_invalid_ok");
}

if (!okNode.booleanValue()) {
    String error = root.path("error").asText("unknown_slack_error");
    return SlackApiOutcome.rejected(error);
}

return SlackApiOutcome.accepted();
~~~

This parser snippet illustrates the Web API JSON envelope. Do not reuse this parser as-is for Incoming Webhooks, because the webhook response contract differs and typically returns a plain-text body. Keep parsers transport-specific so responses are not misinterpreted.

## 9. Matrix testing HTTP status and body

Maintain a test matrix so no case is missed:

| Case | HTTP status | Body/header | Expectation |
|---|---:|---|---|
| Success | 200 | `ok=true` | Accepted; store message reference |
| API error | 200 | `ok=false`, populated error | Rejected; classify error |
| Missing contract field | 200 | No `ok` | Invalid response; not accepted |
| Malformed JSON | 200 | Malformed body | Parse failure; not accepted |
| Rate limit | 429 | `Retry-After: 30` | Schedule retry no earlier than 30 seconds |
| Server error | 500/503 | Body may be non-standard | Bounded retry |
| Unauthorized HTTP | 401/403 | Body depends on gateway/API | Credential/config failure; no blind retry |
| Timeout | No response | Socket timeout | Unknown if request may have reached Slack |
| Connection refused | No response | Connection error before sending | Retry possible per policy |

Do not infer state from the body alone or from status alone. The classifier needs both together with transport exceptions. For HTTP 429, prioritize `Retry-After`; for HTTP 200 with `ok=false`, prioritize the error code and do not schedule default retries.

## 10. Testing delivery state and persistence

`ok=false` failures must be reflected accurately in the outbox/delivery history:

1. Sender receives an `ok=false` response.
2. Result is normalized into an API rejection with error code.
3. Policy determines `FAILED`, `REAUTH_REQUIRED`, `RETRY_WAIT`, or another appropriate state.
4. Transaction updates attempt count, last error, and timestamp.
5. Do not persist `message_ts` or mark `SENT` if Slack did not return success.
6. Metrics increment the API failure counter, not the success counter.
7. Logs record correlation ID, method, and sanitized error code.

Mockito service test example:

~~~java
@Test
void apiRejectionUpdatesDeliveryAsFailed() throws Exception {
    when(slackMessageApi.postMessage(anyString(), anyString()))
        .thenReturn(ChatPostMessageResponse.builder()
            .ok(false)
            .error("invalid_blocks")
            .build());

    deliveryService.deliver(pendingNotification);

    verify(deliveryRepository).markFailed(
        eq(pendingNotification.id()),
        eq("invalid_blocks")
    );
    verify(deliveryRepository, never()).markSent(
        any(), anyString(), anyString()
    );
}
~~~

The repository methods in the example are internal interfaces. In a real project, assertions can inspect post-transaction database state via repository tests rather than verifying mock calls. The goal is to guarantee failures are never recorded as successes.

## 11. Preventing logs from leaking sensitive responses or payloads

When investigating `ok=false`, log enough to diagnose the failure without serializing full requests/responses:

Do log:

- `notification_id` and correlation ID.
- Slack method and transport.
- HTTP status, `ok`, and error code.
- Log-safe tenant/installation reference.
- Template version, block count, and payload size.
- Attempt count and delivery status.

Do not log:

- Bot tokens, user tokens, app tokens, or refresh tokens.
- Signing secrets and client secrets.
- Incoming Webhook URLs or `response_url`.
- Full payloads that may contain customer information.
- Authorization headers or cookies.

If Slack returns diagnostic metadata, log only allowlisted and redacted fields. The error code is usually sufficient for classification; detailed content should only be stored in access-controlled storage when genuinely needed.

## 12. Testing with a Slack test workspace

Mocks and contract tests catch most parser/classifier bugs, yet integration tests remain useful to verify real tokens, scopes, channels, and Slack configuration.

A safe scenario:

1. Use a test Slack workspace and the bot token of a test installation.
2. Send a valid message to a channel the bot has joined; verify `ok=true`.
3. Use an invalid destination or under-privileged token in the test environment to observe the corresponding error response.
4. Verify the application records an API rejection even though the HTTP response may be 200.
5. Restore the right channel/scopes and resend via a new delivery or controlled replay.
6. Verify delivery history, metrics, and logs contain no credentials.

Do not intentionally revoke production tokens or send malformed payloads to operational channels for testing. HTTP 200/`ok=false` fixtures should be tested with mock servers; real integration tests only need to cover representative configuration and permissions.

## 13. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only HTTP 200 | `ok=false` is recorded as success | Check `response.isOk()` |
| Checking only exceptions | API rejections are missed because the SDK returns a normal response object | Check the response model after every method |
| Reading `ts` before confirming `ok` | Persists empty or invalid message references | Read success fields only when `ok=true` |
| Retrying every `ok=false` | Generates repeated failing requests | Classify error codes and retry policies |
| Treating HTTP 429 like HTTP 200 `ok=false` | Misses `Retry-After` | Handle status 429 at the transport layer |
| Treating timeouts as guaranteed failures | May send duplicates if Slack received the request | Use `UNKNOWN` state and reconcile |
| Treating body missing `ok` as success | Accepts contract-violating responses | Fail closed as invalid response |
| Sharing one parser for Web API and webhooks | Misinterprets plain-text webhook responses | Separate adapters by transport |
| Logging full responses | May expose sensitive data | Allowlist diagnostic fields |

## 14. Checklist for verifying HTTP 200 with ok=false

- Tests include an HTTP 200 response with JSON `ok=false`.
- Sender checks `response.isOk()` instead of relying only on HTTP status.
- Error code is preserved in the delivery result and attempt history.
- `channel`/`ts` are not stored as a successful message when `ok=false`.
- Success metrics are not incremented and status is not transitioned to `SENT`.
- Retry policy classifies `missing_scope`, `invalid_auth`, `channel_not_found`, `invalid_blocks`, and other errors.
- HTTP 429 is tested separately and respects `Retry-After`.
- HTTP 5xx, timeouts, and connection errors have states distinct from API rejections.
- Bodies missing `ok`, wrong types, or malformed JSON fail closed.
- Web API and Incoming Webhooks use parsers matching their respective response contracts.
- Unit tests, contract tests, and integration tests have representative fixtures.
- Logs do not contain tokens, webhook URLs, response URLs, or sensitive payloads.

The key guarantee for any Slack Web API sender is that HTTP 200 is not enough to conclude a method succeeded. Record Slack acceptance only when the response has `ok=true`; `ok=false` must be classified by error code and drive the right delivery state transition. Dedicated testing of HTTP 200 with `ok=false`, alongside 429, 5xx, timeouts, and malformed schemas, prevents false success reporting and ensures retries or configuration remediation address the true cause.

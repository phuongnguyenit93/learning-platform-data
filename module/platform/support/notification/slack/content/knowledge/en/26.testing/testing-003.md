# Verifying webhook HTTP 200 with ok body and plain-text error codes

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application can send alerts using Slack Incoming Webhooks. Unlike the Slack Web API, a successful webhook usually returns HTTP `200 OK` with a plain-text response body of `ok`. Therefore, tests must verify both the status code and the body. Checking HTTP `200` alone is not enough to conclude that Slack accepted the message.

Incoming Webhook error responses are also usually short text strings, such as `invalid_payload`, `action_prohibited`, or `channel_is_archived`. They are not necessarily JSON objects with `ok` and `error` fields. The adapter must read the response body as text, classify it by status and known error codes, and produce an appropriate delivery result. This is a different contract from the Slack Web API, which typically returns JSON like `{"ok":true}` or `{"ok":false,"error":"..."}`.

## Incoming Webhooks response contract

When the payload is valid and Slack accepts the webhook, a typical response is:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

ok
```

The application should consider the request successful only when both conditions hold:

1. HTTP status equals `200`.
2. The body after trimming leading and trailing whitespace equals `ok` exactly.

The body is text, not JSON. Do not parse `ok` as a JSON boolean and do not require the response to have a `{"ok":true}` structure. You can `trim()` the body to strip a trailing newline, but do not use substring matching such as `body.contains("ok")`, because a proxy's HTML body or error message could contain those characters.

Classification examples table:

| HTTP status | Body | Outcome to record |
| ---: | --- | --- |
| `200` | `ok` | Success |
| `200` | `ok\n` | Success after trimming whitespace |
| `200` | `invalid_payload` | Not successful; response does not match the success contract |
| `200` | `{"ok":true}` | Not successful under the Incoming Webhook contract; could be a Web API response or proxy mix-up |
| `200` | Empty | Unknown; do not mark `SENT` |
| `200` | HTML or other text | Unexpected response; inspect proxy/gateway and do not mark successful |
| `400` | `invalid_payload` | Payload rejected; permanent error until content is fixed |
| `403` | `action_prohibited` | Rejected by policy/permissions; check configuration |
| `404` | `channel_not_found` or endpoint error | Destination or webhook is no longer valid; reconcile configuration |
| `410` | `channel_is_archived` | Channel is archived; needs another route or administrative action |
| `429` | Error text, possibly with `Retry-After` | Rate limited; schedule retry per header |
| `5xx` | Error text or empty body | Server error; bounded retry and evaluate duplicate risk |

The codes and statuses above are common cases for building tests. Do not treat this table as an exhaustive list of every response Slack can return. Retain the status, normalized error code, and sanitized request context to update your taxonomy when needed.

## Do not use the Web API parser for Incoming Webhooks

The two delivery mechanisms have different response contracts:

| Mechanism | Typical success response | How to verify |
| --- | --- | --- |
| Incoming Webhook | HTTP `200`, text body `ok` | Compare status and text body |
| Slack Web API | HTTP `200`, JSON `{"ok":true,...}` | Parse JSON and check `ok == true` |

If you share a single JSON parser for both, a successful webhook may fail parsing. Conversely, if an adapter only checks HTTP `200`, a Web API response `{"ok":false,"error":"missing_scope"}` could be mistaken for a successful delivery.

Separate adapters by delivery mode or use a response mapper layer with distinct contracts. Operation names in metrics/logs should also distinguish `incoming_webhook` from `chat.postMessage`.

## Plain-text error codes to classify

Incoming Webhooks can return a body containing a plain-text error code. Some common codes:

| Body/error code | Practical meaning to investigate | Handling direction |
| --- | --- | --- |
| `invalid_payload` | Invalid JSON or payload structure | Check JSON, Block Kit schema, data types, and size |
| `no_text` | Message lacks valid text content as required by webhook | Add `text` or appropriate block content |
| `channel_not_found` | Destination channel is no longer found in the webhook's context | Check webhook config, workspace, and channel mapping |
| `channel_is_archived` | Channel has been archived | Pick an active channel or update route after approval |
| `action_prohibited` | Slack or workspace admin disallows the operation | Check workspace policies, app permissions, and limits |
| `posting_to_general_channel_denied` | Policy prevents posting to the General channel | Pick another destination per route policy |
| `no_active_hooks` / `no_service` | Webhook/service is no longer active | Check installation and webhook status |
| `invalid_token` | Webhook/token credential is no longer valid | Revoke/reissue credential through administrative workflow |
| `too_many_attachments` / `too_many_links` | Payload exceeds respective content limits | Reduce attachments/links and check current schema |
| `msg_too_long` | Content exceeds limit | Shorten text, move details to log/runbook systems |

Error codes can vary by endpoint, workspace state, and Slack policy. Do not assume every code is permanently tied to one HTTP status without verifying actual responses. The adapter should use status as the primary classification group, allowlisted body codes as detail, and map unknown codes to `unknown`.

## Response mapper design

Separate sending HTTP requests from interpreting results. The adapter returns status, body text, and required headers; the mapper translates them into an internal result. Do not put arbitrary full bodies into metric labels or logs.

Data types example:

```java
public enum WebhookOutcome {
    ACCEPTED,
    RATE_LIMITED,
    PERMANENT_REJECTION,
    TRANSIENT_FAILURE,
    OUTCOME_UNKNOWN
}

public record RawWebhookResponse(
    int status,
    String body,
    String retryAfter
) {}

public record WebhookResult(
    WebhookOutcome outcome,
    String errorCode,
    Duration retryDelay
) {}
```

The mapper can apply rules:

```java
public WebhookResult classify(RawWebhookResponse response) {
    String body = response.body() == null ? "" : response.body().trim();
    int status = response.status();

    if (status == 200 && "ok".equals(body)) {
        return new WebhookResult(WebhookOutcome.ACCEPTED, null, null);
    }

    if (status == 429) {
        return new WebhookResult(
            WebhookOutcome.RATE_LIMITED,
            "rate_limited",
            parseRetryAfter(response.retryAfter()));
    }

    if (status >= 500) {
        return new WebhookResult(
            WebhookOutcome.TRANSIENT_FAILURE,
            "server_error",
            null);
    }

    if (status >= 400 && status < 500) {
        return new WebhookResult(
            WebhookOutcome.PERMANENT_REJECTION,
            safeWebhookError(body, status),
            null);
    }

    return new WebhookResult(
        WebhookOutcome.OUTCOME_UNKNOWN,
        "unexpected_response",
        null);
}
```

`safeWebhookError` only returns allowlisted codes, such as `invalid_payload`, `no_text`, `channel_not_found`, `channel_is_archived`, or `action_prohibited`; if the body is unrecognized, it returns `http_400`, `http_403`, or `http_404` according to status. Never return arbitrary raw bodies because proxies may return HTML, internal hostnames, or unwanted data.

`parseRetryAfter` must parse the header in the format received by the HTTP client. Typically `Retry-After` is a number of seconds; HTTP-date can also be supported if transport or gateways use that format. If the header is missing or invalid, use bounded backoff per policy. Never retry earlier than Slack requested.

Key point to remember: HTTP `200` with a body other than `ok` is not a success. Since Slack may have received the request before the response was altered or errored, an unexpected response should be treated as `OUTCOME_UNKNOWN` for reconciliation or duplicate-policy handling; do not retry infinitely automatically.

## Sending webhooks with Spring `RestClient`

`RestClient` in Spring Framework 6.1+ lets you read status, headers, and body directly in `exchange`. This is useful because the adapter must inspect both successful responses and plain-text error responses rather than only receiving the body on 2xx HTTP statuses.

Example:

```java
public final class SlackWebhookClient {
    private final RestClient restClient;

    public SlackWebhookClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public RawWebhookResponse post(URI webhookUri, Map<String, Object> payload) {
        return restClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .exchange((request, response) -> {
                String body = StreamUtils.copyToString(
                    response.getBody(), StandardCharsets.UTF_8);
                return new RawWebhookResponse(
                    response.getStatusCode().value(),
                    body,
                    response.getHeaders().getFirst(HttpHeaders.RETRY_AFTER));
            });
    }
}
```

Usage example:

```java
Map<String, Object> payload = Map.of(
    "text", "Alert: payment-api is experiencing a high error rate.");

RawWebhookResponse raw = webhookClient.post(webhookUri, payload);
WebhookResult result = responseMapper.classify(raw);

switch (result.outcome()) {
    case ACCEPTED -> notificationRepository.markSent(notificationId);
    case RATE_LIMITED -> notificationRepository.reschedule(
        notificationId, clock.instant().plus(result.retryDelay()));
    case PERMANENT_REJECTION -> notificationRepository.markFailed(
        notificationId, result.errorCode());
    case TRANSIENT_FAILURE -> retryPolicy.reschedule(notificationId);
    case OUTCOME_UNKNOWN -> reconciliationService.markForReview(notificationId);
}
```

The repository and policy classes in the example are internal components. Configure finite connect/read timeouts on the HTTP transport used by `RestClient`. `exchange` allows the adapter to handle status explicitly; do not rely on default exception handlers to distinguish Slack's plain-text bodies.

An Incoming Webhook URL is a URL-based credential. Do not log `webhookUri`, include the URI in exception messages, or enable HTTP wire logging containing request URLs. Use an internal webhook configuration ID to record the destination. In production, enforce TLS and do not automatically follow redirects to uncontrolled hosts.

## Handling `Retry-After` and rate limits

When Slack returns HTTP `429`, the adapter must read `Retry-After` and move the notification into a waiting state. Do not block a worker thread with `Thread.sleep`; store `next_attempt_at` so a worker picks it up when due.

Rule example:

\[
nextAttemptAt = now + RetryAfter + positiveJitter
\]

Jitter must only be added after the duration Slack requested, never subtracted to send early. With multiple instances, cooldowns should be stored in a shared rate limiter so all workers respect them. If `Retry-After` is missing or fails to parse, apply bounded exponential backoff and record `retry_after_missing` via a bounded internal code.

Do not treat every body code containing the word `rate` as HTTP `429`. Prioritize the actual status code and headers; body codes are supplementary detail. If a webhook returns an unusual response, do not infer retry policy from a substring alone.

## Retrying 4xx, 5xx, and timeout errors

Do not retry every error under the same policy:

| Scenario | Retry? | Reason |
| --- | --- | --- |
| `400 invalid_payload` | Do not retry same payload | Must fix JSON/Block Kit or content |
| `403 action_prohibited` | Do not retry continuously | Must check workspace policies/permissions |
| `404` or `410` | Do not retry same route | Check webhook, channel, and archive status |
| `429` | Yes, after `Retry-After` | Slack requested a wait |
| `5xx` | Bounded retry possible | Temporary error; request may have been processed before error response |
| DNS/connect failure | Retry possible with backoff | Request usually has not reached endpoint, though transport stage must be verified |
| Read timeout after sending | Retry only per unknown-outcome policy | Slack may have posted the message but the response was lost |
| HTTP `200` body other than `ok` | Do not blindly auto-retry | Could be a proxy/anomalous body after Slack processed the request |

Slack Incoming Webhooks do not provide a general idempotency key guaranteeing a message is posted only once. If a timeout or server error leaves the outcome uncertain, retrying can create duplicates. Record notification ID/correlation ID, attempt, timestamp, and outcome; base retry decisions on alert criticality and duplicate tolerance.

## Unit tests for the response mapper

The mapper is pure logic, so test it with unit tests without calling real Slack. Minimum cases:

```java
class WebhookResponseMapperTest {
    private final WebhookResponseMapper mapper = new WebhookResponseMapper();

    @Test
    void acceptsOnlyHttp200WithPlainTextOk() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(200, "ok\n", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.ACCEPTED);
    }

    @Test
    void doesNotTreatJsonWebApiBodyAsWebhookSuccess() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(200, "{\"ok\":true}", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.OUTCOME_UNKNOWN);
    }

    @Test
    void mapsInvalidPayloadAsPermanentRejection() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(400, "invalid_payload", null));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.PERMANENT_REJECTION);
        assertThat(result.errorCode()).isEqualTo("invalid_payload");
    }

    @Test
    void mapsRateLimitAndRetryAfter() {
        WebhookResult result = mapper.classify(
            new RawWebhookResponse(429, "rate_limited", "30"));

        assertThat(result.outcome()).isEqualTo(WebhookOutcome.RATE_LIMITED);
        assertThat(result.retryDelay()).isEqualTo(Duration.ofSeconds(30));
    }
}
```

Helper methods such as `parseRetryAfter` and `safeWebhookError` also need tests for empty headers, negative numbers, overly large numbers, invalid HTTP-dates, HTML bodies, Unicode bodies, and unknown error codes. Cap maximum retry delay by policy so anomalous header values do not postpone notifications indefinitely.

## HTTP integration testing with `MockRestServiceServer`

Mapper unit tests alone do not prove the adapter sends the right HTTP method, JSON payload, and reads the body properly. You can use `MockRestServiceServer` to test the HTTP contract without calling real Slack.

Success test example:

```java
class SlackWebhookClientTest {
    private static final URI WEBHOOK_URI = URI.create(
        "https://hooks.slack.test/services/T_TEST/B_TEST/FAKE_SECRET");

    @Test
    void postsJsonAndReadsPlainTextOk() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        SlackWebhookClient client = new SlackWebhookClient(builder.build());

        server.expect(requestTo(WEBHOOK_URI))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(content().json("""
                {"text":"Test alert"}
                """))
            .andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));

        RawWebhookResponse response = client.post(
            WEBHOOK_URI,
            Map.of("text", "Test alert"));

        assertThat(response.status()).isEqualTo(200);
        assertThat(response.body().trim()).isEqualTo("ok");
        server.verify();
    }
}
```

`FAKE_SECRET` in the test URI is a dummy string, not a real webhook URL. Do not print this URI into test output in CI. If your Spring Test version does not support `MockRestServiceServer.bindTo(RestClient.Builder)`, use `MockWebServer` or WireMock suited to your configured HTTP transport.

`invalid_payload` error test example:

```java
server.expect(requestTo(WEBHOOK_URI))
    .andExpect(method(HttpMethod.POST))
    .andRespond(withStatus(HttpStatus.BAD_REQUEST)
        .contentType(MediaType.TEXT_PLAIN)
        .body("invalid_payload"));

RawWebhookResponse response = client.post(WEBHOOK_URI, payload);
WebhookResult result = mapper.classify(response);

assertThat(result.outcome()).isEqualTo(WebhookOutcome.PERMANENT_REJECTION);
assertThat(result.errorCode()).isEqualTo("invalid_payload");
server.verify();
```

Create additional stub responses for `403 action_prohibited`, `404 channel_not_found`, `410 channel_is_archived`, `429 rate_limited` with `Retry-After`, and `500`. The goal is to prove the adapter does not drop the response body when the HTTP status is non-2xx.

## Required test cases suite

| Test case | Simulated response | Expected result |
| --- | --- | --- |
| Basic success | `200`, body `ok` | `ACCEPTED`, store `SENT` |
| Body with newline | `200`, body `ok\n` | `ACCEPTED` after trim |
| Empty body | `200`, empty body | `OUTCOME_UNKNOWN`, do not mark `SENT` |
| Web API-style JSON body | `200`, `{"ok":true}` | Do not treat as webhook success |
| Error body with status 200 | `200`, `invalid_payload` | `OUTCOME_UNKNOWN`, record anomalous response |
| Invalid payload | `400`, `invalid_payload` | `PERMANENT_REJECTION` |
| Blocked by policy | `403`, `action_prohibited` | `PERMANENT_REJECTION` |
| Channel no longer valid | `404`, `channel_not_found` | Route/config error, no blind retry |
| Archived channel | `410`, `channel_is_archived` | Destination error, needs another route |
| Rate limit | `429`, header `Retry-After: 30` | `RATE_LIMITED`, reschedule at least 30 seconds later |
| Server error | `500` or `503` | `TRANSIENT_FAILURE`, bounded retry and backoff |
| Proxy returns HTML | `502`, HTML body | Normalized `server_error`/proxy failure; do not log raw HTML |
| Unexpected redirect | `3xx` | `OUTCOME_UNKNOWN` or protocol error; do not follow to arbitrary hosts |
| Read timeout | Unable to read response after sending | Unknown outcome; handle duplicates per policy |
| DNS/TLS/connect failure | No HTTP response received | Classify as distinct transport failure |
| Invalid Webhook URL | 4xx/404 response or endpoint error | Do not log URL; verify configuration/credential |

Beyond status/body, tests must verify that the JSON payload is serialized properly, `Content-Type` header is `application/json`, the adapter does not log the URL, and the response body is read/closed properly per the HTTP client. You do not need to call a production workspace to test the parser.

## Distinguishing Slack errors from proxy or gateway errors

In enterprise environments, proxies may return HTML or internal error pages instead of Slack's response. An HTTP `200` from a captive portal or gateway does not mean Slack received the message. Check that the body is strictly `ok`, and use response headers, the configured destination host, and sanitized proxy logs to investigate.

Warning signs include:

- HTML body instead of `ok` or Slack plain-text error codes.
- `Content-Type` is `text/html` from a gateway.
- Response contains proxy names, reverse proxy banners, or authentication portals.
- Redirect to a hostname not belonging to Slack.
- HTTP status inconsistent with the response body.

Do not log raw HTML bodies or webhook URLs. Log `unexpected_response`, status, normalized content type, and correlation ID; if raw bodies are needed for investigation, store them in access-controlled storage after redaction.

## Persisting meaningful delivery outcomes

The sender's database should distinguish outcomes:

| Internal state | Meaning |
| --- | --- |
| `SENT` | HTTP `200` and plain-text body `ok` confirmed |
| `PENDING` | Transient error or rate limit; has `next_attempt_at` |
| `FAILED` | Explicitly rejected by Slack due to payload, permissions, or route; root cause must be fixed |
| `OUTCOME_UNKNOWN` | Anomalous response/timeout leaving uncertainty as to whether Slack received the message |

Do not set `SENT` merely because no exception was thrown or HTTP status was in the 2xx range. Do not immediately set `FAILED` on a read timeout if the request may have reached Slack. When the outcome is uncertain, reconcile or apply an at-least-once policy with explicit duplicate awareness.

## Protecting webhook URLs in tests and telemetry

An Incoming Webhook URL is a credential. Even when tests use dummy URLs, avoid building a habit of logging full URIs. In production:

- Retrieve URLs from a secret store or encrypted installation configuration.
- Never commit webhook URLs into test fixtures, YAML, or repositories.
- Never include URLs in assertion failure messages or debug output.
- Disable wire logging that could record request targets containing secret paths.
- Log `webhook_config_id`, route key, and sanitized error code instead of the URL.
- When a URL is exposed, revoke/reissue it via Slack procedures and update the secret store.

Mock server tests should use dummy hostnames, dummy paths, and marker secrets with no authentication value. Secret scanning in CI still needs to scan test code and output artifacts.

## Implementation principles

- Verify webhook success using both HTTP `200` and plain-text body `ok` after trimming.
- Do not parse Incoming Webhook responses as Slack Web API JSON.
- Read response body text along with status and `Retry-After`; do not discard the body on error statuses.
- Use an allowlist of error codes; map unrecognized bodies to `unknown`/`unexpected_response`.
- Do not retry permanent payload, policy, route, or credential errors before fixing the root cause.
- For HTTP `429`, respect `Retry-After` and reschedule; for `5xx`, apply bounded backoff.
- Treat timeouts and unexpected responses as potentially unknown outcomes; evaluate duplicate risk.
- Use `RestClient.exchange` or an equivalent transport mechanism to inspect status/body explicitly.
- Unit-test the response mapper and integration-test HTTP with a mock server; do not call production Slack in automated tests.
- Never log or commit Incoming Webhook URLs; use dummy secrets in fixtures and CI.

Checking both HTTP status and plain-text body lets a Java/Spring adapter accurately distinguish Slack-accepted webhooks from rejected payloads, rate limits, or anomalous proxy responses. When the response mapper has a clear taxonomy, tests cover status/error codes, and delivery states reflect true certainty, the system can retry safely without recording false successes or looping infinitely.
